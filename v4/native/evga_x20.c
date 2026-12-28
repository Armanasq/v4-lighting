/*
 * evga_x20: the three lights of the EVGA X20 mouse, by cable (3842:2420) or through its receiver (3842:2402): front, wheel and logo.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Every report is a feature report of 64 bytes without a number, so 0 is in front, and the mouse's word is read after each. `air` is 2 for the receiver, 0 for the
 * cable. What is sent, and nothing else:
 *
 *     00 00 00 air 1d 02 80 02 light                  ask for one light. The answer has from byte 9 on: effect, brightness, speed, 0, when it begins, how many
 *                                                     colors, the colors
 *     00 00 00 00  1d 02 81 01 light effect           set the effect. The source has 0 here for the receiver too
 *     00 00 00 air 1d 02 00 02 light effect ...       set all that, in the same order; for breathing once more with a1 at byte 1, which "activates" it
 *
 * The mouse says a0 at byte 1 while it is not ready, and a4 when it is asleep. A frame that a sleeping mouse does not get is an error, and sent again later.
 *
 * Stored: OpenRGB marks all effects as saved by the mouse itself. At the end each light gets back what was read at the beginning.
 *
 * Adapted from OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/EVGAUSBController/EVGAMouseController/: EVGAMouseController.cpp, its header and
 * EVGAMouseControllerDetect.cpp (Cooper Knaak, 23 Jan 2022), and RGBController_EVGAMouse.cpp for the order of the reports.
 * Not as there: it takes a sleeping mouse for one that shows white, waits up to a second for each answer, and never gives the lights back.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
enum { ZONES = 3, SETTING = 27 }; /* effect, brightness, speed, 0, when, how many colors, seven colors */
struct hl_state { uint8_t light[ZONES][SETTING]; }; /* as they were before */
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 65, AT = 9, STEADY = 1, BREATHING = 2, FULL = 100, COLORS = 7, WHEN = 2, TRIES = 20, NOT_READY = 0xA0, ASLEEP = 0xA4, AGAIN = 0xA1 };
enum { ASK = 0x80, EFFECT = 0x81, SET = 0 };

static uint8_t air(const struct hl *h) { return h->facts.product == 0x2402 ? 2 : 0; }
static int effect(uint8_t n) { return n >= 1 && n <= 6 && n != 5; }

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x3842 && (f->product == 0x2420 || f->product == 0x2402) && f->interface == 2 && hl_declares(f, 0xFFFF, 0) && hl_declared(f, 0xB0, 0) == SIZE - 1;
}

/* Is this what a light can have, and nothing behind its colors? */
static int setting(const uint8_t *s)
{
    int used = 6 + s[5] * 3;
    if (!effect(s[0]) || s[1] > FULL || s[2] > FULL || s[3] || s[4] > WHEN || !s[5] || s[5] > COLORS)
        return 0;
    while (used < SETTING && !s[used])
        used++;
    return used == SETTING;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    static const uint8_t NOTHING[SIZE];
    size_t used;
    if (way == HL_OUTPUT || size != SIZE)
        return 0;
    if (way == HL_ASK)
        return !memcmp(r, NOTHING, SIZE);
    if (r[0] || r[2] || r[3] != (r[6] == EFFECT ? 0 : air(h)) || r[4] != 0x1D || r[5] != 2 || r[7] != (r[6] == EFFECT ? 1 : 2) || r[8] >= ZONES)
        return 0;
    if (r[6] == ASK)
        used = AT;
    else if (r[6] == EFFECT && effect(r[AT]))
        used = AT + 1;
    else if (r[6] == SET && setting(r + AT))
        used = AT + SETTING;
    else
        return 0;
    return (!r[1] || (r[1] == AGAIN && r[6] == SET)) && !memcmp(r + used, NOTHING, SIZE - used);
}

/* Send a report and read what the mouse says to it, until it is ready. */
static int say(struct hl *h, uint8_t first, uint8_t command, int light, const uint8_t *data, size_t size, uint8_t *in)
{
    uint8_t out[SIZE] = {0, first, 0, command == EFFECT ? 0 : air(h), 0x1D, 2, command, command == EFFECT ? 1 : 2, (uint8_t)light};
    if (size)
        memcpy(out + AT, data, size);
    int error = hl_send(h, HL_FEATURE, out, SIZE);
    for (int i = 0; i < TRIES && !error; i++) {
        memset(in, 0, SIZE);
        int got = hl_ask(h, in, SIZE);
        if (got != SIZE)
            return got < 0 ? got : -EPROTO;
        if (in[1] == ASLEEP)
            return -ETIMEDOUT;
        if (in[1] != NOT_READY)
            return 0;
    }
    return error ? error : -ETIMEDOUT;
}

static int start(struct hl *h)
{
    static const uint8_t HEAD[] = {0x1D, 2, ASK, 2};
    struct hl_state before;
    int ours = 1;
    h->lights = ZONES;
    for (int i = 0; i < ZONES; i++) {
        uint8_t in[SIZE], *own = h->own.light[i];
        int error = say(h, 0, ASK, i, NULL, 0, in);
        if (error)
            return error;
        memcpy(own, in + AT, SETTING);
        own[3] = 0;
        if (memcmp(in + 4, HEAD, sizeof HEAD) || !setting(own))
            return -EPROTONOSUPPORT;
        ours &= !memcmp(own, (const uint8_t[]){STEADY, FULL, 0, 0, 0, 1}, 6);
    }
    if (hl_recall(h, &h->own, &before, sizeof before) && ours) {
        for (int i = 0; i < ZONES; i++)
            if (!setting(before.light[i]))
                return 0;
        hl_take(h, &before);
    }
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    static const uint8_t ONE = STEADY;
    uint8_t in[SIZE];
    int error = 0;
    for (int i = 0; i < ZONES && !old && !error; i++)
        error = say(h, 0, EFFECT, i, &ONE, 1, in);
    for (int i = 0; i < ZONES && !error; i++) {
        const uint8_t now[SETTING] = {STEADY, FULL, 0, 0, 0, 1, rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2]};
        if (!old || memcmp(rgb + i * 3, old + i * 3, 3))
            error = say(h, 0, SET, i, now, SETTING, in);
    }
    return error;
}

static int release(struct hl *h)
{
    uint8_t in[SIZE];
    int error = 0;
    for (int i = 0; i < ZONES && !error; i++)
        error = say(h, 0, EFFECT, i, h->own.light[i], 1, in);
    for (int i = 0; i < ZONES && !error; i++) {
        error = say(h, 0, SET, i, h->own.light[i], SETTING, in);
        if (!error && h->own.light[i][0] == BREATHING)
            error = say(h, AGAIN, SET, i, h->own.light[i], SETTING, in);
    }
    return error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .asks = 1,
    .report_gap = 10 * HL_MS, .frame_gap = 200 * HL_MS, /* the source's 10 ms: reports closer than that "have no effect, despite the device responding properly" */
};
