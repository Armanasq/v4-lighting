/*
 * instant_mouse: mice with the chip of Instant Microelectronics, sold under many names. One color. See hid_light.h for the rules that every driver keeps.
 *
 * What is sent, and nothing else, as feature reports of 8 bytes:
 *
 *     07 13 ff a0 0b 08 00 00     show a color of the computer, at full brightness. Once, before the first color
 *     07 14 xg rb 00 00 00 00     the color for the pointer speed x: 0, 2, 4, 6, 8 and a. 4 bits for each part, and f is dark
 *
 * Stored: not known. The source marks the mouse as not saving, and nobody has shown it. It can't read what was shown before, so a soft white stays.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), the code is our own: Controllers/InstantMouseController/ (Morgan Guimard, 19 Jan 2024), which says
 * that this "should work with all mouse with this chip". Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 8, SPEEDS = 6 };

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x30FA && (f->product == 0x1030 || f->product == 0x1040 || f->product == 0x1440 || f->product == 0x1540) && f->interface == 1 &&
           hl_declares(f, 0xFF01, 1) && hl_declared(f, 0xB0, 7) == SIZE - 1;
}

static const uint8_t MODE[SIZE] = {7, 0x13, 0xFF, 0xA0, 0x0B, 8};

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    (void)h;
    if (way != HL_FEATURE || size != SIZE)
        return 0;
    return !memcmp(r, MODE, SIZE) || (r[0] == 7 && r[1] == 0x14 && !(r[2] >> 4 & 1) && r[2] >> 4 < SPEEDS * 2 && !(r[4] | r[5] | r[6] | r[7]));
}

static int start(struct hl *h)
{
    h->lights = 1;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = old ? 0 : hl_send(h, HL_FEATURE, MODE, SIZE);
    for (int speed = 0; speed < SPEEDS && !error; speed++)
        error = hl_send(h, HL_FEATURE, (uint8_t[SIZE]){7, 0x14, (uint8_t)(speed << 5 | (15 - rgb[1] / 16)), (uint8_t)((15 - rgb[0] / 16) << 4 | (15 - rgb[2] / 16))}, SIZE);
    return error;
}

static int release(struct hl *h) { return frame(h, (const uint8_t[]){32, 32, 32}, MODE); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .report_gap = 5 * HL_MS, .frame_gap = 100 * HL_MS, /* no source says how fast */
};
