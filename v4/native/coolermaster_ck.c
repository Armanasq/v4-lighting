/*
 * coolermaster_ck: the keyboards CK351, CK721, CK721 LINE and MK721 of Cooler Master, by cable and through their receivers.
 * See hid_light.h for the rules that every driver keeps.
 *
 * They keep their settings in registers. A command goes out as output reports of 64 bytes, by the receiver 32, without a number, so 0 is in front:
 *
 *     command, 80 + how many reports or in the later ones their number, then its bytes: 62 in a report, by the receiver 20
 *
 *     02  place length            read a register. The answer repeats the first six bytes and has the value behind them
 *     01  place length value      write a register
 *     0a  0000 length colors      the picture of the effect "custom": red, green, blue and ff for each light
 *
 * What is sent, and nothing else: which of the four profiles is in use, and which effect that has, both read. Then the effect "custom" and its
 * settings for that profile (full brightness), and the picture. At the end the effect that was there before. A profile is never changed for another.
 *
 * Adapted from OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/CoolerMasterController/CMKeyboardController, CMKeyboardV3Controller.cpp and .h and
 * the numbers of the keys in CMKeyboardDevices.cpp, by Tam D (too.manyhobbies), 30 Nov 2023. Only that source is known.
 *
 * Not as there: it writes to profile 1 if the keyboard does not say which one it uses; here such a keyboard stays dark. It never gives the old
 * effect back. That a register with an effect can be read like the one with the profile is only inferred: a keyboard that does not answer that stays dark too.
 *
 * Stored: the effect is kept in the profile, and nothing says that the picture is not, so this counts as stored. An own picture of the user in
 * the effect "custom" is overwritten and can't be given back, as no source shows how to read it.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { uint8_t profile, effect; }; /* as they were before */
#define HL_STATE
#include "hid_light.h"

enum { WRITE = 1, READ = 2, PICTURE = 10, FIRST = 0x80, PROFILES = 4, MOST = 64, NO = 255 };

struct model {
    uint8_t lights, rows, columns, custom, off, last; /* the numbers of the effects are 0 to last, and off */
    uint16_t profile, active, effect, settings;       /* the size of a profile; the registers with its number, and in a profile its effect and "custom" */
    uint8_t length;                                   /* of the settings of an effect */
    const uint8_t *keys;
};

/* The number of each light by its place, row after row. The CK351 in the app's grid of 6 x 22; 75 is the key right of a short left Shift. */
static const uint8_t CK351_KEYS[6 * 22] = {
    NO,  0, NO,  1,  2,  3,  4,  5,  6,  7,  8,  9, 10, 11, 12,  13,  14,  15, NO,  NO,  NO, NO,
    NO, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29,  30,  31,  32, 33,  34,  35, 36,
    NO, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50,  51,  52,  53, 54,  55,  56, 57,
    NO, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, NO, 70,  NO,  NO,  NO, 71,  72,  73, NO,
    NO, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, NO, 86,  NO,  87,  NO, 88,  89,  90, 91,
    NO, 92, 93, 94, NO, NO, NO, 95, NO, NO, NO, 96, 97, 98, 99, 100, 101, 102, NO, 103, 104, NO,
};
/* The last column: the wheel, Delete, Page Up, Page Down and the right arrow. The source also gives 28 to the key left of a tall Enter. */
static const uint8_t CK721_KEYS[5 * 16] = {
     0,  1,  2,  3,  4,  5,  6,  7,  8,  9, 10, 11, 12, 13, NO, 14,
    15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, NO, 29,
    30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, NO, 42, NO, 43,
    44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, NO, 57, 56, 58,
    59, 60, 61, NO, NO, NO, 63, NO, NO, NO, 66, 68, 69, 70, 64, 67,
};
static const struct model CK351 = {.lights = 105, .rows = 6, .columns = 22, .custom = 6, .last = 0x0F, .off = 0x0F, .profile = 0x91, .active = 0x244,
                                   .effect = 0x90, .settings = 6 * 9, .length = 9, .keys = CK351_KEYS};
static const struct model CK721 = {.lights = 71, .rows = 5, .columns = 16, .custom = 4, .last = 0x0F, .off = 0x13, .profile = 0xC9, .active = 0x324,
                                   .effect = 0xC8, .settings = 4 * 10, .length = 10, .keys = CK721_KEYS};
static const uint8_t SETTINGS[] = {0xFF, 0xFF, 0x12, 0, 0, 0, 0, 0, 0, 6}; /* brightness, twice; direction and speed; two colors that it does not use */

/* By cable or through the receiver: 0 if it is none of them. */
static size_t size_of(const struct hl_facts *f)
{
    switch (f->product) {
    case 0x014F: case 0x016D: case 0x016F: case 0x01EE:
        return 64;
    case 0x0183: case 0x01C3: case 0x01F2:
        return 32;
    }
    return 0;
}
static size_t room_of(size_t size) { return size == 64 ? 62 : 20; }
static const struct model *model_of(const struct hl *h) { return h->facts.product == 0x014F ? &CK351 : &CK721; }

static int fits(const struct hl_facts *f)
{
    size_t size = size_of(f);
    return f->vendor == 0x2516 && size && f->interface == 3 && (size == 64 ? hl_declares(f, 0xFF00, 2) : hl_declares(f, 0xFF0A, 1)) &&
           hl_declared(f, 0x90, 0) == size && hl_declared(f, 0x80, 0) == size;
}

/* The picture as the keyboard gets it. */
static size_t bytes_of(const struct model *m) { return 4 + (size_t)m->lights * 4; }

static int allowed_picture(const struct model *m, const uint8_t *r, size_t room)
{
    size_t all = bytes_of(m), parts = (all + room - 1) / room, part = r[2] == (FIRST | parts) ? 0 : r[2];
    if (r[2] != (FIRST | parts) && (!part || part >= parts))
        return 0;
    for (size_t i = 0; i < room; i++) {
        size_t at = part * room + i;
        uint8_t byte = r[3 + i];
        if (at < 4 || at >= all) {
            if (byte != (at == 2 ? (uint8_t)(all - 4) : at == 3 ? (uint8_t)((all - 4) >> 8) : 0))
                return 0;
        } else if (at % 4 == 3 ? byte != 0xFF : byte && !memchr(m->keys, (int)(at / 4 - 1), (size_t)m->rows * m->columns)) {
            return 0; /* a color only where a key is */
        }
    }
    return 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    const struct model *m = model_of(h);
    size_t wanted = size_of(&h->facts), used;
    if (way != HL_OUTPUT || size != wanted + 1 || r[0])
        return 0;
    if (r[1] == PICTURE) {
        if (!allowed_picture(m, r, room_of(wanted)))
            return 0;
        used = 3 + room_of(wanted);
    } else {
        int place = r[3] | r[4] << 8, inside = place % m->profile;
        if ((r[1] != READ && r[1] != WRITE) || r[2] != (FIRST | 1) || r[6])
            return 0;
        used = 7;
        if (place / m->profile >= PROFILES) { /* behind the profiles: only the question which one is in use */
            if (r[1] != READ || place != m->active || r[5] != 1)
                return 0;
        } else if (r[1] == READ || r[5] == 1) {
            if (inside != m->effect || r[5] != 1 || (r[1] == WRITE && r[7] > m->last && r[7] != m->off))
                return 0;
            used += r[1] == WRITE;
        } else {
            if (inside != m->settings || r[5] != m->length || memcmp(r + 7, SETTINGS, m->length))
                return 0;
            used += m->length;
        }
    }
    while (used < size && !r[used])
        used++;
    return used == size;
}

/* The source leaves 20 ms after each report through the receiver, which drops some otherwise. */
static int say(struct hl *h, const uint8_t *out)
{
    size_t size = size_of(&h->facts);
    if (size == 32)
        hl_keep(&h->last_report, 20 * HL_MS);
    return hl_send(h, HL_OUTPUT, out, size + 1);
}

static int ask(struct hl *h, int place, uint8_t *value)
{
    uint8_t out[MOST + 1] = {0, READ, FIRST | 1, (uint8_t)place, (uint8_t)(place >> 8), 1}, in[MOST];
    hl_drop(h);
    int error = say(h, out), got = error ? error : hl_answer(h, out + 1, 6, in, sizeof in);
    if (got < 7)
        return got < 0 ? got : -EPROTO;
    *value = in[6];
    return 0;
}

static int set(struct hl *h, int inside, const uint8_t *data, uint8_t length)
{
    int place = h->own.profile * model_of(h)->profile + inside;
    uint8_t out[MOST + 1] = {0, WRITE, FIRST | 1, (uint8_t)place, (uint8_t)(place >> 8), length};
    memcpy(out + 7, data, length);
    return say(h, out);
}

static int start(struct hl *h)
{
    const struct model *m = model_of(h);
    struct hl_state before;
    h->lights = m->rows * m->columns;
    int error = ask(h, m->active, &h->own.profile);
    if (error)
        return error;
    if (h->own.profile >= PROFILES)
        return -EPROTONOSUPPORT;
    if ((error = ask(h, h->own.profile * m->profile + m->effect, &h->own.effect)))
        return error;
    if (h->own.effect > m->last && h->own.effect != m->off)
        return -EPROTONOSUPPORT;
    if (hl_recall(h, &h->own, &before, sizeof before) && h->own.effect == m->custom && before.profile == h->own.profile)
        hl_take(h, &before);
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    const struct model *m = model_of(h);
    size_t room = room_of(size_of(&h->facts)), all = bytes_of(m), parts = (all + room - 1) / room;
    uint8_t data[4 + 105 * 4 + 62] = {0, 0, (uint8_t)(all - 4), (uint8_t)((all - 4) >> 8)};
    int error = old ? 0 : set(h, m->effect, &m->custom, 1);
    if (!old && !error)
        error = set(h, m->settings, SETTINGS, m->length);
    for (size_t i = 7; i < all; i += 4)
        data[i] = 0xFF;
    for (int i = 0; i < h->lights; i++)
        if (m->keys[i] != NO)
            memcpy(data + 4 + m->keys[i] * 4, rgb + i * 3, 3);
    for (size_t i = 0; i < parts && !error; i++) {
        uint8_t out[MOST + 1] = {0, PICTURE, (uint8_t)(i ? i : FIRST | parts)};
        memcpy(out + 3, data + i * room, room);
        error = say(h, out);
    }
    return error;
}

static int release(struct hl *h) { return set(h, model_of(h)->effect, &h->own.effect, 1); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .asks = 1,
    .report_gap = 3 * HL_MS, .frame_gap = 500 * HL_MS, .again = 0, /* 3 ms as in the source */
};
