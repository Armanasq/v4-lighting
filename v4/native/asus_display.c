/*
 * asus_display: the lights on the back of older ASUS ROG monitors, with the usage page ffa0 (USB 0b05). See hid_light.h for the rules that
 * every driver keeps. Each message is a feature report of 8 bytes that sets one byte of the light chip:
 *
 *     03 02 A1 80 register value 00 00
 *
 *     20 and 30, value 0      three models only: before the colors
 *     10 to 18, or 00 to 08   three lights, and of each red, then blue, then green
 *     A0, value 01            show them
 *
 * The registers 80xx are those of the ENE chips in memory modules (ENESMBusController.h lines 26 to 45, of the same project).
 * There A0 with the value AA stores the colors, and 21 sets an effect. No source sends these to a monitor, and they can't be sent.
 *
 * Adapted from OpenRGB a4d6ce27, "Driver for ASUS Aura monitor", by Mola19, (c) the OpenRGB project, GPL-2.0-or-later, in
 * Controllers/AsusAuraUSBController/AsusAuraMonitorController: AsusAuraMonitorController.cpp lines 53 to 124 (messages) and
 * AsusAuraMonitorControllerDetect.cpp lines 52 to 58 (products and usage). It names no interface; Linux logs of these six
 * models (github.com/linuxhw/Dmesg) show that they have only one. There is no such log of the XG27AQM, 0b05:19bb, so it is not here.
 * Never tried by this project on a real one. ASUS has no public document about these messages.
 */
#include "hid_light.h"

enum { REPORT = 8, LIGHTS_THERE = 3, SHOW = 0xA0 };

static int begins(const struct hl_facts *f) { return f->product == 0x19B9 || f->product == 0x1968 || f->product == 0x186E; }
static int colors_at(const struct hl_facts *f) { return f->product == 0x1919 ? 0x00 : 0x10; }

static int fits(const struct hl_facts *f)
{
    static const uint16_t MONITORS[] = {0x198C, 0x1919, 0x1933, 0x1968, 0x19B9, 0x186E};
    int known = 0;
    for (size_t i = 0; i < sizeof MONITORS / sizeof *MONITORS; i++)
        known |= f->product == MONITORS[i];
    return known && f->vendor == 0x0B05 && !f->interface && hl_declares(f, 0xFFA0, 1);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way != HL_FEATURE || size != REPORT || memcmp(r, "\x03\x02\xA1\x80", 4) || r[6] || r[7])
        return 0;
    int color = r[4] - colors_at(&h->facts);
    return (color >= 0 && color < 3 * LIGHTS_THERE) || (r[4] == SHOW && r[5] == 1) ||
           (begins(&h->facts) && (r[4] == 0x20 || r[4] == 0x30) && !r[5]);
}

static int set(struct hl *h, int place, uint8_t value)
{
    return hl_send(h, HL_FEATURE, (const uint8_t[REPORT]){0x03, 0x02, 0xA1, 0x80, (uint8_t)place, value}, REPORT);
}

static int start(struct hl *h) { return h->lights = LIGHTS_THERE, 0; }

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    static const uint8_t ORDER[] = {0, 2, 1}; /* red, blue, green */
    (void)old; /* always all lights, as the source does it */
    int error = begins(&h->facts) ? set(h, 0x20, 0) : 0;
    if (!error && begins(&h->facts))
        error = set(h, 0x30, 0);
    for (int i = 0; i < 3 * LIGHTS_THERE && !error; i++)
        error = set(h, colors_at(&h->facts) + i, rgb[i / 3 * 3 + ORDER[i % 3]]);
    return error ? error : set(h, SHOW, 1);
}

/* No source reads what was there before, so soft white stays until the monitor is switched off or its own menu sets an effect. */
static int release(struct hl *h)
{
    uint8_t rest[LIGHTS_THERE * 3];
    memset(rest, 32, sizeof rest);
    return frame(h, rest, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* The source gives no limit. Up to 12 reports are one frame, so this is slow on purpose: at most 10 a second. */
    .report_gap = 2 * HL_MS, .frame_gap = 100 * HL_MS, .again = 0,
};
