/*
 * coolermaster_rgb: Cooler Master's RGB controller (2516:004f), a box with four 12 V outputs for lights without chips of their own. One color for all four.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Reports of 64 bytes without a number, so 0 is in front, and each is answered. What is sent, and nothing else:
 *
 *     41 01, 41 00                                              begin and end
 *     52 28                                                     which effect is shown? The answer has it at byte 4
 *     52 2c                                                     the settings of the effect 0, steady: speed at byte 5, brightness at 9, two colors from 10 on
 *     51 2c 00 00 00 speed 00 ff ff brightness 2 x color ff..   set these
 *     51 28 00 00 effect                                        show this effect
 *     50 55                                                     apply, which also stores
 *
 * Stored: yes, there is no color without 50 55 in the source. Only the settings of "steady" are changed, and at the end they and the effect go back as they
 * were read.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), the code is our own: Controllers/CoolerMasterController/CMRGBController/: CMRGBController.cpp (Nic W (midgetspy), 13 Apr 2021), its header
 * and its RGBController, and CoolerMasterControllerDetect.cpp.
 * Not here: a color for each output, which takes a command (51 30) that the source calls unknown. Not as there: the user's settings come back.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
enum { SETTINGS = 8 };
struct hl_state { uint8_t effect, steady[SETTINGS]; }; /* what was shown before, and speed, brightness and two colors of "steady" */
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 65, NONE = 5 /* the speed of an effect that has none */ };
#define REPORT(...) (const uint8_t[SIZE]){0, __VA_ARGS__}

static int known(uint8_t effect) { return effect <= 4 || effect == 0xE0 || effect == 0xFE; }

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x2516 && f->product == 0x004F && f->interface == 1 && hl_declares(f, 0xFF00, 1) && hl_declared(f, 0x90, 0) == SIZE - 1;
}

static void steady(const uint8_t *s, uint8_t *out)
{
    const uint8_t start[] = {0, 0x51, 0x2C, 0, 0, 0, s[0], 0, 0xFF, 0xFF, s[1]};
    memset(out, 0xFF, SIZE);
    memcpy(out, start, sizeof start);
    memcpy(out + sizeof start, s + 2, SETTINGS - 2);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    static const uint8_t PLAIN[][3] = {{0, 0x41, 1}, {0, 0x41, 0}, {0, 0x52, 0x28}, {0, 0x52, 0x2C}, {0, 0x50, 0x55}};
    uint8_t good[SIZE] = {0};
    (void)h;
    if (way != HL_OUTPUT || size != SIZE)
        return 0;
    for (size_t i = 0; i < sizeof PLAIN / sizeof *PLAIN; i++) {
        memcpy(good, PLAIN[i], sizeof *PLAIN);
        if (!memcmp(r, good, SIZE))
            return 1;
    }
    if (r[2] == 0x28)
        return known(r[5]) && !memcmp(r, REPORT(0x51, 0x28, 0, 0, r[5]), SIZE);
    uint8_t settings[SETTINGS] = {r[6], r[10]};
    memcpy(settings + 2, r + 11, SETTINGS - 2);
    steady(settings, good);
    return !memcmp(r, good, SIZE);
}

/* Send a report and wait for its answer. Only what answers a question must begin like it. */
static int say(struct hl *h, const uint8_t *report, uint8_t in[SIZE])
{
    hl_drop(h);
    int error = hl_send(h, HL_OUTPUT, report, SIZE), got = error ? error : hl_answer(h, report + 1, report[1] == 0x52 ? 2 : 0, in, SIZE);
    return got < 0 ? got : 0;
}

static int start(struct hl *h)
{
    struct hl_state before;
    uint8_t in[SIZE] = {0};
    h->lights = 1;
    int error = say(h, REPORT(0x41, 1), in);
    if (!error)
        error = say(h, REPORT(0x52, 0x28), in);
    h->own.effect = in[4];
    if (error || !known(in[4]))
        return error ? error : -EPROTONOSUPPORT;
    error = say(h, REPORT(0x41, 0), in);
    if (!error)
        error = say(h, REPORT(0x52, 0x2C), in);
    if (error)
        return error;
    h->own.steady[0] = in[5], h->own.steady[1] = in[9];
    memcpy(h->own.steady + 2, in + 10, SETTINGS - 2);
    if (hl_recall(h, &h->own, &before, sizeof before) && !h->own.effect && in[5] == NONE && in[9] == 0xFF && known(before.effect))
        hl_take(h, &before);
    return 0;
}

static int show(struct hl *h, uint8_t effect, const uint8_t *settings)
{
    uint8_t out[SIZE], in[SIZE];
    steady(settings, out);
    const uint8_t *reports[] = {REPORT(0x41, 1), out, REPORT(0x51, 0x28, 0, 0, effect), REPORT(0x50, 0x55), REPORT(0x41, 0)};
    int error = 0;
    for (int i = 0; i < 5 && !error; i++)
        error = say(h, reports[i], in);
    return error;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    (void)old;
    return show(h, 0, (const uint8_t[SETTINGS]){NONE, 0xFF, rgb[0], rgb[1], rgb[2]});
}

static int release(struct hl *h) { return show(h, h->own.effect, h->own.steady); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .asks = 1, .report_gap = 5 * HL_MS, .frame_gap = 200 * HL_MS,
};
