/*
 * logitech: Logitech's lights that speak HID++ 2.0 over an interface without keys (USB 046d): headsets, the G560 speakers, a mouse,
 * the G213 keyboard, and what hangs on some of its receivers. See hid_light.h for the rules that every driver keeps.
 *
 * Every report has 20 bytes: 11, the device (FF: itself. Behind a receiver 1, and 7 for the Powerplay mat), the index of a feature,
 * the function and our mark 5, and 16 bytes. What is sent:
 *
 *     feature 0000   fn 0  00 01, 00 05, 80 70, 80 71 or 80 81    which index has it?
 *     feature 0001   fn 1  index                            and is it really this one there?
 *     feature 0005   fn 1  00                               the name of what hangs on the receiver
 *     feature 8070   fn 0  -, fn 1 zone, fn 2 zone effect   how many zones, how many effects each has, and which of them they are
 *                    fn 8  1 or 0                           the lights obey the computer, or the device again
 *                    fn 3  zone effect red green blue 02    its effect "fixed color", at once. Byte 12 is always 0: volatile
 *     feature 8071   fn 5  01 03 04 or 01 00 00             the same as fn 8 above, for keyboards
 *     feature 8081   fn 0  00 page                          which keys have a light
 *                    fn 1  up to 4 times: key red green blue, FF ends a shorter list
 *                    fn 7  zeros                            show what came since the last one. Byte 0 is always 0: volatile
 *
 * An index is used only after feature 0001 said the same: the same bytes at another index can store. A mark is a number of 4 bits, and
 * every one is used by somebody at times; no source names 5 as the one of a program. Linux has 1, logiops 2 and 3, OpenRGB 7, A, E
 * and F, libratbag 8, LGSTrayEx A, Solaar B, Logitech's own C and D (Solaar's list, base.py lines 898 to 908, and each one's code).
 *
 * Nothing is stored: Logitech's own documents say that byte 12 of 8070 fn 3 is 0 for "volatile (RAM)", 1 and 2 also write the EEPROM,
 * that with fn 8 "no memorization is done in EEPROM", and that byte 0 of 8081 fn 7 is 0 for "volatile (RAM)". libratbag stores (1).
 * Byte 12 exists since version 2 of 8070, so an older one (a G935 has 0) is never lit. 8071 has an effect "off" that OpenRGB sends
 * before the keys: what its byte 12 means in version 0, which these keyboards have, no document says. So it is not sent.
 *
 * 8071 fn 5: 1 takes the lights and 2 the dimming from the keyboard. With 1 alone a real G515 took every color and showed none of them
 * (logirgb, after a switch to its "host mode", which is not sent here). So both are needed. After a crash of the app nothing gives
 * them back; probably switching the keyboard off and on does.
 *
 * Radio, behind a receiver: Logitech's x8081 says that every request can make the device miss one of its key reports, and that a
 * request without an answer has to be repeated. The keys come first. They have a slot every ms, so at most 100 reports a second go
 * out (one slot in ten), and no more than 50 a second over a longer time: new colors for every key of a G915 come 1.5 times a second,
 * for a single key 20 times. Logitech gives no number; these two are this project's choice.
 *
 * Only facts were used, no code. They are from:
 *  - Logitech, "hidpp20 public" on Google Drive (named by Solaar and libratbag): x8070_colorledeffect_v7.pdf, x8071_rgbeffects_v4.pdf,
 *    x8081_perkeylighting_v0.pdf, logitech_hidpp_hid_vendor_collection_usages.pdf; and Logitech/cpg-docs f9107a4e, 0x0000-IRoot.rst;
 *    logitech_hidpp_2.0_specification_draft_2012-06-04.pdf (feature 0001, hidden features, answers repeat what was asked)
 *  - OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/LogitechController: LogitechControllerDetect.cpp lines 221 to 375 and 1525 to 1796,
 *    LogitechProtocolCommon.cpp lines 674 to 990 by Chris M (Dr_No), LogitechG933Controller.cpp by Edbgon, based on TheRogueZeta,
 *    LogitechG915Controller.cpp and RGBController_LogitechG915.cpp by Cheerpipe, LogitechHIDPP20Controller.cpp lines 2986 to 3090,
 *    3925 to 4080, 5136 to 5250 (how long a keyboard is busy)
 *  - Solaar e7304c4c (GPL-2.0-or-later), Copyright (C) 2012-2013 Daniel Pavel, 2014-2024 Solaar Contributors: settings_templates.py
 *    lines 3200 to 3390 and 3846 to 4160, rgb_power.py, base.py, and docs/devices with the features of real devices
 *  - libratbag f77322f9 (MIT), Copyright 2015 Benjamin Tissoires, Red Hat, Inc: src/hidpp20.c lines 869 to 1105
 *  - g560-led e09c0133 (MIT), Copyright (c) 2021 Claudio Sanches: g560-led.py, the interface and zones of the G560
 *  - g810-led (GPL-3.0-only), by its authors on GitHub, MatMoul first: src/classes/Keyboard.cpp, setRegion, and OpenRGB's LogitechG213Controller.cpp by
 *    Eric Samuelson: the G213 has zone 0 for all of it and 1 to 5 for its parts. Solaar's list of a real one: feature 8070, version 5, at the index both of them use
 *  - Linux 6.12 drivers/hid/hid-logitech-dj.c (GPL-2.0-only): the description of a receiver's interface, and number 7 for the mat
 *  - logirgb 210216ec (MIT), Copyright (c) 2026 Maurits van der Schee: docs on 8071, what a real G515 shows
 * Never tried by this project on a real one.
 */
#include <stdint.h>
#include <time.h>
enum { ZONES = 16 };
struct hl_state {
    const struct product *product;
    uint8_t set, name, color, control, keys; /* the index of features 0001, 0005, 8070, 8071 and 8081, 0 if not known */
    uint8_t version, zones, fixed[ZONES]; /* of 8070, and which effect of a zone is "fixed color" */
    struct timespec began;               /* the first report of opening, a frame or giving back */
    int64_t limit;                       /* ns, for all of it */
    int reports;                         /* since it began */
    uint8_t place[256];                  /* of a key that the device and the app have: 1 + its place in a frame. Else 0 */
};
#define HL_STATE
#include "hid_light.h"

enum { LONG = 20, MARK = 5, ROWS = 6, COLUMNS = 22, VOLATILE = 2 /* the first version of 8070 with byte 12 */ };
enum { SET = 0x0001, NAME = 0x0005, COLOR = 0x8070, CONTROL = 0x8071, KEYS = 0x8081 };
enum { REFUSED = -EREMOTEIO, NO_FUNCTION = -EOPNOTSUPP }; /* what a device says about a report */

static const struct product {
    uint16_t id;
    uint8_t interface, device, keyboard, first; /* the zone of the first light */
} PRODUCTS[] = {
    {0x0A5B, 3, 0xFF, 0, 0}, {0x0A5C, 3, 0xFF, 0, 0}, {0x0A89, 3, 0xFF, 0, 0}, /* headsets G933, G633, G635 */
    {0x0AB5, 3, 0xFF, 0, 0}, {0x0AFE, 3, 0xFF, 0, 0}, {0x0B1F, 3, 0xFF, 0, 0}, {0x0A78, 2, 0xFF, 0, 0}, /* G733 three times, speakers G560 */
    {0xC088, 2, 0xFF, 0, 0}, {0xC539, 2, 1, 0, 0}, {0xC53A, 2, 7, 0, 0}, /* G Pro Wireless on its cable, receiver of a mouse, Powerplay */
    {0xC336, 1, 0xFF, 0, 1}, /* G213: its keys come over interface 0. Zone 0 is all of it, 1 to 5 are its five parts */
    {0xC33E, 2, 0xFF, 1, 0}, {0xC343, 2, 0xFF, 1, 0}, {0xC541, 2, 1, 1, 0}, {0xC545, 2, 1, 1, 0}, {0xC547, 2, 1, 1, 0}, /* G915 and G915 TKL */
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
        return !function && empty(p, 2) && (wanted == SET || (own->product->keyboard ? wanted == NAME || wanted == CONTROL || wanted == KEYS : wanted == COLOR));
    }
    if (index == own->set)
        return function == 1 && p[0] && empty(p, 1);
    if (index == own->name)
        return function == 1 && empty(p, 0);
    if (index == own->color)
        switch (function) {
        case 0: return empty(p, 0);
        case 1: return p[0] < own->zones && empty(p, 1);
        case 2: return p[0] < own->zones && p[1] <= own->fixed[p[0]] && empty(p, 2);
        case 3: return own->version >= VOLATILE && p[0] >= own->product->first && p[0] < own->product->first + h->lights && p[1] == own->fixed[p[0]] && p[5] == 2 && empty(p, 6);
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

static int radio(const struct hl *h) { return h->own.product->device != 0xFF; }

static void begin(struct hl *h, int64_t limit)
{
    clock_gettime(CLOCK_MONOTONIC, &h->own.began);
    h->own.limit = limit;
    h->own.reports = 0;
}

/* Call a function and wait for its answer: 16 bytes that begin with the first `same` ones of the question, or an error. Reports for
 * others and about what happens on the device pass. No answer: the request was lost, so it is repeated. Busy: again until 250 ms. */
static int call(struct hl *h, uint8_t index, uint8_t function, const uint8_t *p, size_t length, size_t same, uint8_t answer[16])
{
    uint8_t out[LONG] = {0x11, h->own.product->device, index, (uint8_t)(function << 4 | MARK)}, in[64];
    struct timespec first = {0};
    int lost = 0, busy = 0;
    memcpy(out + 4, p, length);
    while (lost < 3 && hl_since(&h->own.began) < h->own.limit) {
        if (busy && hl_since(&first) > 250 * HL_MS)
            return -EBUSY;
        hl_keep(&h->last_report, busy || radio(h) ? 10 * HL_MS : 0);
        int error = hl_send(h, HL_OUTPUT, out, sizeof out);
        if (error)
            return error;
        if (!h->own.reports++)
            h->own.began = h->last_report;
        if (!busy)
            first = h->last_report;
        for (struct timespec sent = h->last_report;;) {
            int got = hl_answer(h, out, 0, in, sizeof in);
            if (got < 0 && got != -ETIMEDOUT)
                return got;
            if (got < 0 || hl_since(&sent) > HL_ANSWER_MS * HL_MS) {
                lost++;
                break;
            }
            if (got < 7 || (in[0] != 0x10 && in[0] != 0x11) || in[1] != out[1])
                continue;
            if (in[2] == index && in[3] == out[3] && !memcmp(in + 4, p, same)) {
                memset(answer, 0, 16);
                memcpy(answer, in + 4, (size_t)(got < LONG ? got : LONG) - 4);
                return 0;
            }
            if ((in[2] == 0xFF || in[2] == 0x8F) && in[3] == index && in[4] == out[3]) {
                if (in[5] != (in[2] == 0xFF ? 8 : 7))
                    return in[2] == 0xFF && in[5] == 7 ? NO_FUNCTION : REFUSED;
                busy = 1;
                break;
            }
        }
    }
    return -ETIMEDOUT;
}
#define CALL(h, index, function, same, answer, ...) \
    call(h, index, function, (const uint8_t[]){__VA_ARGS__}, sizeof((const uint8_t[]){__VA_ARGS__}), same, answer)

/* The index of a feature, if the root and the list of features agree on it. -ENODEV: the device doesn't have it, or hides it. */
static int feature(struct hl *h, uint16_t number, uint8_t *index, uint8_t *version)
{
    enum { HIDDEN = 0x40, INTERNAL = 0x20 }; /* "should not be used by standard user software" */
    uint8_t root[16], listed[16];
    int error = CALL(h, 0, 0, 0, root, (uint8_t)(number >> 8), (uint8_t)number);
    if (error)
        return error;
    if (!root[0] || root[0] == 0xFF || (number == SET && root[0] != 1))
        return -ENODEV;
    if (number == SET)
        h->own.set = root[0];
    error = CALL(h, h->own.set, 1, 0, listed, root[0]);
    if (error)
        return error;
    if ((listed[0] << 8 | listed[1]) != number || listed[2] != root[1])
        return -EPROTO;
    if (root[1] & (HIDDEN | INTERNAL))
        return -ENODEV;
    *index = root[0];
    *version = root[2];
    return 0;
}

static int start_zones(struct hl *h)
{
    struct hl_state *own = &h->own;
    uint8_t answer[16];
    int error = feature(h, COLOR, &own->color, &own->version);
    if (error || own->version < VOLATILE)
        return error ? error : NO_FUNCTION;
    error = CALL(h, own->color, 0, 0, answer, 0);
    if (error == REFUSED && (own->product->id == 0x0AB5 || own->product->id == 0x0AFE)) {
        answer[0] = 2; /* some G733 don't answer this, and have two zones */
        error = 0;
    }
    if (error || !answer[0] || answer[0] > ZONES || (own->product->first && answer[0] < 6))
        return error ? error : -EPROTO;
    own->zones = answer[0];
    for (uint8_t zone = 0; zone < own->zones; zone++) {
        error = CALL(h, own->color, 1, 1, answer, zone);
        for (uint8_t effect = 0, effects = answer[3]; !error; effect++) {
            if (effect == effects)
                return -EPROTO; /* a zone that can't show a fixed color */
            own->fixed[zone] = effect;
            error = CALL(h, own->color, 2, 2, answer, zone, effect);
            if (!error && answer[2] == 0 && answer[3] == 1)
                break;
        }
        if (error)
            return error;
    }
    h->lights = own->zones - own->product->first;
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
            error = CALL(h, own->name, 1, 0, answer, 0);
        if (!error && (memcmp(answer, "G915 ", 5) || answer[5] == 'X'))
            error = -ENODEV;
    }
    if (!error)
        error = feature(h, CONTROL, &own->control, answer);
    if (!error)
        error = feature(h, KEYS, &own->keys, answer);
    for (uint8_t page = 0; page < 3 && !error; page++) {
        error = CALL(h, own->keys, 0, 2, answer, 0, page);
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
    uint8_t version;
    h->own.product = find(&h->facts);
    begin(h, 3000 * HL_MS);
    int error = feature(h, SET, &h->own.set, &version);
    if (!error)
        error = h->own.product->keyboard ? start_keys(h) : start_zones(h);
    h->own.reports = 0; /* these don't delay the first frame */
    return error;
}

static int control(struct hl *h, int ours)
{
    uint8_t answer[16];
    if (h->own.product->keyboard)
        return CALL(h, h->own.control, 5, 0, answer, 1, ours ? 3 : 0, ours ? 4 : 0);
    int error = CALL(h, h->own.color, 8, 0, answer, ours ? 1 : 0);
    return error == NO_FUNCTION ? 0 : error; /* the G933 has no such function */
}

static int frame_zones(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t answer[16];
    int error = 0, first = h->own.product->first;
    for (int zone = 0; zone < h->lights && !error; zone++, rgb += 3)
        if (!old || memcmp(rgb, old + zone * 3, 3))
            error = CALL(h, h->own.color, 3, 0, answer, (uint8_t)(zone + first), h->own.fixed[zone + first], rgb[0], rgb[1], rgb[2], 2);
    return error;
}

/* ponytail: 4 keys in a report. For one color on many keys, 8081 fn 6 takes 13; worth it if a keyboard on radio is too slow. */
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
            error = call(h, h->own.keys, 1, list, 16, 0, answer);
            count = 0;
            reports++;
        }
    }
    return error || !reports ? error : CALL(h, h->own.keys, 7, 0, answer, 0);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    if (radio(h))
        hl_keep(&h->own.began, (h->own.reports > 2 ? h->own.reports * 20 : 50) * HL_MS); /* the core's 50 ms began before this wait */
    begin(h, 2000 * HL_MS);
    int error = old ? 0 : control(h, 1);
    return error ? error : h->own.product->keyboard ? frame_keys(h, rgb, old) : frame_zones(h, rgb, old);
}

static int release(struct hl *h)
{
    begin(h, 1000 * HL_MS);
    int error = control(h, 0);
    while (error == REFUSED && radio(h) && hl_since(&h->own.began) < h->own.limit) { /* it may be asleep */
        hl_keep(&h->last_report, 100 * HL_MS);
        error = control(h, 0);
    }
    return error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* Logitech gives no limit, but asks for few reports over the air. The whole frame comes again, rarely, for a device that slept. */
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 30000 * HL_MS,
};
