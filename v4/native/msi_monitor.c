/*
 * msi_monitor: the lights on the back of MSI monitors whose light controller speaks the 0x72 layout (USB 1462:3fa4).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 0. Bytes with the report number in front. What is sent, and nothing else:
 *
 *     output, 64 bytes     01 b0, then zeros: which layout does it speak? It answers 01 5a, a byte, and the number of the layout
 *     feature, 168 bytes   72, twice the same block of 11 bytes: 01 for its own still picture, the color of light 0, 00 speed, 64 for full
 *                          brightness, 00 00 00, 80 for "the colors below", 00; then 72 empty bytes, 24 colors, and 00 for "don't store"
 *
 * The last byte is 01 if a picture is to be kept in flash, says the source; allowed() lets out no other value than 00 there. The monitor's own
 * effect stays stored and is back when it was without power. One number stands for many models: the layout says how many lights there
 * are and at which end the first one is. A layout that is not in the table below gets nothing but the question: those with two runs of lights
 * (11, 13, 15), with the older report 71 (1 to 7) and with the long report 30 (31, 47), as the source has not proven or not written them.
 * Left out too are 8 and 42, whose lights form a ring and a C: the source says that nobody has mapped them.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), the code is our own: Controllers/MSIMonitorController, MSIMonitorController.cpp lines 30 to 35, 155 to
 * 207 and 209 to 285 (Andy Herbert, 4 Jun 2026), RGBController_MSIMonitor72.cpp lines 508 to 552 (Ken Sanislo, 19 Jul 2026) and MSIMonitorControllerDetect.cpp
 * lines 19 to 116. There, only layout 34 was seen on a monitor (MPG 322URX QD-OLED); the others come from a table of the maker.
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { QUESTION = 64, PICTURE = 168, BLOCK = 11, FIRST = 95, SLOTS = 24, STORE = 167 };

/* How many lights a layout has, and whether its first one is at the right end. */
static const struct layout { uint8_t version, lights, from_right; } LAYOUTS[] = {
    {5, 12, 1}, {10, 9, 0}, {12, 9, 0}, {14, 14, 0}, {17, 8, 1}, {20, 12, 0}, {21, 18, 0}, {22, 24, 0}, {24, 12, 0}, {25, 24, 0}, {28, 9, 0},
    {29, 24, 1}, {30, 21, 1}, {32, 7, 0}, {33, 7, 0}, {34, 9, 0}, {36, 9, 0}, {37, 22, 0}, {38, 20, 0}, {39, 8, 1}, {40, 12, 0}, {41, 14, 1},
    {43, 21, 0}, {44, 9, 0}, {46, 9, 0},
};
static const uint8_t ASK[QUESTION] = {1, 0xB0};

static const struct layout *layout_of(int version)
{
    for (size_t i = 0; i < sizeof LAYOUTS / sizeof *LAYOUTS; i++)
        if (LAYOUTS[i].version == version)
            return &LAYOUTS[i];
    return NULL;
}

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x1462 && f->product == 0x3FA4 && f->interface == 0;
}

/* Where the color of a light stands. Light 0 is always the left one. */
static int spot(const struct layout *l, int light) { return FIRST + 3 * (l->from_right ? l->lights - 1 - light : light); }

static void fill(const struct layout *l, const uint8_t *rgb, uint8_t report[PICTURE])
{
    memset(report, 0, PICTURE);
    report[0] = 0x72;
    for (int at = 1; at <= 1 + BLOCK; at += BLOCK) {
        report[at] = 1;
        memcpy(report + at + 1, rgb, 3);
        report[at + 5] = 100;
        report[at + 9] = 0x80;
    }
    for (int light = 0; light < l->lights; light++)
        memcpy(report + spot(l, light), rgb + light * 3, 3);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way == HL_OUTPUT)
        return size == QUESTION && !memcmp(r, ASK, QUESTION);
    const struct layout *l = layout_of(h->version);
    if (way != HL_FEATURE || !l || size != PICTURE || r[STORE])
        return 0;
    uint8_t rgb[SLOTS * 3] = {0}, again[PICTURE];
    for (int light = 0; light < l->lights; light++)
        memcpy(rgb + light * 3, r + spot(l, light), 3);
    fill(l, rgb, again);
    return !memcmp(r, again, PICTURE);
}

static int start(struct hl *h)
{
    static const uint8_t ANSWER[] = {1, 0x5A};
    uint8_t answer[QUESTION];
    if (hl_declared(&h->facts, 0xB0, 0x72) != PICTURE - 1 || hl_declared(&h->facts, 0x90, 1) != QUESTION - 1)
        return -EOPNOTSUPP;
    hl_drop(h);
    int error = hl_send(h, HL_OUTPUT, ASK, sizeof ASK), got = error ? error : hl_answer(h, ANSWER, sizeof ANSWER, answer, sizeof answer);
    if (got < 4)
        return got < 0 ? got : -EPROTO;
    const struct layout *l = layout_of(answer[3]);
    if (!l)
        return -EOPNOTSUPP;
    h->version = l->version;
    h->lights = l->lights;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t report[PICTURE];
    (void)old;
    fill(layout_of(h->version), rgb, report);
    return hl_send(h, HL_FEATURE, report, sizeof report);
}

/* The source has no way back to the monitor's own effect but switching it off and on: a soft white stays until then. */
static int release(struct hl *h)
{
    uint8_t soft[SLOTS * 3];
    memset(soft, 32, sizeof soft);
    return frame(h, soft, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* 5 ms as in the source: the monitor is busy with a report for tens of ms and shares its USB plug with others. 20 frames a second: chosen. */
    .report_gap = 5 * HL_MS, .frame_gap = 50 * HL_MS,
};
