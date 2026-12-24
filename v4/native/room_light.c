/*
 * How light travels through a room of boxes and upright cylinders, for v4/engine/room_light.py. Pure arithmetic: no
 * system calls, no memory of its own, and the caller's arrays are the only output. Lengths are millimetres.
 *
 * v4r_direct:   what each light gives to every patch, by the inverse square of the distance and the cosine at the
 *               patch, where nothing stands in between. Or only what a move has changed of that.
 * v4r_exchange: which share of what each patch sees is taken up by each other patch (the view factor), so that
 *               light can bounce between matt surfaces.
 */
#include <math.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>

#ifdef _WIN32
#define V4R_API __declspec(dllexport)
#else
#define V4R_API __attribute__((visibility("default")))
#endif

#define PI 3.14159265358979323846f
#define OFF .5f /* mm: rays start and end this far in front of a patch, or it would shade itself */

struct v4r_patch { float middle[3], across[3], down[3], front[3]; };  /* across and down: half its sides; front: length 1 */
struct v4r_piece { float middle[3], share, half[3]; };  /* of the light: a straight line from middle - half to middle + half, or if half is 0 a point */
struct v4r_light {  /* `points` pieces from number `first` on shine as one, strongest toward `aim`, with cos^power beside that; power 0: all around */
    float aim[3], power, lumens;
    int32_t own, first, points, fresh;  /* own: solids of this thing don't shade it. fresh: it isn't as it was the last time */
};
struct v4r_solid { float middle[3], half[3], c, s, ball; int32_t round, thing; };  /* c, s: cosine and sine of its angle; ball: half its diagonal */

enum { MOST = 4096 };  /* solids; the 200 things of a room have at most 1600, twice that when all of them moved */
enum { PARTS = 128 };  /* a piece of a line is taken as so many points at most */
enum { RUN = 8, RAYS = 4 * RUN };  /* patches that are looked at together, and the ways to their quarters */

struct v4r_rays { size_t count; float end[3][RAYS], part[RAYS]; };  /* part: what arrives there if nothing is between */

static float dot(const float *a, const float *b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }

/* The solids that could stand between anything within `near` of a and anything within `near` of b, by the balls around
 * them. A handful of all, so the exact test below has little left to do for the many rays of one pair. */
static size_t between(const struct v4r_solid *solid, const uint16_t *which, size_t count, const float *a, const float *b, float near, int32_t own, uint16_t *found)
{
    const float way[3] = {b[0] - a[0], b[1] - a[1], b[2] - a[2]}, over = 1 / fmaxf(dot(way, way), 1e-6f);
    size_t kept = 0;
    for (size_t n = 0; n < count && n < MOST; n++) {
        const uint16_t number = which ? which[n] : (uint16_t)n;
        const struct v4r_solid *k = solid + number;
        const float to[3] = {k->middle[0] - a[0], k->middle[1] - a[1], k->middle[2] - a[2]};
        float t = dot(to, way) * over;
        t = t < 0 ? 0 : t > 1 ? 1 : t;
        const float x = to[0] - t * way[0], y = to[1] - t * way[1], z = to[2] - t * way[2];
        found[kept] = number;
        kept += (k->thing != own) & (x * x + y * y + z * z < (k->ball + near) * (k->ball + near));
    }
    return kept;
}

/* Whether the way from a to b runs through the box around a solid, made larger by `near` on all sides; if so, from where to
 * where, 0 to 1, and in the box's own directions. */
static int meets(const struct v4r_solid *k, const float *a, const float *b, float near, float *from, float *way, float *in, float *out)
{
    const float x = a[0] - k->middle[0], y = a[1] - k->middle[1], dx = b[0] - a[0], dy = b[1] - a[1];
    from[0] = x * k->c + y * k->s;
    from[1] = y * k->c - x * k->s;
    from[2] = a[2] - k->middle[2];
    way[0] = dx * k->c + dy * k->s;
    way[1] = dy * k->c - dx * k->s;
    way[2] = b[2] - a[2];
    *in = 0;
    *out = 1;
    for (int n = 0; n < 3; n++) {
        const float over = 1 / (fabsf(way[n]) > 1e-6f ? way[n] : 1e-6f), half = k->half[n] + near;  /* nearly parallel: far out or far in */
        const float t0 = (-half - from[n]) * over, t1 = (half - from[n]) * over;
        const float first = t0 < t1 ? t0 : t1, last = t0 < t1 ? t1 : t0;
        *in = first > *in ? first : *in;
        *out = last < *out ? last : *out;
    }
    return *in < *out;
}

/* Of the way between top and bottom of a cylinder, is any part within the circle? In units where the circle has radius 1. */
static int within(const struct v4r_solid *k, const float *from, const float *way, float in, float out)
{
    const float u = from[0] / k->half[0], v = from[1] / k->half[1], du = way[0] / k->half[0], dv = way[1] / k->half[1];
    const float speed = du * du + dv * dv, nearest = speed > 0 ? fminf(out, fmaxf(in, -(u * du + v * dv) / speed)) : in;
    const float p = u + nearest * du, q = v + nearest * dv;
    return p * p + q * q < 1;
}

static int blocked(const struct v4r_solid *solid, const uint16_t *which, size_t count, const float *a, const float *b)
{
    for (size_t j = 0; j < count; j++) {
        const struct v4r_solid *k = solid + which[j];
        float from[3], way[3], in, out;
        if (meets(k, a, b, 0, from, way, &in, &out) && (!k->round || within(k, from, way, in, out)))
            return 1;
    }
    return 0;
}

/* blocked() for many ways from the place a: marks those that are. One solid after the other, so that a compiler can take
 * several ways at a time. */
static void shade(const struct v4r_solid *solid, const uint16_t *which, size_t count, const float *a, const struct v4r_rays *to, int32_t *dark)
{
    const size_t rays = to->count;
    for (size_t j = 0; j < count; j++) {
        const struct v4r_solid *k = solid + which[j];
        const float c = k->c, s = k->s, x = a[0] - k->middle[0], y = a[1] - k->middle[1];
        const float from[3] = {x * c + y * s, y * c - x * s, a[2] - k->middle[2]};
        float way[3][RAYS], in[RAYS], out[RAYS];
        for (size_t q = 0; q < rays; q++) {
            const float dx = to->end[0][q] - a[0], dy = to->end[1][q] - a[1];
            way[0][q] = dx * c + dy * s;
            way[1][q] = dy * c - dx * s;
            way[2][q] = to->end[2][q] - a[2];
            in[q] = 0;
            out[q] = 1;
        }
        for (int n = 0; n < 3; n++) {
            const float low = -k->half[n] - from[n], high = k->half[n] - from[n];
            for (size_t q = 0; q < rays; q++)
                way[n][q] = fabsf(way[n][q]) > 1e-6f ? way[n][q] : 1e-6f;
            for (size_t q = 0; q < rays; q++) {
                const float over = 1 / way[n][q], t0 = low * over, t1 = high * over;
                const float first = t0 < t1 ? t0 : t1, last = t0 < t1 ? t1 : t0;
                in[q] = first > in[q] ? first : in[q];
                out[q] = last < out[q] ? last : out[q];
            }
        }
        if (k->round)
            for (size_t q = 0; q < rays; q++) {
                const float line[3] = {way[0][q], way[1][q], way[2][q]};
                dark[q] |= in[q] < out[q] && within(k, from, line, in[q], out[q]);
            }
        else
            for (size_t q = 0; q < rays; q++)
                dark[q] |= in[q] < out[q];
    }
}

/* The same as between(), for the ways to a whole ball around b, and closer: a plate or a leg fills little of its own ball. */
static size_t around(const struct v4r_solid *solid, const uint16_t *which, size_t count, const float *a, const float *b, float ball, int32_t own, uint16_t *found)
{
    const size_t some = between(solid, which, count, a, b, ball, own, found);
    size_t kept = 0;
    for (size_t j = 0; j < some; j++) {
        float from[3], way[3], in, out;
        found[kept] = found[j];
        kept += (size_t)meets(solid + found[j], a, b, ball, from, way, &in, &out);
    }
    return kept;
}

static float corner(float x, float y, float h) { return atanf(x * y / (h * sqrtf(x * x + y * y + h * h))); }

/* The share of the light that arrives at a place from a matt rectangle: Lambert's formula for a polygon, cut off at the
 * horizon of the place. A place that shines gives a rectangle the same share of its light. */
static float polygon(const float *place, const float *front, const struct v4r_patch *from)
{
    float edge[5][3], up[4][3], height[4], sum = 0;
    int count = 0;
    for (int n = 0; n < 4; n++) {
        const float a = n == 1 || n == 2 ? 1 : -1, b = n > 1 ? 1 : -1;
        for (int i = 0; i < 3; i++)
            up[n][i] = from->middle[i] + a * from->across[i] + b * from->down[i] - place[i];
        height[n] = dot(up[n], front);
    }
    for (int n = 0; n < 4; n++) {
        const int m = (n + 1) % 4;
        if (height[n] > 0) {
            for (int i = 0; i < 3; i++)
                edge[count][i] = up[n][i];
            count++;
        }
        if ((height[n] > 0) != (height[m] > 0) && count < 5) {
            const float t = height[n] / (height[n] - height[m]);
            for (int i = 0; i < 3; i++)
                edge[count][i] = up[n][i] + t * (up[m][i] - up[n][i]);
            count++;
        }
    }
    for (int n = 0; n < count; n++) {
        const float *a = edge[n], *b = edge[(n + 1) % count];
        const float turn[3] = {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]};
        const float length = sqrtf(dot(turn, turn));
        if (length > 1e-9f)
            sum += atan2f(length, dot(a, b)) * dot(turn, front) / length;
    }
    return fabsf(sum) / (2 * PI);
}

static int faces(const struct v4r_patch *k, float size, const float *p, const float *aim, float power)
{
    const float way[3] = {k->middle[0] - p[0], k->middle[1] - p[1], k->middle[2] - p[2]};
    return -dot(way, k->front) >= .01f && (power <= 0 || dot(way, aim) >= -2 * size);
}

/* The same for any point of a piece: 0 only if it is for all of them. */
static int could(const struct v4r_patch *k, float size, const struct v4r_piece *s, const float *aim, float power)
{
    const float way[3] = {k->middle[0] - s->middle[0], k->middle[1] - s->middle[1], k->middle[2] - s->middle[2]};
    return fabsf(dot(s->half, k->front)) - dot(way, k->front) >= .009f && (power <= 0 || dot(way, aim) + fabsf(dot(s->half, aim)) >= -2.01f * size);
}

/* As how many points this patch sees a piece: 2.5 of them on a way as long as the light is away. Then they are off
 * by less than 1 part in 100 from the line, but nearer than an 8th of the patch it makes no difference. */
static int parts(const struct v4r_patch *k, float size, const struct v4r_piece *s, float length)
{
    int count = 1;
    if (length <= 0)
        return 1;
    float way[3] = {k->middle[0] - s->middle[0], k->middle[1] - s->middle[1], k->middle[2] - s->middle[2]};
    const float along = dot(way, s->half) / (length * length), t = along < -1 ? -1 : along > 1 ? 1 : along;
    const float height = fabsf(dot(way, k->front)) - fabsf(dot(s->half, k->front));  /* of its lower end */
    for (int i = 0; i < 3; i++)
        way[i] -= t * s->half[i];
    const float gap = fmaxf(fmaxf(sqrtf(dot(way, way)) - 1.5f * size, height) * .4f, size / 8);
    while (count < PARTS && 2 * length > gap * (float)count)
        count *= 2;
    return count;
}

/* How strongly one point lights a patch that faces it, in 1 / mm2 before the candela, if nothing stands between: adds the
 * parts of its four quarters to the rays. Four, so that the edge of a shadow is not only on or off, and a near light is not taken as far. */
static void shine(const struct v4r_patch *k, float wide, float high, const float *p, const float *aim, float power, struct v4r_rays *rays)
{
    const float size = fmaxf(wide, high), way[3] = {k->middle[0] - p[0], k->middle[1] - p[1], k->middle[2] - p[2]};
    const float height = -dot(way, k->front), r2 = dot(way, way);
    for (int q = 0; q < 4; q++) {
        const float a = q & 1 ? .5f : -.5f, b = q & 2 ? .5f : -.5f;
        const size_t at = rays->count++;
        float to[3];
        for (int i = 0; i < 3; i++) {
            to[i] = way[i] + a * k->across[i] + b * k->down[i];
            rays->end[i][at] = p[i] + to[i] + OFF * k->front[i];
        }
        const float d2 = dot(to, to);
        if (r2 > 25 * size * size) {
            const float straight = power > 0 ? fmaxf(dot(to, aim) / sqrtf(d2), 0) : 1;
            rays->part[at] = (power <= 0 || power == 1 ? straight : powf(straight, power)) * height / (d2 * sqrtf(d2));
            continue;
        }
        /* Near: exactly what this quarter gets, of a light that shines all around and of one that shines as a matt surface.
         * For other powers, the power of the mean cosine. */
        const float x = dot(to, k->across) / wide, y = dot(to, k->down) / high, w = wide / 2, h = high / 2;
        float part = corner(x + w, y + h, height) - corner(x - w, y + h, height) - corner(x + w, y - h, height) + corner(x - w, y - h, height);
        if (power > 0) {
            struct v4r_patch quarter = *k;
            for (int i = 0; i < 3; i++) {
                quarter.middle[i] += a * k->across[i] + b * k->down[i];
                quarter.across[i] /= 2;
                quarter.down[i] /= 2;
            }
            const float straight = PI * polygon(p, aim, &quarter);
            part = power == 1 || part <= 0 ? straight : part * powf(straight / part, power);
        }
        rays->part[at] = part / (wide * high);
    }
}

/* v4r_direct() for the patches from `start` up to, not including, `stop`. */
static void direct(const struct v4r_patch *patch, size_t start, size_t stop, const struct v4r_solid *solid, size_t solids,
                   const struct v4r_solid *moved, size_t moves, const uint8_t *stale,
                   const struct v4r_light *light, size_t lights, const struct v4r_piece *piece, float *out)
{
    for (size_t end; start < stop; start = end) {
        /* A run of neighbors, and a ball that holds them and the places on them where rays end. */
        const float *here = patch[start].middle, *last = here;
        float wide[RUN], high[RUN], middle[3], ball = 0;
        for (end = start; end < stop && end < start + RUN; end++) {
            const struct v4r_patch *k = patch + end;
            const float w = sqrtf(dot(k->across, k->across)), h = sqrtf(dot(k->down, k->down));
            const float to[3] = {k->middle[0] - last[0], k->middle[1] - last[1], k->middle[2] - last[2]}, near = 4 * fmaxf(w, h);
            if (end > start && (dot(to, to) > near * near || dot(k->front, patch[start].front) < .5f))
                break;
            wide[end - start] = w;
            high[end - start] = h;
            last = k->middle;
        }
        for (int i = 0; i < 3; i++)
            middle[i] = (here[i] + last[i]) / 2;
        for (size_t n = start; n < end; n++) {
            const float to[3] = {patch[n].middle[0] - middle[0], patch[n].middle[1] - middle[1], patch[n].middle[2] - middle[2]};
            ball = fmaxf(ball, sqrtf(dot(to, to)) + 1.5f * fmaxf(wide[n - start], high[n - start]) + 2 * OFF);
        }
        for (size_t l = 0; l < lights; l++) {
            const struct v4r_light *s = light + l;
            const struct v4r_piece *pieces = piece + s->first, *after = pieces + s->points;
            uint16_t near[MOST], few[MOST];
            int again[RUN], any = 0;
            for (size_t n = start; n < end; n++)
                any |= again[n - start] = !stale || stale[n] || s->fresh;
            for (const struct v4r_piece *p = pieces; p < after && stale && !s->fresh; p++) {
                const float length = sqrtf(dot(p->half, p->half)), wider = fmaxf(ball, length);  /* no way from the piece to the ball is farther off */
                const size_t some = around(moved, NULL, moves, p->middle, middle, wider, s->own, near);
                for (size_t n = start; n < end && some; n++) {
                    const float size = fmaxf(wide[n - start], high[n - start]);
                    if (!again[n - start] && could(patch + n, size, p, s->aim, s->power))
                        any |= again[n - start] = around(moved, near, some, p->middle, patch[n].middle, fmaxf(length, 1.5f * size + 2 * OFF), s->own, few) > 0;
                }
            }
            if (!any)
                continue;
            const float candela = 1e6f * s->lumens / (s->power <= 0 ? 4 * PI : 2 * PI / (s->power + 1));  /* 1e6 mm2 in a m2 */
            float sum[RUN] = {0};
            for (const struct v4r_piece *p = pieces; p < after; p++) {
                const float length = sqrtf(dot(p->half, p->half));
                int count[RUN] = {0}, all = 0;  /* of the points that each patch sees; all: those numbers, which are powers of 2 */
                for (size_t n = start; n < end; n++) {
                    const float size = fmaxf(wide[n - start], high[n - start]);
                    if (again[n - start] && could(patch + n, size, p, s->aim, s->power))
                        all |= count[n - start] = parts(patch + n, size, p, length);
                }
                if (!all)
                    continue;
                const size_t some = around(solid, NULL, solids, p->middle, middle, fmaxf(ball, length), s->own, near);
                for (int many = 1; many <= PARTS; many *= 2)
                    for (int j = 0; all & many && j < many; j++) {
                        const float t = (float)(2 * j + 1) / (float)many - 1;
                        const float at[3] = {p->middle[0] + t * p->half[0], p->middle[1] + t * p->half[1], p->middle[2] + t * p->half[2]};
                        struct v4r_rays rays = {.count = 0};
                        size_t whose[RUN], met = 0;
                        for (size_t n = start; n < end; n++)
                            if (count[n - start] == many && faces(patch + n, fmaxf(wide[n - start], high[n - start]), at, s->aim, s->power)) {
                                shine(patch + n, wide[n - start], high[n - start], at, s->aim, s->power, &rays);
                                whose[met++] = n - start;
                            }
                        int32_t dark[RAYS] = {0};
                        shade(solid, near, met ? some : 0, at, &rays, dark);
                        for (size_t q = 0; q < rays.count; q++)
                            sum[whose[q / 4]] += dark[q] ? 0 : rays.part[q] * p->share / (float)many;
                    }
            }
            for (size_t n = start; n < end; n++)
                if (again[n - start])
                    out[n * lights + l] = candela * sum[n - start] / 4;
        }
    }
}

/* The lux that each light gives to each patch, in out[patch * lights + light]. With `stale`, only what can have changed since the
 * last time, and the rest of `out` stays: patches marked there, fresh lights, and where one of the solids in `moved`, which holds
 * them as they were and as they are, could come between.
 * `next`, at first 0, is the first patch that nobody has taken: several threads that call this with the same one share the work. */
V4R_API void v4r_direct(const struct v4r_patch *patch, size_t patches, const struct v4r_solid *solid, size_t solids,
                        const struct v4r_solid *moved, size_t moves, const uint8_t *stale,
                        const struct v4r_light *light, size_t lights, const struct v4r_piece *piece, float *out, _Atomic size_t *next)
{
    enum { SHARE = 16 * RUN };
    for (size_t start; (start = atomic_fetch_add(next, SHARE)) < patches;)
        direct(patch, start, start + SHARE < patches ? start + SHARE : patches, solid, solids, moved, moves, stale, light, lights, piece, out);
}

/* out: to x from. out[t * froms + f] is the share of the light arriving at patch t that comes from patch f, per light
 * leaving it, seen from 2 x 2 places on t with a look at a quarter of f from each. */
V4R_API void v4r_exchange(const struct v4r_patch *to, size_t tos, const struct v4r_patch *from, size_t froms,
                          const struct v4r_solid *solid, size_t solids, float *out)
{
    for (size_t t = 0; t < tos; t++)
        for (size_t f = 0; f < froms; f++) {
            const float *a0 = to[t].middle, *b0 = from[f].middle, line[3] = {b0[0] - a0[0], b0[1] - a0[1], b0[2] - a0[2]};
            const float here = sqrtf(dot(to[t].across, to[t].across) + dot(to[t].down, to[t].down));
            const float there = sqrtf(dot(from[f].across, from[f].across) + dot(from[f].down, from[f].down));
            float sum = 0;
            out[t * froms + f] = 0;
            if (dot(line, to[t].front) < -there || dot(line, from[f].front) > here)
                continue;
            uint16_t near[MOST];
            const size_t some = between(solid, NULL, solids, a0, b0, fmaxf(here, there) + 2 * OFF, -1, near);
            for (int q = 0; q < 4; q++) {
                const float a = q & 1 ? .5f : -.5f, b = q & 2 ? .5f : -.5f;
                float place[3], way[3];
                for (int i = 0; i < 3; i++) {
                    place[i] = to[t].middle[i] + a * to[t].across[i] + b * to[t].down[i] + OFF * to[t].front[i];
                    way[i] = place[i] - from[f].middle[i];
                }
                if (dot(way, from[f].front) <= 0)
                    continue;
                const float share = polygon(place, to[t].front, from + f);
                if (share < 1e-7f)
                    continue;
                int seen = 0;
                for (int p = 0; p < 4; p++) {
                    const float c = p & 1 ? .5f : -.5f, d = p & 2 ? .5f : -.5f;
                    float end[3];
                    for (int i = 0; i < 3; i++)
                        end[i] = from[f].middle[i] + c * from[f].across[i] + d * from[f].down[i] + OFF * from[f].front[i];
                    seen += !some || !blocked(solid, near, some, place, end);
                }
                sum += share * (float)seen / 4;
            }
            out[t * froms + f] = sum / 4;
        }
}

/* One frame: out[n][c] = sum over the lights of matrix[n][c][light] * color[c][light], for red, green and blue. */
V4R_API void v4r_frame(const float *matrix, size_t patches, size_t lights, const float *color, float *restrict out)
{
    for (size_t n = 0; n < patches; n++)
        for (int c = 0; c < 3; c++, matrix += lights) {
            float sum[8] = {0}, rest = 0;
            const float *m = matrix, *k = color + (size_t)c * lights;
            size_t i = 0;
            for (; i + 8 <= lights; i += 8)
                for (int j = 0; j < 8; j++)
                    sum[j] += m[i + (size_t)j] * k[i + (size_t)j];
            for (; i < lights; i++)
                rest += m[i] * k[i];
            for (int j = 0; j < 8; j++)
                rest += sum[j];
            out[3 * n + (size_t)c] = rest;
        }
}
