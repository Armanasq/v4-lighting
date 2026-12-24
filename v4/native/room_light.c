/*
 * How light travels through a room of boxes and upright cylinders, for v4/engine/room_light.py. Pure arithmetic: no
 * system calls, no memory of its own, and the caller's arrays are the only output. Lengths are millimetres.
 *
 * v4r_direct:   what one light gives to every patch, by the inverse square of the distance and the cosine at the
 *               patch, where nothing stands in between.
 * v4r_exchange: which share of what each patch sees is taken up by each other patch (the view factor), so that
 *               light can bounce between matt surfaces.
 */
#include <math.h>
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
struct v4r_solid { float middle[3], half[3], c, s, ball; int32_t round, thing; };  /* c, s: cosine and sine of its angle; ball: half its diagonal */

enum { MOST = 2048 };  /* solids; the 200 things of a room have at most 1600 */

static float dot(const float *a, const float *b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }

/* The solids that could stand between anything within `near` of a and anything within `near` of b, by the balls around
 * them. A handful of all, so the exact test below has little left to do for the many rays of one pair. */
static size_t between(const struct v4r_solid *solid, size_t count, const float *a, const float *b, float near, int32_t own, uint16_t *found)
{
    const float way[3] = {b[0] - a[0], b[1] - a[1], b[2] - a[2]}, over = 1 / fmaxf(dot(way, way), 1e-6f);
    size_t kept = 0;
    for (size_t n = 0; n < count && n < MOST; n++) {
        const struct v4r_solid *k = solid + n;
        const float to[3] = {k->middle[0] - a[0], k->middle[1] - a[1], k->middle[2] - a[2]};
        float t = dot(to, way) * over;
        t = t < 0 ? 0 : t > 1 ? 1 : t;
        const float x = to[0] - t * way[0], y = to[1] - t * way[1], z = to[2] - t * way[2];
        found[kept] = (uint16_t)n;
        kept += (k->thing != own) & (x * x + y * y + z * z < (k->ball + near) * (k->ball + near));
    }
    return kept;
}

static int blocked(const struct v4r_solid *solid, const uint16_t *which, size_t count, const float *a, const float *b)
{
    for (size_t j = 0; j < count; j++) {
        const struct v4r_solid *k = solid + which[j];
        const float x = a[0] - k->middle[0], y = a[1] - k->middle[1], dx = b[0] - a[0], dy = b[1] - a[1];
        const float from[3] = {x * k->c + y * k->s, y * k->c - x * k->s, a[2] - k->middle[2]};
        const float way[3] = {dx * k->c + dy * k->s, dy * k->c - dx * k->s, b[2] - a[2]};
        float in = 0, out = 1;
        for (int n = 0; n < 3; n++) {
            const float over = 1 / (fabsf(way[n]) > 1e-6f ? way[n] : 1e-6f);  /* nearly parallel: far out or far in */
            const float t0 = (-k->half[n] - from[n]) * over, t1 = (k->half[n] - from[n]) * over;
            const float first = t0 < t1 ? t0 : t1, last = t0 < t1 ? t1 : t0;
            in = first > in ? first : in;
            out = last < out ? last : out;
        }
        if (in >= out)
            continue;
        if (!k->round)
            return 1;
        /* Of the way between top and bottom, is any part within the circle? In units where the circle has radius 1. */
        const float u = from[0] / k->half[0], v = from[1] / k->half[1], du = way[0] / k->half[0], dv = way[1] / k->half[1];
        const float speed = du * du + dv * dv, nearest = speed > 0 ? fminf(out, fmaxf(in, -(u * du + v * dv) / speed)) : in;
        const float p = u + nearest * du, q = v + nearest * dv;
        if (p * p + q * q < 1)
            return 1;
    }
    return 0;
}

static float corner(float x, float y, float h) { return atanf(x * y / (h * sqrtf(x * x + y * y + h * h))); }

/* Adds to out[n] the lux that `lumens` give to patch n. The light comes evenly from all the points and is strongest toward
 * `aim`, falling with cos^power from there. Power 0 shines all around. Solids of the thing `own` don't shade it. */
V4R_API void v4r_direct(const struct v4r_patch *patch, size_t patches, const struct v4r_solid *solid, size_t solids,
                        const float *point, size_t points, const float *aim, float power, float lumens, int32_t own, float *out)
{
    const int all = power <= 0;
    const float candela = 1e6f * lumens / (float)points / (all ? 4 * PI : 2 * PI / (power + 1));  /* 1e6 mm2 in a m2 */
    for (size_t n = 0; n < patches; n++) {
        const struct v4r_patch *k = patch + n;
        const float wide = sqrtf(dot(k->across, k->across)), high = sqrtf(dot(k->down, k->down)), size = fmaxf(wide, high);
        float sum = 0;
        for (const float *p = point; p < point + 3 * points; p += 3) {
            const float way[3] = {k->middle[0] - p[0], k->middle[1] - p[1], k->middle[2] - p[2]};
            const float height = -dot(way, k->front), r2 = dot(way, way);
            if (height < .01f || (!all && dot(way, aim) < -2 * size))
                continue;
            uint16_t near[MOST];
            const size_t some = between(solid, solids, p, k->middle, 1.5f * size, own, near);
            /* Four quarters, so that the edge of a shadow is not only on or off, and a near light is not taken as far. */
            for (int q = 0; q < 4; q++) {
                const float a = q & 1 ? .5f : -.5f, b = q & 2 ? .5f : -.5f;
                float to[3], end[3];
                for (int i = 0; i < 3; i++) {
                    to[i] = way[i] + a * k->across[i] + b * k->down[i];
                    end[i] = p[i] + to[i] + OFF * k->front[i];
                }
                const float d2 = dot(to, to);
                float shine = 1;
                if (!all) {
                    const float straight = dot(to, aim) / sqrtf(d2);
                    if (straight <= 0)
                        continue;
                    shine = power == 1 ? straight : powf(straight, power);
                }
                if (r2 > 25 * size * size) {
                    shine *= height / (d2 * sqrtf(d2));
                } else {  /* near: exactly the share of the sphere around the light that this quarter covers */
                    const float x = dot(to, k->across) / wide, y = dot(to, k->down) / high, w = wide / 2, h = high / 2;
                    shine *= (corner(x + w, y + h, height) - corner(x - w, y + h, height) -
                              corner(x + w, y - h, height) + corner(x - w, y - h, height)) / (wide * high);
                }
                if (!some || !blocked(solid, near, some, p, end))
                    sum += shine;
            }
        }
        out[n] += candela * sum / 4;
    }
}

/* The share of the light that arrives at a place from a matt rectangle: Lambert's formula for a polygon, cut off at the
 * horizon of the place. */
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
            const size_t some = between(solid, solids, a0, b0, fmaxf(here, there) + 2 * OFF, -1, near);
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
