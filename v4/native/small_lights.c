/*
 * small_lights: keyboards, a monitor, a sound bar, a gamepad and small lamps that take a color in one short report.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes with the report number in front, zeros after them left out. What is sent, and nothing else:
 *
 *     blink(1) mk2 and mk3       feature 01 63 color, 00 00 no fading, 01 or 02 which light
 *     Luxafor Flag               output 00 01 light 1 to 6, color, 64
 *     Lego Dimensions Toy Pad    output 00 55 0f b0 01 "(c) LEGO 2014" f7 before the first frame; 00 55 06 c0 02 pad 1 to 3, color, sum
 *     Gigabyte Aorus keyboards   feature 00 08 01 color, 32 for full brightness, 00, ff minus the sum
 *     Lenovo Legion K500         feature 00 14 00 5a; output 00 01 01 02 03, at 11 the color and after it the colors that the source always sends
 *     Lenovo Legion K510         output 04 00 00 06 38 00 00 00 00 06 for one color, 02 for full brightness, 00 01 00 color
 *     ViewSonic XG270QC          feature 02, 01 color 00 0a 00 for the light below and for the one behind, 01
 *     GameSir Nova 2 Lite        output 00 05 08 0a 01 03 color 00 sum
 *     Edifier Halo PixelBar      output 2e aa ec 6b 00 07, 00 00 00 00 01 ff ff sum to switch on; the same with 13 03 color 3c 01 sum
 *
 * blink(1) is live: its maker describes other commands to change the stored pattern (P) and to save it (W), which are never sent. The Luxafor Flag is
 * too: its maker says that it stays dark after a start if no color is set. Of the others no source says that they forget a color, and
 * OpenRGB marks those of Lenovo, ViewSonic and Edifier as saved by the device itself, so their families say "keeps": true, and the rest "unknown".
 * A device that declares other lengths for these reports than the ones here is left alone.
 *
 * Facts from these projects, the code is our own:
 * OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers: ThingMController/BlinkController.cpp lines 64 to 85 (Eric S, 1 Oct 2021),
 * LuxaforController/LuxaforController.cpp lines 51 to 88 (Adam Honse, 5 Sep 2024), LegoDimensionsToypadBaseController.cpp lines 53 to 102 (Morgan
 * Guimard, 2 Jun 2023), GigabyteAorusLaptopController.cpp lines 70 to 103 (Morgan Guimard, 5 Jun 2023), LenovoK500Controller.cpp lines 133 to 239
 * (MX1D, 10 Aug 2026), LenovoK510Controller.cpp lines 40 to 75 (Bnyro, 27 Oct 2025), VS_XG270QC_Controller.cpp lines 70 to 105,
 * GameSirController.cpp lines 46 to 71 (OpenRGB Community, 8 Aug 2026), EdifierHaloController.cpp lines 83 to 120 and 168 to 205 (Bartholomew Ho, 20 Jul 2026).
 * ThingM: docs/blink1-hid-commands.md and hardware/firmware_mk2/usb_descriptors.c of todbot/blink1 813b6662, descriptors.h of firmware-v30x in todbot/blink1mk3 ccf04e26.
 * Luxafor: "Luxafor Flag HID Reference", read on 25 Dec 2026. Lego: lego_dimensions_gateway.py of woodenphone/lego_dimensions_protocol, Dimensions.cpp of RPCS3.
 *
 * Unlike the source: it sends the Toy Pad 31 bytes, which has 32 in both other sources; and it does not find a blink(1) mk3, which has another usage page.
 * Never tried by this project on a real one.
 */
#include "hid_table.h"

#define IDS (const uint32_t[])
#define PADDED(size, ...) (const uint8_t[size]){__VA_ARGS__}
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name
#define COLOR(way_, size_, at_, light, ...) {.way = way_, .size = size_, .bytes = PADDED(size_, __VA_ARGS__), .spot = in_a_row, .at = at_, .step = 3, .first = light, .count = 1}
#define SUMMED(size_, at_, light, sum_, inverse_, way_, ...) {.way = way_, .size = size_, .bytes = PADDED(size_, __VA_ARGS__), .spot = in_a_row, .at = at_, .step = 3, \
                                                              .first = light, .count = 1, .sum = sum_, .inverse = inverse_}

#define BLINK(light) COLOR(HL_FEATURE, 9, 2, light, 1, 'c', [7] = light + 1)
static const struct message BLINK1[] = {BLINK(0), BLINK(1)};

#define FLAG(light) COLOR(HL_OUTPUT, 9, 3, light, 0, 1, light + 1, [6] = 100)
static const struct message LUXAFOR[] = {FLAG(0), FLAG(1), FLAG(2), FLAG(3), FLAG(4), FLAG(5)};

#define PAD(light) SUMMED(33, 6, light, 9, 0, HL_OUTPUT, 0, 0x55, 6, 0xC0, 2, light + 1)
static const struct message TOY_PAD[] = {
    PLAIN(HL_OUTPUT, 33, PADDED(33, 0, 0x55, 0x0F, 0xB0, 1, '(', 'c', ')', ' ', 'L', 'E', 'G', 'O', ' ', '2', '0', '1', '4', 0xF7)), PAD(0), PAD(1), PAD(2)};

static const struct message AORUS[] = {SUMMED(9, 3, 0, 8, 1, HL_FEATURE, 0, 8, 1, [6] = 50)};

static const struct message K500[] = {
    PLAIN(HL_FEATURE, 9, PADDED(9, 0, 0x14, 0, 0x5A)),
    COLOR(HL_OUTPUT, 65, 17, 0, 0, 1, 1, 2, 3, [21] = 255, 255, 255, 0, 0, 255, 0, 0, 0, 0, 255, 0, 255, 0, 255, 0, 255, 0, 255, 255, 0, 0, 0, 255, 255, 0)};
static const struct message K510[] = {COLOR(HL_OUTPUT, 64, 14, 0, 4, 0, 0, 6, 0x38, [9] = 6, 2, 0, 1)};

static const struct message XG270QC[] = {{.way = HL_FEATURE, .size = 167, .bytes = PADDED(167, 2, 1, [6] = 10, [8] = 1, [13] = 10, [15] = 1),
                                          .spot = in_a_row, .at = 2, .step = 7, .count = 2}};

static const struct message NOVA[] = {SUMMED(65, 6, 0, 10, 0, HL_OUTPUT, 0, 5, 8, 10, 1, 3)};

static const struct message PIXELBAR[] = {
    {.way = HL_OUTPUT, .size = 64, .bytes = PADDED(64, 0x2E, 0xAA, 0xEC, 0x6B, 0, 7, [10] = 1, 255, 255), .sum = 13},
    SUMMED(64, 8, 0, 13, 0, HL_OUTPUT, 0x2E, 0xAA, 0xEC, 0x6B, 0, 7, 0x13, 3, [11] = 0x3C, 1)};

static const struct table ROWS[] = {
    {IDS{0x27B801ED, 0}, 0, 0xFF00, 1, .lights = 2, MESSAGES(BLINK1), .sized = 1},      /* mk2 */
    {IDS{0x27B801ED, 0}, 0, 0xFFAB, 0x2000, .lights = 2, MESSAGES(BLINK1), .sized = 1}, /* mk3 */
    {IDS{0x04D8F372, 0}, 0, .lights = 6, MESSAGES(LUXAFOR), .sized = 1},
    {IDS{0x0E6F0241, 0}, 0, .lights = 3, MESSAGES(TOY_PAD), .before = 1, .sized = 1},
    {IDS{0x04147A3F, 0x04147A43, 0x04148005, 0}, 3, 0xFF01, 1, .lights = 1, MESSAGES(AORUS), .sized = 1},
    {IDS{0x17EF60D5, 0}, 3, .lights = 1, MESSAGES(K500), .before = 1, .whole = 1, .sized = 1},
    {IDS{0x17EF619A, 0}, 1, 0xFF1C, 0x92, .lights = 1, MESSAGES(K510), .sized = 1},
    {IDS{0x0543A002, 0}, 0, 1, HL_ANY, .lights = 2, MESSAGES(XG270QC), .sized = 1},
    {IDS{0x3537100F, 0x35371098, 0}, 2, 0xFF7A, 1, .lights = 1, MESSAGES(NOVA), .sized = 1},
    {IDS{0x2D99A106, 0}, 4, 0xFF14, 1, .lights = 1, MESSAGES(PIXELBAR), .before = 1, .whole = 1, .sized = 1},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    .report_gap = 5 * HL_MS, .frame_gap = 50 * HL_MS, /* chosen: no source gives a limit */
};
