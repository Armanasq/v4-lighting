/*
 * steelseries_zones: SteelSeries devices with a few lights (USB 1038): mousepads, mice, and keyboards with zones.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes without the report number 0 in front. What is sent, and nothing else:
 *
 *     Apex 3 TKL        output 64   21 ff, 8 colors                                       back: 22 ff, the rainbow it starts with
 *     Apex 3            output 32   0a 00 64 (full brightness) first; 0b 00, 10 colors
 *     QcK Prism         feature 524 0e with both colors; then output 64: 0d
 *     Rival 100 kind    output 9    07 00 01 (steady) first; 05 00 color
 *     Rival 300 kind    output 9    07 zone 01 (steady) first; 08 zone color, zones 1 and 2
 *     Rival 3           output 3    06 00 04 (steady) first; output 7: 05 00 zone color 64, zones 1 to 4
 *     Sensei, Rival 310 feature 35  5b 00 light 1000 ms, steady, one color twice
 *     Rival 600         feature 37  05 00 light 1000 ms, steady, one color twice
 *     Aerox             output 64   21 (1 << light), its color at 3 * light               back: 22 07, rainbow
 *     Aerox Wireless    output 63   21 01 light color, on the cable                       back: 22 ff, rainbow
 *                       the same with 40 added to the first byte through the receiver, which answers each
 *     Rival 5           output 64   21 ff 03, 10 colors                                   back: 22 ff 03, rainbow
 * With the report number 6 in front, for each light:
 *     Arctis Nova 3     output 521  06 aa, 01 for the right ear or 00, fixed bytes, the color at 2d; output 64: 06 a5, 02 or 01, 0a; 06 09 or 06 a3
 *
 * Most are live. The sources store colors with another report, which is never sent: 09 (Rival, with 06 before it on the Apex 3), 59
 * (Sensei). An Aerox does not keep colors at all: "the color settings are not saved in the onboard memory anymore" (rivalcfg,
 * doc/devices/aerox3.rst line 54, the same for the others). So the 11 (51 through the receiver) that both projects send afterwards stores
 * something else, and is never sent either. For the Apex 3 TKL OpenRGB says "does not appear to have persistent memory".
 * Whether the QcK stores its colors is not known: OpenRGB marks it as without saving, but also the Apex 3, for which it has a report
 * that saves. So it gets only a color that stands still ("keeps" in its family file).
 *
 * The Rival 5 may store each color: OpenRGB says that it "saves the current state automatically", rivalcfg that colors are "not saved in the onboard memory
 * anymore" (doc/devices/rival5.rst line 61). The last report of the Arctis Nova 3 is also what OpenRGB sends to save. So both count as storing.
 *
 * Asked first, and answered with two bytes by every one of them (10 00, or 90 00 for a Sensei or Rival 310): the version. See VERSION below.
 *
 * The receiver answers each report. Without an answer the mouse sleeps: OpenRGB passes over that, and here nothing more is sent for 30 s.
 * The rainbow of the Aerox is that of the factory (22), no source can bring the user's own setting back.
 *
 * Facts from two projects, the code is our own:
 * OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/SteelSeriesController: SteelSeriesApex8ZoneController.cpp lines 78 to 99 and its header
 * (Chris M, 23 Feb 2022, Paul K. Gerke, 27 Oct 2022), SteelSeriesApexTZoneController.cpp lines 45 to 80 (Edbgon, 6 Oct 2021),
 * SteelSeriesQCKMatController.cpp lines 51 to 100 (Edbgon, 22 May 2021), SteelSeriesRivalController.cpp lines 97 to 323 (B Horn, 13 May
 * 2020), SteelSeriesRival3Controller.cpp lines 46 to 77 (B Horn, 29 Aug 2021), SteelSeriesAerox3Controller.cpp lines 85 to 128 (Chris M,
 * 9 Jun 2022), SteelSeriesAerox5Controller.cpp SetColor (Bobby Quantum, 19 May 2024), SteelSeriesAeroxWirelessController.cpp lines 176 to 267 (Ensar S, 9 Sep 2024, Clari and JAO1988, 2 Oct 2026),
 * SteelSeriesRival5Controller.cpp UpdateLEDs (A Ingram, 20 Jul 2026), SteelSeriesArctisNova3Controller.cpp SetDirect, SelectZone and ApplyZone (Tomasz
 * Gorczyca, 18 Jul 2026), SteelSeriesControllerDetect.cpp lines 474 to 544.
 * rivalcfg 189ff05f (WTFPL, Fabien LOISON and others), rivalcfg/devices: rival100.py, rival110.py, rival300.py, rival310.py, rival3.py,
 * rival600.py, rival5.py, sensei310.py, sensei_ten.py, aerox*.py, and handlers/rgbgradient.py process_value.
 *
 * Where they differ: OpenRGB sends the Sensei's bytes as an output report and the Rival 600 another report (1c 27). Used here is what
 * rivalcfg sends. OpenRGB starts an Aerox with 2d, which sets its sensitivity: rivalcfg does without, and so does this. The fourth
 * light of an Aerox 5 or 9 in OpenRGB (26) is the color of a click for rivalcfg. That and the report for the brightness (23) are left out.
 * OpenRGB sends the Rival 106 and 110 (1816, 1729) 9 bytes, as here. rivalcfg sends 32 and says why (rival110.py line 4): the mouse needs
 * at least 9, and the maker's own program sends 32.
 * OpenRGB sends the Rival 5 its colors as a feature report, rivalcfg the same bytes as an output report, like to all other mice; so does this.
 * Not here: Rival 650, 700 and 710 (the sources disagree), Rival 3 Wireless (only OpenRGB
 * knows a color for it and does not say if it is stored). Never tried by this project on a real one.
 */
#include "hid_table.h"

#define IDS (const uint32_t[])
#define ROW(way_, size_, bytes_, at_, first_, count_) \
    {.way = way_, .size = size_, .bytes = bytes_, .spot = in_a_row, .at = at_, .step = 3, .first = first_, .count = count_}
#define REPORT(...) (const uint8_t[]){__VA_ARGS__}
#define PADDED(size, ...) (const uint8_t[size]){__VA_ARGS__}
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name

static const struct message APEX_3_TKL[] = {ROW(HL_OUTPUT, 65, PADDED(65, 0, 0x21, 0xFF), 3, 0, 8)};
static const struct message APEX_3_TKL_BACK = PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x22, 0xFF));

static const struct message APEX_3[] = {PLAIN(HL_OUTPUT, 33, PADDED(33, 0, 0x0A, 0, 100)), ROW(HL_OUTPUT, 33, PADDED(33, 0, 0x0B), 3, 0, 10)};

static const uint8_t QCK_COLORS[525] = {[1] = 0x0E, [3] = 2, [8] = 0xFF, 0x32, 0xC8, [0x0E] = 1, [0x14] = 0xFF, 0x32, 0xC8, [0x19] = 1, 1, 0, 1};
static const struct message QCK[] = {
    {.way = HL_FEATURE, .size = 525, .bytes = QCK_COLORS, .spot = in_a_row, .at = 5, .step = 12, .count = 2},
    PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x0D)),
};

static const struct message RIVAL_100[] = {PLAIN(HL_OUTPUT, 10, PADDED(10, 0, 7, 0, 1)), ROW(HL_OUTPUT, 10, PADDED(10, 0, 5), 3, 0, 1)};

static const struct message RIVAL_300[] = {
    PLAIN(HL_OUTPUT, 10, PADDED(10, 0, 7, 1, 1)), PLAIN(HL_OUTPUT, 10, PADDED(10, 0, 7, 2, 1)),
    ROW(HL_OUTPUT, 10, PADDED(10, 0, 8, 1), 3, 0, 1), ROW(HL_OUTPUT, 10, PADDED(10, 0, 8, 2), 3, 1, 1),
};

#define ZONE(zone) ROW(HL_OUTPUT, 8, REPORT(0, 5, 0, zone, 0, 0, 0, 100), 4, zone - 1, 1)
static const struct message RIVAL_3[] = {PLAIN(HL_OUTPUT, 4, REPORT(0, 6, 0, 4)), ZONE(1), ZONE(2), ZONE(3), ZONE(4)};

/* A gradient of one color: 1000 ms (e8 03), 1 at 0x14 for steady, 1 at 0x1c for one color, which then stands there twice. */
#define STEADY(light) {.way = HL_FEATURE, .size = 36, .bytes = (const uint8_t[36]){0, 0x5B, 0, light, 0xE8, 3, [0x14] = 1, [0x1C] = 1}, \
                       .spot = in_a_row, .at = 0x1D, .step = 3, .first = light, .count = 1, .twice = 3}
static const struct message SENSEI[] = {STEADY(0), STEADY(1)};

#define STRIP(light) {.way = HL_FEATURE, .size = 38, .bytes = (const uint8_t[38]){0, 5, 0, light, [8] = light, 0xE8, 3, [0x19] = 1, [0x1E] = 1}, \
                      .spot = in_a_row, .at = 0x1F, .step = 3, .first = light, .count = 1, .twice = 3}
static const struct message RIVAL_600[] = {STRIP(0), STRIP(1), STRIP(2), STRIP(3), STRIP(4), STRIP(5), STRIP(6), STRIP(7)};

#define SIDE(light) ROW(HL_OUTPUT, 65, PADDED(65, 0, 0x21, 1 << light), 3 + 3 * light, light, 1)
static const struct message AEROX[] = {SIDE(0), SIDE(1), SIDE(2)};
static const struct message AEROX_BACK = PLAIN(HL_OUTPUT, 3, REPORT(0, 0x22, 7));

#define PART(command, light) ROW(HL_OUTPUT, 64, PADDED(64, 0, command, 1, light), 4, light, 1)
static const struct message ON_CABLE[] = {PART(0x21, 0), PART(0x21, 1), PART(0x21, 2)};
static const struct message THROUGH_AIR[] = {PART(0x61, 0), PART(0x61, 1), PART(0x61, 2)};
static const struct message ON_CABLE_BACK = PLAIN(HL_OUTPUT, 64, PADDED(64, 0, 0x22, 0xFF)), THROUGH_AIR_BACK = PLAIN(HL_OUTPUT, 64, PADDED(64, 0, 0x62, 0xFF));

static const struct message RIVAL_5[] = {ROW(HL_OUTPUT, 65, PADDED(65, 0, 0x21, 0xFF, 3), 4, 0, 10)};
static const struct message RIVAL_5_BACK = PLAIN(HL_OUTPUT, 65, PADDED(65, 0, 0x22, 0xFF, 3));

/* What the bytes between are is not said. 98 3a and 96 look like times: 15000 and 150 ms. */
#define EAR(light, color, chosen, apply) \
    ROW(HL_OUTPUT, 521, PADDED(521, 6, 0xAA, color, [0x0D] = 0x98, 0x3A, [0x15] = 0x55, [0x17] = 0x96, [0x1D] = 1, [0x25] = 2, [0x30] = 0xFF), 0x2D, light, 1), \
    PLAIN(HL_OUTPUT, 64, PADDED(64, 6, 0xA5, chosen, 0x0A)), PLAIN(HL_OUTPUT, 64, PADDED(64, 6, apply))
static const struct message NOVA_3[] = {EAR(0, 1, 2, 9), EAR(1, 0, 1, 0xA3)};

/* The version of the firmware. OpenRGB and rivalcfg ask a Rival 3 and a Rival 300 for it, rivalcfg and libratbag (f77322f9) the Rival 100 and the
 * Sensei, only libratbag the Rival 600. Nobody has a question for the Rival 106 and 110, the QcK and the Apex 3. */
static const struct message VERSION = PLAIN(HL_OUTPUT, 3, REPORT(0, 0x10, 0)), VERSION_90 = PLAIN(HL_OUTPUT, 3, REPORT(0, 0x90, 0));

#define VENDOR_PAGE .page = 0xFFC0, .usage = 1
static const struct table ROWS[] = {
    {IDS{0x10381622, 0}, 1, VENDOR_PAGE, .lights = 8, MESSAGES(APEX_3_TKL), .back = &APEX_3_TKL_BACK},
    {IDS{0x1038161A, 0}, 3, .lights = 10, MESSAGES(APEX_3), .before = 1, .slower = 100},
    {IDS{0x1038150A, 0x1038150D, 0x10381514, 0x10381516, 0x10381518, 0x1038151A, 0x1038151C, 0x1038151E, 0x10381520, 0}, 0, .lights = 2, MESSAGES(QCK)},
    {IDS{0x10381702, 0x1038170C, 0x10381814, 0}, 0, .hello = &VERSION, .lights = 1, MESSAGES(RIVAL_100), .before = 1},
    {IDS{0x10381729, 0x10381816, 0}, 0, .lights = 1, MESSAGES(RIVAL_100), .before = 1},
    {IDS{0x10381392, 0x10381394, 0x10381710, 0x10381714, 0x10381716, 0x10381718, 0x1038171A, 0}, 0, .hello = &VERSION, .lights = 2, MESSAGES(RIVAL_300), .before = 2},
    {IDS{0x10381824, 0x1038184C, 0}, 3, .hello = &VERSION, .lights = 4, MESSAGES(RIVAL_3), .before = 1},
    {IDS{0x1038171E, 0x10381720, 0x10381722, 0x10381736, 0x10381832, 0x10381834, 0}, 0, .hello = &VERSION_90, .lights = 2, MESSAGES(SENSEI)},
    {IDS{0x10381724, 0x1038172E, 0}, 0, .hello = &VERSION, .lights = 8, MESSAGES(RIVAL_600)},
    {IDS{0x10381836, 0x10381850, 0}, 3, VENDOR_PAGE, .lights = 3, MESSAGES(AEROX), .back = &AEROX_BACK},
    {IDS{0x1038183A, 0x10381854, 0x1038185A, 0x1038185E, 0x10381862, 0x1038187A, 0}, 3, VENDOR_PAGE, .lights = 3, MESSAGES(ON_CABLE), .back = &ON_CABLE_BACK},
    {IDS{0x10381838, 0x10381852, 0x10381858, 0x1038185C, 0x10381860, 0x10381878, 0x10381890, 0}, 3, VENDOR_PAGE, .lights = 3, MESSAGES(THROUGH_AIR),
     .back = &THROUGH_AIR_BACK, .answers = 1},
    {IDS{0x1038183C, 0x1038183E, 0}, 0, VENDOR_PAGE, .lights = 10, MESSAGES(RIVAL_5), .back = &RIVAL_5_BACK},
    {IDS{0x103812EC, 0}, 4, VENDOR_PAGE, .lights = 2, MESSAGES(NOVA_3), .whole = 1, .slower = 100},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* OpenRGB waits 2 ms after each report of an Aerox 5; for the others nobody gives a limit. Chosen: 2 ms, 25 frames a second.
     * With OpenRGB an Apex 3 stopped for two owners after minutes (issues 3494 and 2346), so it gets 10. */
    .report_gap = 2 * HL_MS, .frame_gap = 40 * HL_MS,
};
