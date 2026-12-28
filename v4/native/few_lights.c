/*
 * few_lights: monitors, mice, a mousepad, a keyboard, a case and graphics cards of several makers that take their colors in one to nine reports.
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
 *     Glorious Model I           feature a1 0c 00 00 00 01 (the first profile), at 16 01 for steady and the color, at 56 brightness 64, the most that both limits of the source allow
 *     AOC AGON AMM700            feature 20 03 02 00 01 00 color, and the rest as the source sends it, which are colors for other effects
 *     ZET Blade Optical          output 04 ae 01 00 00 1c 02 04 ff, 12 x (key, color), nine times; the last one has 8 and ff behind them
 *     AMD Radeon RX 6000         output 00 41 80; for the 6900 also 00 51 9c 01 00 color; 00 51 2c 01 00 00 ff 00 ff ff ff color 00 00 00, then ff to the
 *                                end; 00 51 a0 01 00 00 03 00 00 05 06; 00 51 28 00 00 e0
 *     Gigabyte C300 GLASS        feature 00 01 c8 color 08 01 00; 00 01 c9 01 09 09 01 08 00, steady; 00 01 b6, which the source calls "Ok"
 *
 * Stored or not: OpenRGB marks the modes of the Trust, the MSI, the Glorious, the AOC, the ZET and the case as saved by the device itself, so their families say "keeps": true. The monitors have
 * another command for a picture that stays (10 instead of 07), and the MM712 one that stores (54 81 01). Neither is ever sent, but no source says that the
 * ones here are not stored, so those families say "unknown". So does that of the graphics cards, which OpenRGB marks as not saving.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), the code is our own. Controllers/: CoolerMasterController/CMMonitorController/CMMonitorController.cpp
 * SendDirect and SetSoftwareModeEnabled (Morgan Guimard, 18 Sep 2023), CoolerMasterController/CMMM712Controller/CMMM712Controller.cpp (Chris M,
 * 14 Feb 2021), TrustController/TrustGXT180Controller/TrustGXT180Controller.cpp SetMode (Morgan Guimard, 24 Mar 2022), MSIClutchController/
 * MSIClutchGM11Controller/MSIClutchGM11Controller.cpp SetMode (Anatoly U., 20 Sep 2026), LaviewTechnologyController/LaviewTechnologyController/
 * LaviewTechnologyController.cpp SetMode (Kosta A, 27 Oct 2025), AOCMousematController/AOCMousematController.cpp SendPacket (Adam Honse, 15 Apr 2023),
 * ZETKeyboardController/ZETBladeOpticalController.cpp SetLEDDirect and the keys in its RGBController (Moon_darker, 23 Jan 2022), CoolerMasterController/
 * CMR6000Controller/CMR6000Controller.cpp SendUpdate (Eric Samuelson, 06 Oct 2021), GigabyteAorusPCCaseController/GigabyteAorusPCCaseController.cpp SetMode
 * (Denis Nazarov, 10 Feb 2024), and the detector of each.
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

/* The color for steady, a rainbow's worth of others, and two times 50. */
static const struct message AMM700[] = {
    {.way = HL_FEATURE, .size = 32, .spot = in_a_row, .at = 6, .count = 1,
     .bytes = PADDED(32, 0x20, 3, 2, 0, 1, 0, 0, 0, 0, 255, 0, 0, 255, 0x3F, 0, 255, 255, 0, 0, 255, 0, 0, 0, 255, 0, 255, 255, 255, 0, 255, 50, 50)}};
static const struct message MODEL_I[] = {
    {.way = HL_FEATURE, .size = 64, .bytes = PADDED(64, 0xA1, 0x0C, [5] = 1, [16] = 1, [56] = 64), .spot = in_a_row, .at = 17, .count = 1}};

/* The ZET's 104 keys in the order of its numbers, and the cell of 6 rows x 22 columns that each shows. */
static const uint8_t ZET_CELLS[104] = {
    1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36,
    37, 38, 39, 40, 41, 42, 43, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 67, 68,
    69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 80, 84, 85, 86, 89, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 102, 104, 106, 107, 108,
    109, 111, 112, 113, 117, 121, 122, 123, 124, 125, 126, 127, 129, 130,
};
#define KEYS_12(number, lights_, a, b, c, d, e, f, g, h, i, j, k, l) {.way = HL_OUTPUT, .size = 65, .spot = in_a_row, .at = 10, .step = 4, .first = number * 12, .count = lights_, \
    .bytes = PADDED(65, 4, 0xAE, 1, 0, 0, 0x1C, 2, 4, 0xFF, a, [13] = b, [17] = c, [21] = d, [25] = e, [29] = f, [33] = g, [37] = h, [41] = i, [45] = j, [49] = k, [53] = l)}
static const struct message ZET[] = {
    KEYS_12(0, 12, 128, 130, 131, 132, 133, 134, 135, 136, 137, 138, 139, 140),
    KEYS_12(1, 12, 141, 142, 143, 144, 149, 150, 151, 152, 153, 154, 155, 156),
    KEYS_12(2, 12, 157, 158, 159, 160, 161, 162, 163, 164, 165, 166, 167, 168),
    KEYS_12(3, 12, 169, 170, 171, 172, 173, 174, 175, 176, 177, 178, 179, 180),
    KEYS_12(4, 12, 181, 182, 183, 184, 185, 186, 187, 188, 189, 190, 191, 192),
    KEYS_12(5, 12, 193, 194, 195, 196, 197, 198, 199, 200, 201, 202, 204, 208),
    KEYS_12(6, 12, 209, 210, 212, 214, 215, 216, 217, 218, 219, 220, 221, 222),
    KEYS_12(7, 12, 223, 225, 227, 229, 230, 231, 232, 233, 234, 235, 238, 242),
    KEYS_12(8, 8, 243, 245, 246, 247, 248, 249, 250, 252, 255, 0, 0, 0),
};

/* Direct, whose number 0 is the whole tail of the third one. The 6900 has a second color for some effects, here black. */
#define RADEON_ON PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x41, 0x80))
#define RADEON_SHOW {.way = HL_OUTPUT, .size = 65, .bytes = PADDED(65, 0, 0x51, 0x2C, 1, 0, 0, 255, 0, 255, 255, 255, [17 ... 64] = 255), .spot = in_a_row, .at = 11, .count = 1}, \
    PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x51, 0xA0, 1, 0, 0, 3, 0, 0, 5, 6)), PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x51, 0x28, 0, 0, 0xE0))
static const struct message RADEON_6000[] = {RADEON_ON, RADEON_SHOW};
static const struct message RADEON_6900[] = {RADEON_ON, {.way = HL_OUTPUT, .size = 65, .bytes = PADDED(65, 0, 0x51, 0x9C, 1), .spot = in_a_row, .at = 5, .count = 1}, RADEON_SHOW};
static const struct message C300[] = {
    {.way = HL_FEATURE, .size = 9, .bytes = PADDED(9, 0, 1, 0xC8, 0, 0, 0, 8, 1), .spot = in_a_row, .at = 3, .count = 1},
    PLAIN(HL_FEATURE, 9, PADDED(9, 0, 1, 0xC9, 1, 9, 9, 1, 8)), PLAIN(HL_FEATURE, 9, PADDED(9, 0, 1, 0xB6))};

static const struct table ROWS[] = {
    {IDS{0x251601BB, 0x251601BF, 0}, 0, 0xFF00, 1, .lights = 47, MESSAGES(MONITOR), .before = 1, .whole = 2, .back = &MONITOR_BACK, .sized = 1},
    {IDS{0x25160169, 0}, 3, 0xFF0A, 2, .lights = 1, MESSAGES(MM712), .before = 2, .back = MM712_BACK, .backs = 2, .sized = 1},
    {IDS{0x145F0248, 0}, 1, 0xFFA0, 1, .lights = 1, MESSAGES(GXT180), .sized = 1},
    {IDS{0x0DB00D11, 0}, 2, 0xFF00, 0xFF00, .lights = 1, MESSAGES(GM11), .before = 4, .whole = 1, .sized = 1},
    {IDS{0x39381162, 0}, 1, 0xFF19, 0xFF19, .lights = 1, MESSAGES(AMM700), .sized = 1},
    {IDS{0x22D41503, 0}, 1, 0xFF01, 2, .lights = 1, MESSAGES(MODEL_I), .sized = 1},
    {IDS{0x2EA82125, 0}, 1, 0xFF00, HL_ANY, .lights = 104, .cells = ZET_CELLS, .shown = 132, MESSAGES(ZET), .whole = 1, .slower = 200, .pause = 12, .sized = 1},
    {IDS{0x2516014D, 0}, 1, 0, HL_ANY, .lights = 1, MESSAGES(RADEON_6000), .before = 1, .whole = 1, .slower = 200, .pause = 20, .sized = 1},
    {IDS{0x2516015B, 0}, 1, 0, HL_ANY, .lights = 1, MESSAGES(RADEON_6900), .before = 1, .whole = 1, .slower = 200, .pause = 20, .sized = 1},
    {IDS{0x10447A30, 0}, 0, 0xFF01, 1, .lights = 1, MESSAGES(C300), .sized = 1},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* The source waits 5 ms after each report of the Clutch, 12 after one of the ZET, up to 250 for an answer of a Radeon that it does not look at, and says nothing for the others. */
    .report_gap = 5 * HL_MS, .frame_gap = 100 * HL_MS,
};
