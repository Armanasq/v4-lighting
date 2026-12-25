/*
 * gigabyte_fusion2: the addressable headers of Gigabyte mainboards with RGB Fusion 2 (ITE chips, USB 048d): D_LED1 and D_LED2 on
 * 5702 and 8297, and up to four on 5711.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Every report is a feature report of 64 bytes with the number cc. What is sent, and nothing else:
 *
 *     cc 60, then read cc                    ask what the controller is: firmware, numbers of lights, order of colors
 *     cc 61, then read cc                    only a 5711: the order of colors of the third and fourth header
 *     cc 34 numbers 3 bytes                  for how many lights each header is set, half a byte each: 0 up to 32, 1 up to 64, 2 up to 256.
 *                                            Only if it is set for fewer than hang on it, and put back at the end
 *     cc 32 headers                          switches the board's own effect off on these headers, a bit each. 00: on again
 *     cc 58, 59, 62 or 63, place, bytes, colors      up to 19 lights of a header. place: 2 bytes, low first, counted in bytes
 *
 * Sources. Gigabyte has no public document about these messages.
 *  OpenRGB a4d6ce27, GigabyteRGBFusion2USBController.cpp by jackun and megadjc (GPL-2.0-or-later), adapted: lines 32 to 54 (numbers of
 *  lights), 105 to 158 and 202 to 228 (answer and order), 419 to 467 (34), 472 to 534 (32), 626 to 698 (colors), and the .h, lines 281 to 313.
 *  Owners lit the headers of a 5711 with that: merge request 2810 and issues 5345, 5787, 6157 and 6177. It is on interface 1 (issue 5618).
 *  liquidctl 292dc561, rgb_fusion2.py, Copyright CaseySJ, Jonas Malaco and contributors (GPL-3.0-or-later), and answers of real
 *  controllers in tests/test_rgb_fusion2.py. Facts only.
 *  github.com/simba77/cougar-rgb 2a980a92, device.cpp lines 109 to 184 (GPL-3.0): the same on a real Z790 board. Facts only.
 *  github.com/a-aerospace/RGBControl 2ded8aec, RGBControl.cs lines 578 to 600 and 708 to 762 (MIT): the same on a real B760M. Facts only.
 *  github.com/aynX-skii/GigabyteRGBController cb7d9982, docs and RgbFusion2.h lines 85 to 92 (GPL-3.0): the
 *  descriptor, and 20 ms between reports, because about 18 of them 1 ms apart hung the chip until the power was cut. The others wait less or not
 *  at all; the careful one is followed. Facts only.
 *
 * Stored: OpenRGB saves only with cc 5e, which is never sent here. Neither is cc 47, "keep": while it is on, the controller answers but ignores new
 * effects (GigabyteRGBController, which switches it off at each start). It can't be asked for, so it could not be put back.
 * After sleep the controller has forgotten what it was told (liquidctl's guide, RGBControl), so it must be opened anew. After a crash it is still set
 * for the raised numbers of lights: what it said before is then taken from hl_recall().
 *
 * Not here: the lights of the board itself, because which board has which is only known from a table, and what they showed before can't be
 * asked for. Refused after the first answer: a controller that can switch to HID LampArray (that standard has a driver of its own), one that
 * is not the board's first, and one whose order of colors makes no sense.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state {
    uint8_t said[3], wanted[3]; /* the numbers of lights as the controller said them, and as this driver needs them. In this order for hl_recall() */
    uint8_t used, order[4][3];  /* headers with lights, a bit each; where red, green and blue go */
};
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 64, HEADERS = 4, MOST = 256, PACKET = 19, NUMBER = 0xCC };
enum { ASK = 0x60, ASK_MORE = 0x61, NUMBERS = 0x34, OWN_OFF = 0x32 };
static const uint8_t COLORS[HEADERS] = {0x58, 0x59, 0x62, 0x63}, BIT[HEADERS] = {0x01, 0x02, 0x08, 0x10}; /* of each header, in 32 */
enum { PRODUCT = 1, WHICH = 2, FIRMWARE = 4, COUNTS = 8, CAN = 11, ORDER = 44, MORE_ORDER = 4, LAMP_ARRAY = 0x02 }; /* places in the answers */

static int headers(const struct hl_facts *f) { return f->product == 0x5711 ? 4 : 2; }

static int fits(const struct hl_facts *f)
{
    int known = f->interface == 1 ? f->product == 0x5711 : f->interface == 0 && (f->product == 0x5702 || f->product == 0x8297);
    return f->vendor == 0x048D && known && hl_declares(f, 0xFF89, 0xCC) &&
           hl_declared(f, 0xB0, NUMBER) == SIZE - 1 && !hl_declares(f, 0x59, 1); /* a LampArray has a driver of its own */
}

static int at_most(int count, int most) { return count < most ? count : most; }

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    size_t used = 2; /* what is behind must be 0 */
    int known = 0, header = 0;
    if (size != SIZE || r[0] != NUMBER || way == HL_OUTPUT)
        return 0;
    if (way == HL_ASK) {
        known = 1;
        used = 1;
    } else if (r[1] == ASK || (r[1] == ASK_MORE && headers(&h->facts) == HEADERS)) {
        known = 1;
    } else if (r[1] == NUMBERS) {
        known = !memcmp(r + 2, h->own.wanted, 3) || !memcmp(r + 2, h->own.said, 3);
        used = 5;
    } else if (r[1] == OWN_OFF) {
        known = !r[2] || r[2] == h->own.used;
        used = 3;
    } else {
        while (header < headers(&h->facts) && r[1] != COLORS[header])
            header++;
        int at = r[2] | r[3] << 8, left = header < headers(&h->facts) ? h->outputs[header] * 3 - at : 0;
        known = left > 0 && at % (PACKET * 3) == 0 && r[4] == at_most(left, PACKET * 3);
        used = 5 + (size_t)at_most(r[4], PACKET * 3);
    }
    while (used < size && !r[used])
        used++;
    return known && used == size;
}

/* A report that is not about colors. */
static int set(struct hl *h, const uint8_t *begins, size_t length)
{
    uint8_t out[SIZE] = {NUMBER};
    memcpy(out + 1, begins, length);
    return hl_send(h, HL_FEATURE, out, sizeof out);
}
#define SET(h, ...) set(h, (const uint8_t[]){__VA_ARGS__}, sizeof (const uint8_t[]){__VA_ARGS__})

/* The board's own effect off on these headers, and on again on the others. The chip needs 50 ms after that. */
static int own_off(struct hl *h, uint8_t headers)
{
    int error = SET(h, OWN_OFF, headers);
    hl_keep(&h->last_report, 50 * HL_MS);
    return error;
}

static int start(struct hl *h)
{
    uint8_t in[SIZE] = {NUMBER}, more[SIZE] = {NUMBER}, before[6];
    int count_of = headers(&h->facts);
    for (int i = 0; i < HL_OUTPUTS; i++) {
        if (h->outputs[i] < 0 || h->outputs[i] > (i < count_of ? MOST : 0))
            return -EINVAL;
        int error = hl_feed(h, h->lights, h->outputs[i], HL_PLUG); /* no figure of Gigabyte found */
        if (error)
            return error;
        h->lights += h->outputs[i];
    }
    if (!h->lights) /* nobody says what hangs on the headers: don't even ask */
        return -ENODATA;
    int error = SET(h, ASK), got = error ? error : hl_ask(h, in, sizeof in);
    if (got != SIZE)
        return got < 0 ? got : -EPROTO;
    if ((in[0] != NUMBER && in[0]) || in[PRODUCT] != 1 || in[WHICH] || in[CAN] & LAMP_ARRAY) /* an 8297 answers with 0 in front */
        return -EOPNOTSUPP;
    h->version = in[FIRMWARE] << 8 | in[FIRMWARE + 1];
    memcpy(h->own.said, in + COUNTS, 3);
    memcpy(h->own.wanted, in + COUNTS, 3);
    if (hl_recall(h, h->own.said, before, sizeof before) && !memcmp(before + 3, in + COUNTS, 3)) /* nobody put them back */
        memcpy(h->own.said, before, 3);
    for (int i = 0; i < count_of; i++) {
        if (i == 2) { /* only now: a controller that is refused for its first answer gets no second question */
            error = SET(h, ASK_MORE);
            got = error ? error : hl_ask(h, more, sizeof more);
            if (got != SIZE)
                return got < 0 ? got : -EPROTO;
        }
        const uint8_t *order = i < 2 ? in + ORDER + 4 * i : more + MORE_ORDER + 4 * (i - 2); /* where blue, green and red go, and 0 */
        uint8_t *wanted = &h->own.wanted[i / 2]; /* half a byte for each */
        int count = h->outputs[i], half = 4 * (i % 2), now = *wanted >> half & 15, needs = count <= 32 ? 0 : count <= 64 ? 1 : 2;
        if (!count)
            continue;
        if (order[0] > 2 || order[1] > 2 || order[2] > 2 || order[3] || (1 << order[0] | 1 << order[1] | 1 << order[2]) != 7)
            return -EOPNOTSUPP;
        for (int color = 0; color < 3; color++)
            h->own.order[i][color] = order[2 - color];
        h->own.used |= BIT[i];
        if (now < needs || now > 4)
            *wanted = (uint8_t)((*wanted & ~(15 << half)) | needs << half);
    }
    return 0;
}

static int numbers(struct hl *h, const uint8_t n[3])
{
    return memcmp(h->own.said, h->own.wanted, 3) ? SET(h, NUMBERS, n[0], n[1], n[2]) : 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = old ? 0 : numbers(h, h->own.wanted);
    if (!old && !error)
        error = own_off(h, h->own.used);
    for (int i = 0; i < headers(&h->facts); i++) {
        int count = h->outputs[i];
        for (int at = 0; at < count && !error && (!old || memcmp(rgb, old, (size_t)count * 3)); at += PACKET) {
            int some = at_most(count - at, PACKET);
            uint8_t out[SIZE] = {NUMBER, COLORS[i], (uint8_t)(at * 3), (uint8_t)(at * 3 >> 8), (uint8_t)(some * 3)};
            for (int byte = 0; byte < some * 3; byte++)
                out[5 + byte / 3 * 3 + h->own.order[i][byte % 3]] = rgb[at * 3 + byte];
            error = hl_send(h, HL_FEATURE, out, sizeof out);
        }
        rgb += count * 3;
        old = old ? old + count * 3 : NULL;
    }
    return error;
}

static int release(struct hl *h)
{
    int error = own_off(h, 0), after = numbers(h, h->own.said);
    return error ? error : after;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 20 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0, /* so two headers of 256, 28 reports, take 0.6 s, and four 1.2 s */
};
