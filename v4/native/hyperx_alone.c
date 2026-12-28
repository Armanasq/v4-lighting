/*
 * hyperx_alone: HyperX microphones, mouse mats and keyboards (USB 0951 and 03f0) whose colors go to an interface that can report nothing.
 * Linux makes no device file for one, so this is only for native/key_light.c. See hid_light.h for the rules that every driver keeps, hid_keys.h for how
 * such an interface is opened, and hid_table.h for how the tables are used.
 *
 * Feature reports of 64 bytes, with a 0 for the report number in front. What is sent, and nothing else:
 *
 *     04 f2 00 00 00 00 00 00 N      the colors of so many reports follow. For the microphones it comes behind the colors, with 1
 *     81 red green blue, again       up to 16 colors
 *
 * All go back to their own light by themselves once nothing comes, so the picture is repeated all the time, and there is nothing to hand back.
 * The microphones can also store colors, with 04 53, 04 02, 04 23 and 08 with aa 55 at the end. None of these is ever sent.
 *
 * The keyboards are also reached through interface 0 by OpenRGB on Linux. That one reports the keys. Here they get their colors on interface 3, as by
 * OpenRGB on Windows, so the interfaces that Linux uses are not touched.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers, the code is our own: HyperXMicrophoneController lines 136 to 212 (Matt Silva), which waits 15 ms
 * after each report; HyperXMousematController lines 62 to 144 (Adam Honse, 25 Oct 2020); and in HyperXKeyboardController
 * HyperXAlloyOriginsController lines 57 to 158 (Adam Honse, 11 Jul 2020), HyperXAlloyElite2Controller lines 53 to 183 (KundaPanda, 2 Apr 2021) and
 * HyperXAlloyOrigins60and65Controller lines 51 to 148 (Derek Huber, 18 Mar 2023), with the places of the keys in their RGBControllers.
 * Where OpenRGB sends the mats what stands behind the end of its list of colors, they get black here. Never tried by this project on a real one.
 */
#include "hid_table.h"

/* The cell of 6 rows x 22 columns that each light shows. */
static const uint8_t ORIGINS[126] = {
    1, 23, 45, 67, 89, 111, 89, 24, 46, 68, 91, 112, 3, 25, 47, 69, 92, 113, 4, 26, 48, 70, 93, DARK, 5, 27, 49, 71, 94, DARK, 6, 28, 50, 72, 95, 117,
    7, 29, 51, 73, 96, DARK, 8, 30, 52, 74, 97, DARK, 9, 31, 53, 75, 98, 121, 10, 32, 54, 76, 99, DARK, 11, 33, 55, 77, 100, 122, 12, 34, 56, 78,
    DARK, DARK, 13, 35, 57, 80, 102, 123, 14, 36, 58, 80, 102, 124, 15, 37, 59, DARK, DARK, 125, 16, 38, 60, DARK, 104, 126, 17, 39, 61, DARK, DARK,
    127, DARK, 40, 62, 84, 106, 129, DARK, 41, 63, 85, 107, DARK, DARK, 42, 64, 86, 108, 130, DARK, 43, 65, DARK, DARK, 109,
};
static const uint8_t ELITE[144] = {
    1, 23, 45, 67, 89, 111, 89, 24, 46, 68, 91, 112, 3, 25, 47, 69, 92, 113, 4, 26, 48, 70, 93, DARK, 5, 27, 49, 71, 94, DARK, 6, 28, 50, 72, 95, 117,
    7, 29, 51, 73, 96, DARK, 8, 30, 52, 74, 97, DARK, 9, 31, 53, 75, 98, 121, 10, 32, 54, 76, 99, 123, 11, 33, 55, 77, 100, 122, 12, 34, 56, 78, DARK,
    DARK, 13, 35, 57, 80, DARK, DARK, 14, 36, 58, 80, 102, 124, 15, 37, 59, DARK, DARK, 125, 16, 38, 60, DARK, 104, 126, 17, 39, 61, DARK, DARK, 127,
    DARK, 40, 62, 84, 106, 129, DARK, 41, 63, 85, 107, DARK, 43, 42, 64, 86, 108, 130, 40, 43, 65, 41, 42, 109, 23, 24, 25, 26, 27, 28, 30, 31, 32,
    33, 34, 35, 37, 38, 39, 40, 41, 43,
};
static const uint8_t SIXTY[71] = {
    DARK, 1, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, DARK, 36, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 67, 68, 69, 70, 71, 72,
    73, 74, 75, 76, 77, 78, DARK, 80, 89, DARK, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, DARK, 102, 111, 112, 113, 117, 117, 117, 121, 123, 124, DARK,
    DARK, DARK, 122,
};
static const uint8_t SIXTY_FIVE[77] = {
    DARK, 1, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, DARK, 36, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 67, 68, 69, 70, 71, 72,
    73, 74, 75, 76, 77, 78, DARK, 80, 89, DARK, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, DARK, 102, 111, 112, 113, 117, 117, 117, 121, DARK, DARK,
    DARK, 122, 38, 59, 39, 61, 104, 125, 126, 127,
};

#define COLOR 0x81, 0, 0, 0
#define FOUR COLOR, COLOR, COLOR, COLOR
#define REPORT(...) .way = HL_FEATURE, .size = 65, .bytes = (const uint8_t[65]){0, __VA_ARGS__}
#define COLORS(number, many, ...) {REPORT(__VA_ARGS__), .spot = in_a_row, .at = 2, .step = 4, .first = number * 16, .count = many}
#define ALL(number) COLORS(number, 16, FOUR, FOUR, FOUR, FOUR)
#define SAYS(reports) {REPORT(4, 0xF2, 0, 0, 0, 0, 0, 0, reports)}

static const struct message MICROPHONE[] = {COLORS(0, 2, COLOR, COLOR), SAYS(1)};
static const struct message MAT[] = {SAYS(2), ALL(0), ALL(1)};
static const struct message ALLOY_ORIGINS[] = {SAYS(9), ALL(0), ALL(1), ALL(2), ALL(3), ALL(4), ALL(5), ALL(6), COLORS(7, 14, FOUR, FOUR, FOUR, COLOR, COLOR), {REPORT(COLOR)}};
static const struct message ALLOY_ELITE[] = {SAYS(0), ALL(0), ALL(1), ALL(2), ALL(3), ALL(4), ALL(5), ALL(6), ALL(7), ALL(8)};
static const struct message ALLOY_60[] = {SAYS(5), ALL(0), ALL(1), ALL(2), ALL(3), COLORS(4, 7, FOUR, COLOR, COLOR, COLOR)};
static const struct message ALLOY_65[] = {SAYS(5), ALL(0), ALL(1), ALL(2), ALL(3), COLORS(4, 13, FOUR, FOUR, FOUR, COLOR)};

#define IDS (const uint32_t[])
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name, .whole = 1, .fades = 1
#define KEYS(name) .lights = sizeof name, .cells = name, .shown = 132
static const struct table ROWS[] = {
    {IDS{0x0951171F, 0x03F00F8B, 0x03F0068C, 0x03F00294, 0x03F0028C, 0x03F0048C, 0x03F00D8B, 0x03F0098C, 0}, 0, .lights = 2, MESSAGES(MICROPHONE), .pause = 15},
    {IDS{0x09511705, 0}, 0, .lights = 20, MESSAGES(MAT), .before = 1},
    {IDS{0x03F00F8D, 0}, 1, 0xFF90, 0xFF00, .lights = 20, MESSAGES(MAT), .before = 1},
    {IDS{0x09511741, 0}, 1, 0xFF90, 0xFF00, .lights = 2, MESSAGES(MAT), .before = 1},
    {IDS{0x095116E5, 0x03F00591, 0}, 3, KEYS(ORIGINS), MESSAGES(ALLOY_ORIGINS), .before = 1},
    {IDS{0x09511711, 0x03F0058F, 0}, 3, KEYS(ELITE), MESSAGES(ALLOY_ELITE), .before = 1},
    {IDS{0x09511734, 0x03F00C8E, 0}, 3, KEYS(SIXTY), MESSAGES(ALLOY_60), .before = 1},
    {IDS{0x03F0038F, 0}, 3, KEYS(SIXTY_FIVE), MESSAGES(ALLOY_65), .before = 1},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release, .alone = 1,
    /* The source repeats a picture after 50 ms, and leaves no pause for the mats and the keyboards. 25 pictures a second: chosen */
    .report_gap = 1 * HL_MS, .frame_gap = 40 * HL_MS, .again = 30 * HL_MS,
};
