/*
 * Patterns that follow the mouse pointer. Part of engine.c, which includes it.
 *
 * What they get is a place from 0 to 1 across all screens together, and when it was there: v4e_pointer(). That is laid over the lights as they
 * lie, so right on the screen is right on the desk, however a device is turned. A path is a chain of straight pieces between the places, so a
 * fast hand leaves a line and no dots, and the picture is the same however often it is asked for.
 */
#define FEWEST 1.5        /* keys: a cursor this wide or wider is never lost between four of them */

/* The path as it lies on this stage, newest first, as far back as it can still be seen, once per stage: every light goes along all of it.
 * A place is left out if the pointer would hardly be anywhere else without it: on an even way between its neighbors, to `loose` keys. */
static void lay_path(struct v4e *e, struct frame *f, double seconds, double loose)
{
    f->laid = f->stage;
    f->path = e->laid;
    f->places = 0;
    for (int back = 0; back < e->steps; back++) {
        const struct step p = e->path[(e->path_next - 1 - back + STEPS) % STEPS];
        const struct step next = {f->clock - p.clock, f->stage->left + p.x * width_of(f->stage), f->stage->top + p.y * height_of(f->stage), p.far};
        if (f->places > 1) {
            const struct step last = e->laid[f->places - 1], first = e->laid[f->places - 2];
            const double gap = next.clock - first.clock, part = gap > 0 ? (last.clock - first.clock) / gap : 0;
            const double off = hypot(first.x + part * (next.x - first.x) - last.x, first.y + part * (next.y - first.y) - last.y);
            if (off < loose && gap < seconds / 20)
                f->places--;
        }
        e->laid[f->places++] = next;
        if (next.clock >= seconds)
            break;
    }
}

/* How wide the soft edge of a disc is. Never narrower than about one key, or the light would jump. */
static double edge_of(double radius, double softness) { return clamp(2 * radius * softness, .9, fmax(.9, 2 * radius)); }

/* 1 inside, half at the edge that was asked for, 0 outside. */
static double round_light(double distance, double radius, double softness)
{
    return 1 - smooth((distance - radius) / edge_of(radius, softness) + .5);
}

/* What the trail shows at this distance from a place that is so old, 0 to 1: it gets narrower and darker. */
static double faded(double distance, double radius, double softness, double old)
{
    return old < 1 ? round_light(distance, radius * (1 - .5 * old), softness) * (1 - old) * sqrt(1 - old) : 0;
}

/* How strongly a light at x, y shows the path, and in `age` how old the part of it is that shows there most, 0 to 1. */
static double streak(const struct frame *f, double x, double y, double radius, double trail, double *age)
{
    const double most = radius + .5 * edge_of(radius, f->softness);  /* nothing farther off is lit, and most lights are */
    double level = 0;
    for (int n = 1; n < f->places && level < 1; n++) {
        const struct step a = f->path[n], b = f->path[n - 1];
        if (b.clock >= trail)
            break;
        if (x < fmin(a.x, b.x) - most || x > fmax(a.x, b.x) + most || y < fmin(a.y, b.y) - most || y > fmax(a.y, b.y) + most)
            continue;
        const double u = b.x - a.x, v = b.y - a.y, p = x - a.x, q = y - a.y, square = u * u + v * v, newest = b.clock / trail;
        const double part = square > 1e-12 ? clamp((p * u + q * v) / square, 0, 1) : 1, away = sqrt((p - part * u) * (p - part * u) + (q - part * v) * (q - part * v));
        if (newest >= 1)
            break;
        if (faded(away, radius, f->softness, newest) <= level)
            continue;
        /* What is newer is brighter, even if a little farther off: the brightest is between the nearest place and the newest that still reaches here. */
        const double wide = radius * (1 - .5 * newest), reach = wide + .5 * edge_of(wide, f->softness), gap = a.clock - b.clock;
        double low = fmax(part, gap > 0 ? fmin(1, (a.clock - trail) / gap) : 0), high = square > 1e-12 ? fmin(1, part + sqrt(fmax(0, reach * reach - away * away) / square)) : 1;
        double at[2] = {0}, here[2] = {-1, -1};
        const double length = sqrt(square);
        for (int turn = 0; turn < 24; turn++) {
            for (int i = 0; i < 2; i++) {
                if (here[i] >= 0)
                    continue;
                at[i] = low + (i ? .618034 : .381966) * (high - low);
                const double old = (a.clock - at[i] * gap) / trail;
                here[i] = faded(sqrt((p - at[i] * u) * (p - at[i] * u) + (q - at[i] * v) * (q - at[i] * v)), radius, f->softness, old);
                if (here[i] > level) {
                    level = here[i];
                    *age = old;
                }
            }
            if ((high - low) * length < .03 && (high - low) * gap < .005 * trail)
                break;
            const int newer = here[1] >= here[0];
            if (newer)
                low = at[0];
            else
                high = at[1];
            at[!newer] = at[newer];
            here[!newer] = here[newer];
            here[newer] = -1;
        }
    }
    return level;
}

/* The same for a device of one large light, such as a mousepad: it is lit while the pointer is anywhere on it. */
static double crossed(const struct frame *f, const struct box *own, int turn, double trail, double *age)
{
    for (int n = 0; n < f->places; n++) {
        const double x = turn ? 2 * f->stage->cx - f->path[n].x : f->path[n].x, y = f->path[n].y;
        if (x < own->left || x > own->right || y < own->top || y > own->bottom)
            continue;
        *age = n ? f->path[n].clock / trail : 0;
        return n ? pow(fmax(0, 1 - *age), 1.5) : 1;
    }
    return 0;
}

/* How bright the pointer's own light is: full while it moves, and as it was asked for once it has rested for a moment. */
static double awake(const struct frame *f)
{
    const double rest = f->e->look.value[V4E_REST];
    return rest + (1 - rest) * (1 - smooth((f->clock - f->e->moved_at - 1) / 1.5));
}

static struct rgb cursor(const struct frame *f, const struct spot *k)
{
    const struct v4e *e = f->e;
    const double trail = e->look.value[V4E_TRAIL], radius = .5 * fmax(FEWEST, f->scale);
    double level = 0, age = 0;
    for (int turn = 0; turn <= f->mirror && f->places; turn++) {
        const double x = turn ? 2 * f->stage->cx - k->x : k->x;
        double old = 0, here = 0;
        if (k->led->alone && k->led->points > 1)
            here = crossed(f, &e->own[k->led->device], turn, trail, &old);
        else {
            const double head = round_light(hypot(f->path[0].x - x, f->path[0].y - k->y), radius, f->softness);
            here = trail > 0 && head < 1 ? streak(f, x, k->y, radius, trail, &old) : 0;
            if (head >= here) {
                here = head;
                old = 0;
            }
        }
        if (here > level) {
            level = here;
            age = old;
        }
    }
    return over(f, ramp(f, age), level * awake(f));
}

/* Embers leave the pointer at even distances of its way, so the same movement throws as many, with part of its speed. Air slows them and they fall
 * toward the user. All of that has a formula, so nothing has to be kept but the path. */
static void throw_embers(struct frame *f)
{
    const double apart = 1 / 30., drag = 1.9, fall = 8.4, trail = f->e->look.value[V4E_TRAIL];  /* a thirtieth of the screen; keys and seconds */
    f->flies = 0;
    for (int n = 1; n < f->places; n++) {
        const struct step a = f->path[n], b = f->path[n - 1];
        const double gap = fmax(.004, a.clock - b.clock), quick = hypot(b.x - a.x, b.y - a.y) / gap, held = quick > 60 ? 60 / quick : 1;
        for (double i = floor(b.far / apart); i * apart > a.far && f->flies < 64; i--) {
            const uint64_t h = hash(f->seed, whole(i), 71);
            const double part = (i * apart - a.far) / (b.far - a.far), age = a.clock + part * (b.clock - a.clock), life = trail * (.3 + .7 * chance(h, 1, 0));
            const double way = 2 * PI * chance(h, 2, 0), off = 5 * sqrt(chance(h, 3, 0)), take = held * (.12 + .43 * chance(h, 4, 0)) / gap;
            const double slowed = (1 - exp(-drag * age)) / drag;
            if (age >= life || age < 0)
                continue;
            f->fly[f->flies++] = (struct visible){
                .at.x = a.x + part * (b.x - a.x) + ((b.x - a.x) * take + off * cos(way)) * slowed,
                .at.y = a.y + part * (b.y - a.y) + ((b.y - a.y) * take + off * sin(way)) * slowed + fall / drag * (age - slowed),
                .strength = 1 - age / life, .age = age / life, .id = h};
        }
    }
}

static struct rgb embers(const struct frame *f, const struct spot *k)
{
    if (k->led->alone && k->led->points > 1)
        return cursor(f, k);
    struct light l = {0};
    const double wide = .5 * fmax(FEWEST, f->scale), reach = 9 * wide * wide;
    if (f->places)
        shine(&l, ramp(f, 0), .85 * awake(f) * bump(hypot(k->x - f->path[0].x, k->y - f->path[0].y), 1.4 * wide));
    for (int i = 0; i < f->flies; i++) {
        const double x = k->x - f->fly[i].at.x, y = k->y - f->fly[i].at.y, far = x * x + y * y;
        if (far < reach)
            shine(&l, ramp(f, f->fly[i].age), f->fly[i].strength * exp(-.5 * far / (wide * wide)));
    }
    return lit(f, l);
}

/* How long the pointer was near this place since the frame before, where a second at a distance counts as a bell curve of this width. */
static double warmed(const struct frame *f, double x, double y, double wide)
{
    double sum = 0;
    for (int n = 1; n < f->places; n++) {
        const struct step a = f->path[n], b = f->path[n - 1];
        const double from = fmin(a.clock, f->since), whole_gap = a.clock - b.clock, part = whole_gap > 0 ? clamp((from - b.clock) / whole_gap, 0, 1) : 0;
        const double u = part * (a.x - b.x), v = part * (a.y - b.y), length = hypot(u, v), p = x - b.x, q = y - b.y, gap = part * whole_gap, root = sqrt(2) * wide;
        if (length < 1e-3 * wide)
            sum += gap * exp(-(p * p + q * q) / (root * root));
        else {
            const double on = (p * u + q * v) / length, off = (p * v - q * u) / length;
            if (fabs(off) < 4 * wide)
                sum += gap / length * exp(-off * off / (root * root)) * wide * sqrt(PI / 2) * (erf((length - on) / root) + erf(on / root));
        }
    }
    return sum;
}

static struct rgb frost(const struct frame *f, const struct spot *k)
{
    float *const warm = &f->mark[k->led->first + k->index], *const grain = &f->tone[k->led->first + k->index];
    if (*grain <= 0)
        *grain = (float)(1e-3 + .6 * noise(k->x / 1.37, k->y / 1.37, 0, f->seed) + .4 * noise(k->x / 3.15, k->y / 3.15, 0, ~f->seed));
    *warm = (float)(1 - (1 - *warm * exp(-f->since / f->decay)) * exp(-9 * warmed(f, k->x, k->y, .42 * f->scale)));
    const double ice = smooth((.42 + .45 * *grain - *warm) / .24);  /* where the crystals are thick it lasts longest and is back first */
    return over(f, ramp(f, .2 + .9 * *grain), ice * (.45 + .55 * *grain) * (.75 + .25 * sin(.9 * f->clock + 40 * *grain)));
}

static struct rgb paint_(const struct frame *f, const struct spot *k)
{
    float *const wet = &f->mark[k->led->first + k->index], *const color = &f->tone[k->led->first + k->index];
    const double radius = .5 * fmax(FEWEST, f->scale), flat = radius - .44 * edge_of(radius, f->softness);  /* up to here it covers, to 1 % */
    *wet *= (float)exp(-f->since / f->decay);
    for (int n = f->places - 1; n > 0; n--) {
        const struct step a = f->path[n], b = f->path[n - 1];
        const double u = b.x - a.x, v = b.y - a.y, p = k->x - a.x, q = k->y - a.y, square = u * u + v * v;
        const double middle = square > 1e-12 ? clamp((p * u + q * v) / square, 0, 1) : 1;
        if (hypot(p - middle * u, q - middle * v) > 2 * radius + 1)
            continue;
        /* Which moment of the way gives the color: the last that covers this light, else the brightest. Looked for in steps of 1/120 s, so that it does
         * not depend on how often there is a picture. */
        const int parts = (int)clamp(ceil(120 * (a.clock - b.clock) - 1e-3), 1, 60);
        for (int i = 0; i < parts; i++) {
            const double from = (double)i / parts, to = (i + 1.) / parts, near = clamp(middle, from, to), far = hypot(p - near * u, q - near * v);
            const double at = far < flat && square > 1e-12 ? fmin(to, near + sqrt((flat * flat - far * far) / square)) : near;
            const double here = (far < flat ? 1 : round_light(far, radius, f->softness)) * exp(-(a.clock + at * (b.clock - a.clock)) / f->decay);
            if (here > 0 && here >= *wet) {
                *wet = (float)here;
                *color = (float)wrap((a.far + at * (b.far - a.far)) / 3);  /* once through the colors in three widths of the screen */
            }
        }
    }
    return over(f, loop(f, *color), *wet);
}

/* Once per frame, and once per stage. */
static void see_pointer(struct v4e *e, struct frame *f, draw *paint, double before)
{
    const uint64_t mark = e->look.pattern + UINT64_C(1);
    f->since = f->clock - before;
    f->mark = e->mark;
    f->tone = e->tone;
    if ((paint == frost || paint == paint_) && e->marked != mark) {
        memset(e->mark, 0, sizeof e->mark);
        memset(e->tone, 0, sizeof e->tone);
        e->marked = mark;
    }
    if (paint == frost && e->grained != e->layout_total) {  /* a light that was moved shows the ice of its new place */
        memset(e->tone, 0, sizeof e->tone);
        e->grained = e->layout_total;
    }
}

static void lay_out(struct v4e *e, struct frame *f, draw *paint)
{
    lay_path(e, f, paint == frost || paint == paint_ ? f->since : e->look.value[V4E_TRAIL], paint == cursor ? .02 : 0);
    if (paint == embers)
        throw_embers(f);
}
