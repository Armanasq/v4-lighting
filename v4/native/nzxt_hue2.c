/*
 * nzxt_hue2: strips, fans and other lights on NZXT's HUE 2, Smart Device V2 and RGB & Fan Controller (USB 1e71).
 * See hid_light.h for the rules that every driver keeps.
 *
 * The same devices drive fans. No message for fans is here: they start with 60 and 62. All reports are output reports of
 * 64 bytes, and a channel is one bit. What is sent, and nothing else:
 *
 *     10 01                                   ask for the firmware: 11 01, and its three numbers at 17
 *     20 03                                   ask what hangs on it: 21 03, and from 15 on 6 accessories for each channel
 *     22 10 channel 00 colors                 the first 20 lights, in GRB. 22 11: the next 20. There are never more
 *     22 a0 channel 00 01 00 00 28 00 00 80 00 32 00 00 01    show them
 *     28 03 channel 28 02 02 01 00 00         the device's own rainbow
 *
 * From OpenRGB a4d6ce27 (GPL-2.0-or-later), NZXTHue2Controller.cpp lines 170 to 342, 462 to 638 and 903 to 930, and
 * NZXTHue2Devices.cpp. liquidctl 292dc561, smart_device.py, lights the same products and sends the same colors; in 22 a0 and 28 03
 * a byte or two differ from OpenRGB, which is followed here. Products on which the two disagree (2011, 2019, 201f) or that only
 * one of them lights this way (2012, 2021, 2022, 201b, 2005, 200b) are not here.
 * Nothing is stored: it lasts until the device has no power at all (liquidctl, docs/nzxt-hue2-guide.md line 8).
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { uint8_t lights[6]; }; /* on each channel */
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 64, CHANNELS = 6, PACKET = 20, MOST = 40 };

/* How many channels a product has, 0 for one that is not known. */
static int channels(const struct hl_facts *f)
{
    if (f->vendor != 0x1E71)
        return 0;
    switch (f->product) {
    case 0x2001: return 4;
    case 0x2020: return 6;
    case 0x2002: case 0x2006: case 0x2009: case 0x200D: case 0x200E: case 0x200F: case 0x2010: return 2;
    }
    return 0;
}

static int fits(const struct hl_facts *f) { return channels(f) && f->interface == 0 && hl_declares(f, 0xFF00, 0x01); }

static const uint8_t VERSION[SIZE] = {0x10, 0x01}, ACCESSORIES[SIZE] = {0x20, 0x03};
static const uint8_t SHOW[SIZE] = {0x22, 0xA0, 0, 0, 0x01, 0, 0, 0x28, 0, 0, 0x80, 0, 0x32, 0, 0, 0x01};
static const uint8_t RAINBOW[SIZE] = {0x28, 0x03, 0, 0x28, 0x02, 0x02, 0x01};

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_OUTPUT || size != SIZE)
        return 0;
    if (!memcmp(r, VERSION, SIZE) || !memcmp(r, ACCESSORIES, SIZE))
        return 1;
    if (!r[2] || r[2] & (r[2] - 1) || r[2] >> channels(&h->facts)) /* one channel that it has */
        return 0;
    return (r[0] == 0x22 && (r[1] == 0x10 || r[1] == 0x11) && !r[3]) || (!memcmp(r, SHOW, 2) && !memcmp(r + 3, SHOW + 3, SIZE - 3)) ||
           (!memcmp(r, RAINBOW, 2) && !memcmp(r + 3, RAINBOW + 3, SIZE - 3));
}

static int ask(struct hl *h, const uint8_t question[SIZE], uint8_t in[SIZE])
{
    int got = hl_send(h, HL_OUTPUT, question, SIZE);
    if (!got)
        got = hl_answer(h, (const uint8_t[]){question[0] + 1, question[1]}, 2, in, SIZE);
    if (got == -ETIMEDOUT) /* it can take long: OpenRGB waits up to a second */
        got = hl_answer(h, (const uint8_t[]){question[0] + 1, question[1]}, 2, in, SIZE);
    return got < 0 ? got : got == SIZE ? 0 : -EPROTO;
}

static int start(struct hl *h)
{
    /* Lights of each accessory by its number, as OpenRGB knows them. The others are 0 there too, and stay dark. */
    static const uint8_t LIGHTS_OF[256] = {
        [0x01] = 10, [0x02] = 8, [0x04] = 10, [0x05] = 8, [0x06] = 6, [0x08] = 14, [0x09] = 15, [0x0A] = 10, [0x0B] = 8, [0x0C] = 8,
        [0x10] = 8, [0x11] = 1, [0x13] = 18, [0x14] = 18, [0x15] = 20, [0x16] = 20, [0x17] = 8, [0x18] = 8, [0x19] = 8, [0x1C] = 16,
        [0x1D] = 24, [0x1E] = 24, [0x1F] = 24, [0x2A] = 24};
    uint8_t version[SIZE], found[SIZE];
    int error = ask(h, VERSION, version);
    if (!error)
        error = ask(h, ACCESSORIES, found);
    if (error)
        return error;
    h->version = version[17] << 8 | version[18];
    for (int channel = 0; channel < channels(&h->facts); channel++) {
        int count = 0;
        for (int i = 0; i < 6; i++)
            count += LIGHTS_OF[found[15 + channel * 6 + i]];
        h->own.lights[channel] = (uint8_t)(count < MOST ? count : MOST);
        h->lights += h->own.lights[channel];
    }
    return h->lights ? 0 : -ENODEV; /* nothing hangs on it */
}

static int send(struct hl *h, const uint8_t report[SIZE], int channel)
{
    uint8_t out[SIZE];
    memcpy(out, report, SIZE);
    out[2] = (uint8_t)(1 << channel);
    return hl_send(h, HL_OUTPUT, out, SIZE);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = 0;
    for (int channel = 0, first = 0, count; channel < CHANNELS && !error; channel++, first += count) {
        count = h->own.lights[channel];
        if (!count || (old && !memcmp(rgb + first * 3, old + first * 3, (size_t)count * 3)))
            continue;
        for (int at = 0; at < count && !error; at += PACKET) {
            uint8_t out[SIZE] = {0x22, (uint8_t)(0x10 | at / PACKET)};
            for (int i = 0; i < PACKET && at + i < count; i++) {
                const uint8_t *color = rgb + (first + at + i) * 3;
                memcpy(out + 4 + i * 3, (const uint8_t[]){color[1], color[0], color[2]}, 3);
            }
            error = send(h, out, channel);
        }
        if (!error)
            error = send(h, SHOW, channel);
    }
    return error;
}

/* The effect that was there before can't be asked for. */
static int release(struct hl *h)
{
    int error = 0;
    for (int channel = 0; channel < CHANNELS && !error; channel++)
        if (h->own.lights[channel])
            error = send(h, RAINBOW, channel);
    return error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* No source says how fast it may go. Six full channels are 18 reports, so this is at most 20 frames a second. */
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0,
};
