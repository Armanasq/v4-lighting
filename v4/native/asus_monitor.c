/*
 * asus_monitor: newer ASUS ROG monitors, with the usage page ff72, and the Aura light bar for monitors (USB 0b05). See hid_light.h for the
 * rules that every driver keeps. Reports have the number ec and 64 bytes. What is sent, and nothing else:
 *
 *     B0                                      how many lights has it? They are in byte 32 of the answer, with the number in front
 *     35 00 00 00 FF 00 00 01                 from now on the colors come from the computer
 *     40 84 00 count, then red green blue     the colors of all lights
 *
 * The mainboards of ASUS speak the same way, and there 3F 55 is what stores the colors (AsusAuraMainboardController.cpp lines
 * 355 to 375, of the same project). No source sends that to a monitor, and it can't be sent here.
 *
 * Adapted from OpenRGB a4d6ce27, "Driver for Asus monitors", by Morgan Guimard (morg), (c) the OpenRGB project,
 * GPL-2.0-or-later, in Controllers/AsusMonitorController: AsusMonitorController.cpp lines 48 to 103 (messages) and
 * AsusMonitorControllerDetect.cpp lines 50 to 59 (products and interfaces).
 * Never tried by this project on a real one. ASUS has no public document about these messages.
 */
#include "hid_light.h"

enum { REPORT = 65, NUMBER = 0xEC, MOST = 20, COUNT_AT = 32 }; /* MOST: more lights don't fit into one report, and no source has two */
static const uint8_t COUNT[REPORT] = {NUMBER, 0xB0}, BEGIN[REPORT] = {NUMBER, 0x35, 0, 0, 0, 0xFF, 0, 0, 1};

static int fits(const struct hl_facts *f)
{
    static const uint16_t MONITORS[] = {0x1BB4, 0x1BC9, 0x1C9B, 0x1B2B, 0x1BCA, 0x1BA3};
    int known = f->product == 0x1AC8 && f->interface == 2; /* the light bar */
    for (size_t i = 0; i < sizeof MONITORS / sizeof *MONITORS; i++)
        known |= f->product == MONITORS[i] && f->interface == 1;
    return known && f->vendor == 0x0B05 && hl_declares(f, 0xFF72, 0xA1);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    static const uint8_t NONE[REPORT];
    if (way != HL_OUTPUT || size != REPORT)
        return 0;
    if (!memcmp(r, COUNT, REPORT) || !memcmp(r, BEGIN, REPORT))
        return 1;
    return !memcmp(r, (const uint8_t[]){NUMBER, 0x40, 0x84, 0}, 4) && r[4] && r[4] == h->lights && r[4] <= MOST &&
           !memcmp(r + 5 + 3 * r[4], NONE, REPORT - 5 - 3 * r[4]);
}

static int start(struct hl *h)
{
    uint8_t answer[REPORT];
    int error = hl_send(h, HL_OUTPUT, COUNT, sizeof COUNT), got = error ? error : hl_answer(h, COUNT, 1, answer, sizeof answer);
    if (got <= COUNT_AT)
        return got < 0 ? got : -EPROTO;
    if (!answer[COUNT_AT] || answer[COUNT_AT] > MOST)
        return -EPROTO;
    h->lights = answer[COUNT_AT];
    return hl_send(h, HL_OUTPUT, BEGIN, sizeof BEGIN);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    (void)old;
    uint8_t out[REPORT] = {NUMBER, 0x40, 0x84, 0, (uint8_t)h->lights};
    memcpy(out + 5, rgb, 3 * (size_t)h->lights);
    return hl_send(h, HL_OUTPUT, out, sizeof out);
}

/* No source knows how to bring back the monitor's own effect, so soft white stays until it is switched off or its own menu sets one. */
static int release(struct hl *h)
{
    uint8_t rest[MOST * 3];
    memset(rest, 32, sizeof rest);
    return frame(h, rest, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* The source gives no limit. At most 25 frames a second. */
    .report_gap = 2 * HL_MS, .frame_gap = 40 * HL_MS, .again = 1000 * HL_MS,
};
