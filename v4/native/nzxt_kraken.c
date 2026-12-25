/*
 * nzxt_kraken: the lights of NZXT's Kraken X42, X52, X62, X72 (USB 1e71:170e) and M22 (1715).
 * See hid_light.h for the rules that every driver keeps. The Kraken X3 (2007, 2014) speaks the language of nzxt_hue2.
 *
 * These pump the water of a processor. One report is sent, and nothing else, neither at the start nor at the end:
 *
 *     02 4C 00 00 02 G R B, 8 times R G B     the logo and the ring of 8 lights, one steady color each
 *
 * 02 4D sets fan and pump on the same interface, and is never sent. What is set lasts as long as the cooler has power (liquidctl,
 * docs/kraken-x2-m2-guide.md line 10), so the fan and the pump keep their curves and the last color stays. A steady color needs no repeating.
 * With its number the report has 64 bytes in OpenRGB and 65 in liquidctl, so the cooler's own description decides between these two.
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/NZXTKrakenController/NZXTKrakenController.cpp lines 113 to 330, by Martin Hartl (inlart), 2020,
 * GPL-2.0-or-later. OpenRGB reads the cooler's status without a limit of time, which this driver doesn't read at all. Facts only: liquidctl 292dc561,
 * driver/kraken2.py (GPL-3.0-or-later: the same bytes). Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { COUNT = 9, HEAD = 5, USED = HEAD + COUNT * 3, SHORT = 64, LONG = 65 };
static const uint8_t BEGIN[HEAD] = {0x02, 0x4C, 0x00, 0x00, 0x02};

static size_t size_of(const struct hl_facts *f) { return hl_declared(f, 0x90, BEGIN[0]) + 1; }

static int fits(const struct hl_facts *f)
{
    size_t size = size_of(f);
    return f->vendor == 0x1E71 && (f->product == 0x170E || f->product == 0x1715) && f->interface == 0 && (size == SHORT || size == LONG);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_OUTPUT || size != size_of(&h->facts) || memcmp(r, BEGIN, HEAD))
        return 0;
    for (size_t i = USED; i < size; i++)
        if (r[i])
            return 0;
    return 1;
}

static int start(struct hl *h)
{
    h->lights = COUNT;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    (void)old;
    uint8_t out[LONG] = {0};
    memcpy(out, BEGIN, HEAD);
    memcpy(out + HEAD, rgb, COUNT * 3);
    out[HEAD] = rgb[1];
    out[HEAD + 1] = rgb[0];
    return hl_send(h, HL_OUTPUT, out, size_of(&h->facts));
}

static int release(struct hl *h)
{
    (void)h;
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .report_gap = 0, .frame_gap = 50 * HL_MS, .again = 0,
};
