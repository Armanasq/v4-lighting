/*
 * hyperx_rows: HyperX keyboards and mice (USB 0951 and 03f0) that take their colors in reports of 64 bytes.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes with the report number in front. What is sent, and nothing else:
 *
 *     Alloy Origins Core    00 a2 number 00 length, then the next 60 of 380 bytes: again and again 6 green, 2 empty, 6 green, 2 empty,
 *                           the same of red and the same of blue
 *     Origins 2 65          44 01 04 before each frame; 44 02 number 00, 20 colors
 *     Eve 1800              the same with one report of 10 colors
 *     Pulsefire Dart        00 d2 light 00 08, the color twice, 64 for full brightness, 00 for the speed
 *     Pulsefire Haste (HP)  feature 00 04 f2, 02 at 08, before each frame; feature 00 81, the color, 02 at 08
 *
 * They are live: OpenRGB repeats them on the keyboards and the Haste after 50 ms without a change, and marks those as
 * without saving. The Dart has a report of its own to store (de ff), which is never sent, and OpenRGB repeats nothing there: it has a
 * battery, so neither does this. A frame is always sent whole, and to all but the Dart again after half a second without a change.
 * OpenRGB knows the page of the two mice only. The three keyboards are told by the number of their interface, as in the source,
 * and hid_light.h refuses it if it has keys.
 *
 * Facts from one project, the code is our own:
 * OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/HyperXKeyboardController: HyperXAlloyOriginsCoreController.cpp lines 115 to 191 and the
 * places of the keys in its RGBController (Volodymyr Nazarchuk 28 Apr 2021, Mike White, carlos jordao), HyperXOrigins2_65Controller.cpp
 * lines 51 to 150 (Ricardo Amorim, 28 Mar 2026), HyperXEve1800Controller.cpp lines 64 to 121 (names no author); and
 * Controllers/HyperXMouseController/HyperXPulsefireDartController.cpp lines 55 to 97 (Santeri Pikarinen, 26 Dec 2020),
 * HyperXPulsefireHasteController.cpp lines 51 to 117 (Adam Honse, 19 Aug 2020) and HyperXMouseControllerDetect.cpp line 142.
 *
 * Not here: the other mice, the mats and the keyboards with the reports 04 f2. On Linux OpenRGB reaches them, but for the mat 03f0:0f8d,
 * through the interface with the keys or the movement only. Never tried by this project on a real one.
 */
#include "hid_table.h"

/* The cell of 6 rows x 22 columns that each light shows. */
static const uint8_t CORE[94] = {
    1, 3, 4, 5, 6, 7, 8, 9, 23, 24, 25, 26, 27, 28, 29, 30, 31, 45, 46, 47, 48, 49, 50, 51,
    52, 67, 68, 69, 70, 71, 72, 73, 74, 89, DARK, 91, 92, 93, 94, 95, 96, 111, 112, 113, DARK, 117, DARK, DARK,
    10, 11, 12, 13, 14, 15, 16, 17, 32, 33, 34, 35, 36, 37, 38, 39, 53, 54, 55, 56, 57, 58, 59, 60,
    61, 75, 76, 77, 78, DARK, 80, 97, 98, 99, 100, DARK, 102, 104, 121, 122, 123, 124, 125, 126, 127, DARK,
};
static const uint8_t ORIGINS2[74] = {
    1, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 59, 45, 46, 47, 48, 49, 50, 51, 52, 53,
    54, 55, 56, 57, DARK, 38, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 80, 80, 39, 89, 91, 92,
    93, 94, 95, 96, 97, 98, 99, 100, 102, 104, DARK, 61, 111, 89, 112, 113, DARK, 117, 117, 117, DARK, 121, 122, 125,
    126, 127,
};

#define IDS (const uint32_t[])
#define PADDED(size, ...) (const uint8_t[size]){__VA_ARGS__}
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name

/* Light 0 to 93 of the Core: in groups of 12, of two times 6. `first` is where this report begins in the 380 bytes. */
static uint16_t in_groups(const struct message *m, int light, int color)
{
    int place = light / 12 * 48 + light / 6 % 2 * 8 + light % 6 + (const int[]){16, 0, 32}[color] - m->first;
    return place >= 0 && place < m->count ? (uint16_t)(5 + place) : 0;
}
#define PIECE(number, length) {.way = HL_OUTPUT, .size = 5 + length, .bytes = PADDED(5 + length, 0, 0xA2, number, 0, length), \
                               .spot = in_groups, .first = number * 60, .count = length}
static const struct message ORIGINS_CORE[] = {PIECE(0, 60), PIECE(1, 60), PIECE(2, 60), PIECE(3, 60), PIECE(4, 60), PIECE(5, 60), PIECE(6, 20)};

#define COLORS(number, many) {.way = HL_OUTPUT, .size = 65, .bytes = PADDED(65, 0x44, 2, number), \
                              .spot = in_a_row, .at = 4, .step = 3, .first = number * 20, .count = many}
#define READY PLAIN(HL_OUTPUT, 65, PADDED(65, 0x44, 1, 4))
static const struct message ORIGINS_2[] = {READY, COLORS(0, 20), COLORS(1, 20), COLORS(2, 20), COLORS(3, 14)};
static const struct message EVE[] = {READY, COLORS(0, 10)};

#define ONE(number, light) {.way = HL_OUTPUT, .size = 65, .bytes = PADDED(65, 0, 0xD2, number, 0, 8, [11] = 100), \
                            .spot = in_a_row, .at = 5, .step = 3, .first = light, .count = 1, .twice = 3}
static const struct message DART[] = {ONE(0x10, 0), ONE(0x00, 1)}; /* wheel, logo */

static const struct message HASTE[] = {
    PLAIN(HL_FEATURE, 65, PADDED(65, 0, 4, 0xF2, [8] = 2)),
    {.way = HL_FEATURE, .size = 65, .bytes = PADDED(65, 0, 0x81, [8] = 2), .spot = in_a_row, .at = 2, .step = 3, .count = 1},
};

/* What OpenRGB asks for the layout: the answer has the version and the name of the keyboard. */
static const struct message WHO = PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x10));

static const struct table ROWS[] = {
    {IDS{0x095116E6, 0x03F0098F, 0}, 2, .hello = &WHO, .lights = 94, .cells = CORE, .shown = 132, MESSAGES(ORIGINS_CORE), .whole = 1, .fades = 1},
    {IDS{0x03F00CC2, 0}, 3, .lights = 74, .cells = ORIGINS2, .shown = 132, MESSAGES(ORIGINS_2), .before = 1, .whole = 1},
    {IDS{0x03F008C2, 0}, 2, .lights = 10, MESSAGES(EVE), .before = 1, .whole = 1},
    {IDS{0x095116E1, 0x03F0068E, 0}, 2, 0xFF00, HL_ANY, .lights = 2, MESSAGES(DART), .whole = 1, .once = 1}, /* its receiver */
    {IDS{0x095116E2, 0x03F0088E, 0}, 1, 0xFF13, HL_ANY, .lights = 2, MESSAGES(DART), .whole = 1, .once = 1}, /* its cable */
    {IDS{0x03F00F8F, 0}, 3, 0xFF90, HL_ANY, .lights = 1, MESSAGES(HASTE), .before = 1, .whole = 1},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* 2 ms after each report as the source does it for the Dart, 25 frames a second: chosen, the source gives no limit. */
    .report_gap = 2 * HL_MS, .frame_gap = 40 * HL_MS, .again = 500 * HL_MS,
};
