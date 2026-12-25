/*
 * skydimo: Skydimo's SK0902, a stand with 7 x 7 lights (USB 1a86:e316).
 * See hid_light.h for the rules that every driver keeps. Skydimo's other lights are serial devices.
 *
 * What is sent, and nothing else. Reports of 64 bytes with their number 01:
 *
 *     01 first 00, 20 lights in GRB, 00, checksum     lights from `first` on: 0, 20 and 40. CRC-8, polynomial 07, over the 63 bytes before it
 *     01 FF FF 31 .. 1E 00 00 00                      the end of a frame
 *
 * Nobody says whether it stores what it shows, or how to give its own light back, so an unchanged picture is never repeated, moving ones
 * are refused by the app, and nothing is sent at the end.
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/SkydimoHIDController (SkydimoHIDController.cpp lines 17 to 200, and the places of the lights from
 * RGBController_SkydimoHID.cpp lines 25 to 34), by Bartholomew Ho, 2026, GPL-2.0-or-later. It is the only source. Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 64, SIDE = 7, COUNT = SIDE * SIDE, PART = 20, HEAD = 3, STEP = 10000 };
static const uint8_t END[SIZE] = {0x01, 0xFF, 0xFF, COUNT, [60] = 0x1E};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x1A86 && f->product == 0xE316 && f->interface == 0 && hl_declares(f, 0xFF00, 0x01) && hl_declared(f, 0x90, 1) == SIZE - 1;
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

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    (void)h;
    if (way != HL_OUTPUT || size != SIZE)
        return 0;
    if (!memcmp(r, END, SIZE))
        return 1;
    if (r[0] != 1 || r[1] % PART || r[1] >= COUNT || r[2] || r[SIZE - 1] != checksum(r, SIZE - 1))
        return 0;
    for (int i = HEAD + 3 * (COUNT - r[1]); i < SIZE - 1; i++)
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
    int error = 0;
    for (int first = 0; first < COUNT && !error; first += PART) {
        uint8_t out[SIZE] = {1, (uint8_t)first};
        for (int i = 0; i < PART && first + i < COUNT; i++) {
            const uint8_t *color = rgb + (first + i) * 3;
            memcpy(out + HEAD + i * 3, (const uint8_t[]){color[1], color[0], color[2]}, 3);
        }
        out[SIZE - 1] = checksum(out, SIZE - 1);
        error = hl_send(h, HL_OUTPUT, out, SIZE);
    }
    return error ? error : hl_send(h, HL_OUTPUT, END, SIZE);
}

/* Up the first column from the bottom left, down the next one, and so on. The source has columns and rows but no lengths: 10 mm is ours. */
static int place(struct hl *h, int light, int32_t place[3])
{
    (void)h;
    int column = light / SIDE, row = column % 2 ? light % SIDE : SIDE - 1 - light % SIDE;
    memcpy(place, (const int32_t[]){column * STEP, row * STEP, 0}, 3 * sizeof *place);
    return 0;
}

static int release(struct hl *h)
{
    (void)h;
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .place = place,
    .report_gap = 0, .frame_gap = 50 * HL_MS, .again = 0,
};
