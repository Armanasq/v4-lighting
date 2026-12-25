/*
 * wraith_prism: the lights of AMD's Wraith Prism cooler (USB 2516:0051), made by Cooler Master.
 * See hid_light.h for the rules that every driver keeps. The fan's plug is on the board, so no message here can change its speed.
 *
 * What is sent, and nothing else. Reports without a number, so 0 is in front of 64 bytes, and each is answered:
 *
 *     12 20                            which firmware? The answer has it as text, from byte 8 on. A device without one gets no colors
 *     41 03, 51 28 00 00 E0            the computer sets each light, once before the first colors
 *     C0 01 02 00, 2 lights            the logo (0) and the fan (1): number, red, green, blue
 *     C0 01 0F 00, 15 lights           the ring
 *     50, 41 03, 41, 51 28 00 00 E0    the cooler's own light again
 *
 * 50 55 stores, and is never sent.
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/AMDWraithPrismController/AMDWraithPrismController.cpp lines 58 to 108 and 191 to 290, and
 * RGBController_AMDWraithPrism.cpp (the order of the ring), by Adam Honse (CalcProgrammer1), 2019, GPL-2.0-or-later. OpenRGB reads the answers without
 * a limit of time, so a cooler that says nothing stops it for ever, and has no way back to the cooler's own light. That way is cm-rgb's:
 * github.com/gfduszynski/cm-rgb, cm_rgb/ctrl.py, restore() (MIT, facts only), but for its first message, which is an effect.
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 65, COUNT = 17, HEAD = 5 };
struct report { uint8_t bytes[SIZE]; };
static const struct report DIRECT = {{0, 0x41, 0x03}}, APPLY = {{0, 0x51, 0x28, 0, 0, 0xE0}}, LOAD = {{0, 0x50}}, OWN = {{0, 0x41}}, WHO = {{0, 0x12, 0x20}};
static const struct part { uint8_t first, count, number[15]; } PARTS[] = {
    {0, 2, {0, 1}}, {2, 15, {8, 7, 6, 5, 4, 3, 2, 0x10, 0x0F, 0x0E, 0x0D, 0x0C, 0x0B, 0x0A, 9}}};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x2516 && f->product == 0x0051 && f->interface == 1 && hl_declares(f, 0xFF00, HL_ANY) && hl_declared(f, 0x90, 0) == SIZE - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    (void)h;
    if (way != HL_OUTPUT || size != SIZE)
        return 0;
    if (!memcmp(r, &DIRECT, SIZE) || !memcmp(r, &APPLY, SIZE) || !memcmp(r, &LOAD, SIZE) || !memcmp(r, &OWN, SIZE) || !memcmp(r, &WHO, SIZE))
        return 1;
    const struct part *p = r[3] == PARTS[0].count ? PARTS : PARTS + 1;
    if (r[0] || r[1] != 0xC0 || r[2] != 1 || r[3] != p->count || r[4])
        return 0;
    for (int i = HEAD; i < SIZE; i++)
        if (i < HEAD + p->count * 4 ? (i - HEAD) % 4 == 0 && r[i] != p->number[(i - HEAD) / 4] : r[i])
            return 0;
    return 1;
}

static int hear(struct hl *h, const struct report *what, uint8_t in[SIZE])
{
    hl_drop(h);
    int got = hl_send(h, HL_OUTPUT, what->bytes, SIZE);
    if (!got)
        got = hl_answer(h, in, 0, in, SIZE);
    return got;
}
static int tell(struct hl *h, const struct report *what)
{
    uint8_t in[SIZE];
    int got = hear(h, what, in);
    return got < 0 ? got : 0;
}

static int start(struct hl *h)
{
    uint8_t in[SIZE] = {0};
    int got = hear(h, &WHO, in);
    h->lights = COUNT;
    return got < 0 ? got : in[8] < '!' || in[8] > '~' ? -EPROTONOSUPPORT : 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = old ? 0 : tell(h, &DIRECT);
    if (!old && !error)
        error = tell(h, &APPLY);
    for (const struct part *p = PARTS; p < PARTS + 2 && !error; p++) {
        struct report out = {{0, 0xC0, 1, p->count}};
        if (old && !memcmp(rgb + p->first * 3, old + p->first * 3, p->count * 3u))
            continue;
        for (int i = 0; i < p->count; i++) {
            out.bytes[HEAD + i * 4] = p->number[i];
            memcpy(out.bytes + HEAD + i * 4 + 1, rgb + (p->first + i) * 3, 3);
        }
        error = tell(h, &out);
    }
    return error;
}

static int release(struct hl *h)
{
    int error = tell(h, &LOAD);
    if (!error)
        error = tell(h, &DIRECT);
    if (!error)
        error = tell(h, &OWN);
    return error ? error : tell(h, &APPLY);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .report_gap = 0, .frame_gap = 50 * HL_MS, .again = 0,
};
