/*
 * coolermaster_masterkeys: the keyboards MasterKeys Pro L (2516:003b) and Pro S (2516:003c) of Cooler Master, the ones with a color for each key.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Every report is an output report of 64 bytes without a number, so 0 is in front. The keyboard answers each one with 64 bytes. What is sent,
 * and nothing else:
 *
 *     01 02                       which version? Asked first, as the maker's program does, and answered by 05 00
 *     41 02                       the computer controls the lights
 *     c0 02 place 00 colors       16 colors, red first, for the key numbers from place x 8. Eight reports, places 0 to 14, are all keys
 *     41 00                       the keyboard controls its lights again
 *
 * 41 00 is the default of the keyboard. It is all that gives the lights back, so after a crash the keyboard stays under the control of the computer
 * and keeps the last picture until the next hand-back, also one without a picture before, or until it is plugged in again. Never sent: 50 55, which saves, and 51, which changes profiles and effects.
 *
 * Two sources agree on the messages and the numbers of the keys. Only libcmmk has P1 to P4 of the Pro L (101, 109, 117, 119), and only OpenRGB
 * the two keys that a European Pro S has more (89, 100):
 *  libcmmk 7d33287d (LGPL-3.0-or-later; its files name no author), src/libcmmk.c lines 179 to 200, 484 to 489 and 1020 to 1056, src/mappings
 *  (ansi and iso) and PROTOCOL.md, which says that 41 02 is also what the maker's own SDK uses. Facts only.
 *  OpenRGB a4d6ce27, CMKeyboardV1Controller.cpp lines 365 to 412, CMKeyboardAbstractController.cpp lines 88 to 134 and CMKeyboardDevices.cpp
 *  lines 18 to 48, by Tam D (too.manyhobbies), GPL-2.0-or-later. Adapted.
 * The maker's SDK is a program library for Windows: its documents say nothing about USB.
 *
 * Stored: OpenRGB marks its whole page for Cooler Master keyboards, three generations, as "saves automatically"
 * (RGBController_CMKeyboardController.cpp, line 19), but its code never sends 50 55 for these colors. PROTOCOL.md says that 50 55 is what saves
 * the changes of a profile, and that under 41 02 the keyboard simply waits for colors.
 *
 * On one Pro S single keys could only be lit after a firmware update (OpenRGB, merge request 467).
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 65, REPORTS = 8, EACH = 16, HELLO = 0x01, CONTROL = 0x41, COLORS = 0xC0, KEYBOARD = 0, COMPUTER = 2, NO = 255 };
enum { L_ROWS = 6, L_COLUMNS = 22, S_ROWS = 6, S_COLUMNS = 18 };

/* The number of each key by its place, row after row. */
static const uint8_t PRO_L[L_ROWS * L_COLUMNS] = {
    11, 22, 30, 25, 27, NO,  7, 51, 57, 62, NO, 86, 87, 83, 85, 79, 72,  0, 101, 109, 117, 119,
    14, 15, 23, 31, 39, 38, 46, 47, 55, 63, 71, 70, 54, NO, 81,  3,  1,  2, 100, 108, 116, 118,
     9,  8, 16, 24, 32, 33, 41, 40, 48, 56, 64, 65, 49, NO, 82, 94, 92, 88,  96, 104, 112, 110,
    17, 10, 18, 26, 34, 35, 43, 42, 50, 58, 66, 67, 68, NO, 84, NO, NO, NO,  97, 105, 113,  NO,
    73, 19, 12, 20, 28, 36, 37, 45, 44, 52, 60, 69, NO, NO, 74, NO, 80, NO,  98, 106, 114, 111,
     6, 90, 75, NO, NO, NO, 91, NO, NO, NO, 77, 78, 61, NO,  4, 95, 93,  5, 107,  NO, 115,  NO,
};
static const uint8_t PRO_S[S_ROWS * S_COLUMNS] = {
    96,  97, 98, 99, 104, NO, 105, 106, 112, 113, NO, 114, 67, 68, 69, 102, 103, 107,
     0,   1,  8,  9,  16, 17,  24,  25,  32,  33, 40,  41, 48, NO, 49,  56,  57,  64,
     2,   3, 10, 11,  18, 19,  26,  27,  34,  35, 42,  43, 50, NO, 51,  58,  59,  66,
     4,   5, 12, 13,  20, 21,  28,  29,  36,  37, 44,  45, 89, NO, 52,  NO,  NO,  NO,
     6, 100,  7, 14,  15, 22,  23,  30,  31,  38, 39,  46, NO, NO, 47,  NO,  61,  NO,
    91,  90, 92, NO,  NO, NO,  93,  NO,  NO,  NO, 94,  60, 95, NO, 54,  63,  62,  70,
};

static const uint8_t *keys_of(const struct hl *h, int *count)
{
    int small = h->facts.product == 0x003C;
    *count = small ? sizeof PRO_S : sizeof PRO_L;
    return small ? PRO_S : PRO_L;
}

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x2516 && (f->product == 0x003B || f->product == 0x003C) && f->interface == 1 && hl_declares(f, 0xFF00, 1) &&
           hl_declared(f, 0x90, 0) == SIZE - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    int count, used = 3; /* what is behind must be 0 */
    const uint8_t *keys = keys_of(h, &count);
    if (way != HL_OUTPUT || size != SIZE || r[0])
        return 0;
    if (r[1] == HELLO) {
        if (r[2] != 2)
            return 0;
    } else if (r[1] == COLORS) {
        if (r[2] != 2 || r[3] % 2 || r[3] >= REPORTS * 2 || r[4])
            return 0;
        for (used = 5; used < 5 + EACH * 3; used++) /* a color only where a key is */
            if (r[used] && !memchr(keys, r[3] * 8 + (used - 5) / 3, (size_t)count))
                return 0;
    } else if (r[1] != CONTROL || (r[2] != COMPUTER && r[2] != KEYBOARD)) {
        return 0;
    }
    while (used < SIZE && !r[used])
        used++;
    return used == SIZE;
}

/* Send a report and read what the keyboard says to it. */
static int say(struct hl *h, const uint8_t out[SIZE])
{
    uint8_t in[SIZE];
    int error = hl_send(h, HL_OUTPUT, out, SIZE), got = error ? error : hl_answer(h, out, 0, in, sizeof in);
    return got < 0 ? got : 0;
}

static int control(struct hl *h, uint8_t who) { return say(h, (uint8_t[SIZE]){0, CONTROL, who}); }

/* Something else on this number, which says nothing or another thing, gets no more than the question. */
static int start(struct hl *h)
{
    uint8_t in[SIZE];
    keys_of(h, &h->lights);
    hl_drop(h);
    int error = hl_send(h, HL_OUTPUT, (uint8_t[SIZE]){0, HELLO, 2}, SIZE), got = error ? error : hl_answer(h, (const uint8_t[]){5, 0}, 2, in, sizeof in);
    return got < 0 ? got : 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t all[REPORTS * EACH * 3] = {0};
    int count, error = old ? 0 : control(h, COMPUTER);
    const uint8_t *keys = keys_of(h, &count);
    for (int i = 0; i < count; i++)
        if (keys[i] != NO)
            memcpy(all + keys[i] * 3, rgb + i * 3, 3);
    for (int i = 0; i < REPORTS && !error; i++) {
        uint8_t out[SIZE] = {0, COLORS, 2, (uint8_t)(i * 2)};
        memcpy(out + 5, all + i * EACH * 3, EACH * 3);
        error = say(h, out);
    }
    return error;
}

static int release(struct hl *h) { return control(h, KEYBOARD); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0, /* no source says how fast it may go */
};
