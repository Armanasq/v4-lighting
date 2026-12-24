/*
 * steelseries_apex: the keys of SteelSeries Apex keyboards that take a color for each key (USB 1038).
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the table is used.
 *
 * All of them take one feature report: 00, a number, 112, then 112 times (HID usage of a key, red, green, blue). A keyboard passes
 * over the keys it doesn't have. What is sent, and nothing else:
 *
 *     first kind (1610 1612 1618 161c 1640)       colors 3a in 643 bytes, back to its own effect: output 3b
 *     second kind (1628; 1620, 1634 before 1.19.7) colors 40, 643 bytes or 513 for 1620 and 1634, back: 3b
 *     third kind (1642; 1620, 1634 from 1.19.7)   feature 4b first, colors 40, back: 41
 *     without a cable (1630 1632 1644 1646)       feature 4b first, colors 61, back: 41. On 1610 a 61 is a picture for its display
 *     The third kind and those without a cable have no profiles of their own between 4b and 41. After a crash that lasts until the next
 *     run ends with 41, or until they start again
 *     1620 and 1634 only: output 90, answered by 90 and the version as text. Without a clear answer nothing more is sent
 *
 * From OpenRGB a4d6ce27 (GPL-2.0-or-later, "New driver based on SignalRGB Plugins", Eric Samuelson (edbgon), 05 Jul 2020, Filipe S.
 * (filipesn), 5 Jan 2026), Controllers/SteelSeriesController: SteelSeriesApexController/SteelSeriesApexController.cpp lines 25 to 330,
 * SteelSeriesApexBaseController.h lines 20 to 65 and .cpp (GetVersion), SteelSeriesControllerDetect.cpp lines 543 to 561. The list of
 * keys is its order; the code is our own. PeriHub 809041bf (MIT), docs/protocols/steelseries-apex.md, agrees on 1610, 1612, 1618, 161c
 * and 1634 and says that the colors are not stored. Its recording of a real 1618 shows interface 1 with one vendor collection and no
 * keys; it pads 4b to 512 bytes where OpenRGB sends 64.
 * Not here: 1614. OpenRGB takes any firmware above 1.19.7 for the third kind, but the first kind is known to have 4.16.6.
 * Never tried by this project on a real one. Where the keys sit is the app's own table for a full keyboard, not a measured one.
 */
#include <stdio.h>
#include "hid_table.h"

/* The keys of the report in the order of OpenRGB, and which cell of the app's 6 x 22 keyboard each shows (core/layout.py). */
#define KEYS(K) \
    K(0x04) K(0x05) K(0x06) K(0x07) K(0x08) K(0x09) K(0x0A) K(0x0B) K(0x0C) K(0x0D) K(0x0E) K(0x0F) K(0x10) K(0x11) \
    K(0x12) K(0x13) K(0x14) K(0x15) K(0x16) K(0x17) K(0x18) K(0x19) K(0x1A) K(0x1B) K(0x1C) K(0x1D) K(0x1E) K(0x1F) \
    K(0x20) K(0x21) K(0x22) K(0x23) K(0x24) K(0x25) K(0x26) K(0x27) K(0x28) K(0x29) K(0x2A) K(0x2B) K(0x2C) K(0x2D) \
    K(0x2E) K(0x2F) K(0x30) K(0x32) K(0x33) K(0x34) K(0x35) K(0x36) K(0x37) K(0x38) K(0x39) K(0x3A) K(0x3B) K(0x3C) \
    K(0x3D) K(0x3E) K(0x3F) K(0x40) K(0x41) K(0x42) K(0x43) K(0x44) K(0x45) K(0x46) K(0x47) K(0x48) K(0x49) K(0x4A) \
    K(0x4B) K(0x4C) K(0x4D) K(0x4E) K(0x4F) K(0x50) K(0x51) K(0x52) K(0x64) K(0xE0) K(0xE1) K(0xE2) K(0xE3) K(0xE4) \
    K(0xE5) K(0xE6) K(0xE7) K(0xF0) K(0x31) K(0x87) K(0x88) K(0x89) K(0x8A) K(0x8B) K(0x53) K(0x54) K(0x55) K(0x56) \
    K(0x57) K(0x58) K(0x59) K(0x5A) K(0x5B) K(0x5C) K(0x5D) K(0x5E) K(0x5F) K(0x60) K(0x61) K(0x62) K(0x63) K(0xFB)
static const uint8_t CELLS[112] = {
    68, 95, 93, 70, 48, 71, 72, 73, 53, 74, 75, 76, 97, 96, 54, 55, 46, 49, 69, 50, 52, 94, 47, 92,
    51, 91, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 80, 1, 36, 45, 117, 34, 35, 56, 57, 80, 77, 78,
    23, 98, 99, 100, 67, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 37, 38, 39, 59,
    60, 61, 127, 125, 126, 104, 89, 111, 89, 113, 112, 124, 102, 121, 122, 123, 58, 102, 117, 36, 117, 117, 40, 41,
    42, 43, 65, 109, 106, 107, 108, 84, 85, 86, 62, 63, 64, 129, 130, 17,
};

enum { COUNT = 112, GRID = 132, SMALL = 65, LONG = 643, SHORT = 513 };
#define K(usage) usage, 0, 0, 0,
static const uint8_t FIRST_KIND[LONG] = {0, 0x3A, COUNT, KEYS(K)};
static const uint8_t WIRED[LONG] = {0, 0x40, COUNT, KEYS(K)};
static const uint8_t WIRED_SHORT[SHORT] = {0, 0x40, COUNT, KEYS(K)};
static const uint8_t WIRELESS[LONG] = {0, 0x61, COUNT, KEYS(K)};
static const uint8_t INIT[SMALL] = {0, 0x4B}, OWN[SMALL] = {0, 0x3B}, OWN_NEW[SMALL] = {0, 0x41}, VERSION[SMALL] = {0, 0x90};

#define COLORS(name, length) {.way = HL_FEATURE, .size = length, .bytes = name, .spot = in_a_row, .at = 4, .step = 4, .count = COUNT}
#define START PLAIN(HL_FEATURE, SMALL, INIT)
static const struct message FIRST_COLORS[] = {COLORS(FIRST_KIND, LONG)}, SECOND_COLORS[] = {COLORS(WIRED, LONG)},
                            SECOND_SHORT[] = {COLORS(WIRED_SHORT, SHORT)}, THIRD_COLORS[] = {START, COLORS(WIRED, LONG)},
                            THIRD_SHORT[] = {START, COLORS(WIRED_SHORT, SHORT)}, AIR_COLORS[] = {START, COLORS(WIRELESS, LONG)};
static const struct message BACK = PLAIN(HL_OUTPUT, SMALL, OWN), BACK_NEW = PLAIN(HL_OUTPUT, SMALL, OWN_NEW);
static const struct message ASK = PLAIN(HL_OUTPUT, SMALL, VERSION);

#define KEYBOARD(where) .interface = where, .page = 0xFFC0, .usage = 1, .lights = COUNT, .cells = CELLS, .shown = GRID
#define IDS (const uint32_t[])
static const struct table ROWS[] = {
    {IDS{0x10381610, 0x10381612, 0x10381618, 0x1038161C, 0x10381640, 0}, KEYBOARD(1), .messages = FIRST_COLORS, .count = 1, .back = &BACK},
    {IDS{0x10381628, 0}, KEYBOARD(1), .messages = SECOND_COLORS, .count = 1, .back = &BACK},
    {IDS{0x10381642, 0}, KEYBOARD(1), .messages = THIRD_COLORS, .count = 2, .before = 1, .unsure = 1, .back = &BACK_NEW},
    {IDS{0x10381630, 0x10381632, 0x10381644, 0x10381646, 0}, KEYBOARD(3), .messages = AIR_COLORS, .count = 2, .before = 1, .unsure = 1, .back = &BACK_NEW},
    /* These two stand together: start() takes the second for a new firmware. */
    {IDS{0x10381620, 0x10381634, 0}, KEYBOARD(1), .messages = SECOND_SHORT, .count = 1, .back = &BACK, .question = &ASK},
    {IDS{0x10381620, 0x10381634, 0}, KEYBOARD(1), .messages = THIRD_SHORT, .count = 2, .before = 1, .unsure = 1, .back = &BACK_NEW},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static int start(struct hl *h)
{
    int error = table_start(h);
    if (error || !h->own.table->question)
        return error;
    uint8_t answer[65] = {0};
    int major, minor, patch;
    error = hl_send(h, HL_OUTPUT, VERSION, SMALL);
    int got = error ? error : hl_answer(h, (const uint8_t[]){0x90}, 1, answer, sizeof answer - 1);
    if (got < 0)
        return got;
    /* The text may have zeros in front of it. */
    const char *text = (const char *)answer + 1;
    while (text < (const char *)answer + sizeof answer - 1 && !*text)
        text++;
    if (sscanf(text, "%3d.%3d.%3d", &major, &minor, &patch) != 3 || major < 0 || minor < 0 || patch < 0)
        return -EPROTO;
    h->version = major << 8 | (minor & 255);
    h->own.table += major > 1 || (major == 1 && (minor > 19 || (minor == 19 && patch >= 7)));
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = start, .frame = table_frame, .release = table_release,
    /* No source gives a limit. Chosen: 1 ms between reports, 25 frames a second. */
    .report_gap = HL_MS, .frame_gap = 40 * HL_MS,
};
