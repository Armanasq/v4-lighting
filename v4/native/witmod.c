/*
 * witmod: keyboards on the Witmod boards GK8110 and GK8120, sold as Dark Project KD87A and KD104A, Red Square Keyrox TKL Classic and others, all with
 * the USB number 0416:c345. See hid_light.h for the rules that every driver keeps.
 *
 * Every report is an output report of 64 bytes with the number 1. What is sent, and nothing else:
 *
 *     01 0d                          which board? The answer has a text like "2M252,01,KB,JC,GK8120SKRGB,V1.04.04"
 *     01 07 00 00 00 00 0a 04        show the colors of the computer, full brightness. Before the first frame
 *     01 0f 00 00 part length        eight parts, 0 to 7; from byte 6 on 54 bytes of color, 18 in the last one
 *
 * The number is that of a chip maker, so a board that names itself neither GK8110 nor GK8120 gets nothing but the question.
 *
 * Stored: OpenRGB marks the whole keyboard as saving by itself. No source can read the effect before, so a soft white stays.
 *
 * Adapted from OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/WitmodKeyboardController/: WitmodKeyboardController.cpp (vlack, 3 May 2023) and the numbers of
 * the keys in RGBController_WitmodKeyboard.cpp. Not as there: it takes every board that does not answer for a GK8110 and lights it.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { int columns; }; /* of the app's grid that have keys: 22, or 18 without the numbers */
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 64, HEAD = 6, PARTS = 8, ROWS = 6, COLUMNS = 22 };

/* The number of each key in the app's grid. Its color stands at number - 1 of a row of 8 x 64 bytes, 0: no key. */
static const uint16_t KEYS[ROWS * COLUMNS] = {
    0, 7, 0, 13, 16, 19, 22, 28, 31, 34, 37, 40, 43, 46, 49, 52, 55, 58, 0, 0, 0, 0,
    0, 83, 86, 89, 92, 95, 98, 101, 104, 107, 110, 113, 116, 119, 135, 138, 141, 144, 147, 150, 153, 156,
    0, 159, 162, 165, 168, 171, 174, 177, 180, 183, 186, 199, 202, 205, 211, 214, 217, 220, 223, 226, 229, 232,
    0, 235, 241, 244, 247, 250, 263, 266, 269, 272, 275, 278, 281, 284, 287, 0, 0, 0, 299, 302, 305, 0,
    0, 311, 314, 327, 330, 333, 336, 339, 342, 345, 348, 351, 354, 0, 363, 0, 369, 0, 375, 378, 391, 394,
    0, 397, 400, 403, 0, 0, 0, 415, 0, 0, 0, 427, 430, 433, 436, 442, 455, 458, 0, 461, 467, 0,
};
static const uint8_t QUESTION[SIZE] = {1, 0x0D}, LIVE[SIZE] = {1, 7, [6] = 0x0A, 4};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x0416 && f->product == 0xC345 && f->interface == 2 && hl_declared(f, 0x90, 1) == SIZE - 1;
}

static void fill(int columns, int part, const uint8_t *rgb, uint8_t *report)
{
    memset(report, 0, SIZE);
    memcpy(report, (const uint8_t[]){1, 0x0F, 0, 0, (uint8_t)part, part == PARTS - 1 ? 18 : 54}, HEAD);
    for (int i = 0; i < ROWS * COLUMNS; i++)
        if (KEYS[i] && i % COLUMNS < columns && KEYS[i] / SIZE == part)
            memcpy(report + KEYS[i] % SIZE - 1, rgb + i * 3, 3);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    uint8_t rgb[ROWS * COLUMNS * 3] = {0}, again[SIZE];
    if (way != HL_OUTPUT || size != SIZE)
        return 0;
    if (!memcmp(r, QUESTION, SIZE))
        return 1;
    if (!h->own.columns || r[4] >= PARTS)
        return 0;
    if (!memcmp(r, LIVE, SIZE))
        return 1;
    for (int i = 0; i < ROWS * COLUMNS; i++) /* the colors are taken out, filled in again, and all bytes compared */
        if (KEYS[i] && KEYS[i] / SIZE == r[4])
            memcpy(rgb + i * 3, r + KEYS[i] % SIZE - 1, 3);
    fill(h->own.columns, r[4], rgb, again);
    return !memcmp(r, again, SIZE);
}

static int start(struct hl *h)
{
    uint8_t in[SIZE + 1] = {0};
    hl_drop(h);
    int error = hl_send(h, HL_OUTPUT, QUESTION, SIZE), got = error ? error : hl_answer(h, QUESTION, 2, in, SIZE);
    h->lights = ROWS * COLUMNS;
    if (got < 0)
        return got;
    for (int i = 2; i < SIZE; i++) /* the text begins behind some zeros */
        if (!strncmp((const char *)in + i, "GK8110", 6) || !strncmp((const char *)in + i, "GK8120", 6))
            h->own.columns = in[i + 4] == '2' ? COLUMNS : 18;
    return h->own.columns ? 0 : -EPROTONOSUPPORT;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t out[SIZE];
    int error = old ? 0 : hl_send(h, HL_OUTPUT, LIVE, SIZE);
    for (int part = 0; part < PARTS && !error; part++) {
        fill(h->own.columns, part, rgb, out);
        error = hl_send(h, HL_OUTPUT, out, SIZE);
    }
    return error;
}

static int release(struct hl *h)
{
    uint8_t soft[ROWS * COLUMNS * 3];
    memset(soft, 32, sizeof soft);
    return frame(h, soft, soft); /* not the mode: if nothing was shown yet, its own light stays */
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 10 * HL_MS, .frame_gap = 200 * HL_MS, /* the source waits 10 ms after 07 and after the last part, and says that it is necessary */
};
