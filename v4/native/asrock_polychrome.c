/*
 * asrock_polychrome: the lights of ASRock mainboards with Polychrome USB (26ce:01a2) and the strips and fans on their addressable headers.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Every report is an output report of 64 bytes without a number, so 0 is in front. The board answers each one with 64 bytes. What is sent,
 * and nothing else:
 *
 *     14 00 02, 14 00 03, 14 00 01       ask for the number of lights of its 8 zones, for the zones with red and green swapped, and for those
 *                                        that it has
 *     11 00 zone                         ask what a zone shows: mode, 3 bytes of color, speed
 *     15 00 03 zones                     swap red and green for these zones, a bit each. Off for this driver, as before at the end
 *     10 00 zone mode color speed ff     what a zone shows: 0f takes colors from the computer, or what was there before
 *     10 00 ff e3 .. .. ff .. colors     the colors of all zones one after the other, 18 lights here and 19 in each report with e4 that
 *                                        follows. The last byte is 65 (hex)
 *
 * From OpenRGB a4d6ce27, ASRockPolychromeUSBController.cpp lines 133 to 188, 211 to 345, 372 to 476 and 478 to 559 and
 * RGBController_ASRockPolychromeUSB.cpp lines 217 to 264 and 398 to 422, both by Ed Kambulow (dredvard) and Shady Nawara (ShadyNawara), GPL-2.0-or-later.
 * Adapted. github.com/ch-elaine/diy-rgb-tools d11ea4c7, PolychromeProtocol.cpp (no license, facts only): the same on a real B650M Pro RS.
 * github.com/cnlohr/open-polychrome f98172e9 (MIT, facts only): 10 on a third board. ASRock has no public document about these messages.
 *
 * Stored: the sources disagree. OpenRGB says in one comment (RGBController, line 27) that these controllers save with each update, and in another
 * (Controller, line 564) that 12 saves all writes. The readme of diy-rgb-tools says that OpenRGB never sends 12, so nothing it sets survives a
 * restart. 12 is never sent here, and the numbers of lights (15 00 02) are not changed.
 *
 * So the board decides how many places an addressable header has, and the user says how many of them have a light. The others stay black, also
 * on headers without a number: while the board takes colors from the computer, it does so for all zones.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
enum { ZONES = 8 };
struct hl_state {
    uint8_t there, swapped;                    /* a bit for each zone */
    uint8_t places[ZONES], zones[ZONES][5];    /* places that the board has in a zone, and its mode, color and speed before */
    int lights[ZONES], all;                    /* lights in a zone, and places in the stream */
};
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 65, MOST = 100, ABSENT = 0x1E, SPARE = 8, FIRST = 18, NEXT = 19 }; /* MOST places on an addressable header; SPARE lights behind all */
enum { SHOW = 0x10, GET_ZONE = 0x11, GET_TABLE = 0x14, SET_TABLE = 0x15 };
enum { THERE = 1, COUNTS = 2, SWAPPED = 3, FROM_COMPUTER = 0x0F, ALL = 0xFF, BEGIN = 0xE3, MORE = 0xE4, MARK = 0x65 };
static const uint8_t HEADERS[] = {2, 3, 7}; /* the addressable ones */

static int header_of(int zone)
{
    for (int i = 0; i < (int)sizeof HEADERS; i++)
        if (HEADERS[i] == zone)
            return i;
    return -1;
}

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x26CE && f->product == 0x01A2 && f->interface == 0 && hl_declared(f, 0x90, 0) == SIZE - 1 && !hl_declares(f, 0x59, 1);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    size_t used = 4; /* what is behind must be 0 */
    int known = 0;
    if (way != HL_OUTPUT || size != SIZE || r[0] || r[2])
        return 0;
    if (r[1] == GET_TABLE) {
        known = r[3] >= THERE && r[3] <= SWAPPED;
    } else if (r[1] == GET_ZONE) {
        known = r[3] < ZONES && h->own.there >> r[3] & 1;
    } else if (r[1] == SET_TABLE) {
        known = r[3] == SWAPPED && (!r[4] || r[4] == h->own.swapped);
        used = 5;
    } else if (r[1] == SHOW && r[3] < ZONES) {
        const uint8_t *before = h->own.zones[r[3]];
        known = h->own.places[r[3]] && (r[4] == FROM_COMPUTER || r[4] == before[0]) && !memcmp(r + 5, before + 1, 4) && r[9] == 0xFF;
        used = 10;
    } else if (r[1] == SHOW && r[3] == ALL && r[SIZE - 1] == MARK) {
        known = r[4] == MORE ? !r[62] && !r[63] : r[4] == BEGIN && !r[5] && !r[6] && r[7] == 0xFF && !r[8] && !r[63];
        used = SIZE;
    }
    while (used < size && !r[used])
        used++;
    return known && used == size;
}

/* Send a report and read what the board says to it: a question is answered with its own fourth byte. */
static int say(struct hl *h, const uint8_t *begins, size_t length, uint8_t in[SIZE])
{
    uint8_t out[SIZE] = {0};
    memcpy(out + 1, begins, length);
    int error = hl_send(h, HL_OUTPUT, out, sizeof out), asks = out[1] == GET_TABLE || out[1] == GET_ZONE;
    for (int i = 0; i < 4 && !error; i++) {
        int got = hl_answer(h, out, 0, in, SIZE);
        if (got < 0 || (got == SIZE - 1 && (!asks || in[3] == out[3])))
            return got < 0 ? got : 0;
    }
    return error ? error : -EPROTO;
}
#define SAY(h, in, ...) say(h, (const uint8_t[]){__VA_ARGS__}, sizeof (const uint8_t[]){__VA_ARGS__}, in)

static int start(struct hl *h)
{
    uint8_t in[SIZE], counts[ZONES];
    for (int i = 0; i < HL_OUTPUTS; i++)
        if (h->outputs[i] < 0 || h->outputs[i] > (i < (int)sizeof HEADERS ? MOST : 0))
            return -EINVAL;
    int error = SAY(h, in, GET_TABLE, 0, COUNTS);
    if (error)
        return error;
    memcpy(counts, in + 4, ZONES);
    error = SAY(h, in, GET_TABLE, 0, SWAPPED);
    if (error)
        return error;
    h->own.swapped = in[4];
    error = SAY(h, in, GET_TABLE, 0, THERE);
    if (error)
        return error;
    for (int zone = 0; zone < ZONES; zone++)
        h->own.there |= (uint8_t)(counts[zone] != ABSENT ? in[4] & 1 << zone : 0);
    h->own.all = SPARE;
    for (int zone = 0; zone < ZONES; zone++) {
        int header = header_of(zone), count = counts[zone];
        if (!(h->own.there >> zone & 1))
            continue;
        if (header >= 0 && count > MOST)
            return -EPROTO;
        h->own.all += header >= 0 ? MOST : count;
        error = SAY(h, in, GET_ZONE, 0, (uint8_t)zone);
        if (error)
            return error;
        memcpy(h->own.zones[zone], in + 4, 5);
        if (in[4] > FROM_COMPUTER) /* its other ways to take colors */
            h->own.zones[zone][0] = FROM_COMPUTER;
        h->own.places[zone] = (uint8_t)count;
        h->own.lights[zone] = header < 0 || h->outputs[header] > count ? count : h->outputs[header];
        h->lights += h->own.lights[zone];
    }
    return h->lights ? 0 : -ENODATA;
}

static int show(struct hl *h, int computer)
{
    uint8_t in[SIZE];
    int error = h->own.swapped ? SAY(h, in, SET_TABLE, 0, SWAPPED, computer ? 0 : h->own.swapped) : 0;
    for (int zone = 0; zone < ZONES && !error; zone++) {
        const uint8_t *before = h->own.zones[zone];
        if (h->own.places[zone])
            error = SAY(h, in, SHOW, 0, (uint8_t)zone, computer ? FROM_COMPUTER : before[0], before[1], before[2], before[3], before[4], 0xFF);
    }
    return error;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t all[(ZONES * 256 + SPARE) * 3] = {0}, in[SIZE], *to = all;
    int error = old ? 0 : show(h, 1), count = h->own.all;
    for (int zone = 0; zone < ZONES; zone++) {
        for (int i = 0; i < h->own.lights[zone] * 3; i++) /* green first, but not where the board has to swap them */
            to[h->own.swapped >> zone & 1 || i % 3 == 2 ? i : i / 3 * 3 + 1 - i % 3] = rgb[i];
        rgb += h->own.lights[zone] * 3;
        to += h->own.places[zone] * 3;
    }
    for (int at = 0, some; at < count && !error; at += some) {
        uint8_t out[SIZE - 1] = {SHOW, 0, ALL, at ? MORE : BEGIN, 0, 0, at ? 0 : 0xFF};
        some = at ? NEXT : FIRST;
        memcpy(out + (at ? 4 : 8), all + at * 3, (size_t)(count - at < some ? count - at : some) * 3);
        out[SIZE - 2] = MARK;
        error = say(h, out, sizeof out, in);
    }
    return error;
}

static int release(struct hl *h) { return show(h, 0); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0, /* no source says how fast it may go */
};
