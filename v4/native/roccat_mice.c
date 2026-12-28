/*
 * roccat_mice: Roccat mice (USB 1e7d) that take live colors.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes with the report number in front. What is sent, and nothing else:
 *
 *     Kone Pro, Burst Pro, Burst Core  feature 0e 06 01 01 00 ff to take over; 0d 0b, 2 colors (the Core has 1); 0e 06 01 00 00 ff to give back
 *     Kone XP                          the same around feature 0d 7a, 20 times a color and ff ff ff (full brightness)
 *     Kone Aimo                        feature 0e 06 01 01 00 ff to take over; 0d 2e, 11 times a color and an empty byte
 *     Kone XTD                         feature 10 10 02 01, 4 colors; 10 10 00 ff to give back
 *     Kova (of 2016) and Nyth          feature 10 10 00 00 00 01, 03 for the Kova or 04 for the Nyth, 01 01 02, one color for the whole mouse twice;
 *                                      10 10 ff ff ff to give back. Nothing for 150 ms after each, as the source waits
 *     Kone Pro Air                     output  00 10 10 0b 00 09 64 64 64 0b, 2 colors; the same on its cable and through its receiver
 *
 * OpenRGB stores the settings of the Kone Pro, the Kone XP, the Bursts and the Kone XTD with report 06, and those of the Kone Pro Air
 * with 10 50. Neither is ever sent. It says of the Kone XTD that direct lighting is not saved. Whether the Kone Aimo stores
 * its colors is not known: Eruption sends it the same two reports 24 times a second.
 * OpenRGB stores the settings of the Kone XP before it takes over; Eruption takes over without that, and so does this. Both then ask the mouse
 * until it is ready, which this doesn't: a first picture that comes too early is lost, the next one is not.
 * Eruption also reads 3 bytes from the Kone Aimo after each frame and does nothing with them: left out here.
 *
 * Facts from two projects, the code is our own:
 * OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/RoccatController: RoccatKoneProController.cpp lines 53 to 89 (Garrett Denham,
 * 12 Jan 2024), RoccatBurstController.cpp lines 53 to 89 (Morgan Guimard, 24 Feb 2022), RoccatKoneAimoController.cpp lines 60 to 112
 * (Thibaud M, 17 Nov 2020), RoccatKoneXTDController.cpp lines 158 to 189 (Julian, 14 Oct 2026),
 * RoccatKoneXPController.cpp lines 153 to 170 and 259 to 290 (Mola19, 12 Jun 2024), RoccatKoneProAirController.cpp lines 51
 * to 119 (Plunti, 10 Jun 2024), RoccatControllerDetect.cpp lines 432 to 444.
 * Eruption 00edb6b9 (GPL-3.0-or-later, The Eruption Development Team), eruption/src: hwdevices/roccat_kone_aimo.rs lines 205 and 789 to 868,
 * roccat_kone_aimo_remastered.rs, roccat_kone_xp.rs lines 203 to 277 and 425 to 472,
 * constants.rs line 85. It fills the byte behind each color, which is empty in OpenRGB and here.
 *
 * roccat-tools 1e29179 (GPL-2.0-or-later, erazor_de): kova2016/libroccatkova2016/kova2016_gfx.c and nyth/libroccatnyth/nyth_gfx.c, the live colors
 * that games send, seen by its author on firmware 1.16 and 1.35; kova2016_talk.c and nyth_talk.c, how they end, which he could not try. He found that
 * only one of the two colors counts, for both lights. OpenRGB goes another way with the Kova: it writes its whole stored profile (06) for each color.
 *
 * Not here: Sense Aimo (the source stores its settings before it takes over), the keyboards (the same, on two interfaces).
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
#define FIVE(...) __VA_ARGS__, __VA_ARGS__, __VA_ARGS__, __VA_ARGS__, __VA_ARGS__
#define KEY 0, 0, 0, 0xFF, 0xFF, 0xFF /* a color, then full brightness */
static const struct message KONE_XP[] = {TAKE_OVER, COLORS(HL_FEATURE, 122, 2, 6, 20, 0x0D, 0x7A, FIVE(KEY), FIVE(KEY), FIVE(KEY), FIVE(KEY))};
static const struct message KONE_AIMO[] = {TAKE_OVER, COLORS(HL_FEATURE, 46, 2, 4, 11, 0x0D, 0x2E)};
static const struct message KONE_XTD[] = {COLORS(HL_FEATURE, 16, 4, 3, 4, 0x10, 0x10, 2, 1)};
static const struct message KONE_XTD_BACK = PLAIN(HL_FEATURE, 16, PADDED(16, 0x10, 0x10, 0, 0xFF));
#define ONE_COLOR(model) \
    {{.way = HL_FEATURE, .size = 16, .bytes = PADDED(16, 0x10, 0x10, 0, 0, 0, 1, model, 1, 1, 2), .spot = in_a_row, .at = 10, .step = 3, .count = 1, .twice = 3}}
static const struct message KOVA[] = ONE_COLOR(3), NYTH[] = ONE_COLOR(4);
static const struct message ONE_COLOR_BACK = PLAIN(HL_FEATURE, 16, PADDED(16, 0x10, 0x10, 0xFF, 0xFF, 0xFF));
static const struct message KONE_PRO_AIR[] = {COLORS(HL_OUTPUT, 16, 10, 3, 2, 0, 0x10, 0x10, 0x0B, 0, 9, 100, 100, 100, 0x0B)};

static const struct table ROWS[] = {
    {IDS{0x1E7D2C88, 0x1E7D2DE1, 0}, 3, 0xFF01, 1, .lights = 2, MESSAGES(KONE_PRO), .before = 1, .back = &GIVE_BACK},
    {IDS{0x1E7D2DE6, 0}, 3, 0xFF01, 1, .lights = 1, MESSAGES(BURST_CORE), .before = 1, .back = &GIVE_BACK},
    {IDS{0x1E7D2C8B, 0}, 3, 0xFF01, 1, .lights = 20, MESSAGES(KONE_XP), .before = 1, .back = &GIVE_BACK, .sized = 1},
    {IDS{0x1E7D2E27, 0x1E7D2E2C, 0}, 0, 0x0B, 0, .lights = 11, MESSAGES(KONE_AIMO), .before = 1},
    {IDS{0x1E7D2E22, 0}, 0, 0x0B, 0, .lights = 4, MESSAGES(KONE_XTD), .back = &KONE_XTD_BACK},
    {IDS{0x1E7D2CEE, 0x1E7D2CEF, 0x1E7D2CF0, 0}, 0, 0x0B, 0, .lights = 1, MESSAGES(KOVA), .back = &ONE_COLOR_BACK, .sized = 1, .slower = 167, .pause = 150},
    {IDS{0x1E7D2E7C, 0x1E7D2E7D, 0}, 0, .lights = 1, MESSAGES(NYTH), .back = &ONE_COLOR_BACK, .sized = 1, .slower = 167, .pause = 150}, /* the source names no page */
    {IDS{0x1E7D2C8E, 0}, 2, 0xFF00, 1, .lights = 2, MESSAGES(KONE_PRO_AIR)}, /* its receiver */
    {IDS{0x1E7D2C92, 0}, 1, 0xFF13, 1, .lights = 2, MESSAGES(KONE_PRO_AIR)}, /* its cable */
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* Chosen: 2 ms after each report and 25 frames a second. The source gives no limit. */
    .report_gap = 2 * HL_MS, .frame_gap = 40 * HL_MS,
};
