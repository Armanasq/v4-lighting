/*
 * logitech: Logitech's lights that speak HID++ 2.0 over an interface without keys (USB 046d): headsets, the G560 speakers, a mouse,
 * and what hangs on some of its receivers. See hid_light.h for the rules that every driver keeps.
 *
 * Every report has 20 bytes: 11, the device (FF: itself. Behind a receiver 1, and 7 for the Powerplay mat), the index of a feature,
 * the function and our mark D, and 16 bytes. The device says itself which index a feature has, so nothing is guessed. What is sent:
 *
 *     feature 0000   fn 0  80 70, 80 71, 80 81 or 00 05    which index has it?
 *     feature 0005   fn 1  00                               the name of what hangs on the receiver
 *     feature 8070   fn 0  -, fn 1 zone, fn 2 zone effect   how many zones, how many effects each has, and which of them they are
 *                    fn 8  1 or 0                           the lights obey the computer, or the device again
 *                    fn 3  zone effect red green blue 02    its effect "fixed color", at once. Byte 12 is always 0: volatile
 *     feature 8071   fn 5  01 03 04 or 01 00 00             the same as fn 8 above, for keyboards
 *     feature 8081   fn 0  00 page                          which keys have a light
 *                    fn 1  up to 4 times: key red green blue, FF ends a shorter list
 *                    fn 7  zeros                            show what came since the last one. Byte 0 is always 0: volatile
 *
 * Nothing is stored: Logitech's own documents say that byte 12 of 8070 fn 3 is 0 for "volatile (RAM)", 1 and 2 also write the EEPROM,
 * that with fn 8 "no memorization is done in EEPROM", and that byte 0 of 8081 fn 7 is 0 for "volatile (RAM)". libratbag stores (1).
 * Byte 12 exists since version 2 of 8070, so an older device is only lit if it took fn 8. 8071 has an effect "off" that OpenRGB sends
 * before the keys: what its byte 12 means in version 0, which these keyboards have, no document says. So it is not sent.
 *
 * Only facts were used, no code. They are from:
 *  - Logitech, "hidpp20 public" on Google Drive (named by Solaar and libratbag): x8070_colorledeffect_v7.pdf, x8071_rgbeffects_v4.pdf,
 *    x8081_perkeylighting_v0.pdf, logitech_hidpp_hid_vendor_collection_usages.pdf; and Logitech/cpg-docs f9107a4e, 0x0000-IRoot.rst
 *  - OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/LogitechController: LogitechControllerDetect.cpp lines 221 to 375 and 1525 to 1796,
 *    LogitechProtocolCommon.cpp lines 674 to 990 by Chris M (Dr_No), LogitechG933Controller.cpp by Edbgon, based on TheRogueZeta,
 *    LogitechG915Controller.cpp and RGBController_LogitechG915.cpp by Cheerpipe, LogitechHIDPP20Controller.cpp lines 2986 to 3090, 3925 to 4080
 *  - Solaar e7304c4c (GPL-2.0-or-later), Copyright (C) 2012-2013 Daniel Pavel, 2014-2024 Solaar Contributors: settings_templates.py
 *    lines 3200 to 3390 and 3846 to 4160, rgb_power.py, and docs/devices with the features of real devices
 *  - libratbag f77322f9 (MIT), Copyright 2015 Benjamin Tissoires, Red Hat, Inc: src/hidpp20.c lines 869 to 1105
 *  - g560-led e09c0133 (MIT), Copyright (c) 2018 Smasty, (c) 2021 Claudio Sanches: g560-led.py, the interface and zones of the G560
 *  - Linux 6.12 drivers/hid/hid-logitech-dj.c (GPL-2.0-only): the description of a receiver's interface, and number 7 for the mat
 * Never tried by this project on a real one.
 */
#include <stdint.h>
enum { ZONES = 16 };
struct hl_state {
    const struct product *product;
    uint8_t name, color, control, keys;  /* the index of features 0005, 8070, 8071 and 8081, 0 if not known */
    uint8_t version, zones, fixed[ZONES]; /* of 8070, and which effect of a zone is "fixed color" */
    uint8_t place[256];                  /* of a key that the device and the app have: 1 + its place in a frame. Else 0 */
};
#define HL_STATE
#include "hid_light.h"

enum { LONG = 20, MARK = 0x0D, ROWS = 6, COLUMNS = 22 };
enum { NAME = 0x0005, COLOR = 0x8070, CONTROL = 0x8071, KEYS = 0x8081 };
enum { REFUSED = -EREMOTEIO, NO_FUNCTION = -EOPNOTSUPP }; /* what a device says about a report */

static const struct product {
    uint16_t id;
    uint8_t interface, device, keyboard;
} PRODUCTS[] = {
    {0x0A5B, 3, 0xFF, 0}, {0x0A5C, 3, 0xFF, 0}, {0x0A87, 3, 0xFF, 0}, {0x0A89, 3, 0xFF, 0}, /* headsets G933, G633, G935, G635 */
    {0x0AB5, 3, 0xFF, 0}, {0x0AFE, 3, 0xFF, 0}, {0x0B1F, 3, 0xFF, 0}, {0x0A78, 2, 0xFF, 0}, /* G733 three times, speakers G560 */
    {0xC088, 2, 0xFF, 0}, {0xC539, 2, 1, 0}, {0xC53A, 2, 7, 0}, /* G Pro Wireless on its cable, receiver of a mouse, Powerplay */
    {0xC33E, 2, 0xFF, 1}, {0xC343, 2, 0xFF, 1}, {0xC541, 2, 1, 1}, {0xC545, 2, 1, 1}, {0xC547, 2, 1, 1}, /* G915 and G915 TKL */
};

/* The key of 8081 at each place of the app's keyboard (core/layout.py): up to 53 and 66 to 98 a HID usage less 3, 104 to 111 one less 0x78,
 * 180 to 184 the keys G1 to G5. 0: none. */
static const uint8_t PLACES[ROWS][COLUMNS] = {
    {0, 38, 0, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69},
    {180, 50, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 42, 43, 39, 70, 71, 72, 80, 81, 82, 83},
    {181, 40, 17, 23, 5, 18, 20, 25, 21, 9, 15, 16, 44, 45, 46, 73, 74, 75, 92, 93, 94, 84},
    {182, 54, 1, 19, 4, 6, 7, 8, 10, 11, 12, 48, 49, 0, 37, 0, 0, 0, 89, 90, 91},
    {183, 105, 0, 26, 24, 3, 22, 2, 14, 13, 51, 52, 53, 0, 109, 0, 79, 0, 86, 87, 88, 85},
    {184, 104, 107, 106, 0, 0, 0, 41, 0, 0, 0, 110, 111, 98, 108, 77, 78, 76, 0, 95, 96},
};
/* Lights that the app has no place for take the color of a key close by: the logo, the key for the brightness, four for music, and
 * the two keys that only European keyboards have. */
static const uint8_t BESIDE[][3] = {{210, 0, 1}, {153, 0, 7}, {158, 0, 11}, {155, 0, 12}, {157, 0, 13}, {156, 0, 14}, {97, 4, 3}, {47, 3, 14}};

static const struct product *find(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof PRODUCTS / sizeof *PRODUCTS; i++)
        if (f->vendor == 0x046D && f->product == PRODUCTS[i].id && f->interface == PRODUCTS[i].interface)
            return PRODUCTS + i;
    return NULL;
}

static int fits(const struct hl_facts *f)
{
    if (!find(f))
        return 0;
    for (uint16_t kinds = 0; kinds < 8; kinds++) /* page FF43: the upper byte says which sizes it has, 2 is ours */
        if (kinds & 2 && hl_declares(f, 0xFF43, (uint16_t)(kinds << 8 | 2)))
            return 1;
    return hl_declares(f, 0xFF00, 2);
}

static int empty(const uint8_t *p, int from)
{
    while (from < LONG - 4 && !p[from])
        from++;
    return from == LONG - 4;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    const struct hl_state *own = &h->own;
    if (way != HL_OUTPUT || size != LONG || !own->product || r[0] != 0x11 || r[1] != own->product->device || (r[3] & 15) != MARK)
        return 0;
    const uint8_t index = r[2], function = r[3] >> 4, *p = r + 4;
    if (!index) {
        int wanted = p[0] << 8 | p[1];
        return !function && empty(p, 2) && (own->product->keyboard ? wanted == NAME || wanted == CONTROL || wanted == KEYS : wanted == COLOR);
    }
    if (index == own->name)
        return function == 1 && empty(p, 0);
    if (index == own->color)
        switch (function) {
        case 0: return empty(p, 0);
        case 1: return p[0] < own->zones && empty(p, 1);
        case 2: return p[0] < own->zones && p[1] <= own->fixed[p[0]] && empty(p, 2);
        case 3: return p[0] < h->lights && p[1] == own->fixed[p[0]] && p[5] == 2 && empty(p, 6);
        case 8: return p[0] <= 1 && empty(p, 1);
        }
    if (index == own->control)
        return function == 5 && p[0] == 1 && ((p[1] == 3 && p[2] == 4) || (!p[1] && !p[2])) && empty(p, 3);
    if (index == own->keys) {
        int at = 0, last = 0;
        if (function == 0)
            return !p[0] && p[1] < 3 && empty(p, 2);
        for (; function == 1 && at < 16 && p[at] > last && own->place[p[at]]; at += 4)
            last = p[at];
        return function == 1 ? at == 16 || (at && p[at] == 0xFF && empty(p, at + 1)) : function == 7 && empty(p, 0);
    }
    return 0;
}

/* Call a function and wait for its answer: 16 bytes, or an error. Reports for others and about what happens on the device pass. */
static int call(struct hl *h, uint8_t index, uint8_t function, const uint8_t *p, size_t length, uint8_t answer[16])
{
    uint8_t out[LONG] = {0x11, h->own.product->device, index, (uint8_t)(function << 4 | MARK)}, in[64];
    int error = 0;
    memcpy(out + 4, p, length);
    for (int tries = 3; tries && !error; tries--) { /* a device can say that it is busy */
        error = hl_send(h, HL_OUTPUT, out, sizeof out);
        for (struct timespec sent = h->last_report; !error;) {
            int got = hl_answer(h, out, 0, in, sizeof in);
            if (got < 0 || hl_since(&sent) > HL_ANSWER_MS * HL_MS)
                return got < 0 ? got : -ETIMEDOUT;
            if (got < 7 || (in[0] != 0x10 && in[0] != 0x11) || in[1] != out[1])
                continue;
            if (in[2] == index && in[3] == out[3]) {
                memset(answer, 0, 16);
                memcpy(answer, in + 4, (size_t)(got < LONG ? got : LONG) - 4);
                return 0;
            }
            if ((in[2] == 0xFF || in[2] == 0x8F) && in[3] == index && in[4] == out[3]) {
                if (in[2] == 0xFF && in[5] == 8) {
                    hl_keep(&h->last_report, 20 * HL_MS);
                    break;
                }
                return in[2] == 0xFF && in[5] == 7 ? NO_FUNCTION : REFUSED;
            }
        }
    }
    return error ? error : -EBUSY;
}
#define CALL(h, index, function, answer, ...) call(h, index, function, (const uint8_t[]){__VA_ARGS__}, sizeof((const uint8_t[]){__VA_ARGS__}), answer)

/* The index of a feature. -ENODEV: the device doesn't have it. */
static int feature(struct hl *h, uint16_t number, uint8_t *index, uint8_t *version)
{
    uint8_t answer[16];
    int error = CALL(h, 0, 0, answer, (uint8_t)(number >> 8), (uint8_t)number);
    if (error)
        return error;
    *index = answer[0];
    *version = answer[2];
    return !answer[0] || answer[0] == 0xFF ? -ENODEV : 0;
}

static int start_zones(struct hl *h)
{
    struct hl_state *own = &h->own;
    uint8_t answer[16];
    int error = feature(h, COLOR, &own->color, &own->version);
    if (error)
        return error;
    error = CALL(h, own->color, 0, answer, 0);
    if (error == REFUSED && (own->product->id == 0x0AB5 || own->product->id == 0x0AFE)) {
        answer[0] = 2; /* some G733 don't answer this, and have two zones */
        error = 0;
    }
    if (error || !answer[0] || answer[0] > ZONES)
        return error ? error : -EPROTO;
    own->zones = answer[0];
    for (uint8_t zone = 0; zone < own->zones; zone++) {
        error = CALL(h, own->color, 1, answer, zone);
        for (uint8_t effect = 0, effects = answer[3]; !error; effect++) {
            if (effect == effects)
                return -EPROTO; /* a zone that can't show a fixed color */
            own->fixed[zone] = effect;
            error = CALL(h, own->color, 2, answer, zone, effect);
            if (!error && answer[2] == 0 && answer[3] == 1)
                break;
        }
        if (error)
            return error;
    }
    h->lights = own->zones;
    return 0;
}

static int start_keys(struct hl *h)
{
    struct hl_state *own = &h->own;
    uint8_t answer[16], places[256] = {0};
    int error = 0, found = 0;
    for (int i = 0; i < ROWS * COLUMNS; i++)
        places[PLACES[i / COLUMNS][i % COLUMNS]] = (uint8_t)(i + 1);
    for (size_t i = 0; i < sizeof BESIDE / sizeof *BESIDE; i++)
        places[BESIDE[i][0]] = (uint8_t)(BESIDE[i][1] * COLUMNS + BESIDE[i][2] + 1);
    if (own->product->device != 0xFF) { /* other keyboards use the same receivers */
        error = feature(h, NAME, &own->name, answer);
        if (!error)
            error = CALL(h, own->name, 1, answer, 0);
        if (!error && (memcmp(answer, "G915 ", 5) || answer[5] == 'X'))
            error = -ENODEV;
    }
    if (!error)
        error = feature(h, CONTROL, &own->control, answer);
    if (!error)
        error = feature(h, KEYS, &own->keys, answer);
    for (uint8_t page = 0; page < 3 && !error; page++) {
        error = CALL(h, own->keys, 0, answer, 0, page);
        for (int bit = 0; bit < 112 && !error; bit++) {
            int key = page * 112 + bit;
            if (key && key < 255 && answer[2 + bit / 8] >> bit % 8 & 1)
                found += !!(own->place[key] = places[key]);
        }
    }
    h->lights = ROWS * COLUMNS;
    return error ? error : found ? 0 : -EPROTO;
}

static int start(struct hl *h)
{
    h->own.product = find(&h->facts);
    return h->own.product->keyboard ? start_keys(h) : start_zones(h);
}

static int control(struct hl *h, int ours)
{
    uint8_t answer[16];
    if (h->own.product->keyboard)
        return CALL(h, h->own.control, 5, answer, 1, ours ? 3 : 0, ours ? 4 : 0);
    int error = CALL(h, h->own.color, 8, answer, ours ? 1 : 0);
    return error == NO_FUNCTION && h->own.version >= 2 ? 0 : error; /* the G933 has no such function */
}

static int frame_zones(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t answer[16];
    int error = 0;
    for (int zone = 0; zone < h->lights && !error; zone++, rgb += 3)
        if (!old || memcmp(rgb, old + zone * 3, 3))
            error = CALL(h, h->own.color, 3, answer, (uint8_t)zone, h->own.fixed[zone], rgb[0], rgb[1], rgb[2], 2);
    return error;
}

/* ponytail: 4 keys in a report. For one color on many keys, 8081 fn 6 takes 13; worth it if a keyboard without a cable is too slow. */
static int frame_keys(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t list[16] = {0}, answer[16];
    int count = 0, reports = 0, error = 0;
    for (int key = 1; key < 256 && !error; key++) {
        int at = (h->own.place[key] - 1) * 3;
        if (at >= 0 && (!old || memcmp(rgb + at, old + at, 3))) {
            list[count] = (uint8_t)key;
            memcpy(list + count + 1, rgb + at, 3);
            count += 4;
        }
        if (count == 16 || (key == 255 && count)) {
            if (count < 16) {
                memset(list + count, 0, (size_t)(16 - count));
                list[count] = 0xFF;
            }
            error = call(h, h->own.keys, 1, list, 16, answer);
            count = 0;
            reports++;
        }
    }
    return error || !reports ? error : CALL(h, h->own.keys, 7, answer, 0);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = old ? 0 : control(h, 1);
    return error ? error : h->own.product->keyboard ? frame_keys(h, rgb, old) : frame_zones(h, rgb, old);
}

static int release(struct hl *h) { return control(h, 0); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* Logitech gives no limit, but asks for few reports over the air. The whole frame comes again for a device that slept. */
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 5000 * HL_MS,
};
