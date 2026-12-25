/*
 * alienware_elc: the lights of Alienware and Dell G computers with an AW-ELC controller (USB 187c:0550 and 0551).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Every message is a feature report of 34 bytes: number 0, 03, the command, zeros. What is sent, and nothing else:
 *
 *     20 02                          ask which computer this is and how many zones it has
 *     20 00                          ask for the version
 *     21 00 01 FF FF 00 00           begin a new animation in slot FFFF, "Non-saved animation slot" in OpenRGB
 *     23 01 00 count zones           the next action is for these zones
 *     24 00 07 D0 00 FA R G B        the action: one still color (2000 ms, tempo 250)
 *     21 00 03 FF FF 00 00           finish the animation and play it. Not 00 02, which finishes and saves it
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/AlienwareController/AlienwareController.cpp lines 26 to 200, 354 to 530 and 789 to 914,
 * and AlienwareController.h lines 22 to 100 (Gabriel Marcano, 2021, GPL-2.0-or-later): messages, waits, answers and the tables of the
 * computers. It sends one action for each zone. That zones of one color can share one is from awelc-ctl 68171cbd (GPL-3.0-or-later,
 * names no author; facts only), src/awelc/protocol.py lines 200 to 253. Its docs/protocol.md measured on a Dell G5 5590 that playing
 * FFFF left the number of stored animations as it was. No source says how to give the lights back.
 *
 * A program that ends in the middle of a frame leaves an animation that was begun and not finished. No source says what the controller does with
 * it. OpenRGB begins the next one in the same slot, also after an error in the middle (lines 800 to 905), and so does this driver. awelc-ctl
 * erases the slot first (21 00 04 FF FF), which is not sent here: with another number the same command erases stored animations.
 *
 * The same controller takes commands that save, erase its memory, dim, or change what the power button shows (21 with other numbers,
 * 22, 25 to 28, FF). allowed() refuses them all. Issue 6 of alienfx-leds tells of a controller that stopped obeying until the computer
 * was without power. Its author blames messages without a gap but can't prove it, so the waits in rest() must stay.
 * Others locked up too, one also with the maker's own software and nobody knows why (alienfx-tools issue 608, candeo issue 192). So the app
 * sends this family one still color, and a change every five minutes at most ("still" in its product family).
 * Never tried by this project on a real one. Where each zone sits differs between computers and is not known here.
 */
#include <stdint.h>
#include <time.h>
struct hl_state { int platform, played; struct timespec sent; }; /* sent: the last command, even one that failed */
#define HL_STATE
#include "hid_light.h"

enum { REPORT = 34, MOST_ZONES = 25 }; /* as many zones as fit in one message */
static const uint8_t WHICH[] = {0x20, 2}, VERSION[] = {0x20, 0}, NEW[] = {0x21, 0, 1, 0xFF, 0xFF}, PLAY[] = {0x21, 0, 3, 0xFF, 0xFF},
                     STILL[] = {0x24, 0, 0x07, 0xD0, 0, 0xFA};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x187C && (f->product == 0x0550 || f->product == 0x0551) && f->interface == 0 && hl_declares(f, 0xFF00, 1) &&
           hl_declared(f, 0x90, 0) == REPORT - 1;
}

/* The controller's number for a light. */
static uint8_t zone(const struct hl *h, int light)
{
    switch (h->own.platform) {
    case 0x0104: return (uint8_t)(light + (light > 2)); /* Alienware 15 R4: there is no 3 */
    case 0x0E07: case 0x0E0A: return (uint8_t)(0x10 + light); /* Dell G15 5520 and 5530 */
    }
    return (uint8_t)light;
}

/* These have another number of zones than they say. */
static int zones(int platform, int said)
{
    switch (platform) {
    case 0x0104: return 12;
    case 0x0A01: return 16; /* Dell G7 15 7500 */
    case 0x0C01: case 0x0E03: case 0x0E07: case 0x0E0A: return 4; /* Dell G5 SE 5505, G15 5511, 5520, 5530 */
    }
    return said;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    static const uint8_t NONE[REPORT];
    size_t end = 0;
    if (size != REPORT || r[0] || way == HL_OUTPUT)
        return 0;
    if (way == HL_ASK)
        return !memcmp(r, NONE, REPORT);
    if (r[1] != 3)
        return 0;
    r += 2;
    if (!memcmp(r, WHICH, 2) || !memcmp(r, VERSION, 2)) {
        end = 2;
    } else if (!memcmp(r, NEW, sizeof NEW) || !memcmp(r, PLAY, sizeof PLAY)) {
        end = sizeof NEW;
    } else if (!memcmp(r, STILL, sizeof STILL)) {
        end = sizeof STILL + 3;
    } else if (r[0] == 0x23 && r[1] == 1 && !r[2] && r[3] && r[3] <= h->lights && r[3] <= MOST_ZONES) {
        size_t last = 4u + r[3];
        end = 4;
        for (int light = 0; light < h->lights && end < last; light++) /* its own zones, each once and in their order */
            end += r[end] == zone(h, light);
        if (end < last)
            return 0;
    }
    return end && !memcmp(r + end, NONE, REPORT - 2 - end);
}

/* 70 ms after a command: OpenRGB waits 60, but alienfx-leds a34fa1f1 (Zeecka, GPL-3.0; facts only) measured that one takes 64,
 * src/alienfix/protocol.py line 120. 1 s after an animation was played: OpenRGB means to wait it too, but looks for it at the wrong
 * byte (line 88), so it does not. Ends at once if the device is gone. */
static int rest(struct hl *h)
{
    struct pollfd device = {.fd = h->fd};
    for (int64_t left; (left = (h->own.played ? 1000 : 70) * HL_MS - hl_since(&h->own.sent)) > 0;)
        if (poll(&device, 1, (int)(left / HL_MS) + 1) > 0)
            return -ENODEV;
    return 0;
}

/* Send a command and read what the controller says to it, after PLAY only when it has been left alone. */
static int command(struct hl *h, const uint8_t *message, size_t size, uint8_t in[REPORT])
{
    uint8_t out[REPORT] = {0, 3};
    int error = rest(h);
    if (error)
        return error;
    memcpy(out + 2, message, size);
    memset(in, 0, REPORT);
    error = hl_send(h, HL_FEATURE, out, sizeof out);
    clock_gettime(CLOCK_MONOTONIC, &h->own.sent);
    h->own.played = message == PLAY;
    if (error || (error = rest(h)))
        return error;
    h->own.played = 0; /* its second is over */
    error = hl_ask(h, in, REPORT);
    if (error < 0)
        return error;
    /* zeros: it has crashed. The same bytes again: it refused the zones or the action. PLAY fails with another byte
     * (OpenRGB, line 402) */
    return in[1] != 3 || (message == PLAY && in[5]) || ((message[0] == 0x23 || message[0] == 0x24) && !memcmp(in, out, REPORT)) ? -EIO : 0;
}

static int start(struct hl *h)
{
    uint8_t in[REPORT];
    int error = command(h, WHICH, sizeof WHICH, in);
    if (error)
        return error;
    if (memcmp(in + 2, WHICH, sizeof WHICH))
        return -EPROTO;
    h->own.platform = in[4] << 8 | in[5];
    h->lights = zones(h->own.platform, in[6]);
    if (h->lights < 1 || h->lights > MOST_ZONES) /* OpenRGB speaks of desktops with about 100: a frame could take 12 s */
        return -EOPNOTSUPP;
    error = command(h, VERSION, sizeof VERSION, in);
    h->version = in[4] << 8 | in[5];
    return error ? error : memcmp(in + 2, VERSION, sizeof VERSION) ? -EPROTO : 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t in[REPORT], done[MOST_ZONES] = {0};
    int error = command(h, NEW, sizeof NEW, in);
    (void)old; /* every animation names all zones */
    for (int first = 0; first < h->lights && !error; first++) {
        uint8_t select[4 + MOST_ZONES] = {0x23, 1}, action[sizeof STILL + 3];
        if (done[first])
            continue;
        for (int i = first; i < h->lights; i++)
            if (!memcmp(rgb + i * 3, rgb + first * 3, 3)) {
                select[4 + select[3]++] = zone(h, i);
                done[i] = 1;
            }
        memcpy(action, STILL, sizeof STILL);
        memcpy(action + sizeof STILL, rgb + first * 3, 3);
        error = command(h, select, 4u + select[3], in);
        if (!error)
            error = command(h, action, sizeof action, in);
    }
    return error ? error : command(h, PLAY, sizeof PLAY, in);
}

/* What was there before can't be read back, so soft white stays until the computer changes it. */
static int release(struct hl *h)
{
    uint8_t soft[MOST_ZONES * 3];
    memset(soft, 32, sizeof soft);
    return frame(h, soft, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, /* no gaps here: rest() keeps them */
};
