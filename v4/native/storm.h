/*
 * Lightning that is grown anew for every bolt. engine.c includes this file and shows it as the pattern "storm".
 *
 * Simulated: the path. It is the dielectric breakdown model (Niemeyer, Pietronero, Wiesmann, Phys. Rev. Lett. 52, 1033, 1984; for
 * lightning Kim and Lin, "Physically Based Animation and Rendering of Lightning", 2004). The bolt is a conductor on a square grid over the desk. The potential
 * around it solves Laplace's equation, 0 on the bolt and 1 where it is drawn to, and at each step one of the bonds from the bolt to a cell beside
 * it breaks, by chance, in proportion to potential^eta. Tips feel the strongest field and keep growing, what lies behind them starves: that
 * makes branches, no two alike. One thing is added: a bolt is likelier to go on the way it goes than to turn back, by ((1 + cos) / 2)^8 of the
 * turn. More than half of a leader's steps lie within 30 degrees of its way (Jiang et al., Sci. Rep. 7, 2017, 10.1038/s41598-017-03686-w); the
 * power was chosen so that branches leave at about the angle measured in nature, 64 degrees (Atmosphere 13, 1217, 2022).
 * A higher eta makes fewer of them: the shape has 1.71 dimensions at eta 1 and 1.43 at eta 2 (Mathiesen, Jensen, Bakke 2008; Hastings 2001).
 * A bolt that has not arrived when most of its time is over leaves this model: it takes a short, rough way to the end, so that no press waits for long.
 *
 * Taken from measurements: a leader comes down in steps and branches, then the return stroke lights the channel from the ground up, and a
 * flash of negative lightning strikes again down the same channel without the branches, 3 to 5 times in all, about 69 ms apart (geometric mean,
 * a factor of 2 up or down; Florida, 1984). Positive lightning mostly strikes once, has few branches and glows on. Upward lightning
 * branches upward; crawlers run along under the cloud and stay lit where they have been.
 *
 * Drawn to be seen, not measured: all of it runs slower than in nature, where the leader needs a few hundredths of a second and the return stroke none that
 * an eye could follow; how much dimmer and thinner a branch is than the channel it leaves, by how much of the bolt hangs on it; the clouds.
 *
 * Flashes. Real strokes flicker faster than the three flashes a second that are safe to look at (WCAG 2.3.1). So each light sees one flash per bolt, in which
 * the later strokes are ripples: they lift its luminance by RIPPLE at most, which is too little to count as a flash. Only the flickering kind strikes
 * a second time in full. The next bolt waits until BETWEEN after the last full stroke, however fast somebody types. That makes at most two flashes in any second,
 * whatever the settings and the tempo, before the limiter of engine.c sees them. It watches these like all others.
 */
#ifndef V4_STORM_H
#define V4_STORM_H

#ifndef STORM_CELLS  /* the checks grow larger ones */
enum { STORM_CELLS = 3600, STORM_NODES = 640, STORM_SIDE = 200 };  /* STORM_SIDE: cells from one side to the other */
#endif
enum { STORM_BONDS = 6 * STORM_NODES, STORM_GROUP = 16, STORM_CLOUDS = 5, STORM_STROKES = 7 };
#define RIPPLE .075       /* of full luminance. .09 would count: FLASH in engine.c. Less with colors that make more of it: see calm_ripple() there */
#define BETWEEN .7           /* seconds from one full stroke to that of the next bolt */
#define AGAIN .42         /* seconds from the first full stroke of the flickering kind to its second */
#define HALO 12.f         /* the square of how much wider the glow around a bolt is than the bolt */
#define FORWARD 8         /* bonds break in proportion to ((1 + cos) / 2)^FORWARD of the turn */
#define SWEEPS 4          /* of the field after each step. With 2 the shape is too full: 1.35 dimensions at eta 3, with 4 it has 1.32, with 20 1.30 */
#define FORGET 1.         /* seconds: after a longer gap between two frames the sky is empty */

enum storm_kind { STORM_MIX, STORM_FORKED, STORM_FLICKERING, STORM_POSITIVE, STORM_CRAWLER, STORM_SHEET, STORM_UPWARD };
enum storm_from { STORM_BOTH, STORM_ITSELF, STORM_PRESSED };
enum storm_cell { STORM_FREE, STORM_BOLT, STORM_WALL, STORM_GOAL };

struct bolt {
    int kind;                     /* 0: none */
    uint64_t id;
    double start, first, last;    /* seconds: growth begins, and the first and last moment at which a light is at its brightest */
    double grown;                 /* when it has grown, whatever way it takes: so the next bolts don't depend on this one's way */
    double rate, eta, wide, glow; /* nodes per second; `wide`: how thick against the setting; `glow`: how long it glows on, the same */
    int nx, ny, contacts, contact[3], hits;
    double cell, left, top;       /* keys */
    int forward;                  /* it likes to go on the way it goes, */
    double head_x, head_y;        /* and begins in this direction */
    int nodes, bonds, done;       /* done: grown, `bright` is known */
    int patient;                  /* after so many nodes it takes the shortest way to the end: */
    int to;                       /* this cell, or -1: a whole side */
    int again;                    /* strikes a second time in full */
    double stroke[STORM_STROKES]; /* seconds after `first` */
    int strokes;
    int at[STORM_NODES], parent[STORM_NODES];
    float x[STORM_NODES], y[STORM_NODES], bright[STORM_NODES], size[STORM_NODES], way[STORM_NODES];  /* keys; `way`: 0 at the ground, to 1 */
    uint8_t main[STORM_NODES];
    int lit;                      /* so many pieces are lit in this frame: */
    float lit_x[STORM_NODES], lit_y[STORM_NODES], lit_size[STORM_NODES], now[STORM_NODES];  /* keys, 1 / size^2, luminance */
    struct { float left, right, top, bottom, now; } group[STORM_NODES / STORM_GROUP + 1];  /* how far the light of 16 pieces that grew one after the other reaches, and the brightest */
    int bond_from[STORM_BONDS], bond_to[STORM_BONDS];
    float weight[STORM_BONDS], ease[STORM_BONDS], turn[STORM_BONDS];
    float field[STORM_CELLS];
    float pull[STORM_CELLS];      /* how easily air breaks in this cell, */
    int pulled[STORM_CELLS];      /* found when the bolt had so many nodes */
    uint8_t state[STORM_CELLS];
    struct cloud { float x, y, size, delay, now; } cloud[STORM_CLOUDS];
    int clouds;
};
struct storm {
    int started;
    double now, frame, turn, asked_at, aim_x, aim_y;  /* real seconds, now and at the end of this frame; cycles of bolts by themselves; what waits for its turn */
    int asked, aimed;
    uint64_t born, count;
    struct bolt bolt[2];          /* the older one may still glow */
    int newest;
};

/* The settings of one frame, and the box in keys that the picture is laid out on. */
struct storm_look { double every, branches, thick, softness, decay; int kind, from; uint64_t seed; double left, right, top, bottom;
                    double ripple;          /* at most RIPPLE */
                    double passed, faster;  /* seconds since the last frame, and the tempo */
                    const struct led *led; int leds; double zoom; };

/* ---- growing ---- */

static void storm_bonds(struct bolt *b, int node)  /* from a new piece of the bolt to the free cells around it */
{
    const int i = b->at[node] % b->nx, j = b->at[node] / b->nx;
    const float longer = powf(.70710678f, (float)b->eta);  /* the field is less over a longer bond */
    for (int n = 0; n < 9; n++) {
        const int x = i + n % 3 - 1, y = j + n / 3 - 1, cell = y * b->nx + x;
        if (x < 0 || y < 0 || x >= b->nx || y >= b->ny || (b->state[cell] != STORM_FREE && b->state[cell] != STORM_GOAL) || b->bonds >= STORM_BONDS)
            continue;
        double turn = 1;
        if (b->forward) {
            const int before = node ? b->at[b->parent[node]] : 0;
            const double dx = node ? i - before % b->nx : b->head_x, dy = node ? j - before / b->nx : b->head_y;
            turn = pow(.5 + .5 * ((x - i) * dx + (y - j) * dy) / hypot(dx, dy) / hypot(x - i, y - j), FORWARD);
        }
        if (!(turn > 0))
            continue;
        b->bond_from[b->bonds] = node;
        b->ease[b->bonds] = n % 2 ? 1 : longer;
        b->turn[b->bonds] = (float)turn;
        b->bond_to[b->bonds++] = cell;
    }
}

static void storm_add(struct bolt *b, int cell, int parent)
{
    const int n = b->nodes++;
    const uint64_t h = hash(b->id, (uint64_t)cell, 201);
    b->at[n] = cell;
    b->parent[n] = parent;
    b->x[n] = (float)(b->left + b->cell * (cell % b->nx + .5 + .7 * (unit(h) - .5)));  /* a little beside, so that no grid shows */
    b->y[n] = (float)(b->top + b->cell * (cell / b->nx + .5 + .7 * (chance(h, 1, 0) - .5)));
    b->bright[n] = 0;
    b->size[n] = b->kind == STORM_CRAWLER ? .8f : .65f;
    b->state[cell] = STORM_BOLT;
    b->field[cell] = 0;
    storm_bonds(b, n);
}

/* Laplace's equation, some sweeps of successive over-relaxation in the order of a checkerboard, everywhere or only near a cell. The sides mirror: no
 * field goes through them. */
static void storm_relax(struct bolt *b, int sweeps, int near)
{
    enum { NEAR = 14 };
    const int nx = b->nx, ny = b->ny, x = near % nx, y = near / nx;
    const int left = near < 0 || x < NEAR ? 0 : x - NEAR, right = near < 0 || x + NEAR >= nx ? nx : x + NEAR + 1;
    const int top = near < 0 || y < NEAR ? 0 : y - NEAR, bottom = near < 0 || y + NEAR >= ny ? ny : y + NEAR + 1;
    for (int s = 0; s < 2 * sweeps; s++)
        for (int j = top; j < bottom; j++) {
            float *p = b->field + j * nx;
            const float *up = j ? p - nx : p + nx, *down = j < ny - 1 ? p + nx : p - nx;
            const uint8_t *state = b->state + j * nx;
            int i = left + ((left + j + s) & 1);
            if (!i) {
                if (state[0] == STORM_FREE)
                    p[0] += 1.6f * (.25f * (p[1] + p[1] + up[0] + down[0]) - p[0]);
                i = 2;
            }
            for (; i < right && i < nx - 1; i += 2)  /* without the two sides, as this is most of the work */
                if (state[i] == STORM_FREE)
                    p[i] += 1.6f * (.25f * (p[i - 1] + p[i + 1] + up[i] + down[i]) - p[i]);
            if (i < right && state[i] == STORM_FREE)
                p[i] += 1.6f * (.25f * (p[nx - 2] + p[nx - 2] + up[i] + down[i]) - p[i]);
        }
}

/* Breaks one bond. Returns the new node if it has reached the goal, else -1. */
static int storm_step(struct bolt *b, int sweeps)
{
    const int late = b->nodes > b->patient;
    const float eta = (float)b->eta;
    float sum = 0;
    int kept = 0;
    for (int n = 0; n < b->bonds; n++) {
        const int cell = b->bond_to[n];
        if (b->state[cell] != STORM_FREE && b->state[cell] != STORM_GOAL)
            continue;
        b->bond_from[kept] = b->bond_from[n];
        b->bond_to[kept] = cell;
        b->ease[kept] = b->ease[n];
        b->turn[kept] = b->turn[n];
        if (b->pulled[cell] == b->nodes || b->pulled[cell] == STORM_NODES + 1) {
            /* another bond leads there too, or the end has not moved since: `pull` is known */
        } else if (late) {  /* the shortest way to the end, but through air that breaks here easily and there hardly, or it would be drawn with a ruler */
            const float dx = (float)(cell % b->nx - b->to % b->nx), dy = (float)(cell / b->nx - b->to / b->nx);
            const float air = (float)chance(b->id, (uint64_t)cell, 203), near = b->to < 0 ? fmaxf(0, b->field[cell]) : 1000 / (1 + dx * dx + dy * dy);
            b->pull[cell] = powf(near, b->to < 0 ? 12 : 10) * air * air * air * air * air * air;
        } else {
            b->pull[cell] = powf(fmaxf(0, b->field[cell]), eta);
        }
        b->pulled[cell] = late && b->to >= 0 ? STORM_NODES + 1 : b->nodes;
        sum += b->pull[cell] * (late ? sqrtf(sqrtf(b->turn[n])) : b->turn[n] * b->ease[n]);
        b->weight[kept++] = sum;
    }
    b->bonds = kept;
    if (!kept)
        return b->nodes - 1;
    const float dart = (float)chance(b->id, (uint64_t)b->nodes, 202) * sum;
    int low = 0, high = kept - 1;
    while (low < high) {
        const int middle = (low + high) / 2;
        if (b->weight[middle] > dart)
            high = middle;
        else
            low = middle + 1;
    }
    const int cell = b->bond_to[low], reached = b->state[cell] == STORM_GOAL;
    storm_add(b, cell, b->bond_from[low]);
    if (reached)
        return b->nodes - 1;
    storm_relax(b, sweeps, b->nodes % 4 ? cell : -1);  /* one new cell changes little, and most of it nearby; the last answer is the first guess */
    return -1;
}

/* ---- one bolt ---- */

static int storm_cell(const struct bolt *b, double x, double y)
{
    const int i = (int)clamp((x - b->left) / b->cell, 0, b->nx - 1), j = (int)clamp((y - b->top) / b->cell, 0, b->ny - 1);
    return j * b->nx + i;
}

/* Which cells lie on a side: 0 left, 1 right, 2 back, 3 front. */
static int storm_side(const struct bolt *b, int cell, int side)
{
    const int i = cell % b->nx, j = cell / b->nx;
    return side == 0 ? i == 0 : side == 1 ? i == b->nx - 1 : side == 2 ? j == 0 : j == b->ny - 1;
}

/* The bolt runs from a point to a side, with the opposite side at the bolt's own potential, or to one cell. */
static void storm_aim(struct bolt *b, int from, int side, int to)
{
    const int nx = b->nx, cells = nx * b->ny;
    b->to = to;
    b->head_x = to >= 0 ? to % nx - from % nx : side == 0 ? -1 : side == 1;
    b->head_y = to >= 0 ? to / nx - from / nx : side == 2 ? -1 : side == 3;
    if (to >= 0) {  /* two charges in the open: near the answer, so that a few sweeps get there */
        const double fx = from % nx, fy = from / nx, tx = to % nx, ty = to / nx, all = log(1 + 2 * hypot(fx - tx, fy - ty));
        for (int y = 0, n = 0; y < b->ny; y++)
            for (int x = 0; x < nx; x++, n++) {
                const double one = sqrt((x - fx) * (x - fx) + (y - fy) * (y - fy)), other = sqrt((x - tx) * (x - tx) + (y - ty) * (y - ty));
                b->field[n] = (float)clamp(.5 + .5 * log((.5 + one) / (.5 + other)) / all, 0, 1);
            }
        b->state[to] = STORM_GOAL;
        b->field[to] = 1;
    } else {
        for (int n = 0; n < cells; n++) {
            const double u = side < 2 ? (n % nx + 0.) / (nx - 1) : (n / nx + 0.) / (b->ny - 1);
            b->field[n] = (float)(side & 1 ? u : 1 - u);
            b->state[n] = storm_side(b, n, side) ? STORM_GOAL : storm_side(b, n, side ^ 1) ? STORM_WALL : STORM_FREE;
        }
        if (b->state[from] == STORM_GOAL)  /* no way to go */
            b->state[from] = STORM_FREE;
    }
    storm_add(b, from, -1);
    storm_relax(b, 12, -1);
}

static void storm_begin(struct bolt *b, const struct storm_look *k, uint64_t id, double start, const double *aim)
{
    static const struct { double often, eta, wide, glow, seconds, nodes; } KINDS[] = {
        [STORM_FORKED] = {.34, 0, 1, 1, .25, 3.6}, [STORM_FLICKERING] = {.2, .5, .85, .8, .22, 3.7}, [STORM_POSITIVE] = {.13, 1.5, 1.7, 2.6, .45, 3.2},
        [STORM_CRAWLER] = {.13, .5, .9, .9, 1, 2.2}, [STORM_SHEET] = {.1, 0, 1, 1.1, 0, 0}, [STORM_UPWARD] = {.1, -.6, 1, 1.5, .8, 9}};
    const double wide = k->right - k->left + 1, high = k->bottom - k->top + 1;
    memset(b, 0, offsetof(struct bolt, at));
    memset(b->state, 0, sizeof b->state);
    memset(b->pulled, 0, sizeof b->pulled);
    b->id = id;
    b->kind = k->kind;
    if (k->kind == STORM_MIX) {
        double dart = chance(id, 1, 210);
        for (b->kind = STORM_FORKED; b->kind < STORM_UPWARD && dart >= KINDS[b->kind].often; b->kind++)
            dart -= KINDS[b->kind].often;
    }
    b->start = b->first = b->last = start;
    b->wide = KINDS[b->kind].wide * (.85 + .3 * chance(id, 11, 210));  /* no two are as thick or as branched, whatever the settings */
    b->glow = KINDS[b->kind].glow;
    b->eta = clamp(3.4 - 2.4 * k->branches + KINDS[b->kind].eta + .8 * (chance(id, 12, 210) - .5), 1, 6);
    b->again = b->kind == STORM_FLICKERING;
    b->contacts = b->forward = 1;
    /* 3 to 5 strokes, the first included, about 69 ms apart; positive lightning strikes once */
    b->strokes = b->kind == STORM_POSITIVE || b->kind == STORM_CRAWLER || b->kind == STORM_UPWARD ? 1 : 3 + (int)(3 * chance(id, 2, 210)) + b->again;
    for (int n = 1; n < b->strokes; n++) {
        const double bell = sqrt(-2 * log(1 - chance(id, (uint64_t)n, 211))) * cos(2 * 3.14159265358979 * chance(id, (uint64_t)n, 212));
        b->stroke[n] = b->stroke[n - 1] + clamp(.069 * pow(10, .32 * bell), .045, .16);
    }
    /* Most desks have lights only here and there, so it goes to one of them. ponytail: the parts of a desk with more lights than one engine
     * takes (fitting() in player.py) go to other lights each. If that matters, give all parts the same list. */
    const struct led *seen = &k->led[hash(id, 5, 210) % (uint64_t)k->leds];
    const double at_x = clamp(seen->x / k->zoom, k->left, k->right), at_y = clamp(seen->y / k->zoom, k->top, k->bottom);
    if (b->kind == STORM_SHEET) {
        const double size = clamp(.2 * wide, 3, 9), x = aim ? aim[0] : at_x, y = aim ? aim[1] : at_y;
        b->clouds = 2 + (int)(4 * chance(id, 10, 210));
        for (int n = 0; n < b->clouds; n++) {
            struct cloud *c = &b->cloud[n];
            c->size = (float)(size * (.6 + .9 * chance(id, (uint64_t)n, 213)));
            c->x = (float)(x + (n ? 2.4 * size * (2 * chance(id, (uint64_t)n, 214) - 1) : 0));
            c->y = (float)(y + (n ? .7 * size * (2 * chance(id, (uint64_t)n, 215) - 1) : 0));
            c->delay = (float)(.3 * n / STORM_CLOUDS);
        }
        b->last = start + b->cloud[b->clouds - 1].delay + .18;
        b->done = 1;
        return;
    }
    b->cell = fmax(.3, fmax(sqrt(wide * high / STORM_CELLS), fmax(wide, high) / STORM_SIDE));
    for (;; b->cell *= 1.05) {  /* rounding up may be a row too many */
        b->nx = (int)fmax(5, ceil(wide / b->cell));
        b->ny = (int)fmax(5, ceil(high / b->cell));
        if (b->nx <= STORM_SIDE && b->ny <= STORM_SIDE && b->nx * b->ny <= STORM_CELLS)
            break;
    }
    b->left = (k->left + k->right) / 2 - b->nx * b->cell / 2;
    b->top = (k->top + k->bottom) / 2 - b->ny * b->cell / 2;
    const int flip = chance(id, 6, 210) < .5;
    int from, to = -1, side = 3;
    if (aim)
        to = storm_cell(b, aim[0], aim[1]);
    if (b->kind == STORM_CRAWLER) {
        const int broad = wide >= high;
        side = 2 * !broad + flip;
        const double here = side & 1 ? 0 : 1;
        from = broad ? storm_cell(b, k->left + wide * here, at_y) : storm_cell(b, at_x, k->top + high * here);
        if (aim) {  /* from a light about 11 keys away, so that it is seen at once and gets there soon */
            const double way = 8 + 6 * chance(id, 7, 210), turn = 1.4 * (chance(id, 9, 210) - .5);
            const double x = aim[0] + (aim[0] - k->left > wide / 2 ? -way : way) * cos(turn), y = aim[1] + way * sin(turn);
            const struct led *near = k->led;
            for (int n = 1; n < k->leds; n++)
                if (hypot(k->led[n].x / k->zoom - x, k->led[n].y / k->zoom - y) < hypot(near->x / k->zoom - x, near->y / k->zoom - y))
                    near = &k->led[n];
            from = storm_cell(b, near->x / k->zoom, near->y / k->zoom);
        }
    } else if (b->kind == STORM_UPWARD) {
        from = aim ? to : storm_cell(b, at_x, k->bottom + 1);
        side = !aim || aim[1] - k->top > 3 ? 2 : aim[0] - k->left > wide / 2 ? 0 : 1;  /* too near the back: along it */
        b->contacts = side == 2 ? 2 + (chance(id, 8, 210) < .5) : 1;  /* several arms, also where the desk is too low for many branches */
        to = -1;
    } else {  /* from the back. A key there is struck from the side, or there would be no way to see it come */
        const double least = 7, away = aim ? sqrt(fmax(0, least * least - pow(aim[1] - k->top, 2))) + 3 * chance(id, 7, 210) : 0;
        const double x = aim ? aim[0] + (aim[0] - k->left < away || (flip && k->right - aim[0] > away) ? away : -away) : at_x;
        from = storm_cell(b, x, k->top - 1);
        b->contacts = 1 + (b->kind == STORM_FORKED && !aim && wide > 14 && chance(id, 8, 210) < .5);  /* half of all flashes strike more than one place */
    }
    /* Aslant. On a low desk, such as one keyboard of six rows, all of them: upright ones would cross too few keys to look different. */
    if (!aim && (b->kind == STORM_POSITIVE || b->kind == STORM_FLICKERING || (b->kind == STORM_FORKED && high < 12)))
        to = storm_cell(b, at_x + fmax(.8 * high, 11) * (2 * chance(id, 9, 210) - 1), k->bottom + 1);
    if (to == from)  /* the desk is smaller than the way */
        to = -1;
    const double span = to >= 0 ? hypot(to % b->nx - from % b->nx, to / b->nx - from / b->nx) : side < 2 ? b->nx : b->ny;
    b->grown = start + KINDS[b->kind].seconds;
    b->rate = fmax(60, KINDS[b->kind].nodes * span) / KINDS[b->kind].seconds;
    b->patient = (int)fmin(.7 * b->rate * KINDS[b->kind].seconds, STORM_NODES * 3 / 4);
    storm_aim(b, from, side, to);
}

/* After the ground was struck: the flash comes down once more, from the upper part of the channel to another place. Upward ones: another arm, from the lower part. */
static void storm_again(struct bolt *b)
{
    const int hit = b->at[b->contact[0]];
    double all = 0;
    for (int n = b->contact[0]; n >= 0; n = b->parent[n])
        all++;
    b->bonds = 0;
    double up = 0;
    for (int n = b->contact[0]; n >= 0; n = b->parent[n])
        if (++up > .5 * all)
            storm_bonds(b, n);
    for (int i = 0, n = b->kind == STORM_UPWARD ? 0 : (b->ny - 1) * b->nx; i < b->nx; i++, n++) {
        const int spent = abs(i - hit % b->nx) * b->cell < 4;  /* the ground there has lost its charge */
        if (b->state[n] == STORM_BOLT)
            continue;
        b->state[n] = spent ? STORM_WALL : STORM_GOAL;
        b->field[n] = spent ? 0 : 1;
    }
    storm_relax(b, 12, -1);
}

/* What is the channel, and how much hangs on each branch: a branch that carries less is dimmer and thinner. */
static void storm_finish(struct bolt *b)
{
    int mass[STORM_NODES], heir[STORM_NODES], most = 1;
    double longest = 1;
    for (int n = 0; n < b->nodes; n++) {
        mass[n] = 1;
        heir[n] = -1;
        b->main[n] = 0;
    }
    for (int c = 0; c < b->hits; c++)
        for (int n = b->contact[c]; n >= 0; n = b->parent[n])
            b->main[n] = 1;
    for (int n = b->nodes - 1; n > 0; n--)  /* a parent always comes before its children */
        if (!b->main[n]) {
            const int p = b->parent[n];
            if (!b->main[p])
                mass[p] += mass[n];
            else if (mass[n] > most)
                most = mass[n];
            if (heir[p] < 0 || mass[n] > mass[heir[p]])
                heir[p] = n;
        }
    for (int c = 0; c < b->hits; c++) {
        double way = 0;
        for (int n = b->contact[c]; n >= 0; n = b->parent[n]) {
            b->way[n] = (float)way;
            way += n && b->parent[n] >= 0 ? hypot(b->x[n] - b->x[b->parent[n]], b->y[n] - b->y[b->parent[n]]) : 0;
        }
        longest = fmax(longest, way);
    }
    for (int n = 0; n < b->nodes; n++) {
        const int p = b->parent[n];
        if (b->main[n]) {
            b->bright[n] = 1;
            b->size[n] = b->kind == STORM_CRAWLER ? .8f : 1;
            continue;
        }
        b->way[n] = b->way[p] + (float)hypot(b->x[n] - b->x[p], b->y[n] - b->y[p]);
        if (b->main[p])
            b->bright[n] = (float)(mass[n] * b->cell < 1.2 ? 0 : .16 + .3 * sqrt((double)mass[n] / most));  /* what is shorter than a key would be a speck */
        else
            b->bright[n] = b->bright[p] * (heir[p] == n ? .985f : mass[n] * b->cell < 1.2 ? 0 : .6f);
        b->size[n] = b->kind == STORM_CRAWLER ? .8f : .65f + .25f * b->bright[n];
    }
    for (int n = 0; n < b->nodes; n++)
        b->way[n] /= (float)longest;
}

static void storm_grow(struct bolt *b, double until, double not_before)
{
    while (!b->done && fmin(b->grown, b->start + b->nodes / b->rate) <= until) {
        int hit = storm_step(b, SWEEPS);
        if (hit < 0 && b->nodes >= STORM_NODES)
            hit = b->nodes - 1;  /* it ends in the air, as some do */
        if (hit < 0)
            continue;
        b->contact[b->hits++] = hit;
        if (b->hits < b->contacts && b->nodes < STORM_NODES / 2) {
            storm_again(b);
            continue;
        }
        b->done = 1;
        b->rate = fmax(b->rate, b->nodes / (b->grown - b->start));
        b->first = b->kind == STORM_CRAWLER ? b->start : fmax(b->grown, not_before);
        b->last = b->kind == STORM_CRAWLER ? b->grown : b->first + b->again * AGAIN;
        storm_finish(b);
    }
}

/* ---- its light ---- */

/* From 0 right after a stroke to 1 just before the next. */
static double storm_dip(const struct bolt *b, double age)
{
    int n = 0;
    while (n + 1 < b->strokes && b->stroke[n + 1] <= age)
        n++;
    if (n + 1 >= b->strokes || age <= 0)
        return n && age < b->stroke[n] + .017 ? 1 - smooth((age - b->stroke[n]) / .017) : 0;
    const double before = n ? 1 - smooth((age - b->stroke[n]) / .017) : 0;
    return fmax(before, smooth((age - b->stroke[n] - .017) / .025));
}

/* Luminance of the channel, 0 to 1, `age` seconds after its return stroke came by. */
static double storm_fade(double age, double glow)
{
    return smooth(age / .035) * (age < .09 ? 1 : .35 * exp(-(age - .09) / .09) + .65 * exp(-(age - .09) / glow));
}

static void storm_lit(struct bolt *b, int node, double wide, double luminance)
{
    const int n = b->lit++, g = n / STORM_GROUP;
    const float x = b->x[node], y = b->y[node], far = (float)(wide * 3.4641016);  /* HALO is the square of that */
    if (n % STORM_GROUP == 0) {
        b->group[g].left = b->group[g].top = 1e9f;
        b->group[g].right = b->group[g].bottom = -1e9f;
        b->group[g].now = 0;
    }
    b->group[g].left = fminf(b->group[g].left, x - far);
    b->group[g].right = fmaxf(b->group[g].right, x + far);
    b->group[g].top = fminf(b->group[g].top, y - far);
    b->group[g].bottom = fmaxf(b->group[g].bottom, y + far);
    b->lit_x[n] = x;
    b->lit_y[n] = y;
    b->lit_size[n] = (float)(1 / (wide * wide));
    b->now[n] = (float)luminance;
    b->group[g].now = fmaxf(b->group[g].now, b->now[n]);
}

static void storm_shine(struct bolt *b, const struct storm_look *k, double now, double left)
{   /* `left`: how much of its light is left, as the next one has begun */
    /* `decay` is about the light as it is sent, which is the 2.2th root of luminance */
    const double glow = fmax(.04, k->decay * b->glow / 2.2), most = k->ripple, age = now - b->first;
    b->lit = 0;
    if (b->kind == STORM_SHEET) {
        const double dip = storm_dip(b, age);
        for (struct cloud *c = b->cloud; c < b->cloud + b->clouds; c++) {
            /* Each lights up in its own time and all fade together. If one faded before the next, a light between them would flash twice. */
            const double l = .85 * smooth((age - c->delay) / .07) * storm_fade(fmax(.035, now - b->last + .09), glow);
            c->now = (float)(left * (l - fmin(most, .6 * l) * dip));
        }
        return;
    }
    const double dip = storm_dip(b, b->again && age >= AGAIN ? age - AGAIN : age);
    for (int n = 0; n < b->nodes; n++) {
        const double born = now - b->start - n / b->rate;
        double l;
        if (b->kind == STORM_CRAWLER) {  /* the channel stays lit behind its tips until the end. A tip is a ripple brighter: many come by one place */
            const double trail = .5 + most * exp(-fmax(0, born - .06) / .1), over = b->done ? fmax(0, now - b->last) : 0;
            l = smooth(born / .05) * trail * exp(-over / (b->done && !b->main[n] ? .3 * glow : glow));
            if (b->done && !b->main[n])
                l *= 1 - (1 - fmin(1, 2 * b->bright[n])) * smooth(over / .15);
        } else {
            l = b->kind == STORM_UPWARD ? .28 * smooth(born / .08) : .02 * smooth(born / .03) + .035 * smooth(born / .02) * exp(-fmax(0, born) / .04);
            if (b->done) {
                const double struck = age - .05 * b->way[n];
                if (struck > 0 && b->main[n]) {
                    const double again = struck - AGAIN, full = storm_fade(struck, b->again ? .07 : glow);
                    l = fmax(l * exp(-struck / .06), full);
                    if (b->kind == STORM_POSITIVE && struck > .05)
                        l = exp(-fmax(0, struck - .25) / glow);
                    if (b->again && again > 0)
                        l = fmax(l, storm_fade(again, glow));
                    l -= fmin(most, .6 * l) * dip;
                } else if (struck > 0) {
                    l = fmax(l * exp(-struck / .06), b->bright[n] * storm_fade(struck, b->kind == STORM_UPWARD ? glow : .3 * glow));
                }
            }
        }
        l *= left;
        if (l < 2e-5)  /* less than 1 of 255 */
            continue;
        storm_lit(b, n, fmax(k->thick * b->wide, 1.1 * b->cell) * b->size[n], l);
    }
}

/* ---- the storm ---- */

/* Up to the moment `t`: what grows grows on, and what waits begins as soon as it may. */
static void storm_advance(struct storm *s, const struct storm_look *k, double t)
{
    for (;;) {
        struct bolt *b = &s->bolt[s->newest];
        const struct bolt *old = &s->bolt[!s->newest];
        if (b->kind)
            storm_grow(b, t, old->kind ? old->last + BETWEEN : -1e9);
        if (!s->asked || (b->kind && !b->done))
            return;
        const double start = fmax(s->asked_at, b->kind ? b->last + BETWEEN : -1e9);
        if (start > t)
            return;
        const double aim[2] = {s->aim_x, s->aim_y};
        s->newest = !s->newest;
        s->asked = 0;
        storm_begin(&s->bolt[s->newest], k, hash(hash(k->seed, s->born, 220), ++s->count, 221), start, s->aimed ? aim : NULL);
    }
}

static double storm_due(const struct storm *s, const struct storm_look *k, double n)  /* when in its turn the n-th bolt comes by itself */
{
    return n + .15 + .7 * chance(k->seed ^ s->born, (uint64_t)(int64_t)n, 222);
}

/* On to the moment `t`: bolts that come by themselves on the way are asked for in their order. */
static void storm_until(struct storm *s, const struct storm_look *k, double t)
{
    const double pace = k->faster / k->every, before = s->turn;
    if (!(t > s->now))
        return;
    s->turn += (t - s->now) * pace;
    for (double n = fmax(0, floor(before) - 1); k->from != STORM_PRESSED && n <= s->turn; n++) {
        const double due = storm_due(s, k, n), when = t - (s->turn - due) / pace;
        if (due <= before || due > s->turn)
            continue;
        storm_advance(s, k, when);
        if (!s->asked) {
            s->asked = 1;
            s->aimed = 0;
            s->asked_at = when;
        }
    }
    storm_advance(s, k, t);
    s->now = t;
}

/* `time`: any number that differs from start to start, so that the app doesn't show the same storm every day. */
static void storm_open(struct storm *s, const struct storm_look *k, double time)
{
    if (!s->started || k->passed > FORGET) {
        const uint64_t count = s->started ? s->count : 0;
        memset(s, 0, offsetof(struct storm, bolt));
        s->bolt[0].kind = s->bolt[1].kind = s->newest = 0;
        s->started = 1;
        s->count = count;
        memcpy(&s->born, &time, sizeof s->born);
        s->now = -k->passed;
        s->turn = storm_due(s, k, 0) - (.3 + k->passed) * k->faster / k->every;  /* the first one soon */
    }
    s->frame = s->now + k->passed;
}

/* `into`: seconds after the last frame. The newest press counts, if several wait. */
static void storm_press(struct storm *s, const struct storm_look *k, double x, double y, double into)
{
    if (k->from == STORM_ITSELF)
        return;
    storm_until(s, k, s->frame - k->passed + into);
    s->asked = s->aimed = 1;
    s->asked_at = s->now;
    s->aim_x = clamp(x, k->left, k->right);
    s->aim_y = clamp(y, k->top, k->bottom);
}

static void storm_close(struct storm *s, const struct storm_look *k)
{
    storm_until(s, k, s->frame);
    const struct bolt *b = &s->bolt[s->newest];
    if (b->kind)
        storm_shine(&s->bolt[s->newest], k, s->now, 1);
    if (s->bolt[!s->newest].kind)  /* a long glow ends when the next one comes, or that would not be seen */
        storm_shine(&s->bolt[!s->newest], k, s->now, exp(-fmax(0, s->now - b->start) / .1));
}

/* How bright it is at a place, as sent to a light. */
static double storm_light(const struct storm *s, const struct storm_look *k, double x, double y)
{
    double sum = 0;
    for (const struct bolt *b = s->bolt; b < s->bolt + 2; b++) {
        double best = 0;
        if (b->kind == STORM_SHEET) {
            const double cloudy = .25 + .75 * smooth(1.6 * noise(x / 2.4, y / 2.4, 0, b->id) - .3);
            for (const struct cloud *c = b->cloud; c < b->cloud + b->clouds; c++) {
                const double near = 1 - (pow(x - c->x, 2) + 2 * pow(y - c->y, 2)) / (2.6 * c->size * c->size);
                if (near > 0)
                    best = fmax(best, c->now * near * near * near * near * cloudy);
            }
        } else if (b->kind) {
            const float px = (float)x, py = (float)y, soft = (float)k->softness, sharp = 1 - soft, halo = .1f * soft, full = 1.001f + halo;  /* no piece gives more than that */
            float most = 0;
            for (int g = 0; g * STORM_GROUP < b->lit; g++) {
                if (b->group[g].now * full <= most || px <= b->group[g].left || px >= b->group[g].right || py <= b->group[g].top || py >= b->group[g].bottom)
                    continue;
                const int first = g * STORM_GROUP, pieces = b->lit - first < STORM_GROUP ? b->lit - first : STORM_GROUP;
                float all[STORM_GROUP];
                for (int n = 0; n < pieces; n++) {  /* by itself, so that the compiler takes several at once */
                    const float dx = b->lit_x[first + n] - px, dy = b->lit_y[first + n] - py;
                    all[n] = (dx * dx + dy * dy) * b->lit_size[first + n];
                }
                for (int n = 0; n < pieces; n++) {
                    const float far = all[n], light = b->now[first + n];
                    if (far >= HALO || light * full <= most)
                        continue;
                    const float in = far < 1 ? 1 - far : 0, out = 1 - far / HALO, two = in * in, now = light * (two * (sharp * two * two + soft) + halo * out * out);
                    if (now > most)
                        most = now;
                }
            }
            best = most;
        }
        sum = fmax(sum, best);
    }
    return pow(clamp(sum, 0, 1), 1 / 2.2);
}
#endif
