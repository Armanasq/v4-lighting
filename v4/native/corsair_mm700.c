/*
 * corsair_mm700: the Corsair MM700 RGB and MM700 RGB 3XL mouse mats (USB 1b1c), 3 lights: left, right, logo.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 1 with the page FF42. What is sent, output reports of 65 bytes, and nothing else:
 *
 *     00, 08 02 12                     which product is it? Nothing more is sent if the answer is another one than USB says
 *     00, 08 01 03 00 02               the program sets the lights; 01 instead of 02 gives them back
 *     00, 08 0d 00 01                  open the lights as number 0
 *     00, 08 05 01 00                  close number 0: before the lights are given back, and if a program ended without doing it
 *     00, 08 06 00 09 00 00 00, then   the colors: 3 x red, 3 x green, 3 x blue
 *     00, 08 12                        still here, every 20 s, together with the colors
 *
 * Each has an answer of 64 bytes: 00, the second byte of the question, an error or 0, and what was asked for.
 *
 * From OpenRGB a4d6ce27, Controllers/CorsairPeripheralV2Controller/CorsairPeripheralV2Controller.cpp lines 216 to 243, 295 to 350, 381 to
 * 420 and CorsairPeripheralV2Devices.cpp lines 1869 to 1950: by Chris M (Dr_No), 07 Aug 2022, GPL-2.0-or-later. It uses number 1 and opens
 * it anew for every frame. From OpenLinkHub 4bf0a064, src/devices/mm700/mm700.go lines 98 to 116, 470 to 515 and 1496 to 1512 (Nikola
 * Jurkovic, GPL-3.0 or later): the messages as they are here. Code written new.
 * Only facts from ckb-next e22eaf2f, src/daemon/bragi_common.c lines 169 to 199 and device_bragi.c lines 38 to 45 (the ckb-next developers,
 * GPL-2.0): when to close. And from a record of Corsair's own program with an MM700, in its issue 842: the answers, and all messages but
 * the sign of life and the two that close or give back.
 * Never tried by this project on a real one. For the 3XL there is no record; OpenRGB and OpenLinkHub treat both alike.
 */
#include <stdint.h>
struct hl_state { int open; };
#define HL_STATE
#include "hid_light.h"

enum { REPORT = 65, ANSWER = 64, ZONES = 3, OPEN_ALREADY = 3 };

static const uint8_t WHICH[] = {0x02, 0x12}, PROGRAM[] = {0x01, 0x03, 0, 0x02}, DEVICE[] = {0x01, 0x03, 0, 0x01}, OPEN[] = {0x0D, 0, 0x01},
                     CLOSE[] = {0x05, 0x01, 0}, HERE[] = {0x12}, COLORS[] = {0x06, 0, ZONES * 3, 0, 0, 0};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x1B1C && (f->product == 0x1B9B || f->product == 0x1BC9) && f->interface == 1 && hl_declares(f, 0xFF42, 1);
}

/* Is it this message, followed by `more` bytes of any value and then only zeros? */
static int is(const uint8_t *r, const uint8_t *message, size_t length, size_t more)
{
    for (size_t i = 2 + length + more; i < REPORT; i++)
        if (r[i])
            return 0;
    return !memcmp(r + 2, message, length);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    (void)h;
    return way == HL_OUTPUT && size == REPORT && !r[0] && r[1] == 0x08 &&
           (is(r, WHICH, sizeof WHICH, 0) || is(r, PROGRAM, sizeof PROGRAM, 0) || is(r, DEVICE, sizeof DEVICE, 0) || is(r, OPEN, sizeof OPEN, 0) ||
            is(r, CLOSE, sizeof CLOSE, 0) || is(r, HERE, sizeof HERE, 0) || is(r, COLORS, sizeof COLORS, ZONES * 3));
}

/* Send a message and wait for its answer. Returns what the device says, 0 for good, or a negative error. */
static int say(struct hl *h, const uint8_t *message, size_t length, const uint8_t *colors, uint8_t answer[ANSWER])
{
    uint8_t out[REPORT] = {0, 0x08};
    memcpy(out + 2, message, length);
    if (colors)
        memcpy(out + 2 + length, colors, ZONES * 3);
    int got = hl_send(h, HL_OUTPUT, out, sizeof out);
    if (!got)
        got = hl_answer(h, (const uint8_t[]){0, message[0]}, 2, answer, ANSWER);
    return got < 0 ? got : got < 5 ? -EPROTO : answer[2];
}

static int start(struct hl *h)
{
    uint8_t answer[ANSWER];
    int error = say(h, WHICH, sizeof WHICH, NULL, answer);
    h->lights = ZONES;
    return error < 0 ? error : error || (answer[3] | answer[4] << 8) != h->facts.product ? -ENODEV : 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t answer[ANSWER], colors[ZONES * 3];
    int error = 0;
    for (int i = 0; i < ZONES * 3; i++)
        colors[i % 3 * ZONES + i / 3] = rgb[i];
    if (!old && h->own.open) {
        error = say(h, HERE, sizeof HERE, NULL, answer);
    } else if (!old) {
        error = say(h, PROGRAM, sizeof PROGRAM, NULL, answer);
        if (!error)
            error = say(h, OPEN, sizeof OPEN, NULL, answer);
        if (error == OPEN_ALREADY && !(error = say(h, CLOSE, sizeof CLOSE, NULL, answer)))
            error = say(h, OPEN, sizeof OPEN, NULL, answer);
    }
    if (!error)
        error = say(h, COLORS, sizeof COLORS, colors, answer);
    h->own.open = !error; /* after an error everything from the start */
    return error > 0 ? -EIO : error;
}

static int release(struct hl *h)
{
    uint8_t answer[ANSWER];
    h->own.open = 0;
    say(h, CLOSE, sizeof CLOSE, NULL, answer); /* whatever comes of it: it may not have been open, and the next one must go out */
    int error = say(h, DEVICE, sizeof DEVICE, NULL, answer);
    return error > 0 ? -EIO : error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* OpenLinkHub says that it is still here every 20 s, ckb-next every 50, and OpenRGB repeats the colors every 30. */
    .report_gap = 5 * HL_MS / 2, .frame_gap = 40 * HL_MS, .again = 20000 * HL_MS,
};
