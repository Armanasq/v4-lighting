/*
 * logitech_x56: the one color of the X56 flight stick and of its throttle (USB 0738:2221 and 0738:a221, first sold by Saitek).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 2. What is sent, and nothing else, as feature reports of 64 bytes, the rest zeros:
 *
 *     09 00 02 brightness        0 to 100 in the source, always 100 here
 *     09 00 03 red green blue
 *
 * The device can also store its color (01 01). That is never sent. No source reads the color or gives it back, so the last one stays
 * until the device loses its power.
 *
 * Only facts were used, no code. They are from OpenRGB a4d6ce27 (GPL-2.0-or-later) by Edbgon, Controllers/LogitechController:
 * LogitechX56Controller/LogitechX56Controller.cpp lines 51 to 108, RGBController_LogitechX56.cpp and LogitechControllerDetect.cpp
 * lines 1558 to 1561. There is no second source and no document of the maker. Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 64, NUMBER = 0x09, SET_BRIGHTNESS = 0x02, SET_COLOR = 0x03, BRIGHTEST = 100 };

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x0738 && (f->product == 0x2221 || f->product == 0xA221) && f->interface == 2 &&
           (hl_declares(f, 0xFF00, 1) || hl_declares(f, 0xFF00, 3)) && hl_declared(f, 0xB0, NUMBER) >= SIZE - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    static const uint8_t NONE[SIZE];
    (void)h;
    if (way != HL_FEATURE || size != SIZE || r[0] != NUMBER || r[1])
        return 0;
    return r[2] == SET_BRIGHTNESS ? r[3] == BRIGHTEST && !memcmp(r + 4, NONE, SIZE - 4) : r[2] == SET_COLOR && !memcmp(r + 6, NONE, SIZE - 6);
}

static int start(struct hl *h)
{
    h->lights = 1;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t brightness[SIZE] = {NUMBER, 0, SET_BRIGHTNESS, BRIGHTEST}, color[SIZE] = {NUMBER, 0, SET_COLOR, rgb[0], rgb[1], rgb[2]};
    int error = hl_send(h, HL_FEATURE, brightness, sizeof brightness);
    (void)old;
    return error ? error : hl_send(h, HL_FEATURE, color, sizeof color);
}

static int release(struct hl *h)
{
    (void)h;
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* The source gives no limit. A color is shown until another comes, so nothing is repeated. */
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0,
};
