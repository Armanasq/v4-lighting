/*
 * few_lights: two monitors and two mice of Cooler Master, Trust and MSI that take their colors in one to seven reports.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes with the report number in front, zeros after them left out. What is sent, and nothing else:
 *
 *     Cooler Master GM27-FQS     output 00 80 07 02 02 00 01, the computer controls the lights; 00 00 07 02 02 01 80 with the first 58 bytes of the
 *     and GM34-CWQ               colors; 00 number with 63 more, number 1 to 5 and 86; 00 80 07 02 02 00 00, the monitor controls them
 *     Cooler Master MM712        output 00 44 81 02, at the opening and at the end; 00 5a 81 02 and 01, the computer's color or the mouse's own light;
 *                                00 5a 81 03 color
 *     Trust GXT 180              feature 03 06 bb aa 2a 00 0a 00 color, 01 for steady, 00, 05 for full brightness
 *     MSI Clutch GM11            feature 00, seven bytes and ff minus their sum: 03 03 0f f2 40; 85 02; 05 02 00 ff; 10 00 18; output 00, seven colors
 *                                that never change, and the one to show as the eighth, d0; feature 05 02 08 07, show the eighth
 *
 * Stored or not: OpenRGB marks the modes of the Trust and the MSI as saved by the device itself, so their families say "keeps": true. The monitors have
 * another command for a picture that stays (10 instead of 07), and the MM712 one that stores (54 81 01). Neither is ever sent, but no source says that the
 * ones here are not stored, so those families say "unknown".
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), the code is our own. Controllers/: CoolerMasterController/CMMonitorController/CMMonitorController.cpp
 * SendDirect and SetSoftwareModeEnabled (Morgan Guimard, 18 Sep 2023), CoolerMasterController/CMMM712Controller/CMMM712Controller.cpp (Chris M,
 * 14 Feb 2021), TrustController/TrustGXT180Controller/TrustGXT180Controller.cpp SetMode (Morgan Guimard, 24 Mar 2022), MSIClutchController/
 * MSIClutchGM11Controller/MSIClutchGM11Controller.cpp SetMode (Anatoly U., 20 Sep 2026), and the detector of each.
 *
 * Not as there: it never gives the monitors and the MM712 their own light back, here that is the end of every use.
 * Not here: the GD160 desk, which speaks like the monitors but is first sent three commands that nobody explains.
 * Never tried by this project on a real one.
 */
#include "hid_table.h"

#define IDS (const uint32_t[])
#define PADDED(size, ...) (const uint8_t[size]){__VA_ARGS__}
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name

/* 47 lights as one row of bytes, cut into pieces of 58 and then 63. `first` is the byte that a piece begins with, `count` how many it has. */
static uint16_t in_pieces(const struct message *m, int light, int color)
{
    int byte = light * 3 + color - m->first;
    return byte >= 0 && byte < m->count ? (uint16_t)(m->at + byte) : 0;
}
#define PIECE(at_, first_, ...) {.way = HL_OUTPUT, .size = 65, .bytes = PADDED(65, 0, __VA_ARGS__), .spot = in_pieces, .at = at_, .first = first_, .count = 65 - at_}
#define CONTROL(computer) PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x80, 7, 2, 2, 0, computer))
static const struct message MONITOR[] = {
    CONTROL(1), PIECE(7, 0, 0, 7, 2, 2, 1, 0x80), PIECE(2, 58, 1), PIECE(2, 121, 2), PIECE(2, 184, 3), PIECE(2, 247, 4), PIECE(2, 310, 5), PIECE(2, 373, 0x86),
};
static const struct message MONITOR_BACK = CONTROL(0);

#define MM712_SAY(...) PLAIN(HL_OUTPUT, 65, PADDED(65, 0, __VA_ARGS__))
static const struct message MM712[] = {
    MM712_SAY(0x44, 0x81, 2), MM712_SAY(0x5A, 0x81, 2), {.way = HL_OUTPUT, .size = 65, .bytes = PADDED(65, 0, 0x5A, 0x81, 3), .spot = in_a_row, .at = 4, .count = 1}};
static const struct message MM712_BACK[] = {MM712_SAY(0x5A, 0x81, 1), MM712_SAY(0x44, 0x81, 2)};

static const struct message GXT180[] = {
    {.way = HL_FEATURE, .size = 64, .bytes = PADDED(64, 3, 6, 0xBB, 0xAA, 0x2A, 0, 0x0A, [11] = 1, [13] = 5), .spot = in_a_row, .at = 8, .count = 1}};

#define GM11_SAY(...) {.way = HL_FEATURE, .size = 9, .bytes = PADDED(9, 0, __VA_ARGS__), .sum = 8, .inverse = 1}
static const struct message GM11[] = {
    GM11_SAY(3, 3, 0x0F, 0xF2, 0x40), GM11_SAY(0x85, 2), GM11_SAY(5, 2, 0, 0xFF), GM11_SAY(0x10, 0, 0x18),
    {.way = HL_OUTPUT, .size = 33, .spot = in_a_row, .at = 22, .count = 1,
     .bytes = PADDED(33, 0, 255, 0, 0, 255, 255, 0, 0, 255, 0, 0, 255, 255, 0, 0, 255, 255, 0, 255, 255, 255, 255, [32] = 0xD0)},
    GM11_SAY(5, 2, 8, 7),
};

static const struct table ROWS[] = {
    {IDS{0x251601BB, 0x251601BF, 0}, 0, 0xFF00, 1, .lights = 47, MESSAGES(MONITOR), .before = 1, .whole = 2, .back = &MONITOR_BACK, .sized = 1},
    {IDS{0x25160169, 0}, 3, 0xFF0A, 2, .lights = 1, MESSAGES(MM712), .before = 2, .back = MM712_BACK, .backs = 2, .sized = 1},
    {IDS{0x145F0248, 0}, 1, 0xFFA0, 1, .lights = 1, MESSAGES(GXT180), .sized = 1},
    {IDS{0x0DB00D11, 0}, 2, 0xFF00, 0xFF00, .lights = 1, MESSAGES(GM11), .before = 4, .whole = 1, .sized = 1},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* The source waits 5 ms after each report of the Clutch and says nothing for the others. */
    .report_gap = 5 * HL_MS, .frame_gap = 100 * HL_MS,
};
