/*
 * via: one color for all of a keyboard with QMK firmware and VIA, of any maker. Recognized by the usage of qmk.h alone; whether it has lights it
 * says itself. For those that neither vialrgb.c nor keychron.c can drive. See hid_light.h for the rules.
 *
 *     01                                version of VIA's messages; 07 and 08 mean this since 000B
 *     08 channel what                   read. Channel 3 is a light for each key (rgb matrix), 2 a strip (rgblight). FF comes back without it
 *     07 channel what value(s)          set. 1: brightness, 2: effect, of which 1 is a still color, 4: hue and saturation
 *
 * qmk_firmware 8994cbeb, quantum/via.c lines 295 to 420 and 570 to 745: all of 07 uses the _noeeprom functions; 09 would save.
 *
 * Makers change this file, though. Of 18 forks for Epomaker keyboards that were read, two store with every 07: 36b0:3081 (Epomaker/hack70 6f245c8a)
 * and 36b0:31ac (Epomaker/th26 21f91f50). They are refused. Others may do the same, and nothing in their answers tells. So the product
 * list says "keeps": such a light gets only a color that stood still for seconds, and nothing is repeated.
 *
 * After a crash it still shows effect 1. That is ours if hue and saturation are the last that were sent, or the ones before those, as the crash may
 * have come in between. Then what was there is taken from hl_recall(). If the user has chosen effect 1 since the crash and left the color as it
 * was, it can't be told apart, and he gets the light from before it.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state {
    uint8_t effect, brightness, color[2]; /* as they were before */
    uint8_t last[2][2];                   /* the last two colors that were sent; at first the one from before */
    uint8_t channel;
};
#define HL_STATE
#include "qmk.h"

enum { ASK_VERSION = 1, SET = 7, GET = 8, STRIP = 2, MATRIX = 3, BRIGHTNESS = 1, EFFECT = 2, COLOR = 4, STILL = 1, EFFECTS = 64 };

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    (void)h;
    if (size != REPORT)
        return 0;
    const uint8_t *m = r + 1;
    int known = (m[1] == STRIP || m[1] == MATRIX) && (m[2] == BRIGHTNESS || m[2] == EFFECT || m[2] == COLOR);
    switch (m[0]) {
    case ASK_VERSION: return qmk_whole(way, r, size, 1);
    case GET: return known && qmk_whole(way, r, size, 3);
    case SET: return known && (m[2] != EFFECT || m[3] < EFFECTS) && qmk_whole(way, r, size, m[2] == COLOR ? 5 : 4);
    }
    return 0;
}

static int fits(const struct hl_facts *f)
{
    return qmk_fits(f) && !(f->vendor == 0x36B0 && (f->product == 0x3081 || f->product == 0x31AC));
}

static int start(struct hl *h)
{
    uint8_t in[MESSAGE] = {0};
    int error = ASK(h, 1, in, ASK_VERSION);
    if (!error && (in[1] || in[2] < 0x0B || in[2] > 0x0D)) /* 07 meant something else before; what comes later nobody knows */
        return -EPROTONOSUPPORT;
    int version = in[2];
    for (int channel = MATRIX; !error && !h->own.channel && channel >= STRIP; channel--) {
        error = ASK(h, 3, in, GET, (uint8_t)channel, EFFECT);
        if (!error)
            h->own.channel = (uint8_t)channel;
        else if (error == -EPROTONOSUPPORT && channel == MATRIX)
            error = 0;
    }
    h->own.effect = in[3];
    if (!error && h->own.effect >= EFFECTS)
        return -EPROTO;
    error = error ? error : qmk_lit(h->own.effect);
    if (!error && version == 0x0B && h->own.channel == MATRIX) { /* QMK 0.19.0: there channel 3 sets the color of the strip (via.c line 711) */
        error = ASK(h, 3, in, GET, STRIP, EFFECT);
        if (error != -EPROTONOSUPPORT)
            return error ? error : -EOPNOTSUPP;
        error = 0;
    }
    if (!error && !(error = ASK(h, 3, in, GET, h->own.channel, BRIGHTNESS)))
        h->own.brightness = in[3];
    if (!error && !(error = ASK(h, 3, in, GET, h->own.channel, COLOR)))
        memcpy(h->own.color, in + 3, 2);
    memcpy(h->own.last[0], h->own.color, 2);
    memcpy(h->own.last[1], h->own.color, 2);
    struct hl_state found;
    if (!error && hl_recall(h, &h->own, &found, offsetof(struct hl_state, channel)) && h->own.effect == STILL &&
        (!memcmp(found.last[0], h->own.color, 2) || !memcmp(found.last[1], h->own.color, 2) || !memcmp(found.color, h->own.color, 2))) {
        hl_take(h, &found);
        error = qmk_lit(h->own.effect);
    }
    h->lights = 1;
    return error;
}

/* The effect goes first: while the light is switched off, the firmware ignores the others. */
static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t in[MESSAGE], c[3], was[3] = {0}, channel = h->own.channel;
    qmk_hsv(rgb, c);
    if (old)
        qmk_hsv(old, was);
    if (memcmp(h->own.last[1], c, 2)) { /* not when the same is tried again */
        memcpy(h->own.last[0], h->own.last[1], 2);
        memcpy(h->own.last[1], c, 2);
    }
    hl_remember(h); /* at most 40 times a day, see "keeps" */
    int error = old ? 0 : ASK(h, 3, in, SET, channel, EFFECT, STILL);
    if (!error && (!old || memcmp(c, was, 2)))
        error = ASK(h, 3, in, SET, channel, COLOR, c[0], c[1]);
    if (!error && (!old || c[2] != was[2]))
        error = ASK(h, 3, in, SET, channel, BRIGHTNESS, c[2]);
    return error;
}

/* Everything as it was when it was opened. */
static int release(struct hl *h)
{
    uint8_t in[MESSAGE], channel = h->own.channel;
    int error = ASK(h, 3, in, SET, channel, COLOR, h->own.color[0], h->own.color[1]);
    error = error ? error : qmk_brightness(h, channel, h->own.brightness);
    return error ? error : ASK(h, 3, in, SET, channel, EFFECT, h->own.effect);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 1 * HL_MS, .frame_gap = 33 * HL_MS, .again = 0, .asks = 1, /* the gaps are ours, as in vialrgb.c */
};
