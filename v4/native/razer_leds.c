/*
 * razer_leds: six older Razer mice and keypads and two speakers (USB 1532) that v4hid.c can't light: five get the color of each light in a report of
 * its own, the rows of the Orbweaver begin at column 1, and the speakers take reports with a number.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Razer's 90 bytes, with a 0 for the report number in front: status 0, transaction, 0 0 0, size, class, command, arguments, and at 88 the
 * exclusive or of bytes 2 to 87. Feature reports. What is sent, and nothing else:
 *
 *     Mamba 2012, Naga Epic Chroma,          03 01, 00 light, the color, for each light; 03 02, 00 light 00 to show it (static);
 *     DeathAdder Chroma, Tartarus Chroma     03 02, 00 light 04 to give it back (spectrum)
 *     Orbweaver Chroma                       03 0b, ff row, first and last column, colors, for rows 1 to 4; 03 0a, 05 00 to show them; 03 0a, 04 to give back
 *     Leviathan V2 X                         0f 03, 00 00 00 00 0d, 14 colors; 0f 02, 00 00 08 to show them; 0f 02, 00 00 03 to give back (spectrum)
 *     Leviathan V2                           the same with two rows, 00 00 row 00 08 and 9 colors each
 *
 * The speakers: number 07 in front of the 90 bytes for the V2 X, whose checksum also takes in the transaction; number 08 and 63 bytes for the V2.
 *
 * The 00 in front of each light is the storage byte: "NOSTORE" in OpenRazer's razercommon.h, where 01 is "VARSTORE". No other value is ever sent.
 *
 * Nothing is repeated on the Mamba and the Naga, which have a battery. The others get the picture again after a second, as in v4hid.c.
 * If OpenRazer's kernel driver has the device, it is left to that.
 *
 * Facts from two projects, the code is our own:
 * OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/RazerController: RazerController/RazerController.cpp (Adam Honse) lines 814 to 832, 944 to 952, 985
 * to 992, 1070 to 1098, 1505 to 1580, 1600 to 1665 and 1759 to 1810; RazerDevices.cpp (transaction, lights), RazerControllerDetect.cpp (interface).
 * OpenRazer 3.12.1 (GPL-2.0-or-later, Copyright (c) 2015 Terri Cain), driver/razercommon.h (storage, numbers of the lights),
 * daemon/openrazer_daemon/hardware (which have a battery).
 * They differ: OpenRazer has transaction 3F for the DeathAdder and the Naga, and switches each light on first (03 00, storing it). OpenRGB does neither, and
 * its way is used here: a light that was stored as off may stay dark.
 * The speakers are made after the recordings of the maker's own program in OpenRGB issues 3450 (V2 X) and 4002 (V2). OpenRGB sends the V2 number 07 and 90
 * bytes instead, and leaves the transaction out of the V2 X's checksum. Interface, rows and columns are the same in both. That the V2 shows its colors
 * after 0f 02 is from OpenRGB and from the V2 X: the recording begins later.
 * Never tried by this project on a real one.
 */
#include "hid_table.h"

static void checksum(uint8_t *report, uint16_t size)
{
    report[size - 2] = 0;
    for (int i = 3; i < size - 2; i++)
        report[size - 2] ^= report[i];
}
static void checksum_of_all(uint8_t *report, uint16_t size)
{
    checksum(report, size);
    report[size - 2] ^= report[2];
}
#define RAZER(transaction, length, command, ...) \
    .way = HL_FEATURE, .size = 91, .seal = checksum, .bytes = (const uint8_t[91]){0, 0, transaction, 0, 0, 0, length, 3, command, __VA_ARGS__}
#define COLOR(transaction, light, number) {RAZER(transaction, 5, 0x01, 0, light), .spot = in_a_row, .at = 11, .step = 3, .first = number, .count = 1}
#define EFFECT(transaction, light, effect) {RAZER(transaction, 3, 0x02, 0, light, effect)}
enum { WHEEL = 1, LOGO = 4, BACKLIGHT = 5, STATIC = 0, SPECTRUM = 4 };
#define MESSAGES(name) .messages = name, .count = sizeof name / sizeof *name

static const struct message MAMBA[] = {COLOR(0x3F, WHEEL, 0), EFFECT(0x3F, WHEEL, STATIC)};
static const struct message NAGA[] = {COLOR(0x1F, WHEEL, 0), COLOR(0x1F, BACKLIGHT, 1), EFFECT(0x1F, WHEEL, STATIC), EFFECT(0x1F, BACKLIGHT, STATIC)};
static const struct message DEATHADDER[] = {COLOR(0x1F, WHEEL, 0), COLOR(0x1F, LOGO, 1), EFFECT(0x1F, WHEEL, STATIC), EFFECT(0x1F, LOGO, STATIC)};
static const struct message TARTARUS[] = {COLOR(0x1F, BACKLIGHT, 0), EFFECT(0x1F, BACKLIGHT, STATIC)};
static const struct message MAMBA_BACK[] = {EFFECT(0x3F, WHEEL, SPECTRUM)}, TARTARUS_BACK[] = {EFFECT(0x1F, BACKLIGHT, SPECTRUM)};
static const struct message NAGA_BACK[] = {EFFECT(0x1F, WHEEL, SPECTRUM), EFFECT(0x1F, BACKLIGHT, SPECTRUM)};
static const struct message DEATHADDER_BACK[] = {EFFECT(0x1F, WHEEL, SPECTRUM), EFFECT(0x1F, LOGO, SPECTRUM)};

/* Rows of 5 lights. In the last one column 2 has no light. */
static uint16_t of_the_orbweaver(const struct message *m, int light, int color)
{
    int column = light - m->first;
    return column >= 0 && column < 5 ? (uint16_t)(13 + 3 * (column + (m->first == 15 && column)) + color) : 0;
}
#define ROW(number) {RAZER(0x3F, number == 4 ? 22 : 19, 0x0B, 0xFF, number, 1, number == 4 ? 6 : 5), .spot = of_the_orbweaver, .first = 5 * (number - 1)}
static const struct message ORBWEAVER[] = {ROW(1), ROW(2), ROW(3), ROW(4), {RAZER(0x3F, 2, 0x0A, 5, 0)}};
static const struct message ORBWEAVER_BACK[] = {{RAZER(0x3F, 1, 0x0A, 4)}};

/* The rests: the maker's program leaves about 14 ms between the V2's rows, and 31 ms between the V2 X's pictures. */
#define SPEAKER(number, size_, sum, length, command, ...) \
    .way = HL_FEATURE, .size = size_, .seal = sum, .rest = 14, .bytes = (const uint8_t[size_]){number, 0, 0x1F, 0, 0, 0, length, 0x0F, command, 0, 0, __VA_ARGS__}
#define SPEAKER_ROW(number, size_, sum, row, many) \
    {SPEAKER(number, size_, sum, 5 + 3 * many, 3, row, 0, many - 1), .spot = in_a_row, .at = 14, .step = 3, .first = row * many, .count = many}
static const struct message LEVIATHAN_X[] = {SPEAKER_ROW(7, 91, checksum_of_all, 0, 14), {SPEAKER(7, 91, checksum_of_all, 6, 2, 8)}};
static const struct message LEVIATHAN_X_BACK[] = {{SPEAKER(7, 91, checksum_of_all, 6, 2, 3)}};
static const struct message LEVIATHAN[] = {SPEAKER_ROW(8, 64, checksum, 0, 9), SPEAKER_ROW(8, 64, checksum, 1, 9), {SPEAKER(8, 64, checksum, 6, 2, 8)}};
static const struct message LEVIATHAN_BACK[] = {{SPEAKER(8, 64, checksum, 6, 2, 3)}};

#define ONLY(...) .products = (const uint32_t[]){__VA_ARGS__, 0}, .page = 1, .usage = 2, .sized = 1
#define BACK(name) .back = name, .backs = sizeof name / sizeof *name
static const struct table ROWS[] = {
    {ONLY(0x15320024, 0x15320025), .interface = 0, .lights = 1, MESSAGES(MAMBA), BACK(MAMBA_BACK), .once = 1},
    {ONLY(0x1532003E), .interface = 0, .lights = 2, MESSAGES(NAGA), BACK(NAGA_BACK), .once = 1},
    {ONLY(0x15320043), .interface = 0, .lights = 2, MESSAGES(DEATHADDER), BACK(DEATHADDER_BACK)},
    {ONLY(0x15320208), .interface = 2, .lights = 1, MESSAGES(TARTARUS), BACK(TARTARUS_BACK)},
    {ONLY(0x15320207), .interface = 2, .lights = 20, MESSAGES(ORBWEAVER), BACK(ORBWEAVER_BACK)},
    {.products = (const uint32_t[]){0x1532054A, 0}, .interface = 0, .page = 0x0C, .usage = 1, .sized = 1, .lights = 14, MESSAGES(LEVIATHAN_X), BACK(LEVIATHAN_X_BACK)},
    {.products = (const uint32_t[]){0x15320532, 0}, .interface = 2, .page = 0x0C, .usage = 1, .sized = 1, .lights = 18, MESSAGES(LEVIATHAN), BACK(LEVIATHAN_BACK)},
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = table_start, .frame = table_frame, .release = table_release,
    .report_gap = 2 * HL_MS, .frame_gap = 50 * HL_MS, .again = 1000 * HL_MS, /* OpenRGB leaves 1 ms, OpenRazer 0.6 ms. The rest is chosen */
};
