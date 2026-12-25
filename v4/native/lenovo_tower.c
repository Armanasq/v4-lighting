/*
 * lenovo_tower: the lights of two Lenovo Legion T5 towers (17ef:c955): the boards 3787 (30AGB10) and 378B (30IAS10).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Every report is a feature report of 64 bytes with the number cc. What is sent, and nothing else:
 *
 *     cc zone 01 01 04 color                        what a zone shows: one color, speed 1, brightness 4
 *     cc 28 06 .. zone 01 01 04 color at place 33   the same once more in the form of the newer towers
 *     cc 42 00 00                                   the zones don't take turns
 *     cc 2d ff ff                                   show what was sent
 *
 * From OpenRGB a4d6ce27, LenovoMotherboardController.cpp lines 53 to 117, .h lines 20 to 60 and RGBController_LenovoMotherboard.cpp
 * lines 239 to 290, by Morgan Guimard (morg), GPL-2.0-or-later. Adapted. Lenovo has no public document about these messages.
 *
 * Stored: only by cc 5e, which is never sent here. Two owners tried that on these two boards (OpenRGB merge request 3760): after a power cut the light
 * from before was back. All Lenovo boards have the same USB number, and others may store every change, so any other board is refused.
 *
 * What the lights showed before can't be read, so nothing is given back: the last colors stay until the computer was switched off.
 * Left alone: zone 18, which has no color, and on board 378B also zone 10, on which nothing hangs there.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { const uint8_t *zones; }; /* the board's zones, in the order of the lights */
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 64, NUMBER = 0xCC, STEADY = 0x01, SPEED = 0x01, BRIGHT = 0x04, AGAIN = 0x28, TURNS = 0x42, SHOW = 0x2D, PLACE = 33 };
/* Front, rear, top, CPU, front again (378B: bottom), logo */
static const struct board { const char name[6]; uint8_t zones[7]; } BOARDS[] = {
    {"3787\n", {0x10, 0x11, 0x12, 0x13, 0x14, 0x17}},
    {"378B\n", {0x11, 0x12, 0x13, 0x14, 0x17}},
};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x17EF && f->product == 0xC955 && f->interface == 0 && hl_declares(f, 0xFF89, 0xCC) && hl_declared(f, 0xB0, NUMBER) == SIZE - 1;
}

static void write_zone(uint8_t out[2][SIZE], uint8_t zone, const uint8_t *rgb)
{
    const uint8_t what[] = {zone, STEADY, SPEED, BRIGHT, rgb[0], rgb[1], rgb[2]};
    memset(out, 0, 2 * SIZE);
    out[0][0] = out[1][0] = NUMBER;
    memcpy(out[0] + 1, what, sizeof what);
    out[1][1] = AGAIN;
    out[1][2] = 0x06;
    memcpy(out[1] + PLACE, what, sizeof what);
}

static const uint8_t TOGETHER[SIZE] = {NUMBER, TURNS}, NOW[SIZE] = {NUMBER, SHOW, 0xFF, 0xFF};

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    uint8_t good[2][SIZE];
    if (way != HL_FEATURE || size != SIZE || r[0] != NUMBER || !h->own.zones)
        return 0;
    if (!memcmp(r, TOGETHER, SIZE) || !memcmp(r, NOW, SIZE))
        return 1;
    int second = r[1] == AGAIN, at = second ? PLACE : 1;
    if (!r[at] || !strchr((const char *)h->own.zones, r[at]))
        return 0;
    write_zone(good, r[at], r + at + 4);
    return !memcmp(r, good[second], SIZE);
}

static int start(struct hl *h)
{
    char name[16] = "";
    int file = open("/sys/class/dmi/id/board_name", O_RDONLY | O_CLOEXEC);
    ssize_t got = file < 0 ? -1 : read(file, name, sizeof name - 1);
    if (file >= 0)
        close(file);
    for (size_t i = 0; i < sizeof BOARDS / sizeof *BOARDS && got > 0; i++)
        if (!strcmp(name, BOARDS[i].name))
            h->own.zones = BOARDS[i].zones;
    if (!h->own.zones)
        return -EOPNOTSUPP;
    h->lights = (int)strlen((const char *)h->own.zones);
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = 0, some = 0;
    for (int i = 0; i < h->lights && !error; i++) {
        uint8_t out[2][SIZE];
        if (old && !memcmp(rgb + i * 3, old + i * 3, 3))
            continue;
        write_zone(out, h->own.zones[i], rgb + i * 3);
        error = hl_send(h, HL_FEATURE, out[0], SIZE);
        error = error ? error : hl_send(h, HL_FEATURE, out[1], SIZE);
        some = 1;
    }
    if (some && !error)
        error = hl_send(h, HL_FEATURE, TOGETHER, SIZE);
    return some && !error ? hl_send(h, HL_FEATURE, NOW, SIZE) : error;
}

static int release(struct hl *h) { (void)h; return 0; }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0, /* no source says how fast it may go */
};
