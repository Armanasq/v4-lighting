/*
 * corsair_keyboard: the keys of eight wired Corsair keyboards of the older protocol (USB 1b1c), K65, K68, K70 and Strafe.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 1, and only if it declares the page FFC2 and no keys. Older firmware has its keys there too: such a keyboard is refused.
 * What is sent, output reports of 65 bytes, and nothing else:
 *
 *     00, 07 05 02 00 03               the program sets the lights. They go dark, so this is sent once and not repeated
 *     00, 7f part size 00, values      part 1 and 2 are 60 values of one color, part 3 the last 24, in the keyboard's order
 *     00, 07 28 color 03 end           show them. color is 1 red, 2 green, 3 blue; end is 2 for the last one and else 1
 *     00, 07 04 01                     give back the effect that the keyboard has stored. Twice, 30 ms apart
 *
 * The sources give back only after 07 04 02, which is never sent here. So the stored effect may return only after replugging.
 *
 * Never 07 04 02 or 07 40, which others send too: they change what keys do. The K55, K68 RGB, K95 Platinum, K70 MK.2 and Strafe MK.2
 * light up only with them, so they are not here. Nor are the K65 RGB (1b17), K70 RGB (1b13) and K95 RGB (1b11): ckb-next saw them
 * flicker with these colors. Its own for them, 07 27 with 9 bits, no source sends without changing the keys first.
 *
 * From OpenRGB a4d6ce27, Controllers/CorsairPeripheralController/CorsairPeripheralController.cpp lines 19 to 26, 186 to 257, 336 to 415,
 * 722 to 760 and 855 to 890, and which products in CorsairPeripheralControllerDetect.cpp: by Adam Honse (CalcProgrammer1), 09 Jan 2020,
 * GPL-2.0-or-later. Messages and order as there, code written new.
 * Only facts from OpenLinkHub 4bf0a064, src/devices/k70luxrgb/k70luxrgb.go (Nikola Jurkovic, GPL-3.0 or later): the way back, line 580.
 * Only facts from ckb-next e22eaf2f, src/daemon/led_keyboard.c, device_keyboard.c, keymap.c and usb.h (the ckb-next developers, GPL-2.0): the
 * pauses, where the lights are, how often to give back, and that a Strafe Red and K68 Red have only the red color. And from
 * ckb-next/corsair-protocol d628c914, 070401.md, 070402.md and 070502.md (CC BY-SA 4.0): what the messages do.
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { REPORT = 65, CELLS = 6 * 22, VALUES = 144, NONE = 255 };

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

static int fits(const struct hl_facts *f)
{
    static const uint16_t PRODUCTS[] = {0x1B20, 0x1B33, 0x1B36, 0x1B37, 0x1B39, 0x1B3F, 0x1B44, 0x1BA5};
    for (size_t i = 0; i < sizeof PRODUCTS / sizeof *PRODUCTS; i++)
        if (f->vendor == 0x1B1C && f->product == PRODUCTS[i] && f->interface == 1)
            return light_page(f);
    return 0;
}

/* The cell of a value, with the logos and the profile light that only some have: those of the K70 LUX RGB are above F7, F8 and F2. */
static uint8_t cell(const struct hl *h, int value)
{
    if (h->facts.product == 0x1B33 && (value == 47 || value == 59 || value == 125))
        return value == 47 ? 9 : value == 59 ? 10 : 4;
    if ((h->facts.product == 0x1B20 || h->facts.product == 0x1B44) && value == 125)
        return 1; /* a Strafe's, beside Esc */
    return CELL[value];
}

static int zeros(const uint8_t *from, const uint8_t *end)
{
    while (from < end && !*from)
        from++;
    return from == end;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    (void)h;
    if (way != HL_OUTPUT || size != REPORT || r[0])
        return 0;
    if (r[1] == 0x7F) /* every value is a brightness */
        return r[2] >= 1 && r[2] <= 3 && r[3] == (r[2] < 3 ? 60 : 24) && !r[4] && zeros(r + 5 + r[3], r + REPORT);
    if (r[1] != 0x07 || !zeros(r + 6, r + REPORT))
        return 0;
    return !memcmp(r + 2, "\x05\x02\x00\x03", 4) || !memcmp(r + 2, "\x04\x01\x00\x00", 4) ||
           (r[2] == 0x28 && r[3] >= 1 && r[3] <= 3 && r[4] == 3 && r[5] == (r[3] < 3 ? 1 : 2));
}

static int say(struct hl *h, uint8_t a, uint8_t b, uint8_t c, uint8_t d, uint8_t e)
{
    return hl_send(h, HL_OUTPUT, (const uint8_t[REPORT]){0, a, b, c, d, e}, REPORT);
}

static int start(struct hl *h)
{
    h->lights = CELLS;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = old ? 0 : say(h, 0x07, 0x05, 0x02, 0, 0x03);
    for (int color = 0; color < 3 && !error; color++) {
        for (int part = 0; part < 3 && !error; part++) {
            uint8_t out[REPORT] = {0, 0x7F, (uint8_t)(part + 1), part < 2 ? 60 : 24};
            for (int i = 0; i < out[3]; i++) {
                uint8_t from = cell(h, part * 60 + i);
                out[5 + i] = from == NONE ? 0 : rgb[from * 3 + color];
            }
            error = hl_send(h, HL_OUTPUT, out, sizeof out);
        }
        if (!error)
            error = say(h, 0x07, 0x28, (uint8_t)(color + 1), 3, color < 2 ? 1 : 2);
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
