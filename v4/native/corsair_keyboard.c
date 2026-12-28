/*
 * corsair_keyboard: the keys of 19 wired Corsair keyboards of the older protocol (USB 1b1c), K55, K65, K68, K70, K95 and Strafe.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 1, and only if it declares the page FFC2 and no keys. Older firmware has its keys there too: such a keyboard is refused.
 * What is sent to the K65 LUX RGB, K65 RGB RAPIDFIRE, K68 RED, K70 LUX, Strafe RGB and RED, output reports of 65 bytes, and nothing else:
 *
 *     00, 07 05 02 00 03               the program sets the lights. They go dark, so this is sent once and not repeated
 *     00, 7f part size 00, values      part 1 and 2 are 60 values of one color, part 3 the last 24, in the keyboard's order
 *     00, 07 28 color 03 end           show them. color is 1 red, 2 green, 3 blue; end is 2 for the last one and else 1
 *     00, 07 04 01                     give back the effect that the keyboard has stored. Twice, 30 ms apart
 *
 * The sources give back only after 07 04 02, which these never get. So the stored effect may return only after replugging.
 *
 * Eleven more, the "mapped" ones, stay dark without two messages that also change what keys do: K55, K65 RGB, K68 RGB, K70 RGB, K70 RGB RAPIDFIRE,
 * K70 RGB MK.2, its SE and Low Profile, Strafe RGB MK.2, K95 RGB and K95 RGB Platinum. For them there is, before the first of the above:
 *
 *     00, 07 04 02                     the program has the special keys. Then 30 ms of rest
 *     00, 07 40 count 00, (key, 80)    what each of the 152 keys does: 80 is typing by itself, as after plugging in. Six reports
 *
 * 07 05 02 00 03 puts that list to use, then 30 ms. The order matters. Without a list, or before one, a K95 Platinum and a Strafe MK.2 typed
 * nothing more until they were replugged (OpenRGB issue 334 and commit 770e4059), and with keys missing in it just those were dead (issues 1347,
 * 2351). So it goes out whole and first, and nobody but the keyboard's own driver gets what is typed: no key has 40, which would report it here
 * as well. Six keys have the action of their own that ckb-next gives them when it leaves the keyboard alone: brightness, Windows lock, MR,
 * M1 to M3. No source says whether they obey it now. 07 04 01 ends all of it, and so does replugging.
 *
 * The colors of the mapped ones: part 3 has 48 values. The K55 has three zones, 00, 07 25 00 00 and 3 x RGB, and nothing more to show them. K65 RGB,
 * K70 RGB and K95 RGB flicker with these colors (ckb-next). They get 3 bits for each, 7 is dark, two in a byte, the first one in the low
 * half: 72 bytes of red, of green, of blue, in parts of 60, 60, 60 and 36, and then 07 27 00 00 D8.
 *
 * From OpenRGB a4d6ce27, Controllers/CorsairPeripheralController/CorsairPeripheralController.cpp lines 19 to 26, 186 to 257, 336 to 415,
 * 499 to 530, 722 to 760 and 855 to 890, and which products in CorsairPeripheralControllerDetect.cpp: by Adam Honse (CalcProgrammer1), 09 Jan 2020,
 * GPL-2.0-or-later. Messages and order as there, code written new.
 * Only facts from OpenLinkHub 4bf0a064, src/devices/k70luxrgb/k70luxrgb.go (Nikola Jurkovic, GPL-3.0 or later): the way back, line 580.
 * Only facts from ckb-next e22eaf2f, src/daemon/led_keyboard.c, device_keyboard.c, device.h, keymap.c and usb.h (the ckb-next developers,
 * GPL-2.0): the pauses, where the lights are, how often to give back, the list of keys and its order, the colors in 3 bits and of the K55, and that
 * a Strafe Red and K68 Red have only the red color. And from
 * ckb-next/corsair-protocol d628c914, 070401.md, 070402.md and 070502.md (CC BY-SA 4.0): what the messages do.
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { REPORT = 65, CELLS = 6 * 22, VALUES = 144, KEYS = 152, LISTS = 6, ZONES = 3, NONE = 255 };
enum speaks { NOBODY, PLAIN, MAPPED, MAPPED_512, MAPPED_ZONES };

/* The cell of the app's keyboard grid, row * 22 + column, whose color each value has, 12 values in a line. Keys that the grid lacks have
 * the color of one beside them: brightness and Windows lock of Pause; stop, previous, play, next of Num / * -; mute of -; the two
 * that only ISO keyboards have, 16 and 114, of left Shift and Enter. */
static const uint8_t CELL[VALUES] = {
    1, 23, 45, 67, 89, 111, 14, 35, 17, 62, NONE, NONE,
    3, 24, 46, 68, 89, 112, 15, NONE, 43, 63, NONE, NONE,
    4, 25, 47, 69, 91, 113, 16, 36, 40, 64, NONE, NONE,
    5, 26, 48, 70, 92, NONE, 17, 59, 41, NONE, NONE, NONE,
    6, 27, 49, 71, 93, 117, 37, 60, 42, 84, NONE, NONE,
    7, 28, 50, 72, 94, NONE, 38, 61, 43, 85, NONE, NONE,
    8, 29, 51, 73, 95, NONE, 39, 102, 40, 86, NONE, NONE,
    9, 30, 52, 74, 96, 121, 57, 124, 41, 106, NONE, NONE,
    10, 31, 53, 75, 97, 122, 58, 104, 42, 107, NONE, NONE,
    11, 32, 54, 76, 98, 123, 80, 125, 43, 108, NONE, NONE,
    12, 33, 55, 77, 99, NONE, 80, 126, 65, 129, NONE, NONE,
    13, 34, 56, 78, 100, 17, NONE, 127, 109, 130, NONE, NONE,
};

/* Does it declare the page FFC2? No source tells the usage on it for every model. */
static int light_page(const struct hl_facts *f)
{
    for (size_t i = 0; i + 3 <= f->size; i++)
        if (!memcmp(f->descriptor + i, "\x06\xC2\xFF", 3))
            return 1;
    return 0;
}

static enum speaks speaks(const struct hl_facts *f)
{
    switch (f->product) {
    case 0x1B20: case 0x1B33: case 0x1B36: case 0x1B37: case 0x1B39: case 0x1B3F: case 0x1B44: case 0x1BA5:
        return PLAIN;
    case 0x1B2D: case 0x1B38: case 0x1B48: case 0x1B49: case 0x1B4F: case 0x1B55: case 0x1B6B:
        return MAPPED;
    case 0x1B11: case 0x1B13: case 0x1B17:
        return MAPPED_512;
    case 0x1B3D:
        return MAPPED_ZONES;
    }
    return NOBODY;
}

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x1B1C && speaks(f) != NOBODY && f->interface == 1 && light_page(f);
}

/* Where the 19 lights of the bar of a K95 Platinum are, from the left: those of the values 144 to 162. */
static const uint8_t BAR[] = {0, 1, 2, 5, 6, 7, 8, 9, 10, 11, 12, 13, 17, 18, 3, 14, 4, 16, 15};

/* The cell of a value, with what only some have: macro keys at the left edge, logos and the profile light above F7, F8 and F2. */
static uint8_t cell(const struct hl *h, int value)
{
    int product = h->facts.product;
    if (product == 0x1B2D && value >= VALUES)
        return value < VALUES + (int)sizeof BAR ? (uint8_t)((BAR[value - VALUES] * 21 + 9) / 18) : NONE;
    if (value >= VALUES)
        return NONE;
    if (product == 0x1B2D && value % 12 == 10 && value < 72)
        return (uint8_t)(value / 12 * 22); /* G1 to G6, one below the other */
    if (product == 0x1B11 && value % 12 == 10 && value < 120)
        return (uint8_t)(value / 12 / 3 * 22); /* G1 to G10, three in a row */
    if (product == 0x1B11 && value % 12 == 11)
        return (uint8_t)(value >= 48 ? (value / 12 + 6) / 3 * 22 : value > 11 ? value / 12 + 2 : 1); /* G11 to G18; MR, M1 to M3 above Esc to F3 */
    if ((product == 0x1B20 || product == 0x1B44) && value == 125)
        return 1; /* a Strafe's, beside Esc */
    if ((product == 0x1B33 || speaks(&h->facts) == MAPPED) && (value == 47 || value == 59 || value == 125))
        return value == 47 ? 9 : value == 59 ? 10 : 4;
    return CELL[value];
}

/* One of the six reports that say what the keys do. */
static void list(int number, uint8_t out[REPORT])
{
    memset(out, 0, REPORT);
    out[1] = 0x07;
    out[2] = 0x40;
    for (int key = number * 30; key < KEYS && key < (number + 1) * 30; key++) {
        out[5 + out[3] * 2] = (uint8_t)key;
        out[6 + out[3]++ * 2] = key == 0x89 ? 1 : key == 0x08 ? 8 : key == 0x0B ? 9 : key == 0x17 ? 10 : key == 0x23 ? 11 : key == 0x2F ? 12 : 0x80;
    }
}

static int zeros(const uint8_t *from, const uint8_t *end)
{
    while (from < end && !*from)
        from++;
    return from == end;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    enum speaks kind = speaks(&h->facts);
    if (way != HL_OUTPUT || size != REPORT || r[0])
        return 0;
    if (r[1] == 0x7F && kind == MAPPED_512) { /* every half byte is 0 to 7 */
        for (int i = 5; i < REPORT; i++)
            if (r[i] & 0x88)
                return 0;
        return r[2] >= 1 && r[2] <= 4 && r[3] == (r[2] < 4 ? 60 : 36) && !r[4] && zeros(r + 5 + r[3], r + REPORT);
    }
    if (r[1] == 0x7F && kind != MAPPED_ZONES) /* every value is a brightness */
        return r[2] >= 1 && r[2] <= 3 && r[3] == (r[2] < 3 ? 60 : kind == PLAIN ? 24 : 48) && !r[4] && zeros(r + 5 + r[3], r + REPORT);
    if (r[1] != 0x07)
        return 0;
    if (r[2] == 0x40 && kind != PLAIN) {
        uint8_t known[REPORT];
        for (int i = 0; i < LISTS; i++) {
            list(i, known);
            if (!memcmp(r, known, REPORT))
                return 1;
        }
        return 0;
    }
    if (r[2] == 0x25)
        return kind == MAPPED_ZONES && !r[3] && !r[4] && zeros(r + 5 + ZONES * 3, r + REPORT);
    if (!zeros(r + 6, r + REPORT))
        return 0;
    return !memcmp(r + 2, "\x05\x02\x00\x03", 4) || !memcmp(r + 2, "\x04\x01\x00\x00", 4) ||
           (kind != PLAIN && !memcmp(r + 2, "\x04\x02\x00\x00", 4)) || (kind == MAPPED_512 && !memcmp(r + 2, "\x27\x00\x00\xD8", 4)) ||
           ((kind == PLAIN || kind == MAPPED) && r[2] == 0x28 && r[3] >= 1 && r[3] <= 3 && r[4] == 3 && r[5] == (r[3] < 3 ? 1 : 2));
}

static int say(struct hl *h, uint8_t a, uint8_t b, uint8_t c, uint8_t d, uint8_t e)
{
    return hl_send(h, HL_OUTPUT, (const uint8_t[REPORT]){0, a, b, c, d, e}, REPORT);
}

static int start(struct hl *h)
{
    h->lights = speaks(&h->facts) == MAPPED_ZONES ? ZONES : CELLS;
    return 0;
}

/* The program sets the lights, and before that, where it must be, the keys are told to go on as they are. */
static int begin(struct hl *h)
{
    int error = 0;
    if (speaks(&h->facts) != PLAIN) {
        hl_keep(&h->last_report, 30 * HL_MS); /* it may have been given back just now */
        error = say(h, 0x07, 0x04, 0x02, 0, 0);
        hl_keep(&h->last_report, 30 * HL_MS);
        for (int i = 0; i < LISTS && !error; i++) {
            uint8_t out[REPORT];
            list(i, out);
            error = hl_send(h, HL_OUTPUT, out, sizeof out);
        }
    }
    if (!error)
        error = say(h, 0x07, 0x05, 0x02, 0, 0x03);
    if (speaks(&h->facts) != PLAIN)
        hl_keep(&h->last_report, 30 * HL_MS);
    return error;
}

static int color(const struct hl *h, const uint8_t *rgb, int value, int which)
{
    uint8_t from = cell(h, value);
    return from == NONE ? 0 : rgb[from * 3 + which];
}

/* In 3 bits: 72 bytes of red, of green and of blue, one after the other. */
static int frame_512(struct hl *h, const uint8_t *rgb)
{
    int error = 0;
    for (int part = 0; part < 4 && !error; part++) {
        uint8_t out[REPORT] = {0, 0x7F, (uint8_t)(part + 1), part < 3 ? 60 : 36};
        for (int i = 0; i < out[3]; i++) {
            int at = part * 60 + i, value = at % 72 * 2;
            out[5 + i] = (uint8_t)((7 - (color(h, rgb, value, at / 72) >> 5)) | (7 - (color(h, rgb, value + 1, at / 72) >> 5)) << 4);
        }
        error = hl_send(h, HL_OUTPUT, out, sizeof out);
    }
    return error ? error : say(h, 0x07, 0x27, 0, 0, 0xD8);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    enum speaks kind = speaks(&h->facts);
    int error = old ? 0 : begin(h);
    if (error)
        return error;
    if (kind == MAPPED_512)
        return frame_512(h, rgb);
    if (kind == MAPPED_ZONES) {
        uint8_t out[REPORT] = {0, 0x07, 0x25};
        memcpy(out + 5, rgb, ZONES * 3);
        return hl_send(h, HL_OUTPUT, out, sizeof out);
    }
    for (int which = 0; which < 3 && !error; which++) {
        for (int part = 0; part < 3 && !error; part++) {
            uint8_t out[REPORT] = {0, 0x7F, (uint8_t)(part + 1), part < 2 ? 60 : kind == PLAIN ? 24 : 48};
            for (int i = 0; i < out[3]; i++)
                out[5 + i] = (uint8_t)color(h, rgb, part * 60 + i, which);
            error = hl_send(h, HL_OUTPUT, out, sizeof out);
        }
        if (!error)
            error = say(h, 0x07, 0x28, (uint8_t)(which + 1), 3, which < 2 ? 1 : 2);
    }
    return error;
}

static int release(struct hl *h)
{
    int error = say(h, 0x07, 0x04, 0x01, 0, 0);
    hl_keep(&h->last_report, 30 * HL_MS);
    return error ? error : say(h, 0x07, 0x04, 0x01, 0, 0);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* ckb-next waits so long at 25 frames a second, and says that it is a guess. OpenRGB doesn't wait.
     * A frame is 12 reports, 30 ms. */
    .report_gap = 5 * HL_MS / 2, .frame_gap = 40 * HL_MS,
};
