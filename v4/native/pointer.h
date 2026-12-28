/*
 * Patterns that follow the mouse pointer. Part of engine.c, which includes it.
 *
 * What they get is a place from 0 to 1 across all screens together, and when it was there: v4e_pointer(). That is laid over the lights as they
 * lie, so right on the screen is right on the desk, however a device is turned. A path is a chain of straight pieces between the places, so a
 * fast hand leaves a line and no dots, and the picture is the same however often it is asked for.
 */
#define FEWEST 1.5        /* keys: a cursor this wide or wider is never lost between four of them */

/* The path as it lies on this stage, newest first, as far back as it can still be seen, once per stage: every light goes along all of it.
 * Places that hardly differ from the one before in place and time are left out. */
static void lay_path(struct v4e *e, struct frame *f, double seconds)
{
    const double grain = fmax(.4, f->scale / 8);
    f->laid = f->stage;
    f->path = e->laid;
    f->places = 0;
    for (int back = 0; back < e->steps; back++) {
        const struct step p = e->path[(e->path_next - 1 - back + STEPS) % STEPS];
        const struct step next = {f->clock - p.clock, f->stage->left + p.x * width_of(f->stage), f->stage->top + p.y * height_of(f->stage)};
        const struct step *last = &e->laid[f->places - 1];
        const int end = next.clock >= seconds || back + 1 == e->steps;
        if (!back || end || next.clock - last->clock > seconds / 16 || hypot(next.x - last->x, next.y - last->y) > grain)
            e->laid[f->places++] = next;
        if (end)
            break;
    }
}

/* 1 inside, half at the edge that was asked for, 0 outside. The edge is never narrower than about one key, or the light would jump. */
static double disc(double distance, double radius, double softness)
{
    const double edge = clamp(2 * radius * softness, .9, fmax(.9, 2 * radius));
    return 1 - smooth((distance - radius) / edge + .5);
}

/* How strongly a light at x, y shows the path, and in `age` how old the part of it is that shows there most, 0 to 1. */
static double streak(const struct frame *f, double x, double y, double radius, double trail, double *age)
{
    const double reach = fmax(2 * radius, radius + .45), grain = fmax(.4, radius / 4);
    double level = 0;
    for (int n = 1; n < f->places && level < 1; n++) {
        const struct step a = f->path[n], b = f->path[n - 1];
        const double u = b.x - a.x, v = b.y - a.y, p = x - a.x, q = y - a.y, square = u * u + v * v;
        double part = square > 1e-12 ? clamp((p * u + q * v) / square, 0, 1) : 1, best = -1, at = part;
        const double away = (p - part * u) * (p - part * u) + (q - part * v) * (q - part * v);
        if (away >= reach * reach || fmin(a.clock, b.clock) >= trail)
            continue;
        /* What is newer is brighter, even if a little farther off: go on from the nearest place while that gains, in smaller and smaller steps. */
        for (double go = grain / fmax(grain, sqrt(square)), way = 1; go > .06 * grain / fmax(grain, sqrt(square)); ) {
            const double old = fmax(0, a.clock + at * (b.clock - a.clock)) / trail;
            const double here = old < 1 ? disc(hypot(p - at * u, q - at * v), radius * (1 - .5 * old), f->softness) * pow(1 - old, 1.5) : 0;
            if (here > best) {
                best = here;
                part = at;
                if (here > level) {
                    level = here;
                    *age = old;
                }
            } else {
                way = -way;
                go *= .5;
            }
            if (best <= 0 || (at >= 1 && part >= 1 && way > 0))
                break;
            at = clamp(part + way * go, 0, 1);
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

static struct rgb cursor(const struct frame *f, const struct spot *k)
{
    const struct v4e *e = f->e;
    const double trail = e->look.value[V4E_TRAIL], radius = .5 * fmax(FEWEST, f->scale), rest = e->look.value[V4E_REST];
    double level = 0, age = 0;
    for (int turn = 0; turn <= f->mirror && f->places; turn++) {
        const double x = turn ? 2 * f->stage->cx - k->x : k->x;
        double old = 0, here = 0;
        if (k->led->alone && k->led->points > 1)
            here = crossed(f, &e->own[k->led->device], turn, trail, &old);
        else {
            const double head = disc(hypot(f->path[0].x - x, f->path[0].y - k->y), radius, f->softness);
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
    return over(f, ramp(f, age), level * (rest + (1 - rest) * (1 - smooth((f->clock - e->moved_at - 1) / 1.5))));
}
