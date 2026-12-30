/* The same as _fitted() in devices/network/banlanx.py, bit for bit, in a sixth of the time: it runs for each picture on a strip.
 * That one explains what it does, and is used where this can't be built. tests/strip_same_check.py compares the two. */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct { const int64_t (*sums)[3]; } Picture;

static double kept(const Picture *p, int a, int b)
{
    int64_t all = 0;
    for (int k = 0; k < 3; k++) {
        const int64_t part = p->sums[b][k] - p->sums[a][k];
        all += part * part;
    }
    return (double)all / (b - a);
}

static void drawn(const Picture *p, const int *borders, int runs, uint8_t *out)
{
    for (int i = 0; i < runs; i++)
        for (int k = 0; k < 3; k++) {
            const int a = borders[i], b = borders[i + 1];
            const uint8_t mean = (uint8_t)rint((double)(p->sums[b][k] - p->sums[a][k]) / (b - a));
            for (int chip = a; chip < b; chip++)
                out[3 * chip + k] = mean;
        }
}

/* rgb and out: `count` colors. last: room for count + 1 borders, `*known` of them from the picture before, and afterwards those of this one.
 * Returns 0, or -1 if something is out of range or there is no memory: then nothing was written. */
int strip_fitted(const uint8_t *rgb, int count, int most, double close, double stay, int *last, int *known, uint8_t *out)
{
    if (count < 1 || count > 100000 || most < 1 || *known < 0 || *known > count + 1)
        return -1;
    for (int i = 0; i < *known; i++)
        if (last[i] < 0 || last[i] > count || (i ? last[i] <= last[i - 1] : last[i] != 0))
            return -1;
    const size_t room = (size_t)count + 2;
    int64_t (*sums)[3] = calloc(room, sizeof *sums);
    double *alone = calloc(3 * room, sizeof *alone), *joined = alone + room, *losses = joined + room;
    int *borders = calloc(room, sizeof *borders), error = -1;
    uint8_t *fresh = calloc(room, 1);
    if (!sums || !alone || !borders || !fresh)
        goto end;
    error = 0;
    const Picture p = {(const int64_t (*)[3])sums};
    int runs = 0; /* borders[0] to borders[runs] */
    double squares = 0;
    for (int i = 0; i < count; i++) {
        for (int k = 0; k < 3; k++) {
            sums[i + 1][k] = sums[i][k] + rgb[3 * i + k];
            squares += rgb[3 * i + k] * rgb[3 * i + k];
        }
        if (i && memcmp(rgb + 3 * i, rgb + 3 * i - 3, 3))
            borders[++runs] = i;
    }
    borders[++runs] = count;
    if (runs <= most) {
        memcpy(out, rgb, 3 * (size_t)count);
        goto keep;
    }

    double old = INFINITY;
    if (*known && last[*known - 1] == count && *known > most / 2) {
        double all = 0;
        for (int i = 0; i + 1 < *known; i++)
            all += kept(&p, last[i], last[i + 1]);
        old = squares - all;
        if (old <= close * count - 1) {
            drawn(&p, last, *known - 1, out);
            goto end;
        }
    }

    for (int i = 0; i < runs; i++) /* joined and losses belong to the border at the start of run i, and 0 has none */
        alone[i] = kept(&p, borders[i], borders[i + 1]);
    losses[0] = INFINITY;
    for (int i = 1; i < runs; i++) {
        joined[i] = kept(&p, borders[i - 1], borders[i + 1]);
        losses[i] = alone[i - 1] + alone[i] - joined[i];
    }
    while (runs > most) {
        int at = 0;
        for (int i = 1; i < runs; i++)
            if (losses[i] < losses[at])
                at = i;
        alone[at - 1] = joined[at];
        const size_t rest = (size_t)(runs - at);
        memmove(borders + at, borders + at + 1, rest * sizeof *borders);
        memmove(alone + at, alone + at + 1, (rest - 1) * sizeof *alone);
        memmove(joined + at, joined + at + 1, (rest - 1) * sizeof *joined);
        memmove(losses + at, losses + at + 1, (rest - 1) * sizeof *losses);
        runs--;
        for (int i = at - 1; i <= at; i++)
            if (i > 0 && i < runs) {
                joined[i] = kept(&p, borders[i - 1], borders[i + 1]);
                losses[i] = alone[i - 1] + alone[i] - joined[i];
            }
    }

    memset(fresh, 1, room);
    for (int round = 0, moved = 1; round < count && moved; round++) {
        moved = 0;
        for (int i = 1; i < runs; i++) {
            if (!fresh[i])
                continue;
            fresh[i] = 0;
            const int a = borders[i - 1], at = borders[i], b = borders[i + 1];
            double left = 0, right = 0;
            int best = 0;
            for (int new = at - 1; new <= at + 1; new += 2)
                if (a < new && new < b) {
                    const double l = kept(&p, a, new), r = kept(&p, new, b);
                    if (!best || l + r > left + right)
                        left = l, right = r, best = new;
                }
            if (best && left + right > alone[i - 1] + alone[i] + 1e-6) {
                borders[i] = best, alone[i - 1] = left, alone[i] = right;
                fresh[i - 1] = fresh[i] = fresh[i + 1] = 1, moved = 1;
            }
        }
    }
    double all = 0;
    for (int i = 0; i < runs; i++)
        all += alone[i];
    if (old < INFINITY && old <= stay * (squares - all) + close * count) {
        drawn(&p, last, *known - 1, out);
        goto end;
    }
    drawn(&p, borders, runs, out);
keep:
    memcpy(last, borders, ((size_t)runs + 1) * sizeof *last);
    *known = runs + 1;
end:
    free(sums), free(alone), free(borders), free(fresh);
    return error;
}
