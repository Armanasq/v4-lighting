/*
 * msi_vigor: the MSI Vigor GK30 keyboard: six zones, seven colors. See hid_light.h for the rules that every driver keeps.
 *
 * What is sent, and nothing else: feature 07 ff 70, six numbers of colors, two in a byte with the first in the upper half, the brightness 1 to 3, 00. And
 * 07 ff 00 for a dark picture, as black has no number.
 *
 * Stored: OpenRGB marks this mode as saved by the keyboard itself. No source can read what it showed before, so a soft white stays.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), the code is our own: Controllers/MSIVigorController/MSIVigorGK30Controller.cpp SetMode and
 * GetColourIndex, its header and MSIVigorControllerDetect.cpp (Morgan Guimard, 1 Jun 2022).
 *
 * Not as there: the source counts only the strongest of red, green and blue, and those just as strong, so a white that is a little warm is red, and a dark zone
 * is red as well. Here all from half of the strongest one on count, and a dark zone beside a lit one is blue, the darkest of the seven.
 * The strongest color of the picture gives the brightness. Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { ZONES = 6, SIZE = 8, CUSTOM = 0x70, COLORS = 7, BLUE = 4 };

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x0DB0 && f->product == 0x0B30 && f->interface == 1 && hl_declares(f, 0xFF01, 1) && hl_declared(f, 0xB0, 7) == SIZE - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    (void)h;
    if (way != HL_FEATURE || size != SIZE || r[0] != 7 || r[1] != 0xFF || r[7])
        return 0;
    if (!r[2])
        return !(r[3] | r[4] | r[5] | r[6]);
    for (int i = 3; i < 6; i++)
        if (r[i] >> 4 >= COLORS || (r[i] & 15) >= COLORS)
            return 0;
    return r[2] == CUSTOM && r[6] >= 1 && r[6] <= 3;
}

static int start(struct hl *h)
{
    h->lights = ZONES;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    static const uint8_t NUMBER[8] = {BLUE, 0, 2, 1, 4, 5, 3, 6}; /* by which of red (1), green (2) and blue (4) are lit */
    uint8_t out[SIZE] = {7, 0xFF, CUSTOM}, most = 0;
    (void)old;
    for (int zone = 0; zone < ZONES; zone++, rgb += 3) {
        uint8_t top = rgb[0] > rgb[1] ? rgb[0] : rgb[1];
        int lit = 0;
        top = rgb[2] > top ? rgb[2] : top;
        most = top > most ? top : most;
        for (int color = 0; color < 3 && top; color++)
            lit |= (rgb[color] * 2 >= top) << color;
        out[3 + zone / 2] |= (uint8_t)(NUMBER[lit] << (zone % 2 ? 0 : 4));
    }
    out[6] = (uint8_t)(1 + (most > 85) + (most > 170));
    if (!most)
        memset(out + 2, 0, SIZE - 2);
    return hl_send(h, HL_FEATURE, out, SIZE);
}

static int release(struct hl *h)
{
    uint8_t soft[ZONES * 3];
    memset(soft, 32, sizeof soft);
    return frame(h, soft, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .report_gap = 10 * HL_MS, .frame_gap = 100 * HL_MS, /* 10 ms as in the source */
};
