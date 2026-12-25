/*
 * nzxt_hue2: strips, fans and other lights on NZXT's HUE 2, Smart Device V2, RGB & Fan Controller, RGB Controller and Kraken X3 (USB 1e71).
 * See hid_light.h for the rules that every driver keeps.
 *
 * The same devices drive fans, and the Kraken a processor's pump. No message for them is here: they start with 60, 62, 70 and 72. All reports are output reports of
 * 64 bytes, and a channel is one bit. What is sent, and nothing else:
 *
 *     10 01                                   ask for the firmware: 11 01, and its three numbers at 17
 *     20 03                                   ask what hangs on it: 21 03, and from 15 on 6 accessories for each channel
 *     22 10 channel 00 colors                 the first 20 lights, in GRB. 22 11: the next 20. There are never more
 *     22 a0 channel 00 01 00 00 28 00 00 80 00 32 00 00 01    show them
 *     28 03 channel 28 02 02 01 00 00         the device's own rainbow
 *     2A 04 channel channel 02 FA .. 08 03    the same on the products with 3 channels: Kraken X53, X63, X73 (2007, 2014), RGB Controller (2012, 2021)
 *
 * From OpenRGB a4d6ce27 (GPL-2.0-or-later), NZXTHue2Controller.cpp lines 170 to 342, 462 to 638 and 903 to 930, and
 * NZXTHue2Devices.cpp. liquidctl 292dc561, smart_device.py, lights the same products and sends the same colors; in 22 a0 and 28 03
 * a byte or two differ from OpenRGB, which is followed here. Products on which the two disagree (2011, 2019, 201f) or that only
 * one of them lights this way (2022, 201b, 2005, 200b) are not here.
 * For the products with 3 channels: NZXTHue2Controller.cpp, SendEffect2023(), and liquidctl, kraken3.py and Nzxt2023RgbController in smart_device.py, which
 * have the same 2A 04 (OpenRGB sends the older 28 03 to 2012 and 2021). A Kraken goes on with its pump curve, by its own water sensor (Linux,
 * Documentation/hwmon/nzxt-kraken3.rst).
 * Nothing is stored: it lasts until the device has no power at all (liquidctl, docs/nzxt-hue2-guide.md and kraken-x3-z3-guide.md, line 8 of both).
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
    case 0x2007: case 0x2014: case 0x2012: case 0x2021: return 3;
    case 0x2002: case 0x2006: case 0x2009: case 0x200D: case 0x200E: case 0x200F: case 0x2010: return 2;
    }
    return 0;
}

static int fits(const struct hl_facts *f) { return channels(f) && f->interface == 0 && hl_declares(f, 0xFF00, 0x01); }

static const uint8_t VERSION[SIZE] = {0x10, 0x01}, ACCESSORIES[SIZE] = {0x20, 0x03};
static const uint8_t SHOW[SIZE] = {0x22, 0xA0, 0, 0, 0x01, 0, 0, 0x28, 0, 0, 0x80, 0, 0x32, 0, 0, 0x01};
static const uint8_t RAINBOW[SIZE] = {0x28, 0x03, 0, 0x28, 0x02, 0x02, 0x01};
static const uint8_t RAINBOW_2023[SIZE] = {0x2A, 0x04, 0, 0, 0x02, 0xFA, [0x3A] = 0x08, 0x03}; /* the channel is at 2 and at 3 */

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_OUTPUT || size != SIZE)
        return 0;
    if (!memcmp(r, VERSION, SIZE) || !memcmp(r, ACCESSORIES, SIZE))
        return 1;
    int count = channels(&h->facts), channel = 0;
    while (channel < count && r[2] != 1 << channel)
        channel++;
    if (channel == count || !h->own.lights[channel]) /* one channel that it has, with lights */
        return 0;
    const uint8_t *rainbow = count == 3 ? RAINBOW_2023 : RAINBOW;
    return (r[0] == 0x22 && (r[1] == 0x10 || r[1] == 0x11) && !r[3]) || (!memcmp(r, SHOW, 2) && !memcmp(r + 3, SHOW + 3, SIZE - 3)) ||
           (!memcmp(r, rainbow, 2) && r[3] == (count == 3 ? r[2] : rainbow[3]) && !memcmp(r + 4, rainbow + 4, SIZE - 4));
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
    if (report == RAINBOW_2023)
        out[3] = out[2];
    /* "The device can get confused when hammered with HID reports" (liquidctl, kraken3.py line 364, about 40 in a row). No source says which
     * pause is enough; with this one three full channels still fit into a frame. */
    if (channels(&h->facts) == 3)
        hl_keep(&h->last_report, 5 * HL_MS);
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
            error = send(h, channels(&h->facts) == 3 ? RAINBOW_2023 : RAINBOW, channel);
    return error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* No source says how fast it may go. Six full channels are 18 reports, so this is at most 20 frames a second. */
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0,
};
