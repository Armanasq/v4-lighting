/*
 * wooting: the keyboards of Wooting with firmware 2 and later (USB 31e3), and the UwU RGB.
 * See hid_light.h for the rules that every driver keeps.
 *
 * There are three forms. The interface itself tells which one, by its usage page and the size of its output report:
 *
 *                             page 1337, 256 bytes      page 1337, 64 bytes           page ff55
 *     feature, 8 bytes        00 d0 da command          the same                      01 d1 da command
 *     output, the colors      00 d0 da 0b 6 x 21        the same in 4 reports         05 d1 da 0b 6 x 21, 2047 bytes
 *
 * A color has 16 bits, low byte first: 5 red, 6 green, 5 blue. The rest of each report is 0. The commands sent, and no others:
 *
 *     21    get ready for colors
 *     20    show the keyboard's own colors again. Also when it is opened: after a program that died its A1 to A3 and Mode keys do nothing until this
 *           or a replug (the SDK's issue 14)
 *
 * The keyboard answers each command, with 256 bytes in one or more reports, or in the last form with one report of any size.
 *
 * This is what the maker's own SDK does: github.com/WootingKb/wooting-rgb-sdk b969abe7, Copyright 2018 Wooting Technologies B.V. (MPL-2.0).
 * Adapted: src/wooting-usb.c lines 21 to 61 (numbers and sizes), 112 to 241 (models), 428 to 494 (forms), 617 to 712 (colors and commands), 714
 * to 765 and 816 to 839 (answers), and src/wooting-rgb-sdk.c lines 83 to 91 (a color) and 106 to 108. wooting-rgb-sdk.h, lines 69 to 79, says of
 * command 20 that it "will restore all the colours to the colours that were originally on the keyboard".
 * The SDK sends 2047 bytes as report 5, though its comment calls that a report of 510 bytes; its code is followed here.
 * OpenRGB a4d6ce27, Controllers/WootingKeyboardController (GPL-2.0-or-later, facts only), agrees on the first two forms and sends the colors of
 * the last one in report 4. It doesn't know the 80HE+ (1410 to 1412), which the SDK lights like the 80HE. The SDK says that 4 is a byte too short. The number of the interface is from OpenRGB's issues 4324 and 5332.
 *
 * Nothing in these functions changes how keys are reported, and no source says that the colors are stored.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { int rows, columns; };
#define HL_STATE
#include "hid_light.h"

enum { ROWS = 6, COLUMNS = 21, LONG = 257, SHORT = 65, NEW = 2047, HEAD = 4, USED = HEAD + ROWS * COLUMNS * 2, COMMAND = 8 };
enum { MAGIC = 0xDA, COLORS = 0x0B, OWN_COLORS = 0x20, READY = 0x21 };

/* The size of its output report, which says the form, or 0. */
static size_t form(const struct hl_facts *f)
{
    if (hl_declares(f, 0xFF55, 1))
        return hl_declared(f, 0x90, 5) >= USED - 1 ? NEW : 0;
    size_t size = hl_declares(f, 0x1337, 1) ? hl_declared(f, 0x90, 0) + 1 : 0;
    return size == LONG || size == SHORT ? size : 0;
}

/* The last digit of the product is 0, 1 or 2: the SDK calls the others alternatives for gamepad drivers. */
static int columns_of(uint16_t product)
{
    static const uint16_t MODELS[][2] = {{0x110, 17}, {0x120, 21}, {0x121, 21}, {0x122, 21}, {0x123, 21}, {0x130, 14},
                                         {0x131, 14}, {0x132, 14}, {0x134, 14}, {0x140, 17}, {0x141, 17}, {0x151, 7}};
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (MODELS[i][0] == product >> 4 && (product & 15) <= 2)
            return MODELS[i][1];
    return 0;
}

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x31E3 && f->interface == 2 && columns_of(f->product) && form(f);
}

static void head(const struct hl *h, uint8_t *out, int command)
{
    int new = form(&h->facts) == NEW;
    out[0] = command == COLORS ? (new ? 5 : 0) : new;
    out[1] = new ? 0xD1 : 0xD0;
    out[2] = MAGIC;
    out[3] = (uint8_t)command;
}

/* Whether these bytes, the ones from `at` of a message, only have colors for lights of this model. The first three are d0 or d1, da and 0b. */
static int only_places(const struct hl *h, const uint8_t *bytes, size_t size, int at)
{
    for (int i = 0; i < (int)size; i++) {
        int place = at + i - (HEAD - 1);
        if (bytes[i] && place >= 0 && (place / (COLUMNS * 2) >= h->own.rows || place % (COLUMNS * 2) / 2 >= h->own.columns))
            return 0;
    }
    return 1;
}

/* Do these bytes look like the beginning of a command? Which of the four small reports it is can't be seen in it, so none of the three that
 * follow may begin like this. */
static int begins_command(const uint8_t *bytes) { return bytes[0] == 0xD0 && bytes[1] == MAGIC; }

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    size_t used = HEAD, all = form(&h->facts);
    uint8_t begins[HEAD];
    if (way == HL_ASK || size != (way == HL_FEATURE ? COMMAND : all))
        return 0;
    head(h, begins, way == HL_FEATURE && r[3] == READY ? READY : way == HL_FEATURE ? OWN_COLORS : COLORS);
    int starts = !memcmp(r, begins, HEAD);
    if (way == HL_OUTPUT && starts && only_places(h, r + 1, size - 1, 0))
        return 1;
    for (int at = SHORT - 1; way == HL_OUTPUT && all == SHORT && !r[0] && !begins_command(r + 1) && at < LONG - 1; at += SHORT - 1) /* one of the three that follow */
        if (only_places(h, r + 1, SHORT - 1, at))
            return 1;
    while (way == HL_FEATURE && used < size && !r[used]) /* what is behind a command must be 0 */
        used++;
    return starts && used == size;
}

static int command(struct hl *h, int what)
{
    uint8_t out[COMMAND] = {0}, in[NEW];
    head(h, out, what);
    int error = hl_send(h, HL_FEATURE, out, sizeof out), left = form(&h->facts) == NEW ? 1 : LONG - 1;
    while (!error && left > 0) {
        int got = hl_answer(h, out, 0, in, sizeof in);
        error = got < 0 ? got : got ? 0 : -EPROTO;
        left -= got;
    }
    return error;
}

static int start(struct hl *h)
{
    h->own.columns = columns_of(h->facts.product);
    h->own.rows = h->own.columns == 7 ? 5 : ROWS;
    h->lights = h->own.rows * h->own.columns;
    return command(h, OWN_COLORS);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t out[NEW] = {0};
    size_t size = form(&h->facts);
    int error = old ? 0 : command(h, READY);
    head(h, out, COLORS);
    for (int i = 0; i < h->lights; i++, rgb += 3) {
        uint8_t *to = out + HEAD + (i / h->own.columns * COLUMNS + i % h->own.columns) * 2;
        int color = (rgb[0] & 0xF8) << 8 | (rgb[1] & 0xFC) << 3 | rgb[2] >> 3;
        to[0] = (uint8_t)color;
        to[1] = (uint8_t)(color >> 8);
    }
    for (size_t at = 0; at < (size == SHORT ? 4 : 1) && !error; at++) {
        uint8_t part[SHORT] = {0};
        memcpy(part + 1, out + 1 + at * (SHORT - 1), SHORT - 1);
        if (at && begins_command(part + 1)) /* a color that is just this gets a 32nd more blue */
            part[2] |= 1;
        error = hl_send(h, HL_OUTPUT, size == SHORT ? part : out, size);
    }
    return error;
}

static int release(struct hl *h) { return command(h, OWN_COLORS); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 1 * HL_MS, .frame_gap = 33 * HL_MS, .again = 0, /* the SDK names no limit */
};
