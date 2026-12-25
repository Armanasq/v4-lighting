/*
 * coolermaster_mouse: the lights of the Cooler Master mice MM530, MM720 and MM730 (2516:0065, 0141 and 0165).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Every report is an output report of 64 bytes without a number, so 0 is in front. The mouse answers each with 64 bytes that begin with the
 * same two; it also says things nobody asked for (43 01, about the DPI button). What is sent, and nothing else:
 *
 *     41 80                     before the questions. What it does stands nowhere; the maker's program and OpenRGB send it before they read
 *     52 28                     which mode is in use? The answer has it in byte 4
 *     52 a8                     the color of each light in the mode "custom". In the answer from byte 4 on
 *     51 30                     the colors come light by light
 *     51 2c or 51 2b 00 00 b0 .. the settings of the mode "custom": full brightness. 2c is for the MM530
 *     51 28 00 00 b0            use the mode "custom"
 *     51 a8 00 00 9 bytes       its colors: MM530 buttons, logo, wheel; MM720 and MM730 wheel, logo and three times 0
 *     51 28 00 00 mode          at the end, after the colors that were read: the mode that was in use
 *
 * Never sent: 50 55 with 41 01 and 41 00, which stores, and all others, which set buttons and other modes. OpenRGB marks these lights as
 * stored only by its own command for that ("manual save").
 *
 * Adapted from OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/CoolerMasterController/CMMMController: CMMMController.cpp lines 17 to 116, 199 to 215
 * and 297 to 326, .h lines 36 to 78, RGBController_CMMMController.cpp lines 176 to 270, by Chris M (Dr_No), 14 Feb 2021, and Dracrius, 12 Mar 2022.
 * What each byte of an answer is, and that the mouse speaks unasked: PeriHub 809041bf (MIT), docs/protocols/coolermaster-mm.md, from the
 * recordings in OpenRGB's issues 1782 (MM720) and 2305 (MM530). Those issues also have the descriptor of the interface of both mice.
 *
 * Not copied from OpenRGB: it takes whatever comes next for the answer, so a word about the DPI button becomes the mode that is in use, and it
 * never gives the old mode back. Here an answer must begin with its question, and an unknown mode ends it.
 *
 * Not given back: the brightness and speed of the mode "custom", which matter only to a user of that mode, until the mouse is plugged in again.
 * A mouse in the mode "layers" (e0) is not opened, because its way back takes more messages.
 *
 * Not here: the MM711 (0101), for which OpenRGB has switched off the message that selects "custom", and the MM531 (0097), whose lights went dark
 * with these messages (issue 732). After a crash the mouse still shows the last frame: what was there before comes from hl_recall().
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { uint8_t mode, colors[9]; }; /* as they were before */
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 65, CUSTOM = 0xB0, AT = 5, WAIT_MS = 250 };
enum { READY = 0x4180, MODE = 0x5228, COLORS = 0x52A8, USE_ZONES = 0x5130, SETTINGS_5 = 0x512C, SETTINGS_7 = 0x512B, SET_MODE = 0x5128, SET_COLORS = 0x51A8 };
static const uint8_t MODES[] = {0, 1, 2, 3, 4, CUSTOM, 0xFE}; /* one color, breathing, colors, stars, indicator, custom, off */
static const uint8_t CUSTOM_IS[SIZE - AT] = {CUSTOM, 0, 0x20, 0xFF, 0xFF, 0xFF, [12 ... SIZE - AT - 1] = 0xFF}; /* the sixth is the brightness */

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x2516 && (f->product == 0x0065 || f->product == 0x0141 || f->product == 0x0165) && f->interface == 1 &&
           hl_declares(f, 0xFF00, 1) && hl_declared(f, 0x90, 0) == SIZE - 1 && hl_declared(f, 0x80, 0) == SIZE - 1;
}

static int three(const struct hl *h) { return h->facts.product == 0x0065; }

static int settings(const struct hl *h) { return three(h) ? SETTINGS_5 : SETTINGS_7; }

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    int used = 3; /* what is behind must be 0 */
    if (way != HL_OUTPUT || size != SIZE || r[0])
        return 0;
    if ((r[1] << 8 | r[2]) == settings(h))
        return !r[3] && !r[4] && !memcmp(r + AT, CUSTOM_IS, sizeof CUSTOM_IS);
    switch (r[1] << 8 | r[2]) {
    case READY: case MODE: case COLORS: case USE_ZONES:
        break;
    case SET_MODE:
        if (r[3] || r[4] || !memchr(MODES, r[AT], sizeof MODES))
            return 0;
        used = AT + 1;
        break;
    case SET_COLORS:
        if (r[3] || r[4])
            return 0;
        used = AT + (three(h) ? 9 : 6);
        break;
    default:
        return 0;
    }
    while (used < SIZE && !r[used])
        used++;
    return used == SIZE;
}

static int say(struct hl *h, int what, const uint8_t *data, size_t size)
{
    uint8_t out[SIZE] = {0, (uint8_t)(what >> 8), (uint8_t)what};
    if (size)
        memcpy(out + AT, data, size);
    return hl_say(h, out, SIZE, WAIT_MS);
}

/* Ask, and take only what begins with the question. */
static int ask(struct hl *h, int what, uint8_t *to, size_t size)
{
    uint8_t out[SIZE] = {0, (uint8_t)(what >> 8), (uint8_t)what}, in[SIZE - 1];
    hl_drop(h);
    int error = hl_send(h, HL_OUTPUT, out, SIZE), got = error ? error : hl_answer(h, out + 1, 2, in, sizeof in);
    if (got < 0)
        return got;
    if (got != (int)sizeof in)
        return -EPROTO;
    if (size)
        memcpy(to, in + AT - 1, size);
    return 0;
}

static int start(struct hl *h)
{
    struct hl_state before;
    h->lights = three(h) ? 3 : 2;
    int error = ask(h, READY, NULL, 0);
    if (error || (error = ask(h, MODE, &h->own.mode, 1)))
        return error;
    if (!memchr(MODES, h->own.mode, sizeof MODES))
        return -EPROTONOSUPPORT;
    if ((error = ask(h, COLORS, h->own.colors, sizeof h->own.colors)))
        return error;
    if (!three(h))
        memset(h->own.colors + 6, 0, 3); /* OpenRGB sends nothing but 0 there */
    if (hl_recall(h, &h->own, &before, sizeof before) && h->own.mode == CUSTOM)
        hl_take(h, &before);
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t colors[9] = {0};
    int error = 0;
    if (!old)
        error = say(h, USE_ZONES, NULL, 0);
    if (!old && !error)
        error = say(h, settings(h), CUSTOM_IS, sizeof CUSTOM_IS);
    if (!old && !error)
        error = say(h, SET_MODE, (uint8_t[]){CUSTOM}, 1);
    /* the lights are wheel, logo or wheel, buttons, logo as in OpenRGB; on the cable it is wheel, logo or buttons, logo, wheel */
    memcpy(colors + (three(h) ? 6 : 0), rgb, 3);
    memcpy(colors + 3, rgb + (three(h) ? 6 : 3), 3);
    if (three(h))
        memcpy(colors, rgb + 3, 3);
    return error ? error : say(h, SET_COLORS, colors, sizeof colors);
}

static int release(struct hl *h)
{
    int error = say(h, SET_COLORS, h->own.colors, sizeof h->own.colors);
    return error ? error : say(h, SET_MODE, &h->own.mode, 1);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release, .asks = 1,
    .report_gap = 2 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0, /* no source says how fast it may go */
};
