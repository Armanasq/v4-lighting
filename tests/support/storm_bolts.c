/* The lightning of v4/native/storm.h from the inside, for tests/storm_check.py: this file includes engine.c, so it can look at a bolt. */
#ifndef ENGINE
#define ENGINE "../../v4/native/engine.c"
#endif
#include ENGINE

static struct bolt one;

/* The breakdown model as it was published: from the middle of a circle outward. Returns how many cells it has, in `at`, in their order. */
V4E_API int grow_round(int side, double eta, int sweeps, int most, uint64_t seed, int *at)
{
    const double rim = side / 2 - 1;
    one = (struct bolt){.id = seed, .eta = eta, .nx = side, .ny = side, .cell = 1};
    for (int n = 0; n < side * side; n++) {
        const double r = hypot(n % side - side / 2, n / side - side / 2);
        one.state[n] = r >= rim ? STORM_WALL : STORM_FREE;
        one.field[n] = (float)(r >= rim ? 1 : r < 1 ? 0 : log(r) / log(rim));
    }
    storm_add(&one, side * (side / 2) + side / 2, -1);
    while (one.nodes < most)
        storm_step(&one, sweeps);
    memcpy(at, one.at, (size_t)one.nodes * sizeof *at);
    return one.nodes;
}

/* One bolt as the pattern grows it, on a desk of so many keys. Returns its kind. The other functions are about this one. */
V4E_API int grow_bolt(int kind, double branches, uint64_t seed, double wide, double high)
{
    static struct led light;
    struct storm_look look = {.every = 4, .branches = branches, .thick = 24 / KEY, .softness = .3, .decay = .6, .kind = kind, .right = wide, .bottom = high,
                              .led = &light, .leds = 1, .zoom = 1, .faster = 1};
    light.x = wide * chance(seed, 1, 9);
    light.y = high * chance(seed, 2, 9);
    one.kind = 0;
    storm_begin(&one, &look, seed, 0, NULL);
    storm_grow(&one, 1e9, 0);
    return one.kind;
}
V4E_API int nodes(int *parent, int *main, float *bright, float *size, float *x, float *y, double *stroke, int *strokes)
{
    for (int n = 0; n < one.nodes; n++) {
        parent[n] = one.parent[n];
        main[n] = one.main[n];
        bright[n] = one.bright[n];
        size[n] = one.size[n];
        x[n] = one.x[n];
        y[n] = one.y[n];
    }
    memcpy(stroke, one.stroke, sizeof one.stroke);
    *strokes = one.strokes;
    return one.nodes;
}
/* Every light at its brightest, with the bolt moved to the right by so many keys. */
V4E_API void picture(double moved, double pitch, int columns, int rows, float *out)
{
    static struct storm sky;
    struct storm_look look = {.thick = 24 / KEY, .softness = .3};
    struct bolt *b = &sky.bolt[0];
    *b = one;
    b->lit = 0;
    for (int n = 0; n < b->nodes; n++)
        storm_lit(b, n, fmax(look.thick * b->wide, 1.1 * b->cell) * b->size[n], b->bright[n]);
    for (int n = 0; n < STORM_CLOUDS; n++)
        sky.bolt[0].cloud[n].now = .85f;
    for (int n = 0; n < columns * rows; n++)
        out[n] = (float)storm_light(&sky, &look, n % columns * pitch - moved, n / columns * pitch);
}
