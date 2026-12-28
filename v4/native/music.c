/*
 * What the played sound is made of, for engine/music.py: drums, beat, notes and sides (struct v4e_music in engine.h), and the levels
 * that effects drew before there was more. Pure arithmetic: no system calls, no clock, memory only in v4a_create. Any sample is safe.
 *
 * Sound is cut into pieces of 21 ms, one each 5 ms. They fade in slowly and out fast, so that the newest sound counts early. Drums, beat
 * and loudness come from these; notes, and the low levels of the two sides, from pieces of 340 ms. How it is done, and by whom:
 *   drums     the rise of the logarithm of each range of notes, over its own recent mean: S. Boeck, F. Krebs, M. Schedl, "Evaluating the
 *             online capabilities of onset detection methods", ISMIR 2012. Each range counts against its own recent peak: D. Stowell,
 *             M. Plumbley, "Adaptive whitening for improved real-time audio onset detection", ICMC 2007
 *   tempo     how well those rises repeat after one, two, three and four beats: M. Davies, M. Plumbley, "Causal tempo tracking of
 *             audio", ISMIR 2004. Tempos near 120 are likelier: D. Ellis, "Beat tracking by dynamic programming", J. New Music Research
 *             36, 2007
 *   beat      the place at which the last beats fit best. It goes on by itself between, so a beat is known before it is heard
 *   keys      a note is as strong as its overtones together, which are taken away before the next one is looked for: A. Klapuri, "Multiple fundamental
 *             frequency estimation by summing harmonic amplitudes", ISMIR 2006
 *   loudness  the weights of ITU-R BS.1770
 * Numbers that were tried out were tried on other made-up songs than those of tests/music_check.py.
 */
#include "engine.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

#define PI 3.14159265358979323846
#define QUIET 3.2e-6      /* power: what stays under -55 LKFS is not made any larger */
#define MEMORY 8.0        /* seconds in which a recent peak falls to a third */
#define LATE .016         /* seconds from a drum to the middle of its rise */
enum { PIECE = 1024, HOP = 256, FOLD = 8, TAPS = 12 * FOLD, DEEP = 2048, KEPT = 4096, LONGEST = 2048,
       RANGES = 33, KINDS = 5, DRUMS = 3, SIZES = 4, FLATS = 11,
       RISES = 640, TEMPOS = 140, LAGS = 400, PLACES = 32, EVERY = 24, SNARES = 4,   /* rises are kept for two pieces each, 6.8 s of them */
       LEVELS = 110, DEEPER = 4, DEEPER_TAPS = 32, MANY = 16, CHANNELS = 32 };
enum { LOW, BODY, MIDDLE, NOISE, HIGH };

static const double FALL[DRUMS] = {.15, .12, .06};    /* seconds in which the value of a drum falls to a third */
static const double APART[DRUMS] = {.1, .1, .06};     /* seconds between two of the same */
static const double LEAST[DRUMS] = {.24, .45, .02};     /* how much its range must rise, where 1 is from nothing to the recent peak */

#define KEY_QUICK 1024    /* samples of the thinned sound for the keys from KEY_SPLIT on, 170 ms */
#define KEY_SPLIT 7      /* G2 */
#define KEY_LEAST 2e-4    /* the smallest tone that counts, where 1 is a sine at full scale */
#define KEY_OUT 1.3       /* so many times as strong as what is around it */
#define KEY_PICTURES 2    /* of the sound in a row until a key counts as pressed */
#define KEY_CLEAR 3.4     /* and one of the first four overtones of a note this much: noise has peaks too, but none like that */
#define KEY_NEXT .12      /* the weakest of several notes, against the strongest */
#define KEY_ON .24         /* against the strongest of the last seconds */
#define KEY_OFF .06
#define KEY_BACK 8        /* pictures of the sound, 32 ms each, over which a tone is compared with itself */
#define KEY_NEW 3       /* pressed: its tone is so many times as strong as the least of those */
#define KEY_AGAIN 2     /* the same for a key that is held already */
#define KEY_REST 7        /* so many pictures from one press to the next */
#define KEY_FORGET .99
#define KEY_QUIET .02

struct v4a {
    double rate, step;            /* of the samples after thinning, and seconds from piece to piece */
    int many, channels;           /* one of `many` samples is kept, so that all else works at 32 to 68 kHz */
    double share[CHANNELS][2];    /* how much of each channel is on the left and on the right */
    float turn[2][LONGEST], re[LONGEST], im[LONGEST], wide[2][LONGEST / 2 + 1];  /* for the transform: twice as fast as doubles */

    double thin[24 * MANY], raw[2][48 * MANY];
    int raws, due;
    double sound[2][2 * KEPT];    /* the latest samples: KEPT of them up to `end`, and `fresh` of the next piece after it */
    int end, fresh;
    double window[PIECE], heard[PIECE / 2 + 1], bank[RANGES][PIECE / 2 + 1], place[RANGES];
    int from[RANGES], to[RANGES], part[KINDS], cut[2], flat[FLATS + 1];
    double window_sum, scale, both[PIECE / 2 + 1], counts[RANGES], range[RANGES], peak[RANGES], before[2][RANGES];

    double taps[TAPS], deep[2][DEEP], slow_window[DEEP], slow_sum, quick_window[KEY_QUICK], quick_sum;
    double chroma[V4E_NOTES], tuned[2], strongest;
    struct { double strong, tone[KEY_BACK], top, dip; int on, off, held, wait; uint32_t presses; } key[V4E_KEYS];  /* on, off: for how many pictures of the sound in a row */
    double key_top;
    double edge[V4E_RANGES + 1], tilt[V4E_RANGES], level[2][V4E_RANGES], deepest[2][V4E_RANGES];
    int low_ranges;

    uint64_t pieces;
    double clock;
    double strong[KINDS], was[KINDS][3], hiss[2], hiss_then, then, high[2][3], state[2][2][2];  /* hiss: the power from 1.5 to 7 kHz and above that, in the last 5 ms alone */
    int maybe;                    /* in how many pieces it is known whether that was a hat */
    double mean[DRUMS], usual[DRUMS], limit[DRUMS], when[DRUMS], struck[DRUMS], waver;  /* waver: how much the low notes rise all the time, over a second */
    uint32_t count[DRUMS];
    double best[10][SIZES], most[SIZES], fast[SIZES], power, steady, top;
    double pan[3], bright, rough, wave[V4E_WAVE], loud;
    double lacking, full, lowest, drop;   /* seconds without bass, how strong it was before */

    double rises[RISES], strikes[RISES], other[2],  /* strikes: the same, with more of kick and snare */
         fit[TEMPOS], lag, sure, beats, snares[SNARES], accent[4], chord[V4E_NOTES];
    int found, doubts, astray;

    /* The 110 levels of the whole sound */
    double hann[3][PIECE], hann_sum[3], deeper_taps[DEEPER_TAPS], deeper[2][PIECE / 4], border[LEVELS + 1], center[LEVELS];
};

/* ---- small math ---- */

static double clamp(double v, double low, double high) { return v > low ? (v < high ? v : high) : low; }  /* NaN gives low */
static double falls(double passed, double seconds) { return exp(-passed / seconds); }
static double wrap(double v) { return v - floor(v); }

/* Samples of a low pass that is at half its height at `edge`, a share of the rate. Larger `beta`: steeper and less let through. */
static double bessel(double x)
{
    double sum = 1, term = 1;
    for (int i = 1; i < 40; i++)
        sum += term *= x * x / (4. * i * i);
    return sum;
}
static void low_pass(double *taps, int count, double edge, double beta)
{
    double sum = 0;
    for (int i = 0; i < count; i++) {
        const double t = i - (count - 1) / 2., u = 2 * t / (count - 1);
        taps[i] = (fabs(t) < 1e-9 ? 2 * edge : sin(2 * PI * edge * t) / (PI * t)) * bessel(beta * sqrt(fmax(0, 1 - u * u)));
        sum += taps[i];
    }
    for (int i = 0; i < count; i++)
        taps[i] /= sum;
}

/* A window that rises over all but the last `end` samples and falls over those. Returns its sum. */
static double uneven(double *window, int size, int end)
{
    double sum = 0;
    for (int i = 0; i < size; i++)
        sum += window[i] = i < size - end ? .5 - .5 * cos(PI * i / (size - end)) : .5 + .5 * cos(PI * (i - size + end) / end);
    return sum;
}

/* The transform of a->re and a->im in place. Two sounds at once: one in each. */
static void transform(struct v4a *a, int n)
{
    float *restrict re = a->re, *restrict im = a->im;
    for (int i = 1, j = 0; i < n; i++) {
        int bit = n >> 1;
        for (; j & bit; bit >>= 1)
            j ^= bit;
        j |= bit;
        if (i < j) {
            const float r = re[i], m = im[i];
            re[i] = re[j], im[i] = im[j], re[j] = r, im[j] = m;
        }
    }
    for (int at = 0; at < n; at += 4) {  /* the first two steps, which turn by quarters only */
        const float a0 = re[at] + re[at + 1], a1 = re[at] - re[at + 1], a2 = re[at + 2] + re[at + 3], a3 = re[at + 2] - re[at + 3];
        const float b0 = im[at] + im[at + 1], b1 = im[at] - im[at + 1], b2 = im[at + 2] + im[at + 3], b3 = im[at + 2] - im[at + 3];
        re[at] = a0 + a2, re[at + 1] = a1 + b3, re[at + 2] = a0 - a2, re[at + 3] = a1 - b3;
        im[at] = b0 + b2, im[at + 1] = b1 - a3, im[at + 2] = b0 - b2, im[at + 3] = b1 + a3;
    }
    for (int half = 4; half < n; half *= 2) {
        const float *restrict c = a->turn[0] + half, *restrict s = a->turn[1] + half;
        for (int at = 0; at < n; at += 2 * half) {
            float *restrict r0 = re + at, *restrict i0 = im + at, *restrict r1 = re + at + half, *restrict i1 = im + at + half;
            for (int k = 0; k < half; k++) {
                const float r = r1[k] * c[k] - i1[k] * s[k], m = r1[k] * s[k] + i1[k] * c[k];
                r1[k] = r0[k] - r, i1[k] = i0[k] - m;
                r0[k] += r, i0[k] += m;
            }
        }
    }
}

/* The power of the two sounds at the lowest `count` frequencies, into a->wide. */
static void powers(struct v4a *a, int n, int count)
{
    transform(a, n);
    for (int k = 0; k < count; k++) {
        const int m = (n - k) & (n - 1);
        const float r = a->re[k] + a->re[m], i = a->im[k] - a->im[m], s = a->im[k] + a->im[m], j = a->re[m] - a->re[k];
        a->wide[0][k] = .25f * (r * r + i * i);
        a->wide[1][k] = .25f * (s * s + j * j);
    }
}

/* ---- start ---- */

/* What BS.1770 multiplies the power at a frequency with: its two filters, whose numbers it gives for 48 kHz. */
static double heard(double f)
{
    const double w = 2 * PI * fmin(f, 20000) / 48000, filter[2][5] = {
        {1.53512485958697, -2.69169618940638, 1.19839281085285, -1.69065929318241, .73248077421585}, {1, -2, 1, -1.99004745483398, .99007225036621}};
    double gain = 1;
    for (int i = 0; i < 2; i++) {
        const double *b = filter[i];
        gain *= (pow(b[0] + b[1] * cos(w) + b[2] * cos(2 * w), 2) + pow(b[1] * sin(w) + b[2] * sin(2 * w), 2)) /
                (pow(1 + b[3] * cos(w) + b[4] * cos(2 * w), 2) + pow(b[3] * sin(w) + b[4] * sin(2 * w), 2));
    }
    return gain;
}

/* Channels in the order of WAVE files: front left and right, middle, bass, then pairs. */
static void sides(struct v4a *a)
{
    const int n = a->channels, middles = n == 1 ? 1 : n == 3 || n == 5 ? 1 : n > 5 ? 2 : 0;
    for (int i = 0; i < n; i++) {
        const int middle = n == 1 || (i >= 2 && i < 2 + middles), right = (i > 2 ? i - middles : i) % 2;
        a->share[i][0] = middle ? (n == 1 ? 1 : .7) : !right;
        a->share[i][1] = middle ? (n == 1 ? 1 : .7) : right;
    }
}

V4E_API void v4a_destroy(struct v4a *a) { free(a); }

/* NULL if there is no memory or the sound is none: 8 to 768 kHz, 1 to 32 channels. */
V4E_API struct v4a *v4a_create(double rate, int channels)
{
    struct v4a *a = rate >= 8000 && rate <= 768000 && channels >= 1 && channels <= CHANNELS ? calloc(1, sizeof *a) : NULL;
    if (!a)
        return NULL;
    a->many = 1;
    while (rate / a->many > 68000)
        a->many *= 2;
    a->channels = channels;
    a->rate = rate / a->many;
    a->step = HOP / a->rate;
    sides(a);
    for (int half = 1; half < LONGEST; half *= 2)
        for (int k = 0; k < half; k++) {
            a->turn[0][half + k] = (float)cos(PI * k / half);
            a->turn[1][half + k] = (float)-sin(PI * k / half);
        }
    a->raws = a->many > 1 ? 24 * a->many : 0;
    if (a->raws)
        low_pass(a->thin, a->raws, .5 / a->many, 7);

    double squares = 0;
    a->window_sum = uneven(a->window, PIECE, PIECE / 4);
    for (int i = 0; i < PIECE; i++)
        squares += a->window[i] * a->window[i];
    a->scale = 2 / squares / PIECE;
    const double wide = a->rate / PIECE, last = fmin(16000, a->rate * .45) / wide;
    for (int k = 0; k <= PIECE / 2; k++)
        a->heard[k] = heard(k * wide);
    static const double COUNTS[KINDS] = {.45, .1, .1, .25, .1};
    int kind[RANGES], many[KINDS] = {0};
    for (int i = 0; i < RANGES; i++) {  /* at least one frequency wide */
        const double from = i < 6 ? i + .5 : 6.5 * pow(last / 6.5, (i - 6) / (RANGES - 6.)), to = i < 5 ? i + 1.5 : 6.5 * pow(last / 6.5, (i - 5) / (RANGES - 6.));
        const double f = sqrt(from * to) * wide;
        a->from[i] = PIECE / 2;
        for (int k = 0; k <= PIECE / 2; k++) {
            a->bank[i][k] = clamp(fmin(k + .5, to) - fmax(k - .5, from), 0, 1);
            if (a->bank[i][k] > 0) {
                a->from[i] = k < a->from[i] ? k : a->from[i];
                a->to[i] = k + 1;
            }
        }
        a->place[i] = clamp(log2(f / 80) / 7, 0, 1);
        kind[i] = f < 150 ? LOW : f < 400 ? BODY : f < 1500 ? MIDDLE : f < 6000 ? NOISE : HIGH;
        many[kind[i]]++;
        a->peak[i] = 1e-3;
    }
    for (int i = 0; i < RANGES; i++)
        a->counts[i] = COUNTS[kind[i]] / many[kind[i]];
    static const double PARTS[KINDS] = {0, 150, 400, 1500, 6000};
    for (int i = 0; i < KINDS; i++)
        a->part[i] = (int)fmin(PIECE / 2, ceil(PARTS[i] / wide));
    a->cut[0] = (int)ceil(150 / wide);
    a->cut[1] = (int)ceil(2000 / wide);
    for (int i = 0; i <= FLATS; i++)
        a->flat[i] = (int)ceil(300 * pow(fmin(15000, a->rate * .4) / 300, i / (double)FLATS) / wide);

    low_pass(a->taps, TAPS, .5 / FOLD, 8);
    low_pass(a->deeper_taps, DEEPER_TAPS, 750 * FOLD / a->rate, 8);
    a->slow_sum = uneven(a->slow_window, DEEP, DEEP / 4);
    a->quick_sum = uneven(a->quick_window, KEY_QUICK, KEY_QUICK / 4);
    const double slow = a->rate / FOLD / DEEP;
    while (30 * pow(fmin(20000, a->rate * .48) / 30, a->low_ranges / (double)V4E_RANGES) < fmin(500, .35 * a->rate / FOLD))
        a->low_ranges++;
    for (int i = 0; i <= V4E_RANGES; i++) {
        const double ratio = fmin(20000, a->rate * .48) / 30, f = 30 * pow(ratio, i / (double)V4E_RANGES);
        a->edge[i] = i <= a->low_ranges ? f / slow : f / wide;
        if (i < V4E_RANGES)  /* as inputs.Analyzer: 4.5 decibels for each octave, as music gets weaker by that */
            a->tilt[i] = 4.5 * log2(fmax(200, f * pow(ratio, .5 / V4E_RANGES)) / 200) + 20 * log10(2 / (i < a->low_ranges ? a->slow_sum : a->window_sum));
    }
    for (int i = 0; i < 2; i++) {  /* Butterworth high passes of two poles */
        const double w = tan(PI * fmin(i ? 7000 : 1500, a->rate * .4) / a->rate), norm = 1 / (1 + sqrt(2) * w + w * w);
        a->high[i][0] = norm;
        a->high[i][1] = 2 * (w * w - 1) * norm;
        a->high[i][2] = (1 - sqrt(2) * w + w * w) * norm;
    }
    a->strongest = .02;
    a->loud = 1e-3;
    a->top = QUIET;
    for (int i = 0; i < SIZES; i++)
        a->most[i] = QUIET;
    for (int i = 0; i < DRUMS; i++)
        a->when[i] = -1;

    for (int i = 0; i < 3; i++) {
        const int n = i == 0 ? PIECE / 4 : i == 1 ? PIECE / 2 : PIECE, each = i == 0 ? FOLD * DEEPER : i == 1 ? FOLD : 1;
        const double late = (i < 2 ? (TAPS - 1) / 2. : 0) + (i < 1 ? FOLD * (DEEPER_TAPS - 1) / 2. : 0) + (a->raws ? (a->raws - 1) / 2. / a->many : 0);  /* the taps look back */
        for (int k = 0; k < n; k++)
            a->hann_sum[i] += a->hann[i][k] = .5 - .5 * cos(2 * PI * fmax(0, each * (k + 1 - n) + each * n - 1 - late) / (each * n - 1));
    }
    for (int i = 0; i <= LEVELS; i++)
        a->border[i] = 30 * pow(fmin(20000, rate * .48) / 30, i / (double)LEVELS);
    for (int i = 0; i < LEVELS; i++)
        a->center[i] = sqrt(a->border[i] * a->border[i + 1]);
    a->end = KEPT;
    return a;
}

/* ---- the pieces ---- */

static void compare(struct v4a *a);

/* One more rise: the beat goes on, and each eighth of a second it is compared with what was heard. */
static void beat(struct v4a *a, double rise, double strike)
{
    if (a->lag > 0) {
        const double before = a->beats;
        a->beats += 1 / (2 * a->lag);
        if (floor(before + .25) != floor(a->beats + .25)) {  /* late in the beat, when its notes and drums were heard: which of the four is it? */
            double same = 0, one = 0, other = 0;
            for (int i = 0; i < V4E_NOTES; i++) {
                same += a->chroma[i] * a->chord[i];
                one += a->chroma[i] * a->chroma[i];
                other += a->chord[i] * a->chord[i];
                a->chord[i] = a->chroma[i];
            }
            for (int i = 0; i < 4; i++)
                a->accent[i] *= .93;
            a->accent[(int)(4 * wrap(floor(before) / 4) + .5) % 4] += (one * other > 1e-12 ? 1 - same / sqrt(one * other) : 0) + .2 * a->struck[0];
        }
    }
    if (a->pieces % 2) {
        a->other[0] = rise;
        a->other[1] = strike;
        return;
    }
    memmove(a->rises, a->rises + 1, sizeof a->rises - sizeof *a->rises);
    a->rises[RISES - 1] = a->other[0] + rise;
    memmove(a->strikes, a->strikes + 1, sizeof a->strikes - sizeof *a->strikes);
    a->strikes[RISES - 1] = a->other[1] + strike;
    if (a->pieces % EVERY == 0)
        compare(a);
}

static double lag_of(const struct v4a *a, double tempo) { return 60 / (60 * pow(200 / 60., tempo / (TEMPOS - 1))) / (2 * a->step); }

/* The seconds from snare to snare if the last ones came evenly, else 0. In most music with drums that is two beats. */
static double backbeat(const struct v4a *a)
{
    const double *at = a->snares, now = (at[0] - at[SNARES - 1]) / (SNARES - 1);
    for (int i = 0; i < SNARES - 1; i++)
        if (at[SNARES - 1] <= 0 || fabs(at[i] - at[i + 1] - now) > .08 * now)
            return 0;
    return a->clock - at[0] < 1.5 * now ? now : 0;
}

static void compare(struct v4a *a)
{
    double mean = 0, much, again[LAGS + 1];
    for (int i = 0; i < RISES; i++)
        mean += a->rises[i] / RISES;
    for (int i = 0; i < PIECE; i++) {
        a->re[i] = i < RISES ? a->rises[i] - mean : 0;
        a->im[i] = 0;
    }
    transform(a, PIECE);
    for (int i = 0; i < PIECE; i++) {
        a->re[i] = (a->re[i] * a->re[i] + a->im[i] * a->im[i]) / PIECE;
        a->im[i] = 0;
    }
    transform(a, PIECE);
    much = a->power < QUIET ? 0 : clamp((a->re[0] - .35) / .35, 0, 1);  /* nothing in silence. The slow shimmer of a held chord repeats too, but hardly rises */
    for (int i = 0; i <= LAGS; i++)
        again[i] = a->re[0] > 1e-3 && i < RISES ? a->re[i] / a->re[0] / (1 - i / (double)RISES) : 0;
    int best = 0;
    const double back = backbeat(a);
    double most = -1;
    for (int i = 0; i < TEMPOS; i++) {
        const double lag = lag_of(a, i), tempo = 30 / (lag * a->step);
        double fit = 0;
        for (int beat = 1; beat <= 4; beat++) {
            const int whole = (int)(lag * beat);
            const double u = lag * beat - whole;
            fit += whole < LAGS ? .25 * (again[whole] * (1 - u) + again[whole + 1] * u) : 0;
        }
        a->fit[i] += (fit - a->fit[i]) * .3;
        /* What repeats after a beat does so after two as well, about as well: so the faster one wins unless the slower one fits clearly better */
        double likely = pow(fmax(0, a->fit[i]), 8) * exp(-pow(log2(tempo / 170), 2) / 1.42);
        likely *= a->lag > 0 && fabs(lag / a->lag - 1) < .04 ? 1.5 : 1;
        likely *= fabs(back * tempo / 60 - 2) < .1 ? 10 : 1;
        if (likely > most) {
            most = likely;
            best = i;
        }
    }
    a->sure += (much * clamp((a->fit[best] - .12) / .35, 0, 1) - a->sure) * .3;
    a->found = a->sure > (a->found ? .2 : .35);
    if (a->sure < .05) {
        a->lag = 0;
        return;
    }
    double shift = 0;
    if (best > 0 && best < TEMPOS - 1) {
        const double l = a->fit[best - 1], m = a->fit[best], r = a->fit[best + 1];
        shift = clamp(.5 * (l - r) / fmin(-1e-9, l - 2 * m + r), -.5, .5);
    }
    const double lag = lag_of(a, best + shift);
    if (a->lag > 0 && fabs(lag / a->lag - 1) < .04) {
        a->doubts = 0;
        a->lag += .2 * (lag - a->lag);
    } else if (!(a->lag > 0) || ++a->doubts > 3) {
        a->lag = lag;
        a->doubts = 0;
        a->astray = 9;
    }
    /* Where the beat is: the place at which the last seven fit best */
    double fits[PLACES];
    best = 0;
    for (int i = 0; i < PLACES; i++) {
        fits[i] = 0;
        double weight = 1;
        for (int beat = 0; beat < 7; beat++, weight *= .85) {
            const double at = RISES - 1 + LATE / (2 * a->step) - (i / (double)PLACES + beat) * a->lag;
            const int whole = (int)floor(at);
            if (whole >= 0 && whole < RISES - 1)
                fits[i] += weight * (a->strikes[whole] * (1 - at + whole) + a->strikes[whole + 1] * (at - whole));
        }
        best = fits[i] > fits[best] ? i : best;
    }
    const double l = fits[(best + PLACES - 1) % PLACES], m = fits[best], r = fits[(best + 1) % PLACES];
    const double place = (best + clamp(.5 * (l - r) / fmin(-1e-9, l - 2 * m + r), -.5, .5)) / PLACES, off = wrap(place - a->beats + .5) - .5;
    a->astray = fabs(off) > .12 ? a->astray + 1 : 0;
    if (!a->astray || a->astray > 3) {
        a->beats += a->astray ? off : .3 * off;
        a->astray = 0;
    }
}

/* How much each range of notes rose all at once, by the logarithm: for the tempo. */
static double rise(struct v4a *a)
{
    double sum = 0;
    for (int i = 0; i < RANGES; i++) {
        a->peak[i] = fmax(fmax(a->range[i], a->peak[i] * falls(a->step, MEMORY)), 1e-3);
        const double now = log1p(30 * a->range[i] / a->peak[i]) / log(31);
        sum += a->counts[i] * fmax(0, now - a->before[a->pieces % 2][i]);
        a->before[a->pieces % 2][i] = now;
    }
    return sum;
}

/* A drum is a sudden rise of the strength in its range, measured by the strongest there lately. A kick sweeps down through the range above
 * its own, which a bass note does not. A snare is noise and no overtones of a note. A hat has hardly anything but the
 * highest notes. Is there more, it may be a snare or the click of a kick: 11 ms later the snare is known and the click is over.
 * Returns how much kick and snare rose. */
static double drums(struct v4a *a)
{
    double up[KINDS], sum[KINDS] = {0};
    for (int k = 1; k < PIECE / 2; k++)
        sum[k < a->part[1] ? LOW : k < a->part[2] ? BODY : k < a->part[3] ? MIDDLE : k < a->part[4] ? NOISE : HIGH] += a->both[k] * a->scale;
    sum[HIGH] = a->hiss[1];
    for (int i = 0; i < KINDS; i++) {
        double *was = a->was[i], now = sqrt(sum[i]);
        a->strong[i] = fmax(fmax(now, a->strong[i] * falls(a->step, MEMORY)), 1e-3);
        up[i] = fmax(0, now - fmin(was[0], fmin(was[1], was[2]))) / a->strong[i];
        was[2] = was[1], was[1] = was[0], was[0] = now;
    }
    const double value[DRUMS] = {up[LOW], up[NOISE], up[HIGH]};
    for (int i = 0; i < DRUMS; i++) {
        const double since = a->clock - a->when[i];
        a->struck[i] *= falls(a->step, FALL[i]);
        a->usual[i] *= falls(a->step, MEMORY);
        int is = value[i] > LEAST[i] && value[i] > (i < 2 ? .5 : .3) * a->usual[i] && value[i] > 2 * a->mean[i] && (i || value[0] > 5 * a->waver) && since > APART[i];
        if (is && i == 0)
            is = up[BODY] > .2 || up[LOW] > .5;
        if (is && i == 1) {
            double all = 0, logs = 0;
            for (int k = a->part[3]; k < a->part[4]; k++) {
                all += a->both[k] / (a->part[4] - a->part[3]);
                logs += log(a->both[k] + 1e-12) / (a->part[4] - a->part[3]);
            }
            is = exp(logs) > .2 * all;
        }
        if (i == 2) {
            is = is && value[i] > .25 * (a->was[HIGH][0] / a->strong[HIGH] - value[i]);  /* more than noise wavers by itself */
            if (is && !a->maybe && a->hiss[0] > .2 * a->hiss[1]) {
                a->maybe = 3;
                a->then = value[i];
                a->hiss_then = a->hiss[1];
            }
            is = is && !a->maybe;
            a->then = is ? 0 : a->then;
            if (a->maybe && --a->maybe == 0)
                is = a->hiss[1] > .06 * a->hiss_then;
            is = is && a->clock - a->when[1] > .09;
        }
        if (is) {
            a->count[i]++;
            if (i == 1) {
                memmove(a->snares + 1, a->snares, sizeof a->snares - sizeof *a->snares);
                a->snares[0] = a->clock;
            }
            a->when[i] = a->clock;
            a->usual[i] = fmax(a->usual[i], LEAST[i]);
            a->limit[i] = fmax(1.5 * a->usual[i], 3 * LEAST[i]);  /* one far stronger than all others is no measure for them */
            if (i == 2 && a->then > 0)  /* it was struck before, and the click is part of that */
                a->struck[i] = clamp(a->then / a->usual[i], 0, 1);
        }
        if (a->clock - a->when[i] < .02 && (i < 2 || !(a->then > 0))) {  /* how strong it is shows only when all of it is in the piece */
            a->usual[i] = fmax(a->usual[i], fmin(value[i], a->limit[i]));
            a->struck[i] = fmax(a->struck[i], clamp(value[i] / a->usual[i], 0, 1));
        }
        a->mean[i] += (fmin(value[i], .5 * a->usual[i]) - a->mean[i]) * a->step / .1;
    }
    a->waver += (value[0] - a->waver) * a->step;
    return value[0] + value[1];
}

static void loudness(struct v4a *a)
{
    static const double SINK[SIZES] = {.08, .1, .08, .05};
    double size[SIZES] = {0};  /* all as it is heard, then three ranges */
    double lowest = 0;         /* below the body of a snare, so that only a bass or a kick ends a break */
    const double hertz = a->rate / PIECE;
    for (int k = 0; k <= PIECE / 2; k++) {
        size[0] += a->both[k] * a->heard[k] * a->scale;
        lowest += k * hertz < 120 ? a->both[k] * a->scale : 0;
        size[k < a->cut[0] ? 1 : k < a->cut[1] ? 2 : 3] += a->both[k] * a->scale;
    }
    const int slot = (int)fmod(a->clock, 10);
    if (slot != (int)fmod(a->clock - a->step + 10, 10))
        memset(a->best[slot], 0, sizeof a->best[slot]);
    for (int i = 0; i < SIZES; i++) {
        a->fast[i] = fmax(a->fast[i] + .6 * (size[i] - a->fast[i]), a->fast[i] * falls(a->step, SINK[i]));
        a->best[slot][i] = fmax(a->best[slot][i], a->fast[i]);
    }
    a->power += (size[0] - a->power) * a->step / .15;
    a->steady += (size[0] - a->steady) * a->step / fmin(3, fmax(a->step, a->clock));
    a->drop *= falls(a->step, .8);
    const double bass = a->lowest = fmax(a->lowest + .6 * (lowest - a->lowest), a->lowest * falls(a->step, SINK[1]));
    if (a->power < QUIET) {
        a->lacking = a->full = 0;
    } else if (bass < .1 * a->full) {
        a->lacking += a->step;
    } else if (bass > .15 * a->full) {
        if (a->lacking > 3 && a->full > QUIET)
            a->drop = 1;
        a->lacking = 0;
        a->full += (bass - a->full) * a->step / 4;
    }
}

/* Which keys of a piano would sound like this. `size`: of each frequency; `off`: how far the music is out of tune, in semitones. Returns the most of `found`. */
static double pick(struct v4a *a, double off, const double *size, double *found)
{
    enum { PEAKS = 160, OVERTONES = 16, HANDS = 8 };
    const double wide = a->rate / FOLD / DEEP;
    const int from = (int)ceil(55 / wide), to = (int)fmin(DEEP / 2 - 2, .42 * a->rate / FOLD / wide);
    double sums[DEEP / 2 + 1], where[PEAKS], left[PEAKS], out[PEAKS], first = 0, most = 0;
    int near[DEEP / 2], count = 0;
    sums[0] = 0;
    memset(found, 0, V4E_KEYS * sizeof *found);
    for (int k = 0; k < DEEP / 2; k++) {
        sums[k + 1] = sums[k] + size[k];
        near[k] = -1;
    }
    for (int k = from; k < to; k++)
        most = fmax(most, size[k]);
    for (int k = from; k < to && count < PEAKS; k++) {
        if (size[k] <= size[k - 1] || size[k] < size[k + 1] || size[k] < KEY_LEAST || size[k] < .003 * most)
            continue;
        const int low = (int)fmax(0, fmin(k - 8, k / 1.25)), high = (int)fmin(DEEP / 2 - 1, fmax(k + 8, k * 1.25));
        const double mean = (sums[high + 1] - sums[low]) / (high + 1 - low);
        if (size[k] < KEY_OUT * mean)  /* drums are everywhere, notes stand out */
            continue;
        const double l = log(size[k - 1] + 1e-12), m = log(size[k]), r = log(size[k + 1] + 1e-12);
        where[count] = (k + .5 * (l - r) / (l - 2 * m + r)) * wide;
        left[count] = size[k];
        out[count] = size[k] / mean;
        near[k] = count++;
    }
    /* the overtones each key would have, and how much each counts */
    int at[V4E_KEYS][OVERTONES], may[V4E_KEYS];
    double counts[V4E_KEYS][OVERTONES], f = 440 * pow(2, (36 - 69 + off) / 12);
    for (int i = 0; i < V4E_KEYS; i++, f *= 1.0594630943592953) {
        int lowest = 0;
        double clear = 0;
        for (int h = 0; h < OVERTONES; h++) {
            const double want = f * (h + 1), side = fmax(.028 * want, .8 * wide);
            at[i][h] = -1;
            for (int k = (int)((want - side) / wide); k <= (want + side) / wide + 1 && k < to; k++)
                if (near[k] >= 0 && fabs(where[near[k]] - want) < side && (at[i][h] < 0 || left[near[k]] > left[at[i][h]]))
                    at[i][h] = near[k];
            counts[i][h] = (f + 52) / (want + 320);
            if (h < 4 && at[i][h] >= 0)
                lowest++, clear = fmax(clear, out[at[i][h]]);
        }
        may[i] = clear > KEY_CLEAR && (at[i][0] >= 0 || (i <= 16 && lowest >= 3));  /* only the lowest notes may lack their first tone */
    }
    for (int hand = 0; hand < HANDS && count; hand++) {
        int best = -1;
        double top = 0;
        for (int i = 0; i < V4E_KEYS; i++) {
            double sum = 0;
            for (int h = 0; h < OVERTONES && may[i]; h++)
                sum += at[i][h] < 0 ? 0 : counts[i][h] * left[at[i][h]];
            if (sum > top)
                top = sum, best = i;
        }
        if (best < 0 || top < KEY_NEXT * first)
            break;
        first = fmax(first, top);
        may[best] = 0;
        found[best] = top;
        for (int h = 0; h < OVERTONES; h++)
            if (at[best][h] >= 0)
                left[at[best][h]] = 0;
    }
    return first;
}

static void keys(struct v4a *a, double off)
{
    const double wide = a->rate / FOLD / DEEP;
    double sizes[2][DEEP / 2], found[V4E_KEYS], quick[V4E_KEYS], first;
    for (int k = 0; k < DEEP / 2; k++)
        sizes[0][k] = sqrt(a->wide[0][k] + a->wide[1][k]) * 2 / a->slow_sum;
    first = pick(a, off, sizes[0], found);
    /* the higher keys are far enough apart for less of the sound, which tells sooner */
    memset(a->re, 0, DEEP * sizeof *a->re);
    memset(a->im, 0, DEEP * sizeof *a->im);
    for (int i = 0; i < KEY_QUICK; i++) {
        a->re[i] = a->deep[0][DEEP - KEY_QUICK + i] * a->quick_window[i];
        a->im[i] = a->deep[1][DEEP - KEY_QUICK + i] * a->quick_window[i];
    }
    powers(a, DEEP, DEEP / 2);
    for (int k = 0; k < DEEP / 2; k++)
        sizes[1][k] = sqrt(a->wide[0][k] + a->wide[1][k]) * 2 / a->quick_sum;
    first = fmax(first, pick(a, off, sizes[1], quick));
    memcpy(found + KEY_SPLIT, quick + KEY_SPLIT, (V4E_KEYS - KEY_SPLIT) * sizeof *found);
    a->key_top = fmax(fmax(a->key_top * KEY_FORGET, first), KEY_QUIET);
    for (int i = 0; i < V4E_KEYS; i++) {
        const double now = found[i] / a->key_top;
        a->key[i].on = now > KEY_ON ? a->key[i].on + 1 : 0;
        a->key[i].off = now < KEY_OFF ? a->key[i].off + 1 : 0;
        /* a tone that only comes back into sight was not pressed */
        const double at = 440 * pow(2, (i + 36 - 69 + off) / 12) / wide;
        const double *size = sizes[i >= KEY_SPLIT];
        double tone = 0, least = 1e9;
        for (int h = 1; h <= 3; h++)
            for (int k = (int)(at * h); k <= (int)(at * h) + 1 && k < DEEP / 2; k++)
                tone += size[k] * size[k];
        tone = sqrt(tone);
        for (int j = 0; j < KEY_BACK; j++)
            least = fmin(least, a->key[i].tone[j]);
        memmove(a->key[i].tone + 1, a->key[i].tone, (KEY_BACK - 1) * sizeof tone);
        a->key[i].tone[0] = tone;
        a->key[i].wait -= a->key[i].wait > 0;
        if (a->key[i].on >= KEY_PICTURES) {
            if (!a->key[i].wait && tone > (a->key[i].held ? KEY_AGAIN * a->key[i].dip : KEY_NEW * least)) {
                a->key[i].presses++;
                a->key[i].wait = KEY_REST;
                a->key[i].top = 0;
            }
            a->key[i].held = 1;
        }
        a->key[i].dip = tone > a->key[i].top ? tone : fmin(a->key[i].dip, tone);  /* since it was strongest: one that swells is not pressed again */
        a->key[i].top = fmax(a->key[i].top, tone);
        if (a->key[i].off >= 3)
            a->key[i].held = 0;
        a->key[i].strong = a->key[i].held ? fmax(now, .3 * a->key[i].strong) : 0;
    }
}

/* The notes, and the low levels of the two sides. */
static void notes(struct v4a *a)
{
    for (int i = 0; i < DEEP; i++) {
        a->re[i] = a->deep[0][i] * a->slow_window[i];
        a->im[i] = a->deep[1][i] * a->slow_window[i];
    }
    powers(a, DEEP, DEEP / 2 + 1);
    for (int side = 0; side < 2; side++)
        for (int i = 0; i < a->low_ranges; i++) {
            a->deepest[side][i] = a->wide[side][(int)ceil(a->edge[i])];
            for (int k = (int)ceil(a->edge[i]); k < a->edge[i + 1]; k++)
                a->deepest[side][i] = fmax(a->deepest[side][i], a->wide[side][k]);
        }
    const double wide = a->rate / FOLD / DEEP;
    const int from = (int)ceil(75 / wide), to = (int)fmin(DEEP / 2 - 16, 2100 / wide);
    double size[DEEP / 2 + 1], around = 0, most = 0, found[V4E_NOTES] = {0}, pitch[DEEP / 4], loud[DEEP / 4], turn[2] = {0}, sum = 0;
    int count = 0;
    for (int k = from - 16; k < to + 16; k++)
        size[k] = sqrt(a->wide[0][k] + a->wide[1][k]);
    for (int k = from; k < to; k++)
        most = fmax(most, size[k]);
    for (int k = from - 16; k < from + 14; k++)
        around += size[k];
    for (int k = from; k < to; k++) {  /* a note stands out of the 31 frequencies around it, which noise does not */
        around += size[k + 14];
        const double here = around + size[k + 15];
        if (size[k] > size[k - 1] && size[k] >= size[k + 1] && size[k] * 31 > 3.5 * here && size[k] > .01 * most && size[k] > .02 && count < DEEP / 4) {
            const double l = log(size[k - 1] + 1e-12), m = log(size[k]), r = log(size[k + 1] + 1e-12);
            const double f = (k + .5 * (l - r) / (l - 2 * m + r)) * wide;
            pitch[count] = 12 * log2(f / 440) + 9;
            loud[count] = size[k] / (1 + (f / 700) * (f / 700));  /* the overtones of a note are other notes */
            turn[0] += loud[count] * cos(2 * PI * pitch[count]);
            turn[1] += loud[count] * sin(2 * PI * pitch[count]);
            sum += loud[count++];
        }
        around -= size[k - 16];
    }
    if (count)
        for (int i = 0; i < 2; i++)
            a->tuned[i] += .04 * (turn[i] / sum - a->tuned[i]);
    const double off = atan2(a->tuned[1], a->tuned[0]) / (2 * PI);
    for (int i = 0; i < count; i++)
        found[(((int)lrint(pitch[i] - off)) % 12 + 12) % 12] += loud[i];
    keys(a, off);
    a->strongest = fmax(.02, a->strongest * .98);
    for (int i = 0; i < V4E_NOTES; i++) {
        a->chroma[i] += .2 * (found[i] - a->chroma[i]);
        a->strongest = fmax(a->strongest, a->chroma[i]);
    }
}

static void hiss(struct v4a *a)
{
    double sum[2] = {0, 0};
    for (int side = 0; side < 2; side++)
        for (int filter = 0; filter < 2; filter++) {
            const double *in = a->sound[side] + a->end - HOP, *h = a->high[filter];
            double *z = a->state[side][filter];
            for (int i = 0; i < HOP; i++) {
                const double out = h[0] * in[i] + z[0];
                z[0] = z[1] - 2 * h[0] * in[i] - h[1] * out;
                z[1] = h[0] * in[i] - h[2] * out;
                sum[filter] += out * out / HOP;
            }
            for (int i = 0; i < 2; i++)  /* so small that they cost time */
                z[i] = fabs(z[i]) < 1e-20 ? 0 : z[i];
        }
    a->hiss[0] = fmax(0, sum[0] - sum[1]);
    a->hiss[1] = sum[1];
}

/* The next HOP samples are in place. */
static void piece(struct v4a *a, double high[2][V4E_RANGES])
{
    a->pieces++;
    a->clock += a->step;
    const double *sound[2] = {a->sound[0] + a->end - PIECE, a->sound[1] + a->end - PIECE};
    for (int i = 0; i < PIECE; i++) {
        a->re[i] = sound[0][i] * a->window[i];
        a->im[i] = sound[1][i] * a->window[i];
    }
    powers(a, PIECE, PIECE / 2 + 1);
    for (int k = 0; k <= PIECE / 2; k++)
        a->both[k] = a->wide[0][k] + a->wide[1][k];
    for (int side = 0; side < 2; side++)
        for (int i = a->low_ranges; i < V4E_RANGES; i++)
            for (int k = (int)ceil(i == a->low_ranges ? a->edge[i] * a->rate / FOLD / DEEP / (a->rate / PIECE) : a->edge[i]); k < a->edge[i + 1] && k <= PIECE / 2; k++)
                high[side][i] = fmax(high[side][i], a->wide[side][k]);
    for (int i = 0; i < RANGES; i++) {
        double sum = 0;
        for (int k = a->from[i]; k < a->to[i]; k++)
            sum += a->both[k] * a->bank[i][k];
        a->range[i] = sqrt(sum) * 2 / a->window_sum;
    }
    hiss(a);
    const double strike = drums(a), all = rise(a);
    beat(a, all, strike + .3 * all);
    loudness(a);
    for (int side = 0; side < 2; side++) {
        memmove(a->deep[side], a->deep[side] + HOP / FOLD, sizeof a->deep[side] - HOP / FOLD * sizeof(double));
        for (int i = 0; i < HOP / FOLD; i++) {
            const double *from = sound[side] + PIECE - HOP + (i + 1) * FOLD - TAPS;
            double sum = 0;
            for (int k = 0; k < TAPS; k++)
                sum += from[k] * a->taps[k];
            a->deep[side][DEEP - HOP / FOLD + i] = sum;
        }
        const int more = HOP / FOLD / DEEPER;
        memmove(a->deeper[side], a->deeper[side] + more, sizeof a->deeper[side] - more * sizeof(double));
        for (int i = 0; i < more; i++) {
            const double *from = a->deep[side] + DEEP - HOP / FOLD + (i + 1) * DEEPER - DEEPER_TAPS;
            double sum = 0;
            for (int k = 0; k < DEEPER_TAPS; k++)
                sum += from[k] * a->deeper_taps[k];
            a->deeper[side][PIECE / 4 - more + i] = sum;
        }
    }
    if (a->pieces % 6 == 0)
        notes(a);
}

/* ---- what is said ---- */

static void form(struct v4a *a, double passed)
{
    const int thick = (int)lrint(.03 * a->rate / V4E_WAVE);
    double all[2 * V4E_WAVE], mean = 0, most = 0, best = -INFINITY, start = 0;
    for (int i = 0; i < 2 * V4E_WAVE; i++) {
        all[i] = 0;
        for (int k = 0; k < thick; k++) {
            const int at = a->end - (2 * V4E_WAVE - i) * thick + k;
            all[i] += (a->sound[0][at] + a->sound[1][at]) / thick;
        }
        mean += all[i] / (2 * V4E_WAVE);
    }
    for (int i = 0; i < 2 * V4E_WAVE; i++)
        most = fmax(most, fabs(all[i] -= mean));
    for (int i = 0; i < V4E_WAVE - 1; i++) {  /* from the rising zero after which it looks most like the last one, so that it stands still */
        if (!(all[i] < 0 && all[i + 1] >= 0))
            continue;
        double like = 0;
        for (int k = 0; k < V4E_WAVE; k++)
            like += all[i + k] * a->wave[k];
        if (like > best) {
            best = like;
            start = i + all[i] / (all[i] - all[i + 1]);
        }
    }
    a->loud = fmax(fmax(a->loud * falls(passed, 2), most), 1e-3);
    for (int i = 0; i < V4E_WAVE; i++) {
        const int whole = (int)(start + i);
        const double u = start + i - whole;
        a->wave[i] = (all[whole] * (1 - u) + all[whole + 1] * u) / a->loud;
    }
}

static void color(struct v4a *a, double passed)
{
    double sum = 0, places = 0, weights = 0, even = 0, blend = 1 - falls(passed, .06);
    for (int i = 0; i < RANGES; i++) {
        sum += a->range[i];
        places += a->range[i] * a->place[i];
    }
    for (int i = 0; i < FLATS; i++) {
        double mean = 0, logs = 0;
        const int size = a->flat[i + 1] - a->flat[i];
        for (int k = a->flat[i]; k < a->flat[i + 1]; k++) {
            mean += (a->both[k] + 1e-12) / size;
            logs += log(a->both[k] + 1e-12) / size;
        }
        if (size > 0) {
            weights += sqrt(mean);
            even += sqrt(mean) * exp(logs) / mean;
        }
    }
    const int any = sum > 1e-3 && weights > 0;
    a->bright += ((any ? places / sum : 0) - a->bright) * blend;
    a->rough += ((any ? clamp(even / weights / .56, 0, 1) : 0) - a->rough) * blend;  /* noise has .56 */
}

static void say(struct v4a *a, double passed, double high[2][V4E_RANGES], struct v4e_music *m)
{
    memset(m, 0, sizeof *m);
    m->kick = a->struck[0], m->snare = a->struck[1], m->hat = a->struck[2];
    m->kicks = a->count[0], m->snares = a->count[1], m->hats = a->count[2];
    double now[SIZES];
    for (int i = 0; i < SIZES; i++) {
        a->most[i] = fmax(QUIET, a->most[i] * falls(passed, 1));
        for (int k = 0; k < 10; k++)
            a->most[i] = fmax(a->most[i], a->best[k][i]);
        now[i] = clamp(sqrt(a->fast[i] / a->most[i]), 0, 1);
    }
    m->level = now[0], m->bass = now[1], m->middle = now[2], m->treble = now[3];
    a->top = fmax(fmax(QUIET, a->steady), a->top * pow(10, -.01 * passed));
    m->energy = clamp(1 + .5 * log10(a->steady / a->top + 1e-12), 0, 1);
    m->drop = a->drop;
    m->sure = a->sure;
    if (a->found && a->lag > 0) {
        int first = 0;
        for (int i = 1; i < 4; i++)
            first = a->accent[i] > a->accent[first] ? i : first;
        m->tempo = 30 / (a->lag * a->step);
        const double beats = a->beats + a->fresh / (a->rate * 2 * a->lag * a->step);  /* the samples that wait for the next piece have passed too */
        m->beat = wrap(beats);
        m->bar = wrap((beats - first) / 4);
    }
    color(a, passed);
    m->bright = a->bright, m->rough = a->rough;

    const int count = (int)fmin(KEPT, passed / a->step * HOP + .5);
    double pan[3] = {0}, blend = 1 - falls(passed, .06);
    for (int i = a->end - count; i < a->end; i++) {
        pan[0] += a->sound[0][i] * a->sound[0][i] / count;
        pan[1] += a->sound[1][i] * a->sound[1][i] / count;
        pan[2] += a->sound[0][i] * a->sound[1][i] / count;
    }
    for (int i = 0; i < 3; i++)
        a->pan[i] += (pan[i] - a->pan[i]) * blend;
    const double one = a->pan[0], two = a->pan[1];
    if (one + two > .01 * QUIET) {
        m->side = clamp(atan2(sqrt(two), sqrt(one)) * 4 / PI - 1, -1, 1);
        if (fmin(one, two) > 1e-3 * fmax(one, two))
            m->wide = sqrt(clamp(1 - a->pan[2] / sqrt(one * two), 0, 1));
    }
    for (int side = 0; side < 2; side++)
        for (int i = 0; i < V4E_RANGES; i++) {
            const double power = i < a->low_ranges ? a->deepest[side][i] : high[side][i];
            a->level[side][i] = fmax(clamp((10 * log10(power + 1e-20) + a->tilt[i] + 68) / 68, 0, 1), a->level[side][i] * falls(passed, .12));
            (side ? m->right : m->left)[i] = a->level[side][i];
        }
    for (int i = 0; i < V4E_NOTES; i++)
        m->chroma[i] = clamp(a->chroma[i] / a->strongest, 0, 1);
    for (int i = 0; i < V4E_KEYS; i++) {
        m->key[i] = clamp(a->key[i].strong, 0, 1);
        m->presses[i] = a->key[i].presses;
    }
    form(a, passed);
    for (int i = 0; i < V4E_WAVE; i++)
        m->wave[i] = clamp(a->wave[i], -1, 1);
}

/* The next samples, `count` for each channel, channel by channel. *music is written when they complete a piece, else it stays: returns whether it was. */
V4E_API int v4a_hear(struct v4a *a, const float *samples, size_t count, struct v4e_music *music)
{
    if (!a || !samples || !music)
        return 0;
    double high[2][V4E_RANGES] = {{0}};
    int pieces = 0;
    for (size_t i = 0; i < count; i++) {
        double both[2] = {0, 0};
        for (int channel = 0; channel < a->channels; channel++, samples++) {
            const double value = isfinite(*samples) ? clamp(*samples, -4, 4) : 0;
            both[0] += value * a->share[channel][0];
            both[1] += value * a->share[channel][1];
        }
        if (a->raws) {
            for (int side = 0; side < 2; side++)  /* a ring, there twice, so that all of it lies in one piece from anywhere */
                a->raw[side][a->due] = a->raw[side][a->due + a->raws] = both[side];
            a->due = (a->due + 1) % a->raws;
            if (a->due % a->many)
                continue;
            both[0] = both[1] = 0;
            for (int k = 0; k < a->raws; k++) {
                both[0] += a->raw[0][a->due + k] * a->thin[k];
                both[1] += a->raw[1][a->due + k] * a->thin[k];
            }
        }
        if (a->end == 2 * KEPT) {
            for (int side = 0; side < 2; side++)
                memcpy(a->sound[side], a->sound[side] + KEPT, KEPT * sizeof(double));
            a->end = KEPT;
        }
        a->sound[0][a->end + a->fresh] = both[0];
        a->sound[1][a->end + a->fresh] = both[1];
        if (++a->fresh == HOP) {
            a->fresh = 0;
            a->end += HOP;
            piece(a, high);
            pieces++;
        }
    }
    if (pieces)
        say(a, pieces * a->step, high, music);
    return pieces > 0;
}

/* In LKFS, over about the last half second. */
V4E_API double v4a_loudness(const struct v4a *a) { return a ? 10 * log10(a->power + 1e-12) - .691 : -120; }

/* The strongest sound in each of 110 ranges from 30 Hz to 20 kHz, evenly spaced by pitch, over the last 170 ms for low notes, 85 for middle and
 * 21 for high ones; and the strongest note of all with its frequency, 0 if there is none. */
V4E_API void v4a_levels(struct v4a *a, double *peaks, double *note)
{
    static const double PARTS[4] = {0, 180, 1200, 22000};
    double size[PIECE + 1], top = 0;
    memset(peaks, 0, LEVELS * sizeof *peaks);
    note[0] = note[1] = 0;
    for (int part = 0; part < 3; part++) {
        const int n = part < 2 ? PIECE : 2 * PIECE, sounds = part == 0 ? PIECE / 4 : part == 1 ? PIECE / 2 : PIECE;
        const double wide = a->rate / n / (part == 0 ? FOLD * DEEPER : part == 1 ? FOLD : 1);
        for (int i = 0; i < n; i++) {  /* zeros after the sound, so that the frequencies lie closer */
            double both[2] = {0, 0};
            for (int side = 0; side < 2 && i < sounds; side++)
                both[side] = a->hann[part][i] * (part == 0 ? a->deeper[side][i] : part == 1 ? a->deep[side][DEEP - sounds + i] : a->sound[side][a->end - sounds + i]);
            a->re[i] = both[0];
            a->im[i] = both[1];
        }
        const double from = fmax(30, PARTS[part]), to = fmin(PARTS[part + 1], a->border[LEVELS]);
        const int count = (int)fmin(n / 2 + 1, to * 1.05 / wide + 3);
        powers(a, n, count);
        for (int k = 0; k < count; k++)
            size[k] = sqrt((a->wide[0][k] + a->wide[1][k]) / (a->channels > 2 ? a->channels : 2)) * 2 / a->hann_sum[part];
        for (int i = 0; i < LEVELS; i++)
            if (a->center[i] >= PARTS[part] && a->center[i] < PARTS[part + 1]) {
                const double at = fmin(a->center[i] / wide, count - 2);
                peaks[i] = size[(int)at] * (1 - at + (int)at) + size[(int)at + 1] * (at - (int)at);  /* no matter what the part below had there */
            }
        int most = -1;
        for (int k = (int)ceil(from / wide), i = 0; k * wide < to && k < count; k++) {
            while (a->border[i + 1] < k * wide)
                i++;
            peaks[i] = fmax(peaks[i], size[k]);
            most = most < 0 || size[k] > size[most] ? k : most;
        }
        if (most > 0 && most < count - 1 && size[most] > top) {
            const double l = log(size[most - 1] + 1e-14), m = log(size[most] + 1e-14), r = log(size[most + 1] + 1e-14);
            top = note[0] = size[most];
            note[1] = (most + clamp(.5 * (l - r) / (l - 2 * m + r + 1e-14), -.5, .5)) * wide;
        }
    }
}
