/*
 * lg_monitor: the 48 lights on the back of the LG 27GN950-B (USB 043e:9a8a).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Interface 1, output reports of 64 bytes after the report number 0. A message is 53 43, a command, 02, its length, its data, all bytes before this
 * one combined with XOR, 45 44. What is sent, and nothing else:
 *
 *     53 43 cf 02 02 01 00 crc 45 44     switch the lights on
 *     53 43 ca 02 02 03 08 crc 45 44     show what comes from the computer
 *     53 43 c1 02 91 00, 48 colors, crc 45 44     the picture, cut into 3 reports
 *
 * It is live: the source repeats the picture after half a second without a change, or the monitor falls back to its own effect, and it is the only
 * mode there that is not marked as saved by the monitor itself. So nothing has to be sent to give the lights back. That the lights are on may stay.
 *
 * A middle report has no mark of its own. If its first two bytes are 53 43 by chance, it could be taken for a message: then the second one is
 * 42, one step darker in one color. The source does not do that.
 *
 * Facts from OpenRGB a4d6ce27 (GPL-2.0-or-later), the code is our own: Controllers/LGMonitorController, LGMonitorController.cpp lines 51 to 108, 151 to
 * 174, 195 to 213 and 239 to 249, LGMonitorController.h, RGBController_LGMonitor.cpp lines 40 to 43 and 165 to 177 (Morgan Guimard, 11 Oct 2023).
 * The 38GL950G (043e:9a57) is not here: the source has switched it off, because nobody tried it. Never tried by this project on a real one.
 */
struct hl_state { int taken; }; /* the monitor was told to show our colors */
#define HL_STATE
#include "hid_light.h"

enum { LIGHTS_ = 48, REPORT = 65, PIECE = 64, PIECES = 3, HEAD = 6, SUM = HEAD + LIGHTS_ * 3 };

static uint8_t combined(const uint8_t *data, int count)
{
    uint8_t sum = 0;
    while (count--)
        sum ^= *data++;
    return sum;
}

static void command(uint8_t report[REPORT], uint8_t what, uint8_t which, uint8_t value)
{
    const uint8_t start[] = {0, 'S', 'C', what, 2, 2, which, value};
    memset(report, 0, REPORT);
    memcpy(report, start, sizeof start);
    report[8] = combined(report + 1, 7);
    report[9] = 'E';
    report[10] = 'D';
}
static void lights_on(uint8_t report[REPORT]) { command(report, 0xCF, 1, 0); }
static void from_here(uint8_t report[REPORT]) { command(report, 0xCA, 3, 8); }

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x043E && f->product == 0x9A8A && f->interface == 1 && hl_declares(f, 0xFF01, 1);
}

/* A report that begins like a message must be one of the three. The others are colors: the end of a picture is known by its last bytes. */
static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    static const uint8_t START[] = {'S', 'C', 0xC1, 2, 0x91, 0};
    uint8_t known[REPORT];
    (void)h;
    if (way != HL_OUTPUT || size != REPORT || r[0])
        return 0;
    if (r[1] != 'S' || r[2] != 'C')
        return 1;
    lights_on(known);
    int same = !memcmp(r, known, REPORT);
    from_here(known);
    return same || !memcmp(r, known, REPORT) || !memcmp(r + 1, START, sizeof START);
}

static int start(struct hl *h)
{
    if (hl_declared(&h->facts, 0x90, 0) != PIECE)
        return -EOPNOTSUPP;
    h->lights = LIGHTS_;
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t data[PIECES * PIECE] = {'S', 'C', 0xC1, 2, 0x91, 0}, report[REPORT];
    int error = 0;
    (void)old;
    if (!h->own.taken) {
        lights_on(report);
        error = hl_send(h, HL_OUTPUT, report, REPORT);
        from_here(report);
        error = error ? error : hl_send(h, HL_OUTPUT, report, REPORT);
    }
    memcpy(data + HEAD, rgb, LIGHTS_ * 3);
    for (int i = 1; i < PIECES; i++)
        if (data[i * PIECE] == 'S' && data[i * PIECE + 1] == 'C')
            data[i * PIECE + 1]--;
    data[SUM] = combined(data, SUM);
    data[SUM + 1] = 'E';
    data[SUM + 2] = 'D';
    report[0] = 0;
    for (int i = 0; i < PIECES && !error; i++) {
        memcpy(report + 1, data + i * PIECE, PIECE);
        error = hl_send(h, HL_OUTPUT, report, REPORT);
    }
    h->own.taken = !error;
    return error;
}

static int release(struct hl *h)
{
    h->own.taken = 0;
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 500 * HL_MS, /* the first two are chosen, the last is of the source */
};
