/*
 * corsair_lighting_node: the light hubs of Corsair's Lighting Node family (USB 1b1c), for strips and fans of others too.
 * See hid_light.h for the rules that every driver keeps.
 *
 * What is sent, and nothing else. Reports without a number, so 0 is in front of 64 bytes, and each is answered with 16:
 *
 *     02                              asks for the firmware, three numbers
 *     38 channel 02                   the computer sets the colors of this channel
 *     32 channel first count plane    up to 50 lights of one plane: 0 red, 1 green, 2 blue
 *     33 FF                           shows what was sent
 *     38 channel 01                   the hub's own light again
 *
 * The hub goes back to its own light by itself 20 s after the last message (OpenRGB, constructor), so colors are not stored and a whole frame
 * goes out again after 5 s. Its effects are: 34, 35 and 37 change them, and are never sent. Two sources call 33 a "save":
 * OpenLinkHub (cmdSave), and github.com/Legion2/CorsairLightingProtocol, firmware for hubs built at home, where it stores the settings if one has changed. Of
 * what is sent here that can only be the 38, once when the light starts and once when it ends.
 * The Commander Pro (0c10, 1d00) speaks the same language and rules fans. It is not here: the kernel's driver for it takes our answers for its own.
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/CorsairLightingNodeController/CorsairLightingNodeController.cpp lines 163 to 340 and 439 to 545, by
 * Adam Honse (2020), GPL-2.0-or-later. OpenRGB gives two channels to the CORE and the LS100, which have one, does not look whether an answer came, and
 * repeats only 33 FF, so that a hub that lost its power stays dark. Facts only: liquidctl 292dc561, driver/commander_pro.py (GPL-3.0-or-later: the
 * number of channels) and OpenLinkHub, src/devices/lnpro (GPL-3.0-or-later: the same colors).
 * Nobody says how much current an output stands, so each gets what HL_PLUG allows. Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 65, MOST = 204, PART = 50, VERSION = 2, COLORS = 0x32, SHOW = 0x33, STATE = 0x38, OWN = 1, OURS = 2 };
static const struct { uint16_t vendor, product; int outputs; } MODELS[] = {
    {0x1B1C, 0x0C0B, 2}, /* Lighting Node PRO */
    {0x1B1C, 0x0C1A, 1}, /* Lighting Node CORE */
    {0x1B1C, 0x0C1E, 1}, /* LS100 */
    {0x1B1C, 0x0C23, 2}, /* LT100 */
    {0x1B1C, 0x1D04, 2}, /* SPEC OMEGA RGB */
};

static int outputs_of(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (MODELS[i].vendor == f->vendor && MODELS[i].product == f->product)
            return MODELS[i].outputs;
    return 0;
}

static int fits(const struct hl_facts *f)
{
    return outputs_of(f) && f->interface == 0 && hl_declared(f, 0x90, 0) == SIZE - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_OUTPUT || size != SIZE || r[0])
        return 0;
    int used = 0, lights = r[2] < outputs_of(&h->facts) ? h->outputs[r[2]] : 0;
    if (r[1] == VERSION)
        used = 2;
    else if (r[1] == SHOW && r[2] == 0xFF)
        used = 3;
    else if (r[1] == STATE && lights && (r[3] == OWN || r[3] == OURS))
        used = 4;
    else if (r[1] == COLORS && r[3] % PART == 0 && r[3] < lights && r[4] == (lights - r[3] < PART ? lights - r[3] : PART) && r[5] < 3)
        used = 6 + r[4];
    for (int i = used; i < SIZE; i++)
        if (r[i])
            return 0;
    return used;
}

/* Send a report and wait for its answer: `heard` gets the three bytes behind the first. */
static int ask(struct hl *h, const uint8_t out[SIZE], uint8_t *heard)
{
    uint8_t in[SIZE];
    hl_drop(h);
    int got = hl_send(h, HL_OUTPUT, out, SIZE);
    if (!got)
        got = hl_answer(h, in, 0, in, SIZE);
    if (got >= 4 && heard)
        memcpy(heard, in + 1, 3);
    return got < 0 ? got : heard && got < 4 ? -EPROTO : 0;
}
static int tell(struct hl *h, uint8_t what, uint8_t channel, uint8_t value)
{
    return ask(h, (const uint8_t[SIZE]){0, what, channel, value}, NULL);
}

static int start(struct hl *h)
{
    uint8_t version[3];
    int error = hl_told(h, outputs_of(&h->facts), MOST, HL_PLUG);
    if (!error)
        error = ask(h, (const uint8_t[SIZE]){0, VERSION}, version);
    if (!error)
        h->version = version[0] << 16 | version[1] << 8 | version[2];
    return error;
}

static int colors(struct hl *h, int channel, const uint8_t *rgb)
{
    int error = 0, lights = h->outputs[channel];
    for (int k = 0; k < (lights + PART - 1) / PART * 3 && !error; k++) {
        int first = k / 3 * PART, count = lights - first < PART ? lights - first : PART;
        uint8_t out[SIZE] = {0, COLORS, (uint8_t)channel, (uint8_t)first, (uint8_t)count, (uint8_t)(k % 3)};
        for (int i = 0; i < count; i++)
            out[6 + i] = rgb[(first + i) * 3 + k % 3];
        error = ask(h, out, NULL);
    }
    return error;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = 0;
    for (int channel = 0, at = 0; channel < outputs_of(&h->facts) && !error; at += h->outputs[channel++] * 3) {
        if (!h->outputs[channel] || (old && !memcmp(rgb + at, old + at, (size_t)h->outputs[channel] * 3)))
            continue;
        if (!old)
            error = tell(h, STATE, (uint8_t)channel, OURS);
        if (!error)
            error = colors(h, channel, rgb + at);
    }
    return error ? error : tell(h, SHOW, 0xFF, 0);
}

static int release(struct hl *h)
{
    int error = 0;
    for (int channel = 0; channel < outputs_of(&h->facts) && !error; channel++)
        if (h->outputs[channel])
            error = tell(h, STATE, (uint8_t)channel, OWN);
    return error ? error : tell(h, SHOW, 0xFF, 0);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 0, .frame_gap = 50 * HL_MS, .again = 5000 * HL_MS,
};
