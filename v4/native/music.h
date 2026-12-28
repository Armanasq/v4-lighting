/*
 * Pictures of music: the patterns that show struct v4e_music. A part of engine.c, which includes this twice: first for what
 * they remember, then for the patterns, once everything they use is there.
 *
 * What moves here is worked out in steps of its own, so that it is the same whatever the frame rate, and it keeps to real seconds.
 * Lights know only their place. A pattern is drawn on a `view`, which measures from the middle of its stage, in keys, and `one` is the
 * size of a thing that is one key wide on a keyboard: on a stage as large as the desk all is larger.
 */
#ifndef MUSICAL_PATTERNS

enum { HITS = 64, PAST = 512, SIDES = 5, NOTES = V4E_NOTES, LEVEL = NOTES, KICK, SNARE, HAT, RANGE, PARTS = RANGE + SIDES,
       GRAINS = 56, JET = 30, FAR = 128, SHEET = 64, BAR_LINES = 16, MIDDLE_C = 24 };  /* MIDDLE_C: in v4e_music.key */
#define PAST_RATE 32.0   /* moments kept per second */
#define FAR_RATE 2.0     /* and for the landscape */
#define JET_STEP .032     /* seconds from one drop of a fountain to the next */
#define MUSIC_TICK (1 / 120.)

struct hit { double clock, strength; uint64_t id; int kind; };  /* kind: KICK, SNARE or HAT */
struct grain { double x, up, vx, vup, rest; };
/* A dancer, seen from the front: where the parts are when a beat comes, in keys. x of `l...` and `r...` counts away from the body, y down. */
enum { CREW = 8, POSE = 14, L_HAND = 0, R_HAND, L_ELBOW, R_ELBOW, L_SHOULDER, R_SHOULDER, L_HIP, R_HIP, L_KNEE, R_KNEE, L_FOOT, R_FOOT, HEAD, NECK, JOINTS };
struct pose { double hip, crouch, lean, tilt, l_x, l_y, r_x, r_y, l_foot, r_foot, l_lift, r_lift, air, turn; };  /* air: a jump on the way there; turn: so many turns on the way */
struct crew {
    double beat, awake, size, part[4];  /* their own count of the beats, which never jumps; how large they move; the parts of the band, which rise softly */
    int slow, going;
    int64_t at;                         /* the beat up to which they know their poses */
    struct { int move, form; } phrase[4];
    struct pose was[CREW], from[CREW], to[CREW];
    double joint[CREW][JOINTS][2], trail[CREW][JOINTS][2], turned[CREW], steps, kicked;  /* trail: where the joints were a moment ago. steps: beats to go, when only drums are heard */
};
struct keys {  /* what was played on the keys of a piano, for both patterns that show them */
    double glow[V4E_KEYS], hit[V4E_KEYS];    /* how bright each key is, and 1 as it is pressed, then less */
    uint32_t counted[V4E_KEYS];
    struct { double from, light; int key; } note[SHEET];  /* light: bright while it sounds */
    uint64_t notes, bars, last[V4E_KEYS];    /* last: the number of each key's last note */
    double bar[BAR_LINES], beat;                  /* when the last bars began */
    int listening;
};
struct played {
    struct v4e_music now;               /* what this frame hears */
    uint32_t counted[3];
    int listening;
    double clock, ticked, written, far_written;
    double beats, pace;                 /* beats so far, in step with the music; how fast they go now, a second */
    double level, loud, energy, calm, tense;  /* loud: the level without its jumps. calm: 1 in silence. tense: rises while a song builds up without a kick */
    double tone[NOTES], held[NOTES];    /* the notes, eased; and what sounded last, which stays in silence */
    double widest;                      /* how far to one side the sound was lately */
    double broke;                       /* clock of the last drop */
    struct hit hit[HITS], last[3];      /* and the last one of each kind */
    uint64_t hits, taken;               /* so many, and as many of them have moved something */
    int64_t entries, far_entries;
    double heard, was[PARTS];           /* clock of the frame before, and what it heard */
    float past[PAST][PARTS], far[FAR];
    union {
        struct { struct grain grain[GRAINS]; } grains;
        struct { double lean; } boombox;
        struct { double push[SIDES][JET], off[JET]; } fountain;  /* how hard each drop was thrown, and where to */
        struct { double voice, look, nod, awake, sway; } face;
        struct crew dancers;
        struct keys keys;
    } own;
};

static void music_forget(struct played *m)
{
    memset(m, 0, sizeof *m);
    m->calm = 1;
    m->broke = -1e9;
}

#else

/* ---- what happened in the music ---- */

struct seen_at { double x, y, w, h, u, v, one; };  /* from the middle, in keys; the size of the stage; from 0 to 1; see above */
static struct seen_at view(const struct frame *f, const struct spot *k)
{
    const double w = width_of(f->stage) + 1, h = height_of(f->stage) + 1, x = k->x - f->stage->cx, y = k->y - f->stage->cy;
    return (struct seen_at){x, y, w, h, x / w + .5, y / h + .5, fmax(.5, fmin(w / 22, h / 6))};
}
static double nearing(double now, double to, double step, double seconds) { return now + (to - now) * (1 - exp(-step / seconds)); }
static double soft(double distance, double width)  /* like bump(), but nothing at all beyond `width`, and quick */
{
    const double d = distance / width, left = 1 - d * d;
    return left > 0 ? left * left : 0;
}
static struct rgb tint(const struct frame *f, int i) { const int n = (int)f->e->look.count; return f->e->color[(i % n + n) % n]; }
static struct rgb add(struct rgb a, struct rgb b, double k) { return (struct rgb){fmin(1, a.r + b.r * k), fmin(1, a.g + b.g * k), fmin(1, a.b + b.b * k)}; }
static double segment(double x, double y, double ax, double ay, double bx, double by)  /* how far a point is from a line, squared */
{
    const double dx = bx - ax, dy = by - ay, u = clamp(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy + 1e-9), 0, 1), h = x - ax - u * dx, v = y - ay - u * dy;
    return h * h + v * v;
}
static const struct hit *last_hit(const struct played *m, int kind) { return &m->last[kind - KICK]; }  /* its strength is 0 if there was none */
static double struck(const struct played *m, int kind, double fall)  /* 1 at a hit, then less */
{
    const struct hit *h = last_hit(m, kind);
    return h->strength > 0 ? h->strength * exp(-(m->clock - h->clock) / fall) : 0;
}
static double part_now(const struct played *m, int part)
{
    const struct v4e_music *n = &m->now;
    if (part < NOTES)
        return m->tone[part];
    if (part >= RANGE) {
        double most = 0;
        for (int i = (part - RANGE) * V4E_RANGES / SIDES; i < (part - RANGE + 1) * V4E_RANGES / SIDES; i++)
            most = fmax(most, fmax(n->left[i], n->right[i]));
        return clamp(most * 2 - 1, 0, 1);  /* the upper 34 decibels */
    }
    return (const double[]){m->loud, n->kick, n->snare, n->hat}[part - NOTES];
}
static const struct hit *next_hit(const struct played *m, double step)  /* that has moved nothing yet. It does so in the step it falls into, not in the first one of a slow frame */
{
    const struct hit *h = &m->hit[m->taken % HITS];
    return m->taken < m->hits && h->clock < m->ticked + 2 * step ? h : NULL;
}
static double past(const struct played *m, int part, double ago)
{
    const double back = (clamp(ago, 0, PAST / PAST_RATE - .2) - (m->clock - m->written)) * PAST_RATE;
    if (back <= 0)
        return part_now(m, part);
    const int64_t n = m->entries - 1 - (int64_t)floor(back);
    return n < 1 ? 0 : m->past[n % PAST][part] * (1 - wrap(back)) + m->past[(n - 1) % PAST][part] * wrap(back);
}

static void listen(struct v4e *e, double step)
{
    struct played *m = &e->played;
    const struct v4e_music *n = &m->now;
    const double least = .75 * (1 - e->look.value[V4E_SENSITIVITY]);
    const uint32_t count[3] = {n->kicks, n->snares, n->hats};
    const double strong[3] = {n->kick, n->snare, n->hat};
    for (int i = 0; i < 3; i++) {
        if (m->listening && count[i] != m->counted[i] && strong[i] >= least) {
            m->last[i] = m->hit[m->hits % HITS] = (struct hit){m->clock, strong[i], hash(m->hits, count[i], (uint64_t)e->look.value[V4E_SEED]), KICK + i};
            m->hits++;
        }
        m->counted[i] = count[i];
    }
    m->listening = 1;
    m->level = nearing(m->level, n->level, step, n->level > m->level ? .02 : .15);
    m->loud = nearing(m->loud, n->level, step, n->level > m->loud ? .09 : .5);
    m->energy = nearing(m->energy, n->energy, step, .3);
    m->calm = nearing(m->calm, n->level < .03, step, n->level < .03 ? 1.2 : .25);
    m->widest = fmax(fabs(n->side), fmax(.05, m->widest * exp(-step / 8)));
    if (n->drop > .8 && m->clock - m->broke > 3)
        m->broke = m->clock;
    const double gone = m->clock - m->last[0].clock, other = m->clock - fmax(m->last[1].clock, m->last[2].clock);
    const int builds = m->last[0].strength > 0 && gone > 1.2 && gone < 40 && other < .9;  /* without its kick the song goes on */
    m->tense = builds ? fmin(1, m->tense + step / 4) : m->tense * exp(-step / .15);
    double loudest = 0;
    for (int i = 0; i < NOTES; i++) {
        const double to = n->level < .03 ? 0 : n->chroma[i];
        m->tone[i] = nearing(m->tone[i], to, step, to > m->tone[i] ? .03 : .12);
        loudest = fmax(loudest, m->tone[i]);
    }
    for (int i = 0; i < NOTES && loudest > .15 && m->calm < .5; i++)
        m->held[i] = nearing(m->held[i], pow(m->tone[i] / loudest, 3), step, .15);
    m->pace = nearing(m->pace, n->tempo > 0 && n->sure > .3 ? n->tempo / 60 : .5, step, .5);
    m->beats += step * m->pace;
    if (n->tempo > 0 && n->sure > .3) {
        const double off = 4 * (wrap(n->bar - m->beats / 4 + .5) - .5);  /* in beats */
        m->beats += fabs(off) > .4 ? off : off * (1 - exp(-step / .08));
    }
    if (m->clock - m->written > PAST / PAST_RATE)
        m->written = m->clock - PAST / PAST_RATE;
    double now[PARTS];
    for (int i = 0; i < PARTS; i++)
        now[i] = part_now(m, i);
    for (; m->written + 1 / PAST_RATE <= m->clock; m->written += 1 / PAST_RATE, m->entries++)
        for (int i = 0; i < PARTS; i++)  /* a moment between two frames lies between what they heard */
            m->past[m->entries % PAST][i] = (float)(now[i] + (m->was[i] - now[i]) * clamp((m->clock - m->written - 1 / PAST_RATE) / fmax(1e-9, m->clock - m->heard), 0, 1));
    memcpy(m->was, now, sizeof now);
    m->heard = m->clock;
    if (m->clock - m->far_written > FAR / FAR_RATE)
        m->far_written = m->clock - FAR / FAR_RATE;
    for (; m->far_written + 1 / FAR_RATE <= m->clock; m->far_written += 1 / FAR_RATE, m->far_entries++)
        m->far[m->far_entries % FAR] = (float)clamp(.75 * m->energy + .35 * m->level * m->level, 0, 1);
}

/* A mouse or a few keys have no room for a picture, and what passes over them would only flicker. They glow with the song. */
static int small(const struct frame *f) { return width_of(f->stage) < 5 && height_of(f->stage) < 8; }
/* All that a hit does to a single row of lights it does to much of it at once, so less of it. */
static double hit_on(const struct frame *f, int kind, double fall) { return struck(&f->e->played, kind, fall) * (height_of(f->stage) < .5 ? .4 : 1); }
static struct rgb glow_along(const struct frame *f, struct rgb c)
{
    const struct played *m = &f->e->played;
    return over(f, c, .35 + .4 * m->loud + .05 * struck(m, KICK, .3));
}

/* ---- the patterns ---- */

/* Grains on a loudspeaker that lies on its back, seen from the side. They fly, fall and bounce as things do. */
static void throw_grains(struct played *m, double step, double softness)
{
    struct grain *g = m->own.grains.grain;
    for (int i = 0; i < GRAINS && !(g[i].rest > 0); i++)
        g[i] = (struct grain){(i + .5) / GRAINS, 0, 0, 0, 1};
    for (const struct hit *h; (h = next_hit(m, step)); m->taken++) {
        for (int i = 0; i < GRAINS; i++) {
            const double luck = chance(h->id, (uint64_t)i, 230), side = chance(h->id, (uint64_t)i, 231) - .5;
            const double far = h->kind == KICK ? fabs(g[i].x - .5) : h->kind == SNARE ? fabs(g[i].x - (chance(h->id, 9, 232) < .5 ? .2 : .8)) : 0;
            const double push = h->kind == KICK ? 6.6 * exp(-far * far * 4) * (.35 + .65 * luck) : h->kind == SNARE ? 5 * exp(-far * far * 40) * (.5 + .5 * luck) : luck > .9 ? 3 : 0;
            if (push * h->strength < .4 || g[i].up > .35)
                continue;
            g[i].vup = push * h->strength;
            g[i].vx = side * .5 + (g[i].x - .5) * .5;
        }
    }
    for (int i = 0; i < GRAINS; i++) {
        g[i].vup -= 17 * step;
        g[i].up += g[i].vup * step;
        g[i].x += g[i].vx * step;
        if (g[i].x < 0 || g[i].x > 1) {
            g[i].x = clamp(g[i].x, 0, 1);
            g[i].vx = -g[i].vx;
        }
        if (g[i].up <= 0) {
            g[i].up = 0;
            g[i].vup = g[i].vup < -.9 ? -g[i].vup * (.25 + .4 * softness) : 0;
            g[i].vx *= g[i].vup > 0 ? .6 : exp(-step / .1);
            g[i].x += ((i + .5) / GRAINS - g[i].x) * (1 - exp(-step / .5));  /* the cone is a funnel */
        }
    }
}
static struct rgb grains(const struct frame *f, const struct spot *k)
{
    const struct played *m = &f->e->played;
    const struct seen_at a = view(f, k);
    const double up = 1 - a.v, floor_ = .5 / a.h;
    const int row = height_of(f->stage) < .5;  /* seen from above: what flies has another color */
    struct light sum = {0};
    if (small(f))
        return glow_along(f, ramp(f, .5));
    for (int i = 0; i < GRAINS; i++) {
        const struct grain *g = &m->own.grains.grain[i];
        const double x = (g->x - a.u) * a.w / a.one;
        if (fabs(x) > 1.25)
            continue;
        const double y = row ? 0 : (g->up * (1 - floor_) + floor_ - up) * a.h / a.one, near = soft(x, 1.25) * soft(y, 1.25);
        if (near > 0)
            shine(&sum, ramp(f, .15 + g->up * (row ? .4 : .85)), near * (row ? .15 + .07 * fmin(1, g->up * 5) : g->up > .02 ? .9 : .16 + .1 * wave01(m->clock / 5 + i * .37)));
    }
    const double air = .3 * m->loud * exp(-(up * a.h / a.one) / (.8 + 3 * m->loud));  /* above a loud one it glows */
    const double cone = air + .5 * hit_on(f, KICK, .1) * soft(up * a.h / a.one - .5, 1.2) * soft((a.u - .5) * 2, 1.1);
    return add(lit(f, sum), tint(f, 0), cone);
}

/* Fountains. A drop flies for a while, so what is high in the air left the jet when the note was struck. */
static struct rgb fountain(const struct frame *f, const struct spot *k)
{
    const struct played *m = &f->e->played;
    const struct seen_at a = view(f, k);
    const double up = (1 - a.v) * a.h / a.one, high = a.h / a.one, x = a.x / a.one, wide = a.w / a.one, fast = sqrt(2 * 22 * 1.05 * high);
    if (small(f))
        return glow_along(f, tint(f, 1));
    const double sway = sin(PI * m->beats / 4) * (.25 + .75 * m->energy);
    struct light sum = {0};
    for (int jet = 0; jet < SIDES; jet++) {
        const double from = ((jet + .5) / SIDES - .5) * wide, turn = (jet % 2 ? 1 : -1) * sway * 3.2;
        if (fabs(x - from) > 7)
            continue;
        const struct rgb c = tint(f, jet);
        for (int n = 1; n < JET; n++) {
            const double age = n * JET_STEP, push = m->own.fountain.push[jet][n];
            const double v0 = push * fast, y = v0 * age - 11 * age * age;
            if (y < 0)
                break;
            if (fabs(up - .5 - y) > 1.3)
                continue;
            const double side = (turn * (.6 + push) + m->own.fountain.off[n]) * age;
            const double near = soft(x - from - side, 1.3) * soft(up - .5 - y, 1.3);
            if (near > 0)
                shine(&sum, v0 > 22 * age ? c : blend(c, last_color(f), .5), .55 * near * (1 - .5 * age));
        }
    }
    const double pool = soft(up - .3, 1.3) * (.3 + .3 * m->level + .25 * noise(x / 2 + m->clock, 1, m->clock * 2, f->seed));
    return add(lit(f, sum), tint(f, 0), pool);
}

/* A drum kit on the desk: snare left, kick in the middle, cymbal right. Each is there all the time, and answers when it is hit. */
static struct rgb drums(const struct frame *f, const struct spot *k)
{
    const struct played *m = &f->e->played;
    const struct seen_at a = view(f, k);
    const double x = a.x / a.one * 22 / fmax(22, a.w / a.one), y = a.y / a.one, rest = .3 + .1 * m->loud + .06 * m->calm * sin(2 * PI * m->clock / 6);
    const double kick = hit_on(f, KICK, .28), snare = hit_on(f, SNARE, .16), hat = .8 * hit_on(f, HAT, .13);
    if (small(f))
        return glow_along(f, tint(f, 0));
    const struct hit *last = last_hit(m, KICK);
    const double r = hypot(x, (y - .3) * 1.25), age = m->clock - last->clock;
    struct light sum = {0};
    shine(&sum, tint(f, 0), fmax(rest * soft(r - 2.7, 1.2), kick * soft(fmax(0, r - 2.5 * (.5 + .5 * kick)), 1.2)));  /* the skin and its rim */
    shine(&sum, tint(f, 4), .14 * kick * exp(-age / .18) * soft(r - 3.2 - 26 * age, 1.3));  /* the push of air */
    const double sx = fabs(x + 7.8), sy = fabs(y - .2), wires = .8 + .2 * (chance(k->id, last_hit(m, SNARE)->id, 240) > .4);
    shine(&sum, tint(f, 1), (sx < 3.5 && sy < 2.7) * fmax(rest * (sy > 1), snare * wires));
    const double cx = x - 7.8, cy = (y + 1 - .16 * cx * sin(m->clock * 30) * hat) * 1.7, c = hypot(cx * .85, cy);
    shine(&sum, tint(f, 2), fmax(rest * soft(c - 2, 1.4), hat * soft(c, 3.1)));
    shine(&sum, tint(f, 3), .9 * clamp(m->now.middle - .6 * m->now.snare, 0, 1) * soft(y + 2.6, 1.1) * soft(x, 5.6));
    return lit(f, sum);
}

/* A roll of paper for a piano: high notes at the back, and what was played moves away to the left. */
static struct rgb piano_roll(const struct frame *f, const struct spot *k)
{
    const struct played *m = &f->e->played;
    const struct seen_at a = view(f, k);
    const double ago = (1 - a.u) * f->seconds, place = (1 - a.v) * NOTES - .5;
    double level = 0;
    int note = 0;
    if (small(f)) {
        for (int i = 1; i < NOTES; i++)
            note = m->held[i] > m->held[note] ? i : note;
        return glow_along(f, loop(f, (double)note / NOTES));
    }
    for (int i = 0; i < NOTES; i++) {
        const double near = soft(place - i, fmax(1.05, 1.1 * NOTES / a.h)), here = near > 0 ? pow(past(m, i, ago), 2.5) * near : 0;
        if (here > level)
            level = here, note = i;
    }
    level *= .5 + .5 * past(m, LEVEL, ago);
    const double head = soft((1 - a.u) * a.w / a.one, 1.6), kick = past(m, KICK, ago);
    const struct rgb c = over(f, loop(f, (double)note / NOTES), clamp(1.3 * level * (.75 + .25 * head) + .05 + .16 * m->calm * wave01(m->clock / 7 + a.u), 0, 1));
    return add(add(c, (struct rgb){1, 1, 1}, .45 * head * level), loop(f, 0), .3 * kick * soft(a.v - 1, .22));
}

static void press(struct played *m, double step, double least)
{
    struct keys *k = &m->own.keys;
    for (int i = 0; i < V4E_KEYS; i++) {
        const double strong = m->now.level < .03 ? 0 : m->now.key[i], to = strong > 0 ? .5 + .5 * strong : 0;
        k->glow[i] = nearing(k->glow[i], to, step, to > k->glow[i] ? .03 : .22);
        k->hit[i] *= exp(-step / .14);
        if (k->listening && m->now.presses[i] != k->counted[i] && strong > least) {
            k->hit[i] = 1;
            k->last[i] = k->notes;
            k->note[k->notes % SHEET].from = m->clock;
            k->note[k->notes % SHEET].light = 0;
            k->note[k->notes++ % SHEET].key = i;
        }
        k->counted[i] = m->now.presses[i];
    }
    for (uint64_t n = k->notes > SHEET ? k->notes - SHEET : 0; n < k->notes; n++) {
        const int key = k->note[n % SHEET].key;
        const double to = fmax(.12 + .38 * exp(-(m->clock - k->note[n % SHEET].from) / 1.8), k->last[key] == n ? k->glow[key] : 0);
        k->note[n % SHEET].light = nearing(k->note[n % SHEET].light, to, step, .06);
    }
    k->listening = 1;
    const double beat = floor(m->beats / 4);
    if (beat != k->beat && m->now.sure > .3 && m->now.level >= .03 && (!k->bars || m->clock - k->bar[(k->bars - 1) % BAR_LINES] > .8))
        k->bar[k->bars++ % BAR_LINES] = m->clock;
    k->beat = beat;
}

static const int WHITE[12] = {0, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5, 6};  /* which white key of the octave it is, or which one is before a black key */

/* The keys of a piano, seen from above: white ones, and shorter black ones on them at the back. On a wide keyboard they go from C3 to E5. */
static struct rgb piano(const struct frame *f, const struct spot *k)
{
    static const int KEY_OF[7] = {0, 2, 4, 5, 7, 9, 11};
    const struct played *p = &f->e->played;
    const struct keys *m = &p->own.keys;
    const struct seen_at a = view(f, k);
    if (small(f)) {
        int best = MIDDLE_C;
        for (int i = 0; i < V4E_KEYS; i++)
            best = m->glow[i] > m->glow[best] ? i : best;
        return glow_along(f, blend(tint(f, 0), tint(f, 1 + (best >= MIDDLE_C) + (best >= MIDDLE_C + 12)), clamp(1.5 * m->glow[best], 0, 1)));
    }
    /* a white key is so wide that a light fits between two black ones */
    const int whites = (int)clamp(floor(a.w / 1.35), 8, 36), first = whites > 21 ? 0 : whites < 12 ? MIDDLE_C : 12;
    const int count = (whites - 1) / 7 * 12 + KEY_OF[(whites - 1) % 7] + 1;
    int key;
    if (height_of(f->stage) < .5)  /* a single row of lights has them all side by side */
        key = (int)clamp(floor(a.u * count), 0, count - 1);
    else {
        const double place = clamp(a.u * whites, 0, whites - 1e-6), edge = floor(place + .5);
        const int before = (int)edge - 1, black = a.v < .5 && before >= 0 && before < whites - 1 && before % 7 != 2 && before % 7 != 6  /* none after E and B */
                                                  && fabs(place - edge) * a.w / whites <= .5;
        const int white = black ? before : (int)place;
        key = white / 7 * 12 + KEY_OF[white % 7] + black;
    }
    double glow = 0;
    for (int i = 0; i < V4E_KEYS; i++) {
        int shown = i - first;  /* what is too low or too high for these keys is played in the nearest octave they have */
        while (shown < 0)
            shown += 12;
        while (shown >= count)
            shown -= 12;
        if (shown == key)
            glow = fmax(glow, m->glow[i]);
    }
    const int black = (0x54A >> key % 12) & 1, octave = (key + first) / 12;
    const struct rgb rest = dim(tint(f, 0), black ? 0 : .7 - .15 * p->calm * (1 + .4 * sin(2 * PI * p->clock / 6 - 5 * a.u)));
    return over(f, blend(rest, tint(f, 1 + (octave + 2) % 3), clamp(1.5 * glow, 0, 1)), 1);
}

static double step_of(int key)  /* above the lowest line, G2 or E4. A sharp stands where its white key does */
{
    int at = 7 * (key / 12) + WHITE[key % 12] - (key < MIDDLE_C ? 4 : 16);
    while (at > 9)  /* as "8va" does: an octave lower than it sounds */
        at -= 7;
    while (at < -1)
        at += 7;
    return at;
}

/* Sheet music: five lines, and notes at their height on them, which come in on the right. A note between two lines lights both.
 * From middle C on they are read as with the treble clef, whose lines are E G B D F, and lower ones, in another color, as with the bass clef: G B D F A.
 * While a note sounds, all of its line glows. */
static struct rgb sheet(const struct frame *f, const struct spot *k)
{
    const struct played *p = &f->e->played;
    const struct keys *m = &p->own.keys;
    const struct seen_at a = view(f, k);
    if (small(f)) {
        const int key = m->notes ? m->note[(m->notes - 1) % SHEET].key : MIDDLE_C;
        return glow_along(f, tint(f, key < MIDDLE_C));
    }
    const int row = height_of(f->stage) < .5;
    const double up = row ? 0 : (.44 - a.v) / .16 * 2 + 4;  /* 0: the lowest line, 8: the highest. On a keyboard they are the five upper rows */
    const double pace = a.w / f->seconds, back = (1 - a.u) * a.w;                      /* keys a second; keys behind the edge where they come in */
    const double near = fabs(up - 2 * clamp(floor(up / 2 + .5), 0, 4)) / 2;
    double lines = (.06 + .12 * p->loud + p->calm * (.13 + .04 * sin(2 * PI * p->clock / 6 + 6 * a.u))) * (row ? 1 : soft(near, .7));
    for (uint64_t n = m->bars > BAR_LINES ? m->bars - BAR_LINES : 0; n < m->bars; n++)
        lines = fmax(lines, .32 * soft((p->clock - m->bar[n % BAR_LINES]) * pace - back, a.one) * (up > -1 && up < 9));
    struct rgb c = dim(last_color(f), lines);
    for (int i = 0; i < V4E_KEYS; i++)
        if (m->glow[i] > .01)
            c = blend(c, tint(f, i < MIDDLE_C), (.12 + .3 * m->hit[i]) * m->glow[i] * (row ? 1 : soft((up - step_of(i)) / 2, 1)));
    for (uint64_t n = m->notes > SHEET ? m->notes - SHEET : 0; n < m->notes; n++) {
        const double from = (p->clock - m->note[n % SHEET].from) * pace - back;
        if (fabs(from) > 3 * a.one)
            continue;
        const int key = m->note[n % SHEET].key, bass = key < MIDDLE_C, sharp = (0x54A >> key % 12) & 1;
        const double high = (row ? 1 : soft((up - step_of(key)) / 2, 1)) * m->note[n % SHEET].light * (1 - .9 * p->calm);
        c = blend(c, tint(f, bass), high * soft(from, 1.4 * a.one));
        if (sharp)
            c = blend(c, tint(f, 2), high * soft(from + 1.8 * a.one, .9 * a.one));
    }
    return over(f, c, 1);
}

/* A land whose hills are the loudness of the song so far. It is night while the song is quiet, and day while it is loud.
 * The ridge glows where something plays now, low notes on the left and high ones on the right. */
static struct rgb land(const struct frame *f, const struct spot *k)
{
    const struct played *m = &f->e->played;
    const struct seen_at a = view(f, k);
    const double up = (1 - a.v) * 6, day = smooth((m->energy - .25) / .5), kick = hit_on(f, KICK, .2);
    const double n = clamp((1 - a.u) * 40 - (m->clock - m->far_written) * FAR_RATE, 0, FAR - 2);
    const int64_t at = m->far_entries - 1 - (int64_t)n;  /* before the song began the land goes on as it was then */
    const double loud = m->far_entries > 1 ? m->far[(at > 0 ? at : 0) % FAR] * (1 - wrap(n)) + m->far[(at > 1 ? at - 1 : 0) % FAR] * wrap(n) : m->energy;
    const double hill = .7 + 3.1 * loud + .8 * (noise(a.u * 9 + m->clock / 20 * 9, 0, 0, f->seed) - .4);
    const struct rgb night = tint(f, 0), dawn = tint(f, 1), noon = tint(f, 2), sun = tint(f, 3), ground = tint(f, 4);
    struct rgb sky = blend(blend(night, dawn, clamp(2 * day, 0, 1)), noon, clamp(2 * day - 1, 0, 1) * .8);
    sky = blend(sky, dawn, .5 * soft(up - .5, 3.5) * wave01(day * .5 + .1));
    if (small(f))
        return glow_along(f, blend(sky, sun, .5 * day));
    sky = dim(sky, .6 + .4 * m->loud);
    const double sx = (a.u - .72) * a.w / a.one, sy = up - (.2 + 4.4 * day), r = hypot(sx, sy * 1.1);
    sky = blend(sky, sun, clamp(soft(r, 1.7 + .7 * kick) + .4 * soft(r, 5 + 2 * kick) * (.4 + .6 * kick), 0, 1));
    if (chance(k->id, 1, 260) < .22)
        sky = add(sky, (struct rgb){.8, .85, 1}, pow(1 - day, 3) * (.25 + .3 * wave01(m->clock / 3 + chance(k->id, 2, 260)) + .3 * struck(m, HAT, .2)));
    const double near = soft(up - hill + .4, 1.1), ridge = near > 0 ? near * part_now(m, RANGE + (int)clamp(a.u * SIDES, 0, SIDES - 1)) : 0;
    return blend(blend(sky, dim(ground, .35 + .5 * day), smooth((hill - up) / .8 + .5)), sun, clamp((height_of(f->stage) < .5 ? .3 : .8) * ridge, 0, 1));
}

/* Two jaws close while a song builds up, and what is between them glows. When the song comes back it bursts. */
static struct rgb jaws(const struct frame *f, const struct spot *k)
{
    const struct played *m = &f->e->played;
    const struct seen_at a = view(f, k);
    if (small(f))
        return glow_along(f, ramp(f, .3 + .7 * smooth(m->tense)));
    const double half = a.w / a.one / 2, x = fabs(a.x / a.one), y = a.y / a.one, since = m->clock - m->broke, kick = struck(m, KICK, .14), burst = since < 3 ? exp(-since / .5) : 0;
    const double tight = smooth(m->tense), shiver = .3 * tight * sin(m->clock * 13 + 2 * y), teeth = 1.1 * (fabs(wrap(y / 2 + .25 * (a.x > 0)) - .5) * 4 - 1);
    const double gap = half * (.8 - .62 * tight + .5 * burst) - 1.6 * kick * (1 - tight) + .06 * half * m->calm * sin(m->clock), wall = smooth(x - gap + teeth + shiver);
    struct light sum = {0};
    shine(&sum, ramp(f, clamp(.5 * tight + .3 * (x - gap) / half, 0, 1)), wall * (.35 + .25 * m->loud + .3 * tight + .15 * kick) * (1 - .7 * burst));
    shine(&sum, ramp(f, .3 + .7 * tight), soft(x, gap) * soft(y, a.h / a.one * (.9 - .45 * tight)) * (.3 + .08 * m->calm * sin(m->clock * .8) + .7 * m->loud * (1 - tight) + .7 * tight));
    if (since < 3)  /* the pieces fly apart, each at its own speed */
        for (int i = 0; i < 14; i++) {
            const double way = 2 * PI * (i + chance((uint64_t)i, whole(m->broke * 10), 270)) / 14, fast = (14 + 16 * chance((uint64_t)i, whole(m->broke * 10), 271)) * (1 - exp(-since / .5));
            shine(&sum, any(f, (uint64_t)i), 1.4 * exp(-since / .7) * soft(hypot(a.x / a.one - fast * cos(way), y - .5 * fast * sin(way)), 1.7));
        }
    return lit(f, sum);
}

/* A portable stereo: a loudspeaker for each side, its cassette between them. */
static struct rgb boombox(const struct frame *f, const struct spot *k)
{
    const struct played *m = &f->e->played;
    const struct seen_at a = view(f, k);
    if (small(f))
        return glow_along(f, tint(f, 0));
    const int right = a.x > 0;
    const double *own = right ? m->now.right : m->now.left;
    const double lean = 1 + (right ? 1 : -1) * .5 * m->own.boombox.lean, x = fabs(a.x / a.one) * 22 / fmax(22, a.w / a.one), y = a.y / a.one;
    const double low = clamp(hit_on(f, KICK, .28) * lean, 0, 1), r = hypot(x - 7.4, y * 1.1), high = clamp(1.2 * own[20] - .7, 0, 1), rest = .48 + .12 * m->loud + .1 * m->calm * sin(2 * PI * m->clock / 6);
    struct light sum = {0};
    shine(&sum, tint(f, 0), soft(r - 2.8 - .4 * low, 1.1) * (rest + .2 * low));                 /* the surround */
    shine(&sum, tint(f, 1), soft(r, 1.3 + 1.2 * low) * (rest + .4 * low));                      /* the cone comes out */
    shine(&sum, tint(f, 2), soft(hypot(x - 3.9, y + 2.2), 1.2) * (rest + .4 * high));           /* the tweeter */
    const double turn = m->beats * PI / 4, ax = fabs(x - 1.7), spoke = .5 + .5 * cos(3 * (atan2(y - .3, x - 1.7) - (right ? -1 : 1) * turn));
    shine(&sum, tint(f, 3), soft(hypot(ax, y - .3), 1.7) * (.2 + (.35 + .45 * m->loud) * spoke) * (x < 3.3));  /* the reels turn with the beat */
    if (y > 1.8 && x < 3.3)                                                                      /* its meter, from the middle outward */
        shine(&sum, tint(f, x < 2.2 ? 2 : 0), .8 * smooth(3.6 * m->loud * lean - x + .5) + .12);
    return lit(f, sum);
}

/* A face that sings: the mouth opens with the voice, the eyes look to where the sound is and blink, the head nods with the kick. In silence it sleeps. */
static void feel(struct played *m, double step)
{
    m->own.face.voice = nearing(m->own.face.voice, clamp((m->now.middle - .55 * m->now.snare) * 1.5, 0, 1), step, .05);
    m->own.face.look = nearing(m->own.face.look, clamp(m->now.side / m->widest, -1, 1), step, .18);
    m->own.face.nod = struck(m, KICK, .13);
    m->own.face.awake = nearing(m->own.face.awake, m->calm < .5, step, .25);
    m->own.face.sway = nearing(m->own.face.sway, m->calm < .5 && m->now.tempo > 0 ? 1.4 * m->now.sure : 0, step, .5);
}
static struct rgb face(const struct frame *f, const struct spot *k)
{
    const struct played *m = &f->e->played;
    const struct seen_at a = view(f, k);
    const double awake = m->own.face.awake, sleep = sin(2 * PI * m->clock / 5), nod = .7 * m->own.face.nod * awake + .15 * sleep * (1 - awake);
    const double x = a.x / a.one - m->own.face.sway * sin(PI * m->beats / 2), y = a.y / a.one - nod, bar = wrap(m->beats / 8), open = awake * (bar > .47 && bar < .5 ? 0 : 1);
    const struct rgb skin = tint(f, 0), eye = tint(f, 1), lip = tint(f, 2), cheek = tint(f, 3);
    if (small(f) || k->led->alone)  /* a mat of one light would blink with every look of the eyes */
        return glow_along(f, blend(skin, eye, .4));
    struct rgb c = over(f, skin, clamp((.4 + .4 * m->loud + .1 * sleep * (1 - awake)) * smooth((1.15 - hypot(x / 10, y / 3.6)) / .4), 0, 1));
    for (int side = -1; side <= 1; side += 2) {
        const double ex = x - side * 4.4, ey = y + .9, wide = 1 - .35 * m->now.bright;
        const double white = smooth((1.15 - hypot(ex / 2.3, ey / (.35 + 1.15 * open))) / .35), dark = smooth((1.1 - hypot((ex - 1.1 * m->own.face.look) / (1.05 * wide), (ey - .15) / 1.05)) / .4);
        c = blend(c, eye, white * (.35 + .65 * awake));
        c = blend(c, dim(skin, .12), white * dark * open);
        c = blend(c, cheek, .75 * soft(hypot((x - side * 8) / 2.3, (y - 1.2) / 1.4), 1) * (.25 + .75 * m->now.bass) * awake);
        c = blend(c, eye, .5 * struck(m, HAT, .12) * soft(ey + 2.2, .9) * soft(ex, 2.6));
    }
    const double rx = a.x / a.one, ry = a.y / a.one, out = hypot(rx / 11.5, ry / 4.2), ray = smooth(2 * sin(9 * atan2(ry, rx) + m->beats * PI / 4) - .4);
    c = blend(c, blend(cheek, lip, ray), smooth((out - 1) * 5) * (.2 + .8 * ray) * (.25 + .6 * m->loud) * (.3 + .7 * awake));  /* rays around it, where there is room */
    const double voice = m->own.face.voice, mx = x / (2.2 + .9 * voice), my = (y - 1.55) / (.55 + 1.15 * voice), r = hypot(mx, my);
    c = blend(c, lip, smooth((1.2 - r) / .4) * (.45 + .55 * awake));
    return blend(c, dim(lip, .12), smooth((.62 - r) / .3) * smooth(voice * 2.5));
}

/* Flames along a pipe with gas in which a tone stands (Rubens, 1905): high where the pressure swings, low at the knots between. */
static struct rgb flames(const struct frame *f, const struct spot *k)
{
    const struct played *m = &f->e->played;
    const struct seen_at a = view(f, k);
    const double up = (1 - a.v) * a.h / a.one - .5, high = a.h / a.one;
    if (small(f))
        return glow_along(f, ramp(f, .6));
    double form = 0, all = 1e-6;
    for (int i = 0; i < NOTES; i++) {
        const double w = pow(m->held[i], 4);
        form += w * pow(cos(PI * (1 + i % 6 * .5) * (i < 6 ? a.u : 1 - a.u)), 2);
        all += w;
    }
    form = all > .01 ? form / all : .5;
    const double kick = struck(m, KICK, .15), flicker = noise(a.x / a.one * .7, up * .3 - m->clock * 4, m->clock, f->seed) - .5;
    const double tall = .5 + form * (.12 + 1.05 * m->loud * (1 - m->calm) + .1 * kick) * high + .7 * flicker * (.3 + form) * (1 - .6 * m->calm), in = up / fmax(.6, tall);
    return over(f, up < .4 ? tint(f, 0) : ramp(f, clamp(.34 + .6 * in, 0, 1)), smooth((tall - up) / 1.2 + .4) * (.62 + .2 * m->loud));
}

/* Dancers. What moves how follows what was measured on people: they bounce once a beat and turn from down to up on it, swing their arms over two
 * and sway over four (Toiviainen and others 2010; Burger and others 2014). A move is four poses, one for each beat of a bar, and the next bar has them the other
 * way round. A pose is reached when its beat comes, not after. After eight beats another move follows, chosen by how much goes on in the music. */
static const struct pose REST = {0, 0, 0, 0, .5, 1.75, .5, 1.75, .75, .75, 0, 0, 0, 0}, MOVES[][4] = {
    /* calm: a step to the side and back, with a clap; then arms in the air that sway from side to side */
    {{-.8, 0, -.2, -.2, .9, 1.3, .3, 1.4, 1.5, .2, 0, 0, 0, 0}, {-.9, .3, 0, 0, -.35, .3, -.35, .3, 1.5, -.5, 0, 0, 0, 0},
     {.8, 0, .2, .2, .3, 1.4, .9, 1.3, .2, 1.5, 0, 0, 0, 0}, {.9, .3, 0, 0, -.35, .3, -.35, .3, -.5, 1.5, 0, 0, 0, 0}},
    {{-.6, 0, -.5, -.3, 1.2, -1.5, -.6, -1.8, 1, .8, 0, 0, 0, 0}, {0, .4, 0, 0, .5, -1.6, .5, -1.6, 1, .8, 0, 0, 0, 0},
     {.6, 0, .5, .3, -.6, -1.8, 1.2, -1.5, .8, 1, 0, 0, 0, 0}, {0, .4, 0, 0, .5, -1.6, .5, -1.6, .8, 1, 0, 0, 0, 0}},
    /* a good groove: a finger to the sky and down across; punches out of a lunge; a turn with open arms; the arms as a wave */
    {{-.4, 0, .3, .2, .7, .8, 1.5, -1.5, 1, 1.2, 0, 0, 0, 0}, {.4, .4, -.3, -.2, .7, .8, -.8, 1.1, 1, 1.2, 0, 0, 0, 0},
     {-.4, 0, .3, .2, .7, .8, 1.5, -1.5, 1, 1.2, 0, 0, 0, 0}, {.4, .4, -.3, -.2, .7, .8, -.8, 1.1, 1, 1.2, 0, 0, 0, 0}},
    {{-.7, .5, -.4, -.2, 2, -.1, 0, .5, 1.9, .8, 0, 0, 0, 0}, {0, 0, 0, 0, .1, .5, .1, .5, .9, .9, 0, 0, 0, 0},
     {.7, .5, .4, .2, 0, .5, 2, -.1, .8, 1.9, 0, 0, 0, 0}, {0, 0, 0, 0, .1, .5, .1, .5, .9, .9, 0, 0, 0, 0}},
    {{0, .3, 0, 0, 1.9, -.2, 1.9, -.2, .9, .9, 0, 0, 0, 0}, {0, 0, 0, 0, 1.9, -.5, 1.9, -.5, .5, .5, 0, 0, 0, .25},
     {0, 0, 0, 0, 1.9, -.2, 1.9, -.2, .5, .5, 0, 0, 0, .25}, {0, .5, 0, 0, .5, -1.7, .5, -1.7, 1.1, 1.1, 0, 0, 0, 0}},
    {{-.3, .2, 0, -.2, 1.7, -1, 1.7, .8, 1, 1, 0, 0, 0, 0}, {.3, .2, 0, .2, 1.7, .8, 1.7, -1, 1, 1, 0, 0, 0, 0},
     {-.3, .2, 0, -.2, 1.7, -1, 1.7, .8, 1, 1, 0, 0, 0, 0}, {.3, .2, 0, .2, 1.7, .8, 1.7, -1, 1, 1, 0, 0, 0, 0}},
    /* loud: pushing the roof up; star jumps; kicks to the side */
    {{0, .8, 0, 0, .9, -.3, .9, -.3, 1.3, 1.3, 0, 0, 0, 0}, {0, 0, 0, 0, .7, -1.8, .7, -1.8, 1.3, 1.3, 0, 0, 0, 0},
     {0, .8, 0, 0, .9, -.3, .9, -.3, 1.3, 1.3, 0, 0, 0, 0}, {0, 0, 0, 0, .7, -1.8, .7, -1.8, 1.3, 1.3, 0, 0, .3, 0}},
    {{0, .3, 0, 0, 1.2, -1.5, 1.2, -1.5, 1.9, 1.9, 0, 0, .7, 0}, {0, .4, 0, 0, .8, 1.6, .8, 1.6, .4, .4, 0, 0, .5, 0},
     {0, .3, 0, 0, 1.2, -1.5, 1.2, -1.5, 1.9, 1.9, 0, 0, .7, 0}, {0, .4, 0, 0, .8, 1.6, .8, 1.6, .4, .4, 0, 0, .5, 0}},
    {{-.6, 0, -.4, -.2, 1.3, -1.4, 1.6, .3, .5, 2.2, 0, 1.1, 0, 0}, {0, .5, 0, 0, .4, .7, .4, .7, .6, .6, 0, 0, 0, 0},
     {.6, 0, .4, .2, 1.6, .3, 1.3, -1.4, 2.2, .5, 1.1, 0, 0, 0}, {0, .5, 0, 0, .4, .7, .4, .7, .6, .6, 0, 0, 0, 0}}};
enum { AS_ONE, MIRRORED, ONE_AFTER_THE_OTHER, FORMS };

static struct pose turned_round(struct pose p)
{
    return (struct pose){-p.hip, p.crouch, -p.lean, -p.tilt, p.r_x, p.r_y, p.l_x, p.l_y, p.r_foot, p.l_foot, p.r_lift, p.l_lift, p.air, -p.turn};
}
static struct pose midway(struct pose a, struct pose b, double u)
{
    _Static_assert(sizeof a == POSE * sizeof(double), "a pose is numbers only");
    double *to = (double *)&a, *with = (double *)&b;
    for (int i = 0; i < POSE; i++)
        to[i] += (with[i] - to[i]) * u;
    return a;
}
static void bend(double joint[2], const double a[2], const double b[2], double length, double out, double down)  /* the elbow or knee between a and b. It always
    points the same way, as it would jump if it changed sides */
{
    const double far = hypot(b[0] - a[0], b[1] - a[1]), off = sqrt(fmax(0, length * length - far * far / 4)) / hypot(out, down);
    joint[0] = (a[0] + b[0]) / 2 + out * off;
    joint[1] = (a[1] + b[1]) / 2 + down * off;
}

static void dance(struct played *m, double step)
{
    struct crew *c = &m->own.dancers;
    const double pace = m->pace * (c->slow ? .5 : 1);
    /* The beat that is heard may jump, and dancers may not: they hurry or wait until they are in step again. */
    const double off = 4 * (wrap((m->beats * (c->slow ? .5 : 1) - c->beat) / 4 + .5) - .5);
    if (m->now.tempo > 0 && m->now.sure > .3) {
        c->beat += step * pace * clamp(1 + 1.5 * off, .5, 1.5);
        c->steps = 0;
    } else {  /* without a tempo each big drum is a step */
        c->steps = fmin(2, c->steps + (last_hit(m, KICK)->clock > c->kicked));
        const double go = fmin(c->steps, step * (.2 + 5 * fmin(1, c->steps)));
        c->steps -= go;
        c->beat += fmax(go, step * .2);
    }
    c->kicked = last_hit(m, KICK)->clock;
    const double part[4] = {struck(m, KICK, .22), struck(m, SNARE, .2), m->now.middle, struck(m, HAT, .12)};
    for (int i = 0; i < 4; i++)
        c->part[i] = nearing(c->part[i], part[i], step, part[i] > c->part[i] ? .035 : .06);
    c->awake = nearing(c->awake, m->calm < .5, step, .4);
    c->size = nearing(c->size, .3 + .8 * m->loud, step, .3);
    int64_t now = (int64_t)floor(c->beat);
    const int slow = m->pace > (c->slow ? 2.25 : 2.4);  /* every second beat, as people do with fast music */
    if (slow != c->slow && now > c->at && (c->slow || !(now & 1))) {  /* as a beat comes, when they stand still */
        c->beat = wrap(c->beat) + (double)(slow ? now / 2 : now * 2);
        c->slow = slow;
        now = (int64_t)floor(c->beat);
        c->at = now - 1;
    }
    if (!c->going || now - c->at > 4) {
        c->at = now - 1;
        for (int i = 0; i < CREW && !c->going; i++)
            if (c->to[i].l_foot <= 0)
                c->was[i] = c->from[i] = c->to[i] = REST;
        c->going = 1;
    }
    for (; c->at < now; c->at++) {
        const int64_t next = c->at + 2, phrase = next >> 3;  /* the beat they move to now */
        if (!(next & 7) || !c->phrase[phrase & 3].move) {
            const int first[4] = {0, 2, 6, 9}, mood = m->energy < .35 ? 0 : m->energy < .7 ? 1 : 2, many = first[mood + 1] - first[mood];
            const int old = c->phrase[(phrase - 1) & 3].move - 1, move = first[mood] + (int)(hash((uint64_t)phrase, m->hits, 240) % (uint64_t)many);
            c->phrase[phrase & 3].move = 1 + (move != old ? move : first[mood] + (move - first[mood] + 1) % many);
            c->phrase[phrase & 3].form = (int)(hash((uint64_t)phrase, m->hits, 241) % FORMS);
        }
        for (int i = 0; i < CREW; i++) {
            const int late = c->phrase[phrase & 3].form == ONE_AFTER_THE_OTHER ? i : 0, bar = (int)((next - late) >> 2) & 1;
            const struct pose p = MOVES[c->phrase[phrase & 3].move - 1][(next - late) & 3];
            c->turned[i] = wrap(c->turned[i] + c->to[i].turn);
            c->was[i] = c->from[i];
            c->from[i] = c->to[i];
            c->to[i] = (bar ^ (c->phrase[phrase & 3].form == MIRRORED && (i & 1))) ? turned_round(p) : p;
        }
    }
    const double into = wrap(c->beat), way = smooth((into - .12) / .88), settle = .1 * pow(sin(PI * fmin(1, into / .5)), 2);
    const double size = c->size * c->awake, asleep = 1 - c->awake, breath = sin(2 * PI * m->clock / 5);
    const double bounce = pow(.5 + .5 * cos(2 * PI * c->beat), 1.5) * (.25 + .3 * m->energy + .3 * c->part[0]) * c->awake;
    for (int i = 0; i < CREW; i++) {
        const struct pose was = c->was[i], from = c->from[i], to = c->to[i], p = midway(REST, midway(from, to, way), size);
        double (*j)[2] = c->joint[i];
        const double up = 1.6 * to.air * size * 4 * way * (1 - way), spin = cos(2 * PI * (c->turned[i] + to.turn * way)), hip = p.hip, down = fmin(1.5, p.crouch + bounce + .5 * asleep) - up + .06 * breath * asleep;
        const double chest = hip + p.lean, tall = -1.05 + down;
        j[NECK][0] = chest, j[NECK][1] = tall;
        j[HEAD][0] = chest + p.tilt, j[HEAD][1] = tall - .95 + .35 * asleep;
        for (int side = 0; side < 2; side++) {
            const double out = side ? 1 : -1, foot = side ? p.r_foot : p.l_foot, step_up = fmin(.5, .8 * fabs(side ? to.r_foot - from.r_foot : to.l_foot - from.l_foot)) * 4 * way * (1 - way) * size;
            const double hand[2] = {(side ? p.r_x : p.l_x) + settle * size * (side ? from.r_x - was.r_x : from.l_x - was.l_x), (side ? p.r_y : p.l_y) + settle * size * (side ? from.r_y - was.r_y : from.l_y - was.l_y)};
            j[L_SHOULDER + side][0] = chest + .3 * out, j[L_SHOULDER + side][1] = tall + .1;
            j[L_HAND + side][0] = chest + (.3 + 1.25 * hand[0]) * out, j[L_HAND + side][1] = tall + .1 + hand[1];
            j[L_HIP + side][0] = hip + .2 * out, j[L_HIP + side][1] = .75 + down;
            j[L_FOOT + side][0] = foot * out, j[L_FOOT + side][1] = 2.55 - (side ? p.r_lift : p.l_lift) - step_up - up;
            bend(j[L_ELBOW + side], j[L_SHOULDER + side], j[L_HAND + side], 1.25, .8 * out, .6);
            bend(j[L_KNEE + side], j[L_HIP + side], j[L_FOOT + side], 1.05, out, 0);
        }
        for (int n = 0; n < JOINTS; n++)  /* seen from the front, who turns gets narrow and wide again. Wider than people are: six rows of keys are low */
            j[n][0] = hip + (j[n][0] - hip) * 1.45 * spin;
        for (int n = 0; n < 2 * JOINTS; n++)
            c->trail[i][n / 2][n % 2] = nearing(c->trail[i][n / 2][n % 2], j[n / 2][n % 2], step, .05);
    }
}

/* One of them over what is behind it: x from the middle of its place, y from the middle of the stage. */
static struct rgb dancer(struct rgb c, const double (*j)[2], double x, double y, struct rgb color, double light, double sparkle)
{
    static const int BONES[][2] = {{NECK, L_SHOULDER}, {NECK, R_SHOULDER}, {L_SHOULDER, L_ELBOW}, {L_ELBOW, L_HAND}, {R_SHOULDER, R_ELBOW}, {R_ELBOW, R_HAND},
                                   {L_HIP, L_KNEE}, {L_KNEE, L_FOOT}, {R_HIP, R_KNEE}, {R_KNEE, R_FOOT}};
    double d = 81, left = 9, right = -9, top = 9, bottom = -9;
    if (fabs(x - j[NECK][0]) > 6)
        return c;
    for (int n = 0; n < JOINTS; n++) {
        left = j[n][0] < left ? j[n][0] : left, right = j[n][0] > right ? j[n][0] : right;
        top = j[n][1] < top ? j[n][1] : top, bottom = j[n][1] > bottom ? j[n][1] : bottom;
    }
    if (x < left - 1.4 || x > right + 1.4 || y < top - 1.4 || y > bottom + 1.4)  /* nothing of them reaches so far */
        return c;
    for (size_t n = 0; n < sizeof BONES / sizeof *BONES; n++) {
        const double here = segment(x, y, j[BONES[n][0]][0], j[BONES[n][0]][1], j[BONES[n][1]][0], j[BONES[n][1]][1]);
        d = here < d ? here : d;
    }
    d = sqrt(d);
    const double body = sqrt(segment(x, y, j[NECK][0], j[NECK][1], (j[L_HIP][0] + j[R_HIP][0]) / 2, j[L_HIP][1])), head = fmax(0, hypot(x - j[HEAD][0], y - j[HEAD][1]) - .3);
    const double hands = fmin(hypot(x - j[L_HAND][0], y - j[L_HAND][1]), hypot(x - j[R_HAND][0], y - j[R_HAND][1]));
    const double face = soft(head, 1) * light, hand = soft(hands, 1.05) * light * (.45 + .55 * sparkle);
    c = blend(c, color, soft(d, 1.05) * light);
    c = blend(c, dim(color, .55), soft(body, 1.1) * light);  /* darker, so that arms before it are seen */
    if (face <= 0 && hand <= 0)
        return c;
    const struct rgb pale = blend(color, (struct rgb){1, 1, 1}, .5);
    return blend(blend(c, pale, face), pale, hand);
}
static struct rgb dancers(const struct frame *f, const struct spot *k)
{
    const struct crew *m = &f->e->played.own.dancers;
    const struct seen_at a = view(f, k);
    if (small(f))
        return glow_along(f, tint(f, 0));
    const int row = height_of(f->stage) < .5, crew = (int)clamp(floor(a.w / a.one / 7 + .5), 1, CREW);
    const double wide = a.w / a.one / crew, all = a.x / a.one + a.w / a.one / 2, y = a.y / a.one, high = (1 - a.v) * a.h / a.one;
    /* the stage: a floor that the drum lights, and behind each dancer a beam from above that sways with the bars */
    struct rgb c = dim(last_color(f), row ? .12 + .2 * m->part[0] : .1 + .3 * m->part[0] * soft(a.v - 1, .3));
    for (int who = 0; who < crew && !row; who++)
        c = blend(c, tint(f, who + 1), soft(all - (who + .5) * wide - (high - 1) * .35 * sin(PI * m->beat / 4 + who * 2), 2.6) * (.05 + .2 * m->part[(who + 1) % 4]) * m->awake);
    for (int who = (int)clamp(all / wide - .5, 0, crew - 1), last = who; who <= last + 1 && who < crew; who++) {
        const double x = all - (who + .5) * wide, light = (.3 + .35 * f->e->played.loud + .3 * m->part[who % 4]) * (.6 + .4 * m->awake);
        if (row) {  /* a single row of lights shows where they are, and their arms */
            c = blend(c, tint(f, who), soft(fmin(fabs(x - m->joint[who][HEAD][0]), .4 + fmin(fabs(x - m->joint[who][L_HAND][0]), fabs(x - m->joint[who][R_HAND][0]))), 1.3) * light);
            continue;
        }
        const struct rgb now = dancer(c, m->joint[who], x, y, tint(f, who), light, m->part[3]), was = dancer(c, m->trail[who], x, y, tint(f, who), light, m->part[3]);
        c = now.r == was.r && now.g == was.g && now.b == was.b ? now : blend(now, was, .5);
    }
    return over(f, c, 1);
}

static void music_run(struct v4e *e, draw *paints, double passed)
{
    struct played *m = &e->played;
    m->now = e->music;
    m->clock += passed;
    if (passed > .25)  /* what moved in such a gap is not worth working out */
        m->ticked = m->clock - .25;
    listen(e, passed);
    if (paints == face)
        feel(m, passed);
    if (paints == piano || paints == sheet)
        press(m, passed, .35 * (1 - e->look.value[V4E_SENSITIVITY]));
    if (paints == dancers)
        dance(m, passed);
    if (paints == boombox)
        m->own.boombox.lean = nearing(m->own.boombox.lean, clamp(m->now.side / m->widest, -1, 1), passed, .25);
    if (paints == fountain)
        for (int i = 0; i < SIDES * JET; i++)
            m->own.fountain.push[i / JET][i % JET] = .14 + (.35 + .55 * past(m, LEVEL, i % JET * JET_STEP)) * past(m, RANGE + i / JET, i % JET * JET_STEP), m->own.fountain.off[i % JET] = 1.1 * sin(i % JET * 2.4);
    for (; paints == grains && m->ticked + MUSIC_TICK <= m->clock; m->ticked += MUSIC_TICK)
        throw_grains(m, MUSIC_TICK, e->look.value[V4E_SOFTNESS]);
}

#endif
