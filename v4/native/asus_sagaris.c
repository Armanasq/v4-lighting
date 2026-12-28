/*
 * asus_sagaris: the one color of the ASUS Sagaris GK1100 keyboard. See hid_light.h for the rules that every driver keeps.
 *
 * Every report is an output report of 65 bytes with the number 6. What is sent, and nothing else:
 *
 *     06 0b 03                                what does it show? The answer: effect at byte 3, brightness, speed, number of its color
 *     06 0b 05                                its seven colors, an answer for each, red, green and blue from byte 4 on, 0 to 15. Only the first is used here
 *     06 0b 04 00 00 red green blue           set the first color
 *     06 0b 01 effect brightness speed number show this. For the computer's color 01 03 00 00: steady, bright
 *
 * Stored: OpenRGB marks all effects as saved by the keyboard itself. At the end the first color and the effect go back as they were read.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), the code is our own: Controllers/AsusLegacyUSBController/AsusSagarisKeyboardController/
 * AsusSagarisKeyboardController.cpp (Mola19, 20 Aug 2023), its header, its RGBController and AsusSagarisKeyboardControllerDetect.cpp.
 * Not as there: it writes all seven colors, so the user's own are lost. Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { uint8_t shown[4], first[3]; }; /* as they were before */
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 65, SHOW = 1, SHOWN = 3, COLOR = 4, COLORS = 5 };
static const uint8_t OURS[4] = {1, 3, 0, 0}, MOST[4] = {7, 3, 3, 7};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x0B05 && f->product == 0x1835 && f->interface == 1 && hl_declares(f, 0xFF02, 2) && hl_declared(f, 0x90, 6) == SIZE - 1;
}

static int in_range(const uint8_t *shown)
{
    for (int i = 0; i < 4; i++)
        if (shown[i] > MOST[i])
            return 0;
    return 1;
}
static int is_color(const uint8_t *c) { return c[0] < 16 && c[1] < 16 && c[2] < 16; }

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    size_t used = 3;
    (void)h;
    if (way != HL_OUTPUT || size != SIZE || r[0] != 6 || r[1] != 0x0B)
        return 0;
    if (r[2] == SHOW && in_range(r + 3))
        used = 7;
    else if (r[2] == COLOR && !r[3] && !r[4] && is_color(r + 5))
        used = 8;
    else if (r[2] != SHOWN && r[2] != COLORS)
        return 0;
    while (used < size && !r[used])
        used++;
    return used == size;
}

static int say(struct hl *h, uint8_t command, const uint8_t *data, size_t size)
{
    uint8_t out[SIZE] = {6, 0x0B, command};
    if (size)
        memcpy(out + (command == COLOR ? 5 : 3), data, size);
    return hl_send(h, HL_OUTPUT, out, SIZE);
}

static int ask(struct hl *h, uint8_t command, int at, uint8_t *to, int size)
{
    static const uint8_t NUMBER = 6;
    uint8_t in[SIZE];
    hl_drop(h);
    int error = say(h, command, NULL, 0), got = error ? error : hl_answer(h, &NUMBER, 1, in, sizeof in);
    if (got < at + size)
        return got < 0 ? got : -EPROTO;
    memcpy(to, in + at, (size_t)size);
    return 0;
}

static int start(struct hl *h)
{
    struct hl_state before;
    h->lights = 1;
    int error = ask(h, SHOWN, 3, h->own.shown, 4);
    if (error || !in_range(h->own.shown))
        return error ? error : -EPROTONOSUPPORT;
    error = ask(h, COLORS, 4, h->own.first, 3);
    if (error || !is_color(h->own.first))
        return error ? error : -EPROTONOSUPPORT;
    if (hl_recall(h, &h->own, &before, sizeof before) && !memcmp(h->own.shown, OURS, 4) && in_range(before.shown) && is_color(before.first))
        hl_take(h, &before);
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = say(h, COLOR, (const uint8_t[]){rgb[0] >> 4, rgb[1] >> 4, rgb[2] >> 4}, 3);
    return error || old ? error : say(h, SHOW, OURS, 4);
}

static int release(struct hl *h)
{
    int error = say(h, COLOR, h->own.first, 3);
    return error ? error : say(h, SHOW, h->own.shown, 4);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .asks = 1,
    .report_gap = 20 * HL_MS, .frame_gap = 100 * HL_MS, /* the source waits up to 20 ms for an answer to 01 that it does not look at */
};
