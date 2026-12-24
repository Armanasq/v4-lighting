/*
 * keychron: Keychron keyboards with per-key colors. Recognized by their maker (vendor 3434) and the usage of qmk.h; which of them has these
 * messages it says itself. See hid_light.h for the rules.
 *
 *     A2                                Keychron's own messages are there: 0 in the second byte
 *     A8 01, A8 05                      version, which must be 1; number of lights
 *     A8 06 row FF FF FF                the light of each key in a row
 *     04 00 row column                  the key code there, in the first layer
 *     A8 07, A8 08 type                 what the per-key colors do; 0 is that they stand still
 *     A8 09 first count                 the colors of up to 9 lights
 *     A8 0A first count                 then hue, saturation, value of each: only an array in RAM
 *     08 03 what, 07 03 what value      1: brightness of all lights, 2: effect. 23 shows the per-key colors
 *
 * Keychron's qmk_firmware 57e682ca, keyboards/keychron/common: keychron_raw_hid.c lines 131 to 286, rgb/keychron_rgb.c lines 60 to 480 and
 * rgb/per_key_rgb.c; quantum/via.c for 04, 07 and 08, with the _noeeprom functions. A8 02 and 09 would save. OpenRGB a4d6ce27,
 * QMKKeychronController.cpp, sends the same. Never tried by this project on a real one.
 *
 * The firmware does not check the number of a light, so a wrong one would write behind its array: allowed() does.
 * After a crash it still shows effect 23 with type 0, or with the type from before if the crash came between the two messages. All of it is then
 * taken from hl_recall(). If the user has chosen just that himself since the crash, it can't be told apart, and he gets the light from before it.
 * One gap: after a crash between the last messages of release() a keyboard darker than 96 of 255 has its own effect, but its brightness can be off.
 * It has one brightness for all lights. So the brightest light is right, darker ones have the right hue and saturation but are too bright.
 */
#include <stdint.h>
enum { TOLD = 255 }; /* a light has one byte, and FF is none */
struct hl_state {
    uint8_t effect, brightness, type, colors[TOLD][3]; /* as they were before */
    uint8_t ours, key[TOLD], has[TOLD];                /* ours: its effect was set to 23 */
};
#define HL_STATE
#include "qmk.h"

enum { OWN = 0xA8, VERSION = 1, COUNT = 5, ROW, TYPE, SET_TYPE, COLORS, SET_COLORS, SET = 7, GET = 8, KEY = 4, MATRIX = 3, BRIGHTNESS = 1, EFFECT = 2,
       STILL = 0, TYPES = 5, PER_KEY = 23, EFFECTS = 25, ROWS = 32, COLUMNS = 24, LEAST = 48 };

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (size != REPORT)
        return 0;
    const uint8_t *m = r + 1;
    int some = m[3] && m[3] <= PACKET && m[2] + m[3] <= h->lights;
    switch (m[0]) {
    case 0xA2: return qmk_whole(way, r, size, 1);
    case KEY: return !m[1] && m[2] < ROWS && m[3] < COLUMNS && qmk_whole(way, r, size, 4);
    case GET: return m[1] == MATRIX && (m[2] == BRIGHTNESS || m[2] == EFFECT) && qmk_whole(way, r, size, 3);
    case SET: return m[1] == MATRIX && (m[2] == BRIGHTNESS || (m[2] == EFFECT && m[3] < EFFECTS)) && qmk_whole(way, r, size, 4);
    case OWN: break;
    default: return 0;
    }
    switch (m[1]) {
    case VERSION: case COUNT: case TYPE: return qmk_whole(way, r, size, 2);
    case ROW: return m[2] < ROWS && m[3] == 0xFF && m[4] == 0xFF && m[5] == 0xFF && qmk_whole(way, r, size, 6);
    case SET_TYPE: return m[2] < TYPES && qmk_whole(way, r, size, 3);
    case COLORS: return some && qmk_whole(way, r, size, 4);
    case SET_COLORS: return some && qmk_whole(way, r, size, 4 + 3 * m[3]);
    }
    return 0;
}

static int fits(const struct hl_facts *f) { return f->vendor == 0x3434 && qmk_fits(f); }

/* One of the messages A8, whose third byte says whether it worked: 0. */
static int own(struct hl *h, const uint8_t *message, size_t size, uint8_t answer[MESSAGE])
{
    int error = qmk_ask(h, message, size, 2, answer);
    return error ? error : answer[2] ? -EPROTO : 0;
}
#define OWN(h, answer, ...) own(h, (const uint8_t[]){OWN, __VA_ARGS__}, sizeof(uint8_t[]){OWN, __VA_ARGS__}, answer)

/* Which key each light is under. The keyboard answers for one row more than it has; a light without a key keeps 0. */
static int keys(struct hl *h)
{
    uint8_t row[MESSAGE], in[MESSAGE];
    for (int r = 0, left = h->lights; r < ROWS && left; r++) {
        int error = qmk_ask(h, (const uint8_t[]){OWN, ROW, (uint8_t)r, 0xFF, 0xFF, 0xFF}, 6, 2, row);
        if (error || row[2]) /* no such row */
            return error;
        for (int column = 0; column < COLUMNS && !error; column++) {
            int light = row[3 + column];
            if (light >= h->lights || h->own.has[light])
                continue;
            error = ASK(h, 4, in, KEY, 0, (uint8_t)r, (uint8_t)column);
            if (error || (!in[4] && !in[5])) /* no key: this may be a place behind the last column, which looks like light 0 */
                continue;
            h->own.has[light] = 1;
            h->own.key[light] = in[4] || in[5] > 0xE7 ? 0 : in[5];
            left--;
        }
        if (error)
            return error;
    }
    return 0;
}

static int start(struct hl *h)
{
    uint8_t in[MESSAGE] = {0};
    int error = ASK(h, 1, in, 0xA2);
    if (!error && in[1]) /* without these messages the same bytes come back, or FF */
        return -EPROTONOSUPPORT;
    error = error ? error : ASK(h, 2, in, OWN, VERSION);
    if (!error && (in[2] || in[3] != 1 || in[4]))
        return -EPROTONOSUPPORT;
    error = error ? error : OWN(h, in, COUNT);
    if (error)
        return error;
    if (!in[3])
        return -EPROTONOSUPPORT;
    h->lights = in[3];
    if (h->lights > TOLD)
        return -EPROTO;
    if (!(error = ASK(h, 3, in, GET, MATRIX, EFFECT)))
        error = qmk_lit(h->own.effect = in[3]);
    if (!error && !(error = ASK(h, 3, in, GET, MATRIX, BRIGHTNESS)))
        h->own.brightness = in[3];
    if (!error && !(error = OWN(h, in, TYPE)))
        h->own.type = in[3];
    for (int first = 0; first < h->lights && !error; first += PACKET) {
        int count = h->lights - first < PACKET ? h->lights - first : PACKET;
        error = OWN(h, in, COLORS, (uint8_t)first, (uint8_t)count);
        memcpy(h->own.colors[first], in + 3, (size_t)count * 3);
    }
    struct hl_state found;
    if (!error && hl_recall(h, &h->own, &found, offsetof(struct hl_state, ours)) && h->own.effect == PER_KEY && (h->own.type == STILL || h->own.type == found.type)) {
        hl_take(h, &found);
        error = qmk_lit(h->own.effect);
    }
    return error ? error : keys(h);
}

/* The colors as the keyboard wants them. Returns the brightness of the brightest light. A black one takes the color before it. */
static uint8_t converted(const struct hl *h, const uint8_t *rgb, uint8_t colors[TOLD][3])
{
    static const uint8_t NONE[3];
    uint8_t most = 0;
    for (int i = 0; i < h->lights; i++) {
        qmk_hsv(rgb + i * 3, colors[i]);
        if (!colors[i][2])
            memcpy(colors[i], i ? colors[i - 1] : NONE, 2);
        most = colors[i][2] > most ? colors[i][2] : most;
    }
    return most;
}

static int send_colors(struct hl *h, uint8_t colors[TOLD][3], uint8_t old[TOLD][3])
{
    uint8_t in[MESSAGE];
    int error = 0;
    for (int first = 0; first < h->lights && !error; first += PACKET) {
        int count = h->lights - first < PACKET ? h->lights - first : PACKET;
        uint8_t out[4 + 3 * PACKET] = {OWN, SET_COLORS, (uint8_t)first, (uint8_t)count};
        if (old && !memcmp(colors[first], old[first], (size_t)count * 3))
            continue;
        memcpy(out + 4, colors[first], (size_t)count * 3);
        error = own(h, out, (size_t)(4 + 3 * count), in);
    }
    return error;
}

/* The effect goes first: while the light is switched off, the firmware ignores the brightness. Setting an effect makes every light at least 48 of
 * 255 bright until the brightness is set (rgb_matrix.c line 608), so dark keys would flash. Later it is set only if a key of the keyboard changed it. */
static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t in[MESSAGE] = {0}, colors[TOLD][3], before[TOLD][3], brightness = converted(h, rgb, colors), was = old ? converted(h, old, before) : 0;
    int error = old || !h->own.ours ? 0 : ASK(h, 3, in, GET, MATRIX, EFFECT);
    error = error || old || in[3] == PER_KEY ? error : ASK(h, 3, in, SET, MATRIX, EFFECT, PER_KEY);
    h->own.ours = !error;
    error = error || old ? error : OWN(h, in, SET_TYPE, STILL);
    error = error ? error : send_colors(h, colors, old ? before : NULL);
    return error || (old && brightness == was) ? error : ASK(h, 3, in, SET, MATRIX, BRIGHTNESS, brightness);
}

/* Everything as it was when it was opened. */
static int release(struct hl *h)
{
    uint8_t in[MESSAGE];
    int error = OWN(h, in, SET_TYPE, h->own.type);
    h->own.ours = 0;
    error = error ? error : send_colors(h, h->own.colors, NULL);
    error = error ? error : qmk_brightness(h, MATRIX, h->own.brightness);
    error = error ? error : ASK(h, 3, in, SET, MATRIX, EFFECT, h->own.effect);
    return error || h->own.brightness > 2 * LEAST ? error : qmk_brightness(h, MATRIX, h->own.brightness); /* the effect has made it brighter */
}

static int place(struct hl *h, int light, int32_t place[3])
{
    place[0] = place[1] = -1;
    place[2] = h->own.key[light];
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .place = place,
    /* The gaps are ours, as in vialrgb.c. Again: with a new effect the firmware takes its stored brightness, and its own keys change both. */
    .report_gap = 1 * HL_MS, .frame_gap = 33 * HL_MS, .again = 1000 * HL_MS, .asks = 1,
};
