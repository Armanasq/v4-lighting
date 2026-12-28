/*
 * small_makers: nine keyboards and pads of smaller makers, each with a few fixed reports for its colors.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes with the report number in front. What is sent, and nothing else:
 *
 *     Dark Project KD3B V2     08 07 00 00 00, red from byte 5, green from 107; 08 07 00 01 00, blue from byte 5
 *     Thermaltake Poseidon Z   feature 07 0e 01 01, red at the key's number, green 128 later; feature 07 0e 01 02, blue
 *     XPG Summoner             07 ea before the first frame; 07 a3 08 00 half 00, then 64 lights of 4 bytes: 64, color
 *     Fnatic Streak, mini      00 0f length(3) offset(3), 57 of the bytes 0f 03 and then the colors of all lights
 *     Fnatic Streak65          00 0f 15 and five 0, 0f 03, sixteen ff, one color for all keys: the same with a length of 21
 *     Anne Pro 2               00 7b 10 41 5number length 00 00 7d 20 03 ff 02, 51 of 210 bytes with the colors
 *                              at the opening 00 7b 12 31 00 02 00 00 7d 01 03, a question for its versions
 *     GaiZhongGai              00 10 to 13, 21 lights in the order green, red, blue; 00 ff gives it back its own effect
 *                              at the opening 00 20, a question for its first colors
 *     Cougar 700K EVO          00 14 2c 0b 00 ff 64 00 part, 14 x (key, color)
 *
 * Do they keep it? Not known for Dark Project and XPG, where the only word is OpenRGB's, which marks both as without saving. The others no.
 * Anne Pro 2: the maker's own program calls 20 03 a preview, 20 02 is the one that stays, and Annemone says that the colors are lost without
 * power. GaiZhongGai: the firmware has a command back to its "offline effects". Fnatic: falls back to its profile without reports, so a frame
 * is repeated every half second. Cougar has a report of its own to store (12), which is never sent. OpenRGB marks the effects of the Poseidon
 * as stored by themselves, its direct colors not.
 *
 * Told apart by number, interface and the exact size of every report in the descriptor. hid_light.h refuses an interface with keys. 04d9:8008 and
 * 04d9:8009 are an Anne Pro 2 in its firmware update mode (AnnePro2-Tools, src/annepro2.rs lines 4 to 7 and 65): OpenRGB sends them colors,
 * here they are in products/shared.json and get nothing.
 * A stranger with the same number, page and size, like a boot loader, answers nothing to the questions above and gets no color. For the Fnatic
 * (OpenRGB, leddy, SignalRGB's plugins) and the Cougar (OpenRGB) no source reads anything or has a page or size that is not the commonest
 * one, FF00 with 64 bytes, so a stranger there would get colors.
 *
 * Adapted from OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/:
 * DarkProject/DarkProjectKeyboardController.cpp lines 17 to 104 (Chris M, 8 Apr 2022; its report descriptor is in issue 2292),
 * ThermaltakePoseidonZRGBController/ThermaltakePoseidonZRGBController.cpp SetLEDsDirect and keys[] (Adam Honse, 25 Dec 2019),
 * XPGSummonerKeyboardController/XPGSummonerController.cpp and the matrix in its RGBController (Erick Granados),
 * FnaticStreakController/FnaticStreakController.cpp SendRequest and SendRGBToDevice, based on the project leddy by Hanna Czenczek,
 * AnnePro2Controller/AnnePro2Controller.cpp SendDirect and DeviceUpdateLEDs (Sergey Gavrilov, 6 Jun 2021), from github.com/manualmanul/Annemone; captured
 * from the maker's program in github.com/ywxt/annepro-web ee105a59, research/captures/preview-light-native-roundtrip.json and research/protocol.md,
 * GaiZongGaiKeyboardController/GaiZhongGaiController.cpp SendColors and the destructor (An Yang, 24 Jun 2023),
 * CougarController/CougarKeyboardController/CougarKeyboardController.cpp SetLedsDirect (Chris M, 5 Apr 2022).
 *
 * OpenRGB's faults that are not here: it reads past its colors for the Anne Pro 2 and the GaiZhongGai dial and sends what stands there; changing one
 * light of the Dark Project puts out all others; the Anne Pro 2 gets colors in its update mode.
 * Not here: the settings, profiles, effects and stores of all of them. Never tried by this project on a real one.
 */
#include "hid_table.h"

/* The cell of 6 rows x 22 columns that each light of the device shows, by its number there. */
static const uint8_t KD3B[102] = {
    23, 45, 67, 89, 111, 1, 24, 46, 68, DARK, 112, 3, 25, 47, 69, 91, 113, 4, 26, 48, 70, 92, DARK, 5, 27, 49, 71, 93, DARK, 6,
    28, 50, 72, 94, 117, 7, 29, 51, 73, 95, DARK, 8, 30, 52, 74, 96, DARK, 9, 31, 53, 75, 97, 121, 10, 32, 54, 76, 98, 122, 11,
    33, 55, 77, 99, 123, 12, 34, 56, 78, 100, DARK, 13, 35, 57, DARK, DARK, 124, 14, 36, 58, 80, 102, DARK, 15, 37, 59, DARK,
    DARK, 125, 16, 38, 60, DARK, 104, 126, 17, 39, 61, DARK, DARK, 127, DARK,
};
static const uint8_t POSEIDON[122] = {
    1, 23, 45, 67, 89, 111, 125, 37, 3, 24, 46, 68, DARK, 112, 126, 59, 4, 25, 47, 69, DARK, 113, 127, 38, 5, 26, 48, 70, 91,
    DARK, 104, 60, 6, 27, 49, 71, 92, 117, 84, 39, 7, 28, 50, 72, 93, DARK, 106, 61, 8, 29, 51, 73, 94, DARK, 107, 40, 9, 30,
    52, 74, 95, DARK, 129, 62, 10, 31, 53, 75, 96, DARK, 86, 41, 11, 32, 54, 76, 97, 121, 108, 63, 12, 33, 55, 77, 98, 122, 130,
    42, 13, 34, 56, 78, 99, DARK, 65, 64, 14, 35, 57, DARK, 100, 123, DARK, 43, 15, DARK, 58, 80, DARK, 124, 109, 85, 16, DARK,
    DARK, DARK, 102, DARK, DARK, DARK, 17, 36,
};
static const uint8_t SUMMONER[126] = {
    17, DARK, DARK, DARK, 124, DARK, 111, 7, 46, 45, 68, 1, 91, DARK, 23, 24, 47, 67, 69, DARK, 92, DARK, 3, 25, 48, 5, 70, 6,
    93, DARK, 4, 26, 49, 50, 71, 72, 94, 95, 28, 27, 52, 51, 74, 73, 97, 96, 29, 30, 53, 57, 75, 8, 98, DARK, 35, 31, 54, 9, 76,
    DARK, 99, 123, 10, 32, 55, 56, 77, 78, DARK, 100, 34, 33, 16, DARK, DARK, 113, DARK, 121, DARK, 15, DARK, 36, 58, 13, 80,
    14, 11, 12, 62, 84, 106, 117, 40, 126, 59, DARK, 63, 85, 107, 129, 41, 127, 37, DARK, 64, 86, 108, 130, 42, 43, 39, 61, 65,
    DARK, 109, 104, DARK, 125, 38, 60, DARK, 89, 102, DARK, 112, 122,
};
static const uint8_t STREAK[124] = {
    2, 1, 23, 45, 67, 89, 111, 3, 24, 46, 68, 89, 112, 4, 25, 47, 69, 91, 113, 5, 26, 48, 70, 92, DARK, 6, 27, 49, 71, 93, DARK,
    7, 28, 50, 72, 94, 117, 8, 29, 51, 73, 95, DARK, 9, 30, 52, 74, 96, DARK, 10, 31, 53, 75, 97, DARK, 11, 32, 54, 76, 98, 121,
    33, 34, 55, 77, 99, 100, 12, 35, 56, 78, DARK, 122, 13, DARK, 57, 80, 102, 123, 14, 36, 58, 80, 124, 125, 126, 127, 104, 59,
    37, 15, 18, 20, 16, 38, 60, 61, 19, 17, 39, 40, 62, 84, 106, 129, 107, 85, 63, 41, 42, 64, 86, 108, 130, 109, 65, 43, DARK,
    21, DARK, 10, DARK, DARK, DARK,
};
static const uint8_t MINISTREAK[106] = {
    2, 1, 23, 45, 67, 89, 111, 3, 24, 46, 68, 89, 112, 4, 25, 47, 69, 91, 113, 5, 26, 48, 70, 92, DARK, 6, 27, 49, 71, 93, DARK,
    7, 28, 50, 72, 94, 117, 8, 29, 51, 73, 95, DARK, 9, 30, 52, 74, 96, DARK, 10, 31, 53, 75, 97, DARK, 11, 32, 54, 76, 98, 121,
    33, 34, 55, 77, 99, 100, 12, 35, 56, 78, DARK, 122, 13, DARK, 57, 80, 102, 123, 14, 36, 58, 80, 124, 125, 126, 127, 104, 59,
    37, 15, DARK, DARK, 16, 38, 60, 61, DARK, 17, 39, DARK, DARK, DARK, 10, DARK, DARK,
};
static const uint8_t ANNE[70] = {
    1, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 67, 68, 69,
    70, 71, 72, 73, 74, 75, 76, 77, 78, 80, DARK, 89, DARK, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 102, DARK, 111, DARK, 112,
    113, DARK, DARK, 117, DARK, DARK, 121, 122, 123, 124, DARK,
};
static const uint8_t SIXTYEIGHT[68] = {
    111, 112, 113, 117, 121, 123, 122, 125, 126, 127, 89, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 102, 104, 67, 68, 69, 70, 71,
    72, 73, 74, 75, 76, 77, 78, 80, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 61, 1, 24, 25, 26, 27, 28, 29,
    30, 31, 32, 33, 34, 35, 36, 15, 39,
};
static const uint8_t FORTYTWO[42] = {
    127, 126, 125, 122, 117, 113, 112, 111, 102, 104, 100, 97, 96, 95, 94, 93, 92, 91, 89, 80, 76, 75, 74, 73, 72, 71, 70, 69,
    68, 67, 36, 55, 54, 53, 52, 51, 50, 49, 48, 47, 46, 1,
};
static const uint8_t COUGAR[113] = {
    1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35,
    36, 37, 38, 39, 40, 41, 42, 43, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 67, 68,
    69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 80, 84, 85, 86, 89, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 102, 104, 106, 107,
    108, 109, 111, 112, 113, 117, 121, 123, 122, 124, 125, 126, 127, 129, 130, 22, 44, 66, 88, 110,
};
/* GaiZhongGai's pads: the numbers, and three lights at the side. The 17 PRO has only the first 17. */
static const uint8_t PAD[20] = {
    109, 130, 129, 108, 107, 106, 86, 85, 84, 65, 64, 63, 62, 43, 42, 41, 40, 65, 87, 109,
};
/* The same with a wheel and two keys above the numbers. */
static const uint8_t PAD_20[20] = {
    109, 130, 129, 108, 107, 106, 86, 85, 84, 65, 64, 63, 62, 43, 42, 41, 40, 20, 18, 19,
};

#define IDS (const uint32_t[])
#define PADDED(size, ...) (const uint8_t[size]){__VA_ARGS__}
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name

/* Two colors in one report: red from `at`, and the other one `step` further on. Here `first` is the first color of the report. */
static uint16_t in_planes(const struct message *m, int light, int color)
{
    int plane = color - m->first;
    return plane >= 0 && plane < m->count ? (uint16_t)(m->at + plane * m->step + light) : 0;
}
#define PLANES(way_, size_, at_, step_, first_, count_, ...) \
    {.way = way_, .size = size_, .bytes = PADDED(size_, __VA_ARGS__), .spot = in_planes, .at = at_, .step = step_, .first = first_, .count = count_}
static const struct message DARK_PROJECT[] = {
    PLANES(HL_OUTPUT, 256, 5, 102, 0, 2, 8, 7, 0, 0), PLANES(HL_OUTPUT, 256, 5, 102, 2, 1, 8, 7, 0, 1)};
static const struct message POSEIDON_Z[] = {
    PLANES(HL_FEATURE, 264, 8, 128, 0, 2, 7, 0x0E, 1, 1), PLANES(HL_FEATURE, 264, 8, 128, 2, 1, 7, 0x0E, 1, 2)};

#define L(place) [6 + (place) * 4] = 100
#define HALF(half, lights_, ...) {.way = HL_OUTPUT, .size = 265, .bytes = PADDED(265, 7, 0xA3, 8, 0, half, __VA_ARGS__), \
                                  .spot = in_a_row, .at = 7, .step = 4, .first = half * 64, .count = lights_}
static const struct message XPG[] = {
    PLAIN(HL_OUTPUT, 265, PADDED(265, 7, 0xEA)),
    HALF(0, 64,
        L(0), L(4), L(6), L(7), L(8), L(9), L(10), L(11), L(12), L(14), L(15), L(16), L(17), L(18), L(20), L(22), L(23), L(24),
        L(25), L(26), L(27), L(28), L(30), L(31), L(32), L(33), L(34), L(35), L(36), L(37), L(38), L(39), L(40), L(41), L(42),
        L(43), L(44), L(45), L(46), L(47), L(48), L(49), L(50), L(51), L(52), L(54), L(55), L(56), L(57), L(58), L(60), L(61),
        L(62), L(63)),
    HALF(1, 62,
        L(0), L(1), L(2), L(3), L(5), L(6), L(7), L(8), L(11), L(13), L(15), L(17), L(18), L(19), L(20), L(21), L(22), L(23),
        L(24), L(25), L(26), L(27), L(28), L(29), L(30), L(32), L(33), L(34), L(35), L(36), L(37), L(38), L(40), L(41), L(42),
        L(43), L(44), L(45), L(46), L(47), L(48), L(50), L(51), L(53), L(54), L(55), L(57), L(58), L(60), L(61)),
};

/* The bytes 0f 03 and then all colors, cut into pieces of 57. `first` is the number of the piece. */
static uint16_t in_pieces(const struct message *m, int light, int color)
{
    int place = 2 + light * 3 + color;
    return place / 57 == m->first ? (uint16_t)(8 + place % 57) : 0;
}
#define PIECE(piece, length, ...) {.way = HL_OUTPUT, .size = 65, .spot = in_pieces, .first = piece, \
    .bytes = PADDED(65, 0, 0x0F, (length) & 0xFF, (length) >> 8, 0, (piece) * 57 & 0xFF, (piece) * 57 >> 8, 0, __VA_ARGS__)}
#define PIECES(length) PIECE(0, length, 0x0F, 3), PIECE(1, length, 0), PIECE(2, length, 0), \
                       PIECE(3, length, 0), PIECE(4, length, 0), PIECE(5, length, 0)
static const struct message STREAK_ALL[] = {PIECES(2 + 124 * 3), PIECE(6, 2 + 124 * 3, 0)};
static const struct message MINISTREAK_ALL[] = {PIECES(2 + 106 * 3)};
static const struct message STREAK_65[] = {{.way = HL_OUTPUT, .size = 65, .spot = in_a_row, .at = 26, .step = 3, .count = 1,
    .bytes = PADDED(65, 0, 0x0F, 0x15, 0, 0, 0, 0, 0, 0x0F, 3, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255)}};

/* One byte shorter than the interface declares, as OpenRGB and Annemone send it. The length is in the report. */
#define ANNE_17(number, lights_) {.way = HL_OUTPUT, .size = 64, .spot = in_a_row, .at = 13, .step = 3, .first = number * 17, .count = lights_, \
    .bytes = PADDED(64, 0, 0x7B, 0x10, 0x41, 0x50 + number, 4 + lights_ * 3, 0, 0, 0x7D, 0x20, 3, 0xFF, 2)}
/* Its firmware versions, byte for byte as the maker's program asks. A real 04d9:a293 answers 7b 12 13 00 08 00 00 7d 01 03, and six bytes */
static const struct message ANNE_VERSION = PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x7B, 0x12, 0x31, 0, 2, 0, 0, 0x7D, 1, 3));
static const struct message ANNE_PRO[] = {ANNE_17(0, 17), ANNE_17(1, 17), ANNE_17(2, 17), ANNE_17(3, 17), ANNE_17(4, 2)};

static uint16_t green_first(const struct message *m, int light, int color) { return in_a_row(m, light, (const int[]){1, 0, 2}[color]); }
#define GREEN_FIRST(number, lights_) {.way = HL_OUTPUT, .size = 65, .bytes = PADDED(65, 0, 0x10 + number), .spot = green_first, \
                                      .at = 2, .step = 3, .first = number * 21, .count = lights_}
static const struct message KEYS_68[] = {GREEN_FIRST(0, 21), GREEN_FIRST(1, 21), GREEN_FIRST(2, 21), GREEN_FIRST(3, 5)};
static const struct message KEYS_42[] = {GREEN_FIRST(0, 21), GREEN_FIRST(1, 21)};
static const struct message KEYS_20[] = {GREEN_FIRST(0, 20)};
static const struct message KEYS_17[] = {GREEN_FIRST(0, 17)};
static const struct message DIAL[] = {GREEN_FIRST(0, 4)};
/* "Get color only sends command code, and the keyboard returns LED color data" */
static const struct message GET_COLOR = PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x20));
static const struct message OFFLINE = PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0xFF));

/* The last report has one new light and 13 of the one before: a place left at 0 would be the key Esc, black. */
static uint16_t with_keys(const struct message *m, int light, int color)
{
    int place = m->first < 8 ? light - m->first * 14 : light == 112 ? 0 : light - 98;
    return place >= 0 && place < 14 && (m->first < 8 || light != 98) ? (uint16_t)(10 + place * 4 + color) : 0;
}
#define COUGAR_14(part, number, a, b, c, d, e, f, g, h, i, j, k, l, m, n) {.way = HL_OUTPUT, .size = 65, .spot = with_keys, .first = number, \
    .bytes = PADDED(65, 0, 0x14, 0x2C, 0x0B, 0, 0xFF, 0x64, 0, part, a, [13] = b, [17] = c, [21] = d, [25] = e, [29] = f, [33] = g, [37] = h, \
                    [41] = i, [45] = j, [49] = k, [53] = l, [57] = m, [61] = n)}
static const struct message COUGAR_ALL[] = {
    COUGAR_14(1, 0, 0, 9, 18, 27, 36, 45, 54, 63, 72, 81, 90, 99, 108, 117),
    COUGAR_14(2, 1, 126, 15, 135, 140, 141, 142, 1, 10, 19, 28, 37, 46, 55, 64),
    COUGAR_14(2, 2, 73, 82, 91, 100, 109, 127, 128, 24, 33, 42, 51, 60, 69, 2),
    COUGAR_14(2, 3, 11, 20, 29, 38, 47, 56, 65, 74, 83, 92, 101, 110, 119, 129),
    COUGAR_14(2, 4, 78, 87, 96, 105, 16, 25, 3, 12, 21, 30, 39, 48, 57, 66),
    COUGAR_14(2, 5, 75, 84, 93, 102, 120, 34, 43, 52, 4, 22, 31, 40, 49, 58),
    COUGAR_14(2, 6, 67, 76, 85, 94, 103, 121, 130, 70, 79, 88, 106, 5, 14, 23),
    COUGAR_14(2, 7, 50, 86, 95, 104, 113, 122, 131, 132, 133, 97, 147, 148, 149, 150),
    COUGAR_14(3, 8, 151, 86, 95, 104, 113, 122, 131, 132, 133, 97, 147, 148, 149, 150),
};

#define GRID .shown = 132, .whole = 1
static const struct table ROWS[] = {
    {IDS{0x195D2061, 0}, 2, 0xFFC2, 4, 102, KD3B, GRID, MESSAGES(DARK_PROJECT), .once = 1},
    {IDS{0x264A3006, 0}, 1, 0xFF01, HL_ANY, 122, POSEIDON, GRID, MESSAGES(POSEIDON_Z), .once = 1, .pause = 5},
    {IDS{0x125F9418, 0}, 2, 0xFF01, 1, 126, SUMMONER, .shown = 132, MESSAGES(XPG), .before = 1, .once = 1},
    {IDS{0x2F0E0101, 0}, 1, 0, 0, 124, STREAK, GRID, MESSAGES(STREAK_ALL), .fades = 1},
    {IDS{0x2F0E0102, 0}, 1, 0, 0, 106, MINISTREAK, GRID, MESSAGES(MINISTREAK_ALL), .fades = 1},
    {IDS{0x2F0E0105, 0}, 1, 0, 0, .lights = 1, MESSAGES(STREAK_65), .whole = 1, .fades = 1},
    {IDS{0x04D9A292, 0x04D9A293, 0x3311A297, 0}, 1, 0, 0, 70, ANNE, GRID, MESSAGES(ANNE_PRO), .once = 1, .pause = 50, .hello = &ANNE_VERSION},
    {IDS{0x30614700, 0}, 3, 0, 0, 68, SIXTYEIGHT, GRID, MESSAGES(KEYS_68), .back = &OFFLINE, .once = 1, .hello = &GET_COLOR},
    {IDS{0x30614701, 0}, 3, 0, 0, 42, FORTYTWO, GRID, MESSAGES(KEYS_42), .back = &OFFLINE, .once = 1, .hello = &GET_COLOR},
    {IDS{0x30614770, 0}, 3, 0, 0, 20, PAD, GRID, MESSAGES(KEYS_20), .back = &OFFLINE, .once = 1, .hello = &GET_COLOR},
    {IDS{0x30614772, 0}, 3, 0, 0, 20, PAD_20, GRID, MESSAGES(KEYS_20), .back = &OFFLINE, .once = 1, .hello = &GET_COLOR},
    {IDS{0x30614771, 0}, 3, 0, 0, 17, PAD, GRID, MESSAGES(KEYS_17), .back = &OFFLINE, .once = 1, .hello = &GET_COLOR},
    {IDS{0x30614720, 0}, 3, 0, 0, 4, MESSAGES(DIAL), .whole = 1, .back = &OFFLINE, .once = 1, .hello = &GET_COLOR},
    {IDS{0x060B7010, 0}, 3, 0xFF00, 1, 113, COUGAR, GRID, MESSAGES(COUGAR_ALL), .once = 1},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

/* Each report must have exactly the size that the device declares. The Anne Pro 2 declares 64 and gets 63, as in both sources. */
static int table_measured(const struct hl_facts *f)
{
    if (!table_fits(f))
        return 0;
    const struct table *t = table_for(f);
    for (int i = 0; i < t->count; i++) {
        const struct message *m = &t->messages[i];
        size_t declared = hl_declared(f, m->way == HL_FEATURE ? 0xB0 : 0x90, m->bytes[0]);
        if (t->messages == ANNE_PRO ? declared != 64 : declared + 1 != m->size)
            return 0;
    }
    return 1;
}

static const struct hl_family FAMILY = {
    .fits = table_measured, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* 2 ms after each report as for the XPG and the GaiZhongGai, the longer pauses are in the tables. 20 frames a second: chosen, no source
     * gives a limit. OpenRGB asks the Streak to be told something every half second. */
    .report_gap = 2 * HL_MS, .frame_gap = 50 * HL_MS, .again = 500 * HL_MS,
};
