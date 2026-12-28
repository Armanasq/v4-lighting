/*
 * roccat_sense: the two lights of the Roccat Sense Aimo mousepads (1e7d:343a and 343b). See hid_light.h for the rules that every driver keeps.
 *
 * What is sent, and nothing else, all as feature reports:
 *
 *     read 02, 19 bytes      the settings: profile, twice (effect, speed, brightness, 00, color, ff), a byte for the maker's own program
 *     02 profile, 2 x (0b 00 00 00 color ff), the last byte as it was: show what 03 brings. Once, before the first frame; and 02 as it was read at the end
 *     03, 2 x (color ff)     the colors
 *
 * Stored: the settings are, says OpenRGB, so twice for each time that the light is used. It marks the live colors (03) as not saved, but nobody has shown it.
 *
 * Facts from two projects, the code is our own. OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/RoccatController/RoccatSenseAimoController/: RoccatSenseAimoController.cpp
 * and its header (Mola19, 9 Aug 2023), its RGBController, RoccatControllerDetect.cpp. eruption 00edb6b9 (GPL-3.0-or-later), hwdevices/roccat_aimo_pad.rs: the same colors, and
 * the same form of the settings, with the effect 09. The 06, 04 and 01 that it sends too are in no other source and not here.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
enum { SIZE = 19 };
struct hl_state { uint8_t settings[SIZE]; }; /* as they were before */
#define HL_STATE
#include "hid_light.h"

enum { SETTINGS = 2, LIVE = 3, LIVE_SIZE = 9, COMPUTER = 0x0B };

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x1E7D && (f->product == 0x343A || f->product == 0x343B) && f->interface == 0 && hl_declares(f, 0xFF01, 1) &&
           hl_declared(f, 0xB0, SETTINGS) == SIZE - 1 && hl_declared(f, 0xB0, LIVE) == LIVE_SIZE - 1;
}

static void take(const struct hl *h, const uint8_t *rgb, uint8_t *out)
{
    memcpy(out, (const uint8_t[SIZE]){SETTINGS, h->own.settings[1], COMPUTER, 0, 0, 0, rgb[0], rgb[1], rgb[2], 0xFF, COMPUTER, 0, 0, 0, rgb[3], rgb[4], rgb[5], 0xFF,
                                      h->own.settings[SIZE - 1]}, SIZE);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    uint8_t ours[SIZE];
    if (way == HL_ASK)
        return size == SIZE && r[0] == SETTINGS && !memcmp(r + 1, (const uint8_t[SIZE]){0}, SIZE - 1);
    if (way != HL_FEATURE)
        return 0;
    if (size == LIVE_SIZE)
        return r[0] == LIVE && r[4] == 0xFF && r[8] == 0xFF;
    if (size != SIZE || !h->own.settings[0])
        return 0;
    take(h, (const uint8_t[]){r[6], r[7], r[8], r[14], r[15], r[16]}, ours);
    return !memcmp(r, ours, SIZE) || !memcmp(r, h->own.settings, SIZE);
}

static int known(const uint8_t *s)
{
    static const uint8_t EFFECTS[] = {1, 3, 4, 9, 10, COMPUTER};
    return s[0] == SETTINGS && memchr(EFFECTS, s[2], sizeof EFFECTS) && memchr(EFFECTS, s[10], sizeof EFFECTS);
}

static int start(struct hl *h)
{
    struct hl_state before;
    uint8_t in[SIZE] = {SETTINGS};
    int got = hl_ask(h, in, SIZE);
    h->lights = 2;
    if (got < 0)
        return got;
    if (got != SIZE || !known(in))
        return -EPROTONOSUPPORT;
    memcpy(h->own.settings, in, SIZE);
    if (hl_recall(h, &h->own, &before, sizeof before) && in[2] == COMPUTER && in[10] == COMPUTER && known(before.settings))
        hl_take(h, &before);
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t settings[SIZE];
    take(h, rgb, settings);
    int error = old ? 0 : hl_send(h, HL_FEATURE, settings, SIZE);
    return error ? error : hl_send(h, HL_FEATURE, (const uint8_t[]){LIVE, rgb[0], rgb[1], rgb[2], 0xFF, rgb[3], rgb[4], rgb[5], 0xFF}, LIVE_SIZE);
}

static int release(struct hl *h) { return hl_send(h, HL_FEATURE, h->own.settings, SIZE); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .asks = 1,
    .report_gap = 25 * HL_MS, .frame_gap = 50 * HL_MS, /* eruption waits 25 ms after a report with settings */
};
