/*
 * roccat_mice: Roccat mice (USB 1e7d) that take live colors.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes with the report number in front. What is sent, and nothing else:
 *
 *     Kone Pro, Burst Pro, Burst Core  feature 0e 06 01 01 00 ff to take over; 0d 0b, 2 colors (the Core has 1); 0e 06 01 00 00 ff to give back
 *     Kone Aimo                        feature 0e 06 01 01 00 ff to take over; 0d 2e, 11 times a color and an empty byte
 *     Kone XTD                         feature 10 10 02 01, 4 colors; 10 10 00 ff to give back
 *     Kone Pro Air                     output  00 10 10 0b 00 09 64 64 64 0b, 2 colors; the same on its cable and through its receiver
 *
 * OpenRGB stores the settings of the Kone Pro, the Bursts and the Kone XTD with report 06, and those of the Kone Pro Air
 * with 10 50. Neither is ever sent. It says of the Kone XTD that direct lighting is not saved. Whether the Kone Aimo stores
 * its colors is not known: Eruption sends it the same two reports 24 times a second.
 * It also reads 3 bytes from the Kone Aimo after each frame and does nothing with them: left out here.
 *
 * Facts from two projects, the code is our own:
 * OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/RoccatController: RoccatKoneProController.cpp lines 53 to 89 (Garrett Denham,
 * 12 Jan 2024), RoccatBurstController.cpp lines 53 to 89 (Morgan Guimard, 24 Feb 2022), RoccatKoneAimoController.cpp lines 60 to 112
 * (Thibaud M, 17 Nov 2020), RoccatKoneXTDController.cpp lines 158 to 189 (Julian, 14 Oct 2026), RoccatKoneProAirController.cpp lines 51
 * to 119 (Plunti, 10 Jun 2024), RoccatControllerDetect.cpp lines 432 to 444.
 * Eruption 00edb6b9 (GPL-3.0-or-later, The Eruption Development Team), eruption/src: hwdevices/roccat_kone_aimo.rs lines 205 and 789 to 868,
 * roccat_kone_aimo_remastered.rs, constants.rs line 85. It fills the byte behind each color, which is empty in OpenRGB and here.
 *
 * Not here: Kone XP and Sense Aimo (the source stores their settings before it takes over), the keyboards (the same, on two interfaces).
 * Never tried by this project on a real one.
 */
#include "hid_table.h"

#define IDS (const uint32_t[])
#define PADDED(size, ...) (const uint8_t[size]){__VA_ARGS__}
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name
#define COLORS(way_, size_, at_, step_, count_, ...) \
    {.way = way_, .size = size_, .bytes = PADDED(size_, __VA_ARGS__), .spot = in_a_row, .at = at_, .step = step_, .count = count_}
#define TAKE_OVER PLAIN(HL_FEATURE, 6, PADDED(6, 0x0E, 6, 1, 1, 0, 0xFF))

static const struct message KONE_PRO[] = {TAKE_OVER, COLORS(HL_FEATURE, 11, 2, 3, 2, 0x0D, 0x0B)};
static const struct message BURST_CORE[] = {TAKE_OVER, COLORS(HL_FEATURE, 11, 2, 3, 1, 0x0D, 0x0B)};
static const struct message GIVE_BACK = PLAIN(HL_FEATURE, 6, PADDED(6, 0x0E, 6, 1, 0, 0, 0xFF));
static const struct message KONE_AIMO[] = {TAKE_OVER, COLORS(HL_FEATURE, 46, 2, 4, 11, 0x0D, 0x2E)};
static const struct message KONE_XTD[] = {COLORS(HL_FEATURE, 16, 4, 3, 4, 0x10, 0x10, 2, 1)};
static const struct message KONE_XTD_BACK = PLAIN(HL_FEATURE, 16, PADDED(16, 0x10, 0x10, 0, 0xFF));
static const struct message KONE_PRO_AIR[] = {COLORS(HL_OUTPUT, 16, 10, 3, 2, 0, 0x10, 0x10, 0x0B, 0, 9, 100, 100, 100, 0x0B)};

static const struct table ROWS[] = {
    {IDS{0x1E7D2C88, 0x1E7D2DE1, 0}, 3, 0xFF01, 1, .lights = 2, MESSAGES(KONE_PRO), .before = 1, .back = &GIVE_BACK},
    {IDS{0x1E7D2DE6, 0}, 3, 0xFF01, 1, .lights = 1, MESSAGES(BURST_CORE), .before = 1, .back = &GIVE_BACK},
    {IDS{0x1E7D2E27, 0x1E7D2E2C, 0}, 0, 0x0B, 0, .lights = 11, MESSAGES(KONE_AIMO), .before = 1},
    {IDS{0x1E7D2E22, 0}, 0, 0x0B, 0, .lights = 4, MESSAGES(KONE_XTD), .back = &KONE_XTD_BACK},
    {IDS{0x1E7D2C8E, 0}, 2, 0xFF00, 1, .lights = 2, MESSAGES(KONE_PRO_AIR)}, /* its receiver */
    {IDS{0x1E7D2C92, 0}, 1, 0xFF13, 1, .lights = 2, MESSAGES(KONE_PRO_AIR)}, /* its cable */
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* Chosen: 2 ms after each report and 25 frames a second. The source gives no limit. */
    .report_gap = 2 * HL_MS, .frame_gap = 40 * HL_MS,
};
