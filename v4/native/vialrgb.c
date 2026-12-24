/*
 * vialrgb: keyboards with Vial firmware and VialRGB, of any maker. Recognized by "vial:f64c2b3c" in the serial text, as Vial's own program
 * does (vial-gui aef8222a, src/main/python/util.py line 20), and the usage of qmk.h. See hid_light.h for the rules.
 *
 *     08 40, 08 43, 08 41     version and greatest brightness; number of lights; present effect, speed, hue, saturation, value
 *     08 44 light(2)          where a light is: x, y, flags, row and column of its key, or FF
 *     04 00 row column        the key code there, in the first layer
 *     07 42 first(2) count    then hue, saturation, value of up to 9 lights: only an array in RAM
 *     07 41 effect(2) speed hue saturation value    1 is Direct, which shows that array
 *
 * vial-qmk dd43959a, quantum/vialrgb.c lines 91 to 184 and quantum/via.c lines 285 to 353. All of them use the _noeeprom functions; 09 would save.
 * OpenRGB a4d6ce27, QMKVialRGBController.cpp, sends the same. Never tried by this project on a real one.
 * After a crash it still shows Direct. The effect from before is then taken from hl_recall(), also if another program has set Direct since.
 * Pressing a light key of the keyboard while this runs makes the firmware itself store what is set then.
 */
#include <stdint.h>
enum { TOLD = 256 }; /* the firmware mixes up the places of lights behind these (vialrgb_get_led_info) */
struct hl_state {
    uint8_t before[6], brightest; /* the answer to 08 41 */
    uint8_t at[TOLD][3];          /* x, y, key */
    int32_t unit[2];              /* in um */
};
#define HL_STATE
#include "qmk.h"

enum { GET = 0x08, SET = 0x07, KEY = 0x04, INFO = 0x40, MODE = 0x41, LIGHTS_THERE = 0x43, LIGHT = 0x44, COLORS = 0x42, DIRECT = 1, LAST_MODE = 44 };

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (size != REPORT)
        return 0;
    const uint8_t *m = r + 1;
    int number = m[2] | m[3] << 8; /* a light or a mode */
    switch (m[0] << 8 | m[1]) {
    case GET << 8 | INFO: case GET << 8 | LIGHTS_THERE: case GET << 8 | MODE: return qmk_whole(way, r, size, 2);
    case GET << 8 | LIGHT: return number < h->lights && number < TOLD && qmk_whole(way, r, size, 4);
    case KEY << 8: return m[2] != 0xFF && m[3] != 0xFF && qmk_whole(way, r, size, 4);
    case SET << 8 | COLORS: return m[4] && m[4] <= PACKET && number + m[4] <= h->lights && qmk_whole(way, r, size, 5 + 3 * m[4]);
    case SET << 8 | MODE: return number <= LAST_MODE && qmk_whole(way, r, size, 8);
    }
    return 0;
}

/* QMK stretches every keyboard to 224 x 64 units. From Q to P it is 9 keys, and from Q down to Z it is 2, of 19.05 mm each. */
static int32_t measured(const uint8_t *from, const uint8_t *to, int axis, int keys, int32_t least, int32_t most, int32_t usual)
{
    int units = from && to ? to[axis] - from[axis] : 0;
    int32_t unit = units > 0 ? keys * 19050 / units : 0;
    return unit >= least && unit <= most ? unit : usual;
}

static int start(struct hl *h)
{
    uint8_t in[MESSAGE];
    int error = ASK(h, 2, in, GET, INFO);
    if (!error && (in[2] != 1 || in[3])) /* the only version there is; without VialRGB the message comes back as it was */
        return -EPROTONOSUPPORT;
    h->own.brightest = in[4];
    if (!error)
        error = ASK(h, 2, in, GET, LIGHTS_THERE);
    if (error)
        return error;
    h->lights = in[2] | in[3] << 8;
    if (!h->lights || !h->own.brightest)
        return -EPROTONOSUPPORT;
    if (h->lights > HL_LIGHTS)
        return -EPROTO;
    error = ASK(h, 2, in, GET, MODE);
    memcpy(h->own.before, in + 2, sizeof h->own.before);
    uint8_t found[sizeof h->own.before];
    error = error ? error : qmk_lit(in[2] | in[3]); /* also 0: an effect without a number of Vial's, as Starlight (qmk_id_to_vialrgb_id) */
    if (!error && hl_recall(h, h->own.before, found, sizeof found) && in[2] == DIRECT && !in[3]) {
        hl_take(h, found);
        error = qmk_lit(found[0] | found[1]);
    }
    const uint8_t *q = NULL, *p = NULL, *z = NULL;
    for (int i = 0; i < h->lights && i < TOLD && !error; i++) {
        uint8_t *at = h->own.at[i];
        error = ASK(h, 2, in, GET, LIGHT, (uint8_t)i, 0);
        memcpy(at, in + 2, 2);
        if (error || in[5] == 0xFF || in[6] == 0xFF)
            continue;
        error = ASK(h, 4, in, KEY, 0, in[5], in[6]);
        at[2] = in[4] || in[5] > 0xE7 ? 0 : in[5];
        q = at[2] == 0x14 ? at : q;
        p = at[2] == 0x13 ? at : p;
        z = at[2] == 0x1D ? at : z;
    }
    h->own.unit[0] = measured(q, p, 0, 9, 900, 2100, 1700);
    h->own.unit[1] = measured(q, z, 1, 2, 800, 2500, 1500);
    return error;
}

static int place(struct hl *h, int light, int32_t place[3])
{
    for (int axis = 0; axis < 2; axis++) /* the units start in the middle of the first key */
        place[axis] = light < TOLD ? h->own.at[light][axis] * h->own.unit[axis] + 9525 : -1;
    place[2] = light < TOLD ? h->own.at[light][2] : 0;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t in[MESSAGE];
    const uint8_t *b = h->own.before;
    int error = 0;
    for (int first = 0; first < h->lights && !error; first += PACKET) {
        int count = h->lights - first < PACKET ? h->lights - first : PACKET;
        uint8_t out[5 + 3 * PACKET] = {SET, COLORS, (uint8_t)first, (uint8_t)(first >> 8), (uint8_t)count};
        if (old && !memcmp(rgb + first * 3, old + first * 3, (size_t)count * 3))
            continue;
        for (int i = 0; i < count; i++) {
            qmk_hsv(rgb + (first + i) * 3, out + 5 + i * 3);
            out[7 + i * 3] = (uint8_t)((out[7 + i * 3] * h->own.brightest + 127) / 255); /* the firmware would cut it off there */
        }
        error = qmk_ask(h, out, (size_t)(5 + 3 * count), 5, in);
    }
    return error || old ? error : ASK(h, 2, in, SET, MODE, DIRECT, 0, b[2], b[3], b[4], b[5]);
}

/* The effect that was there when it was opened. If that was Direct, its colors can't be read back: soft white stays. */
static int release(struct hl *h)
{
    uint8_t in[MESSAGE], *b = h->own.before;
    static const uint8_t REST[HL_LIGHTS * 3] = {[0 ... HL_LIGHTS * 3 - 1] = 32};
    if (b[0] == DIRECT && !b[1])
        return frame(h, REST, NULL);
    return ASK(h, 2, in, SET, MODE, b[0], b[1], b[2], b[3], b[4], b[5]);
}

static const struct hl_family FAMILY = {
    .fits = qmk_fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .place = place,
    /* The firmware draws every 16 ms, and its USB takes a message a ms. The gaps are ours. Again: its own keys can change the effect. */
    .report_gap = 1 * HL_MS, .frame_gap = 33 * HL_MS, .again = 1000 * HL_MS, .serial = "vial:f64c2b3c", .asks = 1,
};
