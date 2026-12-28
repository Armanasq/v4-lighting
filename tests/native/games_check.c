/*
 * Checks the rules of the games from the inside: this file includes engine.c. games_scene_check.py builds and runs it, and says what is judged.
 * The referee here keeps a well of his own, a plain table of cells that is filled from the pieces alone and never
 * looks at the masks the game works with.
 */
#ifndef ENGINE
#define ENGINE "../../v4/native/engine.c"
#endif
#include ENGINE
#include <stdio.h>

static int failures;
static void judge(int ok, const char *what)
{
    printf("%s  %s\n", ok ? "PASS" : "FAIL", what);
    failures += !ok;
}
static int by_size(const void *a, const void *b) { return (*(const double *)a > *(const double *)b) - (*(const double *)a < *(const double *)b); }

/* ---- falling blocks ---- */

static int well[TALL][WIDE * DEEP];  /* 0 or 1 */
static int at_cell(const struct blocks *b, const struct way *w, int z, int out[4][2])  /* the cells of the piece: layer, place in it */
{
    const struct cells c = turned(b->above, b->now.kind, w->turn);
    int count = 0;
    for (int i = 0; i < 4; i++) {
        int one[2] = {b->above ? z : z + c.y[i], b->above ? w->a + c.x[i] + b->a * (w->b + c.y[i]) : w->a + c.x[i]}, known = 0;
        for (int j = 0; j < count; j++)
            known |= out[j][0] == one[0] && out[j][1] == one[1];
        if (!known)
            memcpy(out[count++], one, sizeof one);
        if (w->a + c.x[i] >= b->a || w->a + c.x[i] < 0 || (b->above && (w->b + c.y[i] >= b->b || w->b + c.y[i] < 0)))
            return -1;  /* outside */
    }
    return count;
}
static int all_free(const struct blocks *b, const struct way *w, int z)
{
    int c[4][2];
    const int n = at_cell(b, w, z, c);
    for (int i = 0; i < n; i++)
        if (c[i][0] < 0 || (c[i][0] < TALL && well[c[i][0]][c[i][1]]))
            return 0;
    return n > 0;
}

static void blocks_rules(int above, int games)
{
    static double lasted[4000];
    int overlaps = 0, floats = 0, wrong_lines = 0, wrong_wells = 0, wrong_ends = 0, through = 0, cleared = 0, pieces = 0, lines = 0, endings[4] = {0};
    char line[400];
    for (int game = 0; game < games; game++) {
        struct games *g = calloc(1, sizeof *g);
        struct blocks *b = &g->blocks;
        int own = 0;
        g->seed = hash((uint64_t)game, 11, 12);
        *b = (struct blocks){.above = above, .doing = OVER};
        memset(well, 0, sizeof well);
        next_blocks(g, b, 4.3);
        const double begin = b->since;
        const int cells = b->a * b->b;
        while (b->doing != OVER && b->count < 5000) {
            int c[4][2];
            const struct piece p = b->now;
            /* The whole way, 200 looks a second: between two layers it is in both. A turn or step counts from its start on. */
            for (double t = p.enter; t < p.land; t += .005) {
                int i = 0;
                while (i + 1 < p.ways && p.way[i + 1].at <= t)
                    i++;
                const double deep = above ? 0 : fallen(&p, t);
                through += !all_free(b, &p.way[i], p.top - (int)floor(deep)) || !all_free(b, &p.way[i], p.top - (int)ceil(deep - 1e-9));
            }
            const struct way *last = &p.way[p.ways - 1];
            const int n = at_cell(b, last, p.z, c);
            overlaps += !all_free(b, last, p.z);
            floats += p.z > 0 && all_free(b, last, p.z - 1);
            if (n < 1 || overlaps)
                break;
            for (int i = 0; i < n; i++)
                well[c[i][0]][c[i][1]] = 1;
            pieces++;
            const int before = b->lines;
            next_blocks(g, b, 4.3);  /* it lands */
            int full = 0;
            for (int z = 0; z < TALL; z++) {
                int have = 0;
                for (int i = 0; i < cells; i++)
                    have += well[z][i];
                if (have < cells)
                    continue;
                full++;
                memmove(well[z], well[z + 1], (size_t)(TALL - 1 - z) * sizeof *well);
                memset(well[TALL - 1], 0, sizeof *well);
                z--;
            }
            wrong_lines += b->lines - before != full;
            own += full;
            next_blocks(g, b, 4.3);  /* the lines go, the next one enters, or can't */
            int left = 0;
            for (int z = 0; z < TALL; z++)
                for (int i = 0; i < cells; i++) {
                    wrong_wells += well[z][i] != (int)(b->layer[z] >> i & 1);
                    left += well[z][i];
                }
            if (b->doing == OVER)
                wrong_ends += b->ending == CLEARED ? left > 0 || !full : all_free(b, &b->now.way[0], b->now.top);
        }
        lines += own;
        cleared += b->ending == CLEARED;
        endings[b->ending]++;
        lasted[game] = b->since - begin;
        free(g);
    }
    qsort(lasted, (size_t)games, sizeof *lasted, by_size);
    const double low = lasted[games / 10], half = lasted[games / 2], high = lasted[games * 9 / 10];
    int right = 0;
    for (int i = 0; i < games; i++)
        right += lasted[i] >= 60 && lasted[i] <= 240;
    snprintf(line, sizeof line, "blocks %s: %d games, %d pieces: %d overlaps, %d on nothing, %d times through others on the way", above ? "from above" : "from the side",
             games, pieces, overlaps, floats, through);
    judge(!overlaps && !floats && !through, line);
    snprintf(line, sizeof line, "blocks %s: %d lines, %d miscounted, %d cells other than the referee's", above ? "from above" : "from the side", lines, wrong_lines, wrong_wells);
    judge(!wrong_lines && !wrong_wells && lines > games, line);
    snprintf(line, sizeof line, "blocks %s: %d ends without a reason; endings %d %d %d, won %d", above ? "from above" : "from the side", wrong_ends, endings[0], endings[1], endings[2], cleared);
    judge(!wrong_ends && endings[0] > games / 5 && endings[1] > games / 5 && endings[2] > games / 5 && cleared > 0 && cleared < games / 10, line);
    snprintf(line, sizeof line, "blocks %s: a game lasts %.0f s, one in ten under %.0f and one in ten over %.0f; %.0f %% within 1 to 4 minutes", above ? "from above" : "from the side",
             half, low, high, 100. * right / games);
    judge(half >= 60 && half <= 240 && right * 10 >= games * 7, line);
}

int main(int argc, char **argv)  /* how many games; 1000 if not said */
{
    const int games = argc > 1 ? atoi(argv[1]) : 1000;
    if (games < 1 || games > 4000)
        return 2;
    blocks_rules(0, games);
    blocks_rules(1, games);
    return failures > 0;
}
