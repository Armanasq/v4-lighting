/*
 * Games that play themselves on the lights. Part of engine.c, which includes this file.
 *
 * Every game is simulated: it has its rules, a player inside who decides and errs, and chance, drawn from the
 * "Variation" and from the time at which it started. So no two games are alike, and the same calls still give the same
 * bytes. What happens is worked out once, at the moment it is decided, together with the time each step takes; a frame
 * only looks up where things are by now. So the course is the same at any frame rate. Time that nobody saw, of more than
 * PAUSE seconds between two frames, does not count: the game waits.
 *
 * The picture lies on the devices that have lights all over (fields), on each of them the same game, turned as the
 * device is. What the game lights up beside it is mood: a mat, a strip, a mouse. Laid out on the whole desk, everything is field.
 */
enum { TALL = 26, WIDE = 11, DEEP = 3, WAYS = 28, KINDS = 7 };
#define PAUSE 2.0
#define ASIDE -1           /* what where() says of a light that is not on a field */

struct field { double x, y, c, s, left, top, wide, high; int whole, upright; };  /* in keys, turned with the device; wide is its long side */

struct way { double at; int turn, a, b; };  /* from this moment on: quarter turns, and the cell of its corner */
struct piece {
    int kind, ways, z, top;        /* z: the layer it comes to rest on; top: the one it enters at */
    double enter, speed, drop, land;  /* moments, and layers per second until it is dropped */
    struct way way[WAYS];
};
enum doing { FALLS, LIES, OVER };  /* a piece is on its way; it has landed, and full lines go; the game has ended */
enum ending { CRUMBLES, SLIPS, BURNS, CLEARED };
/* Falling blocks. Seen from the side a layer is one line of 6 cells and the pieces stand upright; seen from above it is a
 * floor of 11 x 3, and pieces lie flat. The rest is the same for both. */
struct blocks {
    int above, a, b, tall;         /* cells of a layer, and how many layers fit */
    uint64_t layer[TALL], full, across, along;  /* across, along: cells that have a neighbor to that side */
    uint8_t kind[TALL][WIDE * DEEP];
    uint8_t color[KINDS];
    struct piece now;
    int tint;                      /* all colors of a game lean a little toward this one of the palette */
    int next, bag, count, lines, played, gone[TALL];
    enum doing doing;
    enum ending ending;
    double since, until, skill;
};

struct games {
    double clock;                  /* seconds played, at the usual speed */
    uint64_t seed, draws, stamp;   /* stamp: which layout the fields are for */
    int running, variation;
    struct field field[V4E_DEVICES + 1];  /* the last is the whole desk */
    int main;                      /* the field with the most lights, or -1 */
    struct blocks blocks;
};

/* ---- shared by all games ---- */

static double luck(struct games *g) { return unit(hash(g->seed, ++g->draws, 171)); }
static int pick(struct games *g, int count) { return (int)(luck(g) * count); }
static double between_(struct games *g, double low, double high) { return low + (high - low) * luck(g); }
static double slip(struct games *g)  /* mostly within 1 of zero, now and then far more */
{
    const double u = clamp(luck(g), .001, .999);
    return .55 * log(u / (1 - u));
}

/* Paint on a light, over what is there already. How much of the light is covered decides what shines through at the end. */
struct ink { struct rgb c; double a; };
static void paint_over(struct ink *i, struct rgb c, double k)
{
    if (!(k > .002))
        return;
    k = fmin(k, 1);
    i->c = (struct rgb){i->c.r + (c.r - i->c.r) * k, i->c.g + (c.g - i->c.g) * k, i->c.b + (c.b - i->c.b) * k};
    i->a += (1 - i->a) * k;
}
static struct rgb toward(struct rgb a, struct rgb b, double k)
{
    k = clamp(k, 0, 1);
    return (struct rgb){a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k};
}
static struct rgb dried(const struct frame *f, struct ink i)
{
    if (i.a <= 0)
        return f->e->background;
    return over(f, (struct rgb){clamp(i.c.r / i.a, 0, 1), clamp(i.c.g / i.a, 0, 1), clamp(i.c.b / i.a, 0, 1)}, i.a);
}
static double near_(double d) { d = fabs(d); return d < 1 ? 1 - d : 0; }                     /* slides evenly from cell to cell */
static double inside(double d) { return clamp(1.5 * (1 - fabs(d)) - .25, 0, 1); }            /* the same, with sharper edges */

static void find_fields(struct v4e *e, struct games *g)
{
    int most = 0;
    g->main = -1;
    for (int d = 0; d <= e->device_count; d++) {
        struct field *q = &g->field[d == e->device_count ? V4E_DEVICES : d];
        const double angle = d < e->device_count ? e->device[d].angle * PI / 180 : 0;
        struct box b = empty_box();
        int lights = 0, there = 0;
        uint32_t seen = 0;
        *q = (struct field){.c = cos(angle), .s = sin(angle)};
        for (int turn = 0; turn < 2; turn++)  /* first how large, then whether there are lights all over */
            for (int i = 0; i < e->led_count; i++) {
                const struct led *k = &e->led[i];
                if (k->zone < 0 || (d < e->device_count ? k->device != d : hypot(k->x - e->all.cx, k->y - e->all.cy) > hypot(width_of(&e->all), height_of(&e->all))))
                    continue;
                const double x = k->x * q->c + k->y * q->s, y = k->y * q->c - k->x * q->s;
                if (!turn) {
                    grow(&b, x, y);
                    lights++;
                } else {
                    seen |= 1u << (int)clamp(6 * (x - b.left) / width_of(&b), 0, 5) << 6 * (int)clamp(4 * (y - b.top) / height_of(&b), 0, 3);
                }
            }
        if (lights)
            finish(&b);
        for (; seen; seen &= seen - 1)
            there++;
        q->wide = lights ? width_of(&b) : 1e-3;
        q->high = lights ? height_of(&b) : 1e-3;
        q->left = lights ? b.left : 0;
        q->top = lights ? b.top : 0;
        q->upright = q->high > q->wide;
        q->whole = d == e->device_count || (lights >= 40 && there >= 20 && fmin(q->wide, q->high) > 2.5);
        if (d < e->device_count && q->whole && lights > most) {
            most = lights;
            g->main = d;
        }
    }
}

/* Where a light is on its field: u along the long side and v across, 0 to 1. ASIDE, with u alone, if it is not on one. */
static int where(const struct games *g, const struct frame *f, const struct spot *k, double *u, double *v)
{
    const int own = f->stage != &f->e->all;
    const struct field *q = &g->field[own ? k->led->device : V4E_DEVICES];
    const double x = (k->x * q->c + k->y * q->s - q->left) / q->wide, y = (k->y * q->c - k->x * q->s - q->top) / q->high;
    const double large = fmax(q->wide, q->high);
    *u = large < 1 ? .5 : clamp(q->upright ? y : x, 0, 1);
    *v = clamp(q->upright ? 1 - x : y, 0, 1);
    return q->whole && k->led->zone >= 0 ? 0 : ASIDE;
}
static double shape_of(const struct v4e *e, const struct games *g, double usual)  /* how long the field is for its width, in lights: both ends count */
{
    const int main = e->look.value[V4E_SPREAD] > 0 ? g->main : V4E_DEVICES;
    const struct field *q = &g->field[main < 0 ? V4E_DEVICES : main];
    return main < 0 ? usual : fmax(q->wide, q->high) / fmax(.5, fmin(q->wide, q->high));
}

/* ---- falling blocks ---- */

static const int8_t SHAPES[2][KINDS][4][2] = {
    {{{0, 0}, {1, 0}, {2, 0}, {3, 0}}, {{0, 0}, {1, 0}, {0, 1}, {1, 1}}, {{0, 0}, {1, 0}, {2, 0}, {1, 1}}, {{1, 0}, {2, 0}, {0, 1}, {1, 1}},
     {{0, 0}, {1, 0}, {1, 1}, {2, 1}}, {{0, 0}, {0, 1}, {1, 1}, {2, 1}}, {{2, 0}, {0, 1}, {1, 1}, {2, 1}}},
    /* From above a floor has to be filled without a gap, which takes small ones too. A cell that is there twice is one. */
    {{{0, 0}, {0, 0}, {0, 0}, {0, 0}}, {{0, 0}, {1, 0}, {1, 0}, {1, 0}}, {{0, 0}, {1, 0}, {2, 0}, {2, 0}}, {{0, 0}, {1, 0}, {0, 1}, {0, 1}},
     {{0, 0}, {1, 0}, {0, 1}, {1, 1}}, {{0, 0}, {1, 0}, {2, 0}, {1, 1}}, {{0, 0}, {0, 1}, {1, 1}, {2, 1}}},
};
struct cells { int x[4], y[4], wide, high; };
static struct cells turned(int above, int kind, int turn)  /* its cells from its corner on */
{
    struct cells c = {{0}, {0}, 0, 0};
    int left = 9, low = 9;
    for (int i = 0; i < 4; i++) {
        int x = SHAPES[above][kind][i][0], y = SHAPES[above][kind][i][1];
        for (int n = 0; n < (turn & 3); n++) {
            const int old = x;
            x = -y;
            y = old;
        }
        c.x[i] = x;
        c.y[i] = y;
        left = x < left ? x : left;
        low = y < low ? y : low;
    }
    for (int i = 0; i < 4; i++) {
        c.x[i] -= left;
        c.y[i] -= low;
        c.wide = c.x[i] >= c.wide ? c.x[i] + 1 : c.wide;
        c.high = c.y[i] >= c.high ? c.y[i] + 1 : c.high;
    }
    return c;
}

/* Puts a piece into `layer` if it fits there. Above the mouth of the well there is room. */
static int fits(const struct blocks *b, const uint64_t *layer, const struct cells *c, int x, int y, int z)
{
    if (x < 0 || y < 0 || x + c->wide > b->a || (b->above && y + c->high > b->b))
        return 0;
    for (int i = 0; i < 4; i++) {
        const int at = z + (b->above ? 0 : c->y[i]), cell = x + c->x[i] + (b->above ? b->a * (y + c->y[i]) : 0);
        if (at < 0 || (at < TALL && layer[at] >> cell & 1))
            return 0;
    }
    return 1;
}
static void put(const struct blocks *b, uint64_t *layer, const struct cells *c, int x, int y, int z)
{
    for (int i = 0; i < 4; i++)
        if (z + (b->above ? 0 : c->y[i]) < TALL)
            layer[z + (b->above ? 0 : c->y[i])] |= (uint64_t)1 << (x + c->x[i] + (b->above ? b->a * (y + c->y[i]) : 0));
}
static int ones(uint64_t v) { return __builtin_popcountll(v); }

/* What the player thinks of the well after this piece: low, without holes, even, and lines that go. */
static double worth(const struct blocks *b, const struct cells *c, int x, int y, int z)
{
    uint64_t layer[TALL], covered = 0;
    double cost = 0;
    int gone = 0, top = 0;
    memcpy(layer, b->layer, sizeof layer);
    put(b, layer, c, x, y, z);
    for (int i = 0; i < TALL; i++)
        if (layer[i] == b->full)
            gone++;
        else
            layer[i - gone] = layer[i];
    for (int i = TALL - gone - 1; i >= 0; i--) {
        covered |= layer[i];
        if (!covered)
            continue;
        top = top ? top : i + 1;
        const int hole = ones(covered & ~layer[i]), step = ones((covered ^ covered >> 1) & b->across) + ones((covered ^ covered >> b->a) & b->along);
        cost += b->above ? .25 * (2 * i + 1) * ones(covered) + 2.5 * hole + .35 * step : .5 * ones(covered) + 2.4 * hole + .3 * step;
    }
    return (b->above ? 6 : 1.3) * gone + (gone && !top ? 20 : 0) - cost - (b->above ? 0 : .15) * top * sqrt(top);
}
static int rests(const struct blocks *b, const struct cells *c, int x, int y, int z)  /* where it stops falling from z, or -1 if it can't be there */
{
    if (!fits(b, b->layer, c, x, y, z))
        return -1;
    while (fits(b, b->layer, c, x, y, z - 1))
        z--;
    return z;
}
struct spot_ { double worth; int turn, x, y; };
static int spots(const struct blocks *b, int kind, struct spot_ *all)
{
    int count = 0;
    for (int turn = 0; turn < 4; turn++) {
        const struct cells c = turned(b->above, kind, turn);
        int known = 0;
        for (int before = 0; before < turn; before++) {
            const struct cells o = turned(b->above, kind, before);
            int same = 0;
            for (int i = 0; i < 4; i++)
                for (int j = 0; j < 4; j++)
                    if (c.x[i] == o.x[j] && c.y[i] == o.y[j]) {
                        same++;
                        break;
                    }
            known |= same == 4 && c.wide == o.wide && c.high == o.high;
        }
        for (int x = 0; x + c.wide <= b->a && !known; x++)
            for (int y = 0; y == 0 || (b->above && y + c.high <= b->b); y++) {
                const int z = rests(b, &c, x, y, b->tall - (b->above ? 1 : c.high));
                if (z >= 0)
                    all[count++] = (struct spot_){worth(b, &c, x, y, z), turn, x, y};
            }
    }
    return count;
}
static int choose(const struct blocks *b, int kind, struct spot_ *all, double *best)
{
    const int count = spots(b, kind, all);
    int which = -1;
    for (int i = 0; i < count; i++)
        if (which < 0 || all[i].worth > all[which].worth)
            which = i;
    *best = which < 0 ? -1e9 : all[which].worth;
    return which;
}

static int deal(struct games *g, struct blocks *b)
{
    int kind = pick(g, KINDS);
    while (!b->above && b->bag >> kind & 1)  /* each kind once before any comes again */
        kind = pick(g, KINDS);
    b->bag |= 1 << kind;
    if (b->bag == (1 << KINDS) - 1)
        b->bag = 0;
    struct spot_ all[4 * WIDE * DEEP];
    if (b->above && luck(g) < .92 - .008 * b->count) {  /* a kind hand at first: chance alone never fills a floor of 33 */
        double best = -1e9, worth_;
        for (int i = 0; i < 4; i++) {
            const int other = pick(g, KINDS);
            choose(b, other, all, &worth_);
            if (worth_ + .5 * other > best) {
                best = worth_ + .5 * other;
                kind = other;
            }
        }
    }
    return kind;
}

static double fallen(const struct piece *p, double clock)  /* how many layers by then */
{
    const double t = clock - p->enter, d = clock - p->drop;
    return fmin(p->top - p->z, d > 0 ? (p->drop - p->enter) * p->speed + d * p->speed + 45 * d * d : t * p->speed);
}

/* The player: where this piece goes and how it gets there, with all the time that takes. 0 if it can't enter. */
static int play_piece(struct games *g, struct blocks *b, double now)
{
    struct piece *p = &b->now;
    struct spot_ all[4 * WIDE * DEEP];
    struct cells c = turned(b->above, b->next, 0);
    *p = (struct piece){.kind = b->next, .enter = now, .speed = 3.4 + .035 * b->count, .top = b->tall - (b->above ? 1 : c.high)};
    struct way at = {now, 0, (b->a - c.wide) / 2, b->above ? (b->b - c.high) / 2 : 0};
    p->way[p->ways++] = at;
    if (!fits(b, b->layer, &c, at.a, at.b, p->top))
        return 0;
    const int count = spots(b, p->kind, all);
    const double hurry = fmin(1, b->count / 160.), wrong = .01 + .03 * (1 - b->skill) + .04 * hurry;
    int goal = 0;
    for (int i = 0; i < count; i++) {
        all[i].worth += slip(g) * (b->above ? .2 + 2.6 * (1 - b->skill) + 1.6 * hurry : .05 + .6 * (1 - b->skill) + .9 * hurry);
        goal = all[i].worth > all[goal].worth ? i : goal;
    }
    if (count > 1 && luck(g) < wrong)  /* not looked right */
        goal = pick(g, count);
    int turns = all[goal].turn, spin = 1, more = luck(g) < .07 ? 1 : 0;  /* more: one too far, and back */
    if (turns == 3) {
        turns = 1;
        spin = -1;
    }
    double t = now + between_(g, .2, .45) * (1.5 - .7 * b->skill) * (1 - .4 * hurry) + (luck(g) < .1 ? between_(g, .25, .8) : 0);  /* a moment to think */
    int low = 0;  /* it can fall this many layers as it is. While it moves it goes on falling, so all it passes has to be free */
    while (count && p->ways < WAYS) {
        const struct way was = at;
        const struct cells old = c;
        const int x = all[goal].x - at.a, y = all[goal].y - at.b;
        if (!turns && !x && !y && !more)
            break;
        const int here = b->above ? 0 : (int)((t - now) * p->speed) + 1, there = b->above ? 0 : (int)((t + .12 - now) * p->speed) + 1;
        while (low < here && fits(b, b->layer, &c, at.a, at.b, p->top - low - 1))
            low++;
        if (low < here)
            break;  /* it lies before that */
        const int turning = turns && (luck(g) < .6 || (!x && !y));
        if (turning) {
            at.turn += spin;
            turns--;
            c = turned(b->above, p->kind, at.turn);
            at.a = (int)clamp(at.a + (old.wide - c.wide) / 2, 0, b->a - c.wide);
            at.b = b->above ? (int)clamp(at.b + (old.high - c.high) / 2, 0, b->b - c.high) : 0;
        } else if (x) {
            at.a += x > 0 ? 1 : -1;
        } else if (y) {
            at.b += y > 0 ? 1 : -1;
        } else {
            at.a += luck(g) < .5 ? 1 : -1;
            more = 0;
        }
        int free = 1;
        for (int n = here > 0 ? here - 1 : 0; n <= there && free; n++)
            free = fits(b, b->layer, &c, at.a, at.b, p->top - n);
        if (!free) {
            at = was;
            c = old;
            if (!turning)
                break;
            turns = 0;  /* no room to turn: then as it is */
            continue;
        }
        low = there;
        at.at = t;
        p->way[p->ways++] = at;
        t += between_(g, .09, .19) * (1.35 - .5 * b->skill) + (luck(g) < .04 ? between_(g, .15, .4) : 0);
    }
    p->z = rests(b, &c, at.a, at.b, p->top - low);
    p->drop = t + between_(g, .04, .35) * (1 - .5 * hurry);
    if (b->above) {
        p->land = p->drop + .3;
    } else {
        const double deep = p->top - p->z, slow = (p->drop - now) * p->speed;
        p->land = slow >= deep ? now + deep / p->speed : p->drop + (sqrt(p->speed * p->speed + 180 * (deep - slow)) - p->speed) / 90;
        p->drop = fmin(p->drop, p->land);
    }
    return 1;
}

static void new_well(struct games *g, struct blocks *b, double shape)
{
    const int above = b->above, played = b->played;
    *b = (struct blocks){.above = above, .played = played + 1};
    b->a = above ? WIDE : 6;
    b->b = above ? DEEP : 1;
    b->tall = above ? 5 : (int)clamp(floor(5 * shape + 1.5), 12, TALL - 4);
    b->full = ((uint64_t)1 << b->a * b->b) - 1;
    for (int i = 0; i < b->a * b->b; i++) {
        b->across |= (uint64_t)((i + 1) % b->a != 0) << i;
        b->along |= (uint64_t)(i + b->a < b->a * b->b) << i;
    }
    b->skill = 1 - pow(luck(g), 1.6);
    for (int i = 0; i < KINDS; i++)
        b->color[i] = (uint8_t)i;
    for (int i = KINDS - 1; i > 0; i--) {
        const int j = pick(g, i + 1);
        const uint8_t old = b->color[i];
        b->color[i] = b->color[j];
        b->color[j] = old;
    }
    b->tint = pick(g, V4E_COLORS);
    b->next = deal(g, b);
}

static void enter(struct games *g, struct blocks *b, double now)
{
    b->since = now;
    if (play_piece(g, b, now)) {
        b->doing = FALLS;
        b->until = b->now.land;
        b->count++;
        b->next = deal(g, b);
    } else {
        b->doing = OVER;
        b->ending = (enum ending)pick(g, 3);
        b->until = now + (b->ending == CRUMBLES ? 5 : b->above ? 3.7 : 4.3);
    }
}

static void next_blocks(struct games *g, struct blocks *b, double shape)  /* what comes at b->until */
{
    const double now = b->until;
    if (b->doing == FALLS) {
        const struct way *last = &b->now.way[b->now.ways - 1];
        const struct cells c = turned(b->above, b->now.kind, last->turn);
        int gone = 0;
        put(b, b->layer, &c, last->a, last->b, b->now.z);
        for (int i = 0; i < 4; i++)
            b->kind[b->now.z + (b->above ? 0 : c.y[i])][last->a + c.x[i] + (b->above ? b->a * (last->b + c.y[i]) : 0)] = (uint8_t)b->now.kind;
        for (int z = 0; z < TALL; z++)
            gone += b->gone[z] = b->layer[z] == b->full;
        b->lines += gone;
        b->doing = LIES;
        b->since = now;
        b->until = now + (gone ? .95 : .1);
    } else if (b->doing == LIES) {
        int gone = 0;
        uint64_t left = 0;
        for (int z = 0; z < TALL; z++) {
            if (b->gone[z]) {
                gone++;
            } else if (gone) {
                b->layer[z - gone] = b->layer[z];
                memcpy(b->kind[z - gone], b->kind[z], sizeof *b->kind);
            }
            b->gone[z] = 0;
        }
        for (int z = TALL - gone; z < TALL; z++)
            b->layer[z] = 0;
        for (int z = 0; z < TALL; z++)
            left |= b->layer[z];
        if (gone && !left && b->count > (b->above ? 25 : 12)) {
            b->doing = OVER;
            b->ending = CLEARED;
            b->since = now;
            b->until = now + 6;
        } else {
            enter(g, b, now);
        }
    } else {
        new_well(g, b, shape);
        enter(g, b, now + .4);
        b->since = now;
    }
}

static struct rgb block_color(const struct frame *f, const struct blocks *b, int kind)
{
    const struct v4e *e = f->e;
    const int n = (int)e->look.count;
    return toward(e->color[b->color[kind] % n], e->color[b->tint % n], .18);
}

/* What becomes of a cell of a lost game: how far it has slid, its color, and how much of it is left. */
struct bit { double z, k; struct rgb c; };
static struct bit fate(const struct blocks *b, int x, int z, struct rgb c, double age)
{
    const double chance_ = unit(hash((uint64_t)(b->played * 1000 + x), (uint64_t)z, 172)), deep = (double)z / b->tall;
    if (b->ending == CRUMBLES) {  /* the color drains from the mouth to the floor, then it falls to pieces */
        const double dry = smooth((age - .5 - 1.2 * (1 - deep)) / .35), fall = fmax(0, age - 2.2 - .9 * deep - .7 * chance_);
        const double gray = .2 + .16 * (.3 * c.r + .6 * c.g + .1 * c.b);
        return (struct bit){b->above ? 0 : 12 * fall * fall, 1 - smooth(fall / (b->above ? .5 : .9)), toward(c, (struct rgb){gray, gray, 1.12 * gray}, dry)};
    }
    if (b->ending == SLIPS) {  /* the floor opens, and all slides out, lane by lane */
        const double lane_ = unit(hash((uint64_t)b->played, (uint64_t)x, 173)), fall = fmax(0, age - .7 - .5 * lane_ - 1.1 * deep - .25 * chance_);
        return (struct bit){b->above ? 0 : 16 * fall * fall, 1 - smooth((fall - (b->above ? 0 : .5)) / .45), toward(c, (struct rgb){1, 1, 1}, .25 * smooth(3 * fall))};
    }
    /* A fire runs from where the last piece got stuck, and leaves embers. */
    const double r = b->above ? 2.2 * hypot(x % WIDE - 5, 1.5 * (x / WIDE - 1)) : hypot(b->tall - z, 1.6 * (x - 2.5)), hot = age - .4 - r / 13;
    if (hot <= 0)
        return (struct bit){0, 1, c};
    const double glow = exp(-hot / .55) * (.75 + .5 * noise(3 * age, x, z, 174));
    const struct rgb flame = toward((struct rgb){.75, .06, .01}, (struct rgb){1, .8, .4}, 1.5 * glow - .35);
    return (struct bit){0, smooth(hot / .12) < 1 ? 1 : clamp(1.6 * glow, 0, 1), toward(c, flame, hot / .12)};
}

/* The falling piece: where the middles of its cells are by now, across and along the layer. */
static int pose(const struct blocks *b, double clock, double at[4][2], double *deep)
{
    const struct piece *p = &b->now;
    int i = 0;
    while (i + 1 < p->ways && p->way[i + 1].at <= clock)
        i++;
    const struct way *now = &p->way[i], *was = &p->way[i ? i - 1 : 0];
    const struct cells c = turned(b->above, p->kind, now->turn), o = turned(b->above, p->kind, was->turn);
    const double done = i ? smooth((clock - now->at) / .11) : 1, angle = (1 - done) * PI / 2 * (now->turn - was->turn);
    double mx = 0, my = 0, ox = 0, oy = 0;
    for (int n = 0; n < 4; n++) {
        mx += (now->a + c.x[n]) / 4.;
        my += (now->b + c.y[n]) / 4.;
        ox += (was->a + o.x[n]) / 4.;
        oy += (was->b + o.y[n]) / 4.;
    }
    for (int n = 0; n < 4; n++) {
        const double x = now->a + c.x[n] - mx, y = now->b + c.y[n] - my;
        at[n][0] = mx * done + ox * (1 - done) + x * cos(angle) + y * sin(angle);
        at[n][1] = my * done + oy * (1 - done) - x * sin(angle) + y * cos(angle);
    }
    *deep = b->above ? smooth((clock - p->drop) / (p->land - p->drop)) : fallen(p, clock) - 2.5 * (1 - smooth((clock - p->enter) / .3));
    return i;
}

/* A game that was won: rings of all its colors run through the empty well. */
static void celebrate(const struct frame *f, const struct blocks *b, struct ink *ink, double at, double age)
{
    const double s = at - 9 * age, u = wrap(s / 21) * KINDS;
    const struct rgb c = toward(block_color(f, b, (int)u % KINDS), block_color(f, b, ((int)u + 1) % KINDS), smooth(4 * (u - floor(u)) - 3));
    paint_over(ink, c, smooth((9 * age - at) / 2) * smooth((5.2 - age) / 1.2) * (.55 + .45 * wave01(s / 3)));
}

static struct rgb blocks_front(const struct frame *f, const struct games *g, double u, double v)
{
    const struct blocks *b = &g->blocks;
    const double age = g->clock - b->since, z = u * (b->tall - 1), x = v * (b->a - 1);
    const int all = b->doing == OVER;
    const double up = b->doing == LIES ? smooth(age / .25) : 0, shut = b->doing == LIES ? smooth((age - .55) / .35) : 0;
    struct ink ink = {{0, 0, 0}, 0};
    if (all && b->ending == CLEARED) {
        celebrate(f, b, &ink, z, age);
        return dried(f, ink);
    }
    for (int i = (int)x; i <= (int)x + 1 && i < b->a; i++) {
        const double beside = inside(x - i);
        int sunk = 0;
        for (int n = 0; n < b->tall + 3 && beside > 0 && (all || n <= z + 5); n++) {
            const int gone = b->doing == LIES && b->gone[n];
            sunk += gone;
            if (!(b->layer[n] >> i & 1) || n < z - 1 || b->doing > OVER)
                continue;
            struct bit bit = {gone ? 0 : (sunk - gone) * shut, 1, dim(block_color(f, b, b->kind[n][i]), .62)};
            if (gone) {  /* a full line lights up softly and melts from its middle */
                bit.c = toward(bit.c, (struct rgb){1, .97, .9}, .85 * up);
                bit.k = 1 - smooth((age - .25 - .05 * fabs(i - 2.5)) / .22);
            } else if (all) {
                bit = fate(b, i, n, dim(bit.c, 1.2), age);
            } else if (b->doing == LIES || g->clock - b->now.enter < .3) {  /* the one that just landed glows for a moment */
                const struct way *last = &b->now.way[b->now.ways - 1];
                const struct cells c = turned(0, b->now.kind, last->turn);
                for (int j = 0; j < 4 && b->doing == LIES; j++)
                    if (last->a + c.x[j] == i && b->now.z + c.y[j] == n)
                        bit.c = toward(bit.c, (struct rgb){1, 1, 1}, .5 * exp(-age / .1));
            }
            paint_over(&ink, bit.c, beside * bit.k * inside(z - (n - bit.z)));
        }
    }
    if (b->doing == FALLS && g->clock >= b->now.enter) {
        double at[4][2], deep, cover = 0;
        const struct rgb c = block_color(f, b, b->now.kind);
        pose(b, g->clock, at, &deep);
        for (int n = 0; n < 4; n++) {
            const double behind = z - (b->now.top + at[n][1] - deep);
            if (g->clock > b->now.drop && behind > 0 && behind < 6)  /* what a dropped one leaves behind */
                paint_over(&ink, c, .3 * near_(x - at[n][0]) * (1 - behind / 6));
            cover += near_(x - at[n][0]) * near_(behind);
        }
        paint_over(&ink, toward(c, (struct rgb){1, 1, 1}, .1), 1.15 * cover);
    }
    return dried(f, ink);
}

/* From above a layer has a color and a brightness of its own: the deeper the darker. */
static struct rgb layer_color(const struct frame *f, const struct blocks *b, double z, int kind)
{
    const int i = (int)clamp(z, 0, TALL - 1);
    const double light = .26 + .185 * fmin(4, fmax(0, z)), part = fmax(0, z) - i;
    return dim(toward(block_color(f, b, i % KINDS), block_color(f, b, (i + 1) % KINDS), part), clamp(light * (.85 + .3 * wrap(kind * .382)), 0, 1) * smooth(1 + z));
}
static struct rgb blocks_above(const struct frame *f, const struct games *g, double u, double v)
{
    const struct blocks *b = &g->blocks;
    const double age = g->clock - b->since, x = u * b->a - .5, y = v * b->b - .5;
    const int cell = (int)clamp(x + .5, 0, b->a - 1) + b->a * (int)clamp(y + .5, 0, b->b - 1), all = b->doing == OVER;
    const double up = b->doing == LIES ? smooth(age / .25) : 0, shut = b->doing == LIES ? smooth((age - .3) / .5) : 0;
    struct ink ink = {{0, 0, 0}, 0};
    if (all && b->ending == CLEARED) {
        celebrate(f, b, &ink, 2 * hypot(x - 5, y - 1), age);
        return dried(f, ink);
    }
    int top = b->tall, under;  /* the highest cell here, and the highest once full layers are gone */
    while (top >= 0 && !(b->layer[top] >> cell & 1))
        top--;
    if (top >= 0) {
        struct rgb c = layer_color(f, b, top, b->kind[top][cell]);
        double k = 1;
        if (all) {
            const struct bit bit = fate(b, cell, top, c, age);
            c = bit.c;
            k = bit.k;
        }
        int gone = 0;
        for (int n = 0; n < TALL; n++)
            gone += b->doing == LIES && b->gone[n];
        if (gone) {  /* a full floor lights up, and all sinks by one */
            c = toward(c, (struct rgb){1, .97, .9}, .7 * up * (1 - shut));
            for (under = top; under >= 0 && (b->gone[under] || !(b->layer[under] >> cell & 1)); under--)
                ;
            if (under >= 0) {
                int below_ = 0;
                for (int n = 0; n < under; n++)
                    below_ += b->gone[n];
                c = toward(c, layer_color(f, b, under - below_, b->kind[under][cell]), shut);
            } else {
                k = 1 - shut;
            }
        }
        paint_over(&ink, c, k);
    }
    if (b->doing == FALLS && g->clock >= b->now.enter) {
        double at[4][2], deep, shade = 0, cover = 0, mx = 0, my = 0;
        pose(b, g->clock, at, &deep);
        for (int n = 0; n < 4; n++) {
            mx += at[n][0] / 4;
            my += at[n][1] / 4;
        }
        const double here = smooth((g->clock - b->now.enter) / .3), large = 1 + .22 * (1 - deep) + .5 * (1 - here);  /* near the eye it is larger */
        for (int n = 0; n < 4; n++) {
            shade = fmax(shade, inside(x - at[n][0]) * inside(y - at[n][1]));
            cover = fmax(cover, clamp(large + .5 - 2 * fabs(x - mx - (at[n][0] - mx) * large), 0, 1) * clamp(large + .5 - 2 * fabs(y - my - (at[n][1] - my) * large), 0, 1));
        }
        paint_over(&ink, (struct rgb){0, 0, 0}, .6 * shade * here);
        const struct rgb bright = toward((struct rgb){1, .96, .88}, block_color(f, b, b->now.kind), .25);
        paint_over(&ink, toward(bright, layer_color(f, b, b->now.z, b->now.kind), deep), cover * here);
    }
    return dried(f, ink);
}

/* Beside the well: a mat glows with the piece that falls, and red as the well fills. A strip follows the piece on its
 * way. A small light shows which piece comes next. */
static struct rgb blocks_mood(const struct frame *f, const struct games *g, const struct spot *k, double u)
{
    const struct blocks *b = &g->blocks;
    const double age = g->clock - b->since, width = width_of(f->stage) + height_of(f->stage);
    const int small = k->led->alone && width < 8;
    struct ink ink = {{0, 0, 0}, 0};
    int top = 0;
    for (int n = 0; n < b->tall; n++)
        top = b->layer[n] ? n + 1 : top;
    const double full = smooth((double)top / b->tall * 1.8 - .8), here = b->doing == FALLS ? smooth((g->clock - b->now.enter) / .3) : 1;
    const struct rgb danger = {.65, .025, .015};
    if (b->doing == OVER) {
        if (b->ending == CLEARED)
            celebrate(f, b, &ink, 20 * u, age);
        else
            paint_over(&ink, danger, (small ? smooth(age / .3) : .8) * (1 - smooth((age - 1.5 - (1 - u)) / 1.2)) * (b->played > 0));
        return dried(f, ink);
    }
    const struct rgb now = block_color(f, b, b->now.kind);
    int gone = 0;
    for (int n = 0; n < TALL; n++)
        gone += b->doing == LIES && b->gone[n];
    if (small) {
        paint_over(&ink, block_color(f, b, b->next), .85);
    } else {
        const double at = b->above ? .5 : 1 - fmin(1, (b->doing == FALLS ? fallen(&b->now, g->clock) : b->now.top - b->now.z) / b->tall);
        paint_over(&ink, danger, .8 * full);
        paint_over(&ink, now, k->led->alone ? .3 * here : here * exp(-pow((u - at) / (b->above ? .35 : .1), 2)));
    }
    if (gone)
        paint_over(&ink, (struct rgb){1, .95, .85}, fmin(.8, .2 * gone) * smooth(age / .2) * (1 - smooth((age - .3) / .6)));
    return dried(f, ink);
}

static struct rgb blocks(const struct frame *f, const struct spot *k)
{
    const struct games *g = f->e->games;
    double u, v;
    if (where(g, f, k, &u, &v) == ASIDE)
        return blocks_mood(f, g, k, u);
    if (f->e->look.value[V4E_REVERSE] > 0)
        u = 1 - u;
    return g->blocks.above ? blocks_above(f, g, u, v) : blocks_front(f, g, u, v);
}

/* ---- */

/* Goes on with the game that this pattern shows, by `step` seconds of it. */
static void play_on(struct v4e *e, draw *paint, double step)
{
    struct games *g = e->games;
    const int view = (int)e->look.value[V4E_VIEW], variation = (int)e->look.value[V4E_SEED];
    if (g->stamp != e->layout_total) {
        find_fields(e, g);
        g->stamp = e->layout_total;
    }
    if (!g->running || g->variation != variation) {
        memset(&g->clock, 0, offsetof(struct games, stamp));
        g->seed = hash((uint64_t)variation, (uint64_t)(int64_t)(clamp(e->last, -1e12, 1e12) * 1000), 175);
    }
    if (!g->running || g->variation != variation || (paint == blocks && g->blocks.above != (view == V4E_FROM_ABOVE)))
        g->blocks = (struct blocks){.above = view == V4E_FROM_ABOVE, .doing = OVER, .since = g->clock, .until = g->clock};
    g->running = 1;
    g->variation = variation;
    g->clock += step;
    while (g->blocks.until <= g->clock)
        next_blocks(g, &g->blocks, shape_of(e, g, 4.3));
}
