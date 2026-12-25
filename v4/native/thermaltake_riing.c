/*
 * thermaltake_riing: the lights of fans on Thermaltake's Riing Plus hub (USB 264a:1fa5 to 1fb5).
 * See hid_light.h for the rules that every driver keeps.
 *
 * The hub also turns the fans, with a message of its own (32 51) that is never sent here, so they keep the speed that they have. On a
 * real 1fa5 the message that wakes the hub, FE 33, changed neither speed nor light (riing-rs, design 0003). Nobody has measured
 * that on the hubs for Riing Quad (2260 to 2270, 232b) and Riing Trio (2135 to 2145) fans, so these are not here.
 *
 * What is sent, and nothing else. Reports without a number, so 0 is in front of 64 bytes, and each is answered:
 *
 *     33 50                 asks for the firmware: 33 50 and its three numbers. 33 FE: the hub was not woken since it got power
 *     FE 33                 wakes it: FE 33 FC. Only sent after 33 FE
 *     32 52 port 18 colors  the lights of one port, 1 to 5, in GRB, at most 20: 32 52 FC
 *
 * Nothing is stored: only 32 53 does that, which is never sent, and without it the hub starts with its old light after a power cycle
 * (riing-rs, design 0003). Until then the last colors stay.
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/ThermaltakeRiingController/ThermaltakeRiingController, lines 47 to 163, Copyright (C) 2020
 * Adam Honse (CalcProgrammer1), GPL-2.0-or-later. The answers are from riing-rs 240076ed (github.com/djffkfl365/riing-rs, design 0002 and 0003,
 * facts only), which measured them, and TTController 724a7392 (github.com/MoshiMoshi0/TTController, facts only).
 * OpenRGB does not look at any answer, so a hub that lost its power for a moment stays dark there; here it is woken again.
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 65, OUTPUTS = 5, MOST = 20, OK = 0xFC, ASLEEP = 0xFE };
static const uint8_t VERSION[SIZE] = {0, 0x33, 0x50}, WAKE[SIZE] = {0, 0xFE, 0x33};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x264A && f->product >= 0x1FA5 && f->product <= 0x1FB5 && f->interface == 0 && hl_declared(f, 0x90, 0) == SIZE - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_OUTPUT || size != SIZE)
        return 0;
    if (!memcmp(r, VERSION, SIZE) || !memcmp(r, WAKE, SIZE))
        return 1;
    if (r[0] || r[1] != 0x32 || r[2] != 0x52 || r[3] < 1 || r[3] > OUTPUTS || r[4] != 0x18 || !h->outputs[r[3] - 1])
        return 0;
    for (int i = 5 + 3 * h->outputs[r[3] - 1]; i < SIZE; i++)
        if (r[i])
            return 0;
    return 1;
}

/* Send one report and read its answer, which starts with the same two bytes; ASLEEP if the hub says that. */
static int ask(struct hl *h, const uint8_t report[SIZE], uint8_t in[SIZE])
{
    hl_drop(h);
    int got = hl_send(h, HL_OUTPUT, report, SIZE);
    for (int i = 0; i < 16 && got >= 0; i++) { /* others may talk to the hub too, and every program hears every answer */
        got = hl_answer(h, report, 0, in, SIZE);
        if (got >= 5 && (!memcmp(in, report + 1, 2) || (in[0] == 0x33 && in[1] == ASLEEP)))
            return in[1] == ASLEEP ? ASLEEP : 0;
    }
    return got < 0 ? got : -EPROTO;
}

/* The same, but a hub that is asleep is woken, once, and asked again. */
static int tell(struct hl *h, const uint8_t report[SIZE], uint8_t in[SIZE])
{
    int got = ask(h, report, in);
    if (got == ASLEEP && !(got = ask(h, WAKE, in)))
        got = in[2] == OK ? ask(h, report, in) : -EIO;
    return got == ASLEEP ? -EIO : got;
}

static int start(struct hl *h)
{
    uint8_t in[SIZE];
    int error = hl_told(h, OUTPUTS, MOST, HL_PLUG);
    if (!error && !(error = tell(h, VERSION, in)))
        h->version = in[2] << 16 | in[3] << 8 | in[4];
    return error;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = 0;
    for (int port = 0, first = 0; port < OUTPUTS && !error; first += h->outputs[port++]) {
        int count = h->outputs[port];
        uint8_t out[SIZE] = {0, 0x32, 0x52, (uint8_t)(port + 1), 0x18}, in[SIZE];
        if (!count || (old && !memcmp(rgb + first * 3, old + first * 3, (size_t)count * 3)))
            continue;
        for (int i = 0; i < count; i++) {
            const uint8_t *color = rgb + (first + i) * 3;
            memcpy(out + 5 + i * 3, (const uint8_t[]){color[1], color[0], color[2]}, 3);
        }
        error = tell(h, out, in);
        if (!error && in[2] != OK)
            error = -EIO;
    }
    return error;
}

/* The light that was there before can't be asked for. */
static int release(struct hl *h)
{
    (void)h;
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 0, .frame_gap = 50 * HL_MS, .again = 0, .asks = 1, /* no source says how fast it may go; each answer is waited for */
};
