/*
 * hyperx_planes: HyperX keyboards and mice (USB 0951 and 03f0) that take their colors in feature report 07, with 263 bytes.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes with the report number in front. What is sent, and nothing else:
 *
 *     Alloy Elite RGB        07 16 01 a0 with the red of 106 keys, 02 with their green, 03 with their blue, and 04 with the colors of the
 *                            strip and the media keys
 *     Alloy FPS RGB          the first three of them
 *     Pulsefire Surge        07 14 00 a0, 32 red from 08, green from 28, blue from 48, the logo at 6c
 *     Pulsefire FPS Pro, Core  07 0a, one color, a0 at 08
 *     Pulsefire Raid         07 0a, two colors, a0 at 08
 *
 * OpenRGB calls them direct, repeats them after 50 ms without a change (the Raid after 1 s) and marks all five devices as without saving. The
 * profile and its effect, color and brightness have other numbers (01, 02, 03, 06, 07), which are never sent. A frame is always sent whole.
 * The keyboards and the Raid get it again after half a second without a change, as they fall back without. Nothing shows that the Surge, the
 * FPS Pro and the Core don't store it, so they get it once.
 *
 * Facts from one project, the code is our own:
 * OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/HyperXKeyboardController: HyperXAlloyEliteController.cpp lines 19 to 31, 131 to 180 and
 * 442 to 509, HyperXAlloyFPSController.cpp lines 19 to 27 and 63 to 136 (Adam Honse, 30 Jan 2020); Controllers/HyperXMouseController:
 * HyperXPulsefireSurgeController.cpp lines 110 to 152 (Adam Honse, 25 Jul 2020), HyperXPulsefireFPSProController.cpp lines 55 to 83
 * (Adam Honse, 26 Dec 2020), HyperXPulsefireRaidController.cpp lines 53 to 78 (Morgan Guimard, 6 Apr 2022).
 * Never tried by this project on a real one.
 */
#include "hid_table.h"

/* The cell of 6 rows x 22 columns that each light shows. The Alloy FPS has the first 106. */
static const uint8_t ELITE[128] = {
    1, 23, 45, 67, 89, 111, 14, 35, 11, 32, 54, 76, 98, 123, 80, 125, 3, 24, 46, 68, 89, 112, 15, 12,
    33, 55, 77, 99, 80, 126, 4, 25, 47, 69, 91, 113, 16, 36, 13, 34, 56, 78, 100, 127, 5, 26, 48, 70,
    92, 17, 59, 62, 40, 86, 6, 27, 49, 71, 93, 117, 37, 60, 63, 41, 106, 7, 28, 50, 72, 94, 38, 61,
    64, 42, 107, 8, 29, 51, 73, 95, 39, 102, 43, 108, 9, 30, 52, 74, 96, 121, 57, 124, 84, 65, 129, 10,
    31, 53, 75, 97, 122, 58, 104, 85, 109, 130, 23, 24, 25, 26, 27, 28, 30, 31, 32, 33, 34, 35, 37, 38,
    39, 40, 41, 43, 40, 41, 42, 43,
};

/* Where each key stands in the report of one color. */
static const uint8_t PLACES[106] = {
    0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x1B, 0x1C, 0x1D,
    0x1E, 0x20, 0x21, 0x22, 0x23, 0x24, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x32, 0x33, 0x34, 0x37,
    0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3E, 0x3F, 0x41, 0x44, 0x45, 0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x4F, 0x51, 0x54, 0x55, 0x58,
    0x59, 0x5A, 0x5B, 0x5C, 0x5E, 0x5F, 0x61, 0x64, 0x65, 0x68, 0x69, 0x6A, 0x6B, 0x6C, 0x6E, 0x6F, 0x74, 0x75, 0x78, 0x79, 0x7A, 0x7B,
    0x7C, 0x7D, 0x7E, 0x7F, 0x81, 0x84, 0x85, 0x88, 0x89, 0x8A, 0x8B, 0x8C, 0x8D, 0x8E, 0x8F, 0x91, 0x94, 0x95,
};
/* Where the red, green and blue of the strip and the media keys stand in the report 04. */
static const uint8_t MORE[3][22] = {
    {0x08, 0x48, 0x88, 0x09, 0x89, 0x0A, 0x8A, 0x0B, 0x8B, 0x0C, 0x8C, 0x0D, 0x8D, 0x0E, 0x8F, 0x8E, 0x0F, 0x4F, 0x92, 0x13, 0x93, 0x12},
    {0x29, 0x28, 0x78, 0x19, 0x79, 0x1A, 0x7A, 0x1B, 0x7B, 0x1C, 0x7C, 0x1D, 0x7D, 0x1E, 0x6E, 0x7E, 0x1F, 0x6F, 0x82, 0x23, 0x83, 0x22},
    {0x39, 0x38, 0x68, 0x3A, 0x69, 0x2A, 0x6A, 0x2B, 0x6B, 0x2C, 0x6C, 0x2D, 0x6D, 0x2E, 0x5E, 0x5D, 0x2F, 0x5F, 0x72, 0x33, 0x73, 0x32},
};

#define IDS (const uint32_t[])
#define BYTES(...) .way = HL_FEATURE, .size = 264, .bytes = (const uint8_t[264]){7, __VA_ARGS__}
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name

static uint16_t one_color(const struct message *m, int light, int color) { return light < 106 && color == m->first ? PLACES[light] : 0; }
static uint16_t more(const struct message *m, int light, int color) { (void)m; return light >= 106 ? MORE[color][light - 106] : 0; }
static uint16_t around(const struct message *m, int light, int color)
{
    (void)m;
    return (uint16_t)(light < 32 ? 0x08 + color * 0x20 + light : 0x6C + color);
}

static const struct message ELITE_RGB[] = {
    {BYTES(0x16, 1, 0xA0), .spot = one_color, .first = 0}, {BYTES(0x16, 2, 0xA0), .spot = one_color, .first = 1},
    {BYTES(0x16, 3, 0xA0), .spot = one_color, .first = 2}, {BYTES(0x16, 4, 0xA0), .spot = more},
};
static const struct message SURGE[] = {{BYTES(0x14, 0, 0xA0), .spot = around}};
static const struct message PULSEFIRE[] = {{BYTES(0x0A, [8] = 0xA0), .spot = in_a_row, .at = 2, .step = 3, .count = 1}};
static const struct message RAID[] = {{BYTES(0x0A, [8] = 0xA0), .spot = in_a_row, .at = 2, .step = 3, .count = 2}}; /* wheel, logo */

static const struct table ROWS[] = {
    {IDS{0x095116BE, 0}, 2, 0xFF01, HL_ANY, .lights = 128, .cells = ELITE, .shown = 132, MESSAGES(ELITE_RGB), .whole = 1, .fades = 1},
    {IDS{0x095116DC, 0}, 2, 0xFF01, HL_ANY, .lights = 106, .cells = ELITE, .shown = 132, .messages = ELITE_RGB, .count = 3, .whole = 1, .fades = 1},
    {IDS{0x095116D3, 0x03F00490, 0}, 1, 0xFF01, HL_ANY, .lights = 33, MESSAGES(SURGE), .whole = 1, .once = 1},
    {IDS{0x095116D7, 0x095116DE, 0x03F00D8F, 0}, 1, 0xFF01, HL_ANY, .lights = 1, MESSAGES(PULSEFIRE), .whole = 1, .once = 1},
    {IDS{0x095116E4, 0}, 1, 0xFF01, 1, .lights = 2, MESSAGES(RAID), .whole = 1, .fades = 1},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* OpenRGB waits 10 ms after each report of the Alloy FPS and the Raid, and 5 ms on the Elite. 20 frames a second: chosen. */
    .report_gap = 10 * HL_MS, .frame_gap = 50 * HL_MS, .again = 500 * HL_MS,
};
