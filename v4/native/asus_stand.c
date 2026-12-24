/*
 * asus_stand: the mouse mats ASUS ROG Balteus and the headset stands ROG Throne (USB 0b05). See hid_light.h for the rules that
 * every driver keeps. The mats number their report ee, the stands have only one, 0. Behind that all have 64 bytes. What is sent:
 *
 *     C0 81 packet 00, then 15 times 00 red green blue    the colors: 15 lights of a mat, or 18 of a stand in packets 0 and 1
 *     12 03                                               mats only: which effect is on? Answer: ee 12 03, two bytes, then its settings
 *     51 28 00 00 effect speed brightness pattern 00 red green blue      mats only: that effect again
 *
 * What stores in the sources is 50 03 for a mat and 50 55 for a stand. Neither can be sent.
 *
 * Adapted from OpenRGB a4d6ce27, (c) the OpenRGB project, GPL-2.0-or-later, in Controllers/AsusAuraUSBController:
 * "Driver for ASUS Aura mousemat" by Adam Honse (CalcProgrammer1), AsusAuraMousematController/AsusAuraMousematController.cpp
 * lines 69 to 140 with RGBController_AsusAuraMousemat.cpp lines 44 to 190 and 228 to 290 (effects), and "Driver for ASUS Aura
 * headset stand" by Mola19, AsusAuraHeadsetStandController/AsusAuraHeadsetStandController.cpp lines 69 to 157, with the products
 * in the Detect files beside them. Facts only from g-helper ddece35f, by seerge and others, GPL-3.0,
 * app/Peripherals/Mouse/Models/Balteus.cs lines 101 to 135: the effect of a mat. OpenRGB names no interface for the mats; they
 * have only one, as Linux logs show (github.com/linuxhw/Dmesg).
 * Never tried by this project on a real one. ASUS has no public document about these messages.
 */
#include <stdint.h>
struct hl_state { uint8_t before[8]; }; /* effect, speed, brightness, pattern, 0, red, green, blue */
#define HL_STATE
#include "hid_light.h"

enum { REPORT = 65, AT_ONCE = 15, MAT = 0xEE, MAT_LIGHTS = 15, STAND_LIGHTS = 18, RAINBOW = 3 };

static int is_mat(const struct hl_facts *f) { return f->product == 0x1891 || f->product == 0x1890; }

static int fits(const struct hl_facts *f)
{
    if (f->vendor != 0x0B05 || f->interface)
        return 0;
    return is_mat(f) ? hl_declares(f, 0xFF06, 1) : f->product == 0x18D9 || f->product == 0x18C5 || f->product == 0x1994;
}

/* An effect that the mat's answer tells wholly, so that it can be set again, with the speed, brightness and pattern that it may
 * have. Not the rainbow (3) or one of two colors (7, 8, and 1 with pattern 1): there is only one color in the answer. */
static int possible(const uint8_t s[8])
{
    static const uint8_t PATTERNS[] = {0, 2, 0, 0, 3, 2, 1}; /* the last one, or 0 where it must be ff */
    if (s[0] >= sizeof PATTERNS || s[0] == RAINBOW || (s[0] == 1 && s[3] == 1) || s[1] > (s[0] ? 127 : 0) || s[2] > 4 || s[4])
        return 0;
    return PATTERNS[s[0]] ? s[3] <= PATTERNS[s[0]] : s[3] == 0xFF;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    static const uint8_t NONE[REPORT];
    int mat = is_mat(&h->facts), lights = mat ? MAT_LIGHTS : STAND_LIGHTS;
    if (way != HL_OUTPUT || size != REPORT || r[0] != (mat ? MAT : 0) || r[4])
        return 0;
    if (mat && r[1] == 0x12)
        return r[2] == 0x03 && !memcmp(r + 3, NONE, REPORT - 3);
    if (mat && r[1] == 0x51)
        return r[2] == 0x28 && !r[3] && possible(r + 5) && !memcmp(r + 13, NONE, REPORT - 13);
    if (r[1] != 0xC0 || r[2] != 0x81 || r[3] * AT_ONCE >= lights)
        return 0;
    for (int i = 0; i < AT_ONCE; i++)
        if (r[5 + 4 * i] || (r[3] * AT_ONCE + i >= lights && memcmp(r + 5 + 4 * i, NONE, 4)))
            return 0;
    return 1;
}

static int start(struct hl *h)
{
    static const uint8_t EFFECT[REPORT] = {MAT, 0x12, 0x03};
    uint8_t answer[REPORT] = {0};
    int mat = is_mat(&h->facts);
    h->lights = mat ? MAT_LIGHTS : STAND_LIGHTS;
    if (!mat)
        return 0;
    int error = hl_send(h, HL_OUTPUT, EFFECT, sizeof EFFECT), got = error ? error : hl_answer(h, EFFECT, 3, answer, sizeof answer);
    memcpy(h->own.before, answer + 5, sizeof h->own.before);
    return got < 0 ? got : got < 13 ? -EPROTO : 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    (void)old; /* always all lights, as the source does it */
    int error = 0;
    for (int first = 0; first < h->lights && !error; first += AT_ONCE) {
        uint8_t out[REPORT] = {is_mat(&h->facts) ? MAT : 0, 0xC0, 0x81, (uint8_t)(first / AT_ONCE)};
        for (int i = 0; i < AT_ONCE && first + i < h->lights; i++)
            memcpy(out + 6 + 4 * i, rgb + 3 * (first + i), 3);
        error = hl_send(h, HL_OUTPUT, out, sizeof out);
    }
    return error;
}

/* The effect of a mat. No source reads that of a stand; there, and for the rainbow, soft white stays until it is unplugged. */
static int release(struct hl *h)
{
    uint8_t out[REPORT] = {MAT, 0x51, 0x28}, rest[STAND_LIGHTS * 3];
    if (is_mat(&h->facts) && possible(h->own.before)) {
        memcpy(out + 5, h->own.before, sizeof h->own.before);
        return hl_send(h, HL_OUTPUT, out, sizeof out);
    }
    memset(rest, 32, sizeof rest);
    return frame(h, rest, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* The source gives no limit. At most 25 frames a second. */
    .report_gap = 2 * HL_MS, .frame_gap = 40 * HL_MS, .again = 1000 * HL_MS,
};
