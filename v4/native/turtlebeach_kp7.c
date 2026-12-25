/*
 * turtlebeach_kp7: Turtle Beach Command Series KP7 keypad (USB 10f5:503a), 33 live colors in two reports.
 * See hid_light.h for the rules that every driver keeps, and hid_table.h for how the tables are used.
 *
 * Bytes with the report number in front. What is sent, and nothing else:
 *
 *     feature 0e 00 01 00 00  once, when it is opened: the colors of the computer instead of its own effect
 *     output  ef 00, then ef 01, each 64 bytes: 99 bytes, red green blue of light 0 to 32, 62 of them in the first report
 *
 * Both reports go out for each picture, and again after 50 ms: "The device reverts to its onboard hue shift effect if it stops hearing from the
 * host", says the source. So nothing is stored, and nothing has to be sent to give it back.
 *
 * Its interface 4 has other reports too, for macros and profiles. They are never sent. Both of these reports have to stand in the device's own
 * descriptor with these lengths, or it is not taken.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/TurtleBeachKP7Controller (Joe Peterson, 5 Aug 2026):
 * TurtleBeachKP7Controller.cpp lines 86 to 210 and its .h; the number of each light is from RGBController_TurtleBeachKP7.cpp lines 38 to 74,
 * adapted; TurtleBeachKP7ControllerDetect.cpp. The code is our own.
 * Never tried by this project on a real one.
 */
#include "hid_table.h"

/* For each light of the device its cell in 9 rows of 5: the 3 indicators, 7 rows of keys, the 2 lights at the wrist. */
static const uint8_t CELLS[33] = {
    6, 13, 16, 26, 18, 24, 32, 7, 10, 17, 20, 14, 28, 27, 8, 12, 22, 25, 19, 29, 33, 5, 11, 15, 21, 23, 38, 30, 0, 1, 2, 40, 41,
};
/* `at` is how many bytes of colors are in the reports before this one. One light has its blue in the second. */
static uint16_t of_a_page(const struct message *m, int light, int color)
{
    int at = light * 3 + color - m->at;
    return at >= 0 && at < 62 ? (uint16_t)(2 + at) : 0;
}
#define PAGE(number, before) {.way = HL_OUTPUT, .size = 64, .bytes = (const uint8_t[64]){0xEF, number}, .spot = of_a_page, .at = before}
static const struct message PAGES[] = {PAGE(0, 0), PAGE(1, 62)}, DIRECT = PLAIN(HL_FEATURE, 5, ((const uint8_t[]){0x0E, 0, 1, 0, 0}));

static const struct table ROWS[] = {
    {(const uint32_t[]){0x10F5503A, 0}, 4, .lights = 33, .cells = CELLS, .shown = 45, .messages = PAGES, .count = 2, .whole = 1, .fades = 1, .sized = 1,
     .question = &DIRECT},
};
static const struct tables TABLES = {ROWS, 1};

static int start(struct hl *h)
{
    int error = table_start(h);
    return error ? error : table_send(h, &DIRECT, DIRECT.bytes);
}

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = table_allowed, .start = start, .frame = table_frame, .release = table_release,
    .report_gap = 2 * HL_MS, .frame_gap = 50 * HL_MS, .again = 50 * HL_MS, /* the last is the source's, the others are chosen */
};
