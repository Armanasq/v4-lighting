/*
 * corsair_mat: the Corsair MM800 RGB Polaris mouse mat, 15 lights, and the ST100 RGB headset stand, 9 lights (USB 1b1c).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 0, and only if it declares the page FFC2. What is sent, output reports of 65 bytes, and nothing else:
 *
 *     00, 07 04 02                     the program controls it. Neither has keys or buttons that this could change
 *     00, 07 05 02 00 kind             it sets the lights: 4 for the mat, 3 for the stand. They go dark, so it is not repeated
 *     00, 07 22 count 00, then RGB     the color of each light, in the device's order. On the stand light 4 is the logo
 *     00, 07 04 01                     give back the effect that is stored in it
 *
 * From OpenRGB a4d6ce27, Controllers/CorsairPeripheralController/CorsairPeripheralController.cpp lines 72, 157 to 180, 336 to 415, 499 to
 * 521, 690 to 705 and 988 to 1026: by Adam Honse (CalcProgrammer1), 09 Jan 2020, GPL-2.0-or-later. Messages and order as there, code
 * written new. A comment there says that the stand did not update completely with such reports; it sends them so all the same.
 * Only facts from OpenLinkHub 4bf0a064, src/devices/mm800/mm800.go and st100/st100.go (Nikola Jurkovic, GPL-3.0 or later): interface 0,
 * the order of the lights and the way back. It sends a count of 20 to both; OpenRGB's is the number of lights.
 * Only facts from ckb-next e22eaf2f, src/daemon/led_mousepad.c (the ckb-next developers, GPL-2.0): 15 lights.
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { REPORT = 65, MAT = 0x1B3B, STAND = 0x0A34, MAT_LIGHTS = 15, STAND_LIGHTS = 9 };

/* Does it declare the page FFC2? No source tells the usage on it for every model. */
static int light_page(const struct hl_facts *f)
{
    for (size_t i = 0; i + 3 <= f->size; i++)
        if (!memcmp(f->descriptor + i, "\x06\xC2\xFF", 3))
            return 1;
    return 0;
}

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x1B1C && (f->product == MAT || f->product == STAND) && f->interface == 0 && light_page(f);
}

static uint8_t kind(const struct hl *h) { return h->lights == MAT_LIGHTS ? 4 : 3; }

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_OUTPUT || size != REPORT || r[0] || r[1] != 0x07)
        return 0;
    size_t used = r[2] == 0x22 ? 5 + (size_t)h->lights * 3 : 6;
    for (size_t i = used; i < REPORT; i++)
        if (r[i])
            return 0;
    if (r[2] == 0x22)
        return r[3] == h->lights && !r[4];
    return (r[2] == 0x04 && (r[3] == 1 || r[3] == 2) && !r[4] && !r[5]) || (r[2] == 0x05 && r[3] == 2 && !r[4] && r[5] == kind(h));
}

static int say(struct hl *h, uint8_t what, uint8_t how, uint8_t value)
{
    return hl_send(h, HL_OUTPUT, (const uint8_t[REPORT]){0, 0x07, what, how, 0, value}, REPORT);
}

static int start(struct hl *h)
{
    h->lights = h->facts.product == MAT ? MAT_LIGHTS : STAND_LIGHTS;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t out[REPORT] = {0, 0x07, 0x22, (uint8_t)h->lights};
    int error = old ? 0 : say(h, 0x04, 2, 0);
    if (!old && !error)
        error = say(h, 0x05, 2, kind(h));
    memcpy(out + 5, rgb, (size_t)h->lights * 3);
    return error ? error : hl_send(h, HL_OUTPUT, out, sizeof out);
}

static int release(struct hl *h) { return say(h, 0x04, 1, 0); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 10 * HL_MS, .frame_gap = 40 * HL_MS, /* ckb-next waits up to 10 ms with mats and mice, and says it is a guess */
};
