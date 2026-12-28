/*
 * razer_keys: two Razer keyboards and 13 Blade laptops (USB 1532) that take their colors on interface 1, which also reports keys.
 * Only for native/key_light.c: the app itself never opens this interface. See hid_light.h for the rules that every driver keeps, hid_keys.h for
 * how such an interface is opened, and hid_table.h for how the tables are used.
 *
 * Razer's 90 bytes, with a 0 for the report number in front: status 0, transaction, 0 0 0, size, class, command, arguments, and at 88 the
 * exclusive or of bytes 2 to 87. Feature reports. What is sent, and nothing else:
 *
 *     02 00 81                                            asks for the version, once. A device that does not answer it gets nothing more
 *     46 03 0b, ff row 00 last, colors                    a row. Then 02 03 0a, 05 00 shows all rows, and 01 03 0a, 04 gives the lights back (spectrum)
 *     47 0f 03, 00 00 row 00 last, colors                 the same for the Cynosa Chroma Pro, with 0c 0f 02, 00 00 08 and 06 0f 02, 00 05 03
 *
 * Nothing is stored: the byte for it is 0, "NOSTORE", wherever the report has one. No other value is ever sent.
 *
 * Facts from OpenRazer 3.12.1 (GPL-2.0-or-later, Copyright (c) 2015 Terri Cain and others), driver/razerkbd_driver.c: interface 1 and 600 us lines 398 to
 * 402, version 2301, rows 4660 to 4776, showing them 3974 to 4088, spectrum 2709 to 2847; the reports in driver/razerchromacommon.c. The code is our own.
 * If OpenRazer's kernel driver has the device, it is left to that. Never tried by this project on a real one.
 */
#include "hid_table.h"

static void checksum(uint8_t *report, uint16_t size)
{
    report[size - 2] = 0;
    for (int i = 3; i < size - 2; i++)
        report[size - 2] ^= report[i];
}
#define RAZER(transaction, length, class, command, ...) \
    .way = HL_FEATURE, .size = 91, .seal = checksum, .bytes = (const uint8_t[91]){0, 0, transaction, 0, 0, 0, length, class, command, __VA_ARGS__}
#define ROW(row, columns) {RAZER(0xFF, 0x46, 3, 0x0B, 0xFF, row, 0, columns - 1), .spot = in_a_row, .at = 13, .step = 3, .first = row * columns, .count = columns}
#define PICTURE(columns) {ROW(0, columns), ROW(1, columns), ROW(2, columns), ROW(3, columns), ROW(4, columns), ROW(5, columns), {RAZER(0xFF, 2, 3, 0x0A, 5, 0)}}
static const struct message KEYBOARD[] = PICTURE(22), BLADE_16[] = PICTURE(16), BLADE_17[] = PICTURE(17), BLADE_19[] = PICTURE(19);
static const struct message BACK = {RAZER(0xFF, 1, 3, 0x0A, 4)};
#define EXTENDED(row) {RAZER(0x3F, 0x47, 0x0F, 3, 0, 0, row, 0, 21), .spot = in_a_row, .at = 14, .step = 3, .first = row * 22, .count = 22}
static const struct message CYNOSA[] = {EXTENDED(0), EXTENDED(1), EXTENDED(2), EXTENDED(3), EXTENDED(4), EXTENDED(5), {RAZER(0x3F, 0x0C, 0x0F, 2, 0, 0, 8)}};
static const struct message CYNOSA_BACK = {RAZER(0x3F, 6, 0x0F, 2, 0, 5, 3)};
static const struct message VERSION = {RAZER(0xFF, 2, 0, 0x81)};

#define MODELS(columns, messages_, back_, ...) \
    {.products = (const uint32_t[]){__VA_ARGS__, 0}, .interface = 1, .question = &VERSION, .hello = &VERSION, .lights = 6 * columns, .messages = messages_, .count = 7, .back = &back_}
static const struct table ROWS[] = {
    MODELS(22, CYNOSA, CYNOSA_BACK, 0x1532022C),
    MODELS(22, KEYBOARD, BACK, 0x15320237),
    MODELS(16, BLADE_16, BACK, 0x1532024B, 0x1532026E, 0x1532028B, 0x1532029E, 0x1532029F, 0x153202A0, 0x153202B6, 0x153202B8, 0x153202C5),
    MODELS(17, BLADE_17, BACK, 0x153202C6, 0x153202E0),
    MODELS(19, BLADE_19, BACK, 0x153202C7, 0x153202E1),
};
static const struct tables TABLES = {ROWS, sizeof ROWS / sizeof *ROWS};

/* The answer is a feature report. An input report would be what is typed, and nobody may ask for that here. */
static int may(const struct hl *h, enum hl_way way, const uint8_t *report, size_t size)
{
    return way == HL_ASK ? size == 91 && !report[0] : table_allowed(h, way, report, size);
}

static int start(struct hl *h)
{
    (void)table_start; /* it waits for an input report, which can't be read here */
    h->own.table = table_for(&h->facts);
    h->lights = h->own.table->lights;
    for (int tries = 0; tries < 5; tries++) {
        uint8_t report[91];
        fill(h->own.table, &VERSION, NULL, report);
        int error = hl_send(h, HL_FEATURE, report, sizeof report);
        memset(report, 0, sizeof report);
        int got = error ? error : hl_ask(h, report, sizeof report);
        if (got < 0)
            return got;
        /* status 2: done, 1: busy, which counts too once the answer is to this question */
        if (got == sizeof report && report[7] == 0 && report[8] == 0x81 && (report[1] == 1 || report[1] == 2)) {
            h->version = report[9] << 8 | report[10];
            return 0;
        }
        hl_keep(&h->last_report, 10 * HL_MS); /* as the source waits */
    }
    return -EPROTONOSUPPORT;
}

static const struct hl_family FAMILY = {
    .fits = table_fits, .allowed = may, .start = start, .frame = table_frame, .release = table_release, .keyed = 1,
    .report_gap = 1 * HL_MS, .frame_gap = 40 * HL_MS, .again = 1000 * HL_MS, /* the source leaves 0.6 ms. The rest is as in v4hid.c */
};
