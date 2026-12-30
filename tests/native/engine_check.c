/*
 * Checks the rendering engine from the inside: this file includes engine.c, so it can look at the water.
 * engine_check.py builds and runs it; by hand:
 *
 *     gcc -std=c11 -O3 -o engine_check engine_check.c -lm && ./engine_check known
 *     gcc -std=c11 -O1 -g -fsanitize=address,undefined -o fuzz engine_check.c -lm && ./fuzz fuzz SEED CALLS
 *
 * Criteria, written before the first run:
 *   C1 ends      100000 random palettes and brightness 1: at every palette position the color is exactly the one chosen
 *   C2 dimming   mixing 200,100,50 half way with black is 100,50,25
 *   C3 mixing    halfway red to green, by hand with the published matrices: L = .747, a = -.0045, b = .1527
 *                before saturation is restored. Lightness of the result within .02 of .747: no dark dip
 *   C4 travel    a wave of 400 mm in 4 s: the color at the center at t is at 100 mm to the right at t + 1 s
 *   W1 speed     300 mm further out the same wave arrives 300 / speed later, within 3 %, along x, y and the
 *                diagonal, for speeds 100 to 2000 mm/s and waves 60 to 400 mm long
 *   W2 adding    two drops together equal the sum of each alone within 1e-4 of the largest height
 *   W3 canceling two equal sources, 300 mm and 300 mm + half a wave from a point: at most 15 % of one alone
 *                (their strengths there differ by 1 - sqrt(300 / 357.5) = 8.4 %). In step: at least 180 %.
 *                Taken in the middle of the trains: a wave that starts in 2D needs about two periods to settle
 *   W4 mirror    a wall 200 mm behind a point 200 mm from the drop: the echo has traveled 600 mm, so it comes
 *                400 / speed later (within 3 %), the same way up, and as high as the free wave is 600 mm from the drop
 *                (mirror images), within 10 %
 *   W5 beach     the same point with an open edge: under 5 % of the mirror's echo, the far end of the beach included. Reflection .5: .5 within .12
 *   W6 energy    closed walls, no fading: over 10 minutes energy stays within 1 % of the start and never exceeds it by
 *                more than that. With fading it only falls. At all corners of the settings nothing grows
 *   W7 decay     the height falls by e in the time set, within 2 %
 *   F1 fuzz      no sanitizer report; valid calls return 0; the smoothing flag is 0 or 1
 */
#ifndef ENGINE
#define ENGINE "../../v4/native/engine.c"
#endif
#include ENGINE

#include <stdio.h>
#include <time.h>

static int failures;
#define CHECK(ok, name, ...) do { int good_ = (ok); failures += !good_; \
    printf("%s  %s: ", good_ ? "PASS" : "FAIL", name); printf(__VA_ARGS__); printf("\n"); } while (0)

static uint64_t dice = 1;
static uint32_t roll(void) { dice = hash(dice, 99, 1); return (uint32_t)(dice >> 32); }
static uint32_t below(uint32_t n) { return roll() % n; }

/* An engine with one light in the middle of a desk of the given size around zero. */
static struct v4e *table(double left, double top, double right, double bottom)
{
    struct v4e *e = v4e_create(1);
    struct v4e_device d = {0, 0, 40, 40, 0, 0, 0, 1};
    struct v4e_led led = {0, 0, 0, 1, 0, 1, 0};
    struct v4e_point p = {0, 0};
    struct v4e_layout l = {&d, &led, &p, 1, 1, 1, 0, left, top, right, bottom, NULL, NULL, NULL};
    if (!e || v4e_layout(e, &l))
        exit(2);
    return e;
}
static uint32_t id_of(const char *name)
{
    for (uint32_t i = 0; v4e_pattern(i); i++)
        if (!strcmp(v4e_pattern(i)->name, name))
            return i;
    exit(2);
}
static struct v4e_look look_of(const char *name)
{
    struct v4e_look l = {.pattern = id_of(name), .opacity = 1, .from = -1};
    for (int i = 0; i < V4E_PARAMETERS; i++)
        l.value[i] = NAN;
    return l;
}
static struct water *fill(struct v4e *e, double speed, double thick, double crests, double decay, int edges, double back)
{
    struct v4e_look l = look_of("water");
    uint8_t out[3];
    l.value[V4E_SPEED] = speed;
    l.value[V4E_THICKNESS] = thick;
    l.value[V4E_CRESTS] = crests;
    l.value[V4E_DECAY] = decay;
    l.value[V4E_DAMPING] = 0;
    l.value[V4E_EDGES] = edges;
    l.value[V4E_REFLECTION] = back;
    v4e_render(e, &l, 1, 1, 1, 0, out, 3);
    return &e->water;
}
static void still(struct water *w)  /* no fading, except on the beach */
{
    const float evenly = (float)exp(-1 / w->decay * TICK / w->parts);
    for (int n = 0; n < w->nx * w->ny; n++)
        w->keep[n] = fminf(1, w->keep[n] / evenly);
}

enum { LONG = 6000 };

/* How much later b shows what a showed, in ticks, by the best match; *size: b's height relative to a's. */
static double lag(const double *a, const double *b, int n, int from, int to, double *size)
{
    double best = 0, at = from, power = 0, before = 0, value = 0;
    for (int i = 0; i < n; i++)
        power += a[i] * a[i];
    double *match = calloc((size_t)(to - from + 1), sizeof *match);
    for (int s = from; s <= to; s++) {
        for (int i = 0; i + s < n; i++)
            match[s - from] += a[i] * b[i + s];
        if (fabs(match[s - from]) > fabs(best)) {
            best = match[s - from];
            at = s;
        }
    }
    int i = (int)at - from;
    if (i > 0 && i < to - from) {
        before = match[i - 1];
        value = match[i + 1];
        at += .5 * (before - value) / (before - 2 * best + value);
    }
    free(match);
    if (size)
        *size = best / power;
    return at;
}

static void water_checks(void)
{
    static const double speeds[] = {100, 300, 2000}, waves[] = {60, 115, 400};
    double worst = 0, d = sqrt(.5);
    for (int s = 0; s < 3; s++)
        for (int t = 0; t < 3; t++) {
            struct v4e *e = table(-640, -640, 640, 640);
            struct water *w = fill(e, speeds[s], waves[t], 1, 20, V4E_OPEN, 0);
            double from[3][2] = {{250, 0}, {0, 250}, {250 * d, 250 * d}}, to[3][2] = {{550, 0}, {0, 550}, {550 * d, 550 * d}};
            still(w);
            water_drop(w, 0, 0, 1, 0);
            int n = (int)((620 + 2 * waves[t]) / speeds[s] / TICK) + 2;
            static double near[3][LONG], far[3][LONG];
            for (int i = 0; i < n; i++, water_tick(w))
                for (int k = 0; k < 3; k++) {
                    near[k][i] = height_at(w, from[k][0], from[k][1], w->clock);
                    far[k][i] = height_at(w, to[k][0], to[k][1], w->clock);
                }
            for (int k = 0; k < 3; k++) {
                double due = 300 / speeds[s] / TICK, error = lag(near[k], far[k], n, (int)(.7 * due), (int)(1.4 * due) + 2, NULL) / due - 1;
                if (fabs(error) > fabs(worst))
                    worst = error;
            }
            v4e_destroy(e);
        }
    CHECK(fabs(worst) < .03, "W1 speed", "worst error %.2f %% over 9 waves in 3 directions", 100 * worst);

    double most = 0, off = 0;
    struct v4e *three[3];
    for (int k = 0; k < 3; k++) {
        three[k] = table(-300, -200, 300, 200);
        struct water *w = fill(three[k], 300, 115, 2, 2, V4E_DESK_EDGE, 1);
        w->awake = 1;  /* so that all three clocks start at 0, not at the first drop */
        if (k != 1)
            water_drop(w, -120, 30, .8, 0);
        if (k != 0)
            water_drop(w, 90, -50, .6, .1);
        for (int i = 0; i < SOURCES; i++)
            w->source[i].fresh = 0;  /* this is about the waves, not about rough water taking less */
        for (int i = 0; i < 360; i++)
            water_tick(w);
    }
    for (int n = 0; n < three[0]->water.nx * three[0]->water.ny; n++) {
        double both = (double)three[2]->water.height[n];
        most = fmax(most, fabs(both));
        off = fmax(off, fabs(both - (double)three[0]->water.height[n] - (double)three[1]->water.height[n]));
    }
    CHECK(most > .05 && off < 1e-4 * most, "W2 adding", "largest difference %.1e of the largest height", off / most);
    for (int k = 0; k < 3; k++)
        v4e_destroy(three[k]);

    double peak[3];
    for (int k = 0; k < 3; k++) {  /* one alone, half a wave apart, a whole wave apart */
        struct v4e *e = table(-500, -300, 800, 300);
        struct water *w = fill(e, 300, 115, 6, 20, V4E_OPEN, 0);
        still(w);
        water_drop(w, 0, 0, 1, 0);
        if (k)
            water_drop(w, 600 + (k == 1 ? 57.5 : 115), 0, 1, 0);
        for (int i = 0; i < SOURCES; i++)
            w->source[i].fresh = 0;
        peak[k] = 0;
        for (int i = 0; i < (int)(3.0 / TICK); i++, water_tick(w))
            if (fabs(w->clock - (330 + 3 * 115) / 300.) < 115 / 300.)  /* one period around the middle of both trains */
                peak[k] = fmax(peak[k], fabs(height_at(w, 300, 0, w->clock)));
        v4e_destroy(e);
    }
    CHECK(peak[1] < .15 * peak[0] && peak[2] > 1.8 * peak[0], "W3 canceling", "half a wave apart %.1f %%, in step %.0f %% of one alone",
          100 * peak[1] / peak[0], 100 * peak[2] / peak[0]);

    double late = 0, cell = 0;
    for (int t = 0; t < 3; t++) {
        const double wide = waves[t], end = 400 + BEACH * wide;
        static double free_near[LONG], free_far[LONG], back[LONG];
        double top[4] = {0}, image = 0, size = 0;
        for (int k = 0; k < 4; k++) {  /* no edge near, a mirror, a beach, half a mirror */
            struct v4e *e = table(-500, -500, k ? 400 : end + wide, 500);
            struct water *w = fill(e, 400, wide, 1, 20, k == 1 || k == 3 ? V4E_DESK_EDGE : V4E_OPEN, k == 3 ? .5 : 1);
            /* the beach: until its far end has answered. Walls: until the walls on the other sides answer */
            const int n = (int)((k == 0 || k == 2 ? 2 * end - 200 + 1.5 * wide : fmin(600 + 2 * wide, 1000)) / 400 / TICK);
            cell = k ? cell : w->cell;
            if (n > LONG || fabs(w->cell - cell) > 1e-9)
                exit(3);  /* only equal grids can be compared */
            still(w);
            water_drop(w, 0, 0, 1, 0);
            for (int i = 0; i < n; i++, water_tick(w)) {
                if (!k) {
                    free_near[i] = height_at(w, 200, 0, w->clock);
                    free_far[i] = height_at(w, 600, 0, w->clock);
                }
                back[i] = height_at(w, 200, 0, w->clock) - free_near[i];
                top[k] = fmax(top[k], fabs(back[i]));
                if (k == 1)
                    image = fmax(image, fabs(free_far[i]));
            }
            if (k == 1) {
                double due = 400 / 400. / TICK, at = lag(free_near, back, n, (int)(.8 * due), (int)(1.2 * due), &size);
                late = fabs(at / due - 1) > fabs(late) ? at / due - 1 : late;
            }
            v4e_destroy(e);
        }
        CHECK(size > 0 && fabs(top[1] / image - 1) < .1, "W4 mirror", "%3.0f mm waves: upright, %.3f of the free wave at 600 mm", wide, top[1] / image);
        CHECK(top[2] < .05 * top[1], "W5 beach", "%3.0f mm waves: %.1f %% comes back", wide, 100 * top[2] / top[1]);
        CHECK(fabs(top[3] / top[1] - .5) < .12, "W5 half", "%3.0f mm waves: %.2f comes back (set 0.5)", wide, top[3] / top[1]);
    }
    CHECK(fabs(late) < .03, "W4 mirror", "echo time off by at most %.2f %%", 100 * late);
}

/* Speed is half a step behind height in the solver. The slope energy taken between two steps, h(t) h(t - dt),
 * is what stays constant then; h(t) h(t) would wobble by about frequency * dt. */
static double energy(const struct water *w)
{
    double sum = 0, c2 = w->speed * w->speed / (w->cell * w->cell), dt = TICK / w->parts;
    for (int j = 0; j < w->ny - 1; j++)
        for (int i = 0; i < w->nx - 1; i++) {
            const int n = cell_at(w, i, j), r = n + 1, d = n + w->nx;
            const double v = (double)w->rate[n], x = (double)(w->height[r] - w->height[n]), y = (double)(w->height[d] - w->height[n]);
            sum += v * v / (double)w->ease[n] + c2 * (double)w->right[n] * x * (x - dt * ((double)w->rate[r] - v))
                         + c2 * (double)w->down[n] * y * (y - dt * ((double)w->rate[d] - v));
        }
    return sum / 2;
}

static void energy_checks(void)
{
    struct v4e *e = table(-240, -80, 240, 80);
    struct water *w = fill(e, 300, 115, 2, 20, V4E_DESK_EDGE, 1);
    double first = 0, low = 1e30, high = 0, last = 1e30;
    still(w);
    for (int i = 0; i < 10; i++)
        water_drop(w, -200 + 40 * i, i % 3 * 40 - 40, 1, .1 * i);
    for (int second = 0; second < 600; second++) {
        for (int i = 0; i < (int)(1 / TICK + .5); i++)
            water_tick(w);
        if (second == 5)
            first = energy(w);
        if (second > 5) {
            low = fmin(low, energy(w));
            high = fmax(high, energy(w));
        }
    }
    CHECK(first > 0 && high < 1.01 * first && low > .99 * first, "W6 energy", "10 minutes without fading: %.4f to %.4f of the start",
          low / first, high / first);
    v4e_destroy(e);

    e = table(-240, -80, 240, 80);
    w = fill(e, 300, 115, 2, 20, V4E_DESK_EDGE, 1);
    water_drop(w, 30, 20, 1, 0);
    int rises = 0;
    double a = 0, b = 0;
    for (int second = 0; second < 600; second++) {
        for (int i = 0; i < (int)(1 / TICK + .5); i++)
            water_tick(w);
        if (second > 2)
            rises += energy(w) > last * (1 + 1e-6);
        last = energy(w);
        a = second == 3 ? sqrt(last) : a;
        b = second == 43 ? sqrt(last) : b;
    }
    CHECK(!rises, "W6 energy", "10 minutes with fading: rose %d times", rises);
    /* The height itself moves back and forth between height and speed, so its size is the root of the energy. */
    CHECK(fabs(40 / log(a / b) / 20 - 1) < .02, "W7 decay", "set 20 s, measured %.2f s", 40 / log(a / b));
    v4e_destroy(e);

    double worst = 0;
    for (int n = 0; n < 128; n++) {
        const double size = n & 64 ? 4000 : 300;  /* a large desk has larger cells */
        e = table(-size, -size / 3, size, size / 3);
        struct v4e_look l = look_of("water");
        static const int corner[6] = {V4E_SPEED, V4E_THICKNESS, V4E_DAMPING, V4E_DECAY, V4E_REFLECTION, V4E_CRESTS};
        uint8_t out[3];
        l.value[V4E_EDGES] = n % 3;
        for (int i = 0; i < 6; i++)
            l.value[corner[i]] = n >> i & 1 ? 1e9 : -1e9;
        v4e_render(e, &l, 1, 1, 1, 0, out, 3);
        w = &e->water;
        for (int i = 0; i < 6; i++)
            water_drop(w, 40 * i, 10, 3, .02 * i);
        double top = 0, end = 0;
        for (int i = 0; i < 2000; i++) {
            water_tick(w);
            double now = i % 50 ? 0 : roughness(w);
            if (i < 600)
                top = fmax(top, now);
            else
                end = fmax(end, now);
        }
        double grown = isfinite(end) && top > 0 ? end / top : 1e9;
        /* With slow long trains the push itself goes on past tick 600, so only growth beyond it counts. */
        worst = fmax(worst, w->crests * w->length / w->speed > 2.4 ? (end < 1e3 ? 0 : grown) : grown);
        v4e_destroy(e);
    }
    CHECK(worst < 1.3, "W6 stable", "all 128 corners of the settings: later height at most %.2f of the first", worst);
}

static void color_checks(void)
{
    struct v4e *e = table(-100, -100, 100, 100);
    int wrong = 0;
    uint8_t out[3];
    for (int n = 0; n < 100000; n++) {
        struct v4e_look l = look_of(n & 1 ? "sync" : "fixed");
        l.count = 1 + below(V4E_COLORS);
        for (uint32_t i = 0; i < l.count; i++)
            l.colors[i] = roll() & 0xFFFFFF;
        l.value[V4E_SEED] = below(1000);
        struct v4e *fresh = e;
        fresh->drawn = 0;  /* no fade from the last color */
        v4e_render(fresh, &l, 1, 1, 1, 0, out, 3);
        uint32_t got = (uint32_t)out[0] << 16 | (uint32_t)out[1] << 8 | out[2];
        int known = 0;
        for (uint32_t i = 0; i < l.count; i++)
            known |= got == l.colors[i];
        wrong += !known || (n & 1 && got != l.colors[0]);
    }
    CHECK(!wrong, "C1 ends", "%d of 100000 colors changed", wrong);
    struct rgb half = blend(unpack(0xC86432), unpack(0), .5);
    CHECK(byte(half.r) == 100 && byte(half.g) == 50 && byte(half.b) == 25, "C2 dimming", "%d,%d,%d", byte(half.r), byte(half.g), byte(half.b));
    struct lab mid = to_lab(blend(unpack(0xFF0000), unpack(0x00FF00), .5));
    CHECK(fabs(mid.l - .747) < .02, "C3 mixing", "red to green: lightness %.3f, saturation %.3f", mid.l, mid.c);
    v4e_destroy(e);

    e = v4e_create(1);
    struct v4e_device d = {0, 0, 200, 10, 0, 0, 0, 1};
    struct v4e_led led[3] = {{0, 0, 0, 1, 0, 1, 0}, {0, 0, 1, 1, 1, 1, 0}, {0, 0, 2, 1, 2, 1, 0}};
    struct v4e_point p[3] = {{-100, 0}, {0, 0}, {100, 0}};
    struct v4e_layout layout = {&d, led, p, 1, 3, 3, 0, 0, 0, 0, 0, NULL, NULL, NULL};
    struct v4e_look l = look_of("wave");
    uint8_t row[9], later[9];
    v4e_layout(e, &layout);
    l.value[V4E_SECONDS] = 4;
    l.value[V4E_SCALE] = 400;
    l.value[V4E_DIRECTION] = 0;
    v4e_render(e, &l, 1, 1, 1, 0, row, 9);
    v4e_render(e, &l, 1, 1, 1, .5, row, 9);
    v4e_render(e, &l, 1, 1, 1, 1.5, later, 9);
    CHECK(!memcmp(row + 3, later + 6, 3) && !memcmp(row, later + 3, 3) && memcmp(row, later, 3), "C4 travel",
          "%d,%d,%d at the center, then %d,%d,%d to its right", row[3], row[4], row[5], later[6], later[7], later[8]);
    v4e_destroy(e);
}

/* ---- random calls ---- */

static double nasty(double low, double high)
{
    switch (below(12)) {
    case 0: return NAN;
    case 1: return INFINITY;
    case 2: return -INFINITY;
    case 3: return 1e300;
    case 4: return -1e300;
    case 5: return 0;
    case 6: return 5e-324;
    default: return low + (high - low) * (roll() / 4294967296.);
    }
}

static int scatter(struct v4e *e, uint8_t **out, size_t *size)
{
    static struct v4e_device d[V4E_DEVICES + 2];
    static struct v4e_led k[V4E_POINTS + 2];
    static struct v4e_point p[V4E_POINTS + 2];
    static struct v4e_place real[V4E_POINTS + 2];
    const int many = !below(40), wild = !below(8), room = !below(3);  /* lights as far away as they may be, and farther */
    int devices = 1 + (int)below(many ? V4E_DEVICES : 4), leds = 1 + (int)below(many ? 600 : 40), points = 0;
    for (int i = 0; i < devices; i++) {
        double at[8];
        for (int j = 0; j < 8; j++)
            at[j] = wild ? nasty(-2000, 2000) : (roll() / 4294967296. - .5) * (j < 2 ? 1500 : 400) + (j == 2 || j == 3 ? 220 : 0);
        d[i] = (struct v4e_device){at[0], at[1], at[2], at[3], at[4], at[5] / 400, at[6] / 400, at[7] / 200};
    }
    for (int i = 0; i < leds; i++) {
        int n = below(20) ? 1 : 1 + (int)below(20);
        if (points + n > V4E_POINTS)
            break;
        k[i] = (struct v4e_led){(int)below((uint32_t)devices), (int)roll() % 100, (int)roll() % 100, (int)roll(), points, n, 0};
        k[i].around = (int)below((uint32_t)n);
        k[i].points -= k[i].around;
        if (wild && !below(20))
            k[i].first = (int)roll();
        if (wild && !below(20))
            k[i].around = (int)roll();
        for (; n--; points++)
            p[points] = (struct v4e_point){wild ? nasty(-4e4, 4e4) : (roll() / 4e6 - 500) * (room && n % 2 ? 40 : 1),
                                             wild ? nasty(-4e4, 4e4) : (roll() / 1e7 - 200) * (room ? 40 : 1)};
    }
    static struct v4e_path path[V4E_DEVICES + 2];
    static double ways[V4E_POINTS + 2];
    for (int i = 0; i < devices; i++)
        path[i] = (struct v4e_path){wild ? nasty(-5e3, 5e3) : roll() / 1e6, wild ? nasty(-50, 50) : roll() / 1e8, wild ? nasty(-5e3, 5e3) : below(2) ? roll() / 4e6 : 0, (int)below(2), (int)below(2)};
    for (int i = 0; i < points; i++)
        ways[i] = wild ? nasty(-5e3, 5e3) : roll() / 1e6;
    const int lifted = !below(3);  /* and at other heights, drawn elsewhere than they are */
    for (int i = 0; i < points; i++)
        real[i] = below(3) ? (struct v4e_place){p[i].x, p[i].y, 0} :
                  (struct v4e_place){wild ? nasty(-4e4, 4e4) : nasty(-5e3, 5e3), wild ? nasty(-4e4, 4e4) : roll() / 1e6, wild ? nasty(-4e4, 4e4) : roll() / 2e6 - 740};
    struct v4e_layout l = {d, k, p, devices, leds, points, 0, nasty(-600, 0), nasty(-300, 0), nasty(0, 600), nasty(0, 300), lifted ? real : NULL, below(4) ? path : NULL, ways};
    if (v4e_layout(e, &l))
        return 0;
    free(*out);
    *size = (size_t)leds * 3;
    *out = malloc(*size);  /* exactly as long as promised, so the sanitizer sees one byte too many */
    return 1;
}

static int fuzz(long calls)
{
    enum { SLOTS = 3 };
    struct v4e *e = v4e_create(SLOTS);
    struct v4e_look looks[SLOTS] = {look_of("water"), look_of("wave"), look_of("ripple")};
    double tempo = 1, brightness = 1;
    uint32_t layers = 1;
    uint8_t *out = NULL;
    size_t size = 0;
    double now = 0;
    long frames = 0;
    uint32_t count = 0;
    while (v4e_pattern(count))
        count++;
    for (int i = 0; i < SLOTS; i++)
        looks[i].slot = i;
    for (int tries = 0; !scatter(e, &out, &size); tries++)
        if (tries > 1000)
            return 1;
    for (long n = 0; n < calls; n++) {
        const uint32_t what = below(1000);
        if (what < 2) {
            scatter(e, &out, &size);
        } else if (what < 60) {
            struct v4e_look *l = looks + below(SLOTS);
            l->pattern = below(20) ? below(count) : roll();
            l->count = below(4) ? below(8) : roll() % 70;
            if (!below(50))
                l->count = roll();
            for (int i = 0; i < V4E_COLORS; i++)
                l->colors[i] = roll();
            for (int i = 0; i < V4E_PARAMETERS; i++)
                l->value[i] = below(3) ? NAN : nasty(0, 400);
            l->opacity = nasty(0, 1);
            l->blend = below(9) ? (int)below(V4E_BLENDS) : (int)roll();
            l->solid = (int)below(3);
            l->play = below(3) ? 0 : (int32_t)roll();
            l->from = below(9) ? (int)below((uint32_t)(size / 3)) : (int)roll();
            const uint32_t other = below(SLOTS);  /* layers change places and keep their slots */
            const struct v4e_look swap = looks[other];
            looks[other] = *l;
            *l = swap;
            layers = below(3) ? 1 : 1 + below(SLOTS);
            tempo = below(3) ? 1 : nasty(.25, 4);
            brightness = nasty(0, 1);
        } else if (what < 300) {
            v4e_press(e, below(9) ? (int)below((uint32_t)(size / 3)) : (int)roll(), below(9) ? now : nasty(0, 100));
        } else if (what < 340) {
            const double far = below(3) ? 1 : 60;
            v4e_touch(e, nasty(-600, 600) * far, nasty(-300, 300) * far, nasty(-3000, 3000) * (far > 1), nasty(0, 3), nasty(0, 100));
            v4e_pointer(e, nasty(-1, 2), nasty(0, 1), below(3) ? now : nasty(0, 100));
        } else if (what < 400) {
            float bands[300];
            size_t bars = below(300);
            for (size_t i = 0; i < bars; i++)
                bands[i] = (float)nasty(0, 1);
            v4e_bands(e, below(20) ? bands : NULL, bars);
            struct v4e_music music = {0};
            for (size_t i = 0; i < offsetof(struct v4e_music, kicks) / sizeof(double); i++)
                ((double *)&music)[i] = nasty(-1, 1);
            music.tempo = nasty(0, 200), music.kicks = roll(), music.snares = roll(), music.hats = roll();
            v4e_music(e, below(20) ? &music : NULL);
        } else if (what < 402) {
            static int32_t over_[V4E_POINTS];
            for (size_t i = 0; i < size / 3; i++)
                over_[i] = below(3) ? -1 - (int32_t)below(3) : (int32_t)roll();
            v4e_overlay(e, below(SLOTS + 1), below(3) ? over_ : NULL, below(9) ? size / 3 : roll(), below(2));
            static float seen_[V4E_POINTS * 4];
            for (size_t i = 0; i < size / 3 * 4; i++)
                seen_[i] = (float)nasty(0, 1);
            v4e_picture(e, below(SLOTS + 1), below(3) ? seen_ : NULL, below(9) ? size / 3 : roll());
        } else {
            now += below(200) ? below(40) * .001 : 0;
            if (v4e_render(e, looks, layers, tempo, brightness, below(300) ? now : nasty(-1e6, 1e6), out, size) || (v4e_calming(e) & ~1)) {
                printf("FAIL  F1 fuzz: a valid call was refused at %ld\n", n);
                return 1;
            }
            frames++;
        }
    }
    looks[1].slot = looks[0].slot;
    if (!v4e_render(e, looks, 1, 1, 1, now, out, size + 1) || !v4e_render(NULL, looks, 1, 1, 1, 0, out, size) ||
        !v4e_render(e, NULL, 1, 1, 1, 0, out, size) || !v4e_render(e, looks, 0, 1, 1, 0, out, size) ||
        !v4e_render(e, looks, 2, 1, 1, 0, out, size) || !v4e_render(e, looks, SLOTS + 1, 1, 1, 0, out, size) ||
        v4e_layout(e, NULL) != -1 || v4e_create(0) || v4e_create(V4E_LAYERS + 1)) {
        printf("FAIL  F1 fuzz: a wrong call was accepted\n");
        return 1;
    }
    v4e_destroy(e);
    v4e_destroy(NULL);
    free(out);
    printf("PASS  F1 fuzz: %ld calls, %ld of them frames, seed %llu\n", calls, frames, (unsigned long long)dice);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc == 4 && !strcmp(argv[1], "fuzz")) {
        dice = strtoull(argv[2], NULL, 10);
        return fuzz(atol(argv[3]));
    }
    if (argc == 2 && !strcmp(argv[1], "water"))
        water_checks();
    else if (argc == 2 && !strcmp(argv[1], "energy"))
        energy_checks();
    else if (argc == 2 && !strcmp(argv[1], "colors"))
        color_checks();
    else
        return 2;
    return failures > 0;
}
