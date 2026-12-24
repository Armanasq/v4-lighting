/*
 * asus_mouse: ASUS ROG and TUF mice (USB 0b05). See hid_light.h for the rules that every driver keeps.
 *
 * All reports have 64 bytes and no number. What is sent, and nothing else:
 *
 *     12 03 part                         what does this part show? Answer: 12 03, two bytes, then for this part, or for all of them
 *                                        in some models, effect brightness red green blue; and once way random speed
 *     51 28 part 00 effect brightness red green blue way random speed    a part shows this. Effect 0 is one color that stays
 *     51 29 count 00 first, then count times red green blue              newer models: up to 5 lights, from number `first` on
 *
 * Parts: 0 logo, 1 wheel, 2 the light below, 3 all. In both sources 50 03 is what stores, and it can't be sent.
 *
 * Adapted from OpenRGB a4d6ce27, "Driver for ASUS Aura mouse", by Adam Honse (CalcProgrammer1), and its device list by Chris M
 * (Dr_No), (c) the OpenRGB project, GPL-2.0-or-later, in Controllers/AsusAuraUSBController/AsusAuraMouseController:
 * AsusAuraMouseController.cpp lines 134 to 262 (messages), AsusAuraMouseDevices.h (parts, brightness, number of lights) and
 * AsusAuraMouseControllerDetect.cpp lines 42 to 83 (products and interfaces). Facts only from g-helper ddece35f, by seerge and
 * others, GPL-3.0, in app/Peripherals/Mouse: AsusMouse.cs lines 2055 to 2160 and 2254 to 2262 (reading, setting and what stores)
 * and Models (how each model answers). OpenRGB does not read what was there before; g-helper does.
 * Never tried by this project on a real one. ASUS has no public document about these messages.
 */
#define _GNU_SOURCE /* memmem */
#include <stdint.h>
struct hl_state { uint8_t before[3][8]; }; /* for each part: effect, brightness, red, green, blue, way, random, speed */
#define HL_STATE
#include "hid_light.h"

enum { REPORT = 65, AT_ONCE = 5, ANSWER_MS = 10, ALL = 3, RAINBOW = 3, COMET = 5, EFFECTS = 7, UNKNOWN = 0xFE };
/* REPORT: with the number, always 0, in front. */
enum { LOGO = 1, WHEEL = 2, BELOW = 4 };
/* How a model says what it shows: one question for each part, one for all of them, that and the way of an effect, or not at all. */
enum { EACH, BLOCK, BLOCK_WAY, SILENT };

static const struct model { uint16_t product; uint8_t interface, parts, lights, brightest, tells, off; } MODELS[] = {
    /* lights: 0 if only parts. off: the effect that is none, 0 if no source sends it to this model */
    {0x18DD, 0, LOGO | WHEEL, 0, 4, BLOCK, 0},                    {0x1845, 2, LOGO | WHEEL | BELOW, 0, 4, BLOCK_WAY, 0},
    {0x1877, 2, LOGO | WHEEL | BELOW, 0, 4, BLOCK_WAY, 0},        {0x18B1, 2, LOGO | WHEEL | BELOW, 0, 4, BLOCK_WAY, 0},
    {0x18A0, 2, LOGO | WHEEL, 0, 4, BLOCK_WAY, 0},                {0x197B, 0, LOGO | WHEEL | BELOW, 0, 100, EACH, 0},
    {0x1C8D, 0, LOGO | WHEEL, 0, 100, SILENT, 0},                 {0x197D, 0, LOGO | WHEEL | BELOW, 0, 100, EACH, 0xF0},
    {0x197F, 0, LOGO | WHEEL | BELOW, 0, 100, EACH, 0xF0},        {0x1A70, 0, LOGO, 1, 100, EACH, 0xF0},
    {0x1A72, 0, LOGO, 1, 100, EACH, 0xF0},                        {0x18E5, 0, LOGO | WHEEL | BELOW, 0, 4, BLOCK_WAY, 0xF0},
    {0x18E3, 0, LOGO | WHEEL | BELOW, 0, 4, BLOCK_WAY, 0xF0},     {0x1958, 0, LOGO | WHEEL, 0, 4, BLOCK_WAY, 0},
    {0x1A18, 0, LOGO | WHEEL | BELOW, 9, 100, EACH, 0xF0},        {0x1A1A, 0, LOGO | WHEEL | BELOW, 9, 100, EACH, 0xF0},
    {0x1977, 0, LOGO | WHEEL | BELOW, 5, 100, EACH, 0xF0},        {0x1979, 0, LOGO | WHEEL | BELOW, 5, 100, EACH, 0xF0},
    {0x1846, 2, LOGO | WHEEL | BELOW, 0, 4, BLOCK_WAY, 0},        {0x1906, 0, LOGO | WHEEL | BELOW, 0, 4, BLOCK_WAY, 0xF0},
    {0x1908, 0, LOGO | WHEEL | BELOW, 0, 4, BLOCK_WAY, 0xF0},     {0x1847, 2, LOGO, 0, 4, BLOCK_WAY, 0},
    {0x18E1, 0, LOGO | WHEEL | BELOW, 0, 4, BLOCK, 0},            {0x1956, 0, LOGO | WHEEL | BELOW, 0, 4, BLOCK, 0},
    {0x19D2, 0, LOGO | WHEEL | BELOW, 0, 4, BLOCK, 0},            {0x1947, 0, LOGO | WHEEL, 0, 4, BLOCK, 0xFF},
    {0x1949, 0, LOGO | WHEEL, 0, 4, BLOCK, 0xFF},                 {0x1A88, 0, LOGO | WHEEL, 2, 100, EACH, 0xF0},
    {0x195C, 0, LOGO | WHEEL, 0, 4, EACH, 0xFF},                  {0x195E, 0, LOGO | WHEEL, 0, 4, EACH, 0xFF},
    {0x1960, 0, LOGO | WHEEL, 0, 4, EACH, 0xFF},                  {0x1A66, 0, LOGO, 1, 100, EACH, 0},
    {0x1A68, 0, LOGO, 1, 100, EACH, 0},                           {0x1910, 1, LOGO, 0, 4, EACH, 0},
    {0x1A9B, 2, LOGO, 0, 100, EACH, 0},                           {0x1898, 2, LOGO, 0, 4, EACH, 0},
};

static const struct model *model(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (f->vendor == 0x0B05 && f->product == MODELS[i].product)
            return &MODELS[i];
    return NULL;
}

static int fits(const struct hl_facts *f)
{
    const struct model *m = model(f);
    return m && f->interface == m->interface && memmem(f->descriptor, f->size, "\x06\x01\xFF", 3); /* usage page ff01 */
}

/* A setting that the sources send to this model. Only the rainbow and the comet have a way, only the comet random colors, only the
 * rainbow a speed. That is never 0, but some models have another effect in the place of the rainbow. */
static int possible(const struct model *m, const uint8_t s[8])
{
    int rainbow = s[0] == RAINBOW, timed = rainbow && m->parts & BELOW && m->tells != BLOCK;
    return (s[0] < EFFECTS || s[0] == m->off) && s[1] <= m->brightest && s[5] <= (rainbow || s[0] == COMET) && s[6] <= (s[0] == COMET) &&
           (s[7] ? rainbow : !timed);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    static const uint8_t NONE[REPORT];
    const struct model *m = model(&h->facts);
    if (way != HL_OUTPUT || size != REPORT || r[0] || r[4])
        return 0;
    if (r[1] == 0x12)
        return r[2] == 0x03 && r[3] < ALL && m->parts >> r[3] & 1 && !memcmp(r + 4, NONE, REPORT - 4);
    if (r[1] != 0x51)
        return 0;
    if (r[2] == 0x28)
        return (r[3] == ALL ? m->parts != LOGO : r[3] < ALL && m->parts >> r[3] & 1) && possible(m, r + 5) &&
               !memcmp(r + 13, NONE, REPORT - 13);
    return r[2] == 0x29 && r[5] % AT_ONCE == 0 && r[5] < m->lights && r[3] == (m->lights - r[5] < AT_ONCE ? m->lights - r[5] : AT_ONCE) &&
           !memcmp(r + 6 + 3 * r[3], NONE, REPORT - 6 - 3 * r[3]);
}

static int show(struct hl *h, int part, const uint8_t settings[8])
{
    uint8_t out[REPORT] = {0, 0x51, 0x28, (uint8_t)part};
    memcpy(out + 5, settings, 8);
    return hl_say(h, out, sizeof out, ANSWER_MS);
}

static int start(struct hl *h)
{
    const struct model *m = model(&h->facts);
    uint8_t answer[REPORT] = {0};
    h->lights = m->lights ? m->lights : __builtin_popcount(m->parts);
    for (int part = 0; part < ALL && m->tells != SILENT; part++) {
        uint8_t out[REPORT] = {0, 0x12, 0x03, (uint8_t)part}, *was = h->own.before[part];
        if (!(m->parts >> part & 1))
            continue;
        if (!part || m->tells == EACH) {
            int no = 0, got = hl_send(h, HL_OUTPUT, out, sizeof out);
            for (int i = 0; i < 64 && got >= 0; i++) /* other reports can come first */
                if ((got = hl_answer(h, out, 0, answer, sizeof answer)) >= 23 &&
                    (!memcmp(answer, out + 1, 2) || (no = !memcmp(answer, "\xFF\xAA", 2))))
                    break;
            if (got < 23)
                return got < 0 ? got : -EPROTO;
            if (no) /* it is there, but doesn't tell */
                memset(answer, UNKNOWN, sizeof answer);
        }
        memcpy(was, answer + 4 + (m->tells == EACH ? 0 : 5 * part), 5);
        if (m->tells != BLOCK)
            memcpy(was + 5, answer + (m->tells == EACH ? 10 : 20), 3);
        for (int i = 5; i < 8; i++) /* an effect that has no way, random colors or speed can have anything there */
            if (was[0] != COMET ? i == 6 || was[0] != RAINBOW : i == 7)
                was[i] = 0;
    }
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    const struct model *m = model(&h->facts);
    int error = 0;
    for (int first = 0; first < m->lights && !error; first += AT_ONCE) {
        uint8_t out[REPORT] = {0, 0x51, 0x29, (uint8_t)(m->lights - first < AT_ONCE ? m->lights - first : AT_ONCE), 0, (uint8_t)first};
        memcpy(out + 6, rgb + 3 * first, 3 * out[3]);
        error = hl_say(h, out, sizeof out, ANSWER_MS);
    }
    for (int part = 0, light = 0; part < ALL && !m->lights && !error; part++) {
        if (!(m->parts >> part & 1))
            continue;
        const uint8_t *c = rgb + 3 * light;
        if (!old || memcmp(c, old + 3 * light, 3))
            error = show(h, part, (const uint8_t[8]){0, m->brightest, c[0], c[1], c[2]});
        light++;
    }
    return error;
}

/* What each part showed when it was opened. Effects that run over the whole mouse are one report for all. If the mouse didn't
 * tell, or said something that no source knows, soft white stays. */
static int release(struct hl *h)
{
    const struct model *m = model(&h->facts);
    const uint8_t (*was)[8] = h->own.before;
    uint8_t rest[AT_ONCE * 2 * 3];
    int error = 0, known = m->tells != SILENT, same = m->parts != LOGO;
    for (int part = 0; part < ALL; part++)
        if (m->parts >> part & 1) {
            known = known && possible(m, was[part]);
            same = same && !memcmp(was[0], was[part], 8);
        }
    if (!known)
        return frame(h, memset(rest, 32, sizeof rest), NULL);
    if (same)
        return show(h, ALL, was[0]);
    for (int part = 0; part < ALL && !error; part++)
        if (m->parts >> part & 1)
            error = show(h, part, was[part]);
    return error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* The mouse sets the pace with its answers. At most 25 frames a second. */
    .report_gap = 1 * HL_MS, .frame_gap = 40 * HL_MS, .again = 1000 * HL_MS,
};
