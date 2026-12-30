/*
 * Patterns made for light strips and for light on a wall. Part of engine.c, which includes it.
 *
 * Two kinds. The first three are a flat plane that moves through the real space, height included: whatever it touches is lit at the same moment,
 * on whichever device and whatever its number there. The others go along the way of each device, in mm, see core/paths.py.
 *
 * They are drawn for a controller that shows only about 13 runs of equal color at a time (devices/network/banlanx.py): few shapes, and every edge
 * and every tail made of as few levels as there is room for. most_levels() counts that. A light that an edge has reached in part shows that part, or a
 * strip of 50 mm pieces would show every move as a jump.
 */
#define RUNS 13           /* of one color that such a controller shows */
#define OFTEN 2.0         /* times a second that something may pass a light at most, so that it never comes near flashing: faster ones run slower */
#define BESIDE 100.0      /* mm: a strip on the rear side of the desk, or behind a monitor that stands at its edge, still belongs to the desk */
#define FLAT 100.0        /* mm: lights that differ less in height lie flat. A plane that moves upward would touch all of them at once */

static double around(double v, double length) { return length * wrap(v / length); }

/* ---- the plane ---- */

/* Fills in the direction of a plane, which is how it moves, from an angle over the desk, 0 to the right and 90 to the user, and one upward. Then
 * where along it the first and the last light on the desk are. `all`: of the whole room. Lights that lie flat have no upward, so there it is
 * to the back, as in the picture of a room. */
static double along_plane(const struct plane *p, struct v4e_place at) { return at.x * p->x + at.y * p->y + at.z * p->z; }  /* mm */

static int counts(const struct v4e *e, int led, int all)  /* whether it is a light that the plane has to pass */
{
    const struct v4e_place at = e->place[e->led[led].first + e->led[led].place];
    const double by = fabs(at.z) > 0 ? BESIDE : 0;
    return e->led[led].zone != V4E_NODE && (all || (at.x >= e->desk[0] - by && at.x <= e->desk[2] + by && at.y >= e->desk[1] - by && at.y <= e->desk[3] + by));
}

struct extent { double low[3], high[3]; int some; };
static struct extent extent_of(const struct v4e *e, int all, double above)  /* of the lights that are higher than that */
{
    struct extent b = {{1e9, 1e9, 1e9}, {-1e9, -1e9, -1e9}, 0};
    for (int i = 0; i < e->led_count; i++)
        for (int j = 0; counts(e, i, all) && j < e->led[i].points; j++) {
            const struct v4e_place at = e->place[e->led[i].first + j];
            const double v[3] = {at.x, at.y, at.z};
            for (int n = 0; at.z >= above && n < 3; n++) {
                b.low[n] = fmin(b.low[n], v[n]);
                b.high[n] = fmax(b.high[n], v[n]);
                b.some = 1;
            }
        }
    return b;
}

static struct plane lay_plane(const struct v4e *e, double direction, double tilt, int all)
{
    const double a = direction * PI / 180, b = tilt * PI / 180;
    struct plane p = {cos(b) * cos(a), cos(b) * sin(a), sin(b), 1e9, -1e9};
    struct extent box = extent_of(e, all, -1e9);
    if (!box.some)
        box = extent_of(e, all = 1, -1e9);
    if (box.high[2] - box.low[2] < FLAT) {
        p.y -= p.z;
        const double length = hypot(p.x, p.y);
        p = length > .1 ? (struct plane){p.x / length, p.y / length, 0, 1e9, -1e9} : (struct plane){0, -1, 0, 1e9, -1e9};
    }
    for (int i = 0; i < e->led_count; i++)
        for (int j = 0; counts(e, i, all) && j < e->led[i].points; j++) {
            const double at = along_plane(&p, e->place[e->led[i].first + j]);
            p.low = fmin(p.low, at);
            p.high = fmax(p.high, at);
        }
    return p;
}

/* The patterns with "heading": the simple directions, and the one by angles. */
static struct plane headed(const struct v4e *e, int all)
{
    static const double SIMPLE[3][2] = {{0, 0}, {0, 90}, {90, 0}};  /* left to right, bottom to top, back to front */
    const double *v = e->look.value;
    const int way = (int)v[V4E_HEADING];
    struct plane p = way < 3 ? lay_plane(e, SIMPLE[way][0], SIMPLE[way][1], all) : lay_plane(e, v[V4E_DIRECTION], v[V4E_TILT], all);
    return v[V4E_REVERSE] > 0 ? (struct plane){-p.x, -p.y, -p.z, -p.high, -p.low} : p;
}

/* ---- runs ---- */

static const struct v4e_path *path_of(const struct frame *f, const struct spot *k) { return &f->e->route[k->led->device]; }
static double grain_of(const struct frame *f, const struct spot *k) { return path_of(f, k)->strip ? clamp(path_of(f, k)->grain, 5, 60) : KEY; }  /* mm of one light, for a plane: the same wherever keys and points of the mesh may be */

/* Of `items` alike and evenly spread on the way, each with background beside it: so many levels each may have. On a ring with a second round some
 * of them show twice. */
static int most_levels(const struct v4e_path *way, int items)
{
    const int twice = way->again > 0 ? 1 + (int)(way->again * items / way->length) : 0;
    return (RUNS - 1) / (items + twice) - 1;
}

/* How much of a light with its middle `past` mm behind an edge has been reached by it. `sharp`: all or nothing. */
static double reached(double past, double grain, int sharp) { return sharp ? past >= 0 : clamp(.5 + past / grain, 0, 1); }

/* ---- patterns: a plane ---- */

static void set_lines(struct frame *f)
{
    const double *v = f->e->look.value, wide = v[V4E_SCALE], way = fmax(f->plane.high - f->plane.low, 1);
    const int travel = (int)v[V4E_TRAVEL], pass = travel == 0 || travel == 3;
    const double whole_ = pass ? way + wide : way, round_ = pass ? whole_ / (travel ? 2 : 1) : way / (travel > 1 ? 2 : 1);
    const double x = f->t * fmin(1, OFTEN * round_ / v[V4E_SPEED]);
    f->lines.lines = travel > 1 ? 2 : 1;
    for (int i = 0; i < f->lines.lines; i++) {
        if (pass) {
            const double now = x / whole_ - .5 * i;
            f->lines.at[i] = f->plane.low - wide / 2 + whole_ * wrap(now);
            f->lines.color[i] = (int)(((int64_t)floor(now) * f->lines.lines + i) & 1023);
        } else {
            const double now = around(x, 2 * way), there = now < way ? now : 2 * way - now;
            f->lines.at[i] = i ? f->plane.high - there : f->plane.low + there;
            f->lines.color[i] = i;
        }
    }
}

/* How much of a light that is `past` mm behind the edge of a plane it has reached. One light at a time is covered in part, as each takes as much of the way of
 * the plane as it is to the next light. A side of a strip that lies nearly along the edge has many such lights, and gets one step between dark and lit. */
static double covered(const struct frame *f, const struct spot *k, const struct plane *p, double past, int sharp)
{
    const struct v4e *e = f->e;
    const int i = (int)(k->led - e->led), other = i + 1 < e->led_count && e->led[i + 1].device == k->led->device ? i + 1 : i - 1;
    const double grain = grain_of(f, k);
    if (sharp || !path_of(f, k)->strip || other < 0 || e->led[other].device != k->led->device)
        return reached(past, grain, sharp);
    const double next = fabs(along_plane(p, e->place[k->led->first]) - along_plane(p, e->place[e->led[other].first]));
    return next > .35 * grain ? reached(past, fmin(next, grain), 0) : next < .02 * grain ? reached(past, grain, 0) : round(2 * reached(past, grain, 0)) / 2;
}

/* 1 on the line, less where it covers a light in part. */
static double on_line(const struct frame *f, const struct spot *k, const struct plane *p, double away, double wide, int items)
{
    return covered(f, k, p, wide / 2 - fabs(away), path_of(f, k)->strip && most_levels(path_of(f, k), items) < 3);
}

static double beyond(const struct frame *f, const struct spot *k)  /* where a light is on the way of the plane. What stands farther away shows the end */
{
    const struct v4e_place at = {k->at.x * KEY, k->at.y * KEY, k->at.z * KEY};
    return clamp(along_plane(&f->plane, at), f->plane.low, f->plane.high);
}

static struct rgb line_(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    const double at = beyond(f, k);
    for (int i = 0; i < f->lines.lines; i++)
        shine(&l, step(f, 0, f->lines.color[i], 0), on_line(f, k, &f->plane, at - f->lines.at[i], f->scale * KEY, 2 * f->lines.lines));  /* it crosses a ring twice */
    return lit(f, l);
}

/* A plane through the middle that turns about it: about an upright axis, like the light of a lighthouse, or like a wheel that stands in front of you,
 * about the middle of what is upright. */
static struct rgb turning(const struct frame *f, const struct spot *k)
{
    const double a = 2 * PI * f->t, x = k->at.x * KEY - f->middle[0], up = f->wheel ? k->at.z * KEY - f->middle[2] : f->middle[1] - k->at.y * KEY;
    const double away = x * cos(a) - up * sin(a), side = x * sin(a) + up * cos(a);  /* it begins upright and goes clockwise as you see it */
    const struct plane p = f->wheel ? (struct plane){cos(a), 0, -sin(a), 0, 0} : (struct plane){cos(a), sin(a), 0, 0, 0};
    return over(f, step(f, 0, side < 0, 0), on_line(f, k, &p, away, f->scale * KEY, f->wheel || f->scale * KEY > 400 ? 3 : 2));  /* a wide one also shows where its halves meet */
}

static struct rgb level(const struct frame *f, const struct spot *k)
{
    const double wide = f->scale * KEY, soft = grain_of(f, k);
    const double top = f->plane.low - soft + (f->plane.high - f->plane.low + wide + 2 * soft) * wave01(f->t), below = top - beyond(f, k);
    return over(f, blend(last_color(f), f->e->color[0], covered(f, k, &f->plane, below - wide, 0)), covered(f, k, &f->plane, below, 0));
}

/* ---- patterns: along the way of a device ---- */

struct along { double s, length, grain; const struct v4e_path *way; int ring; };  /* s: mm from the start of the way */

static int on_way(const struct frame *f, const struct spot *k, struct along *a)
{
    const struct v4e_path *way = path_of(f, k);
    const double s = f->e->way[k->led->first + k->index];
    if (!(way->length > 0) || !(s >= 0))  /* it has none, or this light is not on it */
        return 0;
    *a = (struct along){s, way->length, way->grain, way, way->closed};
    if (f->e->look.value[V4E_REVERSE] > 0)
        a->s = way->closed ? around(-s, way->length) : way->length - s;
    return 1;
}

/* The same as two halves that do the same: of a ring from its start to the far side, of a strip from the middle to both ends. Returns which. */
static int halved(struct along *a)
{
    const double s = a->ring ? (a->s > a->length / 2 ? a->s - a->length : a->s) : a->s - a->length / 2;
    a->s = fabs(s);
    a->length /= 2;
    return s < 0;
}

/* Lights that run one behind the other, each with a tail of fewer and fewer light. */
static struct rgb runners(const struct frame *f, const struct spot *k)
{
    const double *v = f->e->look.value;
    struct along a;
    if (!on_way(f, k, &a))
        return f->e->background;
    int count = (int)v[V4E_COUNT];
    while (count > 1 && most_levels(a.way, count) < 1)
        count--;
    const int levels = most_levels(a.way, count), edge = levels > 2, free_ = levels - 1 - edge, steps_ = free_ < 6 ? free_ : 6;  /* the first light, the body, and the rest is tail */
    const double body = v[V4E_SCALE], tail = steps_ > 0 ? v[V4E_TRAIL] * v[V4E_SPEED] : 0, turn = a.ring ? a.length : a.length + body + tail + a.grain;
    const double gap = turn / count, pace = fmin(1, OFTEN * gap / v[V4E_SPEED]), head = fmin(body, .5 * gap), rest = fmin(tail, .8 * gap - head);
    const double x = around(f->t * pace - a.s, turn) / gap, behind = wrap(x) * gap;
    int number = (int)x % count;
    double level_ = 0, color = 0;
    if (gap - behind < a.grain / 2 && edge) {  /* the next one is just coming */
        number = (number + 1) % count;
        level_ = reached(behind - gap, a.grain, 0);
    } else if (behind < head + (tail > 0 || !edge ? 0 : a.grain / 2)) {  /* without a tail its end moves as smoothly as its front */
        level_ = reached(behind, a.grain, !edge) * (tail > 0 ? 1 : reached(head - behind, a.grain, !edge));
    } else if (behind < head + rest) {
        color = (floor((behind - head) / rest * steps_) + 1) / (steps_ + 1);
        level_ = pow(1 - color, 1.5);
    }
    return over(f, count == 1 ? ramp(f, color) : f->e->color[number % (int)f->e->look.count], level_);
}

/* Two that leave the start in both directions, meet on the far side, bounce and come back. Where they met it glows up. */
static struct rgb meet_(const struct frame *f, const struct spot *k)
{
    const double *v = f->e->look.value;
    struct along a;
    if (!on_way(f, k, &a))
        return f->e->background;
    const int other = halved(&a), sharp = a.way->again > 0;
    const double body = fmin(v[V4E_SCALE], .3 * a.length), way = fmax(a.length - body, 1), pace = fmin(1, OFTEN * way / v[V4E_SPEED]);
    const double now = around(f->t * pace, 2 * way), there = now < way ? now : 2 * way - now;  /* the end that is nearer to the start */
    const double hit = now < way ? now : now - way, unit_ = v[V4E_SPEED] * pace, glow = clamp(1 - hit / (.6 * unit_), 0, 1), spread = 2 * body * sqrt(1 - glow) + body;
    const double from = now < way ? a.s : a.length - a.s;  /* from where they last met */
    struct light l = {0};
    shine(&l, f->e->color[other % (int)f->e->look.count], reached(a.s - there, a.grain, sharp) * reached(there + body - a.s, a.grain, sharp));
    if (from < spread && (now >= way || f->t * pace >= way))  /* nothing has met before the first way */
        shine(&l, last_color(f), glow * smooth(hit / (.12 * unit_)));
    return lit(f, l);
}

static struct rgb fill_(const struct frame *f, const struct spot *k)
{
    struct along a;
    if (!on_way(f, k, &a))
        return f->e->background;
    const int sharp = most_levels(a.way, 1 + f->mirror) < 4;
    if (f->mirror)
        halved(&a);
    const double u = wrap(f->t), head = fmin(3 * a.grain, .2 * a.length), way = a.length + head + a.grain;
    const double front = way * smooth(2 * u) - a.grain / 2 - a.s, end = way * smooth(2 * u - 1) - a.grain / 2 - a.s;
    const struct rgb c = step(f, 0, (int64_t)floor(f->t), 0);
    return over(f, blend(blend(c, (struct rgb){1, 1, 1}, .6), c, reached(front - head, a.grain, sharp)), reached(front, a.grain, sharp) * (1 - reached(end, a.grain, sharp)));  /* the front is paler */
}

#define PEEK .35
/* Blocks fall from the far end onto the pile at the start. The blocks of a round are of different size and fill the strip exactly. `part`: how many lie, with
 * how much of its way the next one has come. `waits`: a part of that one looks out at the far end from the beginning. `rest`: 0 to 2 once all lie: it glows up, and fades. */
static struct rgb pile(const struct frame *f, const struct spot *k, double round, double slots, double full, int waits)
{
    struct along a;
    if (!on_way(f, k, &a))
        return f->e->background;
    int count = f->mirror ? 5 : 9;
    if (f->mirror)
        halved(&a);
    if (a.way->again > 0)
        count -= f->mirror ? 1 : 3;
    const double part = waits ? slots * count + 1e-9 : slots * (count + 2), rest = waits ? full : part - count;
    const int fallen = (int)clamp(part, 0, count);
    double sizes[9], all = 0, from = 0;
    for (int i = 0; i < count; i++)
        all += sizes[i] = 1 + 1.4 * chance(f->seed, whole(round), 201 + (uint64_t)i);
    for (int i = 0; i < count && i <= fallen; i++) {
        const double size = sizes[i] / all * a.length, down = i < fallen ? 1 : waits ? part - i : pow(clamp((part - i) / .85, 0, 1), 2);
        const double at = from + ((waits ? a.length - PEEK * size : a.length) - from) * (1 - down);
        if (a.s >= at && a.s < at + size + (i == count - 1)) {
            const struct rgb c = f->e->color[(whole(round) * (uint64_t)count + (uint64_t)i) % f->e->look.count];
            return rest <= 0 ? c : over(f, blend(c, (struct rgb){1, 1, 1}, .6 * smooth(4 * rest) * (1 - smooth(rest - .3))), 1 - smooth(rest - .7));
        }
        from += size;
    }
    return f->e->background;
}

/* By itself: a round is so many blocks and two rests, all as long as each other. */
static struct rgb stack(const struct frame *f, const struct spot *k) { return pile(f, k, floor(f->t), wrap(f->t), 0, 0); }

/* By typing: every press moves the block that waits one notch down. When the last one lies it glows up by itself, and the next round begins. */
#define FEAST 3.2         /* seconds of that */
static struct rgb typed(const struct frame *f, const struct spot *k)
{
    const struct built *b = &f->e->built;
    return pile(f, k, b->round, b->shown, 2 * b->feast / FEAST, 1);
}

/* What waits goes down for so many seconds. Worked out exactly, so that it is the same at any number of pictures a second. */
static void lower(struct built *b, double step)
{
    const double pace = OFTEN / 9, soft = .1, near = 2e-4;  /* 9 blocks are the most */
    while (step > 0) {
        const double left = fmin(b->due, 1) - b->shown;
        double take = step;
        if (b->shown > 1 - 1e-9) {
            take = fmin(step, FEAST - b->feast);
            if ((b->feast += take) > FEAST - 1e-9) {
                b->due = clamp(b->due - 1, 0, 1);  /* what was typed in the meantime counts, but never more than one full strip */
                b->shown = b->feast = 0;
                b->round++;
            }
        } else if (left < 1e-12) {
            return;
        } else if (left > pace * soft + 1e-9) {
            take = fmin(step, left / pace - soft);
            b->shown += pace * take;
        } else if (step < soft * log(left / near)) {
            b->shown += left * (1 - exp(-step / soft));
        } else {
            take = fmax(0, soft * log(left / near));
            b->shown = fmin(b->due, 1);
        }
        step -= take;
    }
}

static void build_on(struct v4e *e, double step)
{
    struct built *b = &e->built;
    double now = e->clock - step;
    for (uint64_t i = e->touch_total - b->counted < TOUCHES ? e->touch_total - b->counted : TOUCHES; i; i--) {  /* each key at its own moment */
        const double at = clamp(e->touch[(e->touch_next + TOUCHES - (int)i) % TOUCHES].clock, now, e->clock);
        lower(b, at - now);
        b->due += 1 / e->look.value[V4E_PRESSES];
        now = at;
    }
    b->counted = e->touch_total;
    lower(b, e->clock - now);
}

/* A snake that finds its food on the way, grows with every bite, and after the last one gets short again. */
static struct rgb grower(const struct frame *f, const struct spot *k)
{
    enum { BITES = 8 };
    const double *v = f->e->look.value;
    struct along a;
    if (!on_way(f, k, &a))
        return f->e->background;
    const double turn = a.length, round = 6 * turn, x = f->t * fmin(1, OFTEN * turn / v[V4E_SPEED]), start = floor(x / round) * round, food = fmin(fmax(v[V4E_SCALE], a.grain), .06 * turn);
    double eaten = 0, length = .08 * turn, now = x - start, next = -1;  /* eaten: how far the last bite was from the start of the round */
    for (int i = 0; i < BITES; i++) {
        const double far = (.3 + .7 * chance(f->seed, whole(x / round), 221 + (uint64_t)i)) * (.92 * turn - (.08 + .065 * i) * turn), bite = eaten + far;
        if (now < bite) {
            next = bite;
            break;
        }
        length += .065 * turn * smooth((now - bite) / (.1 * turn));
        eaten = bite;
    }
    if (next < 0)  /* the last bite */
        length = .08 * turn + (length - .08 * turn) * (1 - smooth((now - eaten - .1 * turn) / (round - eaten - .1 * turn)));
    const double behind = around(x - a.s, turn), head = fmin(2 * a.grain, .04 * turn);
    const int colors = (int)f->e->look.count;
    if (behind < length)
        return behind < head ? f->e->color[1 % colors] : f->e->color[0];
    if (turn - behind < a.grain / 2)
        return over(f, f->e->color[1 % colors], reached(behind - turn, a.grain, 0));
    if (next >= 0 && around(start + next + food / 2 - a.s, turn) < food)
        return over(f, f->e->color[2 % colors], smooth((now - eaten) / (.1 * turn)));
    return f->e->background;
}

static struct rgb parts(const struct frame *f, const struct spot *k)
{
    struct along a;
    if (!on_way(f, k, &a))
        return f->e->background;
    const int count = (int)f->e->look.value[V4E_COUNT], n = (int)clamp(a.s / a.length * count, 0, count - 1);
    return over(f, f->e->color[n % (int)f->e->look.count], pow(wave01(f->t - (double)n / count), 1.3));
}

/* Two long waves in opposite directions. Where they cross, their light adds up. In steps, as every step is a run. */
static struct rgb crossing(const struct frame *f, const struct spot *k)
{
    struct along a;
    if (!on_way(f, k, &a))
        return f->e->background;
    const double x = f->t * fmin(1, OFTEN * a.length / f->e->look.value[V4E_SPEED]), steps_ = a.way->again > 0 ? 2 : 3;
    struct light l = {0};
    for (int i = 0; i < 2; i++) {
        const double u = wrap(((i ? -x : x) - a.s) / a.length + .5) - .5;
        shine(&l, f->e->color[i % (int)f->e->look.count], ceil(steps_ * cos(PI * clamp(u / .7, -.5, .5)) - 1e-9) / steps_);
    }
    return lit(f, l);
}

/* A ring that runs empty, clockwise from the top. When the time is over it breathes for half a minute and then rests. */
static struct rgb timer(const struct frame *f, const struct spot *k)
{
    struct along a;
    if (!on_way(f, k, &a))
        return f->e->background;
    const double s = a.ring ? around(a.s + a.length / 2, a.length) : a.s, over_ = (f->t - 1) * f->seconds / f->e->tempo;
    if (over_ < 0)
        return over(f, ramp(f, f->t), reached(s - f->t * a.length, a.grain, 0));
    return over(f, last_color(f), over_ < 30 ? wave01(over_ / 3) : 0);
}

static void set_plane(struct v4e *e, struct frame *f, draw *paint)
{
    const int all = f->room > 0;
    if (paint == turning) {
        struct extent box = extent_of(e, all, -1e9), standing = extent_of(e, all, FLAT);
        if (!box.some)
            box = extent_of(e, 1, -1e9);
        f->wheel = e->look.value[V4E_AXIS] > 0 && standing.some && standing.high[2] - standing.low[2] >= FLAT;
        for (int n = 0; n < 3; n++)
            f->middle[n] = f->wheel ? (standing.low[n] + standing.high[n]) / 2 : (box.low[n] + box.high[n]) / 2;
    } else {
        f->plane = headed(e, all);
        if (paint == line_)
            set_lines(f);
    }
}
