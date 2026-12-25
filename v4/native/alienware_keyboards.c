/*
 * alienware_keyboards: the Alienware AW510K (04f2:1830) and AW410K (04f2:1968), keyboards with a light in every key.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * 64 bytes each, without the report number 0 in front. What is sent for a picture, always all of it:
 *
 *     output   0e 01 00 01 ad 80 10 a5 00 0a 00 00 00 00 00 00 00 01     OpenRGB calls it "initialize"
 *     feature  05 01 51 00, and output 05 01, 10 at 9, 0a 01 02 01       the maker's own program sends both before each of its effects
 *     feature  0e, how many keys, 00 01
 *     output   0e 01 00 number, and four keys: which, 81 00 a5 00 0a, its color, 00 00 00 00 01 00. 27 times
 *
 * Nobody says whether a color is stored, OpenRGB only that it knows of no report to store it. So a picture is never repeated.
 *
 * What OpenRGB does wrong and this driver doesn't: it fills the last report up with as many empty keys as there are too many, instead of
 * as many as are missing. For the 107 lights of the AW410K it then reads keys from behind the end of its list, and sends what is there.
 *
 * Facts from one project and two recordings; the code is our own, but the numbers of the keys are OpenRGB's.
 * OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/AlienwareKeyboardController: AlienwareAW510KController/AlienwareAW510KController.cpp (Mohamad
 * Sallal, 22 May 2021) lines 64 to 330 and RGBController_AlienwareAW510K.cpp lines 53 to 160 and 322 to 373; AlienwareAW410KController (Dominik
 * Mikolajczyk, 23 Oct 2023, "tested on Linux", merge request 2108), the same bytes for other keys; the detector of each: interface 2.
 * Its issue 1208 has recordings of a real AW510K with the maker's program: the descriptor of each interface (2 has no keys, and 64 bytes for
 * input, output and feature), and 05 01 51 with the output report behind it.
 * Never tried by this project on a real one.
 */
#include "hid_table.h"

#define IDS (const uint32_t[])
#define SIZE 65
#define REPORT(way_, pause, ...) {.way = way_, .size = SIZE, .bytes = (const uint8_t[SIZE]){0, __VA_ARGS__}, .rest = pause}
#define KEY(which) which, 0x81, 0, 0xA5, 0, 0x0A, 0, 0, 0, 0, 0, 0, 0, 1, 0
#define KEYS(number, many, a, b, c, d) \
    {.way = HL_OUTPUT, .size = SIZE, .bytes = (const uint8_t[SIZE]){0, 0x0E, 1, 0, number + 1, KEY(a), KEY(b), KEY(c), KEY(d)}, \
     .spot = in_a_row, .at = 11, .step = 15, .first = 4 * number, .count = many}
/* ms of rest behind them: OpenRGB's */
#define KEYBOARD(lights, ...) { \
    REPORT(HL_OUTPUT, 2, 0x0E, 1, 0, 1, 0xAD, 0x80, 0x10, 0xA5, 0, 0x0A, 0, 0, 0, 0, 0, 0, 0, 1), \
    REPORT(HL_FEATURE, 10, 5, 1, 0x51), \
    REPORT(HL_OUTPUT, 20, 5, 1, 0, 0, 0, 0, 0, 0, 0, 0x10, 0x0A, 1, 2, 1), \
    REPORT(HL_FEATURE, 10, 0x0E, lights, 0, 1), \
    KEYS(0, 4, 0xB0, 0x98, 0x90, 0x88), KEYS(1, 4, 0x80, 0x70, 0x68, 0x60), KEYS(2, 4, 0x58, 0x50, 0x48, 0x40), KEYS(3, 4, 0x38, 0x30, 0x28, 0x20), \
    KEYS(4, 4, 0xB1, 0xA1, 0x99, 0x91), KEYS(5, 4, 0x89, 0x81, 0x79, 0x71), KEYS(6, 4, 0x69, 0x61, 0x59, 0x51), KEYS(7, 4, 0x49, 0x39, 0x31, 0x29), \
    KEYS(8, 4, 0x21, 0x19, 0x11, 0x09), KEYS(9, 4, 0x01, 0xB2, 0xA2, 0x9A), KEYS(10, 4, 0x92, 0x8A, 0x82, 0x7A), KEYS(11, 4, 0x72, 0x6A, 0x62, 0x5A), \
    KEYS(12, 4, 0x52, 0x4A, 0x42, 0x32), KEYS(13, 4, 0x2A, 0x22, 0x1A, 0x12), KEYS(14, 4, 0x0A, 0xB3, 0xA3, 0x9B), KEYS(15, 4, 0x93, 0x8B, 0x83, 0x7B), \
    KEYS(16, 4, 0x73, 0x6B, 0x63, 0x5B), KEYS(17, 4, 0x53, 0x43, 0x1B, 0x13), KEYS(18, 4, 0x0B, 0x03, 0xB4, 0xA4), KEYS(19, 4, 0x9C, 0x94, 0x8C, 0x84), \
    KEYS(20, 4, 0x7C, 0x74, 0x6C, 0x64), KEYS(21, 4, 0x5C, 0x4C, 0x2C, 0x1C), KEYS(22, 4, 0x14, 0x0C, 0xB5, 0xAD), KEYS(23, 4, 0xA5, 0x85, 0x65, 0x5D), \
    KEYS(24, 4, 0x55, 0x4D, 0x35, 0x2D), KEYS(25, 4, 0x25, 0x1D, 0x0D, 0x05), KEYS(26, __VA_ARGS__)}

static const struct message AW510K[] = KEYBOARD(106, 2, 0x18, 0x07, 0, 0); /* and mute and the logo */
static const struct message AW410K[] = KEYBOARD(107, 3, 0x18, 0x10, 0x08, 0); /* and mute, quieter and louder */

/* The cell of 6 rows x 22 columns that each light shows: the place of that key in every look (core/layout.py). Mute and what is beside it stand above
 * the number pad, as their numbers say. The logo takes the color of the space bar, under which OpenRGB draws it. */
#define PLACES \
    1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, \
    45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 80, 84, 85, 86, 65, \
    89, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 102, 104, 106, 107, 108, 111, 112, 113, 117, 121, 122, 123, 124, 125, 126, 127, 129, 130, 109
static const uint8_t WITH_LOGO[106] = {PLACES, 18, 117}, WITH_VOLUME[107] = {PLACES, 18, 19, 20};

#define ONLY(product, many, reports, places) \
    {IDS{0x04F20000 | product, 0}, 2, 0xFF00, 1, .lights = many, .cells = places, .shown = 132, .messages = reports, .count = sizeof reports / sizeof *reports, \
     .before = 4, .whole = 1, .once = 1, .sized = 1}
static const struct table ROWS[] = {ONLY(0x1830, 106, AW510K, WITH_LOGO), ONLY(0x1968, 107, AW410K, WITH_VOLUME)};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* Chosen: 2 ms after each report, OpenRGB leaves none, and 5 pictures a second. */
    .report_gap = 2 * HL_MS, .frame_gap = 200 * HL_MS, .again = 1000 * HL_MS,
};
