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

/* Football. A pitch is LONG by BROAD cells, and one side plays to the right. The side view is of the same match. */
#define LONG 22.0
#define BROAD 6.0
#define MOUTH 1.15             /* half as wide as the goal */
#define BEAT (1 / 60.)         /* the match goes on in steps of this many seconds */
enum { SIDE = 3, MEN = 2 * SIDE };  /* with four or five on each side six rows are full of players, and the ball gets lost */
struct man { double x, y, vx, vy, fast, tx, ty, until; };
struct ball { double x, y, z, vx, vy, vz; };
enum stage { KICKOFF, PLAYING, SCORED, WHISTLE };
struct football {
    struct man man[MEN];           /* the keeper of each side comes first */
    struct ball ball;
    enum stage stage;
    int owner, last, scored, first, score[2], color[2], shots, passes, steals;
    double clock, since, begin, length, think, free, look;  /* free: until then `last` can't take the ball again; look: where the side view looks */
};
/* A penalty shoot-out, seen from behind the one who shoots. */
enum result { IN, HELD, WIDE_OF_IT };
struct penalties {
    int color[2], kicks, marks[2][20], team, over, dive, winner;  /* marks: 0 to come, 1 in, 2 not */
    enum result result;
    double since, until, shot, aim, height, leap, from, bounce;
};

struct games {
    double clock;                  /* seconds played, at the usual speed */
    uint64_t seed, draws, stamp;   /* stamp: which layout the fields are for */
    int running, variation;
    struct field field[V4E_DEVICES + 1];  /* the last is the whole desk */
    int main;                      /* the field with the most lights, or -1 */
    struct blocks blocks;
    struct football football;
    struct penalties penalties;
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
    for (int d = 0, straight = 0; d <= e->device_count; d += !straight) {
        struct field *q = &g->field[d == e->device_count ? V4E_DEVICES : d];
        const double angle = d < e->device_count && !straight ? e->device[d].angle * PI / 180 : 0;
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
        straight = !straight && !q->whole;  /* what is no field is measured once more, along the desk */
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

/* ---- football ---- */

static double front_of(int team) { return team ? -1 : 1; }             /* the way it plays */
static double from_goal(int team, double x) { return team ? LONG - x : x; }  /* a place told from its own goal, or back */
static void two_colors(struct games *g, int *color) { color[0] = pick(g, V4E_COLORS); color[1] = pick(g, V4E_COLORS); }
static double unlike(struct lab a, struct lab b) { return hypot(a.l - b.l, hypot(a.a - b.a, a.b - b.b)); }
static struct rgb team_color(const struct frame *f, const int *color, int team)  /* two of those that the user chose that can be told apart well */
{
    const struct v4e *e = f->e;
    const int one = e->unique[color[0] % e->uniques];
    double most = 0;
    int good = 0, other = one;
    for (int i = 0; i < e->uniques; i++)
        most = fmax(most, unlike(e->lab[one], e->lab[e->unique[i]]));
    for (int turn = 0, left = 0; turn < 2 && team; turn++, left = good ? color[1] % good : 0)
        for (int i = 0; i < e->uniques; i++)
            if (unlike(e->lab[one], e->lab[e->unique[i]]) > .75 * most) {
                good += !turn;
                if (turn && !left--)
                    other = e->unique[i];
            }
    return team && other == one ? toward(e->color[one], (struct rgb){1, 1, 1}, .6) : e->color[other];
}
static struct v4e_point home(int n, double push)  /* the place of a man in the formation of the side that plays to the right */
{
    static const double PLACE[SIDE][2] = {{.6, 3}, {6.4, 2.1}, {11.2, 4}};
    return (struct v4e_point){PLACE[n][0] + (n ? push : 0), PLACE[n][1]};
}
static void kick_off(struct football *m, int team, double now)
{
    m->ball = (struct ball){LONG / 2, BROAD / 2, 0, 0, 0, 0};
    m->stage = KICKOFF;
    m->since = now;
    m->first = team;
    m->owner = -1;
}
static void new_match(struct games *g, struct football *m)
{
    const double now = g->clock;
    *m = (struct football){.clock = now - .0071, .begin = now, .length = between_(g, 90, 130), .look = LONG / 2};  /* a little off, so that no frame falls on a step */
    two_colors(g, m->color);
    for (int j = 0; j < MEN; j++) {
        const struct v4e_point p = home(j % SIDE, 0);
        m->man[j] = (struct man){.x = from_goal(j / SIDE, p.x), .y = j / SIDE ? BROAD - p.y : p.y, .fast = between_(g, 3.5, 4.5)};
    }
    kick_off(m, pick(g, 2), now);
}
static void kick(struct football *m, int who, double x, double y, double speed, double up)
{
    struct ball *b = &m->ball;
    const double way = fmax(1e-6, hypot(x - b->x, y - b->y));
    *b = (struct ball){b->x, b->y, .1, (x - b->x) / way * speed, (y - b->y) / way * speed, up};
    m->owner = -1;
    m->last = who;
    m->free = m->clock + .3;
}
/* How far the opponents are from the straight way of a pass, 1.5 at most. */
static double clear(const struct football *m, int team, double x, double y)
{
    const struct ball *b = &m->ball;
    const double way = fmax(1e-6, hypot(x - b->x, y - b->y));
    double near = 1.5;
    for (int j = (1 - team) * SIDE; j < (2 - team) * SIDE; j++) {
        const double a = m->man[j].x - b->x, c = m->man[j].y - b->y, on = (a * (x - b->x) + c * (y - b->y)) / way;
        if (on > 0 && on < way)
            near = fmin(near, fabs(a * (y - b->y) - c * (x - b->x)) / way);
    }
    return near;
}
static double closest(const struct football *m, int team, double x, double y)  /* how far the nearest of a side is */
{
    double near = 99;
    for (int j = team * SIDE; j < (team + 1) * SIDE; j++)
        near = fmin(near, hypot(m->man[j].x - x, m->man[j].y - y));
    return near;
}

/* Where each man wants to be now. */
static void think(struct games *g, struct football *m, int j, int chases)
{
    struct man *p = &m->man[j];
    const struct ball *b = &m->ball;
    const int team = j / SIDE, n = j % SIDE, has = m->owner >= 0 ? m->owner / SIDE : -1;
    const double front = front_of(team), t = m->clock, age = t - m->since;
    const struct v4e_point at = home(n, 0);
    double x = from_goal(team, at.x), y = team ? BROAD - at.y : at.y;
    if (m->stage == KICKOFF) {
        if (n == 2 && team == m->first) {
            x = LONG / 2 - .7 * front;
            y = BROAD / 2;
        } else if (n == 2) {
            x = LONG / 2 + -3 * front;
        }
    } else if (m->stage == SCORED && age < 3.4) {
        if (team == m->scored && n) {  /* they run to the corner and jump about */
            x = from_goal(team, LONG - 2.6) + 1.1 * cos(2.6 * t + 3 * n);
            y = 1.1 + .8 * sin(2.6 * t + 3 * n);
        }
    } else if (m->stage == WHISTLE) {
        const int won = m->score[team] >= m->score[1 - team];
        x = LONG / 2 - front * (won ? 1.6 : 5) + (won ? 1.2 * cos(2.2 * t + 2 * n) : 0);
        y = BROAD / 2 + (won ? 1.5 * sin(2.2 * t + 2 * n) : 1.6 * (n - 1));
    } else if (m->stage == PLAYING && !n) {  /* the keeper stands in the way of the ball, or runs to where it will come */
        const double line = from_goal(team, .6);
        x = line;
        y = BROAD / 2 + clamp(.6 * (b->y - BROAD / 2), -MOUTH, MOUTH);
        if (-front * b->vx > 2 && has < 0)
            y = clamp(b->y + b->vy * fabs((line - b->x) / b->vx), BROAD / 2 - 1.6, BROAD / 2 + 1.6);
        if (m->owner == j) {
            x = p->x;
            y = p->y;
        }
    } else if (m->stage == PLAYING) {
        if (m->owner == j) {  /* on to the goal, and around whoever stands in the way */
            x = p->x + 3 * front;
            y = p->y + .35 * (BROAD / 2 - p->y);
            for (int q = (1 - team) * SIDE; q < (2 - team) * SIDE; q++) {
                const double away_ = hypot(m->man[q].x - p->x, m->man[q].y - p->y);
                if (away_ < 2.4)
                    y -= (m->man[q].y - p->y) / (away_ + .1) * (2.5 - away_) * 1.6;
            }
        } else if (chases) {
            x = b->x + .3 * b->vx;
            y = b->y + .3 * b->vy;
        } else if (has == team) {  /* runs to where there is room for a pass */
            if (t >= p->until) {
                double best = -99;
                p->until = t + between_(g, .4, .9);
                for (int i = 0; i < 10; i++) {
                    const double u = b->x + front * (4 + 1.6 * (i / 2)), v = (i & 1 ? 1.1 : BROAD - 1.1) + between_(g, -.5, .5);
                    const double worth_ = u < 2 || u > LONG - 1.6 ? -98 : 1.3 * fmin(4, closest(m, 1 - team, u, v)) + clear(m, team, u, v) - .2 * hypot(u - p->x, v - p->y);
                    if (worth_ > best) {
                        best = worth_;
                        p->tx = u;
                        p->ty = v;
                    }
                }
            }
            x = p->tx;
            y = p->ty;
        } else {  /* between the other attacker and the goal, or back into the formation */
            const struct man *foe = &m->man[(1 - team) * SIDE + (m->owner % SIDE == 1 ? 2 : 1)];
            x = has < 0 ? x + .5 * (b->x - LONG / 2) : foe->x + (from_goal(team, 0) - foe->x) * .55;
            y = has < 0 ? y + .3 * (b->y - BROAD / 2) : foe->y + (BROAD / 2 - foe->y) * .55;
        }
    }
    const double a = clamp(x, .3, LONG - .3) - p->x, c = clamp(y, .3, BROAD - .3) - p->y, far = fmax(1e-6, hypot(a, c));
    const double run = fmin(p->fast * (m->owner == j ? .9 : chases && has >= 0 ? .8 : 1) * (m->stage == PLAYING ? 1 : .7), 3.5 * far);
    const double u = a / far * run - p->vx, v = c / far * run - p->vy, change = fmin(1, 14 * BEAT / fmax(1e-6, hypot(u, v)));
    p->vx += u * change;
    p->vy += v * change;
}

/* What the one with the ball does: shoot, pass to where the other one will be, or run on. */
static void act(struct games *g, struct football *m)
{
    const int j = m->owner, team = j / SIDE, keeper = j % SIDE == 0;
    const struct man *p = &m->man[j];
    const double goal = from_goal(team, LONG), left = fabs(goal - p->x), pressed = closest(m, 1 - team, p->x, p->y);
    if (!keeper && left < 8 && luck(g) < .95 - .08 * left + (left < 4 ? .3 : 0)) {
        m->shots++;
        kick(m, j, goal, BROAD / 2 + (luck(g) < .5 ? -1 : 1) * between_(g, .3, 1.55), between_(g, 12, 16), between_(g, 0, 4.5));
        return;
    }
    double best = -99, x = 0, y = 0;
    for (int q = team * SIDE + 1; q < (team + 1) * SIDE; q++) {
        const struct man *to = &m->man[q];
        const double way = hypot(to->x - p->x, to->y - p->y), fly = way / 9;
        if (q == j || way < 2)
            continue;
        const double u = clamp(to->x + to->vx * fly, .8, LONG - .8), v = clamp(to->y + to->vy * fly, .4, BROAD - .4);
        const double worth_ = 1.4 * clear(m, team, u, v) + .22 * front_of(team) * (u - p->x) + luck(g);
        if (worth_ > best) {
            best = worth_;
            x = u;
            y = v;
        }
    }
    if (best > -99 && (best > 2.6 || pressed < 1.05 || keeper)) {
        const double way = hypot(x - p->x, y - p->y), up = way > 4 && luck(g) < .6 ? between_(g, 4.5, 6.5) : 0;
        m->passes++;
        kick(m, j, x + .25 * slip(g), y + .25 * slip(g), up > 0 ? way * 7 / up * 1.02 : 6 + .7 * way, up);
        return;
    }
    m->think = m->clock + between_(g, .3, .7);
}

static void roll(struct games *g, struct football *m)  /* a loose ball: it flies, bounces, slows down, and somebody gets it */
{
    struct ball *b = &m->ball;
    b->vz -= 14 * BEAT;
    b->z += b->vz * BEAT;
    if (b->z < 0) {
        b->z = 0;
        b->vz = b->vz < -2 ? -.5 * b->vz : 0;
    }
    const double speed = hypot(b->vx, b->vy), slow = b->z > .15 ? 1 - .1 * BEAT : fmax(0, 1 - BEAT * (.5 + 1.5 / (speed + .3)));
    b->vx *= slow;
    b->vy *= slow;
    b->x += b->vx * BEAT;
    b->y += b->vy * BEAT;
    if (b->y < 0 || b->y > BROAD) {
        b->vy *= -.75;
        b->y = clamp(b->y, 0, BROAD);
    }
    if (b->x < 0 || b->x > LONG) {
        if (fabs(b->y - BROAD / 2) < MOUTH && b->z < 2.2) {
            m->scored = b->x > LONG ? 0 : 1;
            m->score[m->scored]++;
            m->stage = SCORED;
            m->since = m->clock;
            return;
        }
        b->vx *= -.6;
        b->x = clamp(b->x, 0, LONG);
    }
    for (int j = 0; j < MEN && m->clock > m->free - .15; j++) {  /* nobody reacts at once */
        const struct man *p = &m->man[j];
        const int keeper = j % SIDE == 0;
        if (hypot(p->x - b->x, p->y - b->y) > (keeper ? .9 : .8) || b->z > (keeper ? 2 : 1.5) || (j == m->last && m->clock < m->free))
            continue;
        if (speed > 9 && luck(g) > (keeper ? .22 : .12))  /* at every step that it is within reach: too fast for most */
            continue;
        m->owner = j;
        m->think = m->clock + (keeper ? between_(g, .7, 1.3) : between_(g, .3, .8));
        break;
    }
}

static void next_beat(struct games *g, struct football *m)
{
    struct ball *b = &m->ball;
    m->clock += BEAT;
    const double age = m->clock - m->since;
    if (m->stage == SCORED && age > 5)
        kick_off(m, 1 - m->scored, m->clock);
    else if (m->stage == PLAYING && m->clock - m->begin > m->length && fabs(b->x - LONG / 2) < 5 && m->owner >= 0) {
        m->stage = WHISTLE;
        m->since = m->clock;
        m->owner = -1;
        b->vx = b->vy = 0;
    } else if (m->stage == WHISTLE && age > 7) {
        const double now = g->clock;
        g->clock = m->clock + .0071;
        new_match(g, m);
        g->clock = now;
        return;
    }
    for (int team = 0; team < 2; team++) {
        int nearest = team * SIDE + 1;
        for (int j = nearest; j < (team + 1) * SIDE; j++)
            if (hypot(m->man[j].x - b->x - .3 * b->vx, m->man[j].y - b->y - .3 * b->vy) < hypot(m->man[nearest].x - b->x - .3 * b->vx, m->man[nearest].y - b->y - .3 * b->vy))
                nearest = j;
        for (int j = team * SIDE; j < (team + 1) * SIDE; j++)
            think(g, m, j, j == nearest && (m->owner < 0 || m->owner / SIDE != team));
    }
    for (int j = 0; j < MEN; j++) {
        struct man *p = &m->man[j];
        for (int q = 0; q < MEN; q++) {  /* nobody stands on another, but the one who wants the ball gets close */
            const double a = p->x - m->man[q].x, c = p->y - m->man[q].y, far = hypot(a, c), room_ = q / SIDE == j / SIDE ? 1.5 : 1;
            if (q != j && far > 0 && far < room_) {
                p->x += a / far * (room_ - far) * 3 * BEAT;
                p->y += c / far * (room_ - far) * 3 * BEAT;
            }
        }
        p->x = clamp(p->x + p->vx * BEAT, 0, LONG);
        p->y = clamp(p->y + p->vy * BEAT, 0, BROAD);
    }
    if (m->stage == KICKOFF && m->clock - m->since > 1.8) {
        m->stage = PLAYING;
        m->owner = m->first * SIDE + 2;
        m->think = m->clock + between_(g, .1, .5);
    } else if (m->stage == SCORED) {  /* in the net */
        b->vx *= .9;
        b->vy *= .9;
        b->z = fmax(0, b->z - 3 * BEAT);
        b->x = clamp(b->x + b->vx * BEAT, -.6, LONG + .6);
        b->y = clamp(b->y + b->vy * BEAT, BROAD / 2 - MOUTH, BROAD / 2 + MOUTH);
    } else if (m->stage == PLAYING && m->owner < 0) {
        roll(g, m);
    } else if (m->stage == PLAYING) {
        const int j = m->owner, team = j / SIDE;
        const struct man *p = &m->man[j];
        const double speed = fmax(1, hypot(p->vx, p->vy)), near = fmin(1, 14 * BEAT);
        *b = (struct ball){b->x + (p->x + .75 * p->vx / speed - b->x) * near, b->y + (p->y + .75 * p->vy / speed - b->y) * near, .8 * b->z, p->vx, p->vy, 0};
        b->x = clamp(b->x, 0, LONG);  /* only a shot goes in */
        b->y = clamp(b->y, 0, BROAD);
        for (int q = (1 - team) * SIDE; q < (2 - team) * SIDE && j % SIDE; q++)
            if (hypot(m->man[q].x - b->x, m->man[q].y - b->y) < .8 && luck(g) < 1.3 * BEAT) {  /* a tackle: the ball jumps off, and may go to either */
                m->steals++;
                kick(m, q, b->x + front_of(q / SIDE) * between_(g, .1, 1), b->y + between_(g, -1, 1), between_(g, 4, 8), 0);
                m->free = m->clock + .1;
                break;
            }
        if (m->owner == j && m->clock > m->think)
            act(g, m);
    }
    m->look += (clamp(b->x + .4 * b->vx, 5, LONG - 5) - m->look) * 2.2 * BEAT;
}

static double dot(double d) { return clamp(1.55 - 1.25 * fabs(d), 0, 1); }  /* a thing about one light wide */
static double after(const struct games *g, const struct football *m) { return clamp(g->clock - m->clock, 0, BEAT); }  /* time since the last step */
static double excited(const struct football *m)  /* how loud the crowd is, 0 to 1 */
{
    const double near = fabs(m->ball.x - LONG / 2) / (LONG / 2);
    return m->stage == SCORED ? 1 : m->stage == WHISTLE ? .8 : .22 + .5 * near * near;
}
static struct rgb crowd(const struct frame *f, const struct football *m, double at, double clock)
{
    const double who = unit(hash(whole(at), 176, 0)), flicker = .5 + .5 * sin(clock * (2 + 3 * who) + 40 * who);
    const int wins = m->stage == SCORED ? m->scored : m->score[1] > m->score[0], both = m->stage < SCORED || (m->stage == WHISTLE && m->score[0] == m->score[1]);
    const struct rgb c = toward(team_color(f, m->color, both ? who > .5 : wins), (struct rgb){1, 1, 1}, .15);
    return dim(c, excited(m) * (both ? flicker : .15 + .85 * wave01(.16 * at - .9 * clock)));
}

static struct rgb pitch_above(const struct frame *f, const struct games *g, double u, double v, double thin)
{
    const struct football *m = &g->football;
    const struct ball *b = &m->ball;
    const double x = u * LONG, y = v * BROAD, ahead = after(g, m), age = g->clock - m->since, night = m->stage == WHISTLE ? 1 - .85 * smooth((age - 4.5) / 2) : 1;
    struct ink ink = {{0, 0, 0}, 0};
    struct rgb grass = dim((struct rgb){0, .2, .05}, .75 + .35 * smooth(4 * wave01(x / 5.5) - 1.5));
    grass = toward(grass, (struct rgb){.25, .42, .3}, .35 * dot((x - LONG / 2) / thin));
    paint_over(&ink, grass, 1);
    for (int side = 0; side < 2; side++) {
        const double hit = m->stage == SCORED && side == (m->scored == 0) ? fmax(0, 1 - age / 2.5) : 0;
        const double in = dot((x - side * LONG) / thin) * smooth(2.5 * (MOUTH + .6 - fabs(y - BROAD / 2)));
        paint_over(&ink, toward((struct rgb){.32, .32, .29}, (struct rgb){1, 1, 1}, hit * (.6 + .4 * cos(9 * age))), in);
    }
    if (m->stage == SCORED) {  /* the joy spreads from the goal over the pitch, twice */
        const double far = hypot(x - (m->scored ? 0 : LONG), 1.2 * (y - BROAD / 2));
        for (int i = 0; i < 2; i++)
            paint_over(&ink, toward(team_color(f, m->color, m->scored), (struct rgb){1, 1, 1}, .25), .8 * bump(far - 10 * (age - .15 - .7 * i), 1.8) * exp(-.5 * fmax(0, age - .7 * i)));
    } else if (m->stage == WHISTLE) {
        const struct rgb c = team_color(f, m->color, m->score[1] > m->score[0]);
        paint_over(&ink, m->score[0] == m->score[1] && y > BROAD / 2 ? team_color(f, m->color, 1) : c, .55 * wave01(x / 11 - .5 * age) * smooth(age) * smooth((5 - age) / 1.5));
    }
    for (int j = 0; j < MEN; j++) {
        const struct man *p = &m->man[j];
        const struct rgb c = toward(team_color(f, m->color, j / SIDE), (struct rgb){1, 1, 1}, j % SIDE ? 0 : .3);
        paint_over(&ink, dim(c, .8), dot(hypot((x - p->x - p->vx * ahead) / thin, y - p->y - p->vy * ahead)));
    }
    const double a = x - b->x - b->vx * ahead, c = y - b->y - b->vy * ahead, speed = hypot(b->vx, b->vy);
    if (m->owner < 0 && speed > 3) {
        const double behind = -(a * b->vx + c * b->vy) / speed, beside = (a * b->vy - c * b->vx) / speed;
        if (behind > 0)
            paint_over(&ink, (struct rgb){.8, .9, .85}, .4 * fmax(0, 1 - behind / (.17 * speed)) * near_(beside));
    }
    paint_over(&ink, (struct rgb){1, 1, 1}, dot(hypot(a / thin, c)) * (m->stage == KICKOFF ? smooth(age / .6) : m->stage == WHISTLE ? 1 - smooth(age) : 1));
    ink.c = dim(ink.c, night * smooth((g->clock - m->begin) / 1));
    return dried(f, ink);
}

/* From the side line, at the height of the grass: small figures run on the last row, the ball flies in arcs over the
 * rows above, the crowd sits behind, and the picture goes along with the ball. */
static struct rgb pitch_side(const struct frame *f, const struct games *g, double u, double v, double thin)
{
    const struct football *m = &g->football;
    const double seen = 13 / thin, ahead = after(g, m), scale = 21 / 13. , x = (u - .5) * seen + m->look, row = 5 * v, age = g->clock - m->since;
    const double night = m->stage == WHISTLE ? 1 - .85 * smooth((age - 4.5) / 2) : 1;
    struct ink ink = {{0, 0, 0}, 0};
    paint_over(&ink, (struct rgb){.004, .008, .03}, 1);
    paint_over(&ink, dim(crowd(f, m, 1.7 * x + 50, g->clock), row < .6 ? .8 : .4), smooth(3 * (1.8 - row)));
    paint_over(&ink, dim((struct rgb){0, .34, .08}, .5 + .5 * smooth(4 * wave01(x / 3.6) - 1.5)), smooth(3 * (row - 4.3)));
    for (int side = 0; side < 2; side++) {
        const double q = (side ? x - LONG : -x) * scale, hit = m->stage == SCORED && side == (m->scored == 0) ? fmax(0, 1 - age / 2.5) : 0;
        const double high = smooth(4 * (row - 1.55)) * smooth(4 * (4.55 - row));
        if (q > -1 && q < 5) {
            paint_over(&ink, toward((struct rgb){.07, .07, .08}, (struct rgb){1, 1, 1}, hit * wave01(1.4 * age - .2 * q)), high * smooth(2 * q) * smooth(2 * (4.2 - q)));
            paint_over(&ink, (struct rgb){.36, .36, .34}, fmax(high * dot(q), dot(row - 2) * smooth(2 * (q + .4)) * smooth(2 * (4.2 - q))));
        }
    }
    for (int turn = 0; turn < 2; turn++)  /* the one with the ball in front of the others */
        for (int j = 0; j < MEN; j++) {
            const struct man *p = &m->man[j];
            const double q = (x - p->x - p->vx * ahead) * scale;
            if ((j == m->owner) != turn || fabs(q) > 3)
                continue;
            const double run = fmin(1, hypot(p->vx, p->vy) / 2.5), step_ = 1.15 * run * sin(2.3 * (p->x + p->vx * ahead) + j), lean = .25 * p->vx / 4;
            const double hop = m->stage >= SCORED && (m->stage == WHISTLE ? m->score[j / SIDE] >= m->score[1 - j / SIDE] : j / SIDE == m->scored) ? .7 * fabs(sin(4 * g->clock + 2 * j)) : 0;
            const double near = .65 + .35 * p->y / BROAD, y = row + hop;
            const struct rgb c = toward(team_color(f, m->color, j / SIDE), (struct rgb){1, 1, 1}, j % SIDE ? 0 : .35);
            paint_over(&ink, dim((struct rgb){.26, .16, .1}, near), near_(y - 4) * fmax(dot(1.25 * (q - step_)), dot(1.25 * (q + step_))));
            paint_over(&ink, dim(c, near), dot(.9 * (y - 3)) * dot(.85 * (q - lean)));
            paint_over(&ink, dim((struct rgb){.5, .3, .18}, near), near_(1.3 * (y - 2)) * dot(1.2 * (q - 2 * lean)));
        }
    const struct ball *b = &m->ball;
    paint_over(&ink, (struct rgb){1, 1, 1}, dot(hypot((x - b->x - b->vx * ahead) * scale, row - 4.2 + 1.1 * (b->z + b->vz * ahead * (b->z > 0)))) * (m->stage == WHISTLE ? 1 - smooth(age) : 1));
    ink.c = dim(ink.c, night * smooth((g->clock - m->begin) / 1));
    return dried(f, ink);
}

/* The crowd beside the pitch: a wave of the side that scored runs over strip and mat; before that a murmur that swells
 * as the ball gets near a goal. */
static struct rgb football_mood(const struct frame *f, const struct games *g, const struct spot *k, double u)
{
    const struct football *m = &g->football;
    const double age = g->clock - m->since, end = m->stage == WHISTLE ? smooth((6 - age) / 2) : m->stage == SCORED ? smooth((4.8 - age) / 1.2) : 1;
    const int small = k->led->alone && width_of(f->stage) + height_of(f->stage) < 8, wins = m->stage == SCORED ? m->scored : m->score[1] > m->score[0];
    struct ink ink = {{0, 0, 0}, 0};
    if (small) {  /* a small light: who had the ball last */
        paint_over(&ink, team_color(f, m->color, (m->owner < 0 ? m->last : m->owner) / SIDE), m->stage == KICKOFF ? .3 + .5 * smooth(age) : .8);
    } else {
        paint_over(&ink, k->led->alone ? (struct rgb){0, .16, .04} : dim(crowd(f, m, 24 * u, g->clock), .55), 1);
        paint_over(&ink, (struct rgb){.9, 1, .92}, k->led->alone ? 0 : .5 * exp(-pow((u - m->ball.x / LONG) / .07, 2)));
    }
    if (m->stage >= SCORED) {
        const double joy = smooth(4 * age);
        ink.c = dim(ink.c, 1 - joy);
        paint_over(&ink, dim(toward(team_color(f, m->color, wins), (struct rgb){1, 1, 1}, .15), .2 + .8 * wave01(1.6 * u - .75 * age)), end * joy);
    }
    return dried(f, ink);
}

/* ---- penalties ---- */

static void next_penalty(struct games *g, struct penalties *p)
{
    const double now = p->until;
    int in[2] = {0}, done[2] = {0};
    for (int team = 0; team < 2; team++)
        for (int i = 0; i < 20; i++) {
            in[team] += p->marks[team][i] == 1;
            done[team] += p->marks[team][i] > 0;
        }
    const int left[2] = {done[0] < 5 ? 5 - done[0] : 0, done[1] < 5 ? 5 - done[1] : 0};
    if (p->over || !p->kicks) {
        *p = (struct penalties){.kicks = 1, .team = pick(g, 2)};
        two_colors(g, p->color);
    } else if (in[0] > in[1] + left[1] || in[1] > in[0] + left[0] || done[0] == 20) {
        if ((done[0] >= 5 && done[1] >= 5 && done[0] == done[1]) || done[0] < 5 || done[1] < 5) {
            p->over = 1;
            p->winner = in[1] > in[0];
            p->since = now;
            p->until = now + 7;
            return;
        }
        p->team = 1 - p->team;
        p->kicks++;
    } else {
        p->team = 1 - p->team;
        p->kicks++;
    }
    p->since = now;
    p->shot = now + between_(g, 1.9, 3.2);
    p->until = p->shot + between_(g, 3, 3.6);
    p->from = luck(g) < .5 ? -1 : 1;
    p->aim = (luck(g) < .5 ? -1 : 1) * between_(g, .25, 1.02);  /* 1 is the post */
    p->height = pow(luck(g), 1.4) * 1.05;                        /* 1 is the bar */
    p->dive = luck(g) < .12 ? 0 : luck(g) < .55 ? (p->aim > 0 ? 1 : -1) : (p->aim > 0 ? -1 : 1);
    p->leap = p->dive * between_(g, .45, .8);
    p->bounce = between_(g, -1, 1);
    p->result = fabs(p->aim) > 1 || p->height > 1 ? WIDE_OF_IT : fabs(p->aim - p->leap) < .2 && luck(g) < .85 ? HELD : IN;
    for (int i = 0; i < 20; i++)
        if (!p->marks[p->team][i]) {
            p->marks[p->team][i] = p->result == IN ? 1 : 2;  /* shown only once it has happened */
            break;
        }
}

static struct rgb penalty_view(const struct frame *f, const struct games *g, double u, double v, double thin)
{
    const struct penalties *p = &g->penalties;
    const double x = (21 * u - 10.5) / thin, y = 5 * v, t = g->clock - p->shot, fly = clamp(t / .42, 0, 1), age = g->clock - p->since, post = 7.6;
    const double landed = t - .42, in = p->result == IN && !p->over ? clamp(landed / .1, 0, 1) * fmax(0, 1 - landed / 2.4) : 0;
    const struct rgb mine = team_color(f, p->color, p->team), theirs = team_color(f, p->color, 1 - p->team);
    const double bx = post * p->aim, by = 4 - 3.7 * p->height;  /* where the ball gets to */
    struct ink ink = {{0, 0, 0}, 0};
    paint_over(&ink, (struct rgb){.006, .01, .035}, 1);
    const double who = unit(hash(whole(1.3 * x + 60), whole(y + .5), 177));  /* the crowd on both sides of the goal */
    if (fabs(x) > post + .6 && y < 4.4) {
        const double loud = p->over ? .7 : in > 0 ? .25 + .6 * in : .16 + .1 * smooth(age / 2);
        paint_over(&ink, dim(p->over ? team_color(f, p->color, p->winner) : in > 0 ? mine : who > .5 ? mine : theirs, loud * (.4 + .6 * wave01((.4 + .5 * who) * g->clock + 7 * who))), .9);
    } else if (y < 4.4) {  /* the net, and how it bulges */
        const double ring = in * bump(hypot(x - bx, 1.5 * (y - by)) - 8 * fmax(0, landed), 1.5), weave = .06 + .05 * ((whole(x + 40) + whole(y + .5)) & 1);
        paint_over(&ink, (struct rgb){weave, weave, 1.15 * weave}, 1);
        paint_over(&ink, toward(mine, (struct rgb){1, 1, 1}, .3), .9 * ring + .3 * in);
        if (p->over)
            paint_over(&ink, team_color(f, p->color, p->winner), .8 * wave01(hypot(x, 2 * y - 4) / 9 - .8 * age) * smooth(age / .5) * smooth((6 - age) / 1.5));
    }
    paint_over(&ink, dim((struct rgb){0, .34, .08}, .8), smooth(3 * (y - 4.3)));
    paint_over(&ink, (struct rgb){.6, .6, .56}, smooth(4 * (4.5 - y)) * fmax(dot(fabs(x) - post), fabs(x) < post ? dot(1.2 * y) : 0));
    if (!p->over) {
        /* The keeper sways, then throws himself to one side: from standing to lying. */
        const double leap = smooth((t - .02) / .4), sway = .8 * sin(3.1 * age) * smooth(age) * (1 - leap), kx = sway + post * p->leap * leap, ky = 2.6 + .35 * leap * fabs(p->leap);
        const double tilt = 1.25 * leap * (p->dive ? p->dive : .0), a = x - kx, c = y - ky, along_ = a * sin(tilt) - c * cos(tilt), across = a * cos(tilt) + c * sin(tilt);
        const struct rgb suit = toward(theirs, (struct rgb){1, 1, 1}, .3);
        paint_over(&ink, suit, smooth(2 * (1.75 - fabs(along_ + .1))) * dot(.8 * across));
        paint_over(&ink, (struct rgb){.7, .42, .25}, dot(hypot(across, along_ - 1.7)));
        paint_over(&ink, suit, dot(1.2 * (along_ - .8 - .6 * leap)) * smooth(2 * (2.2 - fabs(across))) * .8);  /* arms */
        /* The one who shoots comes from the side; the ball waits, then gets smaller as it flies away. */
        const double run = clamp((t + .75) / .75, 0, 1), sx = p->from * (4.4 - 3.1 * run) * (1 + .1 * (t < -.75)), gone = 1 - smooth((t - .5) / .6);
        const double leg = run > 0 && run < 1 ? sin(16 * run) : 0;
        paint_over(&ink, dim(mine, .95), gone * dot(.9 * (y - 3.6)) * dot(.8 * (x - sx)));
        paint_over(&ink, (struct rgb){.35, .22, .13}, gone * dot(.9 * (y - 4.8)) * dot(x - sx - .8 * leg));
        const double after_ = fmax(0, landed), back = p->result == HELD ? after_ : 0;
        double at = bx * fly + back * 5 * p->bounce, high = 4.9 + (by - 4.9) * fly - 1.1 * sin(PI * fly) * (1 - p->height) * .5;
        if (p->result == HELD)
            high += 6 * back * back;
        else if (p->result == IN)
            high = fmin(4.1, high + 3 * after_ * after_);
        else
            high -= 9 * after_ * (p->height > 1);
        if (p->result == WIDE_OF_IT)
            at += (p->aim > 0 ? 9 : -9) * after_ * (fabs(p->aim) > 1);
        paint_over(&ink, (struct rgb){1, 1, 1}, dot(hypot(x - at, y - high) * (.75 + .3 * fly)) * smooth(age / .3) * (p->result == IN ? 1 : 1 - smooth((landed - .5) / .4)));
    }
    ink.c = dim(ink.c, p->over ? smooth((7 - age) / 1) : p->kicks == 1 ? smooth(age) : 1);
    return dried(f, ink);
}

static struct rgb penalty_mood(const struct frame *f, const struct games *g, const struct spot *k, double u)
{
    const struct penalties *p = &g->penalties;
    const double t = g->clock - p->shot - .42, age = g->clock - p->since, wave_ = wave01(1.6 * u - .75 * g->clock);
    const int half = u >= .5, small = k->led->alone && width_of(f->stage) + height_of(f->stage) < 8;
    struct ink ink = {{0, 0, 0}, 0};
    if (p->over) {
        paint_over(&ink, team_color(f, p->color, p->winner), smooth(3 * age) * smooth((6.5 - age) / 1.5) * (.2 + .8 * wave_));
    } else if (k->led->alone) {
        paint_over(&ink, team_color(f, p->color, p->team), small ? .8 : .2 + .1 * wave01(g->clock));  /* whose turn it is */
        if (!small && t > 0 && p->result == IN)
            paint_over(&ink, toward(team_color(f, p->color, p->team), (struct rgb){1, 1, 1}, .2), smooth(6 * t) * smooth((2.4 - t) / 1.2));
    } else {  /* a strip counts: five places for each side, from the ends to the middle */
        const double place_ = (half ? 1 - u : u) * 2 * 6;
        const int n = (int)place_;
        int first = 0, done = 0;
        while (done < 20 && p->marks[half][done])
            done++;
        first = done > 5 ? done - 5 : 0;
        const int coming = half == p->team && t < .2 && first + n == done - 1;
        const int mark = n < 5 && !coming ? p->marks[half][first + n] : 0;
        const struct rgb c = team_color(f, p->color, half);
        paint_over(&ink, n > 4 ? (struct rgb){0, 0, 0} : mark == 1 ? c : mark == 2 ? (struct rgb){.16, .16, .17} : dim(c, coming ? .1 + .2 * wave01(1.2 * g->clock) : .07), 1);
    }
    return dried(f, ink);
}

static struct rgb football(const struct frame *f, const struct spot *k)
{
    const struct games *g = f->e->games;
    const int view = (int)f->e->look.value[V4E_VIEW], main = f->stage != &f->e->all ? k->led->device : V4E_DEVICES;
    const struct field *q = &g->field[main];
    const double thin = fmax(1, (LONG - 1) / fmax(1, fmax(q->wide, q->high)));  /* a thing is never narrower than a light */
    double u, v;
    if (where(g, f, k, &u, &v) == ASIDE)
        return view == V4E_FROM_BEHIND ? penalty_mood(f, g, k, u) : football_mood(f, g, k, u);
    return view == V4E_FROM_BEHIND ? penalty_view(f, g, u, v, thin) : view == V4E_FROM_ABOVE ? pitch_above(f, g, u, v, thin) : pitch_side(f, g, u, v, thin);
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
    const int fresh = !g->running || g->variation != variation;
    if (fresh) {
        memset(&g->clock, 0, offsetof(struct games, stamp));
        g->seed = hash((uint64_t)variation, (uint64_t)(int64_t)(clamp(e->last, -1e12, 1e12) * 1000), 175);
        g->running = 1;
        g->variation = variation;
        g->penalties.kicks = 0;
        g->penalties.until = 0;
        if (paint == football)
            new_match(g, &g->football);
    }
    g->clock += step;
    if (paint == blocks) {
        if (fresh || g->blocks.above != (view == V4E_FROM_ABOVE))
            g->blocks = (struct blocks){.above = view == V4E_FROM_ABOVE, .doing = OVER, .since = g->clock, .until = g->clock};
        while (g->blocks.until <= g->clock)
            next_blocks(g, &g->blocks, shape_of(e, g, 4.3));
    } else if (view == V4E_FROM_BEHIND) {
        while (g->penalties.until <= g->clock)
            next_penalty(g, &g->penalties);
    } else {
        while (g->football.clock + BEAT <= g->clock)
            next_beat(g, &g->football);
    }
}
