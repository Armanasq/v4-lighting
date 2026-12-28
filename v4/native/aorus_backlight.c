/*
 * aorus_backlight: the second light of the Gigabyte Aorus 17X, 15BKF and 16X laptops: one of seven colors. The keyboards are in small_lights.c. See
 * hid_light.h for the rules that every driver keeps.
 *
 * What is sent, and nothing else: feature 00 08 00 01 00, the brightness up to 32, the number of the color, 01, and ff less all of them.
 *
 * Stored: OpenRGB marks this mode as saved by the device itself. No source can read what it showed before, so a soft white stays.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), the code is our own: Controllers/GigabyteAorusLaptopController/GigabyteAorusLaptopController.cpp SetMode
 * and GetColourIndex, its RGBController, header and detector (Morgan Guimard, 5 Jun 2023).
 *
 * Two lists there give green, blue and orange different numbers. Here the one that its code follows, so these three may be mixed up. Yellow is 3 in both.
 * Not as there: red, green and blue count from half of the strongest one on, and that one gives the brightness. Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 9, BRIGHTEST = 50, COLORS = 7 };

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x0414 && (f->product == 0x7A42 || f->product == 0x7A44 || f->product == 0x8012) && f->interface == 3 &&
           hl_declares(f, 0xFF01, 1) && hl_declared(f, 0xB0, 0) == SIZE - 1;
}

static void fill(uint8_t out[SIZE], uint8_t brightness, uint8_t color)
{
    memcpy(out, (uint8_t[SIZE]){0, 8, 0, 1, 0, brightness, color, 1, (uint8_t)(0xFF - 8 - 1 - 1 - brightness - color)}, SIZE);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    uint8_t is[SIZE];
    (void)h;
    if (way != HL_FEATURE || size != SIZE || r[5] > BRIGHTEST || r[6] < 1 || r[6] > COLORS)
        return 0;
    fill(is, r[5], r[6]);
    return !memcmp(r, is, SIZE);
}

static int start(struct hl *h)
{
    h->lights = 1;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    static const uint8_t NUMBER[8] = {1, 1, 2, 3, 4, 6, 4, 7}; /* by which of red (1), green (2) and blue (4) are lit */
    uint8_t out[SIZE], top = rgb[0] > rgb[1] ? rgb[0] : rgb[1];
    int lit = 0;
    (void)old;
    top = rgb[2] > top ? rgb[2] : top;
    for (int color = 0; color < 3 && top; color++)
        lit |= (rgb[color] * 2 >= top) << color;
    fill(out, (uint8_t)(top * BRIGHTEST / 255), NUMBER[lit]);
    return hl_send(h, HL_FEATURE, out, SIZE);
}

static int release(struct hl *h) { return frame(h, (const uint8_t[]){32, 32, 32}, NULL); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .report_gap = 5 * HL_MS, .frame_gap = 100 * HL_MS, /* no source says how fast */
};
