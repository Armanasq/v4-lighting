/*
 * coolermaster_a1: Cooler Master's LED Controller A1 (USB 2516:0173, 01c9) and A1 Mini (01cb), hubs for 5 V lights of fans and strips.
 * See hid_light.h for the rules that every driver keeps. It rules no fan's speed, but its reset (B1) knows a kind "fan", and is never sent.
 *
 * What is sent, and nothing else. Reports without a number, so 0 is in front of 64 bytes. A port, and a device on it, is one bit:
 *
 *     80 0B 01 port                          which generation hangs on it? 80 0B 03 port, 0 for Gen 2, 1 for Gen 1. Asked when it opens
 *     80 07 01 port                          of a Gen 2 port: 80 07 03 port, how many devices, and for each its bit and its lights
 *     80 01 02 01                            live colors on: 80 01 03 01
 *     00 09 port device 3C and 59 bytes, 01 09 and 62, 82 09 and 59    always 60 lights of one device, in RGB
 *     80 01 02 00                            live colors off, the hub's own light again
 *
 * The way into the live mode is OpenRGB's: on, twice black for all devices, on, five times black, and 104 ms after the second "on" the colors. They are
 * live: B0 is what saves, and is never sent. The source repeats them every 40 ms, 2 ms between two reports, so this does it too.
 * A Gen 1 port can't say how many lights it has, so the user does. One that says nothing, or something unknown, stays dark.
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/CoolerMasterController/CMARGBGen2A1Controller/CMARGBGen2A1Controller.cpp lines 155 to 290, 482 to 790 and
 * 1339 to 1450, by Morgan Guimard (2022), Fabian R (2023) and Daniel Clark (2026), GPL-2.0-or-later. It is the only source of the messages.
 * Power: the maker gives 2.0 A for one port and 4.5 A for three, at 5 V (coolermaster.com, led-controller-a1, read on 25 December 2026); 80% of it is used.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
#include <time.h>
struct target { uint8_t port, device, lights; };
struct hl_state { struct target targets[15]; int count, live; };
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 65, MOST = 60, DEVICES = 5, PORT_MA = 1600, ALL_MA = 3600, PAGE = 0x80, ASK = 1, TELL = 2, SAID = 3 };
enum { LIVE = 0x01, FOUND = 0x07, COLORS = 0x09, GENERATION = 0x0B, EVERY = 0xFF };
static const struct { uint16_t vendor, product; int ports; } MODELS[] = {{0x2516, 0x0173, 3}, {0x2516, 0x01C9, 3}, {0x2516, 0x01CB, 1}};
static const struct { uint8_t begin, first, bytes; } PARTS[] = {{0x00, 6, 59}, {0x01, 3, 62}, {0x82, 3, 59}};

static int ports_of(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (MODELS[i].vendor == f->vendor && MODELS[i].product == f->product)
            return MODELS[i].ports;
    return 0;
}

static int fits(const struct hl_facts *f)
{
    return ports_of(f) && f->interface == 1 && hl_declares(f, 0xFF01, 0x01) && hl_declared(f, 0x90, 0) == SIZE - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_OUTPUT || size != SIZE || r[0])
        return 0;
    int used = 0;
    if (r[1] == PAGE && r[2] == LIVE && r[3] == TELL && r[4] < 2)
        used = 5;
    for (int port = 0; r[1] == PAGE && (r[2] == GENERATION || r[2] == FOUND) && r[3] == ASK && port < ports_of(&h->facts); port++)
        if (r[4] == 1 << port)
            used = 5;
    if (r[2] == COLORS && (r[1] == PARTS[1].begin || r[1] == PARTS[2].begin))
        used = 3 + PARTS[r[1] == PARTS[1].begin ? 1 : 2].bytes;
    if (r[2] == COLORS && r[1] == PARTS[0].begin && r[5] == MOST) {
        int known = r[3] == EVERY && r[4] == EVERY;
        for (int i = 0; i < h->own.count; i++)
            known |= h->own.targets[i].port == r[3] && h->own.targets[i].device == r[4];
        used = known ? SIZE : 0;
    }
    for (int i = used; i < SIZE; i++)
        if (r[i])
            return 0;
    return used;
}

/* The hub must say it back: that what was asked or told is what it understood. */
static int tell(struct hl *h, uint8_t what, uint8_t how, uint8_t value, uint8_t in[SIZE])
{
    hl_drop(h);
    int got = hl_send(h, HL_OUTPUT, (const uint8_t[SIZE]){0, PAGE, what, how, value}, SIZE);
    if (!got)
        got = hl_answer(h, (const uint8_t[]){PAGE, what, SAID, value}, 4, in, SIZE);
    return got < 0 ? got : got == SIZE - 1 ? 0 : -EPROTO;
}

static void add(struct hl *h, int port, int device, int lights)
{
    lights = lights < MOST ? lights : MOST;
    if (!lights)
        return;
    h->own.targets[h->own.count++] = (struct target){(uint8_t)(1 << port), (uint8_t)device, (uint8_t)lights};
    h->lights += lights;
}

static int start(struct hl *h)
{
    int answered = 0, untold = 0, error = 0, last = -ENODEV;
    for (int i = 0; i < HL_OUTPUTS; i++)
        if (h->outputs[i] < 0 || h->outputs[i] > (i < ports_of(&h->facts) ? MOST : 0))
            return -E2BIG;
    for (int port = 0; port < ports_of(&h->facts) && !error; port++) {
        uint8_t in[SIZE];
        int first = h->lights, silent = tell(h, GENERATION, ASK, (uint8_t)(1 << port), in);
        if (silent && silent != -ETIMEDOUT)
            return silent;
        if (silent || in[4] > 1) { /* nothing that a source knows */
            last = silent ? silent : last;
            continue;
        }
        answered = 1;
        if (in[4]) {
            add(h, port, 0, h->outputs[port]);
            untold |= !h->outputs[port];
        } else {
            error = tell(h, FOUND, ASK, (uint8_t)(1 << port), in);
            for (int i = 0; i < DEVICES && !error && i < in[4]; i++)
                if (in[5 + i * 2])
                    add(h, port, in[5 + i * 2], in[6 + i * 2]);
            error = error == -ETIMEDOUT ? 0 : error; /* an empty port may say nothing */
        }
        if (!error)
            error = hl_feed(h, first, h->lights - first, PORT_MA);
    }
    if (!error)
        error = hl_feed(h, 0, h->lights, ALL_MA);
    return error ? error : h->lights ? 0 : untold ? -ENODATA : answered ? -ENODEV : last;
}

static int show(struct hl *h, uint8_t port, uint8_t device, const uint8_t *colors, size_t length)
{
    uint8_t all[MOST * 3] = {0};
    int error = 0;
    if (colors)
        memcpy(all, colors, length);
    for (int part = 0, at = 0; part < 3 && !error; at += PARTS[part++].bytes) {
        uint8_t out[SIZE] = {0, PARTS[part].begin, COLORS};
        if (!part)
            memcpy(out + 3, (const uint8_t[]){port, device, MOST}, 3);
        memcpy(out + PARTS[part].first, all + at, PARTS[part].bytes);
        error = hl_send(h, HL_OUTPUT, out, SIZE);
    }
    return error;
}

static int go_live(struct hl *h)
{
    static const int BLACK[] = {2, 5};
    struct timespec told;
    int error = 0;
    for (int i = 0; i < 2 && !error; i++) {
        uint8_t in[SIZE];
        clock_gettime(CLOCK_MONOTONIC, &told);
        error = tell(h, LIVE, TELL, 1, in);
        for (int k = 0; k < BLACK[i] && !error; k++)
            error = show(h, EVERY, EVERY, NULL, 0);
    }
    if (!error)
        hl_keep(&told, 104 * HL_MS);
    return error;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    (void)old;
    int error = h->own.live ? 0 : go_live(h);
    for (int i = 0; i < h->own.count && !error; rgb += h->own.targets[i++].lights * 3)
        error = show(h, h->own.targets[i].port, h->own.targets[i].device, rgb, h->own.targets[i].lights * (size_t)3);
    h->own.live = !error;
    return error;
}

static int release(struct hl *h)
{
    int error = -ETIMEDOUT;
    h->own.live = 0;
    for (int i = 0; i < 2 && error == -ETIMEDOUT; i++) {
        uint8_t in[SIZE];
        hl_keep(&h->last_report, 10 * HL_MS);
        error = tell(h, LIVE, TELL, 0, in);
    }
    return error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 2 * HL_MS, .frame_gap = 40 * HL_MS, .again = 40 * HL_MS,
};
