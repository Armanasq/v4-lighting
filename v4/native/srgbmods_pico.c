/*
 * srgbmods_pico: SRGBmods' Pico LED Controller, a hub for two strips (USB 16d0:1123).
 * See hid_light.h for the rules that every driver keeps. It has no plug for a fan's speed.
 *
 * What is sent, and nothing else. Reports without a number, so 0 is in front of 64 bytes:
 *
 *     n 00 last output, 20 lights     the n-th report of an output (1 or 2), of which `last` is the last one, in RGB
 *
 * The hub goes back to its own light 10 s after the last report (OpenRGB), so nothing is stored, a whole frame goes out again after 4 s, and
 * there is nothing to send at the end. The second byte is a reset in OpenRGB's code, which never sets it, and nor does this.
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/SRGBmodsController/SRGBmodsPicoController/SRGBmodsPicoController.cpp lines 78 to 150, by Adam
 * Honse (CalcProgrammer1), 2022, GPL-2.0-or-later. OpenRGB keeps the hub awake with an empty report, whose number of reports is 0; the
 * same frame again does that too, and lights a hub that lost its power for a moment.
 * Nobody says how much current an output stands. Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 65, OUTPUTS = 2, MOST = 512, PART = 20, HEAD = 5 };

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x16D0 && f->product == 0x1123 && f->interface == 0 && hl_declared(f, 0x90, 0) == SIZE - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_OUTPUT || size != SIZE || r[0] || !r[1] || r[2] || r[4] < 1 || r[4] > OUTPUTS)
        return 0;
    int lights = h->outputs[r[4] - 1], left = lights - (r[1] - 1) * PART;
    if (left < 1 || r[3] != (lights + PART - 1) / PART)
        return 0;
    for (int i = HEAD + 3 * left; i < SIZE; i++)
        if (r[i])
            return 0;
    return 1;
}

static int start(struct hl *h) { return hl_told(h, OUTPUTS, MOST, HL_PLUG); }

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = 0;
    for (int output = 0, at = 0; output < OUTPUTS; at += h->outputs[output++] * 3) {
        int lights = h->outputs[output];
        if (old && !memcmp(rgb + at, old + at, (size_t)lights * 3))
            continue;
        for (int first = 0; first < lights && !error; first += PART) {
            uint8_t out[SIZE] = {0, (uint8_t)(first / PART + 1), 0, (uint8_t)((lights + PART - 1) / PART), (uint8_t)(output + 1)};
            memcpy(out + HEAD, rgb + at + first * 3, 3 * (size_t)(lights - first < PART ? lights - first : PART));
            error = hl_send(h, HL_OUTPUT, out, SIZE);
        }
    }
    return error;
}

static int release(struct hl *h)
{
    (void)h;
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 0, .frame_gap = 50 * HL_MS, .again = 4000 * HL_MS,
};
