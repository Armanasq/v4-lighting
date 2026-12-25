/*
 * peripherals: headsets, mice, keyboards and a microphone of several makers that take live colors in one to eight reports.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes with the report number in front. What is sent, and nothing else:
 *
 *     Corsair Void Pro        output c8 01 00 to take over, again each second; cb 06, 1c 16 17 1d 18 19 each with a value behind it: red,
 *                             green, blue of the left and of the right ear; c8 00 00 to give back
 *     Razer Kraken 7.1        output 04 40 03 11 89, the color; 04 40 01 17 2d 01 to show it (Chroma: 10 08); the same with 05: its spectrum
 *     Razer Kraken V3         output 40 01 00 0f 08 to take over; 40 03 00, 1 or 4 colors; 40 01 00 0f 03: its wave
 *     Razer Kraken V4         output 02 00 60 00 00 00 size 0f 03 wireless 00 00 00 00 last, 9 or 10 colors; and 00 00 wireless c0 00 01 04:
 *                             its wave. wireless is 80 for the receiver, 00 for the cable
 *     NZXT Lift               output 43 ae 00 10 02 3f, 06 at 24, 6 colors from 25 with an empty byte behind each
 *     Gigabyte Aorus M2       feature cd 00, the color
 *     Roccat Elo 7.1          output ff 01, ff 02, ff 03 00 01, once; ff 04 00 00, the color
 *     Roccat Horde Aimo       feature 13 08 01, 5 zeros, once; 18 18 ff ff, 6 colors, the sum of all that as two bytes, low one first
 *     Creative G6             output 5a 3a 02 06 01 (light on); 5a 3a 06 04 00 03 01 00 01; 5a 3a 09 0a 00 03 01 01 ff, the color as blue,
 *                             green, red
 *     SteelSeries Apex M750   feature 00 00 00 01 00 85; 00 00 00 03 01 00 ff; 00 00 00 01 00 85 ff to take over; 00 00 01 8e 01 03 06 16, 6 rows
 *                             of 22 colors, the lowest first, ff 32 00 where no key is
 *     EVGA Z15, Z20           feature 06 ea 02 01, the checksum at 07, from 08 for each key ff and its color
 *     HyperX QuadCast 2 S     output 44 01 06 before each frame; 44 02 number 00, 20 colors, 6 times. It answers each one
 *
 * Stored or not: a Void that is switched off and on returns to its own light, says OpenRGB. The Kraken 7.1 gets its color into the RAM, as
 * OpenRazer says (address 20 would be the EEPROM: never written here). The Kraken V3 starts with its wave each time, says OpenRGB. The EVGAs and
 * the microphone have reports of their own to store (04 ea 02 12; 44 03, 42 and 40), which are never sent. Of the Kraken V4, the Lift, the Aorus M2,
 * the Elo, the Horde, the G6
 * and the M750 nobody says it: OpenRGB only calls their mode direct. So they get a picture once and it is never repeated.
 *
 * What OpenRGB does and this driver doesn't: it asks the Lift for its version and waits for the answer for ever; it
 * switches off the sleep timer of the Z15 and Z20 whenever it finds one (07 ea 02 1b and 03); it sends the microphone colors again without
 * end when it does not answer; it sets the brightness of the Kraken V3 and V4 to full, so one that Razer's software dimmed stays dim here; it sends the
 * G6 reports that are one byte short (63, the maker's program sends 64); it sends the
 * Elo a black color and ff 01 again behind its first color.
 *
 * Each report has to stand in the device's own descriptor with the length that the source gives it, or the device is not taken.
 *
 * Facts from three projects; the code is our own, but the two tables of places (EVGA, QuadCast) are OpenRGB's packet_map and led_mapping.
 * OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers, .cpp and .h of: CorsairVoidController/CorsairVoidController (Derek Ross, 15 Oct 2026)
 * lines 61 to 119; RazerController/RazerKrakenController/RazerKrakenController (Adam Honse, 28 Feb 2021) from line 301,
 * RazerKrakenV3Controller/RazerKrakenV3Controller (Greg Sandstrom, 1 Nov 2025) lines 93 to 158,
 * RazerKrakenV4Controller/RazerKrakenV4Controller (Adam Honse, 21 Oct 2025) lines 120 to 175, RazerDevices.cpp;
 * NZXTMouseController/NZXTMouseController (Adam Honse, 13 Dec 2023) from line 61;
 * GigabyteAorusMouseController/GigabyteAorusMouseController (Morgan Guimard, 29 Dec 2022) from line 73;
 * RoccatController/RoccatEloController/RoccatEloController (Flora Aubry, 02 Jan 2023) lines 54 to 97;
 * EVGAUSBController/EVGAKeyboardController/EVGAKeyboardController (Chris M, 25 Nov 2021) lines 103 to 140 and 316, and its RGBController;
 * HyperXMicrophoneV2Controller/HyperXMicrophoneV2Controller (Logan Phillips, 23 Oct 2025) lines 152 to 212, and its RGBController; and the
 * detector of each.
 * OpenRazer 3.12.1 (GPL-2.0-or-later, Copyright (c) 2015 Terri Cain), driver/razerkraken_driver.c lines 50 to 70 and 346 to 380, .h lines 55 to 142.
 * soundblaster-x-g6-cli f0faf3a3 (GPL-2.0, Nils Skowasch), doc/usb-spec.md lines 511 to 524 and payloads/raw/g6-lighting.pcapng, a recording of the
 * maker's own program: the G6's reports, their length and interface 4. They are the same as in OpenRGB's
 * CreativeController/CreativeSoundBlasterXG6Controller/CreativeSoundBlasterXG6Controller.cpp lines 38 to 112.
 * The Horde Aimo: RoccatController/RoccatHordeAimoController/RoccatHordeAimoController.cpp (its head names the authors) lines 48 to 112. The recordings of
 * the maker's own program in OpenRGB issue 2028 have the same reports, 13 08 01 once before it sends new colors, pictures 95 to 119 ms apart, and the
 * descriptor. That program and OpenRGB read report 04 after each, which says when the keyboard is ready: 155 ms after the 13 08 01. We don't ask and
 * leave it 160 ms and 100 ms instead.
 * The Apex M750: SteelSeriesController/SteelSeriesApexMController/SteelSeriesApexMController.cpp (Florian Heilmann, 12 Oct 2020), all of it, by an owner
 * of one: the first three reports switch "to a mode that accepts the direct packets" (his merge request 166). His recordings of the maker's own program
 * in issue 641 have the same report with the colors, sent anew every 53 ms, and AA BB CC for the Escape key where this table has it.
 * HeadsetControl (GPL-3.0, Sapd and contributors), lib/devices/corsair_void_rich.hpp lines 54 to 66: the interface of the Void.
 * Never tried by this project on a real one.
 */
#include "hid_table.h"

#define IDS (const uint32_t[])
#define PADDED(size, ...) (const uint8_t[size]){__VA_ARGS__}
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name
#define COLORS(way_, size_, at_, step_, first_, count_, ...) \
    {.way = way_, .size = size_, .bytes = PADDED(size_, __VA_ARGS__), .spot = in_a_row, .at = at_, .step = step_, .first = first_, .count = count_}

static uint16_t of_an_ear(const struct message *m, int light, int color) { return (uint16_t)(m->at + light * 6 + color * 2); }
static const struct message VOID_PRO[] = {
    PLAIN(HL_OUTPUT, 3, PADDED(3, 0xC8, 1)),
    {.way = HL_OUTPUT, .size = 20, .bytes = PADDED(20, 0xCB, 6, 0x1C, 0, 0x16, 0, 0x17, 0, 0x1D, 0, 0x18, 0, 0x19), .spot = of_an_ear, .at = 3},
};
static const struct message VOID_BACK = PLAIN(HL_OUTPUT, 3, PADDED(3, 0xC8, 0));

#define KRAKEN(high, low, mode) PLAIN(HL_OUTPUT, 37, PADDED(37, 4, 0x40, 1, high, low, mode))
#define KRAKEN_COLOR COLORS(HL_OUTPUT, 37, 5, 3, 0, 1, 4, 0x40, 3, 0x11, 0x89)
static const struct message KRAKEN_CHROMA[] = {KRAKEN_COLOR, KRAKEN(0x10, 0x08, 1)}, KRAKEN_CHROMA_BACK = KRAKEN(0x10, 0x08, 5);
static const struct message KRAKEN_V2[] = {KRAKEN_COLOR, KRAKEN(0x17, 0x2D, 1)}, KRAKEN_V2_BACK = KRAKEN(0x17, 0x2D, 5);

#define KRAKEN_V3(mode) PLAIN(HL_OUTPUT, 15, PADDED(15, 0x40, 1, 0, 0x0F, mode))
static const struct message KRAKEN_V3_ONE[] = {KRAKEN_V3(8), COLORS(HL_OUTPUT, 15, 3, 3, 0, 1, 0x40, 3)};
static const struct message KRAKEN_V3_FOUR[] = {KRAKEN_V3(8), COLORS(HL_OUTPUT, 15, 3, 3, 0, 4, 0x40, 3)};
static const struct message KRAKEN_V3_BACK = KRAKEN_V3(3);

#define KRAKEN_V4(many, wireless) {COLORS(HL_OUTPUT, 64, 15, 3, 0, many, 2, 0, 0x60, 0, 0, 0, 5 + 3 * many, 0x0F, 3, wireless, 0, 0, 0, 0, many - 1)}
#define KRAKEN_V4_WAVE(wireless) PLAIN(HL_OUTPUT, 64, PADDED(64, 2, 0, 0x60, 0, 0, 0, 5, 0, 0, wireless, 0xC0, 0, 1, 4))
static const struct message KRAKEN_V4_CABLE[] = KRAKEN_V4(9, 0), KRAKEN_V4_AIR[] = KRAKEN_V4(9, 0x80);
static const struct message KITTY_V3_CABLE[] = KRAKEN_V4(10, 0), KITTY_V3_AIR[] = KRAKEN_V4(10, 0x80);
static const struct message CABLE_BACK = KRAKEN_V4_WAVE(0), AIR_BACK = KRAKEN_V4_WAVE(0x80);

/* Three lights on the left, then three on the right, each as the source numbers them. The report begins with the third of the left. */
static const uint8_t LIFT_CELLS[] = {2, 1, 0, 3, 4, 5};
static const struct message LIFT[] = {
    COLORS(HL_OUTPUT, 64, 25, 4, 0, 6, 0x43, 0xAE, 0, 0x10, 2, 0x3F, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 6),
};
static const struct message AORUS_M2[] = {COLORS(HL_FEATURE, 8, 2, 3, 0, 1, 0xCD)};
static uint16_t blue_first(const struct message *m, int light, int color) { return (uint16_t)(m->at + light + 2 - color); }
static const struct message ELO[] = {
    PLAIN(HL_OUTPUT, 16, PADDED(16, 0xFF, 1)), PLAIN(HL_OUTPUT, 16, PADDED(16, 0xFF, 2)), PLAIN(HL_OUTPUT, 16, PADDED(16, 0xFF, 3, 0, 1)),
    COLORS(HL_OUTPUT, 16, 4, 3, 0, 1, 0xFF, 4),
};

static void sum(uint8_t *report, uint16_t size)
{
    uint16_t all = 0;
    for (int i = 0; i < size - 2; i++)
        all = (uint16_t)(all + report[i]);
    report[size - 2] = (uint8_t)all;
    report[size - 1] = (uint8_t)(all >> 8);
}
static const struct message HORDE[] = {
    {.way = HL_FEATURE, .size = 8, .bytes = PADDED(8, 0x13, 8, 1), .rest = 160},
    {.way = HL_FEATURE, .size = 24, .bytes = PADDED(24, 0x18, 24, 0xFF, 0xFF), .spot = in_a_row, .at = 4, .step = 3, .count = 6, .seal = sum, .rest = 100},
};
static const struct message G6[] = {
    PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x5A, 0x3A, 2, 6, 1)), PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x5A, 0x3A, 6, 4, 0, 3, 1, 0, 1)),
    {.way = HL_OUTPUT, .size = 65, .bytes = PADDED(65, 0, 0x5A, 0x3A, 9, 0x0A, 0, 3, 1, 1, 0xFF), .spot = blue_first, .at = 10},
};

/* Apex M750: where each of the 104 keys is in the report, counted from the left end of the lowest row, and the cell of 6 rows x 22 columns that it shows. */
static const uint8_t M750_PLACES[104] = {
    0, 1, 2, 4, 9, 10, 11, 12, 15, 16, 17, 19, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 34, 38, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50,
    51, 52, 53, 54, 55, 57, 62, 63, 64, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93,
    94, 95, 96, 97, 98, 99, 100, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 116, 117, 118, 119, 121, 122, 123, 124, 125, 126,
    127,
};
static const uint8_t M750_CELLS[104] = {
    111, 112, 113, 117, 121, 122, 123, 124, 125, 126, 127, 129, 130, 89, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 102, 104, 106, 107, 108, 109, 67,
    68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 80, 84, 85, 86, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65,
    23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17,
};
static uint16_t of_a_place(const struct message *m, int light, int color) { return (uint16_t)(m->at + M750_PLACES[light] * 3 + color); }
static void no_keys(uint8_t *report, uint16_t size) /* the maker's program and OpenRGB send this where no key is */
{
    for (int place = 0; 9 + place * 3 + 3 <= size && place < 132; place++)
        if (!memchr(M750_PLACES, place, sizeof M750_PLACES))
            memcpy(report + 9 + place * 3, (const uint8_t[]){0xFF, 0x32, 0}, 3);
}
/* The rest is that of the maker's program, which leaves 53 ms between any two reports. */
#define M750_START(...) {.way = HL_FEATURE, .size = 513, .bytes = PADDED(513, 0, 0, 0, 0, __VA_ARGS__), .rest = 54}
static const struct message M750[] = {
    M750_START(1, 0, 0x85), M750_START(3, 1, 0, 0xFF), M750_START(1, 0, 0x85, 0xFF),
    {.way = HL_FEATURE, .size = 513, .bytes = PADDED(513, 0, 0, 0, 1, 0x8E, 1, 3, 6, 0x16), .spot = of_a_place, .at = 9, .rest = 54, .seal = no_keys},
};

/* EVGA: the place of each light in the report, and the cell of 6 rows x 22 columns that it shows. The Z15 has the first 108. Then the Z20's:
 * 9 at the right edge, 9 at the left, the game mode key and M1 to M5. */
static const uint8_t EVGA_PLACES[132] = {
    1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37,
    38, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 83,
    84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 96, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 39, 40, 41, 42, 64, 101, 98, 99, 100,
    79, 80, 81, 61, 62, 63, 114, 115, 18, 19, 20, 118, 176, 177, 178, 179, 180, 181, 182, 183, 184, 160, 161, 162, 163, 164, 165, 166, 167, 168, 0, 21,
    43, 65, 82, 102,
};
static const uint8_t EVGA_CELLS[132] = {
    1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38,
    39, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 80, 89,
    91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 102, 104, 111, 112, 113, 117, 121, 122, 123, 124, 125, 126, 127, 40, 41, 42, 43, 65, 109, 106, 107, 108,
    84, 85, 86, 62, 63, 64, 129, 130, 18, 19, 20, 21, 21, 21, 43, 43, 65, 87, 87, 109, 131, 0, 0, 22, 22, 44, 66, 66, 88, 110, 0, 22,
    44, 66, 88, 110,
};
static uint16_t of_a_key(const struct message *m, int light, int color) { return light < m->count ? (uint16_t)(9 + EVGA_PLACES[light] * 4 + color) : 0; }
static void evga(uint8_t *report, uint16_t size, int keys)
{
    for (int key = 0; key < keys; key++)
        report[8 + EVGA_PLACES[key] * 4] = 0xFF; /* full brightness */
    for (int i = 8; i < size; i++)
        report[7] = (uint8_t)(report[7] - report[i]);
}
static void z15(uint8_t *report, uint16_t size) { evga(report, size, 108); }
static void z20(uint8_t *report, uint16_t size) { evga(report, size, 132); }
#define EVGA(many, sum) {{.way = HL_FEATURE, .size = 792, .bytes = PADDED(792, 6, 0xEA, 2, 1), .spot = of_a_key, .count = many, .seal = sum}}
static const struct message Z15[] = EVGA(108, z15), Z20[] = EVGA(132, z20);

/* The microphone: 9 rows of 12 lights around it. They are counted up and down its columns. */
static const uint8_t QUADCAST_CELLS[108] = {
    106, 94, 82, 70, 58, 46, 34, 22, 10, 11, 23, 35, 47, 59, 71, 83, 95, 107, 96, 84, 72, 60, 48, 36, 24, 12, 0, 1, 13, 25, 37, 49, 61, 73, 85, 97,
    98, 86, 74, 62, 50, 38, 26, 14, 2, 3, 15, 27, 39, 51, 63, 75, 87, 99, 100, 88, 76, 64, 52, 40, 28, 16, 4, 5, 17, 29, 41, 53, 65, 77, 89, 101,
    102, 90, 78, 66, 54, 42, 30, 18, 6, 7, 19, 31, 43, 55, 67, 79, 91, 103, 104, 92, 80, 68, 56, 44, 32, 20, 8, 9, 21, 33, 45, 57, 69, 81, 93, 105,
};
#define QUADCAST(number, many) COLORS(HL_OUTPUT, 64, 4, 3, number * 20, many, 0x44, 2, number)
static const struct message QUADCAST_2S[] = {
    PLAIN(HL_OUTPUT, 64, PADDED(64, 0x44, 1, 6)),
    QUADCAST(0, 20), QUADCAST(1, 20), QUADCAST(2, 20), QUADCAST(3, 20), QUADCAST(4, 20), QUADCAST(5, 8),
};

static const struct table ROWS[] = {
    {IDS{0x1B1C0A14, 0x1B1C0A1A, 0x1B1C0A17, 0x1B1C0A1D, 0}, 3, 0xFFC5, 1, .lights = 2, MESSAGES(VOID_PRO), .before = 1, .back = &VOID_BACK, .sized = 1},
    {IDS{0x15320504, 0}, 3, 0x0C, 1, .lights = 1, MESSAGES(KRAKEN_CHROMA), .back = &KRAKEN_CHROMA_BACK, .once = 1, .sized = 1},
    {IDS{0x15320510, 0x15320527, 0}, 3, 0x0C, 1, .lights = 1, MESSAGES(KRAKEN_V2), .back = &KRAKEN_V2_BACK, .once = 1, .sized = 1},
    {IDS{0x15320533, 0x15320537, 0x15320549, 0}, 3, 0x0C, 1, .lights = 1, MESSAGES(KRAKEN_V3_ONE), .before = 1, .back = &KRAKEN_V3_BACK, .once = 1, .sized = 1},
    {IDS{0x15320554, 0x15320560, 0}, 3, 0x0C, 1, .lights = 4, MESSAGES(KRAKEN_V3_FOUR), .before = 1, .back = &KRAKEN_V3_BACK, .once = 1, .sized = 1},
    {IDS{0x1532056B, 0}, 5, 0xFF14, 1, .lights = 9, MESSAGES(KRAKEN_V4_CABLE), .back = &CABLE_BACK, .once = 1, .sized = 1},
    {IDS{0x1532056C, 0}, 5, 0xFF14, 1, .lights = 9, MESSAGES(KRAKEN_V4_AIR), .back = &AIR_BACK, .once = 1, .sized = 1},
    {IDS{0x15320587, 0}, 5, 0xFF14, 1, .lights = 10, MESSAGES(KITTY_V3_CABLE), .back = &CABLE_BACK, .once = 1, .sized = 1},
    {IDS{0x15320588, 0}, 5, 0xFF14, 1, .lights = 10, MESSAGES(KITTY_V3_AIR), .back = &AIR_BACK, .once = 1, .sized = 1},
    {IDS{0x1E712100, 0}, 0, 0xFFCA, 1, .lights = 6, .cells = LIFT_CELLS, .shown = 6, MESSAGES(LIFT), .once = 1, .sized = 1},
    {IDS{0x10447A40, 0}, 3, 0xFF01, 1, .lights = 1, MESSAGES(AORUS_M2), .once = 1, .sized = 1},
    {IDS{0x1E7D3A34, 0}, 3, 0x0C, 1, .lights = 1, MESSAGES(ELO), .before = 3, .once = 1, .sized = 1},
    {IDS{0x1E7D303E, 0}, 1, 0x0B, 0, .lights = 6, MESSAGES(HORDE), .before = 1, .once = 1, .sized = 1},
    {IDS{0x041E3256, 0}, 4, 0, 0, .lights = 1, MESSAGES(G6), .before = 2, .whole = 1, .once = 1, .sized = 1},
    {IDS{0x10380616, 0}, 2, 0xFFC0, 1, .lights = 104, .cells = M750_CELLS, .shown = 132, MESSAGES(M750), .before = 3, .once = 1, .sized = 1},
    {IDS{0x38422608, 0x3842260E, 0}, 1, 0x08, 0x4B, .lights = 108, .cells = EVGA_CELLS, .shown = 132, MESSAGES(Z15), .once = 1, .sized = 1},
    {IDS{0x3842260A, 0x38422610, 0}, 1, 0x08, 0x4B, .lights = 132, .cells = EVGA_CELLS, .shown = 132, MESSAGES(Z20), .once = 1, .sized = 1},
    {IDS{0x03F002B5, 0}, 1, 0xFF13, 0xFF00, .lights = 108, .cells = QUADCAST_CELLS, .shown = 108, MESSAGES(QUADCAST_2S), .before = 1, .whole = 1, .answers = 1,
     .sized = 1},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* Chosen: 2 ms after each report and 20 frames a second. Again: what OpenRGB does for the Void and the microphone; `once` for the others,
     * to which nobody repeats anything. */
    .report_gap = 2 * HL_MS, .frame_gap = 50 * HL_MS, .again = 1000 * HL_MS,
};
