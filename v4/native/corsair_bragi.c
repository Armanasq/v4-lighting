/*
 * corsair_bragi: twelve Corsair mice and twenty-three keyboards of the newer protocol, by cable (USB 1b1c). MM700 mats: corsair_mm700.c.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 1 with the page FF42 and without keys. What is sent, output reports as long as the device declares them (64, 128 or 1024 bytes and
 * a 0 in front), and nothing else:
 *
 *     00, 08 02 12                     which product is it? Nothing more is sent if the answer is another one than USB says
 *     00, 08 01 03 00 02               the program sets the lights; 01 instead of 02 gives them back. Replugging does the same
 *     00, 08 0d 01 02                  only mice: open the table of buttons as number 1
 *     00, 08 06 01 N 00 00 00, N x 01  each of its N buttons goes on doing what it does by itself
 *     00, 08 05 01 01                  close it
 *     00, 08 0d H R                    open the lights: number 0 and resource 01, or number 1 and resource 22, by product
 *     00, 08 06 H, length, 00 00, then the colors: resource 01 all red, all green, all blue; resource 22 12 00 and then RGB for each light
 *     00, 08 07 H, then                the rest of them, if one report is too short
 *     00, 08 05 01 H                   close the lights: before they are given back, and if a program ended without doing it
 *     00, 08 12                        still here, every 20 s, together with the colors
 *
 * Each has an answer: 00, the second byte of the question, an error or 0, and what was asked for. OpenRGB says that 07 may have none.
 *
 * Without the table a mouse has only its left button left (OpenRGB issues 1951, 3810, 4843, 4955). So it goes out before the lights are
 * opened, and if the mouse doesn't take it, the lights are given back at once. A keyboard types on without one; Fn, brightness, volume and
 * media keys rest (issues 3151, 4641, 4706, 5269). Its own table (OpenLinkHub, setupKeyAssignment) isn't sent: its values differ by model.
 * Never 08 01 with anything else: that is pointer speed, polling rate, brightness and sleep, some of it stored.
 *
 * From OpenRGB a4d6ce27, Controllers/CorsairPeripheralV2Controller (CorsairPeripheralV2Controller.cpp, -HardwareController.cpp, -Devices.cpp,
 * -ControllerDetect.cpp), by Chris M (Dr_No), GPL-2.0-or-later: interface and page, the messages of the lights, and which light is which:
 * the number is the key's HID usage, but 105 to 112 for Ctrl, Shift, Alt and Windows, left and right, and 122 for Fn.
 * From OpenLinkHub 4bf0a064, src/devices (m55rgbpro, katarpro, katarproxt, harpoonWU, ironclawWU, ironclawSEWU, darkcorergbproseWU, m65rgbultra,
 * m65rgbultraWU, m75, m75WU, scimitar, k57rgbWU, k55pro, k55proXT, k60rgbpro, k60rgbprolp, k65rm, k70core, k70coretkl, k70pmWU, k70pro,
 * k70rgbtklcs, k95platinumXT, k100), by Nikola Jurkovic, GPL-3.0 or later: the table of buttons, how many buttons and lights each has. Code
 * written new. Only facts from ckb-next e22eaf2f, src/daemon/bragi_common.c and device_bragi.c (the ckb-next developers, GPL-2.0): when to close.
 * Never tried by this project on a real one.
 */
struct hl_state { int open; };
#define HL_STATE
#include "hid_light.h"

enum { LONGEST = 1025, SLOTS = 193, KEYS = 130, BUTTONS = 17, OPEN_ALREADY = 3, FULL = 22, TKL = 17, SMALL = 14, ZONES = 1, NONE = 255 };

/* `slots`: how many lights the colors are for. `across`: the columns of a keyboard, ZONES if it has no light for each key, 0 for a mouse, whose
 * lights are those of the colors one by one, and which has `buttons`. */
struct device { uint16_t product; uint8_t slots, resource, across, buttons; };
static const struct device DEVICES[] = {
    {0x1B70, 2, 0x01, 0, 8},        /* M55 RGB PRO */
    {0x1B93, 1, 0x01, 0, 6},        /* Katar Pro */
    {0x1BAC, 1, 0x01, 0, 6},        /* Katar Pro XT */
    {0x1B5E, 2, 0x01, 0, 6},        /* Harpoon Wireless */
    {0x1B4C, 6, 0x01, 0, 10},       /* Ironclaw Wireless */
    {0x2B32, 6, 0x01, 0, 10},       /* Ironclaw Wireless SE */
    {0x1B7E, 12, 0x01, 0, 8},       /* Dark Core RGB Pro SE */
    {0x1B9E, 3, 0x01, 0, 8},        /* M65 RGB Ultra */
    {0x1BB5, 2, 0x01, 0, 8},        /* M65 RGB Ultra Wireless */
    {0x1BF0, 2, 0x01, 0, 8},        /* M75 */
    {0x1BF1, 2, 0x01, 0, 8},        /* M75 Wireless */
    {0x1BE3, 5, 0x01, 0, 17},       /* Scimitar RGB Elite V2 */
    {0x1BA4, 6, 0x01, ZONES, 0},    /* K55 RGB PRO */
    {0x1BA1, 137, 0x01, FULL, 0},   /* K55 RGB PRO XT */
    {0x1B6E, 137, 0x01, FULL, 0},   /* K57 RGB */
    {0x1BA0, 137, 0x01, FULL, 0},   /* K60 RGB PRO */
    {0x1B8D, 123, 0x01, FULL, 0},   /* K60 RGB PRO SE */
    {0x1BAD, 137, 0x01, FULL, 0},   /* K60 RGB PRO Low Profile */
    {0x1BC7, 123, 0x01, TKL, 0},    /* K60 RGB PRO TKL */
    {0x1BED, 123, 0x01, TKL, 0},    /* the same, white */
    {0x1B89, 156, 0x01, FULL, 0},   /* K95 RGB Platinum XT */
    {0x1BAF, 123, 0x22, SMALL, 0},  /* K65 RGB Mini */
    {0x1BB6, 123, 0x22, SMALL, 0},  /* K70 PRO Mini Wireless */
    {0x1BD3, 123, 0x22, SMALL, 0},  /* the same, white */
    {0x1BFD, 123, 0x22, FULL, 0},   /* K70 CORE RGB */
    {0x2B01, 125, 0x22, TKL, 0},    /* K70 CORE RGB TKL */
    {0x1B73, 129, 0x22, TKL, 0},    /* K70 RGB TKL */
    {0x1BB9, 129, 0x22, TKL, 0},    /* K70 RGB TKL Champion Series */
    {0x1BB3, 142, 0x22, FULL, 0},   /* K70 RGB PRO */
    {0x1BC4, 142, 0x22, FULL, 0},   /* K70 RGB PRO, a newer one */
    {0x1BC6, 142, 0x22, FULL, 0},   /* K70 RGB PRO Opto */
    {0x1BD4, 142, 0x22, FULL, 0},   /* K70 PRO OPX, white */
    {0x1B7C, 193, 0x22, FULL, 0},   /* K100 RGB Optical */
    {0x1BC5, 193, 0x22, FULL, 0},   /* the same, newer */
    {0x1B7D, 193, 0x22, FULL, 0},   /* K100 RGB, MX Red */
};

/* The cell of the app's keyboard grid, row * 22 + column, of each light up to 129, ten in a line. Keys that the grid lacks have the color of one
 * beside them: 50 and 100, which only ISO keyboards have, of Enter and left Shift; mute, stop, play, next, previous of * - Num / *; the
 * lights for profile, brightness and Windows lock of F1 to F3. */
static const uint8_t CELL[KEYS] = {
    NONE, NONE, NONE, NONE, 68, 95, 93, 70, 48, 71,
    72, 73, 53, 74, 75, 76, 97, 96, 54, 55,
    46, 49, 69, 50, 52, 94, 47, 92, 51, 91,
    24, 25, 26, 27, 28, 29, 30, 31, 32, 33,
    80, 1, 36, 45, 117, 34, 35, 56, 57, 58,
    80, 77, 78, 23, 98, 99, 100, 67, 3, 4,
    5, 6, 7, 8, 9, 10, 11, 12, 13, 14,
    15, 16, 17, 37, 38, 39, 59, 60, 61, 127,
    125, 126, 104, 40, 41, 42, 43, 65, 109, 106,
    107, 108, 84, 85, 86, 62, 63, 64, 129, 130,
    89, 123, 43, NONE, NONE, 111, 89, 113, 112, 124,
    102, 121, 122, 4, 5, NONE, NONE, NONE, NONE, NONE,
    NONE, NONE, 122, 40, 42, 43, 41, NONE, 3, NONE,
};

static const struct device *device(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof DEVICES / sizeof *DEVICES; i++)
        if (f->vendor == 0x1B1C && f->product == DEVICES[i].product)
            return DEVICES + i;
    return NULL;
}

/* How long its reports are, with the 0 in front. 0 for a length that no source knows. */
static size_t report(const struct hl_facts *f)
{
    size_t size = hl_declared(f, 0x90, 0);
    return size == 64 || size == 128 || size == 1024 ? size + 1 : 0;
}

static int fits(const struct hl_facts *f) { return device(f) && f->interface == 1 && hl_declares(f, 0xFF42, HL_ANY) && report(f); }

/* The light of the app for one of the colors, or NONE. */
static uint8_t light(const struct device *d, int slot)
{
    if (d->across <= ZONES) /* 0 of a K55 is the light for Windows lock */
        return (uint8_t)(d->across && !slot ? NONE : slot - d->across);
    int cell = slot < KEYS ? CELL[slot] : NONE, product = d->product;
    if ((product == 0x1BB6 || product == 0x1BD3) && slot >= 59 && slot <= 85) /* around the keys: 10 above, 4 right, 9 below and 4 left */
        return (uint8_t)(slot < 69 ? (slot - 59) * 13 / 9 : slot < 73 ? (slot - 69) * 4 / 3 * SMALL + 13 : slot < 82 ? 4 * SMALL + 13 - (slot - 73) * 13 / 8 :
                         (4 - (slot - 82) * 4 / 3) * SMALL);
    if (d->across == TKL && (slot == 1 || slot == 3) && d->slots == 129)
        cell = slot == 1 ? 8 : 9; /* the two halves of the logo */
    else if (d->across == TKL && slot >= 123 && slot <= 126)
        cell = slot == 126 ? 4 : slot - 120 + (slot > 123); /* stop, previous, play, next above F1 to F4 */
    else if (d->across == TKL && slot == 102)
        cell = 17;
    else if (d->across == SMALL && slot < 2)
        cell = 117; /* both ends of the space bar */
    else if (d->across == SMALL && slot == 41)
        cell = 23; /* Esc is where others have ` */
    else if (d->slots == 142 && slot >= 131)
        cell = slot == 137 || slot == 138 ? 9 : slot > 139 ? 117 : NONE; /* logo; both ends of the space bar */
    else if (slot >= 131 && slot <= 136)
        cell = (slot - 131) * 22; /* G1 to G6 */
    else if (product == 0x1B89 && slot >= 137)
        cell = ((slot - 137) * 21 + 9) / 18; /* 19 lights along the back */
    else if (d->slots == 193 && slot >= 137) /* the key iCUE; 22 lights along the back, 11 at the left, 11 at the right; dial; logo */
        cell = slot == 137 ? 4 : slot < 160 ? slot - 138 : slot < 171 ? (slot - 160) * 6 / 11 * 22 : slot < 182 ? (slot - 171) * 6 / 11 * 22 + 21 :
               slot < 190 ? 0 : slot - 181;
    if (cell == NONE)
        return NONE;
    int row = cell / 22 - (d->across == SMALL), column = cell % 22 - (d->across != FULL);
    return (uint8_t)(row < 0 || column < 0 || column >= d->across ? NONE : row * d->across + column);
}

static uint8_t handle(const struct device *d) { return d->resource == 0x22; }
static size_t length(const struct device *d) { return d->slots * 3u + (d->resource == 0x22 ? 2 : 0); }

/* Is it 00 08, this message, `more` bytes of any value, and then only zeros? */
static int is(const uint8_t *r, size_t size, const uint8_t *message, size_t count, size_t more)
{
    for (size_t i = 2 + count + more; i < size; i++)
        if (r[i])
            return 0;
    return !r[0] && r[1] == 0x08 && !memcmp(r + 2, message, count);
}

static const uint8_t WHICH[] = {0x02, 0x12}, PROGRAM[] = {0x01, 0x03, 0, 0x02}, DEVICE[] = {0x01, 0x03, 0, 0x01}, HERE[] = {0x12},
                     TABLE[] = {0x0D, 1, 0x02}, TABLE_DONE[] = {0x05, 0x01, 1};

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    const struct device *d = device(&h->facts);
    if (way != HL_OUTPUT || !size || size != report(&h->facts))
        return 0;
    uint8_t open[] = {0x0D, handle(d), d->resource}, close[] = {0x05, 0x01, handle(d)};
    uint8_t colors[] = {0x06, handle(d), (uint8_t)length(d), (uint8_t)(length(d) >> 8), 0, 0, 0x12, 0}, more[] = {0x07, handle(d)};
    uint8_t buttons[6 + BUTTONS] = {0x06, 1, d->buttons};
    memset(buttons + 6, 1, d->buttons);
    size_t head = d->resource == 0x22 ? 8 : 6, whole = head + (d->resource == 0x22 ? length(d) - 2 : length(d));
    if (r[2] == 0x07)
        return whole > size - 2 && is(r, size, more, sizeof more, size - 4); /* only if one report is too short for all */
    return is(r, size, WHICH, sizeof WHICH, 0) || is(r, size, PROGRAM, sizeof PROGRAM, 0) || is(r, size, DEVICE, sizeof DEVICE, 0) ||
           is(r, size, HERE, sizeof HERE, 0) || is(r, size, open, sizeof open, 0) || is(r, size, close, sizeof close, 0) ||
           is(r, size, colors, head, (whole < size - 2 ? whole : size - 2) - head) ||
           (d->buttons && (is(r, size, TABLE, sizeof TABLE, 0) || is(r, size, TABLE_DONE, sizeof TABLE_DONE, 0) ||
                           is(r, size, buttons, 6u + d->buttons, 0)));
}

/* Send a message and wait for its answer. Returns what the device says, 0 for good, or a negative error. */
static int say(struct hl *h, const uint8_t *message, size_t count, uint8_t answer[LONGEST])
{
    uint8_t out[LONGEST] = {0, 0x08};
    size_t size = report(&h->facts);
    memcpy(out + 2, message, count);
    int got = hl_send(h, HL_OUTPUT, out, size);
    if (!got)
        got = hl_answer(h, (const uint8_t[]){0, message[0]}, 2, answer, LONGEST);
    return got < 0 ? got : got < 5 ? -EPROTO : answer[2];
}

static int open_as(struct hl *h, uint8_t number, uint8_t resource)
{
    uint8_t answer[LONGEST];
    const uint8_t open[] = {0x0D, number, resource}, close[] = {0x05, 0x01, number};
    int error = say(h, open, sizeof open, answer);
    if (error == OPEN_ALREADY && !(error = say(h, close, sizeof close, answer)))
        error = say(h, open, sizeof open, answer);
    return error;
}

static int start(struct hl *h)
{
    const struct device *d = device(&h->facts);
    uint8_t answer[LONGEST];
    int error = say(h, WHICH, sizeof WHICH, answer);
    h->lights = d->across == FULL || d->across == TKL ? d->across * 6 : d->across == SMALL ? SMALL * 5 : d->slots - d->across;
    return error < 0 ? error : error || (answer[3] | answer[4] << 8) != d->product ? -ENODEV : 0;
}

/* The program takes the lights, and the buttons stay as they are, or the lights are given back. */
static int begin(struct hl *h, const struct device *d)
{
    uint8_t answer[LONGEST], table[6 + BUTTONS] = {0x06, 1, d->buttons};
    memset(table + 6, 1, d->buttons);
    int error = say(h, PROGRAM, sizeof PROGRAM, answer);
    if (!error && d->buttons) {
        error = open_as(h, TABLE[1], TABLE[2]);
        if (!error)
            error = say(h, table, 6u + d->buttons, answer);
        if (!error)
            error = say(h, TABLE_DONE, sizeof TABLE_DONE, answer);
    }
    if (!error)
        error = open_as(h, handle(d), d->resource);
    if (error)
        say(h, DEVICE, sizeof DEVICE, answer);
    return error;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    const struct device *d = device(&h->facts);
    size_t size = report(&h->facts), total = length(d), sent;
    uint8_t answer[LONGEST], message[8 + 2 + SLOTS * 3] = {0x06, handle(d), (uint8_t)total, (uint8_t)(total >> 8)}, *colors = message + 6;
    int error = 0, triples = d->resource == 0x22;
    if (triples) {
        *colors = 0x12;
        colors += 2;
    }
    for (int slot = 0; slot < d->slots; slot++)
        for (int color = 0, from = light(d, slot); color < 3 && from != NONE; color++)
            colors[triples ? slot * 3 + color : color * d->slots + slot] = rgb[from * 3 + color];
    if (!old)
        error = h->own.open ? say(h, HERE, sizeof HERE, answer) : begin(h, d);
    h->own.open = 0; /* after an error everything from the start */
    sent = 6 + total < size - 2 ? 6 + total : size - 2;
    if (!error)
        error = say(h, message, sent, answer);
    if (!error)
        h->unheard = 0;
    for (size_t now; !error && sent < 6 + total; sent += now) {
        uint8_t out[LONGEST] = {0, 0x08, 0x07, handle(d)};
        now = 6 + total - sent < size - 4 ? 6 + total - sent : size - 4;
        memcpy(out + 4, message + sent, now);
        error = hl_say(h, out, size, 5);
    }
    h->own.open = !error;
    return error > 0 ? -EIO : error;
}

static int release(struct hl *h)
{
    uint8_t answer[LONGEST], close[] = {0x05, 0x01, handle(device(&h->facts))};
    h->own.open = 0;
    say(h, close, sizeof close, answer); /* whatever comes of it: it may not have been open, and the next one must go out */
    int error = say(h, DEVICE, sizeof DEVICE, answer);
    return error > 0 ? -EIO : error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* OpenLinkHub says that it is still here every 20 s, ckb-next every 50. */
    .report_gap = 5 * HL_MS / 2, .frame_gap = 40 * HL_MS, .again = 20000 * HL_MS,
};
