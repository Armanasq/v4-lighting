/*
 * intel_arc: the 91 lights of the graphics card Intel Arc A770 Limited Edition (USB 2516:01b5, a controller of Cooler Master, with its own USB cable).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 1, output reports of 64 bytes without a number, so 0 is in front. The card answers each one with 64 bytes. What is sent, and nothing else:
 *
 *     41 03, then 51 28                 once, before any picture
 *     c0 01 count 00 lights             up to 15 lights, each with its number, red, green, blue. Seven reports are all of them
 *
 * The logo is white and takes its brightness as red: it gets the brightest of the three colors.
 *
 * No source says whether the card stores what it gets (OpenRGB leaves that open: "@save :o:"), or how it gets its own effect back, so its family says
 * "keeps": "unknown", and it stays white at the end. No message of the source is about the fans, and none here.
 *
 * Adapted from OpenRGB a4d6ce27, IntelArcA770LEController.cpp lines 92 to 218 and RGBController_IntelArcA770LE.cpp lines 41 to 78 and 171 to 199, by
 * Adam Honse, GPL-2.0-or-later. Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 65, EACH = 15, FAN = 16, BACK = 8, RING = 50, LIGHTS_ = 2 * FAN + BACK + RING + 1, LOGO = 0x96 };
static const uint8_t TAKE[SIZE] = {0, 0x41, 3}, APPLY[SIZE] = {0, 0x51, 0x28};

/* The card's own number of a light: the ring, the fans and the back take turns. */
static uint8_t number(int light)
{
    if (light < 2 * FAN)
        return (uint8_t)(1 + 3 * light);
    if ((light -= 2 * FAN) < BACK)
        return (uint8_t)(2 + 3 * light);
    return (uint8_t)(3 * (light - BACK)); /* the last one is the logo */
}

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x2516 && f->product == 0x01B5 && f->interface == 1 && hl_declares(f, 0xFF00, HL_ANY);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    (void)h;
    if (way != HL_OUTPUT || size != SIZE || r[0])
        return 0;
    if (!memcmp(r, TAKE, SIZE) || !memcmp(r, APPLY, SIZE))
        return 1;
    int first = 0;
    while (first < LIGHTS_ && number(first) != r[5])
        first += EACH;
    if (r[1] != 0xC0 || r[2] != 1 || first >= LIGHTS_ || r[3] != (LIGHTS_ - first < EACH ? LIGHTS_ - first : EACH) || r[4])
        return 0;
    for (int i = 0; i < EACH; i++) {
        const uint8_t *light = r + 5 + 4 * i;
        if (i < r[3] ? light[0] != number(first + i) || (light[0] == LOGO && (light[2] || light[3])) : light[0] || light[1] || light[2] || light[3])
            return 0;
    }
    return 1;
}

/* Send a report and wait for what the card says to it. */
static int say(struct hl *h, const uint8_t out[SIZE])
{
    uint8_t in[SIZE];
    int error = hl_send(h, HL_OUTPUT, out, SIZE), got = error ? error : hl_answer(h, out, 0, in, sizeof in);
    return got < 0 ? got : 0;
}

static int start(struct hl *h)
{
    if (hl_declared(&h->facts, 0x90, 0) != SIZE - 1)
        return -EOPNOTSUPP;
    h->lights = LIGHTS_;
    int error = say(h, TAKE);
    return error ? error : say(h, APPLY);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = 0;
    (void)old;
    for (int first = 0; first < LIGHTS_ && !error; first += EACH) {
        int count = LIGHTS_ - first < EACH ? LIGHTS_ - first : EACH;
        uint8_t out[SIZE] = {0, 0xC0, 1, (uint8_t)count};
        for (int i = 0; i < count; i++) {
            const uint8_t *color = rgb + 3 * (first + i);
            uint8_t *light = out + 5 + 4 * i, red = color[0];
            light[0] = number(first + i);
            if (light[0] != LOGO)
                memcpy(light + 1, color, 3);
            else
                light[1] = red > color[1] ? (red > color[2] ? red : color[2]) : color[1] > color[2] ? color[1] : color[2];
        }
        error = say(h, out);
    }
    return error;
}

static int release(struct hl *h) /* the source has no way back */
{
    (void)h;
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0, /* no source says how fast it may go */
};
