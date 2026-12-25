/*
 * hyte_keeb: the HYTE Keeb TKL (USB 3402:0300), its keys and the ring of light around it.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the table is used.
 *
 * Bytes with the report number, always 0, in front. What is sent, and nothing else:
 *
 *     feature 00 04 f0    then 6 reports of 64 bytes: the colors of lights 0 to 127, the keys
 *     feature 00 04 f1    then 3 reports of 64 bytes: the colors of lights 0 to 63, of which 0 to 50 exist
 *
 * They are live. The keyboard goes on with its own effect wherever no frame comes, so a frame is repeated ten times a second;
 * new ones go out up to 30 times a second like in the maker's service. Nothing has to be given back. That service first writes the keyboard's settings to stop its effect, and
 * notes that the firmware crashes without pauses there. That is never sent here (04 06), nor profiles, keys, macros (04 02, f2, f3).
 * Without it the own effect may shine through for a moment.
 *
 * Told by number, page and size. Interface 2: in the service's test the four interfaces are read as hidraw0 to 3, and this page is on hidraw2.
 *
 * Adapted from OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/HYTEKeyboardController/HYTEKeyboardController.cpp and the keys in its
 * RGBController (Adam Honse, 30 Oct 2024). Facts only, no code, from github.com/hello-nexus/nexus-service 6184b92b (AGPL-3.0):
 * src/Peripherals/Hyte/Keeb/KeebProtocol.cs, KeebLayout.cs, KeebLightingFrameWriter.cs, tests/.../Keeb/LinuxHidParseTests.cs.
 * OpenRGB's faults that are not here: it sends memory that it never set for the places without a light, and reads past its colors in both parts;
 * it takes the ring for 63 lights. Never tried by this project on a real one.
 */
#include "hid_table.h"

/* The cell of 6 rows x 22 columns that each light shows. Lights of the ring show the key next to them, the wheel shows Esc. */
static const uint8_t CELLS[192] = {
    1, DARK, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, DARK, DARK, DARK, DARK, 23, 24, 25, 26, 27, 28, 29, 30, 31,
    32, 33, 34, 35, 36, 37, 38, 39, DARK, DARK, DARK, DARK, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61,
    DARK, DARK, DARK, DARK, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 80, 80, 1, 1, 3, DARK, DARK, DARK, DARK, 89, 89, 91,
    92, 93, 94, 95, 96, 97, 98, 99, 100, DARK, 102, 4, 104, 5, DARK, DARK, DARK, DARK, 111, 112, 113, DARK, 117, 117, 117, 117,
    117, DARK, 121, 122, 123, 124, 125, 126, 127, DARK, DARK, DARK, DARK, DARK, DARK,
    /* The ring: from the middle of the upper edge to the left, down, along the lower edge, up, and back. Then the wheel. */
    9, 8, 7, 6, 6, 5, 4, 3, 1, 1, 1, 23, 45, 67, 89, 111, 111, 112, 113, 113, 117, 117, 117, 117, 117, 117, 121, 121, 122, 123,
    124, 124, 125, 126, 127, 127, 104, 61, 61, 39, 17, 17, 16, 15, 14, 13, 12, 11, 10, 10, 1, DARK, DARK, DARK, DARK, DARK,
    DARK, DARK, DARK, DARK, DARK, DARK, DARK, DARK,
};

static uint16_t in_stream(const struct message *m, int light, int color)
{
    int place = (light - m->first) * 3 + color - m->count;
    return light >= m->first && place >= 0 && place < 64 ? (uint16_t)(1 + place) : 0;
}
#define START(part) {.way = HL_FEATURE, .size = 9, .bytes = (const uint8_t[9]){0, 4, part}}
#define PAGE(first_, number) {.way = HL_OUTPUT, .size = 65, .bytes = (const uint8_t[65]){0}, .spot = in_stream, .first = first_, .count = number * 64}
static const struct message ALL[] = {
    START(0xF0), PAGE(0, 0), PAGE(0, 1), PAGE(0, 2), PAGE(0, 3), PAGE(0, 4), PAGE(0, 5),
    START(0xF1), PAGE(128, 0), PAGE(128, 1), PAGE(128, 2),
};
static const struct table ROWS[] = {
    {(const uint32_t[]){0x34020300, 0}, 2, 0xFF11, 0xF0, 192, CELLS, 132, sizeof ALL / sizeof *ALL, 1, ALL, .whole = 1, .fades = 1},
};
static const struct tables TABLES = {ROWS, 1};

static int keeb_fits(const struct hl_facts *f)
{
    return table_fits(f) && hl_declared(f, 0xB0, 0) == 8 && hl_declared(f, 0x90, 0) == 64;
}

static const struct hl_family FAMILY = {
    .fits = keeb_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    /* 30 frames a second as in the maker's service. The pause between reports and the time of repeating are ours: no source says how long a frame stays. */
    .report_gap = 1 * HL_MS, .frame_gap = 33 * HL_MS, .again = 100 * HL_MS,
};
