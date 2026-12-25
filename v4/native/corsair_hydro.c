/*
 * corsair_hydro: the lights of Corsair's coolers Hydro Platinum, RGB PRO XT and iCUE Elite RGB (USB 1b1c).
 * See hid_light.h for the rules that every driver keeps.
 *
 * These pump the water of a processor. Each report is 3F, number * 8 + command, 61 bytes of data and a checksum (CRC-8, polynomial 07),
 * with a 0 in front as it has no report number. The speeds are command 0 and command 3, both with 14 as their first byte. Neither is here: of
 * these commands only the question and the two tables below go out, byte for byte. The cooler goes on with the curve that it has, by its own water sensor (liquidctl,
 * docs/corsair-platinum-pro-xt-guide.md). What is sent, and nothing else:
 *
 *     command 0 with FF and zeros              how are you? The answer has its own checksum and the firmware version (liquidctl, get_status), and a
 *                                              device that doesn't give it gets no colors
 *     command 1, 2, 3 with the tables READY    the lights are ours, once before the first colors
 *     command 4, 5, 6                          the colors of lights 1 to 20, 21 to 40 and 41 to 48, in BGR
 *     command 2, 3, 4, 1 with the tables BACK  the cooler's own light again
 *
 * Messages less than 5 ms apart lock the cooler up (OpenRGB, SendColors), so it gets 10 ms, and its answer is waited for: OpenRGB reads none
 * for colors. An answer has the cooler's state in one form, whatever was asked (liquidctl, _send_command), so a fan program that
 * hears ours by chance reads nothing wrong. A cooler that says nothing gets nothing more until the app tries again after a pause.
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/CorsairHydroPlatinumController/CorsairHydroPlatinumController.cpp lines 51 to 345, by Kasper (2021) and
 * Nikola Jurkovic (2025), GPL-2.0-or-later: the tables and their order. OpenRGB starts its number from a variable that was never set, and offers up to 32
 * lights on fans of coolers that have none. Facts only: liquidctl 292dc561, driver/hydro_platinum.py (GPL-3.0-or-later: the same tables, which product
 * has how many lights) and OpenLinkHub, src/devices/elite/elite.go (GPL-3.0-or-later: the same tables, product 0c2d).
 * Nothing says "store" here; liquidctl: "Animations still require successive calls". Nobody says that a color is lost with the power, so it counts as unknown. Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { uint8_t number, said[65]; }; /* the last answer */
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 65, DATA = 61, PART = 20 };
#define FF15 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF
#define FF21 FF15, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF
struct table { uint8_t command, data[DATA]; };
static const struct table READY[] = {
    {1, {0x01, 0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x7F, 0x7F, 0x7F, 0x7F, 0xFF, 0x00, 0xFF, 0xFF,
         0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, FF15}},
    {2, {0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17,
         0x18, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, FF21}},
    {3, {0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F,
         0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x4F, FF21}}};
static const struct table BACK[] = {
    {2, {0x0A, 0x01, 0x04, 0x07, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x00, 0x01, 0x02, 0x03, 0x04, 0x01, 0x0A, 0x07, 0x04, 0x0B, 0x0A, 0x09, 0x08,
         0x07, 0x06, 0x05, 0x04, 0x03, 0x02, 0x01, 0x00, 0x01, 0x0A, 0x07, 0x04, 0x01, 0x0A, 0x09, 0x08, FF21}},
    {3, {0x07, 0x06, 0x05, 0x04, 0x03, 0x02, 0x01, 0x00, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C,
         0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, FF21}},
    {4, {0x00, 0x00, 0xFF, 0x00, 0x4A, 0xFF, 0x00, 0x94, 0xFF, 0x00, 0xDF, 0xFF, 0x00, 0xFF, 0xAA, 0x00, 0xFF, 0x15, 0x7F, 0x7F, 0x00, 0xFA, 0x00, 0x06,
         0xDB, 0x00, 0x32, 0xD7, 0x00, 0x58, 0xF6, 0x00, 0x76, 0x94, 0x00, 0xB4}},
    {1, {0x00, 0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x7F, 0x7F, 0x7F, 0x7F, 0x7F, 0x09, 0x20, 0x07,
         0x00, 0x0B, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, FF15}}};

/* The lights of a product: 16 on the pump, and those of two fans that came with it. 0 for one that is not known. */
static int lights_of(const struct hl_facts *f)
{
    if (f->vendor != 0x1B1C)
        return 0;
    switch (f->product) {
    case 0x0C17: case 0x0C18: return 16 + 2 * 4;
    case 0x0C19: return 16 + 2 * 16;
    case 0x0C20: case 0x0C21: case 0x0C22: case 0x0C29: case 0x0C2D: case 0x0C35: case 0x0C36: case 0x0C37: case 0x0C40: case 0x0C41: return 16;
    }
    return 0;
}

static int fits(const struct hl_facts *f)
{
    return lights_of(f) && f->interface == 0 && hl_declared(f, 0x90, 0) == SIZE - 1;
}

static uint8_t checksum(const uint8_t *data, size_t size)
{
    uint8_t value = 0;
    while (size--) {
        value ^= *data++;
        for (int i = 0; i < 8; i++)
            value = (uint8_t)(value << 1 ^ (value & 0x80 ? 7 : 0));
    }
    return value;
}

static int known(const struct table *tables, size_t count, const uint8_t *r)
{
    for (size_t i = 0; i < count; i++)
        if (tables[i].command == (r[2] & 7) && !memcmp(tables[i].data, r + 3, DATA))
            return 1;
    return 0;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_OUTPUT || size != SIZE || r[0] || r[1] != 0x3F || !(r[2] >> 3) || r[SIZE - 1] != checksum(r + 2, SIZE - 3))
        return 0;
    int first = ((r[2] & 7) - 4) * PART, lights = lights_of(&h->facts) - first;
    if (!(r[2] & 7)) { /* the question, and not a speed */
        for (int i = 4; i < SIZE - 1; i++)
            if (r[i])
                return 0;
        return r[3] == 0xFF;
    }
    if (first < 0)
        return known(READY, 3, r) || known(BACK, 4, r);
    for (int i = 3 + 3 * (lights < 0 ? 0 : lights > PART ? PART : lights); i < SIZE - 1; i++)
        if (r[i])
            return 0;
    return lights > 0;
}

static int tell(struct hl *h, uint8_t command, const uint8_t data[DATA])
{
    uint8_t out[SIZE] = {0, 0x3F}, *in = h->own.said;
    h->own.number = h->own.number % 31 + 1;
    out[2] = (uint8_t)(h->own.number << 3 | command);
    memcpy(out + 3, data, DATA);
    out[SIZE - 1] = checksum(out + 2, SIZE - 3);
    hl_drop(h);
    int got = hl_send(h, HL_OUTPUT, out, SIZE);
    if (!got)
        got = hl_answer(h, in, 0, in, SIZE);
    return got < 0 ? got : 0;
}

static int start(struct hl *h)
{
    static const uint8_t HOW[DATA] = {0xFF};
    const uint8_t *in = h->own.said;
    h->lights = lights_of(&h->facts);
    int error = tell(h, 0, HOW);
    if (!error && (!in[2] || in[2] == 0xFF || checksum(in + 1, SIZE - 2)) /* FF is our own question again */)
        error = -EPROTONOSUPPORT;
    h->version = (in[2] >> 4) << 16 | (in[2] & 15) << 8 | in[3];
    return error;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = 0;
    for (int i = 0; !old && i < 3 && !error; i++)
        error = tell(h, READY[i].command, READY[i].data);
    for (int first = 0; first < h->lights && !error; first += PART) {
        uint8_t data[DATA] = {0};
        for (int i = 0; i < PART && first + i < h->lights; i++) {
            const uint8_t *color = rgb + (first + i) * 3;
            memcpy(data + i * 3, (const uint8_t[]){color[2], color[1], color[0]}, 3);
        }
        error = tell(h, (uint8_t)(4 + first / PART), data);
    }
    return error;
}

static int release(struct hl *h)
{
    int error = 0;
    for (int i = 0; i < 4 && !error; i++)
        error = tell(h, BACK[i].command, BACK[i].data);
    return error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 10 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0,
};
