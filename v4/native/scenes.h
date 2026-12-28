/*
 * Small worlds that live on the lights: a car on its way, a city, a jungle. Part of engine.c, which includes this file.
 *
 * Unlike the other patterns a scene remembers: it goes on in steps of its own, the same ones at any frame rate, and a moment
 * between two steps is drawn between them. What looks random comes from the seed and the moment at which the scene began, so every
 * start takes another course, and the same calls still give the same bytes. After a long gap it goes on from where it was.
 *
 * Every frame is a list of shapes, back to front. A light shows how much of its own size each of them covers, so what moves glides
 * from light to light and never jumps. Seen from the side or from behind, a "screen", that is a device with a field of lights such as a
 * keyboard, shows the full height of the picture, and all screens on the desk are one panorama from left to right. One unit is a fifth
 * of the height of the largest screen, so a key on a keyboard. From above, the picture lies on the desk as it is. Lights that are
 * no part of a field, such as a strip, a mouse or a mousepad, show the light that the scene throws on them.
 */
enum { SCENE_SHAPES = 900, WIDEST = 60, MARKS = 64, RACERS = 4, FOLK = 20, STREETS = 24, CARS = 76, WALKERS = 40 };
enum { CAR, CITY, JUNGLE, STREET, WORLDS };
enum { ANY_HOUR, MORNING, NOON, EVENING, NIGHT };
enum { ANY_WEATHER, DRY, RAINY };
#define DAY 480.0        /* seconds from one midnight to the next */
#define SKIP 1.0         /* seconds of a scene computed at most for one frame */

struct scene;
struct shape;
typedef void filler(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c);
struct shape {
    enum { BOX, DISC, LINE, GLOW, FILL } kind;
    double left, right, low, high;         /* beyond these it shows nothing to a light of size 0 */
    double x0, v0, x1, v1, w, a;
    struct rgb c;
    filler *fill;
};

struct leg { double from; int kind; uint32_t crop; };  /* crop: the color of its fields, or of the lamps in a tunnel */
struct other { double x, v; struct rgb paint; int lorry; };
struct drive {
    double s, v, a, pitch, sway, brake;    /* the way it has come, speed, acceleration; how far the nose is up; how bright the brake lights are */
    double at;                             /* its place in the picture: a little left of the middle, as one looks ahead */
    double factor, change, stop, wait, next, wonder;
    int red, legs, others;
    struct leg leg[8];
    struct other other[6];
    struct { int kind; double x, v, y, age; } rare;
    double bend, bends, round, lane, look; /* from behind: the curve, the one that comes, until when; 0 to -1: on the left lane; how far the horizon has turned */
};
struct yard {                              /* from above: cars that drive where they like */
    struct racer { double x, y, way, v, turn, to_x, to_y, brake; struct rgb paint; } car[RACERS];
    struct { double x, y, age; } mark[MARKS];
    int cars, marks;
    double last_x, last_y;
};

struct town {                              /* a city from above: one-way streets, along x (axis 0) and along y (axis 1) */
    struct street { double at; int way; } street[2][STREETS];
    int streets[2], cars, walkers;
    double end[2][2], beat[STREETS][STREETS], cycle[STREETS][STREETS], enter, wonder;  /* end: where the streets along an axis begin and end */
    struct auto_ { int axis, street, kind, stops; double s, v, brake, length, plan, halt, wait, stood; struct rgb paint; } car[CARS];
    struct walker { int axis, street, side, way; double s, pace; uint32_t coat; } walker[WALKERS];
    struct { int kind; double x, v, way, age; } rare;
};

struct skyline {                           /* the city from the side, as from a ferry that drifts past */
    double way;
    struct passer { double x, v, next; int cars; struct rgb paint; } train, plane, boat;
    double wonder;
    struct { int kind; double x, age; } rare;
};

struct jungle {
    double fall;                           /* where the water falls */
    struct { double from, to, age, next, dip; int flies, count; } flock;      /* they sit at `to`, or fly there */
    struct { int kind; double x, v, way, age, stay, next; } beast;
    struct { double x, way, next; } ape, snake;
    double fear, fright;                   /* something big is there: all others keep away from it */
    double strike, flash, chorus;          /* seconds until lightning, since it; how long the fireflies blink in time */
};

struct canopy {                            /* the jungle from above, with a river from left to right */
    double phase, village, next, soon;
    struct { double x, y, way, age; int count; } flight;  /* birds that cross in a V */
    struct { double x, way; } canoe;
    struct { double x, side, up; int away; } egret[5];    /* they stand on the bank, and rise when the canoe comes */
};

struct pavement {                          /* a street, seen from the other side of it */
    struct passerby { int kind, enters; double x, way, pace, step, stop, stay, door, patience; struct rgb coat, shade; } folk[FOLK];
    double next, soon, bus, bus_v, lost, lost_x;      /* lost: a balloon that got away, since when */
    int folks;
};

struct scene {
    int world, began, view, shapes, field;        /* field: this many screens. The first one is the largest */
    uint64_t seed, dice, stamp;
    double time, ticked, left, right, under, over;  /* how far the picture goes, in units */
    double hour, rain, wet, turn;          /* turn: seconds until the weather changes */
    int raining;
    /* box: its keys, which set the scale. whole: with the lights along its edge, which belong to its picture too */
    struct screen { struct box box; double unit, high, grain, x; int device; struct box whole; } screen[V4E_DEVICES];
    /* This frame */
    double grain, sun, night, dusk;
    const struct v4e *e;
    struct rgb top, low, tint, mood;
    struct shape shape[SCENE_SHAPES];
    struct { double x, power; struct rgb c; } lamp[24];
    int lamps;
    union { struct drive drive; struct yard yard; struct town town; struct skyline skyline; struct jungle jungle; struct canopy canopy; struct pavement pavement; };
};

/* ---- the painter ---- */

static double least(double a, double b) { return a < b ? a : b; }  /* fmin() and fmax() are calls, and this is done for every shape and light */
static double most(double a, double b) { return a > b ? a : b; }
static double toss(struct scene *s) { return chance(s->seed, ++s->dice, 201); }
static struct rgb hex(uint32_t c) { return unpack(c); }
static struct rgb fade(struct rgb a, struct rgb b, double t)  /* in the values as sent: for light on things that is close enough, and quick */
{
    t = clamp(t, 0, 1);
    return (struct rgb){a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t};
}
static struct rgb under(struct rgb c, struct rgb light) { return (struct rgb){least(1, c.r * light.r), least(1, c.g * light.g), least(1, c.b * light.b)}; }
static struct rgb plus(struct rgb c, struct rgb light, double k) { return (struct rgb){least(1, c.r + light.r * k), least(1, c.g + light.g * k), least(1, c.b + light.b * k)}; }

/* How much of the light at `p`, which is as wide as `grain`, lies between a and b. */
static double part(double p, double a, double b, double grain) { return clamp((least(b, p + grain / 2) - most(a, p - grain / 2)) / grain, 0, 1); }

static void put_shape(struct scene *s, struct shape p)
{
    int seen = s->view != V4E_FROM_ABOVE;  /* from above only what lies on a screen is worth a look at every light */
    for (int i = 0; i < s->field && !seen; i++) {
        const struct screen *k = &s->screen[i];
        const double x = (k->whole.left - s->screen[0].box.cx) / s->screen[0].unit, v = (s->screen[0].box.cy - k->whole.bottom) / s->screen[0].unit;
        seen = p.right > x - 3 && p.left < x + width_of(&k->whole) / s->screen[0].unit + 3 && p.high > v - 3 && p.low < v + height_of(&k->whole) / s->screen[0].unit + 3;
    }
    if (s->shapes < SCENE_SHAPES && p.a > .004 && p.right > s->left && p.left < s->right && (seen || !s->field))
        s->shape[s->shapes++] = p;
}
static void box(struct scene *s, double x0, double v0, double x1, double v1, struct rgb c, double a)
{
    put_shape(s, (struct shape){BOX, x0, x1, v0, v1, .x0 = x0, .v0 = v0, .x1 = x1, .v1 = v1, .c = c, .a = a});
}
static void disc(struct scene *s, double x, double v, double r, struct rgb c, double a, double flat)
{
    put_shape(s, (struct shape){DISC, x - r, x + r, v - r * flat, v + r * flat, .x0 = x, .v0 = v, .w = r, .v1 = flat, .c = c, .a = a});
}
static void line(struct scene *s, double x0, double v0, double x1, double v1, double w, struct rgb c, double a)
{
    put_shape(s, (struct shape){LINE, least(x0, x1) - w / 2, most(x0, x1) + w / 2, least(v0, v1) - w / 2, most(v0, v1) + w / 2,
                          .x0 = x0, .v0 = v0, .x1 = x1, .v1 = v1, .w = w, .c = c, .a = a});
}
static void gleam(struct scene *s, double x, double v, double wide, double high, struct rgb c, double a)  /* light that is added */
{
    put_shape(s, (struct shape){GLOW, x - 2.2 * wide, x + 2.2 * wide, v - 2.2 * high, v + 2.2 * high, .x0 = x, .v0 = v, .x1 = wide, .v1 = high, .c = c, .a = a});
}
static void every(struct scene *s, filler *f, double x0, double x1, double v0, double v1, double a)  /* a color for each place in here */
{
    put_shape(s, (struct shape){FILL, x0, x1, v0, v1, .fill = f, .a = a});
}
#define ALL -1e9, 1e9

static struct rgb shown(const struct scene *s, double x, double v, double grain)
{
    const double half = grain / 2;
    struct rgb c = {0};
    for (const struct shape *p = s->shape; p < s->shape + s->shapes; p++) {
        double k = 1;
        if (x + half <= p->left || x - half >= p->right || v + half <= p->low || v - half >= p->high)
            continue;
        switch (p->kind) {
        case BOX:
            k = part(v, p->v0, p->v1, grain) * part(x, p->x0, p->x1, grain);
            break;
        case DISC:
            k = clamp((p->w + half - hypot(x - p->x0, (v - p->v0) / p->v1)) / grain, 0, 1) * least(1, 2 * p->w / grain);
            break;
        case LINE: {
            const double dx = p->x1 - p->x0, dv = p->v1 - p->v0, t = clamp(((x - p->x0) * dx + (v - p->v0) * dv) / most(1e-9, dx * dx + dv * dv), 0, 1);
            k = clamp((p->w / 2 + half - hypot(x - p->x0 - t * dx, v - p->v0 - t * dv)) / grain, 0, 1) * least(1, p->w / grain);
            break;
        }
        case GLOW: {
            const double dx = (x - p->x0) / p->x1, dv = (v - p->v0) / p->v1, d = dx * dx + dv * dv;
            if (d < 5)
                c = plus(c, p->c, p->a * exp(-d));
            continue;
        }
        case FILL:
            p->fill(s, p, x, v, &c);
            continue;
        }
        if (k > 0)
            c = fade(c, p->c, k * p->a);
    }
    return c;
}

static double hill(double x, uint64_t seed)  /* 0 to 1, smooth, a bend about every unit */
{
    const double n = floor(x), a = chance(seed, whole(n), 202), b = chance(seed, whole(n + 1), 202);
    return a + (b - a) * smooth(x - n);
}

/* ---- the hour and the weather ---- */

static const struct { double hour; uint32_t top, low; } SKY[] = {
    {0, 0x030514, 0x0A1034}, {5, 0x060824, 0x281A46}, {6.5, 0x323C8C, 0xFF6E3C}, {8.5, 0x003CC8, 0x327DD7}, {16.5, 0x0037CD, 0x2D78D7},
    {18.5, 0x463296, 0xFF7828}, {20, 0x160E46, 0x781E5A}, {21.5, 0x030514, 0x0A1034}, {24, 0x030514, 0x0A1034}};

static void weather_tick(struct scene *s, double dt)
{
    static const double at[] = {0, 7.4, 12, 18.7, 23};
    const int hour = (int)s->e->look.value[V4E_HOUR], weather = (int)s->e->look.value[V4E_WEATHER];
    if (hour != ANY_HOUR)
        s->hour = at[hour];
    else
        s->hour = fmod(s->hour + dt * 24 / DAY, 24);
    s->turn -= dt;
    if (s->turn < 0) {
        s->raining = !s->raining;
        s->turn = s->raining ? 25 + 45 * toss(s) : 80 + 140 * toss(s);
    }
    const double wanted = weather == ANY_WEATHER ? s->raining : weather == RAINY;
    s->rain += (wanted - s->rain) * least(1, dt / 3);
    s->wet += (wanted - s->wet) * least(1, dt / (wanted > 0 ? 4 : 14));
}

static void set_sky(struct scene *s)
{
    int n = 1;
    while (s->hour > SKY[n].hour)
        n++;
    const double t = (s->hour - SKY[n - 1].hour) / (SKY[n].hour - SKY[n - 1].hour);
    s->sun = clamp(2.2 * sin((s->hour - 6) / 12 * PI) + .35, 0, 1);
    s->night = 1 - smooth((s->sun - .15) / .6);
    s->dusk = least(1, bump(s->hour - 18.6, 1) + bump(s->hour - 6.3, .9));
    const struct rgb gray = dim(hex(0x46505F), .25 + .75 * s->sun);
    s->top = fade(fade(hex(SKY[n - 1].top), hex(SKY[n].top), t), gray, .75 * s->rain);
    s->low = fade(fade(hex(SKY[n - 1].low), hex(SKY[n].low), t), gray, .75 * s->rain);
    s->tint = fade(fade((struct rgb){.2, .26, .52}, (struct rgb){1, 1, 1}, s->sun), (struct rgb){1, .66, .46}, .6 * s->dusk);
    s->tint = dim(s->tint, 1 - .3 * s->rain);
    s->lamps = 0;
}
static struct rgb day(const struct scene *s, uint32_t c, double k) { return under(dim(hex(c), k), s->tint); }  /* a thing in the light of the hour */

static void add_lamp(struct scene *s, double x, double power, struct rgb c)
{
    if (s->lamps < (int)(sizeof s->lamp / sizeof *s->lamp) && power > .01) {
        s->lamp[s->lamps].x = x;
        s->lamp[s->lamps].power = power;
        s->lamp[s->lamps++].c = c;
    }
}

static void paint_sky(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    (void)p, (void)x;
    *c = fade(s->low, s->top, (v - 1.5) / 4);
}
static void paint_rain(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const double column = floor(x - .4 * v), fall = s->time * 1.5 + v / 5 + chance(s->seed, whole(column), 203), at = wrap(fall);
    if (chance(s->seed ^ whole(column), whole(fall), 204) < .55)
        *c = fade(*c, hex(0x9AC0E6), .5 * p->a * smooth(1 - fabs(at - .5) * 6));
}
static void paint_splashes(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)  /* rain, seen from above */
{
    const uint64_t cell = hash(s->seed, whole(x), whole(v + 100));
    const double beat = s->time * (.5 + .5 * chance(cell, 0, 0)) + chance(cell, 1, 0);
    if (chance(cell, whole(beat), 2) < .6)
        *c = fade(*c, hex(0xAAC8EB), .6 * p->a * smooth(1 - fabs(wrap(beat) - .3) * 5));
}

/* Stars, moon, sun and clouds. `s->time` moves the clouds, `way` what one passes. */
static void draw_sky(struct scene *s, double way)
{
    const double clear = 1 - s->rain;
    every(s, paint_sky, ALL, ALL, 1);
    for (uint64_t i = 0; s->night > 0 && i < 40; i++) {
        const double x = s->left + (s->right - s->left) * chance(s->seed, i, 205), v = 2.6 + 2.6 * chance(s->seed, i, 206);
        box(s, x - .3, v - .3, x + .3, v + .3, hex(0xB4BEDC), s->night * clear * (.35 + .5 * chance(s->seed, i, 207)) *
            (.75 + .25 * sin(s->time * (.5 + chance(s->seed, i, 208)) + 9 * chance(s->seed, i, 209))));
    }
    if (s->night > 0) {
        const double t = wrap((s->hour - 18) / 12), x = 9.5 - 14 * t, v = 3.4 + 1.3 * sin(PI * t);  /* rises at six in the evening */
        disc(s, x, v, .7, hex(0xEBEBC8), s->night * clear, 1);
        gleam(s, x, v, 2.2, 1.6, hex(0x1E2232), s->night * clear);
    }
    if (s->sun > .2) {
        const double t = (s->hour - 6) / 12, x = 9 - 18 * t, v = 1.9 + 3 * sin(PI * clamp(t, 0, 1));
        disc(s, x, v, .8, fade(hex(0xFF781E), hex(0xFFE678), s->sun), clamp(2 * s->sun, 0, 1) * clear, 1);
        gleam(s, x, v, 3, 2, hex(0x5A320A), .6 * clear);
    }
    const double drift = way + .12 * s->time;
    for (double n = floor((drift + s->left) / 7) - 1; n <= (drift + s->right) / 7; n++)
        if (chance(s->seed, whole(n), 210) < .55 + .4 * s->rain)
            disc(s, n * 7 - drift + 4 * chance(s->seed, whole(n), 211), 4.5 + .6 * chance(s->seed, whole(n), 212), .7 + .6 * chance(s->seed, whole(n), 213),
                 fade(s->low, day(s, 0xFFFFFF, 1), .6), .7, .5);
}

/* ---- the car, seen from the side ---- */

enum { TOWN, FIELDS, FOREST, COAST, BRIDGE, TUNNEL, LEGS };
enum { NOTHING, TRAIN, PLANE, BALLOON, METEOR };

/* A part of a layer that moves by `p` for every unit the car does belongs to the leg which begins there. All layers meet at the car. */
static const struct leg *leg_of(const struct drive *d, double x, double p)
{
    int n = 0;
    for (int i = 1; i < d->legs; i++)
        if (p * (d->s - d->leg[i].from) + x - d->at > 0)
            n = i;
    return &d->leg[n];
}
static int leg_at(const struct drive *d, double x, double p) { return leg_of(d, x, p)->kind; }
static double leg_share(const struct drive *d, double x, double p, unsigned kinds, double soft)
{
    double sum = 0, here = 1;
    for (int i = 0; i < d->legs; i++) {
        const double next = i + 1 < d->legs ? clamp((p * (d->s - d->leg[i + 1].from) + x - d->at) / soft + .5, 0, 1) : 0;
        sum += (kinds >> d->leg[i].kind & 1) * (here - next);
        here = next;
    }
    return clamp(sum, 0, 1);
}

/* The same colors for every place where a layer shows one of these kinds. */
static void every_leg(struct scene *s, filler *f, double p, unsigned kinds, double soft, double v0, double v1, double a)
{
    const struct drive *d = &s->drive;
    for (int i = 0; i < d->legs; i++)
        if (kinds >> d->leg[i].kind & 1) {
            const double x0 = i ? d->at + p * (d->leg[i].from - d->s) - soft / 2 : -1e9;
            int last = i;
            while (last + 1 < d->legs && kinds >> d->leg[last + 1].kind & 1)
                last++;
            every(s, f, x0, last + 1 < d->legs ? d->at + p * (d->leg[last + 1].from - d->s) + soft / 2 : 1e9, v0, v1, a);
            i = last;
        }
}

static struct leg new_leg(struct scene *s, double from, int kind)
{
    static const uint32_t crops[] = {0x46961E, 0x46961E, 0xB48C14, 0x6E46B4, 0xA0A028};  /* grass, wheat, lavender, rape */
    static const uint32_t lamps[] = {0xFF8C1E, 0xFF8C1E, 0xDCE6FF, 0xFFD246, 0x6EE6BE};  /* every tunnel has its own light */
    return (struct leg){from, kind, (kind == TUNNEL ? lamps : crops)[(int)(5 * toss(s))]};
}
static void more_road(struct scene *s)
{
    struct drive *d = &s->drive;
    while (d->legs > 2 && d->leg[1].from < d->s - 150) {
        memmove(d->leg, d->leg + 1, sizeof d->leg - sizeof *d->leg);
        d->legs--;
    }
    while (d->legs < 8 && d->leg[d->legs - 1].from < d->s + 150) {
        const struct leg last = d->leg[d->legs - 1];
        int kind = (int)(LEGS * toss(s)), known = 1;
        while (known) {
            known = kind == TUNNEL && last.kind == BRIDGE;
            for (int i = d->legs > 3 ? d->legs - 3 : 0; i < d->legs; i++)
                known |= d->leg[i].kind == kind;
            kind = known ? (kind + 1) % LEGS : kind;
        }
        d->leg[d->legs++] = new_leg(s, last.from + (last.kind == TUNNEL ? 70 : last.kind == BRIDGE ? 120 : 190) * (.8 + .6 * toss(s)), kind);
    }
}

static void begin_drive(struct scene *s)
{
    struct drive *d = &s->drive;
    *d = (struct drive){.v = 5, .factor = 1, .change = 5, .next = 3, .stop = 50 + 60 * toss(s), .red = 1, .wonder = 40 + 60 * toss(s), .legs = 1};
    d->leg[0] = new_leg(s, -90 * toss(s), (int)(LEGS * toss(s)));
    more_road(s);
}

static struct rgb any_paint(struct scene *s)
{
    const uint32_t count = s->e->look.count;
    return s->e->color[(uint32_t)(toss(s) * count) % count];
}

static void pass_by(struct scene *s, double dt)  /* from the side: they come toward the car or overtake it */
{
    struct drive *d = &s->drive;
    const double edge = most(-s->left, s->right) + 6, much = s->e->look.value[V4E_DENSITY];
    if ((d->next -= dt) < 0 && much > 0) {
        d->next = (2 + 9 * toss(s)) / (.2 + 1.3 * much);
        const int comes = toss(s) < .7;
        const double speed = toss(s);
        const struct other one = {comes ? edge : -edge, comes ? -6 - 3 * speed : d->v + 1.6 + 1.6 * speed, any_paint(s), toss(s) < .22};
        if (d->others < (int)(sizeof d->other / sizeof *d->other))
            d->other[d->others++] = one;
    }
    for (int i = 0; i < d->others; i++) {
        d->other[i].x += (d->other[i].v - d->v) * dt;
        if (fabs(d->other[i].x) > edge + 1)
            d->other[i--] = d->other[--d->others];
    }
}

static void meet(struct scene *s, double dt)  /* from behind: they come on the left lane, and slow ones ahead are overtaken if it is free */
{
    struct drive *d = &s->drive;
    const double much = s->e->look.value[V4E_DENSITY];
    int slow = 0, comes = 0;
    if ((d->round -= dt) < 0) {
        d->bends = toss(s) < .75 ? 2.2 * toss(s) - 1.1 : 0;
        d->round = 3 + 6 * toss(s);
    }
    d->bend += (d->bends * (leg_at(d, d->at, 1) == TUNNEL ? .3 : 1) - d->bend) * least(1, .7 * dt) * least(1, d->v / 4);
    d->look -= .12 * d->bend * d->v * dt;
    for (int i = 0; i < d->others; i++)
        slow += d->other[i].v > 0;
    if ((d->next -= dt) < 0 && much > 0) {
        d->next = (2 + 8 * toss(s)) / (.2 + 1.3 * much);
        const int away = toss(s) < .35;
        const struct other one = {away ? 80 : 95, away ? .5 * d->v + 1 : -7 - 3 * toss(s), any_paint(s), toss(s) < .2};
        if (d->others < (int)(sizeof d->other / sizeof *d->other) && !(away && slow))
            d->other[d->others++] = one;
    }
    slow = 0;
    for (int i = 0; i < d->others; i++) {
        const struct other *o = &d->other[i];
        d->other[i].x += (o->v - d->v) * dt;
        slow |= o->v > 0 && o->x > -4 && o->x < 16;
        comes |= o->v < 0 && o->x > -2 && o->x < 45;
    }
    for (int i = 0; i < d->others; i++) {
        const struct other *o = &d->other[i];
        if (o->v > 0 && comes && d->lane > -.5 && o->x > 0 && o->x < 12)
            d->v = most(least(o->v, d->v), d->v - 5 * dt);  /* it has to wait */
        if (o->x < -8 || o->x > 120)
            d->other[i--] = d->other[--d->others];
    }
    d->lane += ((slow && (!comes || d->lane < -.5) ? -1 : 0) - d->lane) * least(1, 1.4 * dt);
}

static void drive_tick(struct scene *s, double dt)
{
    static const double usual[LEGS] = {4.6, 7, 6, 7, 6.6, 6.6};
    struct drive *d = &s->drive;
    more_road(s);
    d->at = width_of(&s->screen[0].box) / s->screen[0].unit < 16 ? 0 : -3;
    if ((d->change -= dt) < 0) {
        d->factor = .72 + .5 * toss(s);
        d->change = 4 + 9 * toss(s);
    }
    double want = usual[leg_at(d, d->at, 1)] * d->factor;
    const double far = d->stop - d->s - 6.6;  /* from the nose to the line */
    if (far < -14) {
        d->stop = d->s + 60 + 140 * toss(s);
        d->red = toss(s) < .75;
        d->wait = 2.5 + 3.5 * toss(s);
    }
    const int there = leg_at(d, d->at + d->stop - d->s, 1);
    if (far > 14 && far < 100 && (there == TUNNEL || there == BRIDGE))  /* no traffic lights there */
        d->stop += 25;
    if (d->red && far > -1.5) {
        want = least(want, far < .5 ? 0 : sqrt(4.6 * far));
        if (d->v < .15 && far < 1.5 && (d->wait -= dt) < 0)
            d->red = 0;
    }
    d->a += (clamp((want - d->v) * 1.6, -5, 2.4) - d->a) * least(1, 5 * dt);
    d->v = want <= 0 && d->v < .3 ? 0 : most(0, d->v + d->a * dt);
    d->s += d->v * dt;
    d->sway += ((d->a * .085 - d->pitch) * 60 - 5 * d->sway) * dt;  /* a spring that overshoots a little */
    d->pitch += d->sway * dt;
    d->brake += ((d->a < -.8 || d->v < .2) - d->brake) * least(1, 8 * dt);

    s->view == V4E_FROM_THE_SIDE ? pass_by(s, dt) : meet(s, dt);
    const double edge = most(-s->left, s->right) + 6, much = s->e->look.value[V4E_DENSITY];
    if (d->rare.kind) {
        d->rare.age += dt;
        d->rare.x += (d->rare.v - (d->rare.kind == TRAIN ? .5 : .03) * d->v) * dt;
        if (d->rare.age > 90 || fabs(d->rare.x) > edge + 40)
            d->rare.kind = NOTHING;
    } else if ((d->wonder -= dt) < 0) {  /* something one does not see every minute */
        const int leg = leg_at(d, d->at, 1), dark = s->night > .5, open = s->rain < .3;
        const double which = toss(s), way = toss(s) < .5 ? -1 : 1;
        d->wonder = (50 + 130 * toss(s)) / (.4 + 1.2 * much);
        d->rare.age = 0;
        d->rare.y = toss(s);
        d->rare.v = 0;
        if (which < .45 && leg != TUNNEL && leg != TOWN)
            d->rare.kind = TRAIN, d->rare.v = way > 0 ? 7 : -3, d->rare.x = way > 0 ? -edge - 34 : edge + 34;
        else if (which < .7 && open)
            d->rare.kind = PLANE, d->rare.v = 2.2 * way, d->rare.x = -way * edge;
        else if (open)
            d->rare.kind = dark ? METEOR : BALLOON, d->rare.v = dark ? 0 : -.35, d->rare.x = dark ? -6 + 14 * toss(s) : s->right * .8;
    }
}

static void paint_far(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const struct drive *d = &s->drive;
    const double sea = leg_share(d, x, .12, 1u << COAST | 1u << BRIDGE, 5), town = leg_share(d, x, .12, 1u << TOWN | 1u << TUNNEL, 5);
    const double high = 2.1 + 1.9 * hill((.12 * d->s + x) * .22, s->seed + 1) * (1 - sea) * (1 - .6 * town) - .9 * sea;
    (void)p;
    *c = fade(*c, fade(s->low, day(s, 0x285F69, 1), .75), high - v + .5);
}
static void paint_water(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const struct drive *d = &s->drive;
    const double k = leg_share(d, x, .5, 1u << COAST | 1u << BRIDGE, 4) * clamp(3.25 - v, 0, 1);
    (void)p;
    if (k <= 0)
        return;
    *c = fade(*c, day(s, 0x005F96, 1), k);
    *c = fade(*c, fade(day(s, 0x96E1EB, 1), s->low, .3), k * clamp(4 * noise(.7 * x + .1 * d->s, 1.3 * v, .8 * s->time, s->seed) - 2.5, 0, 1));
}
static void paint_fields(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const struct drive *d = &s->drive;
    const double k = leg_share(d, x, .45, 1u << FIELDS, 3);
    (void)p;
    if (k > 0)
        *c = fade(*c, day(s, leg_of(d, x, .45)->crop, 1), k * clamp(2.2 + hill((.45 * d->s + x) * .3, s->seed + 2) - v, 0, 1));
}
static void paint_shade(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    (void)p;
    *c = fade(*c, day(s, 0x062A10, 1), leg_share(&s->drive, x, .7, 1u << FOREST, 3) * (fabs(v - 2.4) > 1.2 ? .85 : .35));
}
static void paint_leaves(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const struct drive *d = &s->drive;
    const double leaf = noise(.55 * x + .4 * d->s, .8 * v, .5 * s->time, s->seed + 3);
    (void)p;
    *c = fade(*c, fade(day(s, 0x0A3C12, 1), day(s, 0x5AAA28, 1), 2.2 * leaf - .6), leg_share(d, x, .7, 1u << FOREST, 3) * clamp(v - 3.3, 0, 1));
}
static void paint_ground(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    static const uint32_t ground[LEGS] = {0x4A4846, 0x3C6E19, 0x123210, 0xC8A55F, 0x2D2D37, 0x1E1814};
    const struct drive *d = &s->drive;
    (void)p;
    const struct leg *leg = leg_of(d, x, 1);
    *c = fade(*c, leg->kind == FIELDS ? day(s, leg->crop, .7) : day(s, ground[leg->kind], 1), part(v, .55, 1.5, 1));
}
static void paint_bridge(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const struct drive *d = &s->drive;
    (void)p;
    const double k = leg_share(d, x, 1, 1u << BRIDGE, .6), u = wrap((d->s + x) / 26), cable = 1.9 + 3.3 * (2 * u - 1) * (2 * u - 1);  /* it hangs from tower to tower */
    *c = fade(*c, day(s, 0xE13C19, .7), .7 * k * part(v, 1.1, 1.6, 1));
    *c = fade(*c, fade(day(s, 0xE13C19, 1), hex(0xFF963C), .55 * s->night), k * clamp(.85 - .8 * fabs(v - cable), 0, 1));
    *c = fade(*c, day(s, 0xE13C19, 1), k * clamp(1.1 - 26 * least(u, 1 - u), 0, 1));
}
static void paint_road(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    (void)p, (void)x;
    *c = fade(*c, day(s, 0x282932, 1), .9 * part(v, -9, 1.35, 1));
}
static void paint_tunnel(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const double k = leg_share(&s->drive, x, 1, 1u << TUNNEL, 1);
    (void)p;
    if (k <= 0)
        return;
    const struct rgb lamp = hex(leg_of(&s->drive, x, 1)->crop);
    *c = fade(*c, dim(lamp, .1), k * clamp(v - 1.2, 0, 1));
    *c = fade(*c, dim(lamp, .21), k * part(v, 2.4, 3.2, 1));
    *c = fade(*c, hex(0x16110F), .7 * k * clamp(1.5 - v, 0, 1));
}

/* Walks over the things of a layer that stand `wide` apart and are in the picture. */
#define EACH_SLOT(n, x, s, p, wide, more) \
    for (double n = floor(((p) * (s)->drive.s + (s)->left - (more)) / (wide)), x; x = n * (wide) - (p) * (s)->drive.s, x < (s)->right + (more); n++)
#define PICK(n, what) chance(s->seed, whole(n), what)

static void draw_car(struct scene *s, double x, double v, struct rgb paint, double light, double lift, double nose, double wheel, double dark, int lorry)
{
    /* A body of six keys, a dark window, two wheels; the light on it is `light`. `nose`: how far it is up in front */
#define LIFT(at) (v + lift + nose * (at) / 3)
    const struct rgb warm = fade(dim(paint, .58 + .42 * (1 - dark)), (struct rgb){least(1, paint.r + .25), least(1, paint.g + .15), least(1, paint.b + .05)}, .75 * light);
    box(s, x - 3.4, v + .1, x + 3.4, v + .75, hex(0x040406), .75);
    if (lorry)
        box(s, x - 3, LIFT(-1) + 1.4, x + 1.6, LIFT(0) + 4.1, warm, 1);
    else
        box(s, x - 2, LIFT(-1) + 2.4, x + 1.9, LIFT(0) + 3.42, dim(warm, .8), 1);
    if (!lorry)
        box(s, x - 1.3, LIFT(-1) + 2.3, x + 1.1, LIFT(0) + 3.4, plus(fade(hex(0x080E1A), hex(0x1E222E), dark), hex(0xFFBE64), .35 * light), 1);
    for (int i = -3; i < 3; i++) {
        box(s, x + i, LIFT(i + .5) + 1.45, x + i + 1, LIFT(i + .5) + 2.45, warm, 1);
        box(s, x + i, v + .8, x + i + 1, LIFT(i + .5) + 1.5, dim(warm, .28), 1);
    }
    for (int i = -1; i < 2; i += 2) {
        disc(s, x + 2 * i, v + .95, .95, hex(0x060608), 1, 1);
        disc(s, x + 2 * i, v + .95, .7, hex(0x787C87), .5 + .4 * light, 1);
        disc(s, x + 2 * i + .5 * cos(wheel), v + .95 - .5 * sin(wheel), .45, hex(0xE1E6F0), .9, 1);
    }
#undef LIFT
}

static void draw_side(struct scene *s, double ahead)
{
    struct drive *d = &s->drive;
    const struct drive kept = *d;  /* the moment between two steps */
    const struct rgb warm = hex(0xFFAA50), white = hex(0xFFF5CD);
    d->s += d->v * ahead;
    for (int i = 0; i < d->others; i++)
        d->other[i].x += (d->other[i].v - d->v) * ahead;
    d->rare.x += (d->rare.v - (d->rare.kind == TRAIN ? .5 : .03) * d->v) * ahead;

    draw_sky(s, .05 * d->s);
    const double inside = leg_share(d, d->at, 1, 1u << TUNNEL, 2), dark = most(s->night, inside);
    if (d->rare.kind == PLANE) {
        const double x = d->rare.x, v = 4.2 + .8 * d->rare.y;
        box(s, x - .8, v - .3, x + .8, v + .3, day(s, 0xF0F0F5, 1), .8);
        gleam(s, x, v, .8, .8, hex(0xFF2814), pow(wave01(s->time * .9), 4));
        for (int i = 1; i < 5 && !s->night; i++)
            box(s, x - (d->rare.v > 0 ? 1.3 : -1.3) * i - .7, v - .2, x - (d->rare.v > 0 ? 1.3 : -1.3) * i + .7, v + .2, hex(0xE6EBF5), .5 - .1 * i);
    } else if (d->rare.kind == BALLOON) {
        const double x = d->rare.x, v = 3.9 + .5 * sin(.3 * s->time);
        disc(s, x, v, 1.25, day(s, 0xFF5014, 1), 1, 1);
        box(s, x - .4, v - 1.2, x + .4, v + 1.2, day(s, 0xFFDC28, 1), 1);
        box(s, x - .4, v - 2.1, x + .4, v - 1.6, day(s, 0x78461E, 1), 1);
    } else if (d->rare.kind == METEOR && d->rare.age < 1.6) {
        const double u = d->rare.age / 1.6, x = d->rare.x + 9 * u, v = 5.3 - 2 * u;
        line(s, x - 3 * smooth(3 * u), v + .7 * smooth(3 * u), x, v, .7, hex(0xDCE6FF), 1 - u * u);
    }
    every(s, paint_far, ALL, -1e9, 4.6, 1);
    EACH_SLOT(n, x, s, .2, 1.9, 2)
        if (leg_at(d, x, .2) == TOWN && PICK(n, 220) < .7) {
            const double high = 2.2 + 2.4 * PICK(n, 221);
            box(s, x, 1, x + 1.5, high, fade(s->low, day(s, 0x464B64, 1), .7), 1);
            box(s, x + .2, high - 1.4, x + 1.1, high - .5, hex(0xFFBE5A), .5 * s->night * (PICK(n, 222) < .6));
        }
    every_leg(s, paint_water, .5, 1u << COAST | 1u << BRIDGE, 4, -1e9, 3.25, 1);
    EACH_SLOT(n, x, s, .16, 13, 2)
        if ((leg_at(d, x, .16) == COAST || leg_at(d, x, .16) == BRIDGE) && PICK(n, 223) < .6) {  /* a sailing boat */
            box(s, x - .5, 2.5, x + .5, 4, day(s, 0xFAFAF5, .9), .9);
            box(s, x - .9, 2, x + .9, 2.6, day(s, 0xBE3C28, 1), 1);
        }
    every_leg(s, paint_fields, .45, 1u << FIELDS, 3, -1e9, 3.2, 1);
    if (d->rare.kind == TRAIN)
        for (int i = 0; i < 30; i++) {
            const double x = d->rare.x - 15 + i, there = leg_share(d, x, 1, 1u << TUNNEL, 1);
            box(s, x + .06 * (i % 5 == 0), 1.5, x + 1 - .06 * (i % 5 == 4), 2.6, i % 5 == 0 ? day(s, 0x28283C, 1) : fade(day(s, 0xC8D2DC, 1), hex(0xFFD282), .8 * s->night), 1 - there);
            box(s, x, 2.5, x + 1, 3, day(s, 0xB41E28, 1), .8 * (1 - there));
        }
    EACH_SLOT(n, x, s, .45, 8.5, 3) {
        if (leg_at(d, x, .45) != FIELDS)
            continue;
        if (PICK(n, 224) < .4) {
            const double turn = 1.9 * s->time + 6 * PICK(n, 225);
            line(s, x, 1.6, x, 4.2, .5, day(s, 0xE1E6EB, 1), 1);
            for (int i = 0; i < 3; i++)
                line(s, x, 4.2, x + 1.7 * cos(turn + i * 2.0944), 4.2 + 1.7 * sin(turn + i * 2.0944), .5, day(s, 0xF5F5FA, 1), 1);
        } else {
            box(s, x - .2, 1.3, x + .2, 2.6, day(s, 0x5A3719, 1), 1);
            disc(s, x, 3.1, 1.2, day(s, 0x1E7819, 1), 1, 1);
        }
    }
    static const uint32_t walls[] = {0xD23C19, 0xE69628, 0xC8BEAA, 0xC83C5A, 0x3C8278};
    EACH_SLOT(n, x, s, .5, 4.6, 5) {
        if (leg_at(d, x + 2, .5) != TOWN)
            continue;
        const double wide = 3.2 + 1.2 * PICK(n, 226), high = 2.9 + 1.9 * PICK(n, 227);
        box(s, x, .8, x + wide, high, day(s, walls[(int)(5 * PICK(n, 228))], .85), 1);
        box(s, x - .1, high - .25, x + wide + .1, high + .35, day(s, 0x6E2823, 1), 1);
        for (int i = 0; i < 4; i++)
            if (1.35 * (i >> 1) + 2.2 < high)
                box(s, x + .5 + 1.5 * (i & 1), 1.5 + 1.35 * (i >> 1), x + 1.4 + 1.5 * (i & 1), 2.4 + 1.35 * (i >> 1),
                    fade(day(s, 0x19233C, 1), hex(0xFFBE46), s->night * (chance(hash(s->seed, whole(n), 229), (uint64_t)i, 0) < .65)), 1);
    }
    every_leg(s, paint_shade, .7, 1u << FOREST, 3, ALL, 1);
    EACH_SLOT(n, x, s, .7, 3.7, 2)
        if (leg_at(d, x, .7) == FOREST)
            box(s, x - .35, .8, x + .35 + .3 * PICK(n, 230), 4.4, day(s, 0x5F3A1C, 1), .9);
    every_leg(s, paint_leaves, .7, 1u << FOREST, 3, 3.3, 1e9, 1);
    every(s, paint_ground, ALL, .05, 2, 1);
    every_leg(s, paint_bridge, 1, 1u << BRIDGE, .6, ALL, 1);

    EACH_SLOT(n, x, s, 1, 11.3, 6) {
        const int leg = leg_at(d, x, 1);
        if (leg != TOWN && leg != BRIDGE && leg != COAST && !(leg == FIELDS && PICK(n, 231) < .3))
            continue;
        box(s, x - .2, .9, x + .2, 4.7, day(s, 0x787882, .8), 1);
        box(s, x - .7, 4.5, x + .7, 5.3, fade(day(s, 0x96969B, 1), hex(0xFFD796), s->night), 1);
        add_lamp(s, x, s->night, warm);
    }
    EACH_SLOT(n, x, s, 1, 9.1, 3) {
        const int leg = leg_at(d, x, 1);
        if (leg == COAST && PICK(n, 232) < .5) {  /* a palm */
            line(s, x, .9, x + .6, 3.6, .6, day(s, 0x82552D, 1), 1);
            for (int i = 0; i < 5; i++) {
                const double a = -.35 + .96 * i;
                line(s, x + .6, 3.7, x + .6 + 1.7 * cos(a), 3.7 + 1.1 * sin(a) + .25 * sin(1.3 * s->time + n), .6, day(s, 0x198C32, 1), 1);
            }
        } else if (leg == FIELDS && PICK(n, 232) < .7)
            disc(s, x, 1.2, .7, day(s, 0x287D1E, 1), 1, 1);
    }
    every(s, paint_road, ALL, -1e9, 1.85, 1);
    EACH_SLOT(n, x, s, 1, 5.4, 3)
        box(s, x, -.45, x + 2.3, .35, day(s, 0x96968C, 1 + .8 * s->night), .85);

    const double stop = d->at + d->stop - d->s, glare = d->red ? 4.95 : 3.85;
    if (fabs(stop) < WIDEST) {
        const struct rgb c = hex(d->red ? 0xFF0A00 : 0x00E63C);
        box(s, stop - .25, .9, stop + .25, 3.6, day(s, 0x5A5A5F, 1), 1);
        box(s, stop - .7, 3.3, stop + .7, 5.4, hex(0x08080A), 1);
        box(s, stop - .6, glare - .5, stop + .6, glare + .5, c, 1);
        gleam(s, stop, glare, 1.6, 1.2, c, .35);
    }
    every_leg(s, paint_tunnel, 1, 1u << TUNNEL, 1, ALL, 1);
    for (int i = 1; i < d->legs; i++)
        if (d->leg[i].kind == TUNNEL || d->leg[i - 1].kind == TUNNEL) {
            const double x = d->at + d->leg[i].from - d->s;
            box(s, x - .6, .9, x + .6, 5.6, day(s, 0x968C7D, 1), 1);
        }
    EACH_SLOT(n, x, s, 1, 7.5, 5)
        if (leg_at(d, x - 2, 1) == TUNNEL && leg_at(d, x + 2, 1) == TUNNEL) {
            box(s, x - .8, 4.4, x + .8, 5.5, hex(leg_of(d, x, 1)->crop), 1);
            add_lamp(s, x, 1, hex(leg_of(d, x, 1)->crop));
        }
    double light = 0;
    for (int i = 0; i < s->lamps; i++) {
        gleam(s, s->lamp[i].x, 4.7, 2, 1.6, s->lamp[i].c, .45 * s->lamp[i].power);
        gleam(s, s->lamp[i].x, .3, 2.2, 1.2, s->lamp[i].c, (.3 + .25 * s->wet) * s->lamp[i].power);
        light = most(light, s->lamp[i].power * bump(s->lamp[i].x - d->at, 1.7));
    }

    for (int i = 0; i < d->others; i++) {  /* on the farther lane, so behind the car */
        const struct other *o = &d->other[i];
        const double way = o->v > 0 ? 1 : -1, half = o->lorry ? 4.2 : 2.6, x = d->at + o->x, k = .35 + .65 * (1 - dark);
        box(s, x - half, 1.5, x + half, o->lorry ? 4.1 : 2.5, dim(o->paint, k), 1);
        if (!o->lorry)
            box(s, x - 1.3, 2.4, x + 1.3, 3.2, dim(o->paint, .6 * k), 1);
        disc(s, x - half + .9, 1.2, .5, hex(0x0C0C0E), 1, 1);
        disc(s, x + half - .9, 1.2, .5, hex(0x0C0C0E), 1, 1);
        box(s, x + way * half - .45, 1.5, x + way * half + .45, 2.4, hex(0xFFFAE1), 1);
        box(s, x - way * half - .4, 1.5, x - way * half + .4, 2.4, hex(0xC80A00), 1);
        gleam(s, x + way * (half + 1.6), 1.5, 1.8, .8, white, .5 * dark);
    }

    const double hop = .05 * sin(2.1 * d->s) * least(1, d->v / 4);
    draw_car(s, d->at, 0, unpack((uint32_t)s->e->look.value[V4E_PAINT]), light, hop, d->pitch, -.8 * d->s, dark, 0);
    box(s, d->at + 2.5, 1.45 + hop + d->pitch, d->at + 3.4, 2.45 + hop + d->pitch, hex(0xFFFAE1), 1);
    box(s, d->at - 3.4, 1.45 + hop - d->pitch, d->at - 2.6, 2.45 + hop - d->pitch, fade(hex(0x820500), hex(0xFF0A00), d->brake), 1);
    gleam(s, d->at - 3.7, 1.6, 1.6, .9, hex(0xFF0000), .4 * d->brake);
    for (int i = 0; i < 4; i++)
        gleam(s, d->at + 4.3 + 1.7 * i, 1.4 + d->pitch * (1 + .5 * i), 1.4, .75, white, dark * (.75 - .18 * i));
    if (s->rain > .02)
        every(s, paint_rain, ALL, ALL, s->rain * (1 - inside));
    s->mood = fade(fade(s->low, s->top, .35), hex(0x23170F), .8 * inside);
    *d = kept;
}

/* What the scene throws on lights that show no picture. `flat`: such a light lies near, so it also sees the car itself. */
static struct rgb cast_side(const struct scene *s, double x, double v, int flat)
{
    const struct drive *d = &s->drive;
    (void)v;
    const double dark = most(s->night, leg_share(d, d->at, 1, 1u << TUNNEL, 2));
    struct rgb c = dim(s->mood, .75);
    for (int i = 0; i < s->lamps; i++)
        c = plus(c, s->lamp[i].c, .6 * s->lamp[i].power * exp(-pow((x - s->lamp[i].x) / 2.8, 2)));
    if (flat && s->view == V4E_FROM_THE_SIDE) {
        c = plus(c, unpack((uint32_t)s->e->look.value[V4E_PAINT]), .35 * exp(-pow((x - d->at) / 2.6, 2)));
        c = plus(c, hex(0xFFF5CD), .5 * dark * exp(-pow((x - d->at - 6) / 3, 2)));
        c = plus(c, hex(0xFF0000), .8 * d->brake * exp(-pow((x - d->at + 4.5) / 2, 2)));
    }
    return c;
}

/* ---- the car, seen from behind ---- */

#define HORIZON 3.6
#define EYE 3.75  /* how far the road lies below the eye */

/* Where a thing stands that is `far` ahead and `beside` the middle of the road; `z`: by how much it looks smaller. */
static double bend_at(const struct drive *d, double z) { return d->at + 9 * d->bend * (1 - 1 / z) * (1 - 1 / z); }
static void stands(const struct drive *d, double far, double beside, double *x, double *v, double *z)
{
    *z = 1 + most(far, -4) / 6;
    *x = bend_at(d, *z) + beside / *z;
    *v = HORIZON - EYE / *z;
}

static void paint_country(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    static const uint32_t ground[LEGS] = {0x32282C, 0, 0x063C0E, 0xC89646, 0, 0x1E1610}, hills[LEGS] = {0x3C3E55, 0x285F5A, 0x084619, 0, 0, 0x285F5A};
    const struct drive *d = &s->drive;
    const int there = leg_at(d, d->at + 25, 1);
    const double deep = HORIZON - v, on = clamp(deep + .5, 0, 1);
    (void)p;
    if (hills[there])
        *c = fade(*c, fade(s->low, day(s, hills[there], 1), .8), HORIZON + .6 + 1.5 * hill((x - d->look) * .3, s->seed + 1) - v);
    if (on <= 0)
        return;
    const double z = EYE / most(deep, .3), far = (z - 1) * 6, side = (x - bend_at(d, z)) * z, bright = 1 + .5 * s->night;
    const struct leg *leg = leg_of(d, d->at + clamp(far - 3, 0, 100), 1);
    if (leg->kind == BRIDGE || (leg->kind == COAST && side < -8.5)) {  /* the sea, on the left */
        *c = fade(*c, day(s, 0x005096, 1), on);
        *c = fade(*c, day(s, 0x96E1EB, 1), on * clamp(4 * noise(.8 * (x - d->look), 1.6 * v, s->time, s->seed) - 2.6, 0, .7));
    } else {
        const double stripe = smooth(4 * fabs(wrap((d->s + far) / 18) - .5) - .5);  /* something on the ground that comes nearer */
        *c = fade(*c, day(s, leg->kind == FIELDS ? leg->crop : ground[leg->kind], bright * (.75 + .3 * stripe) * (leg->kind == FIELDS ? .8 : 1)), on);
    }
    if (leg->kind == BRIDGE)
        *c = fade(*c, day(s, 0xE13C19, 1), on * clamp(1.15 - fabs(fabs(side) - 8.5) / z, 0, 1));
    *c = fade(*c, day(s, 0x3A3C4A, bright), on * clamp((6.6 - fabs(side)) / z + .5, 0, 1));
    *c = fade(*c, day(s, 0xE1E1D7, 1 + .6 * s->night), on * clamp(1.15 - fabs(fabs(side) - 6.3) / z, 0, 1));
    const double dash = z < 4 ? clamp(8 * fabs(wrap((d->s + far) / 13) - .5) - 1.2, 0, 1) : .3;
    *c = fade(*c, day(s, 0xFFFAE1, 1 + s->night), on * dash * clamp(1.1 - fabs(side) / z, 0, 1));
    const double dark = most(s->night, leg_share(d, d->at, 1, 1u << TUNNEL, 2)), off = (side - 3 - 6 * d->lane) / (1.2 + .8 * z), deeper = (z - 2.1) / 1.1;
    *c = plus(*c, hex(0xFFF0BE), .55 * dark * on * exp(-off * off - deeper * deeper));
}
static void paint_tube(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const double deep = HORIZON - v, z = EYE / most(deep, .3), side = fabs(x - bend_at(&s->drive, z)) * z;
    *c = fade(*c, dim(p->c, .1), p->a * clamp(.9 - deep, 0, 1));
    *c = fade(*c, dim(p->c, .21), p->a * clamp(side * .53 - 4, 0, 1) * clamp(deep + .5, 0, 1));
}

static void draw_behind(struct scene *s, double ahead)
{
    static const uint32_t walls[] = {0xD23214, 0xF08C14, 0x5A6EC8, 0xC83264, 0x288C78};
    struct drive *d = &s->drive;
    const struct drive kept = *d;
    const struct rgb warm = hex(0xFFAA50), white = hex(0xFFF5CD);
    double x, v, z;
    d->s += d->v * ahead;
    d->look -= .12 * d->bend * d->v * ahead;
    for (int i = 0; i < d->others; i++)
        d->other[i].x += (d->other[i].v - d->v) * ahead;

    const double inside = leg_share(d, d->at, 1, 1u << TUNNEL, 2), dark = most(s->night, inside), wide = s->right - s->left;
    every(s, paint_sky, ALL, ALL, 1);
    for (uint64_t i = 0; s->night > 0 && i < 24; i++) {
        x = s->left + wide * wrap(chance(s->seed, i, 205) + d->look / wide);
        v = 4.6 + chance(s->seed, i, 206);
        box(s, x - .3, v - .3, x + .3, v + .3, hex(0xB4BEDC), s->night * (1 - s->rain) * (.4 + .4 * chance(s->seed, i, 207)));
    }
    every(s, paint_country, ALL, ALL, 1);
    if (inside > .02) {
        uint32_t lamps = 0;
        for (int i = 0; i < d->legs; i++)
            if (d->leg[i].kind == TUNNEL && (!lamps || d->leg[i].from < d->s + 2))
                lamps = d->leg[i].crop;
        put_shape(s, (struct shape){FILL, ALL, ALL, .fill = paint_tube, .c = hex(lamps), .a = inside});
    }
    for (double n = floor((d->s + 70) / 13); n * 13 - d->s > -5; n--) {  /* what stands beside the road, the farthest first */
        const double far = n * 13 - d->s;
        const int leg = leg_at(d, d->at + far, 1);
        for (int side = -1; side < 2; side += 2) {
            const uint64_t id = hash(s->seed, whole(n), side > 0 ? 233 : 234);
            const double luck = unit(id);
            stands(d, far, side * 8, &x, &v, &z);
            const double near = clamp(3.2 / z - .35, 0, 1);
            if (leg == TUNNEL) {
                stands(d, far, side * 3.5, &x, &v, &z);
                disc(s, x, v + 6.6 / z, .4 + .8 / z, hex(leg_of(d, d->at + far, 1)->crop), clamp(near + .2, 0, 1), 1);
                if (side > 0 && far < 14)
                    add_lamp(s, d->at, 1.2 / z, hex(leg_of(d, d->at + far, 1)->crop));
            } else if (leg == TOWN) {
                const double house = (6 + 3 * luck) / z, high = (7 + 6 * chance(id, 1, 0)) / z, x0 = side > 0 ? x + 3 / z : x - 3 / z - house;
                box(s, x0, v, x0 + house, v + high, day(s, walls[(int)(5 * chance(id, 2, 0))], .8), near);
                for (int i = 0; i < 2; i++)
                    box(s, x0 + (.12 + .45 * i) * house, v + .35 * high, x0 + (.42 + .45 * i) * house, v + .75 * high,
                        fade(day(s, 0x19233C, 1), hex(0xFFB43C), s->night * (chance(id, 3, (uint64_t)i) < .7)), near);
            } else if ((leg == FIELDS && luck < .5) || leg == FOREST) {
                x += side * (2 + 4 * luck) / z;
                box(s, x - .5 / z, v, x + .5 / z, v + 3 / z, day(s, 0x6E3C19, 1), near);
                disc(s, x, v + 5.2 / z, 3.2 / z, day(s, luck < .3 ? 0x196E19 : luck < .6 ? 0x198C19 : 0x32B41E, 1), near, 1);
            }
            else if (leg == COAST && side > 0 && luck < .6) {  /* a palm */
                x += 2 / z;
                line(s, x, v, x + .5 / z, v + 6 / z, .7 / z, day(s, 0x82552D, 1), near);
                for (int i = 0; i < 5; i++)
                    line(s, x + .5 / z, v + 6 / z, x + (.5 + 3 * cos(.785 * i)) / z, v + (6 + 1.6 * sin(.785 * i) - 1) / z, .9 / z, day(s, 0x198C32, 1), near);
            }
            if ((leg == TOWN || leg == BRIDGE || leg == COAST) && ((int64_t)n + (side > 0)) % 2 == 0) {
                stands(d, far, side * 8, &x, &v, &z);
                box(s, x - .15, v, x + .15, v + 7 / z, day(s, 0x6E6E78, 1), near);
                disc(s, x - side / z, v + 7 / z, .3 + .8 / z, fade(day(s, 0x96969B, 1), hex(0xFFD796), s->night), near, 1);
                gleam(s, x, v + 7 / z, .4 + 2.5 / z, .4 + 2 / z, warm, .5 * s->night * near);
                gleam(s, x - side * 2 / z, v, 4 / z, .3 + 1.2 / z, warm, (.35 + .25 * s->wet) * s->night * near);
                if (far < 14)
                    add_lamp(s, clamp(x, s->left, s->right), least(1.2, 1.4 / z) * s->night, warm);
            }
        }
    }
    const double stop = d->stop - 6 - d->s;
    if (stop > -3 && stop < 70) {
        const struct rgb c = hex(d->red ? 0xFF0A00 : 0x00E63C);
        stands(d, stop, 7.5, &x, &v, &z);
        box(s, x - .2, v, x + .2, v + 5 / z, day(s, 0x5A5A5F, 1), .8);
        disc(s, x, v + 6 / z, .5 + .6 / z, c, 1, 1);
        gleam(s, x, v + 6 / z, .8 + 1.2 / z, .8 + 1.2 / z, c, .35);
    }
    for (int done = 0; done < d->others; done++) {
        const struct other *o = NULL;  /* the next nearer one. There are six at most */
        for (int i = 0; i < d->others; i++) {
            int rank = 0;
            for (int j = 0; j < d->others; j++)
                rank += d->other[j].x > d->other[i].x || (j < i && !(d->other[j].x < d->other[i].x));
            if (rank == done)
                o = &d->other[i];
        }
        if (!o || o->x < -4)
            continue;
        const int comes = o->v < 0;
        stands(d, o->x, comes ? -3.2 : 3.2, &x, &v, &z);
        const double near = clamp(6 / z + .2, 0, 1);
        box(s, x - 2 / z, v + .2 / z, x + 2 / z, v + (o->lorry ? 5 : 3) / z, dim(o->paint, .3 + .7 * (1 - dark)), clamp(5 / z - .5, 0, 1));
        for (int side = -1; side < 2; side += 2)
            disc(s, x + side * 2 / z, v + 1.3 / z, .33 + .4 / z, hex(comes ? 0xFFFAE1 : 0xFF0A00), near, 1);
        if (comes)
            gleam(s, x, v + 1 / z, .7 + 3 / z, .4 + 1.2 / z, white, .5 * dark);
    }
    double light = 0;
    for (int i = 0; i < s->lamps; i++)
        light = least(1, light + .5 * s->lamp[i].power);
    const struct rgb paint = unpack((uint32_t)s->e->look.value[V4E_PAINT]), body = plus(dim(paint, .4 + .3 * (1 - dark)), hex(0xFFB366), .3 * light);
    x = d->at + 3 + 6 * d->lane;
    v = .5 * d->pitch;
    box(s, x - 1.9, -.7, x + 1.9, .2, hex(0x050507), .9);
    box(s, x - 1.9, .1, x + 1.9, 1.45 + v, body, 1);
    box(s, x - 1.3 + .4 * d->bend, 1.45 + v, x + 1.3 + .4 * d->bend, 2.35 + v, fade(hex(0x060A14), hex(0x1A1E2C), dark), .95);
    for (int side = -1; side < 2; side += 2) {
        box(s, x + side * 1.5 - .5, .45 + v, x + side * 1.5 + .5, 1.45 + v, fade(hex(0xC80800), hex(0xFF0F00), d->brake), 1);
        gleam(s, x + side * 1.6, .95 + v, 1 + d->brake, .8, hex(0xFF0000), .15 + .4 * d->brake);
    }
    if (s->rain > .02)
        every(s, paint_rain, ALL, ALL, s->rain * (1 - inside));
    s->mood = fade(fade(s->low, s->top, .35), hex(0x23170F), .8 * inside);
    *d = kept;
}

/* ---- cars, seen from above ---- */

static double angle(double a) { return a - 2 * PI * floor(a / (2 * PI) + .5); }  /* the same between -PI and PI */

static void new_goal(struct scene *s, struct racer *c)  /* somewhere on a field of lights, mostly the largest, and not too near */
{
    for (int i = 0; i < 8; i++) {
        const struct screen *main = &s->screen[0], *there = toss(s) < .75 || s->field < 2 ? main : &s->screen[1 + (int)((s->field - 1) * toss(s))];
        c->to_x = clamp((there->box.left - main->box.cx + width_of(&there->box) * toss(s)) / main->unit, s->left, s->right);
        c->to_y = clamp((main->box.cy - there->box.bottom + height_of(&there->box) * toss(s)) / main->unit, -WIDEST, WIDEST);
        if (hypot(c->to_x - c->x, c->to_y - c->y) > 6)
            break;
    }
}
static void begin_yard(struct scene *s)
{
    struct yard *y = &s->yard;
    *y = (struct yard){0};
    y->cars = 1 + (int)(.999 * RACERS * s->e->look.value[V4E_DENSITY] * least(1, width_of(&s->screen[0].box) / s->screen[0].unit / 16));
    y->cars = y->cars < RACERS ? y->cars : RACERS;
    for (int i = 0; i < y->cars; i++) {
        struct racer *c = &y->car[i];
        *c = (struct racer){.x = i ? s->left + (s->right - s->left) * toss(s) : -5, .y = i ? 2 * (i - 2) : 0, .way = i ? 2 * PI * toss(s) : 0, .v = 2,
                            .paint = any_paint(s)};
        new_goal(s, c);
    }
}
static void yard_tick(struct scene *s, double dt)
{
    struct yard *y = &s->yard;
    for (int i = 0; i < y->cars; i++) {
        struct racer *c = &y->car[i];
        double dx = c->to_x - c->x, dy = c->to_y - c->y, far = most(1e-6, hypot(dx, dy)), gap = 9;
        if (far < 2.2)
            new_goal(s, c);
        dx /= far;
        dy /= far;
        for (int j = 0; j < y->cars; j++) {
            const double ox = c->x - y->car[j].x, oy = c->y - y->car[j].y, off = most(1e-6, hypot(ox, oy));
            if (j == i || off > 5.5)
                continue;
            dx += ox / off * (5.5 - off) * (i ? .8 : .4);  /* the others make way more than the first */
            dy += oy / off * (5.5 - off) * (i ? .8 : .4);
            if (-ox * cos(c->way) - oy * sin(c->way) > 0)
                gap = least(gap, off);
        }
        const double miss = angle(atan2(dy, dx) - c->way);
        c->turn += (clamp(1.4 * miss, -1, 1) - c->turn) * least(1, 4 * dt);
        const double want = (i ? 3.4 : 6.2) * (1 - .55 * fabs(c->turn)) * clamp((gap - 2.4) / 2.5, .15, 1), push = clamp(2 * (want - c->v), -7, 3);
        c->v += push * dt;
        c->way = angle(c->way + c->v * c->turn / 1.9 * dt);  /* 1.9: the smallest circle it can drive */
        c->x += cos(c->way) * c->v * dt;
        c->y += sin(c->way) * c->v * dt;
        c->brake += ((push < -1) - c->brake) * least(1, 8 * dt);
    }
    const struct racer *c = &y->car[0];
    for (int i = 0; i < MARKS; i++)
        y->mark[i].age += dt;
    if (hypot(c->x - y->last_x, c->y - y->last_y) > .8) {
        y->last_x = c->x;
        y->last_y = c->y;
        const int at = y->marks++ % MARKS;
        y->mark[at].x = c->x - 1.1 * cos(c->way);
        y->mark[at].y = c->y - 1.1 * sin(c->way);
        y->mark[at].age = 0;
    }
}
static void paint_yard(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    (void)p;
    *c = dim(fade(hex(0x32383E), hex(0x090D1E), s->night), .8 + .4 * noise(.25 * x, .25 * v, 0, s->seed));
}
static void draw_yard(struct scene *s, double ahead)
{
    const struct yard *y = &s->yard;
    const double dark = s->night;
    every(s, paint_yard, ALL, ALL, 1);
    for (int i = y->marks > MARKS ? y->marks - MARKS : 0; i + 1 < y->marks; i++) {  /* its tracks fade */
        const int a = i % MARKS, b = (i + 1) % MARKS;
        line(s, y->mark[a].x, y->mark[a].y, y->mark[b].x, y->mark[b].y, .9, fade(hex(0x10121A), hex(0x2C346A), dark), .85 * clamp(1 - y->mark[a].age / 14, 0, 1));
    }
    for (int i = y->cars - 1; i >= 0; i--) {
        const struct racer *o = &y->car[i];
        const double c = cos(o->way), n = sin(o->way), x = o->x + c * o->v * ahead, v = o->y + n * o->v * ahead;
        const struct rgb paint = i ? o->paint : unpack((uint32_t)s->e->look.value[V4E_PAINT]);
        for (int j = 0; j < 3; j++)
            gleam(s, x + c * (2.6 + 1.5 * j), v + n * (2.6 + 1.5 * j), .9 + .4 * j, .9 + .4 * j, hex(0xFFF0C8), (i ? .28 : .5) * (1 - .3 * j) * dark);
        line(s, x - 1.2 * c, v - 1.2 * n, x + 1.1 * c, v + 1.1 * n, 1.6, dim(paint, i ? .75 : 1), 1);
        disc(s, x - .1 * c, v - .1 * n, .45, hex(0x0A0E18), .85, 1);
        for (int side = -1; side < 2; side += 2) {
            const double sx = -.45 * n * side, sv = .45 * c * side;
            disc(s, x + 1.6 * c + sx, v + 1.6 * n + sv, .4, hex(0xFFFAE1), i ? .8 : 1, 1);
            disc(s, x - 1.7 * c + sx, v - 1.7 * n + sv, .4, fade(hex(0x960500), hex(0xFF0A00), o->brake), 1, 1);
        }
    }
    if (s->rain > .02)
        every(s, paint_splashes, ALL, ALL, s->rain);
    s->mood = fade(hex(0x32383E), hex(0x0A1024), dark);
}
static struct rgb cast_yard(const struct scene *s, double x, double v, int flat)
{
    const struct racer *o = &s->yard.car[0];
    (void)flat;
    return plus(s->mood, unpack((uint32_t)s->e->look.value[V4E_PAINT]), .7 * exp(-(pow((x - o->x) / 6, 2) + pow((v - o->y) / 6, 2))));
}

/* ---- a city, seen from above ---- */

enum { PRIVATE, BUS, SIREN };
enum { HELICOPTER = 1, FIREWORKS, FLOCK };

static int green(const struct scene *s, int along, int across)  /* the axis that may go at the crossing of two streets, or -1 */
{
    const struct town *t = &s->town;
    for (int i = 0; i < t->cars; i++) {  /* the lights let an ambulance pass */
        const struct auto_ *o = &t->car[i];
        const int mine = o->axis ? across : along, other = o->axis ? along : across;
        if (o->kind == SIREN && o->street == mine) {
            const double far = (t->street[!o->axis][other].at - o->s) * t->street[o->axis][mine].way;
            if (far > -1.5 && far < 9)
                return o->axis;
        }
    }
    const double at = wrap(s->ticked / t->cycle[along][across] + t->beat[along][across]);
    return at < .42 ? 0 : at >= .5 && at < .92 ? 1 : -1;
}
static int taken(const struct town *t, int axis, int street, double s, double room, const struct auto_ *but)
{
    for (int i = 0; i < t->cars; i++)
        if (&t->car[i] != but && t->car[i].axis == axis && t->car[i].street == street && fabs(t->car[i].s - s) < room + t->car[i].length / 2)
            return 1;
    return 0;
}
static void step_in(struct scene *s, int anywhere)  /* one more car: at the beginning of a street, or anywhere */
{
    struct town *t = &s->town;
    const double kind = toss(s), pick = toss(s) * (t->streets[0] + 1.3 * t->streets[1]), place = toss(s), plan = toss(s);
    const struct rgb paint = any_paint(s);
    const int axis = pick >= t->streets[0], street = axis ? (int)((pick - t->streets[0]) / 1.3) : (int)pick, way = t->street[axis][street].way;
    struct auto_ c = {.axis = axis, .street = street, .kind = kind < .07 ? BUS : PRIVATE, .plan = plan, .v = 2, .length = 1.3, .paint = paint};
    if (c.kind == BUS) {
        c.length = 2.7;
        c.paint = hex(0xFFB400);
    }
    c.s = anywhere ? t->end[axis][0] + (t->end[axis][1] - t->end[axis][0]) * place : t->end[axis][way < 0];
    if (t->cars < CARS && !taken(t, axis, street, c.s, 1 + c.length / 2, NULL))
        t->car[t->cars++] = c;
}
static void begin_town(struct scene *s)
{
    struct town *t = &s->town;
    *t = (struct town){0};
    t->end[0][0] = s->left - 2, t->end[0][1] = s->right + 2;
    t->end[1][0] = s->under - 2, t->end[1][1] = s->over + 2;
    /* Two streets run along rows of the largest keyboard, the second and the fifth. Beyond it, and across, each city has its own plan. */
    int way = toss(s) < .5 ? 1 : -1;
    double at = 1.35;
    for (int side = 0; side < 2; side++) {
        for (double v = side ? -1.55 : at; v > t->end[1][0] + 1.5 && v < t->end[1][1] - 1.5 && t->streets[0] < STREETS; v += (side ? -1 : 1) * (3.2 + 1.8 * toss(s))) {
            t->street[0][t->streets[0]++] = (struct street){v, way};
            way = -way;
        }
        way = -t->street[0][0].way;
    }
    for (double x = t->end[0][0] + 2 + 3 * toss(s); x < t->end[0][1] - 1 && t->streets[1] < STREETS; x += 4.6 + 3.4 * toss(s)) {
        t->street[1][t->streets[1]++] = (struct street){x, way};
        way = toss(s) < .85 ? -way : way;
    }
    for (int i = 0; i < t->streets[0]; i++)
        for (int j = 0; j < t->streets[1]; j++) {
            t->beat[i][j] = toss(s);
            t->cycle[i][j] = 11.5 + 3 * toss(s);  /* s; not all the same, or the whole city would beat in time */
        }
    for (int i = 0; i < CARS * least(1, 1.5 * s->e->look.value[V4E_DENSITY]) * (.7 + .3 * s->sun); i++)
        step_in(s, 1);
    t->walkers = (int)(WALKERS * least(1, 1.4 * s->e->look.value[V4E_DENSITY]));
    for (int i = 0; i < t->walkers; i++) {
        struct walker *w = &t->walker[i];
        static const uint32_t coats[] = {0xFFE6C8, 0xFF9682, 0xAADCFF, 0xFFF0A0};
        w->axis = toss(s) < .3;
        w->street = (int)(toss(s) * t->streets[w->axis]);
        w->side = toss(s) < .5 ? -1 : 1;
        w->way = toss(s) < .5 ? -1 : 1;
        w->pace = .5 + .4 * toss(s);
        w->coat = coats[(int)(4 * toss(s))];
        w->s = t->end[w->axis][0] + (t->end[w->axis][1] - t->end[w->axis][0]) * toss(s);
    }
    t->wonder = 25 + 50 * toss(s);
}

/* What a car does about the crossings and the cars ahead of it: how far it may drive. */
static double room_for(const struct scene *s, const struct auto_ *c)
{
    const struct town *t = &s->town;
    const int way = t->street[c->axis][c->street].way, across = !c->axis;
    double room = 1e9, tail = 1e9, slow = 0;
    for (int i = 0; i < t->cars; i++) {
        const struct auto_ *o = &t->car[i];
        const double far = (o->s - c->s) * way;
        if (o != c && o->axis == c->axis && o->street == c->street && (far > 0 || (far == 0 && o < c)) && far - o->length / 2 < tail) {
            tail = far - o->length / 2;
            slow = o->v;
        }
    }
    room = tail - c->length / 2 - .45;
    for (int j = 0; j < t->streets[across]; j++) {
        const double far = (t->street[across][j].at - c->s) * way, line = far - .75 - c->length / 2;
        if (line < -.25 || line > 7)
            continue;
        int shut = green(s, c->axis ? j : c->street, c->axis ? c->street : j) != c->axis;
        shut |= slow < .8 && tail < far + .6 + c->length + .3;  /* never stop on a crossing */
        for (int i = 0; i < t->cars && !shut; i++) {            /* nor drive into who is still on it */
            const struct auto_ *o = &t->car[i];
            shut = line < 1.5 && o->axis == across && o->street == j && fabs(o->s - t->street[c->axis][c->street].at) < .5 + o->length / 2 && c->kind != SIREN;
        }
        if (shut)
            room = least(room, line);
    }
    return c->stops ? least(room, (c->halt - c->s) * way) : room;
}
static void town_tick(struct scene *s, double dt)
{
    struct town *t = &s->town;
    const double busy = .7 + .3 * s->sun, full = CARS * least(1, 1.5 * s->e->look.value[V4E_DENSITY]) * busy;
    t->enter -= dt;
    if (t->enter < 0) {
        t->enter = .15 + .3 * toss(s);
        if (t->cars < full)
            step_in(s, 0);
    }
    for (int i = 0; i < t->cars; i++) {
        struct auto_ *c = &t->car[i];
        const int way = t->street[c->axis][c->street].way, across = !c->axis;
        const double room = room_for(s, c), top = c->kind == SIREN ? 5 : c->kind == BUS ? 2.4 : 2.6 + 1.2 * c->plan;
        double want = room > .04 ? least(top, sqrt(5 * most(0, room))) : 0;
        c->wait -= dt;
        if (c->stops && c->v < .05 && (c->halt - c->s) * way < .15) {  /* the bus is at its stop */
            c->stops = 0;
            c->wait = 3 + 2 * toss(s);
        }
        if (c->wait > 0)
            want = 0;
        const double push = clamp(5 * (want - c->v), -9, 2.4), before = c->s;
        c->v = most(0, c->v + push * dt);
        if (want == 0 && c->v < .05)
            c->v = 0;
        c->brake += ((push < -.5 || c->v < .3) - c->brake) * least(1, 8 * dt);
        c->s += way * c->v * dt;
        for (int j = 0; j < t->streets[across]; j++) {  /* in the middle of a crossing: on, or round the corner */
            const double at = t->street[across][j].at;
            if ((at - before) * way <= 0 || (at - c->s) * way > 0)
                continue;
            const double here = t->street[c->axis][c->street].at;
            if (c->kind == PRIVATE && chance(hash(s->seed, whole(1e6 * c->plan), 220), (uint64_t)j, 221) < .3 && !taken(t, across, j, here, 1.2 + c->length / 2, c)) {
                c->axis = across;
                c->street = j;
                c->s = here;
                c->v *= .6;
                c->plan = toss(s);
                break;
            }
            if (c->kind == BUS && toss(s) < .5) {  /* right behind the crossing, so never on the next one */
                c->halt = at + way * (.8 + c->length / 2);
                c->stops = 1;
            }
        }
        /* A ring of cars that wait for each other would stand for ever. No light is red that long, so who stood for 25 s parks: it fades and is gone. */
        c->stood = c->v > .05 ? 0 : c->stood + dt;
        if (c->stood > 26 || c->s < t->end[c->axis][0] - .1 || c->s > t->end[c->axis][1] + .1)
            *c-- = t->car[--t->cars], i--;
    }
    for (int i = 0; i < t->walkers; i++) {  /* they wait at the kerb while cars may cross */
        struct walker *w = &t->walker[i];
        int go = 1;
        for (int j = 0; j < t->streets[!w->axis] && go; j++) {
            const double far = (t->street[!w->axis][j].at - w->s) * w->way;
            go = far < .6 || far > .8 || green(s, w->axis ? j : w->street, w->axis ? w->street : j) == w->axis;
        }
        w->s += go * w->way * w->pace * dt;
        if (w->s < t->end[w->axis][0] || w->s > t->end[w->axis][1])
            w->way = -w->way, w->s = clamp(w->s, t->end[w->axis][0], t->end[w->axis][1]);
    }
    t->wonder -= dt;
    t->rare.age += dt;
    if (t->wonder < 0) {
        const double kind = toss(s);
        const int street = t->streets[0] > 1 && toss(s) < .5 ? (t->street[0][1].at < 3 && t->street[0][1].at > -3 ? 1 : 0) : 0, way = t->street[0][street].way;
        t->wonder = 45 + 70 * toss(s);
        t->rare.kind = 0;
        if (kind < .4 && t->cars < CARS)  /* it comes along a street that is in sight for sure */
            t->car[t->cars++] = (struct auto_){.axis = 0, .street = street, .kind = SIREN, .plan = .5, .v = 4, .length = 1.6, .s = t->end[0][way < 0], .paint = {1, 1, 1}};
        else {
            t->rare.kind = kind < .75 ? HELICOPTER : s->night > .5 ? FIREWORKS : FLOCK;
            t->rare.age = 0;
            t->rare.way = toss(s) < .5 ? -1 : 1;
            t->rare.x = -8 + 16 * toss(s);
            t->rare.v = -1.5 + 3 * toss(s);
        }
    }
}

static int block_of(const struct town *t, int axis, double at)  /* the number of streets below: the same everywhere in one block */
{
    int n = 0;
    for (int i = 0; i < t->streets[axis]; i++)
        n += t->street[axis][i].at < at;
    return n;
}
static void paint_town(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    static const uint32_t roof[] = {0x963A22, 0x3C4664, 0x8C6028, 0x2E5464, 0x6E3246};
    const struct town *t = &s->town;
    const uint64_t block = hash(s->seed + (uint64_t)block_of(t, 1, x), (uint64_t)block_of(t, 0, v), 222), cell = hash(block, whole(floor(x / 1.05)) * 4096 + whole(floor(v + 100)), 223);
    (void)p;
    if (chance(block, 1, 224) < .2) {  /* a park, or a lake in it */
        const double water = smooth(6 * (noise(.5 * x, .7 * v, 0, s->seed + 5) - .62));
        *c = fade(day(s, 0x1E821A, .55 + .4 * chance(cell, 0, 224)), day(s, 0x1478C8, .8), water);
        *c = dim(*c, 1 - .5 * s->night);
    } else {
        const double lit = .24 * s->night * (s->hour > 1 && s->hour < 5.5 ? .4 : 1), change = s->time / 40 + chance(cell, 1, 224);
        *c = fade(day(s, roof[(int)(5 * chance(block, 2, 224))], .5 + .35 * chance(cell, 2, 224)), dim(hex(0x0A0E30), .5 + .6 * chance(block, 3, 224)), s->night);
        if (chance(cell, whole(change), 225) < lit)
            *c = fade(*c, hex(chance(cell, 4, 224) < .85 ? 0xFFA032 : 0x78AAFF), .42);
    }
    const struct rgb road = fade(day(s, 0x6E7076, .95 - .25 * s->wet), dim(hex(0x623410), .85 + .15 * cos(2.1 * x) + .15 * cos(2.1 * v) + .25 * s->wet), s->night);
    for (int axis = 0; axis < 2; axis++)
        for (int i = 0; i < t->streets[axis]; i++) {
            const double at = t->street[axis][i].at, on = part(axis ? x : v, at - .5, at + .5, s->grain);
            if (on > 0)
                *c = fade(*c, road, on);
        }
}
static void draw_town(struct scene *s, double ahead)
{
    const struct town *t = &s->town;
    const double dark = most(s->night, .4 * s->rain);
    s->grain = s->screen[0].grain;
    every(s, paint_town, ALL, ALL, 1);
    for (int i = 0; i < t->streets[0]; i++)
        for (int j = 0; j < t->streets[1]; j++) {
            const struct street *a = &t->street[0][i], *b = &t->street[1][j];
            const int go = green(s, i, j);
            disc(s, b->at - a->way, a->at, .3, hex(go == 0 ? 0x14FF3C : 0xFF1400), .5 - .15 * dark, 1);
            disc(s, b->at, a->at - b->way, .3, hex(go == 1 ? 0x14FF3C : 0xFF1400), .5 - .15 * dark, 1);
        }
    for (int i = 0; i < t->walkers; i++) {
        const struct walker *w = &t->walker[i];
        const double beside = t->street[w->axis][w->street].at + .85 * w->side;
        disc(s, w->axis ? beside : w->s, w->axis ? w->s : beside, .24, hex(w->coat), (.9 - .5 * dark) * (1 - .6 * s->rain), 1);
    }
    for (int i = 0; i < t->cars; i++) {
        const struct auto_ *o = &t->car[i];
        const struct street *on = &t->street[o->axis][o->street];
        const double at = o->s + on->way * o->v * ahead, dx = o->axis ? 0 : on->way, dv = o->axis ? on->way : 0, x = o->axis ? on->at : at, v = o->axis ? at : on->at, h = o->length / 2, here = clamp(26 - o->stood, 0, 1);
        gleam(s, x + (h + .9) * dx, v + (h + .9) * dv, .8, .8, hex(0xFFEBBE), .22 * dark);
        gleam(s, x + (h + 1.8) * dx, v + (h + 1.8) * dv, .8, .8, hex(0xFFEBBE), .1 * dark);
        line(s, x - (h - .45) * dx, v - (h - .45) * dv, x + (h - .45) * dx, v + (h - .45) * dv, 1, dim(o->paint, 1 - .5 * dark), here);
        disc(s, x + (h - .1) * dx, v + (h - .1) * dv, .4, hex(0xFFF5D7), dark * here, 1);
        disc(s, x - (h - .05) * dx, v - (h - .05) * dv, .4, fade(hex(0x8C0000), hex(0xFF0600), o->brake), most(dark, .8 * o->brake) * here, 1);
        if (o->kind == SIREN)
            for (int k = -1; k < 2; k += 2)  /* one and a half flashes a second */
                gleam(s, x + .6 * k * (o->axis ? 1 : 0), v + .6 * k * (o->axis ? 0 : 1), 1.3, 1.1, hex(0x0A3CFF), .1 + .9 * pow(.5 + .5 * sin(3 * PI * s->time + (k < 0 ? PI : 0)), 2));
    }
    const double age = t->rare.age;
    if (t->rare.kind == HELICOPTER && age < 24) {
        const double x = t->rare.way * (2.4 * age - 28) + 2.5 * sin(.5 * age), v = t->rare.v + 1.6 * sin(.7 * age), k = .5 + .5 * sin(3 * PI * s->time);
        gleam(s, x + 3 * t->rare.way + 1.5 * sin(1.1 * age), v + 1.2 * cos(1.3 * age), 1.5, 1.3, hex(0xBED2FF), .8 * dark);
        disc(s, x, v, 1.1, fade(day(s, 0x282A30, 1), hex(0x9AA0B4), .4 + .2 * dark), .55, 1);
        line(s, x, v, x - 1.8 * t->rare.way, v, .5, hex(0x282A32), .9);
        disc(s, x, v, .4, fade(hex(0x500000), hex(0xFF1414), k), 1, 1);
    }
    if (t->rare.kind == FIREWORKS && age < 16)
        for (uint64_t i = 0; i < 8; i++) {  /* seen from above, a ring that opens and fades */
            const double since = (age - 1.8 * (double)i - .8 * chance(s->seed + t->cars, i, 226)) / 2.2, x = t->rare.x + 9 * (chance(s->seed, i, 227) - .5), v = t->rare.v + 3 * (chance(s->seed, i, 228) - .5);
            const struct rgb c = hex((uint32_t[]){0xFF5A14, 0x28C8FF, 0xFFD23C, 0xF03CFF, 0x50FF64}[(int)(5 * chance(s->seed, i, 229))]);
            for (int k = 0; since > 0 && since < 1 && k < 10; k++)
                disc(s, x + 3.6 * pow(since, .45) * cos(k * PI / 5), v + 3.6 * pow(since, .45) * sin(k * PI / 5), .5, c, 1 - since, 1);
        }
    if (t->rare.kind == FLOCK && age < 16)
        for (uint64_t i = 0; i < 12; i++)
            disc(s, t->rare.way * (3.4 * age - 26 - 4 * chance(s->seed, i, 230)) + sin(age + (double)i), t->rare.v + 3 * (chance(s->seed, i, 231) - .5) + sin(1.3 * age + 2 * chance(s->seed, i, 232)),
                 .4, hex(0xFFFFFF), .55 + .4 * sin(9 * age + 3 * (double)i), 1);
    if (s->rain > .02)
        every(s, paint_splashes, ALL, ALL, s->rain);
    s->mood = fade(fade(day(s, 0x5A6E8C, .8), hex(0x05070F), .3), hex(0x24130A), s->night);
}
static struct rgb cast_town(const struct scene *s, double x, double v, int flat)  /* the traffic that passes near it */
{
    const struct town *t = &s->town;
    struct rgb c = s->mood;
    (void)flat;
    for (int i = 0; i < t->cars; i++) {
        const struct auto_ *o = &t->car[i];
        const double at = t->street[o->axis][o->street].at, dx = x - (o->axis ? at : o->s), dv = v - (o->axis ? o->s : at), d = dx * dx + dv * dv;
        if (d < 30)
            c = plus(c, o->kind == SIREN ? dim(hex(0x0A3CFF), .5 + .5 * sin(3 * PI * s->time)) : fade(dim(o->paint, .8), hex(0xFFE1AA), s->night), .55 * exp(-d / 7));
    }
    return c;
}

/* ---- a city, seen from the side ---- */

enum { BURSTS = 1, BLACKOUT, AIRSHIP };
static const struct { double wide, low, high, drift, haze; } ROWS[] = {{3.1, 2.2, 4.3, .3, .45}, {4.6, 1.7, 5.5, 1, 0}};  /* of houses, the far one first */

static void begin_skyline(struct scene *s)
{
    struct skyline *k = &s->skyline;
    *k = (struct skyline){0};
    k->way = 500 * toss(s);
    k->train.next = 2 + 5 * toss(s);
    k->plane.next = 4 + 25 * toss(s);
    k->boat.next = 10 + 25 * toss(s);
    k->wonder = 40 + 50 * toss(s);
}
static int passes(struct scene *s, struct passer *p, double dt, double half)  /* 1 once it is time for the next one, from beyond the edge */
{
    p->x += p->v * dt;
    if (p->v && p->x > s->left - half - 1 && p->x < s->right + half + 1)
        return 0;
    p->v = 0;
    p->next -= dt;
    return p->next < 0;
}
static void skyline_tick(struct scene *s, double dt)
{
    struct skyline *k = &s->skyline;
    k->way += .3 * dt;
    if (passes(s, &k->train, dt, 12)) {
        const int cars = 3 + (int)(5 * toss(s)), way = toss(s) < .5 ? -1 : 1;
        k->train = (struct passer){way > 0 ? s->left - 12 : s->right + 12, way * (5 + 4 * toss(s)), 6 + 24 * toss(s), cars, any_paint(s)};
    }
    if (passes(s, &k->plane, dt, 1)) {
        const int way = toss(s) < .5 ? -1 : 1;
        k->plane = (struct passer){way > 0 ? s->left - 1 : s->right + 1, way * (1.4 + .8 * toss(s)), 15 + 50 * toss(s), 0, {1, 1, 1}};
    }
    if (passes(s, &k->boat, dt, 3)) {
        const int way = toss(s) < .5 ? -1 : 1;
        k->boat = (struct passer){way > 0 ? s->left - 3 : s->right + 3, way * (.8 + .9 * toss(s)), 20 + 40 * toss(s), 0, any_paint(s)};
    }
    k->rare.age += dt;
    k->wonder -= dt;
    if (k->wonder < 0) {
        k->wonder = 60 + 80 * toss(s);
        k->rare.kind = s->night < .5 ? AIRSHIP : toss(s) < .6 ? BURSTS : BLACKOUT;
        k->rare.age = 0;
        k->rare.x = -6 + 10 * toss(s);
    }
}

/* The house of a row that stands at x: its number, and where it begins, ends and how high it is. */
static uint64_t house_at(const struct scene *s, int row, double x, double *x0, double *x1, double *high)
{
    const double way = ROWS[row].drift * s->skyline.way, n = floor((x + way) / ROWS[row].wide), a = n * ROWS[row].wide - way;
    const uint64_t id = hash(s->seed + (uint64_t)row, whole(n), 240);
    *x0 = a + .15 * ROWS[row].wide * chance(id, 1, 0);
    *x1 = a + ROWS[row].wide * (.8 + .17 * chance(id, 2, 0));
    *high = ROWS[row].low + (ROWS[row].high - ROWS[row].low) * pow(chance(id, 3, 0), 1.3);
    return id;
}
static double lit_at(const struct scene *s, uint64_t house)  /* the share of windows with light: up in the evening, down after midnight */
{
    const double h = s->hour, share = h < 5.5 ? .16 : h < 8 ? .4 * bump(h - 6.6, .7) : h < 16.5 ? 0 : h < 20.5 ? .8 * (h - 16.5) / 4 : .8 - .07 * (h - 20.5), gone = s->skyline.rare.age;
    if (s->skyline.rare.kind == BLACKOUT && gone > .6 * chance(house, 4, 0) && gone < 6 + 5 * chance(house, 5, 0))
        return 0;  /* the power is gone, and comes back house by house */
    return share * (.5 + chance(house, 6, 0)) + .3 * most(0, s->rain - s->night) * share;
}
static int window_at(const struct scene *s, uint64_t house, double x, double v, struct rgb *c)  /* every window has its own evening */
{
    static const uint32_t light[] = {0xFFB042, 0xFFCE78, 0xFF9628, 0xFFB042, 0xFFCE78, 0x78B0FF};
    const uint64_t cell = hash(house, whole(floor(x / 1.02)), whole(floor(v + .5)));
    *c = hex(light[(int)(6 * chance(cell, 1, 0))]);
    return chance(cell, whole(s->time / 45 + chance(cell, 2, 0)), 241) < lit_at(s, house);
}
static void paint_row(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    static const uint32_t wall[] = {0xB44B23, 0xC89650, 0x9682A0, 0xD2C8B4, 0x78463C};
    const int row = (int)p->w;
    double x0, x1, high;
    struct rgb light;
    const uint64_t id = house_at(s, row, x, &x0, &x1, &high);
    const double on = part(x, x0, x1, s->grain) * part(v, -9, high, s->grain);
    if (on <= 0)
        return;
    const struct rgb face = fade(day(s, wall[(int)(5 * chance(id, 7, 0))], .85), hex(0x10143A), .85 * s->night);
    *c = fade(*c, fade(face, s->low, ROWS[row].haze * (1 - .3 * s->night)), on);
    if (x > x0 + .1 && x < x1 - .1 && v < high - .3 && window_at(s, id, x - x0, v, &light))
        *c = fade(*c, light, on * (row ? .9 : .5));
    if (row && chance(id, 8, 0) < .35 && high > 3.4) {  /* a lift of glass, and a red light on the roof */
        const double t = s->time * .11 + chance(id, 9, 0), up = 1.4 + (high - 1.9) * smooth(4 * fabs(wrap(t) - .5) - .5);
        *c = fade(*c, hex(0xDCF0FF), .9 * part(x, x1 - 1.1, x1 - .1, s->grain) * part(v, up - .5, up + .5, s->grain));
        *c = plus(*c, hex(0xFF0000), s->night * (.5 + .5 * sin(2 * s->time + 6 * chance(id, 10, 0))) * part(x, (x0 + x1) / 2 - .5, (x0 + x1) / 2 + .5, s->grain) * part(v, high - .2, high + .5, s->grain));
    }
}
static void paint_river(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const double on = part(v, -9, .7, s->grain), wave = .5 * sin(1.7 * x + 1.3 * s->time) + .5 * sin(.9 * x - .8 * s->time), sway = x + .5 * sin(1.1 * s->time + v);
    struct rgb sum = fade(day(s, 0x146EB4, .8), hex(0x060A24), s->night), light;
    double x0, x1, high;
    (void)p;
    if (on <= 0)
        return;
    const uint64_t id = house_at(s, 1, sway, &x0, &x1, &high);  /* what is lit above shivers in it */
    for (int up = 2; up < 5; up++)
        if (sway > x0 && sway < x1 && up < high - .3 && window_at(s, id, sway - x0, up, &light))
            sum = plus(sum, light, .3 * (1 + .6 * wave));
    sum = plus(sum, fade(hex(0x46646E), hex(0x141432), s->night), clamp(wave, 0, 1));
    *c = fade(*c, sum, on);
}
static void draw_skyline(struct scene *s, double ahead)
{
    struct skyline *k = &s->skyline;
    const struct skyline kept = *k;
    const double dark = most(s->night, .6 * s->dusk);
    k->way += .3 * ahead;
    s->grain = s->screen[0].grain;
    draw_sky(s, .1 * k->way);
    if (k->plane.v) {
        const double x = k->plane.x + k->plane.v * ahead, way = k->plane.v > 0 ? 1 : -1;
        line(s, x - .9 * way, 4.8, x + .5 * way, 4.9, .5, day(s, 0xF0F0F5, 1), .9 * (1 - s->night));
        disc(s, x, 4.9, .45, fade(hex(0xFFFFFF), hex(0xFF3228), .5 + .5 * sin(2 * PI * s->time)), .4 + .6 * dark, 1);
    }
    if (k->rare.kind == AIRSHIP && k->rare.age < 60) {
        const double x = s->left - 3 + (s->right - s->left + 6) * k->rare.age / 60;
        disc(s, x, 4.5, 2, day(s, 0xF0F0F0, 1), 1, .42);
        box(s, x - 1.6, 4.3, x + 1.6, 4.7, day(s, 0xE61E1E, 1), .9);
    }
    if (k->rare.kind == BURSTS && k->rare.age < 20)
        for (uint64_t i = 0; i < 9; i++) {  /* a rocket climbs, opens, and its sparks sink */
            const uint64_t id = hash(s->seed, whole(k->rare.x * 1e6), 250 + i);
            const double t = k->rare.age - 1.9 * (double)i - chance(id, 0, 0), x = k->rare.x + 14 * (chance(id, 1, 0) - .5), v = 3.6 + 1.2 * chance(id, 2, 0), open = (t - .8) / 1.9;
            const struct rgb c = hex((uint32_t[]){0xFF5A14, 0x28C8FF, 0xFFD23C, 0xF03CFF, 0x50FF64}[(int)(5 * chance(id, 3, 0))]);
            if (t > 0 && t < .8)
                line(s, x, v * t / .8 - .8, x, v * t / .8, .5, hex(0xFFDCA0), .9);
            for (int j = 0; open > 0 && open < 1 && j < 11; j++)
                disc(s, x + 3 * pow(open, .4) * cos(j * PI / 5.5), v + 1.7 * pow(open, .4) * sin(j * PI / 5.5) - 1.2 * open * open, .45, c, 1 - open, 1);
        }
    for (int row = 0; row < 2; row++)
        put_shape(s, (struct shape){FILL, ALL, ALL, .fill = paint_row, .w = row, .a = 1});
    every(s, paint_river, ALL, ALL, 1);
    box(s, -1e9, .8, 1e9, 1.3, fade(day(s, 0x5A5450, 1), hex(0x1C1828), s->night), 1);  /* the bridge, on piers */
    for (double n = floor((k->way + s->left) / 6); n * 6 - k->way < s->right + 1; n++)
        box(s, n * 6 - k->way - .3, -9, n * 6 - k->way + .3, 1, fade(day(s, 0x46423E, 1), hex(0x120F1C), s->night), .9);
    if (k->train.v) {
        const double way = k->train.v > 0 ? 1 : -1, head = k->train.x + k->train.v * ahead + way * 1.65 * k->train.cars;
        for (int i = 0; i < k->train.cars; i++) {
            const double x = head - way * (3.3 * i + 1.6);
            box(s, x - 1.5, 1.3, x + 1.5, 2.5, dim(k->train.paint, .75 - .4 * s->night), 1);
            box(s, x - 1.2, 1.65, x + 1.2, 2.35, fade(day(s, 0x3C4860, 1), hex(0xFFE296), dark), .95);
        }
        disc(s, head, 1.6, .5, hex(0xFFF5DC), 1, 1);
        gleam(s, head + 1.2 * way, 1.6, 1.8, .7, hex(0xFFF0C8), .7 * dark);
        disc(s, head - way * 3.3 * k->train.cars, 1.6, .45, hex(0xFF0A00), 1, 1);
    }
    if (k->boat.v) {
        const double x = k->boat.x + k->boat.v * ahead, way = k->boat.v > 0 ? 1 : -1, rock = .08 * sin(1.7 * s->time);
        box(s, x - 2, -.5, x + 2, .3 + rock, dim(k->boat.paint, .8 - .5 * s->night), 1);
        box(s, x - 1.2, .2, x + .8, .9 + rock, fade(day(s, 0xF0F0F0, 1), hex(0xFFDC8C), dark), .95);
        disc(s, x + 2.1 * way, .3, .4, hex(k->boat.v > 0 ? 0x00FF50 : 0xFF1E00), dark, 1);
    }
    if (s->rain > .02)
        every(s, paint_rain, ALL, ALL, s->rain);
    s->mood = fade(fade(s->low, s->top, .5), hex(0x1C1430), .7 * s->night);
    *k = kept;
}
static struct rgb cast_skyline(const struct scene *s, double x, double v, int flat)
{
    const struct skyline *k = &s->skyline;
    struct rgb c = dim(s->mood, .8);
    (void)v, (void)flat;
    if (k->train.v)  /* the light of the train's windows runs along with it */
        c = plus(c, fade(dim(k->train.paint, .6), hex(0xFFD78C), s->night), .75 * smooth(1.5 + 1.65 * k->train.cars - fabs(x - k->train.x)));
    if (k->rare.kind == BURSTS && k->rare.age < 20)
        c = plus(c, hex(0xFF9650), .25 * bump(x - k->rare.x, 8) * (.5 + .5 * sin(2 * PI * k->rare.age / 1.9)));
    return c;
}

/* ---- a jungle, seen from the side ---- */

enum { TIGER = 1, ELEPHANT, EYES };
#define PERCH 3.81  /* rows of a keyboard with six lie at 0, .95, 1.9, 2.86, 3.81 and 5 */

static double somewhere(struct scene *s, double from, double least_far)  /* a place in the middle of the picture, away from another */
{
    double x = 0;
    for (int i = 0; i < 6; i++) {
        x = most(s->left + 1, -10) + (least(s->right - 1, 10) - most(s->left + 1, -10)) * toss(s);
        if (fabs(x - from) > least_far)
            break;
    }
    return x;
}
static void begin_jungle(struct scene *s)
{
    struct jungle *j = &s->jungle;
    *j = (struct jungle){0};
    j->fall = -7 + 9 * toss(s);
    j->flock.to = j->flock.from = somewhere(s, j->fall, 4);
    j->flock.count = 4 + (int)(4 * toss(s));
    j->flock.next = 5 + 10 * toss(s);
    j->beast.next = 12 + 20 * toss(s);
    j->ape.next = 8 + 25 * toss(s);
    j->snake.next = 20 + 50 * toss(s);
    j->strike = 6 + 10 * toss(s);
    j->flash = 99;
}
static void take_off(struct scene *s)
{
    struct jungle *j = &s->jungle;
    j->flock.from = j->flock.to;
    j->flock.to = somewhere(s, j->fright > .3 ? j->fear : j->flock.from, 7);
    j->flock.dip = toss(s) < .7 ? -1.2 - 1.2 * toss(s) : .9;
    j->flock.age = 0;
    j->flock.flies = 1;
}
static double flight(const struct scene *s) { return 1 + fabs(s->jungle.flock.to - s->jungle.flock.from) / 4.5; }  /* s for one bird */

static void jungle_tick(struct scene *s, double dt)
{
    struct jungle *j = &s->jungle;
    const int night = s->night > .6;
    const double life = .4 + 1.2 * s->e->look.value[V4E_DENSITY];
    j->fright *= 1 - least(1, dt / 4);
    j->chorus -= dt;

    j->beast.age += dt;
    if (!j->beast.kind) {
        j->beast.next -= dt * life;
        if (j->beast.next < 0) {
            const double which = toss(s);
            j->beast.kind = night ? EYES : which < .25 ? ELEPHANT : TIGER;
            j->beast.age = 0;
            j->beast.way = toss(s) < .5 ? -1 : 1;
            if (j->beast.kind == EYES) {
                j->beast.x = somewhere(s, j->fall, 3);
                j->beast.v = toss(s) < .5 ? 1.9 : 2.86;
                j->beast.stay = 5 + 6 * toss(s);
            } else
                j->beast.x = j->beast.way > 0 ? most(s->left, -16) - 4 : least(s->right, 16) + 4;
        }
    } else {
        if (j->beast.kind != EYES)  /* it walks, stands and listens, and goes on */
            j->beast.x += j->beast.way * dt * (j->beast.kind == TIGER ? 1.7 : 1.3) * smooth(3 * hill(j->beast.age / 3.5, s->seed + 9) - .4);
        j->fear = j->beast.x;
        j->fright = 1;
        if (j->beast.kind == EYES ? j->beast.age > j->beast.stay : fabs(j->beast.x) > 17 && j->beast.x * j->beast.way > 0) {
            j->beast.kind = 0;
            j->beast.next = (night ? 10 : 30) + 25 * toss(s);
        }
    }

    j->flock.age += dt;
    if (j->flock.flies) {
        if (j->flock.age > flight(s) + .2 * j->flock.count) {
            j->flock.flies = 0;
            j->flock.next = 14 + 30 * toss(s);
        }
    } else {
        j->flock.next -= dt * life * !night;
        if (j->flock.next < 0 || (j->fright > .5 && fabs(j->fear - j->flock.to) < 5 && (j->beast.kind != EYES || j->beast.age < 1)))
            take_off(s);
    }

    j->ape.next -= dt * life * !night * (j->fright < .3);
    if (!j->ape.way && j->ape.next < 0) {
        j->ape.way = toss(s) < .5 ? -1 : 1;
        j->ape.x = j->ape.way > 0 ? most(s->left, -16) - 2 : least(s->right, 16) + 2;
    }
    if (j->ape.way) {
        if (j->fright > .5 && fabs(j->fear - j->ape.x) < 7 && (j->fear - j->ape.x) * j->ape.way > 0)
            j->ape.way = -j->ape.way;  /* back again, and quickly */
        j->ape.x += j->ape.way * dt * (j->fright > .5 ? 5 : 2.6);
        if (fabs(j->ape.x) > 19) {
            j->ape.way = 0;
            j->ape.next = 25 + 40 * toss(s);
        }
    }
    j->snake.next -= dt * life * (j->fright < .3);
    if (!j->snake.way && j->snake.next < 0) {
        j->snake.way = toss(s) < .5 ? -1 : 1;
        j->snake.x = j->snake.way > 0 ? most(s->left, -14) - 1 : least(s->right, 14) + 1;
    }
    if (j->snake.way) {
        j->snake.x += j->snake.way * dt * 1.1;
        if (fabs(j->snake.x) > 22) {
            j->snake.way = 0;
            j->snake.next = 50 + 70 * toss(s);
        }
    }
    if (night && j->chorus < -90 && toss(s) < dt / 60)  /* seldom all fireflies of a wood blink in time */
        j->chorus = 14;
    j->flash += dt;
    j->strike -= dt * (s->rain > .7);
    if (j->strike < 0) {
        j->strike = 7 + 16 * toss(s);
        j->flash = 0;
    }
}

static double gust(const struct scene *s, double x, double k)  /* 0 to 1: a wind that runs through the leaves, stronger in a storm */
{
    return clamp((.45 + .55 * hill(s->time / 9, s->seed + 21) + .5 * s->rain) * hill(.22 * x - (1 + s->rain) * .9 * s->time + 40 * k, s->seed + 22), 0, 1);
}
static void paint_wood(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const struct jungle *j = &s->jungle;
    const double dark = s->night, bright = 1 - .35 * s->rain, wind = gust(s, x, 0);
    (void)p;
    *c = dim(fade(fade(hex(0x3C8232), hex(0x96D278), (v - 1) / 4.5), fade(hex(0x04161C), hex(0x0C2C40), (v - 1) / 4.5), dark), bright);  /* mist far behind */
    *c = fade(*c, hex(0xFF9646), .35 * s->dusk);
    *c = fade(*c, dim(fade(hex(0x1E6919), hex(0x04261A), dark), bright), .85 * clamp(6 * (noise(.55 * x + .5 * wind, .8 * v, 0, s->seed) - .42), 0, 1));
    for (double n = floor(x / 5.3) - 1; n <= floor(x / 5.3) + 1; n++) {  /* trunks */
        const double at = 5.3 * n + 2.5 * chance(s->seed, whole(n), 260) + (chance(s->seed, whole(n), 261) - .5) * .2 * v, wide = .4 + .35 * chance(s->seed, whole(n), 262);
        *c = fade(*c, dim(fade(hex(0x4E3018), hex(0x0E0C10), dark), bright), part(x, at - wide, at + wide, s->grain));
    }
    const double on = clamp(1.6 - fabs(x - j->fall - .2 * sin(v)), 0, 1);  /* the waterfall */
    if (on > 0)
        *c = fade(*c, fade(fade(hex(0x2878BE), hex(0x0C2C5E), dark), fade(hex(0xF0FCFF), hex(0x7AA8DC), dark), smooth(1.7 * noise(1.7 * x, .5 * v + 2.6 * s->time, .5 * s->time, s->seed + 7) - .35)), on);
    if (s->sun > .3 && s->rain < .9)  /* shafts of light, slanting as the sun stands */
        for (int i = 0; i < 4; i++) {
            const double at = s->left + (s->right - s->left) * wrap(chance(s->seed, (uint64_t)i, 263) + .02 * sin(.05 * s->time + i)) + .12 * (s->hour - 12) * (v - 3), d = (x - at) / .8;
            if (d * d < 5)
                *c = plus(*c, hex(0x7C6A18), exp(-d * d) * clamp((v + 1) / 5, .15, 1) * (.65 + .35 * sin(.23 * s->time + 2 * i)) * (1 - s->rain) * (s->sun - .3) * 1.4);
        }
}
static void paint_front(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)  /* the river, and what hangs and grows in front */
{
    const struct jungle *j = &s->jungle;
    const double dark = s->night, bright = 1 - .35 * s->rain, high = gust(s, x, 0), low = gust(s, x, 1), wave = noise(.9 * x - 1.5 * s->time, .3 * v, .3 * s->time, s->seed + 3);
    const double water = part(v, -9, .6, s->grain), foam = bump(x - j->fall, 1.6);
    (void)p;
    *c = fade(*c, plus(fade(hex(0x106482), hex(0x06243E), dark), fade(hex(0x5A8278), hex(0x20405E), dark), clamp(2 * wave - .9, 0, 1) + foam), water);
    const double hang = clamp(v - (4.3 + .35 * sin(.9 * x + (double)(s->seed % 7)) + .25 * sin(2.3 * x) - .7 * high) + .5, 0, 1);
    *c = fade(*c, dim(fade(hex(0x147810), hex(0x05341A), dark), bright * (.5 + .9 * high)), hang);
    const double fern = clamp(1.35 + .55 * sin(1.3 * x + (double)(s->seed % 11)) + .6 * low - v + .5, 0, 1) * clamp(v, 0, 1) * clamp(fabs(x - j->fall) - 1.3, 0, 1);
    *c = fade(*c, dim(fade(hex(0x4CB41A), hex(0x073E1C), dark), bright * (.5 + .9 * low)), fern);
    if (s->hour > 4.5 && s->hour < 9)  /* the mist of the morning */
        *c = fade(*c, hex(0xAAB4AA), .55 * bump(s->hour - 6.6, 1) * clamp(1.4 * noise(.25 * x + .15 * s->time, .5 * v, .1 * s->time, s->seed + 4) + .4 - .15 * v, 0, 1));
}
static void paint_drops(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)  /* after the rain it drips from leaf to leaf */
{
    const double n = floor(x), beat = s->time / (1.6 + 2 * chance(s->seed, whole(n), 264)) + chance(s->seed, whole(n), 265), t = wrap(beat) * 3, at = 4.4 - 5 * t * t;
    if (t < 1 && chance(s->seed ^ whole(n), whole(beat), 266) < .7)
        *c = fade(*c, hex(0xC8F0FF), p->a * clamp(1 - fabs(v - at), 0, 1));
}
static void draw_jungle(struct scene *s, double ahead)
{
    static const uint32_t blooms[] = {0xFF1E78, 0xFF7800, 0xFFDC28};
    const struct jungle *j = &s->jungle;
    const double dark = s->night, light = 1 - .55 * dark - .2 * s->rain, t = s->time;
    s->grain = s->screen[0].grain;
    every(s, paint_wood, ALL, ALL, 1);
    if (j->snake.way)  /* along a branch */
        for (int i = 9; i >= 0; i--) {
            const double x = j->snake.x + j->snake.way * (1.1 * ahead - .62 * i);
            disc(s, x, 2.9 + .6 * sin(1.5 * x), i ? .5 : .62, dim(hex(i % 3 == 1 ? 0x3A2400 : i ? 0xFFC800 : 0xFF6E00), light), 1, 1);
        }
    if (j->beast.kind == TIGER || j->beast.kind == ELEPHANT) {
        const double way = j->beast.way, x = j->beast.x, step = sin(4 * x);
        const int big = j->beast.kind == ELEPHANT;
        const struct rgb skin = dim(hex(big ? 0x8C8C9B : 0xFF7800), light), shade = dim(hex(big ? 0x50505A : 0x281000), light);
        for (int i = 0; i < 4; i++)
            box(s, x + (i - 1.5) * (big ? 1.3 : .95) - .35 + .3 * step * (i % 2 ? 1 : -1), .3, x + (i - 1.5) * (big ? 1.3 : .95) + .35 + .3 * step * (i % 2 ? 1 : -1), 1.6, i % 2 ? skin : shade, 1);
        disc(s, x, big ? 2.7 : 1.95, big ? 2.6 : 1.8, skin, 1, big ? .55 : .42);
        if (!big)
            for (int i = 0; i < 3; i++)
                line(s, x - 1.1 + i, 1.4, x - .9 + i, 2.7, .5, shade, .9);
        disc(s, x + way * (big ? 3.1 : 2.1), big ? 3 : 2.3, big ? 1.1 : .75, skin, 1, 1);
        if (big) {
            line(s, x + way * 4, 2.8, x + way * (4.5 + .4 * sin(t)), .9, .8, shade, 1);
            line(s, x + way * 3.7, 2.2, x + way * 4.6, 1.9, .5, hex(0xFFFFF0), light);
        } else
            line(s, x - way * 1.7, 2.1, x - way * 3, 2.7 + .4 * sin(1.7 * t), .5, skin, 1);
    }
    if (j->ape.way) {  /* from branch to branch */
        const double x = j->ape.x + j->ape.way * 2.6 * ahead * (j->fright <= .5), n = floor(x / 3.2), grip = (n + .5) * 3.2, v = 4.4 - 1.7 * (1 - pow(fabs(x - grip) / 1.6, 2));
        line(s, grip, 5.4, x, v, .5, dim(hex(0x5A3414), light), 1);
        disc(s, x, v, .85, dim(hex(0xA0642D), light), 1, 1);
        disc(s, x + .5 * j->ape.way, v + .55, .4, dim(hex(0xF0BE8C), light), 1, 1);
    }
    for (int i = 0; i < j->flock.count; i++) {
        const double at = j->flock.flies ? clamp((j->flock.age + ahead - .2 * i) / flight(s), 0, 1) : 1, sit = 1.05 * (i - .5 * j->flock.count), air = at > 0 && at < 1;
        disc(s, j->flock.from + (j->flock.to - j->flock.from) * at + sit, PERCH + 4 * j->flock.dip * at * (1 - at) * (1 + .15 * (i % 3)) + (air ? .3 * sin(13 * t + 2 * i) : 0),
             air ? .55 : .4, s->e->color[(uint32_t)i % s->e->look.count], (air ? 1 : .8) * (1 - .85 * dark * !air) * (1 - .3 * dark), 1);
    }
    every(s, paint_front, ALL, ALL, 1);
    for (uint64_t i = 0; i < 24; i++) {  /* flowers, which close for the night */
        const double x = s->left + (s->right - s->left) * chance(s->seed, i, 267);
        if (fabs(x - j->fall) > 2)
            disc(s, x, .95 + (i % 3 == 0) * .95 * (chance(s->seed, i, 268) < .5), .34, hex(blooms[i % 3]), .15 + .8 * s->sun, 1);
    }
    if (s->sun > .5)
        for (uint64_t i = 0; i < 3; i++)  /* blue butterflies */
            disc(s, 9 * sin(.09 * t + 2.1 * (double)i) + 1.5 * sin(.9 * t + (double)i), 2.6 + 1.2 * sin(.33 * t + (double)i) + .4 * sin(3.1 * t + (double)i), .45, hex(0x28A0FF),
                 (.45 + .45 * sin(7 * t + (double)i)) * (1 - s->rain) * (1 - j->fright), 1);
    const double open = j->beast.kind == EYES ? clamp(2 * j->beast.age - 1, 0, 1) * clamp(4 * (j->beast.stay - j->beast.age), 0, 1) * (fabs(wrap(j->beast.age / 3.1) - .6) > .03) : 0;
    if (open > 0) {
        const double x = j->beast.x + .5 * sin(.8 * j->beast.age);
        for (int side = -1; side < 2; side += 2) {
            disc(s, x + 1.1 * side, j->beast.v, .55, hex(0xFFC800), open, 1);
            gleam(s, x + 1.1 * side, j->beast.v, .7, .5, hex(0x785000), .6 * open);
        }
    }
    if (dark > .3)
        for (uint64_t i = 0; i < 22; i++) {  /* fireflies: each with a beat of its own, dark while something big is near */
            const double x = s->left + (s->right - s->left) * chance(s->seed, i, 269) + 1.5 * sin(.21 * t + (double)i), v = 1.5 + 2.7 * chance(s->seed, i, 270) + .5 * sin(.5 * t + 2 * (double)i);
            const double beat = j->chorus > 0 ? sin(PI * t) : sin(t * (.9 + .6 * chance(s->seed, i, 271)) + 7 * (double)i);
            gleam(s, x, v, .55, .5, hex(0xBEFF28), dark * (1 - s->rain) * pow(most(0, beat), 3) * (j->fright > .3 && fabs(x - j->fear) < 6 ? 1 - j->fright : 1));
        }
    if (s->rain > .02)
        every(s, paint_rain, ALL, ALL, s->rain);
    if (s->wet > .08 && s->rain < .5)
        every(s, paint_drops, ALL, ALL, least(1, 2 * s->wet) * (1 - 2 * s->rain));
    const double flash = exp(-3 * j->flash) * (1 + .15 * sin(20 * j->flash));  /* one strike that dies away: several would be too many flashes in a second */
    if (flash > .01)
        gleam(s, 0, 4, 60, 9, hex(0xB4C8FF), .7 * flash);
    s->mood = fade(dim(fade(hex(0x28822A), hex(0x06281E), dark), 1 - .4 * s->rain), hex(0xFF9646), .3 * s->dusk);
    s->mood = plus(s->mood, hex(0xB4C8FF), .7 * flash);
}
static struct rgb cast_jungle(const struct scene *s, double x, double v, int flat)
{
    const struct jungle *j = &s->jungle;
    struct rgb c = dim(s->mood, .65 + .7 * gust(s, x, 1));
    (void)v, (void)flat;
    c = plus(c, fade(hex(0x5AC8FF), hex(0x1E4682), s->night), .6 * bump(x - j->fall, 2));
    if (j->flock.flies)
        c = plus(c, hex(0xFF5A0A), .4 * (1 - s->night) * bump(x - j->flock.from - (j->flock.to - j->flock.from) * clamp(j->flock.age / flight(s), 0, 1), 1.5));
    return c;
}

/* ---- the jungle, seen from above ---- */

static double river(const struct scene *s, double x) { return 1.5 * sin(.28 * x + s->canopy.phase) + .9 * sin(.61 * x + 2 * s->canopy.phase); }

static void begin_canopy(struct scene *s)
{
    struct canopy *k = &s->canopy;
    *k = (struct canopy){0};
    k->phase = 2 * PI * toss(s);
    k->village = -8 + 16 * toss(s);
    k->next = 3 + 12 * toss(s);
    k->soon = 5 + 20 * toss(s);
    for (int i = 0; i < 5; i++) {
        k->egret[i].x = -10 + 4.4 * i + 3 * toss(s);
        k->egret[i].side = toss(s) < .5 ? -1 : 1;
    }
}
static void canopy_tick(struct scene *s, double dt)
{
    struct canopy *k = &s->canopy;
    const double life = .4 + 1.2 * s->e->look.value[V4E_DENSITY];
    k->flight.age += dt;
    k->next -= dt * life;
    if (k->next < 0) {
        const double way = toss(s) < .5 ? 0 : PI;
        k->flight.way = way + .5 * (toss(s) - .5);
        k->flight.x = way > 0 ? least(s->right, 16) + 2 : most(s->left, -16) - 2;
        k->flight.y = -1.5 + 3 * toss(s) - tan(k->flight.way) * k->flight.x;  /* over the middle of the picture */
        k->flight.count = 5 + 2 * (int)(4 * toss(s));
        k->flight.age = 0;
        k->next = 28 + 35 * toss(s);
    }
    k->soon -= dt * life;
    if (!k->canoe.way && k->soon < 0) {
        k->canoe.way = toss(s) < .5 ? -1 : 1;
        k->canoe.x = k->canoe.way > 0 ? most(s->left, -16) - 2 : least(s->right, 16) + 2;
    }
    if (k->canoe.way) {
        k->canoe.x += k->canoe.way * .95 * dt;
        if (fabs(k->canoe.x) > 19) {
            k->canoe.way = 0;
            k->soon = 25 + 45 * toss(s);
        }
    }
    for (int i = 0; i < 5; i++) {
        const int danger = k->canoe.way && fabs(k->canoe.x - k->egret[i].x) < 3.2;
        if (danger)
            k->egret[i].away = 1;
        else if (k->egret[i].away && toss(s) < dt / 12)
            k->egret[i].away = 0;
        k->egret[i].up = clamp(k->egret[i].up + (k->egret[i].away ? dt / 2.5 : -dt / 4), 0, 1);
    }
}
static void paint_canopy(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    static const uint32_t leaf[] = {0x228A1C, 0x3CB428, 0x8CC81E, 0x1A7846, 0xBEAA28};
    const double gx = floor(x / 2.3), gy = floor(v / 2.1), dark = s->night, bend = river(s, x), slope = river(s, x + .5) - river(s, x - .5);
    double best = 99, side = 0;
    uint64_t tree = 0;
    (void)p;
    for (int a = -1; a < 2; a++)  /* the nearest crown */
        for (int b = -1; b < 2; b++) {
            const uint64_t id = hash(s->seed, whole(gx + a), whole(gy + b));
            const double dx = x - (gx + a + .2 + .6 * chance(id, 0, 1)) * 2.3, dv = v - (gy + b + .2 + .6 * chance(id, 1, 1)) * 2.1, d = dx * dx + dv * dv;
            if (d < best)
                best = d, tree = id, side = dx + dv;
        }
    const double pick = chance(tree, 2, 1), sway = .22 * (gust(s, x + .4 * v, 0) - .4);
    const struct rgb crown = hex(leaf[pick < .3 ? 0 : pick < .55 ? 1 : pick < .72 ? 2 : pick < .95 ? 3 : 4]);
    *c = dim(fade(under(crown, s->tint), dim((struct rgb){.1 + .3 * crown.r, .1 + .55 * crown.g, .3 + .2 * crown.b}, .42), dark), clamp(1.2 - .45 * sqrt(best) + .16 * side + sway, .3, 1.3));
    const double water = clamp(1.2 - fabs(v - bend) / sqrt(1 + slope * slope), 0, 1), wave = noise(.8 * x - 1.1 * s->time, .8 * v, .4 * s->time, s->seed + 3);
    *c = fade(*c, plus(fade(day(s, 0x0E6EB4, 1), hex(0x0C2E78), dark), fade(hex(0x6E9688), hex(0x50609A), dark), clamp(2.2 * wave - 1.1, 0, 1)), water);
    *c = dim(*c, 1 - (.6 - .25 * dark) * clamp(5 * (noise(.16 * x - .35 * s->time, .22 * v + .1 * s->time, 0, s->seed + 5) - .54 + .12 * s->rain), 0, 1));  /* shadows of clouds */
}
static void draw_canopy(struct scene *s, double ahead)
{
    const struct canopy *k = &s->canopy;
    const double dark = s->night, t = s->time, home = river(s, k->village) + (river(s, k->village) > 0 ? -2.1 : 2.1);
    const struct rgb white = fade(hex(0xFFFFFF), hex(0x8C96BE), dark);
    s->grain = s->screen[0].grain;
    every(s, paint_canopy, ALL, ALL, 1);
    for (int i = 0; i < 3; i++)  /* huts around a fire */
        disc(s, k->village + 1.4 * (i - 1), home + (i == 1 ? .8 : -.2), .5, day(s, 0xC88C46, 1), .9 - .4 * dark, 1);
    if (dark > .2) {
        const double fire = .7 + .3 * hill(5 * t, s->seed + 6);
        gleam(s, k->village, home - .1, 1.8, 1.6, hex(0xC85A0A), dark * fire * (1 - .7 * s->rain));
        disc(s, k->village, home - .1, .45, hex(0xFFAA28), dark * fire * (1 - .7 * s->rain), 1);
    }
    if (k->canoe.way) {
        const double x = k->canoe.x + .95 * k->canoe.way * ahead, a = x - .8 * k->canoe.way, b = x + .8 * k->canoe.way;
        line(s, a, river(s, a), x - 3 * k->canoe.way, river(s, x - 3 * k->canoe.way), .5, white, .4);
        line(s, a, river(s, a), b, river(s, b), .8, fade(day(s, 0xFF7814, 1), hex(0x8C4614), dark), 1);
        disc(s, b, river(s, b), .4, hex(0xFFD26E), dark, 1);
        gleam(s, b, river(s, b), 1.1, 1.1, hex(0xC88228), .8 * dark);
    }
    for (int i = 0; i < 5; i++) {  /* the shadow falls below and to the right, the farther the higher */
        const double up = k->egret[i].up, x = k->egret[i].x + 6 * up * up * (i % 2 ? 1 : -1), v = river(s, k->egret[i].x) + k->egret[i].side * (1.35 + 5 * up);
        disc(s, x + up, v - up, .35, hex(0), .5 * smooth(4 * up) * (1 - up), 1);
        disc(s, x, v, .36, white, (up > .02 ? .7 + .3 * sin(8 * t + i) : .85) * smooth(4 * (1 - up)), 1);
    }
    for (int i = 0; i < k->flight.count && k->flight.age < 20; i++) {
        const double q = i - k->flight.count / 2, far = 2.7 * (k->flight.age + ahead) - .95 * fabs(q), c = cos(k->flight.way), n = sin(k->flight.way);
        const double x = k->flight.x + far * c - .8 * q * n, v = k->flight.y + (k->flight.x + far * c) * tan(k->flight.way) + .8 * q * c;
        disc(s, x + 1.3, v - 1.3, .4, hex(0), .45 * (1 - dark), 1);
        disc(s, x, v, .43, white, .72 + .28 * sin(7 * t + i), 1);
    }
    if (s->rain > .02)
        every(s, paint_splashes, ALL, ALL, s->rain);
    s->mood = fade(day(s, 0x288A2E, .9), hex(0x082A3A), dark);
}
static struct rgb cast_canopy(const struct scene *s, double x, double v, int flat)
{
    const struct canopy *k = &s->canopy;
    struct rgb c = dim(s->mood, .65 + .6 * gust(s, x, 1));
    (void)flat, (void)v;
    if (k->canoe.way)
        c = plus(c, fade(hex(0x1450A0), hex(0xC88228), s->night), .5 * bump(x - k->canoe.x, 2.5));
    return plus(c, hex(0xC85A0A), .6 * s->night * bump(x - k->village, 2.5) * (.7 + .3 * hill(5 * s->time, s->seed + 6)));
}

/* ---- a street, seen from the pavement ---- */

enum { WALKER, DOG, CHILD, CYCLIST };
#define SHOP 6.2  /* wide */

static double shop_x(const struct scene *s, double n) { return n * SHOP - SHOP * chance(s->seed, 0, 280); }
static struct rgb sign_of(const struct scene *s, double n)
{
    static const uint32_t signs[] = {0xFF1E3C, 0x00C8FF, 0xFF00C8, 0x3CFF50, 0xFFA000, 0x7850FF};
    return hex(signs[(int)(6 * chance(s->seed, whole(n), 281))]);
}
static double open_at(const struct scene *s, double n)  /* 0 to 1: whether a shop has its lights on. Some close early, bars late */
{
    const double h = s->hour < 5 ? s->hour + 24 : s->hour, till = 20 + 8 * chance(s->seed, whole(n), 282), from = 7 + 2 * chance(s->seed, whole(n), 283);
    return smooth((h - from) * 6) * smooth((till - h) * 6);
}

static void somebody(struct scene *s, int anywhere)
{
    static const uint32_t shades[] = {0xFF3CA0, 0x28DCC8, 0xFFE63C, 0x5078FF, 0xF0F0F0, 0xFF5A1E};
    struct pavement *k = &s->pavement;
    const double kind = toss(s), door = toss(s), place = toss(s);
    struct passerby p = {.kind = kind < .62 ? WALKER : kind < .74 ? DOG : kind < .86 ? CHILD : CYCLIST, .way = toss(s) < .5 ? -1 : 1, .pace = .9 + .9 * toss(s), .patience = toss(s)};
    p.coat = any_paint(s);
    p.shade = hex(shades[(int)(6 * toss(s))]);
    p.x = anywhere ? -15 + 30 * place : p.way > 0 ? most(s->left, -20) - 2 : least(s->right, 20) + 2;
    if (p.kind == CYCLIST)
        p.pace = 4 + 2 * toss(s);
    else if (p.kind == WALKER && door < .55) {  /* looks at a window, or goes into a shop that is open */
        const double n = floor((-8 + 16 * toss(s)) / SHOP), x = shop_x(s, n) + (door < .3 ? 2.4 : 4.85);
        if ((x - p.x) * p.way > 1) {
            if (door < .3)
                p.stop = x, p.stay = 2.5 + 5 * toss(s);
            else if (open_at(s, n) > .5)
                p.door = x, p.enters = 1;
        }
    }
    if (k->folks < FOLK)
        k->folk[k->folks++] = p;
}
static void begin_street(struct scene *s)
{
    struct pavement *k = &s->pavement;
    *k = (struct pavement){0};
    for (int i = 0; i < 14 * s->e->look.value[V4E_DENSITY]; i++)
        somebody(s, 1);
    k->soon = 15 + 30 * toss(s);
    k->lost = 99;
}
static void street_tick(struct scene *s, double dt)
{
    struct pavement *k = &s->pavement;
    const double h = s->hour, busy = (h < 5.5 ? .15 : h < 10 ? .9 : h < 16.5 ? .7 : h < 20.5 ? 1 : .6) * (1 - .35 * s->rain) * s->e->look.value[V4E_DENSITY] * 2;
    k->next -= dt * busy;
    if (k->next < 0) {
        k->next = .8 + 3.6 * toss(s);
        somebody(s, 0);
    }
    for (int i = 0; i < k->folks; i++) {
        struct passerby *p = &k->folk[i];
        const double pace = p->pace * (p->kind == CYCLIST ? 1 : 1 + .5 * s->rain);  /* in the rain everybody hurries */
        if (p->stay > 0 && (p->x - p->stop) * p->way >= 0)
            p->stay -= dt * (1 + 2 * s->rain);
        else {
            p->x += p->way * pace * dt;
            p->step += pace * dt;
        }
        if (p->kind == CHILD && k->lost > 60 && p->patience < .3 && fabs(p->x) < 6 && toss(s) < dt / 12) {
            k->lost = 0;
            k->lost_x = p->x + .8;
            p->patience = 2;  /* the balloon is gone */
        }
        if (p->x < most(s->left, -20) - 3 || p->x > least(s->right, 20) + 3 || (p->enters && (p->x - p->door) * p->way > 0))
            *p-- = k->folk[--k->folks], i--;
    }
    k->lost += dt;
    k->bus += k->bus_v * dt;
    if (k->bus_v && fabs(k->bus) > 40)
        k->bus_v = 0;
    k->soon -= dt * !k->bus_v;
    if (k->soon < 0) {
        k->bus_v = (toss(s) < .5 ? -1 : 1) * (8 + 3 * toss(s));
        k->bus = k->bus_v > 0 ? -36 : 36;
        k->soon = 45 + 60 * toss(s);
    }
}
static void paint_front_row(const struct scene *s, const struct shape *p, double x, double v, struct rgb *c)
{
    const double dark = s->night, n = floor((x - shop_x(s, 0)) / SHOP), x0 = shop_x(s, n), on = open_at(s, n), wet = s->wet * (.45 + .55 * dark);
    const struct rgb sign = sign_of(s, n), pane = fade(day(s, 0x5C6884, 1), dim(hex(0x5E380E), .25 + .5 * on), dark);
    const double front = part(v, .6, 4, s->grain) * part(x, x0 + .2, x0 + 5.9, s->grain), glass = chance(s->seed, whole(n), 284) < .16 && on > .5 ? .55 + .45 * hill(3 * s->time, s->seed + whole(n)) : 1;
    struct rgb ground = fade(day(s, 0x545864, 1), hex(0x0C0E20), dark);
    (void)p;
    *c = fade(day(s, 0x3C425C, 1), hex(0x0A0A1C), dark);
    *c = fade(*c, pane, front * part(x, x0 + .2, x0 + 4.2, s->grain));
    *c = fade(*c, fade(day(s, 0x28304A, 1), dim(hex(0x3C2408), .3 + .4 * on), dark), front * part(x, x0 + 4.3, x0 + 5.4, s->grain));
    const double lit = (.3 + .7 * on) * glass * part(v, 4.4, 5.7, s->grain) * part(x, x0 + .6, x0 + 4.8, s->grain);  /* the lights over the shop */
    *c = fade(*c, dim(fade(under(sign, s->tint), sign, on), .5 + .5 * on), (.75 + .25 * dark) * lit);
    if (wet > .01)  /* they shiver on the wet ground */
        for (int i = -1; i < 2; i++)
            ground = plus(ground, sign_of(s, n + i), .75 * wet * open_at(s, n + i) * bump(x - x0 - i * SHOP - 2.7 + .35 * sin(2 * s->time + 1.3 * x), 1.7));
    *c = fade(*c, ground, part(v, -9, .6, s->grain));
}
static void draw_street(struct scene *s, double ahead)
{
    const struct pavement *k = &s->pavement;
    const double dark = s->night, light = 1 - .22 * dark;
    const struct rgb skin = dim(hex(0xF0B482), light);
    s->grain = s->screen[0].grain;
    every(s, paint_front_row, ALL, ALL, 1);
    for (int i = 0; i < k->folks; i++) {
        const struct passerby *p = &k->folk[i];
        const int stands_still = p->stay > 0 && (p->x - p->stop) * p->way >= 0;
        const double small = p->kind == CHILD ? .66 : 1, x = p->x + (stands_still ? 0 : p->way * p->pace * ahead), stride = stands_still ? .1 : .5 * sin(2.6 * p->step / small);
        const double here = p->enters ? clamp(2 * fabs(p->x - p->door), 0, 1) : 1, shade = clamp(6 * (s->rain - .2 - .4 * fmod(p->patience, 1)), 0, 1) * (p->kind != CHILD);
        const struct rgb coat = dim(p->coat, light), legs = dim(p->coat, .4);
        if (s->wet > .1)
            box(s, x - .6, -.6, x + .6, .5, dim(p->coat, .55), .75 * s->wet * here);
        if (p->kind == CYCLIST) {
            const double turn = .06 * sin(3 * p->step);
            for (int side = -1; side < 2; side += 2)
                disc(s, x + 1.15 * side, .95, .55, day(s, 0xC8D2DC, 1 - .3 * dark), 1, 1);
            line(s, x - 1, 1.2, x + .9 * p->way, 1.6 + turn, .5, coat, 1);
            box(s, x - .6, 1.6, x + .6, 2.5, dim(p->shade, light), 1);
            disc(s, x + .35 * p->way, 2.9, .5, skin, 1, 1);
            disc(s, x + 1.7 * p->way, 1.6, .35, hex(0xFFFADC), dark, 1);
            gleam(s, x + 3 * p->way, 1.2, 1.4, .7, hex(0xFFF0C8), .6 * dark);
            disc(s, x - 1.8 * p->way, 1.5, .35, hex(0xFF0A00), dark, 1);
            continue;
        }
        line(s, x, 1.5 * small, x + stride, .7, .6, legs, here);
        line(s, x, 1.5 * small, x - stride, .7, .6, dim(legs, .6), here);
        box(s, x - .75 * small, 1.45 * small, x + .75 * small, 2.45 * small, coat, here);
        disc(s, x, 2.88 * small + .05 * fabs(stride), .5, skin, here, 1);
        if (shade > 0)
            box(s, x - 1.4 * shade, 3.35, x + 1.4 * shade, 4.25, dim(p->shade, light), here * shade);
        if (p->kind == DOG) {
            const double at = x + p->way * (2.1 + .3 * sin(.8 * p->step));
            box(s, at - .7, .6, at + .7, 1.35, dim(hex(0xAA6428), light), 1);
            disc(s, at + .8 * p->way, 1.5, .36, dim(hex(0xC87832), light), 1, 1);
        }
        if (p->kind == CHILD && p->patience < 1.5) {
            line(s, x + .4, 1.6, x + .8 + .2 * sin(1.7 * s->time), 3.4, .25, hex(0xC8C8C8), .5);
            disc(s, x + .8 + .2 * sin(1.7 * s->time), 3.8, .6, dim(p->shade, light), 1, 1);
        }
    }
    if (k->lost < 12)
        disc(s, k->lost_x + .5 * sin(1.3 * k->lost), 3.8 + .28 * k->lost, .6, hex(0xFF1E1E), 1, 1);
    if (k->bus_v) {  /* close by, so large, and gone in a moment */
        const double x = k->bus + k->bus_v * ahead, way = k->bus_v > 0 ? 1 : -1;
        const struct rgb paint = dim(s->e->color[whole(fabs(k->bus_v) * 1000) % s->e->look.count], .85 - .4 * dark);
        box(s, x - 7, -.5, x + 7, 4.5, paint, 1);
        for (int i = 0; i < 5; i++)
            box(s, x - 6.4 + 2.65 * i, 2.3, x - 4.3 + 2.65 * i, 4, fade(day(s, 0x32405A, 1), hex(0xFFE6AA), most(dark, .5 * s->dusk)), 1);
        for (int side = -1; side < 2; side += 2)
            disc(s, x + 4.6 * side, .1, 1.1, hex(0x08080A), 1, 1);
        gleam(s, x + 8 * way, .9, 1.8, 1.1, hex(0xFFF5DC), .8 * dark);
        disc(s, x - 7 * way, .95, .5, hex(0xFF0A00), 1, 1);
    }
    if (s->rain > .02)
        every(s, paint_rain, ALL, ALL, .8 * s->rain);
    s->mood = fade(day(s, 0x5C6684, 1), hex(0x120E20), dark);
}
static struct rgb cast_street(const struct scene *s, double x, double v, int flat)  /* the lights of the shop above it, and who passes */
{
    const struct pavement *k = &s->pavement;
    const double n = floor((x - shop_x(s, 0)) / SHOP), dark = .25 + .75 * s->night;
    struct rgb c = dim(s->mood, .8);
    (void)v, (void)flat;
    for (int i = -1; i < 2; i++)
        c = plus(c, sign_of(s, n + i), .6 * dark * open_at(s, n + i) * bump(x - shop_x(s, n + i) - 2.7, 1.8));
    for (int i = 0; i < k->folks; i++)
        c = fade(c, dim(k->folk[i].coat, .8), .55 * bump(x - k->folk[i].x, .9));
    if (k->bus_v)
        c = fade(c, fade(dim(s->mood, .5), hex(0xFFE6AA), .6 * s->night), .9 * smooth(7.5 - fabs(x - k->bus)));
    return c;
}

/* ---- where the lights are in the picture ---- */

/* A field is a device with at least 16 lights of which some are inside and not only around its edge. */
static void find_screens(struct scene *s, const struct v4e *e)
{
    int lights[V4E_DEVICES] = {0}, inner[V4E_DEVICES] = {0};
    struct box whole[V4E_DEVICES];
    for (int i = 0; i < e->device_count; i++)
        whole[i] = (struct box){INFINITY, -INFINITY, INFINITY, -INFINITY, 0, 0};
    s->field = 0;
    for (int i = 0; i < e->led_count; i++) {
        const struct led *k = &e->led[i];
        const struct box *own = &e->own[k->device];
        if (k->zone == V4E_NODE)
            continue;
        lights[k->device]++;
        struct box *b = &whole[k->device];
        *b = (struct box){least(b->left, k->x), most(b->right, k->x), least(b->top, k->y), most(b->bottom, k->y), 0, 0};
        inner[k->device] += fabs(k->x - own->cx) < .3 * width_of(own) && fabs(k->y - own->cy) < .3 * height_of(own);
    }
    for (int i = 0; i < e->device_count; i++) {
        const struct box *b = &e->own[i];
        if (lights[i] < 16 || inner[i] * 12 < lights[i] || height_of(b) < 1.5 || width_of(b) < 2)
            continue;
        const double unit = least(height_of(b) / 5, width_of(b) / 7), pitch = sqrt((width_of(b) + 1) * (height_of(b) + 1) / lights[i]);
        const struct screen one = {*b, unit, height_of(b) / 5, clamp(pitch / unit, .4, 3), 0, i, whole[i]};
        int at = s->field++;
        if (at && lights[i] > lights[s->screen[0].device]) {
            s->screen[at] = s->screen[0];
            at = 0;
        }
        s->screen[at] = one;
    }
    if (!s->field)
        s->screen[0] = (struct screen){e->all, 1, 1, 1, 0, -1, e->all};
    const struct screen *main = &s->screen[0];
    s->left = clamp((e->desk[0] / KEY - main->box.cx) / main->unit, -WIDEST, -7);
    s->right = clamp((e->desk[2] / KEY - main->box.cx) / main->unit, 7, WIDEST);
    s->under = clamp((main->box.cy - e->desk[3] / KEY) / main->unit, -14, -4);
    s->over = clamp((main->box.cy - e->desk[1] / KEY) / main->unit, 4, 14);
}

/* Every point of view is a design of its own. `cast`: what the scene throws on a light that shows no picture; `flat`: one of several, along a strip. */
static const struct view {
    void (*begin)(struct scene *s);
    void (*tick)(struct scene *s, double dt);
    void (*draw)(struct scene *s, double ahead);
    struct rgb (*cast)(const struct scene *s, double x, double v, int flat);
} VIEWS[WORLDS][3] = {
    [CAR] = {{begin_yard, yard_tick, draw_yard, cast_yard}, {begin_drive, drive_tick, draw_side, cast_side}, {begin_drive, drive_tick, draw_behind, cast_side}},
    [CITY] = {{begin_town, town_tick, draw_town, cast_town}, {begin_skyline, skyline_tick, draw_skyline, cast_skyline}},
    [JUNGLE] = {{begin_canopy, canopy_tick, draw_canopy, cast_canopy}, {begin_jungle, jungle_tick, draw_jungle, cast_jungle}},
    [STREET] = {[V4E_FROM_THE_SIDE] = {begin_street, street_tick, draw_street, cast_street}},
};

static void begin_scene(struct v4e *e, int world, int view)
{
    struct scene *s = e->scene;
    uint64_t moment;
    memcpy(&moment, &e->last, sizeof moment);
    memset(s, 0, sizeof *s);
    s->e = e;
    s->seed = hash((uint64_t)e->look.value[V4E_SEED], moment, 200);
    s->began = 1;
    s->world = world;
    s->view = view;
    s->ticked = -TICK / 2;  /* so a frame rate that divides the steps never meets the edge of one */
    find_screens(s, e);
    s->stamp = e->layout_total;
    s->hour = 6 + 14 * toss(s);  /* never in the dead of night, when little happens */
    s->raining = toss(s) < .15;
    s->turn = 30 + 90 * toss(s);
    s->rain = s->wet = e->look.value[V4E_WEATHER] == RAINY || (e->look.value[V4E_WEATHER] == ANY_WEATHER && s->raining);
    VIEWS[world][view].begin(s);
}

static void run_scene(struct v4e *e, int world, double passed)
{
    struct scene *s = e->scene;
    const int view = world == STREET ? V4E_FROM_THE_SIDE : (int)e->look.value[V4E_VIEW];
    const struct view *way = &VIEWS[world][view];
    if (!s->began || s->view != view)
        begin_scene(e, world, view);
    if (s->stamp != e->layout_total) {
        find_screens(s, e);
        s->stamp = e->layout_total;
    }
    s->time += least(SKIP, passed * e->look.value[V4E_PACE]);
    for (; s->ticked + TICK <= s->time; s->ticked += TICK) {
        weather_tick(s, TICK);
        set_sky(s);
        way->tick(s, TICK);
    }
    set_sky(s);
    s->shapes = 0;
    way->draw(s, s->time - s->ticked);
}

static struct rgb scene(const struct frame *f, const struct spot *k)
{
    const struct scene *s = f->e->scene;
    const struct screen *main = &s->screen[0], *mine = NULL;
    const int own = f->stage != &f->e->all;
    for (int i = 0; i < s->field && !mine; i++) {
        const struct box *b = &s->screen[i].whole;
        if (own ? s->screen[i].device == k->led->device : k->x >= b->left - .75 && k->x <= b->right + .75 && k->y >= b->top - .75 && k->y <= b->bottom + .75)
            mine = &s->screen[i];
    }
    if (!mine || k->led->alone) {
        const double x = (k->led->x - (own ? f->stage->cx : main->box.cx)) / main->unit, v = ((own ? f->stage->cy : main->box.cy) - k->led->y) / main->unit;
        return VIEWS[s->world][s->view].cast(s, clamp(x, s->left, s->right), v, !k->led->alone);
    }
    const double x = own ? (k->x - mine->box.cx) / mine->unit : (k->x - main->box.cx) / main->unit;
    const double v = s->view == V4E_FROM_ABOVE ? ((own ? mine : main)->box.cy - k->y) / (own ? mine : main)->unit : (mine->box.bottom - k->y) / mine->high;
    return shown(s, clamp(x, s->left, s->right), v, own ? mine->grain : most(mine->grain, main->grain));
}
