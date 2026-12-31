/*
 * See engine.h for what this does and promises.
 *
 * A pattern is one function: frame and spot in, color out. It has no memory of its own. Whatever
 * looks random is a hash of the seed, the place and a whole number of cycles, so any moment can be
 * drawn without drawing the ones before it. That is what makes pictures independent of the frame
 * rate. The memory there is: the list of touches, the water, and the levels of the sound.
 *
 * Patterns measure in key widths, because that is the grain of the picture. The interface and the
 * water use millimetres.
 *
 * A light has two positions: x, y in the picture, for patterns that are one, and `at` in the room, for
 * everything that spreads by distance.
 */
#include "engine.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

#define PI 3.14159265358979323846
#define KEY 19.05         /* mm between keys */
enum { TOUCHES = 512, BARS = 22, BLOCK = 32, REVERSALS = 6, HISTORY = 2048, CELLS = 49152, SOURCES = 24, FOOT = 24,
       DROPS = 512, MARBLES = 384, STEPS = 512, FINE = 32, LEAD = 5 * FINE / 4, PROFILE = 10 * FINE, BLURS = 5 };
#define BLUR .03
#define FADE 0.4          /* seconds from one look to the next */
#define LONGEST 3600.0    /* a longer gap between frames counts as this */
#define FLASH 0.09        /* a change of luminance that counts; WCAG's limit is 0.10 */
#define RED (18 / 320.)   /* the same for red minus green and blue; WCAG's limit is 20 / 320 */
#define TOGETHER 0.1      /* seconds; lights that turn within this time flash together */
#define CALM 2.0          /* seconds, how strongly flashing is smoothed: 4 flashes a second then stay under the limits */
#define STILL 0.15        /* seconds after which a device that was moved is at its place */
#define FARTHEST 30000.0  /* mm: 10 m, and half of a 20 m strip that lies there, with room to spare */
#define TICK (1 / 120.)   /* the water's own time step */
#define BEACH 2.7         /* wavelengths of beach around the desk, where waves run out */
#define CATCH_UP 0.25     /* seconds of water computed at most for one frame */
#define ROUGH 0.16        /* mean height at which the water takes half of a drop */
#define HISTORY_RATE 64.0 /* sound levels kept per second */

struct rgb { double r, g, b; };  /* 0 to 1, as sent to the device */
struct lab { double l, a, b, c; };  /* lightness, two color axes, saturation */

struct led {
    double x, y, heat, heated;  /* x, y: in the picture */
    struct v4e_place at;
    int device, row, column, zone, first, points;
    int around, alone;  /* alone: the only light of its device */
    int place;  /* of several points, the one nearest to their middle */
    uint64_t id;
};
struct box { double left, right, top, bottom, cx, cy; };  /* around lights, in keys */
struct spot { double x, y; struct v4e_place at; int index; const struct led *led; uint64_t id; };
struct step { double clock, x, y, far; };  /* the mouse pointer was here then: 0 to 1 across all screens together. far: how far it had come, in the same measure */
struct touch { double clock; struct v4e_place at; double strength; uint64_t id; int landed; };

/* Follows one LED from peak to dip and back, to count its flashes. The two channels are luminance and
 * saturated red, which WCAG limits separately. */
struct watch { double low[2], high[2], when[2][REVERSALS], last[2]; int way[2], next[2]; };

/* A drop as lights off the grid see it. */
struct distant { struct v4e_place at; double start, height; int inside; };  /* inside: it is in the grid too */

struct source { double start, force; int fresh, drop, left, top, wide, high; float across[FOOT], down[FOOT]; };
struct water {
    int nx, ny, ox, oy, awake;       /* ox, oy: cells from the desk's zero to the grid's corner */
    double cell;                     /* mm */
    double clock;                    /* the moment `height` shows */
    double speed, length, decay, visc;
    int crests, parts;               /* parts: solver steps per tick */
    int source_next;
    uint64_t stamp;                  /* which layout and settings the walls were built for */
    uint64_t gone, drops;            /* all drops ever are counted. Those from `gone` on may still reach a light */
    int coming;                      /* how many of them started off the grid */
    double through;                  /* the part of a wave that gets past the desk's edge */
    double swell;                    /* how hard the line behind the wall pushes, 0 without one */
    double tick, still;              /* for the medium: seconds of one step, and since when nothing happens in it */
    int flip;                        /* the medium's newest picture is in `push`, and `height` has the one before */
    struct source source[SOURCES];
    float height[CELLS], rate[CELLS], push[CELLS], keep[CELLS], right[CELLS], down[CELLS], ease[CELLS], pass[CELLS];
    float roll[CELLS + 1];           /* the line that makes the swell: how much of its push the cells in `line_at` get */
    int32_t line_at[CELLS + 1], line;
    uint8_t inside[CELLS];           /* how many outlines are around this cell */
    struct distant drop[DROPS];
    int profile_crests;
    /* The wave of one drop as it passes by, from LEAD steps before its front, in FINE steps per wavelength. Damping
     * widens it on its way: row n is for a spread, in square wavelengths, that has grown by n * BLUR. */
    double profile[BLURS][PROFILE + 1];
};

struct marble { double x, y, right, down, r, home_x, home_y; uint64_t id; };  /* mm, mm/s */
struct marbles { int count; double clock, spacing, desk[4]; uint64_t seed; struct marble ball[MARBLES]; };  /* from left to right. The others: what they were laid out for */

struct sound {
    double raw[BARS], raw_bass;      /* as given */
    double bar[BARS], bass, peak;    /* after noise floor, gain, attack and release */
    double slow[3], last[3];         /* onset tracking for low, middle and high notes */
    uint64_t beats;
    double written;                  /* clock of the newest history entry */
    int64_t entries;
    float history[HISTORY][BARS + 1];
};

static double clamp(double v, double low, double high);
static double smooth(double t);
static uint64_t hash(uint64_t a, uint64_t b, uint64_t c);
static double unit(uint64_t h);
static double chance(uint64_t a, uint64_t b, uint64_t c);
static double noise(double x, double y, double z, uint64_t seed);
#include "storm.h"
#include "music.h"  /* struct played: what the patterns for music remember */

/* One slot. An engine is an array of them; the first also holds the finished picture. */
struct visible { struct v4e_place at; double age, strength; uint64_t id; };  /* a touch as this frame sees it */
struct games;  /* see games.h */
struct built { double due, shown, feast, round; uint64_t counted; };  /* by typing, see strips.h: what the presses so far make, 1 for a full strip, and what shows of it */
struct v4e {
    struct games *games;
    int slots;                                /* how many there are, in the first */
    int device_count, led_count, point_count;
    struct box all, room;                     /* around every LED's center: on the desk, and everywhere */
    struct box own[V4E_DEVICES];     /* around each device's */
    struct box tile;                 /* around those of the first keyboard; `all` if there is none */
    double reach;                             /* mm from the desk to the light farthest from it, 0 if there is none */
    double desk[4];                           /* mm */
    double clock, phase, last, previous, tempo;  /* previous: the clock of the last frame */
    double turn[V4E_DEVICES];                 /* see v4e_follow() */
    int follows;
    int started, drawing, touch_next;         /* started: time runs; drawing: this slot was in the last frame */
    uint64_t touch_total, layout_total;
    struct v4e_look asked, look;              /* as given, and made valid */
    struct rgb color[V4E_COLORS];
    struct rgb background, followed;          /* behind the light being drawn; what the Follow pattern shows */
    struct lab lab[V4E_COLORS];
    int unique[V4E_COLORS], uniques;
    uint32_t offsets_seed;
    struct touch touch[TOUCHES];
    struct step path[STEPS];                  /* of the pointer, newest before path_next; `steps` of them count */
    struct step laid[STEPS];                  /* the same as this frame sees it, see lay_path() */
    int path_next, steps;
    double moved_at;                          /* the clock when it last moved */
    float mark[V4E_POINTS], tone[V4E_POINTS]; /* what the pointer left at each point: warmth or paint, and its color. For the frost, its grain */
    uint64_t marked, grained;                 /* for which pattern they count, + 1, or 0; and for which layout the frost's grain was worked out */
    struct visible seen[TOUCHES];             /* those that still show in this frame */
    int hot[V4E_POINTS], hots;                /* LEDs that were ever pressed, for the heat map */
    struct sound sound;
    struct v4e_music music;                   /* as last given, and made valid */
    struct played played;
    struct water water;
    struct marbles marbles;
    struct storm storm;
    struct v4e_device device[V4E_DEVICES];
    int body[V4E_DEVICES];                    /* it stands on the desk with lights of its own: see set_layout() */
    struct v4e_point point[V4E_POINTS];       /* mm, in the picture */
    struct v4e_place place[V4E_POINTS];       /* mm, where they are */
    struct led led[V4E_POINTS];
    int32_t overlay[V4E_POINTS];
    struct v4e_path route[V4E_DEVICES];
    struct built built;
    double way[V4E_POINTS];                   /* mm along it, below 0 for a point that is not on one */
    float picture[V4E_POINTS][4];             /* see v4e_picture() */
    int pictured;
    struct scene *scene;                      /* see scenes.h */
    /* The finished picture */
    int drawn, still, calming;                /* layers in the last frame, and those of them without a `play`; whether it was smoothed */
    double now, fade, calm[V4E_DEVICES];      /* now: seconds that went by, whatever the tempo */
    double moved[V4E_DEVICES];                /* when each device was last moved, 0 if it shows its place already */
    struct rgb canvas[V4E_POINTS], shown[V4E_POINTS], from[V4E_POINTS];  /* this frame, the last, and where a fade starts */
    struct watch watch[V4E_POINTS];
};

struct plane { double x, y, z, low, high; };
struct sweeping { int lines, color[2]; double at[2]; };
struct frame {
    const struct v4e *e;
    const struct box *stage;        /* what the picture is laid out on: the desk, or this device */
    double t, clock, seconds, scale, density, softness, randomness, c, s, ox, oy, early;
    double zoom;                    /* how much larger the picture is than on the desk alone */
    double speed, thick, sharp, strength, decay, intensity;
    double room;                    /* 0, or how far effects go: keys from the desk's middle to the farthest light */
    int per_key, mirror, touches;
    uint64_t seed;
    struct visible *touch;
    struct visible fly[64];         /* for the fireflies, and for which stage they were placed */
    const struct box *flown;
    int flies;
    struct storm_look bolts;
    const struct step *path;        /* the pointer's path in keys, with ages in place of clocks, and for which stage it was laid out */
    const struct box *laid;
    int places;
    double since;                   /* seconds from the frame before to this one */
    struct plane plane;             /* the flat plane that moves through the room, and where its lines are for this device */
    struct sweeping lines;
    double middle[3];               /* mm, about what the turning one turns, and whether like a wheel */
    int wheel;
    float *mark, *tone;
};

/* ---- small math ---- */

static double clamp(double v, double low, double high)
{
    return v > low ? (v < high ? v : high) : low;  /* NaN gives low */
}
static double wrap(double v) { return v - floor(v); }
static double smooth(double t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
static double wave01(double cycles) { return .5 - .5 * cos(2 * PI * cycles); }

static double bump(double distance, double width)
{
    double d = distance / width;
    return d > 4 || d < -4 ? 0 : exp(-.5 * d * d);
}

static double apart(struct v4e_place a, struct v4e_place b)
{
    const double flat = hypot(a.x - b.x, a.y - b.y);
    return fabs(a.z - b.z) > 0 ? hypot(flat, a.z - b.z) : flat;
}

static uint64_t hash(uint64_t a, uint64_t b, uint64_t c)  /* splitmix64's mixing step, twice */
{
    uint64_t v = a * 0x9E3779B97F4A7C15u + b;
    for (int i = 0; i < 2; i++) {
        v = (v ^ v >> 30) * 0xBF58476D1CE4E5B9u;
        v = (v ^ v >> 27) * 0x94D049BB133111EBu;
        v = (v ^ v >> 31) + (i ? 0 : c * 0x9E3779B97F4A7C15u);
    }
    return v;
}
static uint64_t whole(double v) { return (uint64_t)(int64_t)floor(v); }
static double unit(uint64_t h) { return (double)(h >> 11) * 0x1p-53; }
static double chance(uint64_t a, uint64_t b, uint64_t c) { return unit(hash(a, b, c)); }

static double noise(double x, double y, double z, uint64_t seed)  /* smooth, 0 to 1, features about 1 wide */
{
    double u = smooth(wrap(x)), v = smooth(wrap(y)), w = smooth(wrap(z)), sum = 0;
    for (uint64_t i = 0; i < 8; i++) {
        uint64_t cell = hash(whole(x) + (i & 1), whole(y) + (i >> 1 & 1), (whole(z) + (i >> 2)) ^ seed);
        sum += unit(cell) * (i & 1 ? u : 1 - u) * (i & 2 ? v : 1 - v) * (i & 4 ? w : 1 - w);
    }
    return sum;
}

/* ---- color ---- */

static struct rgb unpack(uint32_t c)
{
    return (struct rgb){(c >> 16 & 255) / 255., (c >> 8 & 255) / 255., (c & 255) / 255.};
}
static struct rgb dim(struct rgb c, double k) { return (struct rgb){c.r * k, c.g * k, c.b * k}; }
static int is_black(struct rgb c) { return c.r <= 0 && c.g <= 0 && c.b <= 0; }

/* Oklab (Bjorn Ottosson, 2020), with a cube in place of the sRGB curve: see engine.h. */
static struct lab to_lab(struct rgb c)
{
    const double r = c.r * c.r * c.r, g = c.g * c.g * c.g, b = c.b * c.b * c.b;
    const double l = cbrt(.4122214708 * r + .5363325363 * g + .0514459929 * b);
    const double m = cbrt(.2119034982 * r + .6806995451 * g + .1073969566 * b);
    const double s = cbrt(.0883024619 * r + .2817188376 * g + .6299787005 * b);
    const double a = 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s, y = .0259040371 * l + .7827717662 * m - .8086757660 * s;
    return (struct lab){.2104542553 * l + .7936177850 * m - .0040720468 * s, a, y, hypot(a, y)};
}
static struct rgb to_rgb(struct lab c)  /* the exact inverse, so that a color survives the way there and back */
{
    double l = .99999999845051979 * c.l + .39633779217376786 * c.a + .2158037580607588 * c.b;
    double m = 1.0000000088817609 * c.l - .10556134232365635 * c.a - .063854174771705907 * c.b;
    double s = 1.0000000546724108 * c.l - .089484182094965753 * c.a - 1.2914855378640917 * c.b;
    l *= l * l;
    m *= m * m;
    s *= s * s;
    return (struct rgb){cbrt(clamp(4.0767416613479943 * l - 3.3077115904081933 * m + .2309699287294279 * s, 0, 1)),
                        cbrt(clamp(-1.2684380040921761 * l + 2.6097574006633715 * m - .34131939631021962 * s, 0, 1)),
                        cbrt(clamp(-.0041960865418371089 * l - .70341861445944964 * m + 1.7076147009309448 * s, 0, 1))};
}
/* A mean of colors is duller than each of them. `c` holds their mean saturation: go most of the way back. */
static struct rgb revive(struct lab mean)
{
    const double dull = hypot(mean.a, mean.b), k = dull > 1e-9 && mean.c > dull ? pow(mean.c / dull, .6) : 1;
    return to_rgb((struct lab){mean.l, mean.a * k, mean.b * k, 0});
}
static struct rgb mix_labs(struct lab a, struct lab b, double t)
{
    return revive((struct lab){a.l + (b.l - a.l) * t, a.a + (b.a - a.a) * t, a.b + (b.b - a.b) * t, a.c + (b.c - a.c) * t});
}
static struct rgb blend(struct rgb a, struct rgb b, double t)
{
    if (!(t > 0))
        return a;
    if (t >= 1)
        return b;
    if (is_black(a))
        return dim(b, t);  /* the same answer, without the cube roots */
    if (is_black(b))
        return dim(a, 1 - t);
    return mix_labs(to_lab(a), to_lab(b), t);
}

static struct rgb between(const struct frame *f, int a, int b, double t)  /* two palette colors */
{
    const struct v4e *e = f->e;
    if (!(t > 0) || a == b)
        return e->color[a];
    return t >= 1 ? e->color[b] : mix_labs(e->lab[a], e->lab[b], t);
}
static struct rgb loop(const struct frame *f, double u)  /* around the palette and back to the start */
{
    int n = (int)f->e->look.count, i;
    u = wrap(u) * n;
    i = (int)u % n;
    return between(f, i, (i + 1) % n, clamp(u - floor(u), 0, 1));
}
static struct rgb ramp(const struct frame *f, double u)  /* first color to last */
{
    int n = (int)f->e->look.count - 1, i;
    u = clamp(u, 0, 1) * n;
    i = (int)u;
    return between(f, i, i < n ? i + 1 : n, u - i);
}
static struct rgb any(const struct frame *f, uint64_t h)
{
    return f->e->color[f->e->unique[(h & 0xFFFF) % (uint64_t)f->e->uniques]];
}
static struct rgb last_color(const struct frame *f) { return f->e->color[f->e->look.count - 1]; }
static struct rgb over(const struct frame *f, struct rgb c, double level) { return blend(f->e->background, c, level); }

/* As WCAG 2.3.1 judges flashes. */
struct judged { double value[2]; };  /* luminance, and how red */
static struct judged judge(struct rgb c)
{
    const double r = pow(c.r, 2.2), g = pow(c.g, 2.2), b = pow(c.b, 2.2);
    return (struct judged){{.2126 * r + .7152 * g + .0722 * b, r >= .8 * (r + g + b) ? fmax(0, r - g - b) : 0}};
}

/* Light from several sources adds up. */
struct light { struct rgb sum; double level; };
static void shine(struct light *l, struct rgb c, double level)
{
    if (!(level > .001))
        return;
    l->sum.r += c.r * level;
    l->sum.g += c.g * level;
    l->sum.b += c.b * level;
    l->level += level;
}
static struct rgb lit(const struct frame *f, struct light l)
{
    if (l.level <= 0)
        return f->e->background;
    double k = l.level < 1 ? 1 / l.level : 1 / fmax(1, fmax(l.sum.r, fmax(l.sum.g, l.sum.b)));  /* too much light keeps its hue */
    return over(f, (struct rgb){clamp(l.sum.r * k, 0, 1), clamp(l.sum.g * k, 0, 1), clamp(l.sum.b * k, 0, 1)}, l.level);
}

/* The palette color of step n in the sequence called `who`. Neighbors in a sequence always differ.
 * With randomness 0 that is palette order; with 1 any other color can follow. Sequences are made in
 * blocks of 32 whose first color is free and whose last one avoids the next block's first. */
static int step_color(const struct frame *f, uint64_t who, int64_t n)
{
    const struct v4e *e = f->e;
    const int count = (int)e->look.count, m = e->uniques;
    if (f->randomness <= 0)
        return (int)((n % count + count) % count);
    if (m < 3)
        return e->unique[((uint64_t)n + (who & 1)) % (uint64_t)m];
    const int inside = (int)((n % BLOCK + BLOCK) % BLOCK);
    const uint64_t block = (uint64_t)((n - inside) / BLOCK), um = (uint64_t)m;
    int color = (int)(hash(who, block, 1) % um);
    for (int i = 1; i <= inside; i++) {
        uint64_t h = hash(who, block * BLOCK + (uint64_t)i, 2);
        int last = color;
        color = (last + 1 + (unit(h) < f->randomness ? (int)((h & 1023) % (um - 1)) : 0)) % m;
        if (i == BLOCK - 1)
            while (color == last || color == (int)(hash(who, block + 1, 1) % um))
                color = (color + 1) % m;
    }
    return e->unique[color];
}
static struct rgb step(const struct frame *f, uint64_t who, int64_t n, double t)
{
    int a = step_color(f, who, n);
    return t > 0 ? between(f, a, step_color(f, who, n + 1), t) : f->e->color[a];
}

/* ---- where things are ---- */

static struct box empty_box(void) { return (struct box){1e9, -1e9, 1e9, -1e9, 0, 0}; }
static void grow(struct box *b, double x, double y)
{
    b->left = fmin(b->left, x);
    b->right = fmax(b->right, x);
    b->top = fmin(b->top, y);
    b->bottom = fmax(b->bottom, y);
}
static void finish(struct box *b)
{
    if (b->left > b->right)
        *b = (struct box){0};  /* no lights */
    b->right = fmax(b->right, b->left + 1e-3);  /* a single light or row still has a size to divide by */
    b->bottom = fmax(b->bottom, b->top + 1e-3);
    b->cx = (b->left + b->right) / 2;
    b->cy = (b->top + b->bottom) / 2;
}
static double width_of(const struct box *b) { return b->right - b->left; }
static double height_of(const struct box *b) { return b->bottom - b->top; }
static double from_origin(const struct frame *f, const struct spot *k) { return apart(k->at, (struct v4e_place){f->ox, f->oy, 0}) / f->zoom; }
static double lane(const struct frame *f, const struct spot *k) { return floor(k->y - f->stage->top + .5); }

/* Position along the chosen direction, 0 at the center, and half the desk's extent along it. */
static double along(const struct frame *f, const struct spot *k)
{
    double s = (k->x - f->stage->cx) * f->c + (k->y - f->stage->cy) * f->s;
    return f->mirror ? fabs(s) : s;
}
static double extent(const struct frame *f)
{
    return fabs(f->c) * width_of(f->stage) / 2 + fabs(f->s) * height_of(f->stage) / 2;
}
static double angle_of(const struct frame *f, const struct spot *k)
{
    return atan2(k->at.y - f->oy, k->at.x - f->ox) / (2 * PI);
}

/* What is random belongs to the place and not to the light: the desk is a net of nodes one key apart, whatever stands on it. A light
 * between nodes shows a mixture of the four around it, so that two lights at nearly the same place look alike, also when they are in
 * different devices, and a device that is moved takes the colors of its new place. What has hard colors, such as Mosaic, shows the nearest node. */
static uint64_t node(uint64_t seed, double x, double y) { return hash(hash(seed, whole(x), 16), whole(y), 17); }
static uint64_t node_at(uint64_t seed, double x, double y) { return node(seed, x + .5 + 1e-6, y + .5 + 1e-6); }

struct corner { uint64_t id; double share; };
static void corners(const struct frame *f, const struct led *k, struct corner four[4])
{
    const double left = floor(k->x), top = floor(k->y), u = k->x - left, v = k->y - top;
    for (int n = 0; n < 4; n++)
        four[n] = (struct corner){node(f->e->offsets_seed, left + (n & 1), top + (n >> 1)), (n & 1 ? u : 1 - u) * (n >> 1 ? v : 1 - v)};
}
typedef struct rgb on_node(const struct frame *f, uint64_t id);
static struct rgb net(const struct frame *f, const struct led *k, on_node *paint)
{
    struct corner four[4];
    struct lab sum = {0};
    corners(f, k, four);
    for (int n = 0; n < 4; n++) {
        const struct rgb c = paint(f, four[n].id);
        if (four[n].share > .999)
            return c;
        const struct lab here = to_lab(c);
        const double share = four[n].share;
        sum = (struct lab){sum.l + share * here.l, sum.a + share * here.a, sum.b + share * here.b, sum.c + share * here.c};
    }
    return revive(sum);
}

/* ---- patterns: always moving ---- */

typedef struct rgb draw(const struct frame *f, const struct spot *k);

static struct rgb sync(const struct frame *f, const struct spot *k) { (void)k; return loop(f, f->t); }

static struct rgb drifting(const struct frame *f, uint64_t id)
{
    /* Each fade lasts 0.65 to 1.35 cycles: the ends of cycle n are moved by up to 0.175. */
    double t = f->t + unit(id), n = floor(t);
#define END(n) ((n) + .35 * (chance(id, whole(n), 3) - .5))
    if (t < END(n))
        n--;
    else if (t >= END(n + 1))
        n++;
    return step(f, id, (int64_t)n, smooth((t - END(n)) / (END(n + 1) - END(n))));
#undef END
}
static struct rgb drift(const struct frame *f, const struct spot *k) { return net(f, k->led, drifting); }

static struct rgb cycling(const struct frame *f, uint64_t id)
{
    double t = (f->t + unit(id)) * f->e->look.count;
    return step(f, id, (int64_t)floor(t), wrap(t));
}
static struct rgb cycle(const struct frame *f, const struct spot *k)
{
    if (f->randomness > 0)
        return net(f, k->led, cycling);
    struct corner four[4];
    double start = 0;  /* mixing where it is in the cycle, and not the colors, keeps them pure */
    corners(f, k->led, four);
    for (int n = 0; n < 4; n++)
        start += four[n].share * unit(four[n].id);
    return loop(f, f->t + start);
}

static struct rgb steps(const struct frame *f, const struct spot *k)
{
    double t = f->t;
    return step(f, f->per_key ? k->led->id : f->seed, (int64_t)floor(t) - 1, f->softness > 0 ? smooth(wrap(t) / f->softness) : 1);
}

static struct rgb wave(const struct frame *f, const struct spot *k) { return loop(f, f->t - along(f, k) / f->scale); }
static struct rgb radial(const struct frame *f, const struct spot *k) { return loop(f, f->t - from_origin(f, k) / f->scale); }
static struct rgb spiral(const struct frame *f, const struct spot *k)
{
    return loop(f, f->t - angle_of(f, k) - from_origin(f, k) / f->scale);
}

static struct rgb plasma(const struct frame *f, const struct spot *k)
{
    double x = 2 * PI * k->x / f->scale, y = 2 * PI * k->y / f->scale, t = 2 * PI * f->t;
    double v = sin(x + t) + sin(1.3 * y - .7 * t) + sin(.7 * (x + y) + 1.3 * t) +
               sin(hypot(x - PI * sin(.4 * t), y - PI * cos(.3 * t)));
    return loop(f, .22 * v + .3 * f->t);
}

static struct rgb gradient(const struct frame *f, const struct spot *k)
{
    double s = along(f, k) / extent(f);
    return ramp(f, f->mirror ? s : .5 + .5 * s);
}

static struct rgb wipe(const struct frame *f, const struct spot *k)
{
    double soft = .05 + f->softness, s = along(f, k) / extent(f), low = f->mirror ? 0 : -1;
    double front = low + (1 - low + soft) * wrap(f->t);
    return step(f, f->seed, (int64_t)floor(f->t), smooth((front - clamp(s, low, 1)) / soft));
}

static struct rgb checker(const struct frame *f, const struct spot *k)
{
    int64_t odd = (int64_t)(floor((k->x - f->stage->left) / f->scale + .01) + floor((k->y - f->stage->top) / f->scale + .01)) & 1;
    return step(f, f->seed, (int64_t)floor(f->t) + odd, smooth((wrap(f->t) - 1 + f->softness) / (f->softness + 1e-6)));
}

static struct rgb breathe(const struct frame *f, const struct spot *k)
{
    (void)k;
    const double t = f->t + .25;  /* the first breath starts half full, so choosing it shows something */
    return over(f, step(f, f->seed, (int64_t)floor(t), 0), pow(wave01(t), 1.3));
}

static struct rgb heartbeat(const struct frame *f, const struct spot *k)
{
    double r = from_origin(f, k) / f->scale, t = f->t - .1 * r, u = wrap(t), level = 0;
    for (int i = 0; i < 4; i++) {  /* two beats, and the tails of the previous two */
        double age = u - (i & 1 ? .3 : 0) + (i & 2 ? 1 : 0);
        if (age > 0)
            level += (i & 1 ? .6 : 1) * smooth(age / .07) * exp(-7 * age) * 1.6;
    }
    return over(f, step(f, f->seed, (int64_t)floor(t), 0), clamp(level, 0, 1) * exp(-.5 * r * r));
}

/* ---- patterns: nature ---- */

static struct rgb fire(const struct frame *f, const struct spot *k)
{
    double rows = height_of(f->stage) + 1, up = clamp((f->stage->bottom - k->y) / rows, 0, 1);
    double x = k->x / f->scale, y = (up - f->t) * rows / (1.5 * f->scale);
    double flame = .65 * noise(x, y, .4 * f->t, f->seed) +
                   .35 * noise(2.1 * x, 1.7 * y, .8 * f->t, ~f->seed);
    double tongue = .5 + noise(.6 * x, .7 * f->t, 0, f->seed + 9);  /* how high the fire reaches here */
    return ramp(f, 1.75 * flame + .28 - up * (2.1 - 1.3 * f->density) / tongue);
}

static struct rgb lava(const struct frame *f, const struct spot *k)
{
    int blobs = 3 + (int)(6 * f->density);
    double field = 0;
    for (int i = 0; i < blobs; i++) {
        uint64_t h = hash(f->seed, (uint64_t)i, 11);
        double speed = .6 + .8 * chance(h, 1, 0), size = f->scale * (.7 + .6 * chance(h, 2, 0));
        double x = f->stage->left + width_of(f->stage) * ((i + .5) / blobs + .06 * sin(2 * PI * (.37 * f->t * speed + unit(h))));
        double y = f->stage->cy + (.5 * height_of(f->stage) + .4 * size) * sin(2 * PI * (f->t * speed + chance(h, 3, 0)));
        field += exp(-((k->x - x) * (k->x - x) + 1.4 * (k->y - y) * (k->y - y)) / (size * size));
    }
    double edge = .06 + .5 * f->softness;
    return ramp(f, .85 * smooth((field - .5 + edge / 2) / edge) + .15 * clamp(field, 0, 1));
}

static struct rgb ocean(const struct frame *f, const struct spot *k)
{
    double x = k->x / f->scale;
    double swell = .55 * sin(2 * PI * (x - f->t)) + .3 * sin(2 * PI * (1.7 * x - 1.3 * f->t) + 1) +
                   .25 * sin(2 * PI * (.6 * x + .5 * f->t) + 2);
    double depth = k->y - (f->stage->top + 1.4 - 1.5 * swell), foam = .75 * clamp(.4 + swell, 0, 1) * bump(depth - .3, .5);
    double water = .72 - .72 * clamp(depth / height_of(f->stage), 0, 1) + .22 * (noise(1.6 * x + .8 * f->t, k->y, 1.2 * f->t, f->seed) - .5);
    return over(f, blend(ramp(f, clamp(water, 0, .8)), last_color(f), foam), smooth(depth + 1));
}

static struct rgb borealis(const struct frame *f, const struct spot *k)
{
    double x = k->x / f->scale, t = f->t;
    double fold = noise(x + 1.5 * noise(.6 * x, .8 * t, 0, f->seed + 1), 1.1 * t, .3 * k->y / f->scale, f->seed);
    double hem = f->stage->bottom - .3 - 2.6 * noise(1.4 * x + .5 * t, .7 * t, 0, f->seed + 2);
    double up = hem - k->y, streak = .75 + .5 * noise(1.1 * k->x, 1.5 * t, 0, f->seed + 3);
    return over(f, ramp(f, up / 4.2), smooth(2.6 * (fold - .27)) * streak * (up > 0 ? exp(-up / 5) : bump(up, .45)));
}

static struct rgb rain(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    double fall = height_of(f->stage) + 1 + 2 * f->scale;
    for (double i = floor(k->x) - 1; i <= floor(k->x) + 1; i++) {
        double t = f->t * (.7 + .6 * chance(f->seed, whole(i), 21)) + chance(f->seed, whole(i), 22);
        uint64_t drop = hash(f->seed, whole(i), whole(t) + 23);
        if (unit(drop) >= f->density)
            continue;
        double behind = f->stage->top - 1 + fall * wrap(t) - k->y, x = i + chance(drop, 1, 0);
        shine(&l, any(f, drop), 1.5 * bump(k->x - x, .45) * (behind > 0 ? exp(-behind / f->scale) : bump(behind, .4)));
    }
    return lit(f, l);
}

static struct rgb stars(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    for (double y = floor(k->y) - 1; y <= floor(k->y) + 2; y++)
        for (double x = floor(k->x) - 1; x <= floor(k->x) + 2; x++) {  /* one star at most near each node */
            if (hypot(k->x - x - .25, k->y - y - .25) > 1.6)
                continue;
            uint64_t id = node(f->e->offsets_seed, x, y);
            double t = f->t * (.7 + .6 * chance(id, 1, 41)) + unit(id);
            uint64_t h = hash(id, whole(t), 42);
            if (unit(h) < f->density)
                shine(&l, any(f, h), 1.3 * bump(hypot(k->x - x - .5 * chance(h, 2, 0), k->y - y - .5 * chance(h, 3, 0)), .4) * pow(wave01(t), 3) * (.45 + .55 * chance(h, 1, 0)));
        }
    return lit(f, l);
}

static void place_flies(struct frame *f)  /* once per stage, as finding them costs more than drawing them */
{
    f->flies = 3 + (int)(f->density * clamp(.12 * (width_of(f->stage) + 2) * (height_of(f->stage) + 2), 9, 60));
    f->flown = f->stage;
    for (int i = 0; i < f->flies; i++) {
        uint64_t h = hash(f->seed, (uint64_t)i, 51);
        double t = 2 * PI * f->t, a = .6 + chance(h, 1, 0), b = .6 + chance(h, 2, 0);
        f->fly[i] = (struct visible){
            .at.x = f->stage->cx + .35 * width_of(f->stage) * (sin(a * t + 6.3 * chance(h, 3, 0)) + .5 * sin(2.3 * b * t + 6.3 * unit(h))),
            .at.y = f->stage->cy + .4 * height_of(f->stage) * (sin(b * t + 6.3 * chance(h, 4, 0)) + .4 * sin(2.7 * a * t + 6.3 * chance(h, 5, 0))),
            .strength = 1.3 * pow(wave01(f->t * (2 + 2 * chance(h, 6, 0)) + chance(h, 7, 0)), 1.6), .id = h};
    }
}
static struct rgb fireflies(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    for (int i = 0; i < f->flies; i++)
        shine(&l, any(f, f->fly[i].id), f->fly[i].strength * bump(hypot(k->x - f->fly[i].at.x, k->y - f->fly[i].at.y), .5 * f->scale));
    return lit(f, l);
}

static struct rgb lightning(const struct frame *f, const struct spot *k)
{
    /* One bolt per cycle at most, with one soft rise and one decay, so it can never strobe. */
    double x = k->x / f->scale, level = 0;
    double cloud = .7 * noise(x + .6 * f->t, k->y / f->scale, .5 * f->t, f->seed) + .3 * noise(2 * x + f->t, k->y, .7 * f->t, ~f->seed);
    for (int i = 0; i < 2; i++) {
        double n = floor(f->t) - i;
        uint64_t h = hash(f->seed, whole(n), 61);
        double age = (f->t - n - .5 * chance(h, 1, 0)) * f->seconds;
        if (unit(h) >= f->density || age <= 0 || age > 3)
            continue;
        double at = f->stage->left + width_of(f->stage) * (.1 + .8 * chance(h, 2, 0));
        double path = at + 5 * (noise(.55 * k->y, 0, 0, h) - .5) + 1.2 * (chance(h, whole(k->y), 3) - .5);
        level += (bump(k->x - path, .55) + .38 * bump(k->x - at, 3.2)) * smooth(age / .07) * exp(-3.2 * clamp(age - .1, 0, 9));
    }
    return blend(ramp(f, 1.15 * (cloud - .25)), unpack(0xEAF0FF), clamp(level, 0, 1));
}

static struct rgb storm(const struct frame *f, const struct spot *k)  /* see storm.h */
{
    const double level = storm_light(&f->e->storm, &f->bolts, k->x, k->y);
    return over(f, ramp(f, level), level);
}

/* How far the light of a bolt may ripple, so that what is shown in these colors never changes by as much as counts as a flash. */
static double calm_ripple(const struct frame *f)
{
    enum { STEPS = 32 };
    double before[2] = {0}, steep = 1;
    for (int i = 0; i <= STEPS; i++) {
        const double level = pow((double)i / STEPS, 1 / 2.2);
        const struct judged now = judge(over(f, ramp(f, level), level));
        for (int n = 0; n < 2; n++) {
            steep = i ? fmax(steep, STEPS * fabs(now.value[n] - before[n]) * (n ? FLASH / RED : 1)) : steep;
            before[n] = now.value[n];
        }
    }
    return RIPPLE / steep;
}

/* ---- patterns: things that travel ---- */

static struct rgb scanner(const struct frame *f, const struct spot *k)
{
    const double s = clamp(along(f, k) / extent(f), -1, 1), q = f->mirror ? s : .5 + .5 * s;
    double t = 2 * f->t, u = wrap(t), tail = .03 + .3 * f->softness, n = floor(t);
    double here = whole(n) & 1 ? 1 - q : q, ahead = here - u;
    double now = ahead > 0 ? clamp(1 - ahead * extent(f) / (.5 * f->scale), 0, 1) : exp(ahead / tail);
    double past = exp(-(u + here) / tail);  /* since the previous pass went by, the other way */
    return over(f, step(f, f->seed, (int64_t)(now > past ? n : n - 1), 0), fmax(now, past));
}

static struct rgb comets(const struct frame *f, const struct spot *k)
{
    double s = along(f, k), p = (k->y - f->stage->cy) * f->c - (k->x - f->stage->cx) * f->s, half = extent(f) + 1;
    double side = fabs(f->c) * height_of(f->stage) / 2 + fabs(f->s) * width_of(f->stage) / 2;
    struct light l = {0};
    int count = 1 + (int)((3 + 2 * side) * f->density);  /* about as dense on a large desk as on one keyboard */
    for (int i = 0; i < count; i++) {
        double t = f->t * (.75 + .5 * chance(f->seed, (uint64_t)i, 71)) + chance(f->seed, (uint64_t)i, 72);
        uint64_t h = hash(f->seed, (uint64_t)i, whole(t) + 73);
        double behind = -half + (2 * half + 3 * f->scale) * wrap(t) - s, away = p - side * (2 * chance(h, 1, 0) - 1);
        shine(&l, any(f, h), 1.3 * bump(away, .5) * (behind > 0 ? exp(-behind / f->scale) : bump(behind, .4)));
    }
    return lit(f, l);
}

static struct rgb snake(const struct frame *f, const struct spot *k)
{
    const struct v4e *e = f->e;
    double wide = width_of(f->stage) + 1, rows = floor(height_of(f->stage) + .5) + 1, row = clamp(lane(f, k), 0, rows - 1);
    double place = row * wide + clamp(whole(row) & 1 ? f->stage->right + .5 - k->x : k->x - f->stage->left + .5, 0, wide);
    double total = rows * wide, behind = wrap(f->t - place / total) * total;
    if (behind > total - 1)
        return over(f, loop(f, 0), behind - total + 1);
    return behind < f->scale ? over(f, loop(f, .999 * behind / f->scale), smooth(4 * (1 - behind / f->scale))) : e->background;
}

static struct rgb traffic(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    double at = k->y - f->stage->top, near = floor(at + .5);
    for (double y = near - 1; y <= near + 1; y++) {  /* a light between two lanes sees both, so that no place is unlike the one beside it */
        double seen = smooth(1 - fabs(at - y));
        if (seen <= 0)
            continue;
        uint64_t row = whole(y);
        double way = row & 1 ? -1 : 1, speed = .75 + .5 * chance(f->seed, row, 81);
        double s = (way * (k->x - f->stage->cx) - f->t * speed * width_of(f->stage)) / (2.4 * f->scale) + chance(f->seed, row, 82);
        double u = wrap(s), level = u < .92 ? pow(u / .92, 3) : (1 - u) / .08;  /* the front is at u = 0.92 */
        uint64_t car = hash(f->seed, row, whole(s) + 83);
        shine(&l, any(f, car), seen * level * (unit(car) < .35 + .65 * f->density));
    }
    return lit(f, l);
}

static struct rgb helix(const struct frame *f, const struct spot *k)
{
    const struct v4e *e = f->e;
    double a = 2 * PI * (k->x / f->scale - f->t), high = .5 * height_of(f->stage) - .1;
    struct light l = {0};
    for (int i = 0; i < 2; i++) {
        double sign = i ? -1 : 1, front = .5 + .5 * sign * cos(a);
        shine(&l, loop(f, .5 * i + (e->look.count > 2 ? .15 * f->t : 0)),
              (.22 + .78 * front) * bump(k->y - f->stage->cy - sign * high * sin(a), .62));
    }
    return lit(f, l);
}

static struct rgb radar(const struct frame *f, const struct spot *k)
{
    double t = f->t - angle_of(f, k), behind = wrap(t), level = pow(1 - behind, 2 + 10 * (1 - f->softness));
    struct light l = {0};
    if (behind > .97)
        level = (behind - .97) / .03;  /* a soft front edge */
    shine(&l, ramp(f, .6 * behind), level);
    if (chance(k->id, whole(t), 91) < .16 * f->density)
        shine(&l, last_color(f), smooth(behind * 20) * pow(1 - behind, 1.5));
    return lit(f, l);
}

static struct rgb matrix(const struct frame *f, const struct spot *k)
{
    double best = 0, fall = height_of(f->stage) + 1 + 1.5 * f->scale;
    for (uint64_t i = 0; i < 2; i++) {  /* two streams per column */
        uint64_t column = hash(f->seed, whole(k->x), 101 + i);
        double t = f->t * (.55 + .9 * unit(column)) + chance(column, 1, 0);
        if (chance(column, whole(t), 2) >= f->density)
            continue;
        double behind = wrap(t) * fall - lane(f, k);  /* whole rows: glyphs light up in place */
        best = fmax(best, behind < 0 ? 0 : behind < 1 ? smooth(4 * behind) : .62 * exp(-(behind - 1) / f->scale));
    }
    double glyph = .8 * f->clock + unit(k->id), a = chance(k->id, whole(glyph), 5), b = chance(k->id, whole(glyph) + 1, 5);
    return over(f, ramp(f, best), clamp(3 * best, 0, 1) * (best > .7 ? 1 : .55 + .45 * (a + (b - a) * smooth(wrap(glyph)))));
}

/* ---- patterns: still ---- */

static struct rgb fixed(const struct frame *f, const struct spot *k)
{
    return any(f, hash(f->per_key ? k->led->id : f->seed, 1, 111));
}
static struct rgb zones(const struct frame *f, const struct spot *k)
{
    return f->e->color[(llabs(k->led->zone) + V4E_COLORS - 1) % V4E_COLORS % f->e->look.count];
}
static struct rgb map(const struct frame *f, const struct spot *k) { (void)k; return f->e->background; }
static struct rgb follow(const struct frame *f, const struct spot *k) { (void)k; return f->e->followed; }

/* What is worked out outside. Where it covers a light in part, amounts of light are mixed, as the picture's own pixels are. */
static double through_light(double below, double c, double t) { return pow(pow(below, 2.2) * (1 - t) + pow(c, 2.2) * t, 1 / 2.2); }
static struct rgb picture(const struct frame *f, const struct spot *k)
{
    const float *c = f->e->picture[k->led - f->e->led];
    const struct rgb b = f->e->background;
    if (!f->e->pictured || c[3] <= 0)
        return b;
    if (c[3] >= 1)
        return (struct rgb){c[0], c[1], c[2]};
    return (struct rgb){through_light(b.r, c[0], c[3]), through_light(b.g, c[1], c[3]), through_light(b.b, c[2], c[3])};
}

/* One day in f->seconds, and then the night stays. The sun rises at the left end of the desk, goes over the monitor in an arc and sets at the right end. What is above
 * the back edge of the desk is sky, all else is the sea before it: it mirrors the sky, and below a low sun a path of glitter. Low sun is red as its light goes a long way
 * through the air, the sky away from it is violet, and the last of it is green, as seen over a real sea. The colors are chosen by eye. All in mm. */
static struct rgb one_day(const struct frame *f, const struct spot *k)
{
    enum { DAWN = 2, SET = 91 };  /* percent of the day: when the sun comes up, and when it is gone */
    const struct v4e *e = f->e;
    const double x = k->at.x * KEY, back = e->desk[1], up = k->at.z * KEY, wide = e->desk[2] - e->desk[0];
    const double top = fmax(300, back - e->room.top * KEY), sky = up > 60 || (up > -20 && k->at.y * KEY < back + 80);  /* the rear edge is where both meet */
    const double now = 100 * clamp(f->t, 0, 1), way = (now - DAWN) / (SET - DAWN), high = sin(PI * clamp(way, -.5, 1.5)), east = e->desk[0] + wide * way, middle = e->desk[0] + wide / 2;
    const double day = smooth(high / .5), light = high > 0 ? .5 + .5 * smooth(high / .4) : .5 * exp(high * 9), late = way > .5 ? 1 : .8;
    const double side = exp(-fabs(x - east) / (.42 * wide)), e_ = sky ? clamp(up / top, 0, 1) : clamp((k->at.y * KEY - back) / (e->desk[3] - back), 0, 1);

    const struct rgb low = blend(unpack(0xFF3C0A), unpack(0xC81E50), clamp(-high * 4, 0, 1)), far_ = blend(unpack(0x5A1EA0), unpack(0x1E1478), clamp(-high * 3, 0, 1));
    const struct rgb dusk = dim(blend(low, far_, smooth(1.5 * e_ + .75 * (1 - side))), (.3 + .7 * side) * (1 - .35 * e_) * late);
    const struct rgb noon = dim(blend(unpack(0xFFD2A0), unpack(0xD2DCFF), e_), .42);
    struct rgb c = dim(blend(dusk, noon, day), light * (sky ? 1 : up < -20 ? .8 : .55));

    if (high > -.02) {
        const double size = .085 * wide, d = hypot(x - east, sky ? up - top * 1.05 * high : 0), red = smooth(high / .4), there = smooth((high + .02) / .27);
        const struct rgb sun = blend(unpack(0xFF5A0A), unpack(0xFFE1B4), red);
        double glow = bump(d, size) + .3 * exp(-d / (2.2 * size)), disc = bump(d, 1.6 * size);
        if (!sky)  /* the path on the water comes from below the sun to the viewer, who sits in the middle, gets wider on its way, and breaks up into moving sparks where the keys are */
            glow = up > -20 ? (1 - red) * bump(x - middle - (east - middle) * (1 - e_), size * (.5 + .9 * e_)) * (.35 + .65 * smooth(1.6 * noise(k->x * .9, k->y * 1.4, f->clock * .04, 7) - .3)) : .4 * bump(x - east, size), disc = glow;
        glow = clamp(glow * there * (sky ? .9 : 1), 0, 1);
        c = (struct rgb){c.r + sun.r * glow - c.r * sun.r * glow, c.g + sun.g * glow - c.g * sun.g * glow, c.b + sun.b * glow - c.b * sun.b * glow};
        const double green = way > .5 ? .62 * bump(high - .11, .06) * smooth((high + .02) / .1) * disc : 0;  /* for two minutes of an hour */
        c = (struct rgb){c.r + (.08 - c.r) * green, c.g + (1 - c.g) * green, c.b + (.3 - c.b) * green};
    }
    /* The night: a last blue on the wall, and one star after the other on the sea */
    const double night = smooth((now - SET) / (100 - SET)), keep = sky || up < -20 ? 0 : .18 * (1 - night);  /* keys can be read all day */
    c = (struct rgb){fmax(c.r, .035 * night + keep), fmax(c.g, .045 * night + .7 * keep), fmax(c.b, (sky ? .2 : .1) * night + .6 * keep)};
    const double star = chance(k->id, 8, 0);
    if (!sky && up > -20 && star < .2) {
        const double lit = smooth((now - SET - 5 - 15 * star) / 2) * (.35 + .65 * chance(k->id, 9, 0));
        c = blend(c, unpack(star < .06 ? 0xFFD2A0 : 0xDCE6FF), lit);
    }
    return c;
}

/* ---- patterns: typing ---- */

#define EACH_TOUCH(f, p) for (const struct visible *p = (f)->touch; p < (f)->touch + (f)->touches; p++)
static double away(const struct visible *p, const struct spot *k) { return apart(k->at, p->at); }

/* With "room", a ring goes on to the farthest light. There it still has half its strength, and it burns out behind
 * its front instead of everywhere at once, or it would be gone long before. */
static double since(const struct frame *f, const struct visible *p, double r) { return f->room > 0 ? fmax(0, p->age - r / f->speed) : p->age; }
static double faint(const struct frame *f, double r) { return f->room > 0 ? exp2(-r / f->room) : 1; }

static struct rgb drop(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    const double echo = f->e->look.value[V4E_ECHO];
    EACH_TOUCH(f, p) {
        double u = p->age / f->seconds, r = away(p, k), d = r - f->scale * u;
        const double level = p->strength * (bump(d, f->thick) + echo * bump(d + 3.75 * f->thick, .875 * f->thick));
        if (level > .001)  /* most rings are elsewhere: nothing more to work out */
            shine(&l, any(f, p->id), level * (f->room > 0 ? faint(f, r) : pow(1 - u, 1.4)));
    }
    l.sum = (struct rgb){fmin(1, l.sum.r), fmin(1, l.sum.g), fmin(1, l.sum.b)};  /* here it burns out, as it always did */
    return lit(f, l);
}

static struct rgb glow(const struct frame *f, const struct spot *k)
{
    const struct visible *best = NULL;
    double level = 0;
    EACH_TOUCH(f, p) {
        double now = p->strength * pow(1 - p->age / f->seconds, 1.5) * bump(away(p, k), f->scale);
        if (now > level) {
            level = now;
            best = p;
        }
    }
    return best ? over(f, any(f, best->id), level) : f->e->background;
}

static struct rgb ripple(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    const double crests = f->e->look.value[V4E_CRESTS];
    EACH_TOUCH(f, p) {
        double r = away(p, k), n = (f->speed * p->age - r) / f->thick;  /* crests that have passed by */
        if ((r < f->scale || f->room > 0) && n > 0 && n < crests)
            shine(&l, loop(f, r / f->scale + unit(p->id)), f->intensity * f->strength * p->strength *
                  pow(wave01(n), 1 + 6 * f->sharp) * pow(.75, floor(n)) *
                  (f->room > 0 ? faint(f, r) : 1 - r / f->scale) * exp(-since(f, p, r) / f->decay));
    }
    return lit(f, l);
}

static struct rgb shockwave(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    EACH_TOUCH(f, p) {
        /* The front starts at the set speed and slows down as it nears its full size. */
        double r = away(p, k), age = since(f, p, r), edge = .15 + 1.2 * (1 - f->sharp);
        double inside = (f->room > 0 ? f->speed * p->age : f->scale * (1 - exp(-f->speed * p->age / f->scale))) - r;
        if (inside < -1.6 * edge)  /* not there yet: bump() is 0 from 4 widths on */
            continue;
        double level = inside > 0 ? .5 + .5 * exp(-inside / f->thick) : bump(inside, .4 * edge);
        const double left = f->intensity * f->strength * p->strength * level * faint(f, r) * exp(-age / f->decay);
        if (left > .001)
            shine(&l, ramp(f, .45 * age / f->decay + .25 * clamp(inside / f->scale, 0, 1)), left);
    }
    return lit(f, l);
}

static struct rgb cross(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    EACH_TOUCH(f, p) {
        double u = p->age / f->seconds, r = away(p, k), high = k->at.z - p->at.z;
        const double line = fmax(bump(hypot(k->at.y - p->at.y, high), .3), bump(hypot(k->at.x - p->at.x, high), .42));
        shine(&l, any(f, p->id), p->strength * line * smooth(1 + 40 * u - r) * exp(-r / f->scale) * pow(1 - u, 1.6));
    }
    return lit(f, l);
}

static struct rgb sparks(const struct frame *f, const struct spot *k)
{
    struct light l = {0};
    EACH_TOUCH(f, p) {
        double u = p->age / f->seconds, r = away(p, k);
        if (r > f->scale + 2)
            continue;
        shine(&l, f->e->color[0], p->strength * bump(r, .5) * pow(1 - u, 4));
        for (uint64_t i = 0; i < 9; i++) {
            uint64_t h = hash(p->id, i, 121);
            double a = 2 * PI * ((double)i + .7 * unit(h)) / 9, far = f->scale * (.45 + .55 * chance(h, 1, 0)) * (1 - pow(1 - u, 2.5));
            shine(&l, any(f, h), p->strength * pow(1 - u, 1.3) *
                  bump(hypot(hypot(k->at.x - p->at.x - far * cos(a), k->at.y - p->at.y - far * sin(a)), k->at.z - p->at.z), .55));
        }
    }
    return lit(f, l);
}

static double cooled(const struct led *k, double clock, double half_life)
{
    return k->heat * exp2(-fmax(0, clock - k->heated) / half_life);
}
static struct rgb heat(const struct frame *f, const struct spot *k)
{
    double sum = 0;
    for (int i = 0; i < f->e->hots; i++) {
        const struct led *o = &f->e->led[f->e->hot[i]];
        double r = apart(k->at, o->at);
        if (r < 4 * f->scale)
            sum += cooled(o, f->clock, f->seconds) * bump(r, f->scale);
    }
    return ramp(f, 1 - exp(-.22 * sum));
}

/* ---- patterns: the mouse pointer ---- */

#include "pointer.h"

/* ---- water ----
 *
 * The damped 2D wave equation, h'' = c^2 lap(h) + v lap(h'), then faded evenly by exp(-t / decay),
 * on a square grid. Velocity first, then height (symplectic), so energy cannot creep up. Around the
 * desk waves fade faster the farther out they are, like on a beach, and the last cells let them pass
 * as if the water went on (their slope is speed / c there), so an open edge sends almost nothing back.
 *
 * An edge is a step in how hard the water is to move and, equally, how strongly it pulls back: waves
 * travel as fast on both sides, but a step by the factor q = (1 - R) / (1 + R) sends the part R back,
 * whatever their length. R = 1 is a wall.
 *
 * Stability. With k the largest eigenvalue of the Laplacian (8 / cell^2, at most 12 beside a step),
 * A = v dt k and B = (c dt)^2 k, the solver is stable while B < 4 - 2A. set_water() picks dt to
 * keep 2A + B <= 3.
 *
 * Waves are not dispersive: at 19 mm between LEDs real water's different speeds for short and long
 * waves look like a slower wave with one more crest, and "speed" would no longer be one number.
 */

/* The grid covers the desk and no more, whatever stands in the room. Beyond it nothing is in a wave's way, so there
 * the height is worked out instead: every drop sends out one ring, its height falls with the root of the distance,
 * and rings add up. Drops off the desk come in the same way. */

/* A little past the desk's edge the beach takes nothing yet, and a little above or below the water is as good as on it. */
static int on_grid(const struct v4e *e, struct v4e_place p)
{
    const double x = p.x, y = p.y;
    const double more = .25 * BEACH * e->water.length;
    return x >= e->desk[0] - more && x <= e->desk[2] + more && y >= e->desk[1] - more && y <= e->desk[3] + more && fabs(p.z) <= .25 * e->water.length;
}

/* Which part of a line, 0 to 1, lies over the desk. Returns 0 if none does. */
static double over_desk(const double *desk, double x0, double y0, double x1, double y1, double *enters)
{
    const double from[2] = {x0, y0}, way[2] = {x1 - x0, y1 - y0};
    double in = 0, out = 1;
    *enters = 0;
    for (int n = 0; n < 2; n++) {
        if (fabs(way[n]) < 1e-9 && (from[n] < desk[n] || from[n] > desk[n + 2]))
            return 0;
        if (fabs(way[n]) >= 1e-9) {
            const double a = (desk[n] - from[n]) / way[n], b = (desk[n + 2] - from[n]) / way[n];
            in = fmax(in, fmin(a, b));
            out = fmin(out, fmax(a, b));
        }
    }
    *enters = in;
    return fmax(0, out - in);
}

static double drop_push(const struct water *w, double age);

/* What passes by is the push, spread out behind the front as 1 / sqrt(time), as every wave from a point in two
 * dimensions is, and blurred by the drop's own size. */
static void draw_profile(struct water *w)
{
    double sharp[PROFILE + 1];
    for (int n = 0; n <= PROFILE; n++) {
        sharp[n] = 0;
        for (double a = .01; a * a < (double)n / FINE; a += .02)  /* a is the root of the time since the push */
            sharp[n] += .04 * drop_push(w, ((double)n / FINE - a * a) * w->length / w->speed);
    }
    for (int row = 0; row < BLURS; row++) {
        const double wide = FINE * sqrt(1 / 25. + row * BLUR), scale = sqrt(.5) * exp(-.5 * pow(2 * PI / 5, 2));
        double part[2 * LEAD + 1], weight = 0;
        for (int m = 0; m <= 2 * LEAD; m++)
            weight += part[m] = bump(m - LEAD, wide);
        for (int n = 0; n <= PROFILE; n++) {
            double sum = 0;
            for (int m = 0; m <= 2 * LEAD; m++) {
                const int at = n + m - 2 * LEAD;
                sum += at >= 0 && at <= PROFILE ? part[m] * sharp[at] : 0;
            }
            w->profile[row][n] = sum / weight / scale;
        }
    }
    w->profile_crests = w->crests;
}

static double ring_height(const struct frame *f, struct v4e_place to, int everything)
{
    const struct v4e *e = f->e;
    const struct water *w = &e->water;
    double sum = 0;
    for (uint64_t n = w->gone; n < w->drops; n++) {
        const struct distant *d = &w->drop[n % DROPS];
        if (d->inside && !everything)
            continue;
        const double r = apart(to, d->at), at = ((f->clock - d->start) * w->speed - r) / w->length * FINE + LEAD;
        if (!(at > 0 && at < PROFILE))
            continue;
        /* With "room", water beyond the desk takes only half of a wave on its way to the farthest light. */
        double enters;
        const double part = over_desk(e->desk, d->at.x, d->at.y, to.x, to.y, &enters);
        const double from = f->room > 0 ? r * enters : 0, wet = f->room > 0 ? r * part : r;
        const double spread = wet / w->speed * w->visc / (w->length * w->length) / BLUR, row = fmin(spread, BLURS - 1.001);
        const double *p = w->profile[(int)row] + (int)at, *q = w->profile[(int)row + 1] + (int)at, u = at - floor(at), v = row - floor(row);
        double h = d->height * sqrt(fmax(130, from) / fmax(130, from + wet)) * exp(-wet / w->speed / w->decay - (spread - row) * BLUR * 2 * PI * PI) *
                   exp2(-(r - wet) / fmax(2000, e->reach));
        if (part > 0 && part < 1)
            h *= w->through;
        sum += h * ((1 - v) * (p[0] + u * (p[1] - p[0])) + v * (q[0] + u * (q[1] - q[0])));
    }
    return sum;
}

static void look_far(struct v4e *e)  /* forgets drops that have passed every light */
{
    struct water *w = &e->water;
    const double *t = e->desk, half = hypot(t[2] - t[0], t[3] - t[1]) / 2;
    if (w->drops - w->gone > DROPS)
        w->gone = w->drops - DROPS;
    for (; w->gone < w->drops; w->gone++) {
        const struct distant *d = &w->drop[w->gone % DROPS];
        const double way = apart(d->at, (struct v4e_place){(t[0] + t[2]) / 2, (t[1] + t[3]) / 2, 0}) + half + e->reach;
        if ((e->clock - d->start) * w->speed < way + PROFILE * w->length / FINE)
            break;
    }
    w->coming = 0;
    for (uint64_t n = w->gone; n < w->drops; n++)
        w->coming += !w->drop[n % DROPS].inside;
}

static int cell_at(const struct water *w, int i, int j) { return j * w->nx + i; }

static double sample(const struct water *w, const float *field, double x, double y)
{
    double a = x / w->cell - w->ox - .5, b = y / w->cell - w->oy - .5, sum = 0;
    int i = (int)clamp(a, 0, w->nx - 2), j = (int)clamp(b, 0, w->ny - 2);
    const double u = clamp(a - i, 0, 1), v = clamp(b - j, 0, 1);
    for (int n = 0; n < 4; n++)
        sum += (double)field[cell_at(w, i + (n & 1), j + (n >> 1))] * (n & 1 ? u : 1 - u) * (n & 2 ? v : 1 - v);
    return sum;
}

static double height_at(const struct water *w, double x, double y, double clock)
{
    return sample(w, w->height, x, y) + clamp(clock - w->clock, 0, TICK) * sample(w, w->rate, x, y);
}

/* Lay the grid over the desk and `around` waves more: `cells` per wave, but none under `least` mm, and larger ones if the desk
 * needs more than there is room for, `fewest` per wave. The waves that are there stay where they are. */
static void place_water(struct v4e *e, double thick, double least, double cells, double fewest, double around)
{
    struct water *w = &e->water, old = {.ox = w->ox, .oy = w->oy, .nx = w->nx, .ny = w->ny, .cell = w->cell};
    double cell = fmax(least, thick / cells), beach, wide, high;
    for (;; cell *= 1.05) {
        w->length = fmax(thick, fewest * cell);  /* shorter waves would lag on this grid */
        beach = around * w->length;
        wide = e->desk[2] - e->desk[0] + 2 * beach;
        high = e->desk[3] - e->desk[1] + 2 * beach;
        if ((wide / cell + 3) * (high / cell + 3) <= CELLS)
            break;
    }
    w->ox = (int)floor((e->desk[0] - beach) / cell);
    w->oy = (int)floor((e->desk[1] - beach) / cell);
    w->nx = (int)(wide / cell) + 2;
    w->ny = (int)(high / cell) + 2;
    w->cell = cell;
    if (cell == old.cell && old.ox == w->ox && old.oy == w->oy && old.nx == w->nx && old.ny == w->ny)
        return;
    float *const field[2] = {w->height, w->rate};
    for (int n = 0; n < 2; n++) {
        for (int j = 0; j < w->ny; j++)
            for (int i = 0; i < w->nx; i++)
                w->push[cell_at(w, i, j)] = !old.nx || !w->awake ? 0 :
                    (float)sample(&old, field[n], (w->ox + i + .5) * cell, (w->oy + j + .5) * cell);
        memcpy(field[n], w->push, sizeof w->push);
    }
    for (int i = 0; i < SOURCES; i++) {
        w->source[i].left += old.ox - w->ox;
        w->source[i].top += old.oy - w->oy;
        if (cell != old.cell)
            w->source[i].force = 0;
    }
}

static void mark_devices(struct v4e *e, int bodies)
{
    struct water *w = &e->water;
    for (int n = 0; n < e->device_count; n++) {
        const struct v4e_device *d = &e->device[n];
        if (bodies && !e->body[n])
            continue;
        double c = cos(d->angle * PI / 180), s = sin(d->angle * PI / 180), r = hypot(d->width, d->height) / 2;
        int i0 = (int)clamp((d->x - r) / w->cell - w->ox, 0, w->nx - 1), i1 = (int)clamp((d->x + r) / w->cell - w->ox + 1, 0, w->nx - 1);
        int j0 = (int)clamp((d->y - r) / w->cell - w->oy, 0, w->ny - 1), j1 = (int)clamp((d->y + r) / w->cell - w->oy + 1, 0, w->ny - 1);
        for (int j = j0; j <= j1; j++)
            for (int i = i0; i <= i1; i++) {
                double x = (w->ox + i + .5) * w->cell - d->x, y = (w->oy + j + .5) * w->cell - d->y;
                if (fabs(x * c + y * s) <= d->width / 2 && fabs(y * c - x * s) <= d->height / 2)
                    w->inside[cell_at(w, i, j)]++;
            }
    }
}

/* ---- swell: water that rolls in from one side ----
 *
 * The same equation and the same solver, with three things around it:
 *   - a line outside the desk goes up and down all the time and sends straight waves;
 *   - a wall along that side of the desk, `gaps` openings in it, each .84 of a wave wide and `scale` apart. Behind them the waves spread out
 *     and meet: bright lanes where the ways from two openings differ by whole waves, dark ones at half a wave (Young's two slits);
 *   - devices are shallow water: h'' = div(c^2 grad h) with c = sqrt(g depth), so waves are slower and shorter in there, bend at the outline
 *     (Snell's law), and part of them comes back. This is the linear shallow water equation, not a drawing of it.
 * A face between two cells lets through as much as their harmonic mean, which keeps the flow the same on both sides of it. */
static void set_swell(struct v4e *e)
{
    struct water *w = &e->water;
    const double *v = e->look.value, c = cos(v[V4E_DIRECTION] * PI / 180), s = sin(v[V4E_DIRECTION] * PI / 180);
    const double mx = (e->desk[0] + e->desk[2]) / 2, my = (e->desk[1] + e->desk[3]) / 2, wave = w->length, k = 2 * PI / wave, wide = wave / 8;
    const double half = (fabs(c) * (e->desk[2] - e->desk[0]) + fabs(s) * (e->desk[3] - e->desk[1])) / 2;
    const double slow = 1 - .5 * v[V4E_SLOW], least = fmin(1, 7 * w->cell / wave);  /* shorter waves would lag on this grid */
    const int gaps = (int)v[V4E_GAPS];
    if (slow < 1)
        mark_devices(e, 1);
    float *const speed2 = w->push;
    w->line = 0;
    for (int n = 0; n < w->nx * w->ny; n++) {
        const double x = (w->ox + n % w->nx + .5) * w->cell - mx, y = (w->oy + n / w->nx + .5) * w->cell - my;
        const double in = x * c + y * s + half, side = y * c - x * s;  /* in: mm past the edge where the waves come in */
        const double opening = clamp(floor(side / v[V4E_SCALE] + gaps / 2.), 0, gaps - 1) - (gaps - 1) / 2.;
        const int wall = gaps > 0 && in < -.6 * w->cell && in > -2.2 * w->cell && fabs(side - opening * v[V4E_SCALE]) > .42 * wave;
        speed2[n] = wall ? 0 : (float)pow(fmax(least, pow(slow, w->inside[n])), 2);
        const double push = bump(in + 2.2 * w->cell + .75 * wave, wide);
        w->line_at[w->line] = n;
        w->roll[w->line] = (float)push;
        w->line += push > 0;
    }
    for (int n = 0; n < w->nx * w->ny; n++)
        for (int way = 0; way < 2; way++) {
            float *const face = (way ? w->down : w->right) + n;
            if (*face > 0) {
                const float a = speed2[n], b = speed2[n + (way ? w->nx : 1)];
                *face = a > 0 && b > 0 ? 2 * a * b / (a + b) : 0;
            }
        }
    /* A line that pushes with f sin(wt) sends waves f / (2 c w) high to both sides. What comes through an opening is weaker. */
    w->swell = v[V4E_SWELL] * (gaps ? 3 : 1.1) * 2 * w->speed * w->speed * k / (wide * sqrt(2 * PI) * exp(-.5 * k * k * wide * wide));
}

static void set_water(struct v4e *e)  /* after the look or the layout changed */
{
    struct water *w = &e->water;
    const double *v = e->look.value;
    const int edges = (int)v[V4E_EDGES];
    const double back = edges == V4E_OPEN ? 0 : v[V4E_REFLECTION], step = back < 1 ? (1 - back) / (1 + back) : 1;
    place_water(e, v[V4E_THICKNESS], 8, 14, 7, BEACH);
    w->speed = v[V4E_SPEED];
    w->decay = v[V4E_DECAY];
    w->crests = (int)v[V4E_CRESTS];
    w->visc = 2000 * v[V4E_DAMPING];
    w->through = edges == V4E_DESK_EDGE ? 1 - back : 1;
    if (w->profile_crests != w->crests)
        draw_profile(w);
    for (w->parts = 1; w->parts < 1000; w->parts++) {
        double dt = TICK / w->parts, k = (step < 1 ? 12 : 8) / (w->cell * w->cell);
        if (2 * w->visc * dt * k + w->speed * dt * w->speed * dt * k <= 3)
            break;
    }
    const double dt = TICK / w->parts, beach = BEACH * w->length;
    for (int j = 0; j < w->ny; j++)
        for (int i = 0; i < w->nx; i++) {
            const int n = cell_at(w, i, j);
            double x = (w->ox + i + .5) * w->cell, y = (w->oy + j + .5) * w->cell;
            double out = hypot(fmax(0, fmax(e->desk[0] - x, x - e->desk[2])), fmax(0, fmax(e->desk[1] - y, y - e->desk[3]))) / beach;
            w->inside[n] = edges == V4E_DESK_EDGE && out <= 0;
            w->keep[n] = (float)exp(-(1.8 * w->speed / beach * out * out + 1 / w->decay) * dt);
        }
    if (edges == V4E_DEVICE_EDGES)
        mark_devices(e, 0);
    double weight[4];
    for (int n = 0; n < 4; n++)
        weight[n] = pow(step, -n);
    for (int n = 0; n < w->nx * w->ny; n++) {
        const int here = w->inside[n] < 3 ? w->inside[n] : 3;
        for (int way = 0; way < 2; way++) {
            const int next = n + (way ? w->nx : 1), at = way ? n / w->nx : n % w->nx, last = at == 0 || at >= (way ? w->ny : w->nx) - 2;
            const int there = last ? here : w->inside[next] < 3 ? w->inside[next] : 3;
            (way ? w->down : w->right)[n] = (float)(last || (back >= 1 && here != there) ? 0 :
                                                    2 * weight[here] * weight[there] / (weight[here] + weight[there]));
        }
        const int i = n % w->nx, j = n / w->nx, ends = (i == 1) + (i == w->nx - 2) + (j == 1) + (j == w->ny - 2);
        w->ease[n] = (float)(1 / weight[here]);
        w->pass[n] = (float)(1 / (1 + ends * w->speed * dt / w->cell));
    }
    w->swell = 0;
    if (v[V4E_SWELL] > 0)
        set_swell(e);
}

/* One solver step. The outermost ring stays at rest; no water flows to it. */
static void water_step(struct water *restrict w, float dt)
{
    const int nx = w->nx, ny = w->ny;
    const float c2 = (float)(w->speed * w->speed / (w->cell * w->cell)) * dt, visc = (float)(w->visc / (w->cell * w->cell)) * dt;
    const float tiny = 1e-18f;  /* added and taken away again: rounds what is too small to matter to zero */
    for (int n = 0; n < nx * ny; n++)
        w->push[n] = c2 * w->height[n] + visc * w->rate[n];
    for (int j = 1; j < ny - 1; j++) {
        const float *restrict p = w->push + j * nx, *restrict right = w->right + j * nx, *restrict down = w->down + j * nx;
        const float *restrict keep = w->keep + j * nx, *restrict ease = w->ease + j * nx, *restrict pass = w->pass + j * nx;
        float *restrict rate = w->rate + j * nx, *restrict height = w->height + j * nx;
        for (int i = 1; i < nx - 1; i++) {
            float flow = right[i] * (p[i + 1] - p[i]) - right[i - 1] * (p[i] - p[i - 1]) +
                         down[i] * (p[i + nx] - p[i]) - down[i - nx] * (p[i] - p[i - nx]);
            float fresh = (rate[i] + flow * ease[i]) * pass[i];
            rate[i] = (fresh * keep[i] + tiny) - tiny;
            height[i] = ((height[i] + dt * fresh) * keep[i] + tiny) - tiny;
        }
    }
}

/* A drop pushes the water up and down once per crest, starting and ending gently. Its whole push
 * adds up to nothing, so it leaves waves and no dent. */
static double drop_push(const struct water *w, double age)
{
    double turns = age * w->speed / w->length;
    if (turns <= 0 || turns >= w->crests)
        return 0;
    return sin(2 * PI * turns) * smooth(2 * turns) * smooth(2 * (w->crests - turns));
}

/* Something touches the water. Strength 1 makes crests about 1 high, 130 mm away. */
static void water_drop(struct water *w, double x, double y, double strength, double clock)
{
    struct source *s = &w->source[w->source_next];
    const double k = 2 * PI / w->length, size = w->length / 5, i = x / w->cell - w->ox - .5, j = y / w->cell - w->oy - .5;
    const int reach = (int)clamp(3 * size / w->cell + 1, 1, FOOT / 2 - 1);
    w->source_next = (w->source_next + 1) % SOURCES;
    if (!w->awake)
        w->clock = floor(clock / TICK) * TICK;
    w->awake = 1;
    *s = (struct source){.start = fmax(clock, w->clock), .fresh = 1, .left = (int)floor(i) - reach + 1,
                         .top = (int)floor(j) - reach + 1, .wide = 2 * reach, .high = 2 * reach};
    /* From the far field of a point source, sqrt(2 / (pi k r)) / 4 per unit of push. */
    s->drop = (int)((w->drops - 1) % DROPS);
    s->force = strength * 4 * w->speed * w->speed * sqrt(PI * k * 130 / 2) / (2 * PI * size * size * exp(-k * k * size * size / 2));
    for (int n = 0; n < s->wide; n++) {
        s->across[n] = (float)bump((s->left + n - i) * w->cell, size);
        s->down[n] = (float)bump((s->top + n - j) * w->cell, size);
    }
}

static double roughness(const struct water *w)  /* the root mean square height, on the desk and around it */
{
    double sum = 0;
    for (int n = 0; n < w->nx * w->ny; n++)
        sum += (double)(w->height[n] * w->height[n]);
    return sqrt(sum / (w->nx * w->ny));
}

static void water_tick(struct water *w)
{
    const double dt = TICK / w->parts;
    for (struct source *s = w->source; s < w->source + SOURCES; s++)
        if (s->fresh && s->start <= w->clock + TICK) {
            /* Rough water takes less from each drop, so typing without a pause settles instead of growing. */
            double rough = roughness(w) / ROUGH;
            s->force /= 1 + rough * rough;
            w->drop[s->drop].height /= 1 + rough * rough;
            s->fresh = 0;
        }
    for (int part = 0; part < w->parts; part++) {
        for (struct source *s = w->source; s < w->source + SOURCES; s++) {
            const double push = s->force > 0 ? drop_push(w, w->clock + (part + .5) * dt - s->start) * s->force * dt : 0;
            for (int b = 0; b < s->high && fabs(push) > 0; b++)
                for (int a = 0; a < s->wide; a++) {
                    int i = s->left + a, j = s->top + b;
                    if (i > 0 && j > 0 && i < w->nx - 1 && j < w->ny - 1)
                        w->rate[cell_at(w, i, j)] += (float)push * s->across[a] * s->down[b];
                }
        }
        if (w->swell > 0) {
            const float push = (float)(w->swell * dt * sin(2 * PI * wrap((w->clock + (part + .5) * dt) * w->speed / w->length)));
            for (int n = 0; n < w->line; n++)
                w->rate[w->line_at[n]] += push * w->roll[n];
        }
        water_step(w, (float)dt);
    }
    w->clock += TICK;
}

static void water_run(struct water *w, double clock)
{
    const double gap = clock - w->clock - CATCH_UP;
    int busy = w->swell > 0;
    if (!w->awake && !busy)
        return;
    if (!w->awake) {
        w->awake = 1;
        w->clock = floor(clock / TICK) * TICK;
        return;
    }
    if (gap > 0) {
        const float left = (float)exp(-gap / w->decay);
        for (int n = 0; n < w->nx * w->ny; n++) {
            w->height[n] *= left;
            w->rate[n] *= left;
        }
        for (int i = 0; i < SOURCES; i++)
            w->source[i].start += gap;
        w->clock += gap;
    }
    while (w->clock + TICK <= clock)
        water_tick(w);
    for (struct source *s = w->source; s < w->source + SOURCES; s++) {
        if (s->force > 0 && (w->clock - s->start) * w->speed > w->crests * w->length)
            s->force = 0;
        busy |= s->force > 0;
    }
    if (!busy && roughness(w) < 1e-4) {  /* flat again: nothing to compute until the next touch */
        memset(w->height, 0, sizeof w->height);
        memset(w->rate, 0, sizeof w->rate);
        w->awake = 0;
    }
}

static void splash(struct v4e *e, struct v4e_place at, double strength, double clock)
{
    struct water *w = &e->water;
    const int inside = on_grid(e, at);
    strength *= e->look.value[V4E_STRENGTH];
    if (!(strength > 0))
        return;
    w->drop[w->drops++ % DROPS] = (struct distant){at, clock, strength, inside};
    if (inside)
        water_drop(w, at.x, at.y, strength, clock);
}

static struct rgb water(const struct frame *f, const struct spot *k)
{
    const struct v4e *e = f->e;
    const int by = (int)e->look.value[V4E_COLOR_BY];
    const struct v4e_place at = {k->at.x * KEY, k->at.y * KEY, k->at.z * KEY};
    const int near = on_grid(e, at);
    double h = near && e->water.awake ? height_at(&e->water, at.x, at.y, f->clock) : 0;
    if (!near || e->water.coming)
        h += ring_height(f, at, !near);
    h *= .65;                            /* one drop's crest stays below full, so that two that meet stand out */
    h /= sqrt(sqrt(1 + h * h * h * h));  /* never above 1, and nearly unchanged up to 0.7 */
    const double size = pow(fabs(h), .7 + 3.3 * f->sharp), level = sqrt(clamp(size * f->intensity, 0, 1));
    if (h <= 0)
        return dim(e->background, 1 - .8 * clamp(-h * f->intensity, 0, 1));
    if (by == V4E_BY_HEIGHT)
        return over(f, ramp(f, level * level), level);
    if (by == V4E_BY_POSITION)
        return over(f, ramp(f, (k->x - e->all.left) / width_of(&e->all)), level);
    const struct visible *best = NULL;  /* whose wave is this? the touch whose ring is nearest */
    double nearest = 1e9;
    EACH_TOUCH(f, p) {
        double miss = fabs(away(p, k) - f->speed * p->age + .5 * f->thick * e->water.crests);
        if (miss < nearest) {
            nearest = miss;
            best = p;
        }
    }
    return over(f, !best ? e->color[0] : by == V4E_BY_PRESS ? any(f, best->id) : ramp(f, best->age / (2 * f->decay)), level);
}

/* ---- a medium that catches fire ----
 *
 * Waves of another kind, as in a dish of the Belousov-Zhabotinsky reaction, in heart muscle or in a burning meadow that grows again: each
 * place waits, fires when a neighbor does, and then needs a rest. So a wave never weakens on its way, two that meet put each other out as
 * behind each of them nothing is left to burn, and the end of a broken one curls up into a spiral that turns by itself. The model is
 *     u' = u (1 - u) (u - (v + b) / a) / eps + lap(u),    v' = u - v
 * with its own half-implicit step, which keeps u from 0 to 1 at any step length: D. Barkley, "A model for fast computer simulation of waves
 * in excitable media", Physica D 49 (1991) 61-70. A Laplacian over nine cells makes rings round.
 *
 * Every grid here has the same cells and steps in the model's own units, so its waves are always the same ones, and FRONT and PULSE turn
 * them into the mm/s and mm that were asked for. Both were measured on this grid. With finer ones the front comes to 3.72 without v, where the
 * formula for such fronts, (1 - 2 b / a) / sqrt(2 eps), says 3.76. tests/fields_check.py measures all that again.
 *
 * The fields of the water serve: height or push is u, by `flip`, and the other the u before, rate is v; the list of drops holds presses. */
#define FIRE_A .75f
#define FIRE_B .03f
#define FIRE_EPS .03f
#define FIRE_CELL .6
#define FIRE_STEP .03
#define FRONT 2.815  /* speed of a wave, in units */
#define PULSE 3.87   /* and its thickness, where u is above a half */

static int medium_step(int nx, int ny, const float *restrict u, float *restrict v, float *restrict next, float h, float dt)
{
    const float spread = dt / (6 * h * h), quick = dt / FIRE_EPS, tiny = 1e-12f;  /* tiny: as in water_step() */
    int alight = 0;
    for (int j = 1; j < ny - 1; j++) {
        const float *restrict c = u + j * nx, *restrict a = c - nx, *restrict b = c + nx;
        float *restrict to = next + j * nx, *restrict rest = v + j * nx;
        for (int i = 1; i < nx - 1; i++) {
            const float now = c[i], over_ = now - (rest[i] + FIRE_B) / FIRE_A;
            const float around = 4 * (c[i - 1] + c[i + 1] + a[i] + b[i]) + a[i - 1] + a[i + 1] + b[i - 1] + b[i + 1] - 20 * now;
            const float up = quick * now * .5f * (over_ + fabsf(over_)), down = quick * (1 - now) * .5f * (over_ - fabsf(over_));  /* one of them is 0 */
            const float fresh = (now + up) / (1 + up - down) + spread * around;
            to[i] = (fresh + tiny) - tiny;
            rest[i] = (rest[i] + dt * (now - rest[i]) + tiny) - tiny;
            alight += fresh > .5f;
        }
        to[0] = to[1];  /* nothing flows over the edge */
        to[nx - 1] = to[nx - 2];
    }
    memcpy(next, next + nx, (size_t)nx * sizeof *next);
    memcpy(next + (ny - 1) * nx, next + (ny - 2) * nx, (size_t)nx * sizeof *next);
    return alight;
}

static void set_medium(struct v4e *e)
{
    struct water *w = &e->water;
    const int old[4] = {w->ox, w->oy, w->nx, w->ny};
    const double cell = w->cell;
    for (int n = 0; w->flip && n < CELLS; n++) {
        const float u = w->push[n];
        w->push[n] = w->height[n];
        w->height[n] = u;
    }
    w->flip = 0;
    place_water(e, e->look.value[V4E_THICKNESS], 5, PULSE / FIRE_CELL, PULSE / FIRE_CELL, 0);
    if (memcmp(old, (int[4]){w->ox, w->oy, w->nx, w->ny}, sizeof old) || cell < w->cell || cell > w->cell)
        memcpy(w->push, w->height, sizeof w->push);
    w->speed = e->look.value[V4E_SPEED];
    w->tick = FIRE_STEP * FRONT * w->length / PULSE / w->speed;
}

static void ignite(struct water *w, struct v4e_place at)  /* smaller spots would go out */
{
    const double radius = 1.9 * w->length / PULSE;
    float *u = w->flip ? w->push : w->height;
    for (int n = 0; n < w->nx * w->ny; n++) {
        const double x = (w->ox + n % w->nx + .5) * w->cell, y = (w->oy + n / w->nx + .5) * w->cell;
        u[n] = fmaxf(u[n], (float)clamp((radius - hypot(x - at.x, y - at.y)) / w->cell + .5, 0, 1));
    }
}

/* A piece of a wave with one end in the open, and the tired ground behind it: it will curl up. */
static void tear(struct v4e *e, uint64_t id)
{
    struct water *w = &e->water;
    const double unit_ = w->length / PULSE, turn = 2 * PI * chance(id, 1, 0), c = cos(turn), s = sin(turn);
    const double mx = e->desk[0] + (e->desk[2] - e->desk[0]) * (.2 + .6 * chance(id, 2, 0)), my = e->desk[1] + (e->desk[3] - e->desk[1]) * (.2 + .6 * chance(id, 3, 0));
    float *u = w->flip ? w->push : w->height;
    for (int n = 0; n < w->nx * w->ny; n++) {
        const double x = (w->ox + n % w->nx + .5) * w->cell - mx, y = (w->oy + n / w->nx + .5) * w->cell - my, a = (x * c + y * s) / unit_;
        if (y * c - x * s < 0 || a < -10 || a > 3)
            continue;
        if (a > 0)
            u[n] = 1;
        else
            w->rate[n] = fmaxf(w->rate[n], (float)(.5 * (1 + a / 10)));
    }
}

/* Presses are kept in a list until the step they belong to, so that it does not matter in which picture they came. */
static void keep_touch(struct water *w, struct v4e_place at, double strength, double clock)
{
    w->drop[w->drops++ % DROPS] = (struct distant){at, clock, strength, 1};
    if (w->drops - w->gone > DROPS)
        w->gone = w->drops - DROPS;
}
static struct distant *next_touch(struct water *w, double clock)  /* one that is due, or NULL. Strength 0: it is done */
{
    while (w->gone < w->drops && w->drop[w->gone % DROPS].height <= 0)
        w->gone++;
    for (uint64_t n = w->gone; n < w->drops; n++)
        if (w->drop[n % DROPS].height > 0 && w->drop[n % DROPS].start <= clock)
            return &w->drop[n % DROPS];
    return NULL;
}

static void medium_run(struct v4e *e)
{
    struct water *w = &e->water;
    const int alone = e->look.value[V4E_DENSITY] > 0;  /* it starts by itself, and again whenever it went out */
    struct distant *d;
    if (!w->awake) {
        if (!alone && !next_touch(w, e->clock))
            return;
        w->awake = 1;
        w->clock = floor(e->previous / w->tick) * w->tick;
        w->still = alone ? -1e9 : w->clock;
    }
    if (e->clock - w->clock > CATCH_UP) {  /* it stands still for the rest of the gap */
        const double gap = ceil((e->clock - w->clock - CATCH_UP) / w->tick) * w->tick;
        w->clock += gap;
        w->still += gap;
    }
    for (; w->clock < e->clock; w->clock += w->tick) {  /* one step ahead: chemical() shows what is between two */
        while ((d = next_touch(w, w->clock))) {
            ignite(w, d->at);
            d->height = 0;
        }
        const uint64_t seed = (uint64_t)e->look.value[V4E_SEED];
        for (int n = 0; alone && w->clock - w->still > 1 && n < 1 + (int)(4 * e->look.value[V4E_DENSITY]); n++)
            tear(e, hash(seed, whole(w->clock), 161 + (uint64_t)n));
        if (alone && w->clock - w->still > 1)
            w->still = w->clock;
        if (medium_step(w->nx, w->ny, w->flip ? w->push : w->height, w->rate, w->flip ? w->height : w->push, FIRE_CELL, FIRE_STEP))
            w->still = w->clock;
        w->flip = !w->flip;
    }
    if (!alone && !next_touch(w, INFINITY) && w->clock - w->still > 9 / FIRE_STEP * w->tick) {  /* rested everywhere */
        memset(w->height, 0, sizeof w->height);
        memset(w->push, 0, sizeof w->push);
        memset(w->rate, 0, sizeof w->rate);
        w->awake = w->flip = 0;
    }
}

static struct rgb chemical(const struct frame *f, const struct spot *k)
{
    const struct water *w = &f->e->water;
    const double x = k->x * KEY, y = k->y * KEY, late = clamp((w->clock - f->clock) / w->tick, 0, 1);
    if (!w->awake)
        return f->e->background;
    const double u = (1 - late) * sample(w, w->flip ? w->push : w->height, x, y) + late * sample(w, w->flip ? w->height : w->push, x, y);
    const double level = clamp(.85 * u + .25 * sample(w, w->rate, x, y), 0, 1);
    return over(f, ramp(f, level), smooth(2.5 * level));
}

/* ---- marbles ----
 *
 * Discs that roll on the desk: Newton's laws in steps of 1/240 s, velocity first. Two that touch get the impulse that keeps their momentum and
 * gives back BOUNCE of the speed at which they met, along the line between them; their mass goes with their area. They lose speed evenly
 * over `decay`, and at most half a radius of way passes in one step, so none goes through another or through a wall. Without weight each one hangs
 * on a spring at a place of its own, spread evenly over the desk, and comes back after a press; with weight all roll to the front. What is not
 * simulated: spin, and a pile is only pushed apart, not in exact balance. */
#define BOUNCE .85
#define THROW 420.0      /* mm/s that a press gives a marble beside it */
#define PULL 1000.0      /* mm/s^2 at full weight: a gentle slope */
#define SPRING 15.0      /* 1/s^2: there and back in 1.6 s */
#define MARBLE_TICK (1 / 240.)

static void collide(struct marble *a, struct marble *b, double bounce)
{
    const double x = b->x - a->x, y = b->y - a->y, far = hypot(x, y), deep = a->r + b->r - far;
    if (!(deep > 0) || far < 1e-6)
        return;
    const double nx = x / far, ny = y / far, ma = a->r * a->r, mb = b->r * b->r, part = mb / (ma + mb);
    const double meet = (a->right - b->right) * nx + (a->down - b->down) * ny, push = meet > 0 ? (1 + bounce) * meet : 0;
    a->right -= push * part * nx;
    a->down -= push * part * ny;
    b->right += push * (1 - part) * nx;
    b->down += push * (1 - part) * ny;
    a->x -= deep * part * nx;
    a->y -= deep * part * ny;
    b->x += deep * (1 - part) * nx;
    b->y += deep * (1 - part) * ny;
}

/* From a surface whose normal is (nx, ny), `deep` mm inside it. */
static void bounce_off(struct marble *b, double nx, double ny, double deep)
{
    const double meet = -(b->right * nx + b->down * ny);
    if (!(deep > 0))
        return;
    b->x += deep * nx;
    b->y += deep * ny;
    if (meet > 0) {
        b->right += (1 + BOUNCE) * meet * nx;
        b->down += (1 + BOUNCE) * meet * ny;
    }
}

static void meet_device(struct marble *b, const struct v4e_device *d)  /* its outline is a wall for those inside and those outside */
{
    const double c = cos(d->angle * PI / 180), s = sin(d->angle * PI / 180), x = b->x - d->x, y = b->y - d->y;
    const double p = x * c + y * s, q = y * c - x * s, w = d->width / 2, h = d->height / 2;
    if (fmin(w, h) < 2 * b->r)
        return;
    if (fabs(p) < w && fabs(q) < h) {
        const double sp = p < 0 ? -1 : 1, sq = q < 0 ? -1 : 1;
        bounce_off(b, -sp * c, -sp * s, fabs(p) + b->r - w);
        bounce_off(b, sq * s, -sq * c, fabs(q) + b->r - h);
        return;
    }
    const double u = p - clamp(p, -w, w), v = q - clamp(q, -h, h), far = hypot(u, v);
    if (far > 1e-6 && far < b->r)
        bounce_off(b, (u * c - v * s) / far, (u * s + v * c) / far, b->r - far);
}

static void set_marbles(struct v4e *e)
{
    struct marbles *m = &e->marbles;
    const double *v = e->look.value, *t = e->desk, r = v[V4E_SCALE] / 2;
    const uint64_t seed = (uint64_t)v[V4E_SEED];
    const double spacing = fmax(r * sqrt(PI / (.05 + .35 * v[V4E_DENSITY])), sqrt(1.1 * (t[2] - t[0] + 2 * r) * (t[3] - t[1] + 2 * r) / MARBLES));
    if (!m->count)
        m->clock = floor(e->clock / MARBLE_TICK) * MARBLE_TICK;
    if (seed != m->seed || spacing < m->spacing || spacing > m->spacing)
        m->count = 0;
    if (!m->count || memcmp(t, m->desk, sizeof m->desk)) {  /* their places belong to the desk, so on a larger one those that are there stay */
        int count = 0;
        for (int i = 0; i < m->count; i++) {
            const struct marble b = m->ball[i];
            if (b.home_x >= t[0] && b.home_x < t[2] && b.home_y >= t[1] && b.home_y < t[3])
                m->ball[count++] = b;
        }
        const int kept = count;
        for (double j = floor(t[1] / spacing); j * spacing < t[3]; j++)
            for (double i = floor(t[0] / spacing); i * spacing < t[2]; i++) {
                const uint64_t id = hash(hash(seed, whole(i), 171), whole(j), 172);
                const double x = (i + .2 + .6 * chance(id, 1, 0)) * spacing, y = (j + .2 + .6 * chance(id, 2, 0)) * spacing;
                int known = x < t[0] || x >= t[2] || y < t[1] || y >= t[3] || count == MARBLES;
                for (int n = 0; n < kept && !known; n++)
                    known = m->ball[n].id == id;
                if (!known)
                    m->ball[count++] = (struct marble){.x = x, .y = y, .home_x = x, .home_y = y, .id = id};
            }
        m->count = count;
        m->seed = seed;
        m->spacing = spacing;
        memcpy(m->desk, t, sizeof m->desk);
    }
    for (int i = 0; i < m->count; i++)
        m->ball[i].r = r * (.8 + .4 * chance(m->ball[i].id, 5, 0));
}

static void marbles_tick(struct v4e *e)
{
    struct marbles *m = &e->marbles;
    const double *v = e->look.value, *t = e->desk, slower = exp(-MARBLE_TICK / v[V4E_DECAY]);
    const double spring = v[V4E_WEIGHT] > 0 ? 0 : SPRING, wide = 1.2 * v[V4E_SCALE];  /* wide: no two are farther apart when they touch */
    const int walls = (int)v[V4E_EDGES];
    struct distant *d;
    while ((d = next_touch(&e->water, m->clock))) {
        for (struct marble *b = m->ball; b < m->ball + m->count; b++) {
            const double x = b->x - d->at.x, y = b->y - d->at.y, far = hypot(x, y) + 1, speed = THROW * d->height * exp(-far / 70);
            b->right += speed * x / far;
            b->down += speed * y / far;
        }
        d->height = 0;
    }
    for (struct marble *b = m->ball; b < m->ball + m->count; b++) {
        const double most = .5 * b->r / MARBLE_TICK, speed = hypot(b->right, b->down), k = speed > most ? most / speed * slower : slower;
        b->right = b->right * k + spring * (b->home_x - b->x) * MARBLE_TICK;
        b->down = b->down * k + (PULL * v[V4E_WEIGHT] + spring * (b->home_y - b->y)) * MARBLE_TICK;
        b->x += b->right * MARBLE_TICK;
        b->y += b->down * MARBLE_TICK;
        for (int n = 0; walls == V4E_DEVICE_EDGES && n < e->device_count; n++)
            if (e->body[n])
                meet_device(b, &e->device[n]);
    }
    for (int i = 1; i < m->count; i++) {  /* from left to right: hardly any change from one step to the next */
        const struct marble b = m->ball[i];
        int j = i;
        for (; j > 0 && m->ball[j - 1].x > b.x; j--)
            m->ball[j] = m->ball[j - 1];
        m->ball[j] = b;
    }
    for (int i = 0; i < m->count; i++)
        for (int j = i + 1; j < m->count && m->ball[j].x - m->ball[i].x < wide; j++)
            collide(m->ball + i, m->ball + j, BOUNCE);
    for (struct marble *b = m->ball; b < m->ball + m->count; b++)
        if (walls == V4E_OPEN) {  /* out on one side and in again on the other */
            const double wide = t[2] - t[0] + 6 * b->r, high = t[3] - t[1] + 6 * b->r;
            b->x = t[0] - 3 * b->r + wide * wrap((b->x - t[0] + 3 * b->r) / wide);
            b->y = t[1] - 3 * b->r + high * wrap((b->y - t[1] + 3 * b->r) / high);
        } else {
            bounce_off(b, 1, 0, t[0] + b->r - b->x);
            bounce_off(b, -1, 0, b->x + b->r - t[2]);
            bounce_off(b, 0, 1, t[1] + b->r - b->y);
            bounce_off(b, 0, -1, b->y + b->r - t[3]);
        }
    m->clock += MARBLE_TICK;
}

static void marbles_run(struct v4e *e)
{
    struct marbles *m = &e->marbles;
    m->clock += fmax(0, ceil((e->clock - m->clock - CATCH_UP) / MARBLE_TICK)) * MARBLE_TICK;  /* they stand still for the rest of a gap */
    while (m->clock + MARBLE_TICK <= e->clock)
        marbles_tick(e);
}

static struct rgb marbles(const struct frame *f, const struct spot *k)
{
    const struct marbles *m = &f->e->marbles;
    const double x = k->x * KEY, y = k->y * KEY, since_ = clamp(f->clock - m->clock, 0, MARBLE_TICK);
    const double wide = 4 * .6 * f->e->look.value[V4E_SCALE];  /* the light of the largest ends here, with room for one step */
    struct light l = {0};
    int from = 0;
    for (int to = m->count; from < to;) {
        const int half = (from + to) / 2;
        if (m->ball[half].x < x - wide)
            from = half + 1;
        else
            to = half;
    }
    for (const struct marble *b = m->ball + from; b < m->ball + m->count && b->x < x + wide; b++) {
        const double dx = x - b->x - since_ * b->right, dy = y - b->y - since_ * b->down;
        if (dx * dx + dy * dy < 14 * b->r * b->r)
            shine(&l, any(f, b->id), 1.1 * bump(hypot(dx, dy), b->r));
    }
    return lit(f, l);
}

/* ---- sound ----
 *
 * Levels become bars in four steps: take away the noise floor, raise quiet music to full height by
 * its recent peak, rise with the attack time and fall with the release time. What is below the
 * floor is zero before any gain, so silence and hiss stay dark. */

static void hear(struct v4e *e, double step)
{
    struct sound *s = &e->sound;
    const double *v = e->look.value;
    const double floor_ = fmin(.95, v[V4E_FLOOR]), up = v[V4E_ATTACK] > 0 ? 1 - exp(-step / v[V4E_ATTACK]) : 1;
    const double down = v[V4E_RELEASE] > 0 ? exp(-step / v[V4E_RELEASE]) : 0;
    double loudest = 0, target[BARS + 1], before[BARS + 1];
    for (int i = 0; i <= BARS; i++) {
        before[i] = i < BARS ? s->bar[i] : s->bass;
        const double raw = i < BARS ? s->raw[i] : s->raw_bass;  /* 0 to 1 stands for 68 decibels */
        target[i] = raw > 0 ? clamp((raw + v[V4E_GAIN] / 68 - floor_) / (1 - floor_), 0, 1) : 0;
        loudest = fmax(loudest, target[i]);
    }
    s->peak = fmax(loudest, s->peak * exp(-step / 6));
    const double gain = 1 + v[V4E_AUTO_GAIN] * (1 / fmax(.3, s->peak) - 1);
    for (int i = 0; i <= BARS; i++) {
        double *level = i < BARS ? &s->bar[i] : &s->bass, to = clamp(target[i] * gain, 0, 1);
        *level = to > *level ? *level + (to - *level) * up : fmax(to, *level * down);
    }
    if (e->clock - s->written > HISTORY / HISTORY_RATE)
        s->written = e->clock - HISTORY / HISTORY_RATE;
    for (; s->written + 1 / HISTORY_RATE <= e->clock; s->written += 1 / HISTORY_RATE, s->entries++) {
        const double u = step > 0 ? clamp(1 - (e->clock - s->written - 1 / HISTORY_RATE) / (step * e->tempo), 0, 1) : 1;
        for (int i = 0; i <= BARS; i++) {
            const double now = i < BARS ? s->bar[i] : s->bass;
            s->history[s->entries % HISTORY][i] = (float)(now > before[i] ? before[i] : before[i] + (now - before[i]) * u);  /* a rise starts now */
        }
    }
}

/* The level a bar had `ago` seconds ago. Bar number BARS is the bass. */
static double heard(const struct frame *f, int bar, double ago)
{
    const struct sound *s = &f->e->sound;
    const double since = f->clock - s->written, back = (clamp(ago, 0, HISTORY / HISTORY_RATE - .1) - since) * HISTORY_RATE, u = wrap(back);
    const double now = bar < BARS ? s->bar[bar] : s->bass;
    if (back <= 0) {  /* newer than the newest entry */
        const double last = s->entries > 0 ? s->history[(s->entries - 1) % HISTORY][bar] : 0;
        return since > 0 ? now + (last - now) * clamp(ago, 0, since) / since : now;
    }
    const int64_t n = s->entries - 1 - (int64_t)floor(back);
    if (n < 1)
        return 0;
    return s->history[n % HISTORY][bar] * (1 - u) + s->history[(n - 1) % HISTORY][bar] * u;
}

/* Beats: a level that jumps above its own recent average. Each one drops something in the water,
 * low notes to the left and high ones to the right. */
static void drop_beats(struct v4e *e, double step)
{
    struct sound *s = &e->sound;
    const double least = .08 + .4 * (1 - e->look.value[V4E_SENSITIVITY]);
    for (int i = 0; i < 3; i++) {
        double now = i ? 0 : s->bass;
        for (int bar = i * 7; i && bar < i * 7 + 8; bar++)
            now = fmax(now, s->bar[bar]);
        if (now - s->slow[i] > least && e->clock - s->last[i] > .24 * e->tempo) {
            uint64_t h = hash(s->beats++, (uint64_t)i, 141);
            s->last[i] = e->clock;
            splash(e, (struct v4e_place){e->desk[0] + (e->desk[2] - e->desk[0]) * (i + .2 + .6 * unit(h)) / 3,
                                         e->desk[1] + (e->desk[3] - e->desk[1]) * chance(h, 1, 0), 0},
                   (i ? .9 : 1.6) * clamp(now, .3, 1), e->clock);
        }
        s->slow[i] += (now - s->slow[i]) * (1 - exp(-step / .35));
    }
}

static struct rgb bars(const struct frame *f, const struct spot *k)
{
    const struct v4e *e = f->e;
    double up = clamp(f->stage->bottom - k->y, 0, height_of(f->stage)), x = (k->x - f->stage->left + .5) / (width_of(f->stage) + 1);
    return over(f, ramp(f, up / height_of(f->stage)),
                clamp(e->sound.bar[(int)clamp(x * BARS + 1e-9, 0, BARS - 1)] * (height_of(f->stage) + 1) - up, 0, 1));
}
static struct rgb center(const struct frame *f, const struct spot *k)
{
    const struct v4e *e = f->e;
    double out = fabs(k->x - f->stage->cx) / (width_of(f->stage) / 2 + .5), high = .5 * height_of(f->stage) + 1;
    return over(f, ramp(f, out), clamp(e->sound.bar[(int)clamp(out * BARS, 0, BARS - 1)] * high - fabs(k->y - f->stage->cy), 0, 1));
}
static struct rgb pulse(const struct frame *f, const struct spot *k)
{
    const struct v4e *e = f->e;
    double r = from_origin(f, k) / (hypot(width_of(f->stage), height_of(f->stage)) / 2 + 1), size = pow(e->sound.bass, 1.4);
    return over(f, ramp(f, r / fmax(.2, size)), smooth((1.15 * size - r) / .25) * (.35 + .65 * size));
}
static struct rgb rings(const struct frame *f, const struct spot *k)
{
    double r = from_origin(f, k), level = pow(heard(f, BARS, r / f->speed), 1 + 3 * f->sharp) * (f->room > 0 ? faint(f, r) : exp(-r / f->scale)) * f->intensity;
    return over(f, ramp(f, level), smooth(2.5 * level));
}
static struct rgb waterfall(const struct frame *f, const struct spot *k)
{
    double x = (k->x - f->stage->left + .5) / (width_of(f->stage) + 1), up = fmax(0, f->stage->bottom - k->y);
    double level = heard(f, (int)clamp(x * BARS, 0, BARS - 1), fmin(3.9, up / f->speed)) * (1 - .35 * clamp(up / (height_of(f->stage) + 1), 0, 1));
    return over(f, ramp(f, level), smooth(2.5 * level));
}
static struct rgb notes(const struct frame *f, const struct spot *k)
{
    uint64_t note = hash(k->led->id, 7, 131) % BARS;
    return over(f, loop(f, (double)note / BARS), pow(f->e->sound.bar[note], 1.5));
}

#include "games.h"
#include "scenes.h"
#include "strips.h"
#define MUSICAL_PATTERNS
#include "music.h"

/* ---- the table ---- */

#define R(id, low, high, standard) [V4E_##id] = {low, high, standard}
#define SECONDS(low, high, standard) R(SECONDS, low, high, standard)
#define SCALE(low, high, standard) R(SCALE, low, high, standard)
#define DIRECTION(standard) R(DIRECTION, 0, 360, standard)
#define PART(id, standard) R(id, 0, 1, standard)
#define BACKGROUND(standard) R(BACKGROUND, 0, 0xFFFFFF, standard)
#define SEED R(SEED, 0, 999999, 0)
#define ROOM(standard) PART(ROOM, standard)
#define DESK PART(SPREAD, 0)      /* the whole desk is one picture, and each light shows what is at its place, unless asked otherwise */
#define ORIGIN R(ORIGIN_X, 0, 1, .5), R(ORIGIN_Y, 0, 1, .5)
#define WATER(speed, thick, crests) R(SPEED, 100, 2000, speed), R(THICKNESS, 60, 400, thick), R(CRESTS, 1, 6, crests), R(SHARPNESS, 0, 1, .15), \
              R(STRENGTH, .1, 3, 1), R(DAMPING, 0, 1, .03), R(DECAY, .2, 20, 2.5), R(INTENSITY, 0, 2, 1), \
              R(EDGES, 0, 2, V4E_OPEN), R(REFLECTION, 0, 1, .8), R(COLOR_BY, 0, 3, V4E_BY_HEIGHT), ROOM(1)
#define SOUND(attack, release) R(GAIN, -18, 30, 0), R(ATTACK, 0, 1, attack), R(RELEASE, 0, 3, release), R(FLOOR, 0, .9, .12), PART(AUTO_GAIN, 1)
#define WORLD(last, first) R(VIEW, 0, last, first), LIFE
#define LIFE DESK, R(PACE, .25, 3, 1), PART(DENSITY, .5), R(HOUR, 0, NIGHT, ANY_HOUR), R(WEATHER, 0, RAINY, ANY_WEATHER), SEED
#define HEARD PART(SENSITIVITY, .6), BACKGROUND(0)
#define COUNT(...) (sizeof (uint32_t[]){__VA_ARGS__} / sizeof(uint32_t))
#define COLORS(...) COUNT(__VA_ARGS__), {__VA_ARGS__}, 0
#define RAINBOW COLORS(0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF)

static const struct v4e_parameter PARAMETERS[V4E_PARAMETERS] = {
    [V4E_SECONDS] = {"seconds", "Duration", "s", V4E_NUMBER},
    [V4E_DIRECTION] = {"direction", "Direction", "degrees", V4E_NUMBER},  /* 0 is right, 90 toward the user */
    [V4E_SCALE] = {"scale", "Size", "mm", V4E_NUMBER},
    [V4E_DENSITY] = {"density", "Amount", "", V4E_NUMBER},
    [V4E_SOFTNESS] = {"softness", "Softness", "", V4E_NUMBER},
    [V4E_RANDOMNESS] = {"randomness", "Random color order", "", V4E_NUMBER},
    [V4E_ECHO] = {"echo", "Second ring", "", V4E_NUMBER},
    [V4E_PER_KEY] = {"per_key", "Each light on its own", "", V4E_SWITCH},
    [V4E_REVERSE] = {"reverse", "Reverse", "", V4E_SWITCH},
    [V4E_MIRROR] = {"mirror", "Mirror at the center", "", V4E_SWITCH},
    [V4E_SPREAD] = {"spread", "Lay out on", "The whole desk|Each device", V4E_CHOICE},
    [V4E_ORIGIN_X] = {"origin_x", "Center, left to right", "", V4E_NUMBER},
    [V4E_ORIGIN_Y] = {"origin_y", "Center, back to front", "", V4E_NUMBER},
    [V4E_SPEED] = {"speed", "Speed", "mm/s", V4E_NUMBER},
    [V4E_THICKNESS] = {"thickness", "Wave thickness", "mm", V4E_NUMBER},
    [V4E_CRESTS] = {"crests", "Crests per drop", "", V4E_WHOLE},
    [V4E_SHARPNESS] = {"sharpness", "Crest sharpness", "", V4E_NUMBER},
    [V4E_STRENGTH] = {"strength", "Press strength", "", V4E_NUMBER},
    [V4E_DAMPING] = {"damping", "Damping of short waves", "", V4E_NUMBER},
    [V4E_DECAY] = {"decay", "Decay time", "s", V4E_NUMBER},
    [V4E_INTENSITY] = {"intensity", "Brightness of crests", "", V4E_NUMBER},
    [V4E_EDGES] = {"edges", "Waves end at", "Nothing|The desk edge|Device edges", V4E_CHOICE},
    [V4E_REFLECTION] = {"reflection", "Edge reflection", "", V4E_NUMBER},
    [V4E_COLOR_BY] = {"color_by", "Color by", "Height|Age|Position|Key press", V4E_CHOICE},
    [V4E_GAIN] = {"gain", "Gain", "dB", V4E_NUMBER},
    [V4E_ATTACK] = {"attack", "Attack", "s", V4E_NUMBER},
    [V4E_RELEASE] = {"release", "Release", "s", V4E_NUMBER},
    [V4E_FLOOR] = {"floor", "Noise floor", "", V4E_NUMBER},
    [V4E_AUTO_GAIN] = {"auto_gain", "Automatic gain", "", V4E_NUMBER},
    [V4E_SENSITIVITY] = {"sensitivity", "Beat sensitivity", "", V4E_NUMBER},
    [V4E_BACKGROUND] = {"background", "Background", "", V4E_COLOR},
    [V4E_SEED] = {"seed", "Variation", "", V4E_WHOLE},
    [V4E_WEIGHT] = {"weight", "Weight", "", V4E_NUMBER},  /* pulls to the front of the desk */
    [V4E_SWELL] = {"swell", "Height of the swell", "", V4E_NUMBER},
    [V4E_GAPS] = {"gaps", "Openings in the wall", "", V4E_WHOLE},
    [V4E_SLOW] = {"slow", "Slower under devices", "", V4E_NUMBER},
    [V4E_TRAIL] = {"trail", "Trail", "s", V4E_NUMBER},
    [V4E_REST] = {"rest", "Brightness at rest", "", V4E_NUMBER},
    [V4E_ROOM] = {"room", "Go on through the room", "", V4E_SWITCH},  /* matters only with lights off the desk */
    [V4E_KIND] = {"kind", "Kind of lightning", "A mix|Forked|Flickering|Thick and slow|Crawling along|Inside the cloud|Upward", V4E_CHOICE},
    [V4E_EVERY] = {"every", "Time between bolts", "s", V4E_NUMBER},
    [V4E_BRANCHES] = {"branches", "Branches", "", V4E_NUMBER},
    [V4E_BOLT] = {"bolt", "Thickness of a bolt", "mm", V4E_NUMBER},
    [V4E_STRIKES] = {"strikes", "Bolts come", "By themselves and where you press|By themselves|Only where you press", V4E_CHOICE},
    [V4E_VIEW] = {"view", "Seen from", "Above|The side|Behind", V4E_CHOICE},
    [V4E_PACE] = {"pace", "Speed", "times", V4E_NUMBER},
    [V4E_HOUR] = {"hour", "Time of day", "It passes|Morning|Day|Evening|Night", V4E_CHOICE},
    [V4E_WEATHER] = {"weather", "Weather", "It changes|Dry|Rain", V4E_CHOICE},
    [V4E_PAINT] = {"car_color", "Color of the car", "", V4E_COLOR},
    [V4E_SHOWS] = {"shows", "Which screen", "Each where it stands|1, from the left|2|3|4", V4E_CHOICE},
    [V4E_DEPTH] = {"depth", "Depth of the edge", "", V4E_NUMBER},  /* how far into the picture the lights look, as a share of its height */
    [V4E_SMOOTH] = {"smooth", "Calm", "", V4E_NUMBER},
    [V4E_VIVID] = {"vivid", "Strength of the colors", "", V4E_NUMBER},
    [V4E_GLOW] = {"glow", "Light when the screen is black", "", V4E_NUMBER},
    [V4E_HEADING] = {"heading", "Moves", "Left to right|Bottom to top|Back to front|Turned", V4E_CHOICE},  /* the last one by direction and tilt */
    [V4E_TILT] = {"tilt", "Tilt upward", "°", V4E_WHOLE},
    [V4E_TRAVEL] = {"travel", "Way", "One way|There and back|Two that meet|Two in a row", V4E_CHOICE},
    [V4E_COUNT] = {"count", "How many", "", V4E_WHOLE},
    [V4E_AXIS] = {"axis", "Turns", "Flat over the desk|Upright, like a wheel", V4E_CHOICE},
    [V4E_MINUTES] = {"minutes", "Time", "min", V4E_WHOLE},
    [V4E_PRESSES] = {"presses", "Keys until it is full", "", V4E_WHOLE},
    [V4E_EASE] = {"ease", "Time for a sudden change", "s", V4E_NUMBER},
    [V4E_BALANCE] = {"balance", "Brightness of the gray", "", V4E_NUMBER},  /* against the color beside it */
    [V4E_SKY] = {"sky", "Sky", "As outside|Sunrise|Day|Sunset|Moonlight", V4E_CHOICE},
    [V4E_KEEP] = {"keep", "Keep the last songs", "", V4E_SWITCH},
    [V4E_PLACE] = {"place", "Set out from", "Another each day|A glacier|A deep forest|A desert at night|The ocean floor|A city from the air", V4E_CHOICE},
    [V4E_CALLS] = {"calls", "Time between two calls", "s", V4E_NUMBER},
    [V4E_NATURE] = {"nature", "How it is with you", "As it grows|Shy|Curious|At home", V4E_CHOICE},
    [V4E_COMPANY] = {"company", "A second one", "When it comes by itself|Never|From the start", V4E_CHOICE},
    [V4E_LASTS] = {"lasts", "Length of the dream", "min", V4E_WHOLE},
    [V4E_AFTER] = {"after_rest", "Begins after a rest of", "min", V4E_WHOLE},
    [V4E_NIGHTS] = {"nights", "It dreams", "When it is dark outside|At any hour", V4E_CHOICE},
    [V4E_DAWN] = {"dawn", "Tomorrow's dawn", "At the end of the dream|Also when the sun rises", V4E_CHOICE},
    [V4E_LIGHT] = {"light", "Brightness", "", V4E_NUMBER},
};

/* Order is the pattern's number while running. Save names, not numbers. */
enum { ENDLESS = 1,  /* goes on beyond the desk; others show there what they show at its edge */
       MOVING = 2,    /* narrow things pass by, so one light over several places shows one of them: their mean would hide it */
       TOUCHED = 4, /* what passes comes from a press, a beat or a drop, so such a light shows it wherever it touches it first */
       PLAYED = 8,  /* a game: it has a course that goes on from frame to frame, see games.h */
       MUSICAL = 16,  /* shows what v4e_music() tells, see music.h */
       TILED = 32,    /* a picture made for a keyboard. Over the whole desk it stands side by side, from the first keyboard on: larger, it would fall between the devices */
       SCENE = 64,     /* see scenes.h: SCENE + 128 times which world */
       ALONG = 1 << 16, /* goes by mm, those that its plane or its lights have moved, see strips.h. Reversed it goes the other way and not back in time */
       SWEPT = 1 << 17 };
static const struct entry { struct v4e_pattern info; draw *draw; int how; } PATTERNS[] = {
    {{"sync", "Together", "Every light moves through the colors together.", 0, V4E_LOOP, RAINBOW,
      {SECONDS(.5, 60, 11)}}, sync, 0},
    {{"drift", "Drift", "Every place fades between random colors on its own clock.", 0, V4E_ANY, RAINBOW,
      {SECONDS(.5, 60, 7.5), PART(RANDOMNESS, 1), SEED}}, drift, ENDLESS},
    {{"cycle", "Cycle", "Every place goes through the colors from its own starting point.", 0, V4E_LOOP, RAINBOW,
      {SECONDS(.5, 60, 7.5), PART(RANDOMNESS, 0), SEED}}, cycle, ENDLESS},
    {{"steps", "Steps", "Lights hold a color, then change all at once.", 0, V4E_ANY, RAINBOW,
      {SECONDS(.5, 60, 2), PART(SOFTNESS, .33), PART(RANDOMNESS, 1), PART(PER_KEY, 1), SEED}}, steps, ENDLESS},
    {{"fixed", "Mosaic", "Every place keeps one random color.", 0, V4E_ANY, RAINBOW, {PART(PER_KEY, 1), SEED}}, fixed, ENDLESS},

    {{"wave", "Wave", "The colors roll across the desk in any direction.", 0, V4E_LOOP, RAINBOW,
      {DESK, SECONDS(1, 60, 6), DIRECTION(0), SCALE(100, 2000, 500), PART(MIRROR, 0)}}, wave, ENDLESS | MOVING},
    {{"radial", "Rings", "Circles of color spread from one point.", 0, V4E_LOOP, RAINBOW,
      {DESK, SECONDS(1, 60, 6), SCALE(100, 2000, 380), PART(REVERSE, 0), ORIGIN}}, radial, ENDLESS | MOVING},
    {{"spiral", "Spiral", "The colors turn around one point like a whirlpool.", 0, V4E_LOOP, RAINBOW,
      {DESK, SECONDS(1, 60, 6), SCALE(100, 2000, 450), PART(REVERSE, 0), ORIGIN}}, spiral, ENDLESS | MOVING},
    {{"plasma", "Plasma", "Soft shapes melt into each other.", 0, V4E_LOOP, COLORS(0x1400FF, 0xB400FF, 0xFF0096, 0xFF5A00, 0xFF0096, 0x7800FF),
      {SECONDS(2, 120, 14), SCALE(100, 1200, 380)}}, plasma, ENDLESS | MOVING},
    {{"gradient", "Gradient", "A still blend from the first color to the last.", 0, V4E_RAMP, COLORS(0x00E5FF, 0x7A2BFF, 0xFF2E93),
      {DESK, ROOM(0), DIRECTION(0), PART(MIRROR, 0)}}, gradient, 0},
    {{"wipe", "Wipe", "Each color sweeps over the one before.", 0, V4E_LOOP, COLORS(0xFF2A6D, 0x05D9E8, 0xFFC400, 0x7B2CFF),
      {DESK, ROOM(0), SECONDS(1, 60, 4), DIRECTION(20), PART(SOFTNESS, .25), PART(RANDOMNESS, 0), PART(MIRROR, 0), SEED}}, wipe, 0},
    {{"checker", "Checkers", "A checkerboard whose squares trade colors.", 0, V4E_LOOP, COLORS(0xFF3D00, 0x0057FF),
      {ROOM(0), SECONDS(1, 60, 3), SCALE(20, 150, 38), PART(SOFTNESS, .4), PART(RANDOMNESS, 0), SEED}}, checker, 0},
    {{"breathe", "Breathing", "The desk fades in and out, one color per breath.", 0, V4E_ANY, COLORS(0x00B7FF, 0x8A3FFF),
      {SECONDS(1, 60, 5), PART(RANDOMNESS, 0), BACKGROUND(0), SEED}}, breathe, 0},
    {{"heartbeat", "Heartbeat", "A double beat spreads from one point.", 0, V4E_ANY, COLORS(0xFF0A2A),
      {ROOM(0), DESK, SECONDS(.8, 10, 1.4), SCALE(50, 800, 210), PART(RANDOMNESS, 0), ORIGIN, BACKGROUND(0x140003), SEED}}, heartbeat, 0},

    {{"fire", "Fire", "Flames rise from the front of the desk.", 0, V4E_RAMP, COLORS(0x0A0000, 0x7A0A00, 0xE83000, 0xFF7A00, 0xFFD040),
      {ROOM(0), DESK, SECONDS(.6, 20, 1.8), SCALE(20, 150, 42), PART(DENSITY, .5), SEED}}, fire, 0},
    {{"lava", "Lava Lamp", "Warm blobs rise, sink and merge.", 0, V4E_RAMP, COLORS(0x1C0030, 0xB0004A, 0xFF4A00, 0xFFB000),
      {ROOM(0), DESK, SECONDS(4, 120, 18), SCALE(30, 200, 57), PART(DENSITY, .4), PART(SOFTNESS, .7), SEED}}, lava, 0},
    {{"ocean", "Ocean", "Waves roll by with foam on their crests.", 0, V4E_RAMP, COLORS(0x000A3C, 0x003C96, 0x0096C8, 0xD8FFFF),
      {ROOM(0), DESK, SECONDS(2, 60, 7), SCALE(100, 1000, 250), BACKGROUND(0x00040E), SEED}}, ocean, 0},
    {{"borealis", "Northern Lights", "Curtains of light sway in a dark sky.", 0, V4E_RAMP, COLORS(0x2BFF88, 0x00D8A8, 0x4A5CFF, 0xB02CFF),
      {ROOM(0), DESK, SECONDS(3, 120, 12), SCALE(40, 500, 95), BACKGROUND(0x000610), SEED}}, borealis, 0},
    {{"rain", "Rain", "Drops fall from the back of the desk to the front, over one device after the other.", 0, V4E_ANY, COLORS(0x2E9BFF, 0x7FD0FF, 0x0050FF),
      {ROOM(0), DESK, SECONDS(.8, 20, 2.4), SCALE(8, 100, 23), PART(DENSITY, .6), BACKGROUND(0), SEED}}, rain, 0},
    {{"stars", "Starlight", "Single lights twinkle like a night sky.", 0, V4E_ANY, COLORS(0xFFFFFF, 0xFFE0A0, 0xA0C8FF),
      {SECONDS(1, 60, 4), PART(DENSITY, .3), BACKGROUND(0x00020C), SEED}}, stars, ENDLESS},
    {{"fireflies", "Fireflies", "Small lights wander and glow.", 0, V4E_ANY, COLORS(0xD8FF3C, 0xFFC83C, 0x8CFF50),
      {ROOM(0), DESK, SECONDS(4, 120, 24), SCALE(20, 120, 36), PART(DENSITY, .4), BACKGROUND(0x000801), SEED}}, fireflies, 0},
    {{"lightning", "Thunderstorm", "Dark clouds and now and then a bolt.", 0, V4E_RAMP, COLORS(0x02030C, 0x10204A, 0x3A3C8C),
      {ROOM(0), DESK, SECONDS(1, 30, 3), SCALE(50, 400, 115), PART(DENSITY, .6), SEED}}, lightning, 0},

    {{"storm", "Lightning Generator", "Every bolt is grown anew by the physics of a spark, so no two are alike. The strokes flicker less than real ones, to stay safe to look at.",
      V4E_AND_KEYS, V4E_RAMP, COLORS(0x3A1EFF, 0x8C96FF, 0xF4F6FF),
      {ROOM(0), R(KIND, 0, 6, STORM_MIX), R(EVERY, 1, 60, 4), PART(BRANCHES, .6), R(BOLT, 16, 80, 24), PART(SOFTNESS, .3), R(DECAY, .1, 4, .6),
       R(STRIKES, 0, 2, STORM_BOTH), BACKGROUND(0), SEED}}, storm, MOVING | TOUCHED},

    {{"scanner", "Scanner", "A light sweeps back and forth with a tail.", 0, V4E_ANY, COLORS(0xFF0000),
      {DESK, ROOM(0), SECONDS(1, 30, 2.6), DIRECTION(0), SCALE(20, 200, 48), PART(SOFTNESS, .5), PART(RANDOMNESS, 0), PART(MIRROR, 0),
       BACKGROUND(0x080000), SEED}}, scanner, MOVING},
    {{"comets", "Comets", "Bright heads shoot across, each with a long tail.", 0, V4E_ANY, COLORS(0x64F0FF, 0xFF64DC, 0xFFFFFF),
      {ROOM(0), DESK, SECONDS(1, 30, 3), DIRECTION(0), SCALE(20, 250, 85), PART(DENSITY, .5), BACKGROUND(0), SEED}}, comets, 0},
    {{"snake", "Snake", "A snake winds through the rows from back to front.", 0, V4E_LOOP, COLORS(0x50FF00, 0x00B428, 0x006E46),
      {ROOM(0), DESK, SECONDS(3, 60, 14), SCALE(80, 1200, 460), PART(REVERSE, 0), BACKGROUND(0x000A04)}}, snake, 0},
    {{"traffic", "Traffic", "Every row runs against the next, like lanes at night.", 0, V4E_ANY, COLORS(0xFF1E1E, 0xFFF0D2, 0xFFA028),
      {DESK, ROOM(0), SECONDS(1.5, 60, 5), SCALE(20, 150, 50), PART(DENSITY, .7), BACKGROUND(0), SEED}}, traffic, MOVING},
    {{"helix", "Helix", "Two strands wind around each other.", 0, V4E_LOOP, COLORS(0x00E6FF, 0xFF1E96),
      {ROOM(0), DESK, SECONDS(1, 60, 5), SCALE(100, 800, 265), BACKGROUND(0x020208)}}, helix, 0},
    {{"radar", "Radar", "A beam turns and leaves glowing echoes.", 0, V4E_RAMP, COLORS(0x00FF5A, 0x006428, 0xC8FF8C),
      {DESK, SECONDS(1, 30, 4), PART(DENSITY, .5), PART(SOFTNESS, .6), PART(REVERSE, 0), ORIGIN, BACKGROUND(0x000A03), SEED}}, radar, ENDLESS},
    {{"matrix", "Code Rain", "Columns of glowing code, bright at the head.", 0, V4E_RAMP, COLORS(0x003C0A, 0x00C83C, 0xD2FFDC),
      {ROOM(0), DESK, SECONDS(1, 20, 3), SCALE(10, 120, 46), PART(DENSITY, .75), BACKGROUND(0x000500), SEED}}, matrix, 0},

    {{"zones", "Zones", "Each block of the keyboard, and each device, has its own color.", 0, V4E_ANY,
      COLORS(0xFF2A6D, 0x05D9E8, 0x7B5CFF, 0xFFC400, 0x2EFF8C), {{0, 0, 0}}}, zones, 0},
    {{"map", "Key Map", "Only the lights you choose are on, each in its own color.", 0, V4E_UNUSED, COLORS(0xFFFFFF),
      {BACKGROUND(0x000814)}}, map, 0},
    {{"follow", "Follow", "Shows the color that one light has in the layers below.", 0, V4E_UNUSED, COLORS(0xFFFFFF), {{0, 0, 0}}}, follow, 0},

    {{"water", "Water", "Real waves: they add up, cancel out and come back from the edges.", V4E_TO_KEYS, V4E_RAMP,
      COLORS(0x0078FF, 0x00D2FF, 0xE6FFFF), {WATER(300, 95, 2), BACKGROUND(0)}}, water, ENDLESS | MOVING | TOUCHED},
    {{"pond", "Rain on Water", "Drops fall on real water by themselves.", 0, V4E_RAMP, COLORS(0x00A08C, 0x3CDCFF, 0xF0FFF5),
      {WATER(180, 60, 3), PART(DENSITY, .3), BACKGROUND(0x001E28), SEED}}, water, ENDLESS | MOVING | TOUCHED},
    {{"drop", "Water Drop", "Every key press sends one drawn ring across the desk.", V4E_TO_KEYS, V4E_ANY,
      COLORS(0x00DFFF, 0x367AFF, 0x865BFF, 0xA0FFED),
      {SECONDS(.8, 10, 1.6), SCALE(80, 1500, 438.15), R(THICKNESS, 6, 60, 13.716), PART(ECHO, .36), ROOM(0), BACKGROUND(0)}}, drop, ENDLESS | MOVING | TOUCHED},
    {{"ripple", "Ripple", "Fine colored rings spread close around each key.", V4E_TO_KEYS, V4E_LOOP, COLORS(0x00F0FF, 0x0050FF, 0xB400FF),
      {SCALE(50, 600, 150), R(SPEED, 50, 2000, 170), R(THICKNESS, 25, 200, 52), R(CRESTS, 1, 6, 3), PART(SHARPNESS, .1),
       R(STRENGTH, .1, 3, 1.6), R(DECAY, .2, 10, .9), R(INTENSITY, 0, 2, 1), ROOM(0), BACKGROUND(0)}}, ripple, ENDLESS | MOVING | TOUCHED},
    {{"shockwave", "Shockwave", "A blast fills outward from each key, then burns out.", V4E_TO_KEYS, V4E_RAMP,
      COLORS(0xFFFFC8, 0xFF9600, 0xFF1E00, 0x500014),
      {SCALE(50, 800, 105), R(SPEED, 100, 3000, 500), R(THICKNESS, 10, 200, 25), PART(SHARPNESS, .6), R(STRENGTH, .1, 3, 1),
       R(DECAY, .1, 5, .5), R(INTENSITY, 0, 2, 1), ROOM(0), BACKGROUND(0)}}, shockwave, ENDLESS | MOVING | TOUCHED},
    {{"glow", "Key Glow", "Keys light up when pressed and fade out.", V4E_TO_KEYS, V4E_ANY, COLORS(0x00FFC8, 0xFF3CAC, 0x7850FF),
      {SECONDS(.3, 10, 1.4), SCALE(6, 60, 10.5), BACKGROUND(0)}}, glow, ENDLESS | TOUCHED},
    {{"heat", "Heat Map", "The keyboard warms up where you type.", V4E_TO_KEYS, V4E_RAMP, COLORS(0x000A28, 0x0050B4, 0x00C878, 0xFFD200, 0xFF1E00),
      {SECONDS(1, 60, 12), SCALE(8, 60, 17)}}, heat, ENDLESS},
    {{"cross", "Crosshair", "Each press lights its row and column.", V4E_TO_KEYS, V4E_ANY, COLORS(0xFF3C00, 0x00B4FF, 0xFFE600),
      {SECONDS(.5, 10, 1.2), SCALE(50, 800, 230), BACKGROUND(0)}}, cross, ENDLESS | TOUCHED},
    {{"sparks", "Sparks", "Every press throws sparks in all directions.", V4E_TO_KEYS, V4E_ANY, COLORS(0xFFF0B4, 0xFFB400, 0xFF5000),
      {SECONDS(.5, 10, 1.1), SCALE(40, 300, 95), BACKGROUND(0)}}, sparks, ENDLESS | TOUCHED},

    {{"music", "Spectrum", "Bars from bass on the left to treble on the right, rising from the front of the desk to its back.", V4E_TO_SOUND, V4E_RAMP,
      COLORS(0x00C5FF, 0x36FF99, 0xFFDC42, 0xFF4267), {ROOM(0), DESK, SOUND(0, .1), BACKGROUND(0)}}, bars, 0},
    {{"center", "Center Out", "Bass in the middle, treble at both ends.", V4E_TO_SOUND, V4E_RAMP, COLORS(0xFF2A6D, 0xB43CFF, 0x05D9E8),
      {ROOM(0), DESK, SOUND(.01, .18), BACKGROUND(0)}}, center, 0},
    {{"pulse", "Bass Pulse", "A circle swells with the bass.", V4E_TO_SOUND, V4E_RAMP, COLORS(0xFF1464, 0xD200FF, 0x3214FF),
      {ROOM(0), DESK, SOUND(.02, .25), ORIGIN, BACKGROUND(0x04000C)}}, pulse, 0},
    {{"rings", "Bass Rings", "The bass travels outward from one point, over every device.", V4E_TO_SOUND, V4E_RAMP,
      COLORS(0x5A00A0, 0xE6003C, 0xFF7800, 0xFFDC50), {DESK, ROOM(0), SOUND(.01, .12), ORIGIN, R(SPEED, 100, 3000, 550), PART(SHARPNESS, .4),
      SCALE(100, 3000, 700), R(INTENSITY, 0, 2, 1.2), BACKGROUND(0x050008)}}, rings, ENDLESS | MOVING | TOUCHED},
    {{"waterfall", "Sound Waterfall", "The spectrum flows away from you, so you see the last moments.", V4E_TO_SOUND, V4E_RAMP,
      COLORS(0x1E00A0, 0xB400DC, 0xFF1E5A, 0xFF9600, 0xFFF082), {ROOM(0), DESK, SOUND(.005, .12), R(SPEED, 40, 1000, 130), BACKGROUND(0x020008)}}, waterfall, 0},
    {{"notes", "Sound Keys", "Each place listens to its own note.", V4E_TO_SOUND, V4E_LOOP, RAINBOW,
      {SOUND(.01, .25), BACKGROUND(0), SEED}}, notes, ENDLESS},
    {{"splash", "Sound on Water", "Every beat drops into real water, low notes left and high notes right.", V4E_TO_SOUND, V4E_RAMP,
      COLORS(0x6400FF, 0xFF1E96, 0xFFE6B4), {WATER(300, 95, 2), SOUND(0, .12), PART(SENSITIVITY, .6), BACKGROUND(0x0A0023)}}, water, ENDLESS | MOVING | TOUCHED},

    {{"picture", "Picture", "A picture of yours lies on the desk, and each light shows its part of it.", V4E_TO_NOTHING, V4E_UNUSED, COLORS(0xFFFFFF),
      {BACKGROUND(0)}}, picture, ENDLESS},
    {{"swell", "Swell", "Simulated: waves roll in through openings in a wall, spread out and cross. Each press adds a ring.", V4E_AND_KEYS, V4E_RAMP,
      COLORS(0x0050C8, 0x00C8E6, 0xF0FFFF), {DIRECTION(0), SCALE(120, 1000, 380), R(SPEED, 60, 1000, 170), R(THICKNESS, 60, 400, 100), R(CRESTS, 1, 6, 2),
      R(SHARPNESS, 0, 1, .15), R(STRENGTH, 0, 3, 1), R(DAMPING, 0, 1, 0), R(DECAY, .5, 20, 8), R(INTENSITY, 0, 2, 1), R(SWELL, .2, 2, 1), R(GAPS, 0, 6, 2),
      PART(SLOW, 0), BACKGROUND(0)}}, water, MOVING},
    {{"chemical", "Chemical Waves", "Simulated: glowing fronts that never fade. Where two meet both go out, and broken ones turn in spirals. Each press starts a ring.",
      V4E_AND_KEYS, V4E_RAMP, COLORS(0x3C0014, 0xE61E00, 0xFFC850), {R(SPEED, 60, 500, 120), R(THICKNESS, 40, 150, 62), PART(DENSITY, .3), BACKGROUND(0x080004), SEED}}, chemical, 0},
    {{"marbles", "Marbles", "Simulated: each press throws the marbles near it, and they bounce off each other and roll back.", V4E_AND_KEYS, V4E_ANY,
      COLORS(0xFF3C28, 0xFFC81E, 0x28C8FF, 0xF0F0FF), {SCALE(20, 90, 30), PART(DENSITY, .4), R(STRENGTH, .1, 3, 1), R(DECAY, .3, 20, 2), PART(WEIGHT, 0),
      R(EDGES, 0, 2, V4E_DESK_EDGE), BACKGROUND(0), SEED}}, marbles, 0},
    {{"blocks", "Falling Blocks", "A game that plays itself: blocks fall, full lines go, until the well is full.", 0, V4E_ANY,
      COLORS(0x00D2FF, 0xFFD000, 0xB43CFF, 0x28E650, 0xFF2832, 0x2850FF, 0xFF7800),
      {R(VIEW, 0, V4E_FROM_THE_SIDE, V4E_FROM_THE_SIDE), DESK, SECONDS(.5, 8, 1.6), PART(REVERSE, 0), BACKGROUND(0x02040C), SEED}}, blocks, PLAYED},
    {{"football", "Football", "A match that plays itself: passes, tackles, shots, goals and a crowd. From behind it is penalties.", 0, V4E_ANY,
      COLORS(0xFF2010, 0x1E5AFF, 0xFFC400, 0xC828FF, 0x00D2FF, 0xFF6400),
      {R(VIEW, 0, V4E_FROM_BEHIND, V4E_FROM_ABOVE), DESK, SECONDS(40, 400, 120), SEED}}, football, PLAYED},
    {{"hungry_snake", "Hungry Snake", "A snake hunts for food, grows with every bite, and in the end has no way out.", 0, V4E_ANY,
      COLORS(0x32F03C, 0x0050FF, 0xFF2814, 0xFFC800, 0xBE28FF, 0x00D2D2), {DESK, SECONDS(40, 400, 120), BACKGROUND(0x000205), SEED}}, hungry_snake, PLAYED},
    {{"wall", "Ball and Wall", "A ball breaks a wall, brick by brick, and a bat keeps it in play. Each wall is another one.", 0, V4E_ANY,
      COLORS(0xFF1E14, 0xFF7800, 0xFFD200, 0x28E632, 0x008CFF, 0x961EFF), {DESK, SECONDS(40, 400, 120), SEED}}, wall, PLAYED},
    {{"rally", "Table Tennis", "Two play table tennis, seen from the side, up to eleven points. A strip keeps the score.", 0, V4E_ANY,
      COLORS(0xFF2010, 0xFFC400, 0x28E650, 0xC828FF, 0xFF6400), {DESK, SECONDS(40, 400, 120), SEED}}, rally, PLAYED},
    {{"car", "Car", "A car on its way through town and country, by day and by night. Every trip is a new one.", 0, V4E_ANY,
      COLORS(0x1E64FF, 0xF0F0E6, 0xFFA000, 0x14BE78, 0x9628DC), {WORLD(V4E_FROM_BEHIND, V4E_FROM_THE_SIDE), R(PAINT, 0, 0xFFFFFF, 0xFF1E0A)}}, scene, SCENE + 128 * CAR},
    {{"city", "City", "A small city that lives: traffic, lights, people, and evening after day. Every start builds a new one.", 0, V4E_ANY,
      COLORS(0xFF3C28, 0x2882FF, 0xFAFAF0, 0xFFBE1E, 0x78FFA0), {WORLD(V4E_FROM_THE_SIDE, V4E_FROM_ABOVE)}}, scene, SCENE + 128 * CITY},
    {{"jungle", "Jungle", "Leaves in the wind, a waterfall, and animals with a life of their own. After the rain it goes on dripping.", 0, V4E_ANY,
      COLORS(0xFF1E0A, 0xFFC800, 0x1E64FF, 0xFF5A00), {WORLD(V4E_FROM_THE_SIDE, V4E_FROM_THE_SIDE)}}, scene, SCENE + 128 * JUNGLE},
    {{"street", "Street", "Seen from the pavement: people pass lit shops, stop, go in, and put up umbrellas when it rains.", 0, V4E_ANY,
      COLORS(0xFF2828, 0x3C78FF, 0xFFC828, 0xF0F0F0, 0x1EC882), {LIFE}}, scene, SCENE + 128 * STREET},
    {{"grains", "Dancing Grains", "Grains on a loudspeaker jump with the drums, fall and bounce.", V4E_TO_SOUND, V4E_RAMP,
      COLORS(0x5A14D2, 0xFF50AA, 0xFFF0C8), {HEARD, SEED, DESK, PART(SOFTNESS, .4)}}, grains, MUSICAL | TILED},
    {{"fountain", "Fountains", "Five jets, from the bass on the left to the treble on the right, sway with the bars.", V4E_TO_SOUND, V4E_ANY,
      COLORS(0x1450FF, 0x00B4FF, 0x00F0C8, 0x8C50FF, 0xE6F5FF), {HEARD, SEED, DESK}}, fountain, MUSICAL | TILED},
    {{"drums", "Drum Kit", "Snare, kick and cymbal have their own places.", V4E_TO_SOUND, V4E_ANY,
      COLORS(0xFF3CA0, 0x28C8FF, 0xFFD23C, 0x8C5AFF, 0xFFFFFF), {HEARD, DESK}}, drums, MUSICAL | TILED},
    {{"roll", "Piano Roll", "Notes come in on the right and move away to the left, high ones at the back.", V4E_TO_SOUND, V4E_LOOP,
      COLORS(0xFF285A, 0xFF9628, 0xE6E63C, 0x28DC8C, 0x28B4FF, 0x8250FF), {HEARD, DESK, SECONDS(1, 12, 4)}}, piano_roll, MUSICAL | TILED},
    {{"piano", "Piano", "A piano, white and black keys as on a real one, that plays what is heard.", V4E_TO_SOUND, V4E_ANY,
      COLORS(0xF0F0FF, 0xFF8C1E, 0x0A46FF, 0x0AE632), {HEARD, DESK}}, piano, MUSICAL | TILED},
    {{"sheet", "Sheet Music", "Notes on five lines, high or low as they sound, that come in on the right.", V4E_TO_SOUND, V4E_ANY,
      COLORS(0x00DCFF, 0xFFA01E, 0xFF3C8C, 0xEBF0FF), {HEARD, DESK, SECONDS(3, 16, 8)}}, sheet, MUSICAL | TILED},
    {{"land", "Song Land", "Hills as high as the song was loud. Quiet is night, loud is day.", V4E_TO_SOUND, V4E_ANY,
      COLORS(0x04082A, 0xC83264, 0x2878DC, 0xFFC850, 0x0A3C28), {PART(SENSITIVITY, .6), SEED, DESK}}, land, MUSICAL | TILED},
    {{"jaws", "Tension", "Two jaws close while a song builds up. When it comes back, all bursts.", V4E_TO_SOUND, V4E_RAMP,
      COLORS(0x2800C8, 0xDC1E8C, 0xFF9628, 0xFFF0B4), {HEARD, SEED, DESK}}, jaws, MUSICAL},
    {{"boombox", "Boombox", "Two loudspeakers, one for each side, and a cassette that turns with the beat.", V4E_TO_SOUND, V4E_ANY,
      COLORS(0xFFAA28, 0x1EC8FF, 0xF0FFFA, 0xFF50B4), {HEARD, DESK}}, boombox, MUSICAL | TILED},
    {{"face", "Singing Face", "Sings, blinks and nods along. Falls asleep in silence.", V4E_TO_SOUND, V4E_ANY,
      COLORS(0x2814A0, 0xDCF5FF, 0xFF5082, 0xFF8C46), {HEARD, DESK}}, face, MUSICAL | TILED},
    {{"flames", "Flame Tube", "A row of gas flames shows the wave that stands in the pipe.", V4E_TO_SOUND, V4E_RAMP,
      COLORS(0x0A28FF, 0xFF3C00, 0xFF9600, 0xFFE682), {HEARD, SEED, DESK}}, flames, MUSICAL | TILED},
    {{"dancers", "Dancers", "They dance on the beat, with a new move every eight beats and larger ones when it gets loud.", V4E_TO_SOUND, V4E_ANY,
      COLORS(0xFF5082, 0x32C8FF, 0xFFC83C, 0x8CFF5A, 0x5A28C8), {HEARD, DESK}}, dancers, MUSICAL | TILED},
    {{"cursor", "Cursor", "A soft light that moves over the desk as the pointer moves on the screen.", V4E_TO_POINTER, V4E_RAMP, COLORS(0xFFFFFF, 0x00B4FF, 0x5A1EFF),
      {DESK, SCALE(30, 600, 70), PART(SOFTNESS, .6), R(TRAIL, 0, 3, .35), PART(REST, 1), PART(MIRROR, 0), BACKGROUND(0)}}, cursor, MOVING | TOUCHED},
    {{"embers", "Embers", "The pointer glows and throws off embers. The faster the hand, the farther they fly before they cool and fall.", V4E_TO_POINTER, V4E_RAMP,
      COLORS(0xFFE6A0, 0xFF6400, 0xA01400), {DESK, SCALE(15, 100, 32), R(TRAIL, .3, 4, 1.7), PART(REST, 1), BACKGROUND(0), SEED}}, embers, 0},
    {{"frost", "Frost", "Ice covers the lights. The pointer melts it, and it slowly grows back.", V4E_TO_POINTER, V4E_RAMP, COLORS(0x0050A0, 0x3CA0F0, 0xE6FAFF),
      {DESK, SCALE(40, 600, 150), R(DECAY, 1, 120, 11), BACKGROUND(0x00040F), SEED}}, frost, 0},
    {{"paint", "Paint", "The pointer is a brush. Its color changes along the way, and what it painted slowly fades.", V4E_TO_POINTER, V4E_LOOP,
      COLORS(0xFF0050, 0xFFB400, 0x00DC78, 0x0064FF, 0xC800FF), {DESK, SCALE(30, 600, 95), PART(SOFTNESS, .6), R(DECAY, 1, 120, 9), BACKGROUND(0)}}, paint_, 0},
    /* Worked out in Python, see engine/made.py */
    {{"sea", "Sea on the Wall", "A sea stands on the wall behind the desk, with your monitor in it. Each press throws up a wave where you press.", V4E_AND_KEYS, V4E_ANY,
      COLORS(0x0032C8, 0x00C8D2, 0xE6FFFA, 0x14DCFF), {R(SKY, 0, 4, 3), R(SWELL, .2, 2, 1), R(STRENGTH, 0, 3, 1)}}, picture, ENDLESS},
    {{"drummer", "Drums in the Wall", "Each drum of the song has a place in the wall, comes out when it is struck and sinks back. The light knows the beat before it falls.", V4E_TO_SOUND, V4E_ANY,
      COLORS(0xFF2D00, 0x2896FF, 0xFFD28C, 0x5014FF), {SCALE(60, 220, 100), BACKGROUND(0)}}, picture, ENDLESS},
    {{"unsent", "The Color Nobody Sent", "A piece of one minute that your eyes play themselves. Begin it with the button, and look at the dot.", 0, V4E_UNUSED,
      COLORS(0xD21EFF), {R(BALANCE, .5, 1.6, 1), SECONDS(1, 4, 1.3)}}, picture, ENDLESS},
    {{"screen", "Screen", "Your screen goes on over the lights: each shows what is on the edge next to it.", V4E_TO_SCREEN, V4E_UNUSED, COLORS(0xFFFFFF),
      {R(SHOWS, 0, 4, 0), R(DEPTH, .02, 1, .05), PART(SMOOTH, .3), R(VIVID, 0, 2, 1), PART(GLOW, 0), R(EASE, 0, 5, 0)}}, picture, ENDLESS},
    {{"day", "One Day", "The sun rises at the left end of the desk, passes over the monitor and sets at the right. Then the stars come out.", 0, V4E_UNUSED, COLORS(0xFFFFFF),
      {SECONDS(60, 14400, 3000)}}, one_day, ENDLESS},

    {{"line", "Moving Line", "A flat line moves through the room. All that it touches lights up at the same moment.", 0, V4E_ANY,
      COLORS(0x00D2FF, 0xFF3C96), {R(HEADING, 0, 3, 0), DIRECTION(0), R(TILT, -90, 90, 45), R(TRAVEL, 0, 3, 0), R(SPEED, 50, 3000, 500), SCALE(30, 800, 150),
      PART(REVERSE, 0), ROOM(0), BACKGROUND(0)}}, line_, ENDLESS | MOVING | ALONG | SWEPT},
    {{"turning", "Turning Line", "A line turns about the middle, over the desk or like a wheel behind the monitor.", 0, V4E_ANY,
      COLORS(0xFFB428, 0x2864FF), {R(AXIS, 0, 1, 0), SECONDS(2, 60, 6), SCALE(30, 800, 150), PART(REVERSE, 0), ROOM(0), BACKGROUND(0)}}, turning, ENDLESS | MOVING | SWEPT},
    {{"level", "Rising Level", "Light rises through the room like water, with a bright edge, and sinks again.", 0, V4E_RAMP,
      COLORS(0x0032B4, 0x64F0FF), {R(HEADING, 0, 3, 1), DIRECTION(0), R(TILT, -90, 90, 45), SECONDS(3, 120, 12), SCALE(20, 400, 60), PART(REVERSE, 0), ROOM(0),
      BACKGROUND(0)}}, level, ENDLESS | ALONG | SWEPT},
    {{"runners", "Running Lights", "Lights run around a strip, one behind the other, with or without a tail.", 0, V4E_ANY,
      COLORS(0xDCFAFF, 0x00AAFF, 0x3200C8), {R(COUNT, 1, 6, 1), R(SPEED, 50, 3000, 500), SCALE(30, 1000, 150), R(TRAIL, 0, 3, 1.2), PART(REVERSE, 0), BACKGROUND(0)}},
      runners, ENDLESS | MOVING | ALONG},
    {{"meet", "Meeting Lights", "Two lights go opposite ways around the strip, meet, glow up and bounce back.", 0, V4E_ANY,
      COLORS(0xFF5A14, 0x1478FF, 0xFFF0DC), {R(SPEED, 50, 3000, 450), SCALE(30, 600, 150), PART(REVERSE, 0), BACKGROUND(0)}}, meet_, ENDLESS | MOVING | ALONG},
    {{"fill", "Fill and Empty", "The strip fills from its start and empties the same way, each time in the next color.", 0, V4E_ANY,
      COLORS(0xFF2A6D, 0x05D9E8, 0xFFB400), {SECONDS(2, 60, 7), PART(MIRROR, 0), PART(REVERSE, 0), BACKGROUND(0)}}, fill_, ENDLESS | ALONG},
    {{"stack", "Stacking Blocks", "Blocks fall in and pile up until the strip is full. Then it clears and starts again.", 0, V4E_ANY,
      COLORS(0x00D2FF, 0xFFC800, 0xB43CFF, 0x28E650, 0xFF3228, 0x2850FF, 0xFF7800), {SECONDS(6, 60, 10), PART(MIRROR, 1), PART(REVERSE, 0), BACKGROUND(0), SEED}},
      stack, ENDLESS | ALONG},
    {{"typed", "Built by Typing", "Each key you press moves a block one notch. When the strip is full it glows up.", V4E_AND_KEYS, V4E_ANY,
      COLORS(0x00D2FF, 0xFFC800, 0xB43CFF, 0x28E650, 0xFF3228, 0x2850FF, 0xFF7800), {R(PRESSES, 20, 2000, 200), PART(MIRROR, 1), PART(REVERSE, 0), BACKGROUND(0), SEED}},
      typed, ENDLESS},
    {{"grower", "Growing Snake", "A snake runs around the strip and grows with every bite, until it is short again.", 0, V4E_ANY,
      COLORS(0x1EC846, 0xC8FF78, 0xFF321E), {R(SPEED, 50, 2000, 320), SCALE(20, 200, 60), PART(REVERSE, 0), BACKGROUND(0), SEED}}, grower, ENDLESS | ALONG},
    {{"parts", "Breathing Parts", "The strip is divided into equal parts that breathe one after the other.", 0, V4E_ANY,
      COLORS(0xFF5082, 0xFFB43C, 0x32D2A0, 0x3C8CFF, 0xA05AFF, 0xFF78D2), {SECONDS(2, 60, 8), R(COUNT, 2, 8, 6), PART(REVERSE, 0), BACKGROUND(0)}}, parts, ENDLESS | ALONG},
    {{"crossing", "Crossing Waves", "Two long waves go opposite ways. Where they cross, their light adds up.", 0, V4E_ANY,
      COLORS(0x0064FF, 0xFF2850), {R(SPEED, 30, 1500, 220), BACKGROUND(0)}}, crossing, ENDLESS | ALONG},
    {{"timer", "Timer", "A full strip runs empty in the time you set. At the end it breathes for half a minute.", 0, V4E_RAMP,
      COLORS(0x1EC878, 0xFFB41E, 0xFF321E), {R(MINUTES, 1, 120, 25), PART(REVERSE, 0), BACKGROUND(0)}}, timer, ENDLESS | ALONG},
    /* Worked out in Python, see engine/made.py */
    {{"silence", "What the Music Leaves", "Dark while the music plays. When a song ends, it stands on the wall as its own negative.",
      V4E_TO_SOUND, V4E_LOOP, COLORS(0xFF1E14, 0xFF6A00, 0xFFB428, 0x28DC78, 0x00B4FF, 0x1E46FF, 0x8C1EFF, 0xFF1482), {SECONDS(12, 60, 24), R(REST, 0, .5, .12), PART(KEEP, 0)}}, picture, ENDLESS},
    {{"elsewhere", "Somewhere Else", "The room travels from place to place while you work, and stands still whenever you look up.", 0, V4E_UNUSED, COLORS(0xFFFFFF),
      {R(PLACE, 0, 5, 0), R(PACE, .25, 1.5, 1)}}, picture, ENDLESS},
    {{"sealed", "The Sealed Letter", "The blue light follows something that your hands do. Bring it to the amber one.",
      V4E_TO_POINTER | V4E_AND_KEYS, V4E_UNUSED, COLORS(0xFFFFFF), {R(CALLS, 20, 3600, 240)}}, picture, ENDLESS},
    {{"being", "Someone Small", "A small being of light lives here. It hides when you hammer on the keys, leaps through the dark from lamp to lamp, and comes nearer when it is quiet.",
      V4E_AND_KEYS | V4E_AND_SOUND | V4E_AND_POINTER | V4E_AND_SCREEN, V4E_RAMP, COLORS(0xFFE6B4, 0xFF9628, 0xE6321E),
      {R(NATURE, 0, 3, 0), R(COMPANY, 0, 2, 0), R(WEIGHT, .3, 3, 1)}}, picture, ENDLESS},
    {{"dream", "Dream", "When the computer rests in the evening, the lights dream of your day: backward, mixed with older days, until the colors of tomorrow's dawn.",
      V4E_AND_KEYS | V4E_AND_SCREEN, V4E_UNUSED, COLORS(0xFFFFFF), {R(LASTS, 1, 30, 8), R(AFTER, 1, 120, 10), R(NIGHTS, 0, 1, 0), R(DAWN, 0, 1, 0), R(LIGHT, .02, 1, .12)}}, picture, ENDLESS},
};
enum { PATTERN_COUNT = sizeof PATTERNS / sizeof *PATTERNS };

const struct v4e_pattern *v4e_pattern(uint32_t id) { return id < PATTERN_COUNT ? &PATTERNS[id].info : NULL; }
const struct v4e_parameter *v4e_parameter(uint32_t id) { return id < V4E_PARAMETERS ? &PARAMETERS[id] : NULL; }

/* ---- the engine ---- */

struct v4e *v4e_create(uint32_t slots)
{
    struct v4e *e = slots > 0 && slots <= V4E_LAYERS ? calloc(slots, sizeof *e + sizeof(struct games)) : NULL;
    for (struct v4e *one = e; e && one < e + slots; one++) {
        one->games = (struct games *)(e + slots) + (one - e);
        one->offsets_seed = UINT32_MAX;
        one->look.pattern = UINT32_MAX;
        for (int i = 0; i < 3; i++)
            one->sound.last[i] = -1e9;
    }
    struct scene *scenes = e ? calloc(slots, sizeof *scenes) : NULL;
    if (!scenes) {
        free(e);
        return NULL;
    }
    for (uint32_t i = 0; i < slots; i++)
        e[i].scene = scenes + i;
    e->slots = (int)slots;
    return e;
}
void v4e_destroy(struct v4e *e)
{
    if (e)
        free(e->scene);
    free(e);
}

static void place_nodes(struct v4e *e, uint32_t seed)
{
    e->offsets_seed = seed;
    for (int i = 0; i < e->led_count; i++)
        e->led[i].id = node_at(seed, e->led[i].x, e->led[i].y);
}

static int usable(double v) { return isfinite(v) && fabs(v) <= FARTHEST; }
static int drawable(double v) { return isfinite(v) && fabs(v) <= 4 * FARTHEST; }  /* the walls of the largest room in a row */

static int valid_layout(const struct v4e_layout *l)
{
    if (!l || !l->devices || !l->leds || !l->points || l->device_count < 1 || l->device_count > V4E_DEVICES ||
        l->led_count < 1 || l->led_count > V4E_POINTS || l->point_count < 1 || l->point_count > V4E_POINTS)
        return 0;
    for (int i = 0; i < l->device_count; i++) {
        const struct v4e_device *d = &l->devices[i];
        if (!usable(d->x) || !usable(d->y) || !usable(d->width) || !usable(d->height) || d->width < 0 || d->height < 0 ||
            !isfinite(d->angle) || !isfinite(d->early) || !isfinite(d->smooth))
            return 0;
    }
    for (int i = 0; i < l->point_count; i++)
        if (l->places ? !drawable(l->points[i].x) || !drawable(l->points[i].y) || !usable(l->places[i].x) || !usable(l->places[i].y) || !usable(l->places[i].z)
                      : !usable(l->points[i].x) || !usable(l->points[i].y))
            return 0;
    for (int i = 0; i < l->led_count; i++) {
        const struct v4e_led *k = &l->leds[i];
        if (k->device < 0 || k->device >= l->device_count || k->points < 1 || k->around < 0 || k->first < 0 || k->points > l->point_count ||
            k->around > l->point_count - k->points || k->first > l->point_count - k->points - k->around)
            return 0;
    }
    return 1;
}

static struct v4e_point hold(const double *desk, struct v4e_point p)  /* the nearest point of the desk */
{
    return (struct v4e_point){clamp(p.x, desk[0], desk[2]), clamp(p.y, desk[1], desk[3])};
}

static void set_layout(struct v4e *e, const struct v4e_layout *l)
{
    int same = 1, kept = 0, lights[V4E_DEVICES] = {0};  /* kept: so many lights are the same as before, from the first on */
    const int before = e->led_count;
    const double *desk = e->desk;
    double box[4] = {1e9, 1e9, -1e9, -1e9};
    e->all = e->room = empty_box();
    e->reach = 0;
    e->device_count = l->device_count;
    e->led_count = l->led_count;
    e->pictured = 0;  /* it was worked out for the lights where they were */
    e->point_count = l->point_count;
    for (int i = 0; i < l->device_count; i++) {
        const struct v4e_path *p = l->paths ? &l->paths[i] : NULL;
        const int good = p && l->ways && p->length >= 1 && p->length <= 1e6 && p->grain > 0 && p->grain <= 1e6 && isfinite(p->again);
        e->route[i] = good ? (struct v4e_path){p->length, p->grain, clamp(p->again, 0, p->length), p->closed != 0, p->strip != 0} : (struct v4e_path){0};
    }
    for (int i = 0; i < l->point_count; i++)
        e->way[i] = l->paths && l->ways && fabs(l->ways[i]) <= 1e6 ? l->ways[i] : -1;
    memcpy(e->point, l->points, (size_t)l->point_count * sizeof *e->point);
    for (int i = 0; i < l->point_count; i++)
        e->place[i] = l->places ? l->places[i] : (struct v4e_place){l->points[i].x, l->points[i].y, 0};
    for (int i = 0; i < l->device_count; i++) {
        struct v4e_device *d = &e->device[i];
        *d = l->devices[i];
        e->own[i] = empty_box();
        d->angle = fmod(d->angle, 360);
        const double c = fabs(cos(d->angle * PI / 180)), s = fabs(sin(d->angle * PI / 180));
        if (hypot(d->x - l->devices[0].x, d->y - l->devices[0].y) > 1000)
            continue;
        const double w = (d->width * c + d->height * s) / 2 + 20, h = (d->width * s + d->height * c) / 2 + 20;
        box[0] = fmin(box[0], d->x - w);
        box[1] = fmin(box[1], d->y - h);
        box[2] = fmax(box[2], d->x + w);
        box[3] = fmax(box[3], d->y + h);
    }
    if (usable(l->left) && usable(l->right) && usable(l->top) && usable(l->bottom) && l->left < l->right && l->top < l->bottom)
        memcpy(e->desk, (double[4]){l->left, l->top, l->right, l->bottom}, sizeof e->desk);
    else
        memcpy(e->desk, box, sizeof box);
    int near = 0;  /* lights on the desk */
    for (int i = 0; i < l->led_count; i++) {
        const struct v4e_led *from = &l->leds[i];
        struct led *k = &e->led[i];
        double x = 0, y = 0, off = 0;
        struct v4e_place mean = {0};
        same &= i < before && k->device == from->device && k->row == from->row && k->column == from->column && (k->zone == V4E_NODE) == (from->zone == V4E_NODE);
        kept += same;
        k->device = from->device;
        k->row = from->row;
        k->column = from->column;
        k->zone = from->zone;
        k->first = from->first;
        k->points = from->points;
        k->around = from->around;
        double nearest = INFINITY;
        for (int j = 0; j < k->points; j++) {
            const struct v4e_point p = e->point[k->first + j], q = hold(desk, p);
            if (p.x != q.x || p.y != q.y)
                off = fmax(off, hypot(p.x - q.x, p.y - q.y));
            x += p.x;
            y += p.y;
            const struct v4e_place at = e->place[k->first + j];
            const struct v4e_point edge = hold(desk, (struct v4e_point){at.x, at.y});
            if (k->zone != V4E_NODE)
                e->reach = fmax(e->reach, apart(at, (struct v4e_place){edge.x, edge.y, 0}));
            mean = (struct v4e_place){mean.x + at.x, mean.y + at.y, mean.z + at.z};
        }
        mean = (struct v4e_place){mean.x / k->points, mean.y / k->points, mean.z / k->points};
        k->at = (struct v4e_place){mean.x / KEY, mean.y / KEY, mean.z / KEY};
        for (int j = 0; j < k->points; j++) {
            const struct v4e_place p = e->place[k->first + j];
            const double a = p.x - mean.x, b = p.y - mean.y, c = p.z - mean.z, r = a * a + b * b + c * c;
            if (r < nearest) {
                nearest = r;
                k->place = j;
            }
        }
        x /= k->points * KEY;
        y /= k->points * KEY;
        if (hypot(x - k->x, y - k->y) > .01)
            e->moved[k->device] = fmax(e->now, 1e-9);
        k->x = x;
        k->y = y;
        if (k->zone == V4E_NODE)
            continue;
        grow(&e->room, k->x, k->y);
        if (off < 1) {
            grow(&e->all, k->x, k->y);
            near++;
        }
        if (k->zone >= 0) {
            grow(&e->own[k->device], k->x, k->y);
            lights[k->device]++;
        }
    }
    for (int i = 0; i < l->led_count; i++) {
        struct led *k = &e->led[i];
        k->alone = lights[k->device] == 1;
        for (int j = 0; k->alone && j < k->points; j++) {  /* one large light: as large as that light */
            const struct v4e_point p = e->point[k->first + j];
            grow(&e->own[k->device], p.x / KEY, p.y / KEY);
        }
    }
    for (int i = 0; i < l->led_count && !near; i++) {
        if (e->led[i].zone == V4E_NODE)
            continue;
        const struct v4e_point q = hold(desk, (struct v4e_point){e->led[i].x * KEY, e->led[i].y * KEY});
        grow(&e->all, q.x / KEY, q.y / KEY);
    }
    finish(&e->room);
    finish(&e->all);
    for (int i = 0; i < l->device_count; i++) {
        const struct v4e_device *d = &e->device[i];
        int corners_in = 0;  /* a strip around the desk has all four in its outline: it is no body that stands on it */
        for (int n = 0; n < 4; n++) {
            const double c = cos(d->angle * PI / 180), s = sin(d->angle * PI / 180), x = desk[n & 2] - d->x, y = desk[n & 1 ? 3 : 1] - d->y;
            corners_in += fabs(x * c + y * s) <= d->width / 2 && fabs(y * c - x * s) <= d->height / 2;
        }
        e->body[i] = lights[i] > 1 && fmin(d->width, d->height) > 0 && corners_in < 4;
        finish(&e->own[i]);
    }
    e->tile = e->all;
    for (int i = l->device_count - 1; i >= 0; i--) {
        const double w = width_of(&e->own[i]), h = height_of(&e->own[i]);
        if (w >= 12 && w <= 32 && h >= 3 && h <= 12)
            e->tile = e->own[i];
    }
    e->layout_total++;
    if (kept < before || kept < e->led_count) {  /* other LEDs from here on: nothing remembered for those means anything now */
        const int warm = e->hots;
        e->hots = 0;
        e->marked = 0;
        for (int i = 0; i < warm; i++)
            if (e->hot[i] < kept)
                e->hot[e->hots++] = e->hot[i];
        if (!kept)
            e->fade = 0;
        memset(e->shown + kept, 0, sizeof e->shown - (size_t)kept * sizeof *e->shown);
        memset(e->from + kept, 0, sizeof e->from - (size_t)kept * sizeof *e->from);
        memset(e->watch + kept, 0, sizeof e->watch - (size_t)kept * sizeof *e->watch);
        memset(e->overlay + kept, 0xFF, sizeof e->overlay - (size_t)kept * sizeof *e->overlay);
        for (int d = kept ? e->led[kept - 1].device + 1 : 0; d < V4E_DEVICES; d++)
            e->calm[d] = 0;
        for (int i = kept; i < e->led_count; i++) {
            e->led[i].heat = 0;
            for (int j = 0; j < 2 * REVERSALS; j++)
                e->watch[i].when[j / REVERSALS][j % REVERSALS] = e->watch[i].last[j / REVERSALS] = -1e9;
        }
    }
    place_nodes(e, e->offsets_seed == UINT32_MAX ? 0 : e->offsets_seed);
}

int v4e_layout(struct v4e *e, const struct v4e_layout *l)
{
    if (!e || !valid_layout(l))
        return -1;
    for (int i = 0; i < e->slots; i++)
        set_layout(e + i, l);
    return 0;
}

/* Make any settings valid. */
static void take_look(struct v4e *e, const struct v4e_look *asked)
{
    struct v4e_look *look = &e->look;
    const uint32_t before = look->pattern;
    const int32_t run = e->asked.play;
    e->asked = *asked;
    look->pattern = asked->pattern < PATTERN_COUNT ? asked->pattern : 0;
    const struct v4e_pattern *info = &PATTERNS[look->pattern].info;
    const uint32_t *colors = asked->count ? asked->colors : info->colors;
    look->count = asked->count ? (asked->count < V4E_COLORS ? asked->count : V4E_COLORS) : info->count;
    look->opacity = isfinite(asked->opacity) ? clamp(asked->opacity, 0, 1) : 1;
    look->blend = asked->blend > V4E_NORMAL && asked->blend < V4E_BLENDS ? asked->blend : V4E_NORMAL;
    look->solid = asked->solid != 0;
    look->from = asked->from;
    for (int i = 0; i < V4E_PARAMETERS; i++) {
        const struct v4e_range *r = &info->range[i];
        double v = r->low < r->high && isfinite(asked->value[i]) ? clamp(asked->value[i], r->low, r->high) : r->standard;
        look->value[i] = PARAMETERS[i].kind >= V4E_SWITCH ? floor(v + .5) : v;
    }
    e->uniques = 0;
    for (uint32_t i = 0; i < look->count; i++) {
        look->colors[i] = colors[i] & 0xFFFFFF;
        e->color[i] = unpack(look->colors[i]);
        e->lab[i] = to_lab(e->color[i]);
        int known = 0;
        for (int j = 0; j < e->uniques; j++)
            known |= look->colors[e->unique[j]] == look->colors[i];
        if (!known)
            e->unique[e->uniques++] = (int)i;
    }
    const uint32_t seed = (uint32_t)look->value[V4E_SEED];
    if (seed != e->offsets_seed) {
        place_nodes(e, seed);
        e->scene->began = 0;
    }
    if (look->pattern != before || (asked->play && asked->play != run)) {
        e->phase = 0;
        e->scene->began = 0;
        e->built = (struct built){.counted = e->touch_total};
        for (int i = 0; i < TOUCHES; i++)
            if (e->touch[i].landed)  /* a press that came with the new look counts for it */
                e->touch[i] = (struct touch){0};
            else if (e->touch[i].id)
                e->built.counted--;
        memset(&e->water, 0, offsetof(struct water, source));
        memset(e->water.source, 0, sizeof e->water.source);
        memset(e->water.height, 0, sizeof e->water.height);
        memset(e->water.rate, 0, sizeof e->water.rate);
        memset(e->water.push, 0, sizeof e->water.push);
        e->marbles.count = 0;
        e->storm.started = 0;
        e->games->running = 0;
        for (int i = 0; i < e->hots; i++)
            if (e->led[e->hot[i]].heated < e->previous)
                e->led[e->hot[i]].heat = 0;
        memset(e->sound.bar, 0, sizeof e->sound - offsetof(struct sound, bar));
        e->sound.written = e->clock;
        for (int i = 0; i < 3; i++)
            e->sound.last[i] = -1e9;
        music_forget(&e->played);
    }
}

static void start_fade(struct v4e *e)
{
    if (e->drawn) {
        memcpy(e->from, e->shown, (size_t)e->led_count * sizeof *e->from);
        e->fade = FADE;
    }
}

static int is_water(const struct v4e *e) { return e->started && PATTERNS[e->look.pattern].draw == water; }

static double clock_at(const struct v4e *e, double time)
{
    return e->clock + (e->started && isfinite(time) ? clamp(time - e->last, -1, LONGEST) * e->tempo : 0);
}

static void warm(struct v4e *e, int i, double clock)
{
    struct led *k = &e->led[i];
    int known = 0;
    for (int j = 0; j < e->hots; j++)
        known |= e->hot[j] == i;
    if (!known)
        e->hot[e->hots++] = i;
    k->heat = fmin(20, cooled(k, clock, fmax(.1, e->look.value[V4E_SECONDS])) + 1);
    k->heated = clock;
}

void v4e_touch(struct v4e *e, double x, double y, double z, double strength, double time)
{
    if (!e || !usable(x) || !usable(y) || !usable(z) || !isfinite(strength) || !(strength > 0))
        return;
    const struct v4e_place at = {x / KEY, y / KEY, z / KEY};
    for (struct v4e *one = e; one < e + e->slots; one++) {
        one->touch[one->touch_next] =
            (struct touch){clock_at(one, time), at, fmin(strength, 3), hash(0x7634, ++one->touch_total, 5) | 1u << 20, 0};
        one->touch_next = (one->touch_next + 1) % TOUCHES;
    }
    double nearest = .75;  /* keys; farther than that from any light, it warms none */
    int under = -1;
    for (int i = 0; i < e->led_count; i++) {
        const double d = e->led[i].points == 1 && e->led[i].zone != V4E_NODE ? apart(e->led[i].at, at) : 1;
        if (d < nearest) {
            nearest = d;
            under = i;
        }
    }
    for (struct v4e *one = e; under >= 0 && one < e + e->slots; one++)
        warm(one, under, clock_at(one, time));
}

void v4e_press(struct v4e *e, int32_t led, double time)
{
    if (!e || led < 0 || led >= e->led_count)
        return;
    v4e_touch(e, e->led[led].at.x * KEY, e->led[led].at.y * KEY, e->led[led].at.z * KEY, 1, time);
}

void v4e_pointer(struct v4e *e, double x, double y, double time)
{
    for (struct v4e *one = e; e && one < e + e->slots; one++) {
        if (!isfinite(x) || !isfinite(y)) {  /* nobody knows where it is */
            one->steps = 0;
            continue;
        }
        struct step now = {clock_at(one, time), clamp(x, 0, 1), clamp(y, 0, 1), 0};
        struct step *last = &one->path[(one->path_next + STEPS - 1) % STEPS], *before = &one->path[(one->path_next + STEPS - 2) % STEPS];
        if (one->steps && now.clock < last->clock)
            now.clock = last->clock;
        if (one->steps && now.clock - last->clock > .5)
            one->steps = 0;  /* nobody looked for a while: how it got here is not known */
        const int still = one->steps && now.x == last->x && now.y == last->y;
        now.far = last->far + (one->steps ? hypot(now.x - last->x, now.y - last->y) : 0);
        if (!still)
            one->moved_at = now.clock;
        if (still && one->steps > 1 && before->x == now.x && before->y == now.y) {
            last->clock = now.clock;  /* it still lies there */
            continue;
        }
        one->path[one->path_next] = now;
        one->path_next = (one->path_next + 1) % STEPS;
        one->steps = one->steps < STEPS ? one->steps + 1 : STEPS;
    }
}

void v4e_bands(struct v4e *e, const float *levels, size_t count)
{
    if (!e)
        return;
    struct sound *s = &e->sound;
    memset(s->raw, 0, sizeof s->raw);
    s->raw_bass = 0;
    for (size_t bar = 0; levels && count && bar < BARS; bar++) {
        size_t from = bar * count / BARS, to = (bar + 1) * count / BARS;
        for (size_t i = from; i < (to > from ? to : from + 1); i++)
            s->raw[bar] = fmax(s->raw[bar], clamp(levels[i], 0, 1));
    }
    for (size_t i = 0; levels && i < count && i * 110 < count * 27; i++)  /* up to about 150 Hz */
        s->raw_bass = fmax(s->raw_bass, clamp(levels[i], 0, 1));
    for (int i = 1; i < e->slots; i++) {
        memcpy(e[i].sound.raw, s->raw, sizeof s->raw);
        e[i].sound.raw_bass = s->raw_bass;
    }
}

void v4e_music(struct v4e *e, const struct v4e_music *now)
{
    if (!e)
        return;
    struct v4e_music m = now ? *now : (struct v4e_music){0};
    m.side = isfinite(m.side) ? clamp(m.side, -1, 1) : 0;
    m.tempo = clamp(m.tempo, 0, 1000);
    m.beat = isfinite(m.beat) ? wrap(m.beat) : 0;
    m.bar = isfinite(m.bar) ? wrap(m.bar) : 0;
    double *plain[] = {&m.level, &m.energy, &m.bass, &m.middle, &m.treble, &m.kick, &m.snare, &m.hat, &m.sure, &m.bright, &m.rough, &m.wide, &m.drop};
    for (size_t i = 0; i < sizeof plain / sizeof *plain; i++)
        *plain[i] = clamp(*plain[i], 0, 1);
    for (int i = 0; i < V4E_NOTES; i++)
        m.chroma[i] = clamp(m.chroma[i], 0, 1);
    for (int i = 0; i < V4E_KEYS; i++)
        m.key[i] = clamp(m.key[i], 0, 1);
    for (int i = 0; i < V4E_RANGES; i++) {
        m.left[i] = clamp(m.left[i], 0, 1);
        m.right[i] = clamp(m.right[i], 0, 1);
    }
    for (int i = 0; i < V4E_WAVE; i++)
        m.wave[i] = isfinite(m.wave[i]) ? clamp(m.wave[i], -1, 1) : 0;
    for (int i = 0; i < e->slots; i++)
        e[i].music = m;
}

int v4e_follow(struct v4e *e, uint32_t slot, const double *turns, size_t count)
{
    if (!e || slot >= (uint32_t)e->slots || (turns && count != (size_t)e->device_count))
        return -1;
    for (size_t i = 0; turns && i < count; i++)
        if (!isfinite(turns[i]))
            return -1;
    if (turns && !e[slot].follows)
        start_fade(e);
    e[slot].follows = turns != NULL;
    if (turns)
        memcpy(e[slot].turn, turns, count * sizeof *turns);
    return 0;
}

int v4e_overlay(struct v4e *e, uint32_t slot, const int32_t *colors, size_t count, int at_once)
{
    if (!e || slot >= (uint32_t)e->slots || (colors && count != (size_t)e->led_count))
        return -1;
    int32_t *overlay = e[slot].overlay;
    int changed = 0;
    for (int i = 0; i < e->led_count; i++) {
        int32_t c = !colors ? V4E_PATTERN : colors[i] >= 0 ? colors[i] & 0xFFFFFF : colors[i] == V4E_BELOW ? V4E_BELOW : V4E_PATTERN;
        changed |= c != overlay[i] && e->led[i].zone != V4E_NODE;
        overlay[i] = c;
    }
    if (changed && !at_once)
        start_fade(e);
    return 0;
}

int v4e_picture(struct v4e *e, uint32_t slot, const float *colors, size_t count)
{
    if (!e || slot >= (uint32_t)e->slots || (colors && count != (size_t)e->led_count))
        return -1;
    e[slot].pictured = colors != NULL;
    for (size_t i = 0; colors && i < count * 4; i++)
        e[slot].picture[i / 4][i % 4] = isfinite(colors[i]) ? (float)clamp(colors[i], 0, 1) : 0;
    return 0;
}

int v4e_cells(const uint8_t *pixels, int32_t columns, int32_t rows, int32_t side, const float light[256], float *out)
{
    if (!pixels || !light || !out || columns < 1 || rows < 1 || side < 1 || columns > 8192 || rows > 8192)
        return -1;
    for (int32_t y = 0; y < rows; y += side)
        for (int32_t x = 0; x < columns; x += side) {
            const int32_t bottom = y + side < rows ? y + side : rows, right = x + side < columns ? x + side : columns;
            float sum[3] = {0};
            for (int32_t v = y; v < bottom; v++)
                for (const uint8_t *p = pixels + 4 * ((size_t)v * (size_t)columns + (size_t)x), *end = p + 4 * (right - x); p < end; p += 4)
                    for (int k = 0; k < 3; k++)
                        sum[k] += light[p[2 - k]];
            for (int k = 0; k < 3; k++)
                *out++ = sum[k] / (float)((bottom - y) * (right - x));
        }
    return 0;
}

int v4e_weigh(const float *cells, int32_t count, const int32_t *first, const int32_t *cell, const float *weight, int32_t lights, float *out)
{
    if (!cells || !first || !cell || !weight || !out || count < 1 || lights < 1 || first[0] != 0)
        return -1;
    for (int32_t i = 0; i < lights; i++)
        if (first[i + 1] < first[i])
            return -1;
    for (int32_t i = 0; i < first[lights]; i++)
        if (cell[i] < 0 || cell[i] >= count)
            return -1;
    for (int32_t i = 0; i < lights; i++, out += 3) {
        out[0] = out[1] = out[2] = 0;
        for (int32_t n = first[i]; n < first[i + 1]; n++)
            for (int k = 0; k < 3; k++)
                out[k] += weight[n] * cells[3 * (size_t)cell[n] + (size_t)k];
    }
    return 0;
}

/* Notes when this LED turns from getting darker to getting brighter, or back. Bits 0 and 1: it just turned up
 * or down in luminance and has now flashed three times within a second. Bits 2 and 3: the same in red. */
static int watch(struct watch *w, struct rgb c, double clock)
{
    const struct judged seen = judge(c);
    const double least[2] = {FLASH, RED};
    int fast = 0;
    for (int n = 0; n < 2; n++) {
        const double v = seen.value[n];
        w->low[n] = fmin(w->low[n], v);
        w->high[n] = fmax(w->high[n], v);
        const int up = w->way[n] <= 0 && v - w->low[n] >= least[n] && (n || w->low[n] < .8);
        const int down = w->way[n] >= 0 && w->high[n] - v >= least[n] && (n || v < .8);
        if (up || down) {
            w->way[n] = up ? 1 : -1;
            w->low[n] = w->high[n] = v;
            w->when[n][w->next[n]] = w->last[n] = clock;
            w->next[n] = (w->next[n] + 1) % REVERSALS;
        }
        if (clock - w->last[n] < TOGETHER && clock - w->when[n][w->next[n]] <= 1)  /* the oldest of the last six */
            fast |= (w->way[n] > 0 ? 1 : 2) << 2 * n;
    }
    return fast;
}

/* The touches this frame can still see, and for water, the ones that fall in now. */
static void see_touches(struct v4e *e, struct frame *f, double before)
{
    const double *v = e->look.value;
    const double life = (v[V4E_SECONDS] > 0 ? v[V4E_SECONDS] : 6 * v[V4E_DECAY]) + (f->room > 0 ? 2 * f->room / f->speed : 0);
    const int reacts = PATTERNS[e->look.pattern].info.reacts, keys = reacts == V4E_TO_KEYS || reacts & V4E_AND_KEYS, wet = is_water(e) && keys;
    const int kept = keys && (PATTERNS[e->look.pattern].draw == chemical || PATTERNS[e->look.pattern].draw == marbles);
    const int stormy = PATTERNS[e->look.pattern].draw == storm;
    for (int i = 0; i < TOUCHES; i++) {
        struct touch *p = &e->touch[(e->touch_next + i) % TOUCHES];  /* oldest first */
        if (!p->id)
            continue;
        if (p->clock > e->clock)  /* the caller's clock went back: nothing starts later than now */
            p->clock = e->clock;
        const double age = e->clock - p->clock;
        if (wet && !p->landed)
            splash(e, (struct v4e_place){p->at.x * KEY, p->at.y * KEY, p->at.z * KEY}, p->strength, fmax(p->clock, before));
        if (kept && !p->landed)
            keep_touch(&e->water, (struct v4e_place){p->at.x * KEY, p->at.y * KEY, 0}, p->strength * fmax(.1, v[V4E_STRENGTH]), fmax(p->clock, before));
        if (stormy && !p->landed)
            storm_press(&e->storm, &f->bolts, p->at.x / f->zoom, p->at.y / f->zoom, fmax(0, f->bolts.passed - age / e->tempo));
        p->landed = 1;
        if (age < life)
            f->touch[f->touches++] = (struct visible){p->at, age, p->strength, p->id};
    }
}

static void fall(struct v4e *e, double before)  /* drops of rain: up to 6 per second */
{
    const double rate = .5 + 5.5 * e->look.value[V4E_DENSITY];
    const uint64_t seed = (uint64_t)e->look.value[V4E_SEED];
    for (double n = floor(fmax(before, e->clock - 2) * rate); n <= floor(e->clock * rate); n++) {
        double at = (n + chance(seed, whole(n), 151)) / rate;
        if (at > before && at <= e->clock)
            splash(e, (struct v4e_place){e->desk[0] + (e->desk[2] - e->desk[0]) * chance(seed, whole(n), 152),
                                         e->desk[1] + (e->desk[3] - e->desk[1]) * chance(seed, whole(n), 153), 0}, .5 + .7 * chance(seed, whole(n), 154), at);
    }
}

static uint8_t byte(double v) { return (uint8_t)(clamp(v, 0, 1) * 255 + .5); }

static struct rgb compose(struct rgb b, struct rgb c, const struct v4e_look *look)
{
    const double k = look->opacity;
    const struct rgb part = dim(c, k);
    switch (look->blend) {
    case V4E_ADD: return (struct rgb){fmin(1, b.r + part.r), fmin(1, b.g + part.g), fmin(1, b.b + part.b)};
    case V4E_LIGHTEN: return (struct rgb){fmax(b.r, part.r), fmax(b.g, part.g), fmax(b.b, part.b)};
    case V4E_MULTIPLY: return (struct rgb){b.r * (1 - k + part.r), b.g * (1 - k + part.g), b.b * (1 - k + part.b)};
    case V4E_SCREEN: return (struct rgb){b.r + part.r - b.r * part.r, b.g + part.g - b.g * part.g, b.b + part.b - b.b * part.b};
    default: return blend(b, c, k);
    }
}

/* A wave from a press, a beat or a drop, on the one light of a device: where it is the strongest, so from when it first
 * touches the light until it has passed all of it. A mean in which strong places count far more, so that no other wave
 * takes over with a jump. The way from one point to the next is drawn too, or a thin ring would flicker between them. */
static struct rgb touched(const struct frame *f, draw *paint, const struct led *k, int own)
{
    const struct v4e *e = f->e;
    const int first = k->first + (k->around ? k->points : 0), count = k->around ? k->around : k->points;
    const double thick = e->look.value[V4E_THICKNESS], grain = thick > 0 ? fmax(6, thick / 8) : 10;  /* a crest is hardly weaker halfway */
    const struct lab empty = to_lab(e->background);
    struct lab sum = {0};
    double all = 0;
    for (int j = first; j < first + count; j++) {
        const int next = j + 1 < first + count ? j + 1 : j;
        const struct v4e_point p = e->point[j], q = e->point[next];
        const struct v4e_place a = e->place[j], b = e->place[next];
        const int steps = (int)clamp(ceil(apart(a, b) / grain), 1, 64);
        for (int n = 0; n < steps; n++) {
            const double u = (double)n / steps, x = (p.x + (q.x - p.x) * u) / KEY, y = (p.y + (q.y - p.y) * u) / KEY;
            const struct v4e_place at = {(a.x + (b.x - a.x) * u) / KEY, (a.y + (b.y - a.y) * u) / KEY, (a.z + (b.z - a.z) * u) / KEY};
            const struct rgb c = paint(f, &(struct spot){x / f->zoom, y / f->zoom, own ? (struct v4e_place){x, y, 0} : at, 0, k, k->id});
            if (!memcmp(&c, &e->background, sizeof c))
                continue;
            const struct lab here = to_lab(c);
            const double far = pow(here.l - empty.l, 2) + pow(here.a - empty.a, 2) + pow(here.b - empty.b, 2), weight = pow(far, 8);
            sum = (struct lab){sum.l + weight * here.l, sum.a + weight * here.a, sum.b + weight * here.b, sum.c + weight * here.c};
            all += weight;
        }
    }
    return all > 0 ? revive((struct lab){sum.l / all, sum.a / all, sum.b / all, sum.c / all}) : e->background;
}

static void draw_layer(struct v4e *e, struct rgb *canvas, int bottom, double passed)
{
    const double *v = e->look.value, before = e->previous, step = passed * e->tempo;
    const struct v4e_pattern *info = &PATTERNS[e->look.pattern].info;
    draw *const paint = PATTERNS[e->look.pattern].draw;
    const int how = PATTERNS[e->look.pattern].how;
    const double seconds = v[V4E_SECONDS] > 0 ? v[V4E_SECONDS] : v[V4E_MINUTES] > 0 ? 60 * v[V4E_MINUTES] * e->tempo  /* by the clock on the wall */
                                                             : how & ALONG ? 1 / v[V4E_SPEED] : 1;  /* so that the phase is in mm */
    if (e->follows)  /* and goes on from there, if it ends */
        e->phase = v[V4E_REVERSE] > 0 ? -e->turn[0] : e->turn[0];
    else
        e->phase += step / seconds;

    struct frame f = {
        .e = e, .clock = e->clock, .seconds = seconds, .scale = fmax(1, v[V4E_SCALE]) / KEY, .density = v[V4E_DENSITY],
        .softness = v[V4E_SOFTNESS], .randomness = v[V4E_RANDOMNESS],
        .c = cos(v[V4E_DIRECTION] * PI / 180), .s = sin(v[V4E_DIRECTION] * PI / 180),
        .speed = fmax(1, v[V4E_SPEED]) / KEY, .thick = fmax(1, v[V4E_THICKNESS]) / KEY, .sharp = v[V4E_SHARPNESS],
        .strength = v[V4E_STRENGTH], .decay = fmax(.05, v[V4E_DECAY]), .intensity = v[V4E_INTENSITY],
        .per_key = v[V4E_PER_KEY] > 0, .mirror = v[V4E_MIRROR] > 0, .seed = hash((uint64_t)v[V4E_SEED], 5, 5), .touch = e->seen,
        .room = v[V4E_ROOM] > 0 && e->reach >= 1 ? (e->reach + hypot(e->desk[2] - e->desk[0], e->desk[3] - e->desk[1]) / 2) / KEY : 0,
    };
    if (paint == drop)
        f.speed = f.scale / f.seconds;
    /* Where far lights are: in their place, or held at the desk's edge if the pattern ends there. Or the picture is as
     * large as the room, and all in it larger by as much, as lamps are farther apart than keys. */
    const int vast = f.room > 0 && !(how & ENDLESS), own = v[V4E_SPREAD] > 0 && !vast, held = !own && !(how & ENDLESS) && !vast;
    f.zoom = vast ? clamp(height_of(&e->room) / fmax(1, height_of(&e->all)), 1, 10) : 1;
    const struct box room = {e->room.left / f.zoom, e->room.right / f.zoom, e->room.top / f.zoom, e->room.bottom / f.zoom,
                             e->room.cx / f.zoom, e->room.cy / f.zoom};
    /* The screen is the desk, whatever stands on it, so nothing that is moved there or far away changes the way of the pointer. */
    struct box screen = {e->desk[0] / KEY, e->desk[2] / KEY, e->desk[1] / KEY, e->desk[3] / KEY, 0, 0};
    finish(&screen);
    const double beside = how & MOVING ? f.zoom * (v[V4E_THICKNESS] > 0 ? v[V4E_THICKNESS] : v[V4E_SCALE]) / 8 : 1e9;
    if ((paint == water || paint == chemical || paint == marbles) && e->water.stamp != e->layout_total) {
        if (paint == water)
            set_water(e);
        else if (paint == chemical)
            set_medium(e);
        else
            set_marbles(e);
        e->water.stamp = e->layout_total;
    }
    if (paint == storm) {
        const struct box *b = vast ? &room : &e->all;
        f.bolts = (struct storm_look){.every = v[V4E_EVERY], .branches = v[V4E_BRANCHES], .thick = v[V4E_BOLT] / KEY, .softness = f.softness, .decay = f.decay,
                                      .kind = (int)v[V4E_KIND], .from = (int)v[V4E_STRIKES], .seed = f.seed, .passed = passed, .faster = e->tempo,
                                      .led = e->led, .leds = e->led_count, .zoom = f.zoom, .left = b->left, .right = b->right, .top = b->top, .bottom = b->bottom};
        e->background = unpack((uint32_t)v[V4E_BACKGROUND]);
        f.bolts.ripple = calm_ripple(&f);
        storm_open(&e->storm, &f.bolts, e->last);
    }
    see_touches(e, &f, before);
    if (paint == storm)
        storm_close(&e->storm, &f.bolts);
    if (how & PLAYED)  /* what nobody saw doesn't count */
        play_on(e, paint, passed <= PAUSE ? step * info->range[V4E_SECONDS].standard / seconds : 0);
    if (info->reacts == V4E_TO_POINTER)
        see_pointer(e, &f, paint, before);
    if (info->reacts == V4E_TO_SOUND)
        hear(e, passed);
    if (how & MUSICAL)
        music_run(e, paint, passed);
    if (paint == water) {
        if (info->reacts == V4E_TO_SOUND)
            drop_beats(e, passed);
        else if (info->reacts == V4E_TO_NOTHING)
            fall(e, before);
        water_run(&e->water, e->clock);
        look_far(e);
    }
    if (paint == chemical)
        medium_run(e);
    if (paint == marbles)
        marbles_run(e);

    if (how & SCENE)
        run_scene(e, how / 128, step);
    if (paint == typed)
        build_on(e, step);
    if (how & SWEPT)
        set_plane(e, &f, paint);

    /* What the pattern is drawn on: its own background, what is below, or a color its blend mode leaves out. */
    const int through = !bottom && !e->look.solid, normal = bottom || e->look.blend == V4E_NORMAL;
    const int source = !bottom && e->look.from >= 0 && e->look.from < e->led_count ? e->look.from : -1;
    const double way = v[V4E_REVERSE] > 0 && !(how & ALONG) ? -1 : 1, empty = e->look.blend == V4E_MULTIPLY;
    e->background = through ? (struct rgb){empty, empty, empty} : unpack((uint32_t)v[V4E_BACKGROUND]);
    const struct rgb followed = source >= 0 ? canvas[source] : (struct rgb){0};
    for (int i = 0; i < e->led_count; i++) {
        const struct led *k = &e->led[i];
        const struct rgb below = bottom ? (struct rgb){0} : canvas[i];
        if (e->overlay[i] == V4E_BELOW) {
            canvas[i] = below;
            continue;
        }
        if (through && normal)
            e->background = below;
        e->followed = source >= 0 ? followed : e->background;
        f.stage = own && k->zone != V4E_NODE ? &e->own[k->device] : info->reacts == V4E_TO_POINTER ? &screen : &e->all;
        f.ox = f.stage->left + width_of(f.stage) * v[V4E_ORIGIN_X];
        f.oy = f.stage->top + height_of(f.stage) * v[V4E_ORIGIN_Y];
        if (vast)
            f.stage = &room;
        const int tiled = how & TILED && f.stage == &e->all;
        struct box tile;
        if (tiled)
            f.stage = &tile;
        f.t = e->follows ? e->turn[k->device] : way * (e->phase + clamp(e->device[k->device].early, -10, 10) * e->tempo / seconds);
        if (paint == line_ && (!i || k[-1].device != k->device))
            set_lines(&f);
        if (paint == fireflies && (f.flown != f.stage || (i && k[-1].device != k->device)))
            place_flies(&f);
        if (info->reacts == V4E_TO_POINTER && (f.laid != f.stage || (i && k[-1].device != k->device)))
            lay_out(e, &f, paint);
        struct rgb c = {0};
        struct lab sum = {0};
        const struct v4e_place place = e->place[k->first + k->place];
        int count = 0;
        const int whole_light = how & TOUCHED && k->alone && k->points > 1;
        for (int j = 0; j < k->points && e->overlay[i] < 0 && !whole_light; j++) {
            const struct v4e_place real = e->place[k->first + j];
            const struct v4e_point p = held ? hold(e->desk, e->point[k->first + j]) : e->point[k->first + j];
            if (j != k->place && apart(real, place) > beside)
                continue;
            if (tiled) {  /* light strips around the keyboard, up to a key beside its own keys, still belong to its picture */
                const double w = width_of(&e->tile) + 1, h = height_of(&e->tile) + 1, on = fmax(fabs(p.x / KEY - e->tile.cx) - width_of(&e->tile) / 2, fabs(p.y / KEY - e->tile.cy) - height_of(&e->tile) / 2) > 1;
                const double x = on * w * floor((p.x / KEY - e->tile.left + .5) / w), y = on * h * floor((p.y / KEY - e->tile.top + .5) / h);
                tile = (struct box){e->tile.left + x, e->tile.right + x, e->tile.top + y, e->tile.bottom + y, e->tile.cx + x, e->tile.cy + y};
            }
            const struct v4e_place at = own || held ? (struct v4e_place){p.x / KEY, p.y / KEY, 0} : (struct v4e_place){real.x / KEY, real.y / KEY, real.z / KEY};
            c = paint(&f, &(struct spot){p.x / KEY / f.zoom, p.y / KEY / f.zoom, at, j, k, node_at(e->offsets_seed, p.x / KEY, p.y / KEY)});
            count++;
            if (k->points > 1) {
                struct lab here = to_lab(c);
                sum = (struct lab){sum.l + here.l, sum.a + here.a, sum.b + here.b, sum.c + here.c};
            }
        }
        if (e->overlay[i] >= 0)
            c = unpack((uint32_t)e->overlay[i]);
        else if (whole_light)
            c = touched(&f, paint, k, own);
        else if (k->points > 1)
            c = revive((struct lab){sum.l / count, sum.a / count, sum.b / count, sum.c / count});
        canvas[i] = normal ? blend(below, c, e->look.opacity) : compose(below, c, &e->look);
    }
}

/* A light of a device that was moved: what it showed and how much it flashed belongs to where it was. It goes on with what the
 * light of another device showed here, or with the picture as it is. */
static void arrive(struct v4e *e, int i)
{
    const struct led *k = &e->led[i];
    double nearest = .5;
    int there = -1;
    for (int j = 0; j < e->led_count; j++) {
        const double d = e->led[j].device == k->device || e->led[j].zone == V4E_NODE || e->moved[e->led[j].device] > 0 ? 1 : hypot(e->led[j].x - k->x, e->led[j].y - k->y);
        if (d < nearest) {
            nearest = d;
            there = j;
        }
    }
    e->shown[i] = there >= 0 ? e->shown[there] : e->canvas[i];
    if (there >= 0) {
        e->watch[i] = e->watch[there];
        e->calm[k->device] = fmax(e->calm[k->device], e->calm[e->led[there].device]);
    }
}

int v4e_render(struct v4e *e, const struct v4e_look *looks, size_t count, double tempo, double brightness, double time,
               uint8_t *out, size_t size)
{
    if (!e || !looks || !count || count > (size_t)e->slots || !out || !e->led_count || size != (size_t)e->led_count * 3)
        return -1;
    const int first = !e->drawn, layers = (int)count;
    int changed = 0, still = 0, used[V4E_LAYERS] = {0};
    for (int i = 0; i < layers; i++) {
        const int slot = looks[i].slot;
        if (slot < 0 || slot >= e->slots || used[slot]++)
            return -1;
        still += !looks[i].play;
        changed |= !looks[i].play && (!e[slot].drawing || memcmp(looks + i, &e[slot].asked, sizeof *looks));
    }
    changed |= still != e->still;
    const double passed = !first && isfinite(time) ? clamp(time - e->last, 0, LONGEST) : 0;
    e->now += passed;
    e->fade = fmax(0, e->fade - passed);
    if (changed)
        start_fade(e);
    e->drawn = layers;
    e->still = still;
    for (struct v4e *one = e; one < e + e->slots; one++) {
        one->last = isfinite(time) ? time : one->last;
        one->tempo = isfinite(tempo) ? clamp(tempo, .05, 10) : 1;
        one->previous = one->clock;
        one->clock += passed * one->tempo;
        one->started = 1;
        one->drawing = one->drawing && used[one - e];
        for (int i = 0; i < TOUCHES && !used[one - e]; i++)
            one->touch[i].landed = 1;  /* a layer that is added later does not catch up on them */
    }
    for (int i = 0; i < layers; i++) {
        struct v4e *one = e + looks[i].slot;
        if (!one->drawing || memcmp(looks + i, &one->asked, sizeof *looks)) {
            take_look(one, looks + i);
            one->water.stamp = 0;
        }
        one->marked *= one->drawing;
        one->drawing = 1;
        draw_layer(one, e->canvas, i == 0, passed);
    }

    brightness = isfinite(brightness) ? clamp(brightness, 0, 1) : 1;
    const double faded = e->fade / FADE;
    int flashing[V4E_DEVICES][4] = {{0}}, lights[V4E_DEVICES] = {0};
    e->calming = 0;
    for (int i = 0; i < e->led_count; i++)
        if (e->moved[e->led[i].device] > 0 && e->now - e->moved[e->led[i].device] > STILL)
            arrive(e, i);
    for (int d = 0; d < e->device_count; d++)
        if (e->now - e->moved[d] > STILL)
            e->moved[d] = 0;
    for (int i = 0; i < e->led_count; i++) {
        const int d = e->led[i].device;
        const double level = brightness * (isfinite(e->device[d].brightness) ? clamp(e->device[d].brightness, 0, 1) : 1);
        struct rgb c = e->canvas[i];
        if (faded > 0)
            c = blend(c, e->from[i], faded);
        const int fast = watch(&e->watch[i], dim(c, level), e->now);
        for (int n = 0; n < 4; n++)
            flashing[d][n] += fast >> n & 1;
        lights[d]++;
        const double slow = fmax(CALM * e->calm[d], clamp(e->device[d].smooth, 0, 10));
        e->calming |= e->calm[d] > 0;
        if (slow > 0 && !first)
            c = blend(e->shown[i], c, 1 - exp(-passed / slow));
        e->shown[i] = c;
        out[3 * i] = byte(c.r * level);
        out[3 * i + 1] = byte(c.g * level);
        out[3 * i + 2] = byte(c.b * level);
    }
    for (int d = 0; d < e->device_count; d++) {
        const int *n = flashing[d], most = (int)fmax(4 * fmax(n[0], n[1]), 6 * fmax(n[2], n[3]));
        e->calm[d] = most > lights[d] ? 1 : fmax(0, e->calm[d] - passed);
    }
    return 0;
}

int v4e_middle(const struct v4e *e, int led) { return e && led >= 0 && led < e->led_count ? e->led[led].place : -1; }
int v4e_calming(const struct v4e *e) { return e ? e->calming : 0; }
