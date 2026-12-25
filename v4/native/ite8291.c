/*
 * ite8291: the keys of laptops with an ITE 8291 controller (USB 048d), sold by Clevo, Tongfang, TUXEDO, XMG, Avell and others.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 1, release 0.03 only: ce00 of release 0.02 has four zones and understands other reports. What is sent, and nothing else:
 *
 *     feature, 8 bytes   08 02 33 00 brightness 00 00 save    show the colors of each key. save is always 0: nothing is stored
 *     feature, 8 bytes   08 02 effect speed brightness color way 0    give back the effect that was there before
 *     feature, 8 bytes   16 00 row 00 00 00 00 00             the next output report is this row, 0 to 5
 *     output, 64 bytes   00, 21 blue, 21 green, 21 red        the row
 *     feature, 8 bytes   80 or 88, then zeros                 ask for the version or the present effect, read as a feature report
 *
 * Two programs that light such laptops agree on them: tuxedo-drivers be20bb8a, src/ite_8291/ite_8291.c lines 20 to 82, 301 to
 * 323 and 391 to 412 (GPL-2.0-or-later), and ite8291r3-ctl 4b43277c, ite8291r3.py lines 8 to 32 and 145 to 296.
 * Never tried by this project on a real one. Where each light sits differs between laptops and is not known here.
 */
#include <stdint.h>
struct hl_state { uint8_t before[8]; };
#define HL_STATE
#include "hid_light.h"

enum { ROWS = 6, COLUMNS = 21, CONTROL = 9, ROW = 65 }; /* sizes with the report number, always 0, in front */
enum { SET_EFFECT = 0x08, SET_ROW = 0x16, GET_VERSION = 0x80, GET_EFFECT = 0x88, ON = 0x02, OWN_COLORS = 0x33, BRIGHTEST = 50 };

static int fits(const struct hl_facts *f)
{
    static const uint16_t PRODUCTS[] = {0x6004, 0x6006, 0x600B, 0xCE00};
    for (size_t i = 0; i < sizeof PRODUCTS / sizeof *PRODUCTS; i++)
        if (f->vendor == 0x048D && f->product == PRODUCTS[i] && f->release == 0x0003 && f->interface == 1)
            return 1;
    return 0;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    (void)h;
    if (r[0])
        return 0;
    if (way == HL_OUTPUT)
        return size == ROW && !r[1];
    if (size != CONTROL)
        return 0;
    if (way == HL_ASK)
        return 1;
    static const uint8_t NONE[CONTROL];
    switch (r[1]) {
    case GET_VERSION: case GET_EFFECT: return !memcmp(r + 2, NONE, 7);
    case SET_ROW: return !r[2] && r[3] < ROWS && !memcmp(r + 4, NONE, 5);
    case SET_EFFECT: /* on, an effect of the table of both sources, speed to 10, brightness, one of the colors, its way; not stored */
        return r[2] == ON && r[3] && (r[3] == OWN_COLORS || strchr("\x02\x03\x04\x05\x06\x09\x0A\x0E\x11", r[3])) && r[4] <= 10 &&
               r[5] <= BRIGHTEST && r[6] <= 8 && r[7] <= 4 && !r[8];
    }
    return 0;
}

/* The answer as the controller gives it: the question, then 7 bytes. */
static int ask(struct hl *h, uint8_t what, uint8_t answer[8])
{
    uint8_t out[CONTROL] = {0, what}, in[CONTROL] = {0};
    int error = hl_send(h, HL_FEATURE, out, sizeof out), got = error ? error : hl_ask(h, in, sizeof in);
    if (got < 0)
        return got;
    if (got != CONTROL || in[1] != what)
        return -EPROTO;
    memcpy(answer, in + 1, 8);
    return 0;
}

static int effect(struct hl *h, const uint8_t settings[5])
{
    uint8_t out[CONTROL] = {0, SET_EFFECT, ON};
    memcpy(out + 3, settings, 5);
    return hl_send(h, HL_FEATURE, out, sizeof out);
}

static int start(struct hl *h)
{
    uint8_t version[8];
    int error = ask(h, GET_VERSION, version);
    if (!error)
        error = ask(h, GET_EFFECT, h->own.before);
    h->version = version[1] << 8 | version[2];
    h->lights = ROWS * COLUMNS;
    return error;
}

/* The most that all keys together may ask for: what the program of the maker gives white, green 126 and blue 120 of 255 (tuxedo-drivers,
 * ite_8291.c, color_scaling, for a board that it does not name). Its comments speak of a tint and not of the current, and three boards
 * have no scaling at all, so this is care: nobody has said that more does harm, or that it doesn't. Few bright keys, or one full color,
 * are not touched. */
enum { MOST = ROWS * COLUMNS * (255 + 126 + 120) };

static int level(const uint8_t *rgb)
{
    int sum = 0;
    for (int i = 0; i < ROWS * COLUMNS * 3; i++)
        sum += rgb[i];
    return sum > MOST ? MOST * 255 / sum : 255;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    const int bright = level(rgb), same = old && level(old) == bright;
    int error = old ? 0 : effect(h, (const uint8_t[]){OWN_COLORS, 0, BRIGHTEST, 0, 0});
    for (int row = 0; row < ROWS && !error; row++, rgb += COLUMNS * 3) {
        uint8_t out[ROW] = {0};
        if (same && !memcmp(rgb, old + row * COLUMNS * 3, COLUMNS * 3))
            continue;
        for (int i = 0; i < COLUMNS; i++)
            for (int color = 0; color < 3; color++)
                out[2 + (2 - color) * COLUMNS + i] = (uint8_t)(rgb[i * 3 + color] * bright / 255);
        error = hl_send(h, HL_FEATURE, (const uint8_t[CONTROL]){0, SET_ROW, 0, (uint8_t)row}, CONTROL);
        if (!error)
            error = hl_send(h, HL_OUTPUT, out, sizeof out);
    }
    return error;
}

/* The effect that was there when it was opened. Colors of each key can't be read back; then, and if it was off, soft white stays. */
static int release(struct hl *h)
{
    const uint8_t *was = h->own.before + 2;
    uint8_t rest[ROWS * COLUMNS * 3];
    if (h->own.before[1] == ON && was[0] != OWN_COLORS && !effect(h, was))
        return 0;
    memset(rest, 32, sizeof rest);
    return frame(h, rest, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* Neither source says how fast it may go. A full frame is 13 reports, so this is at most 25 a second. */
    .report_gap = 1 * HL_MS, .frame_gap = 40 * HL_MS, .again = 1000 * HL_MS,
};
