/*
 * hp_omen: the lights in an HP Omen 25L, 30L, 40L or 45L tower (103c:84fd).
 * See hid_light.h for the rules that every driver keeps.
 *
 * One output report of 57 bytes without a number, so 0 is in front. It sets one of seven zones: logo, bar, front fan, CPU cooler, and the lower, middle
 * and upper front fan of a 45L. What is sent, and nothing else:
 *
 *     00 00 12 04 01 01 00 00, then 64 red green blue at the place of the zone, 64 04 at places 48 and 49, zone 01 at 54 and 55
 *
 * From OpenRGB a4d6ce27, HPOmen30LController.cpp lines 17 to 19 and 122 to 183 and .h, by Travis (S4NDM4NN), GPL-2.0-or-later. Adapted. Owners lit a 25L, a 30L and
 * a 45L with it (merge requests 604 and 2550). github.com/ezotic/omenLights, tools/PROTOCOL.md (facts only) has the size of the report and
 * a recording of HP's own program on a 30L, which sends its fades as such reports too. HP has no public document about them.
 *
 * Stored: OpenRGB has no message for it, and nobody says whether the controller keeps the last one in a memory that wears out. So it counts as unknown.
 * The controller can't be asked anything: not which zones exist (all seven are sent, as OpenRGB does) nor what they showed before, so nothing is given back.
 * It has settings for suspend too (place 55: 2), which are never changed here, and the speed of the fans is another message, which is not here.
 * The sources disagree: omen-led takes the zone for a set of bits (1 front, 2 bar, 4 fan) and names type 04 (place 49) "system-vitals mode", and it and HP's
 * program light with mode 01 and type 0a. This driver follows OpenRGB, with which owners lit theirs. A light may so have another place than its name says.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
#include "hid_light.h"

enum { SIZE = 58, ZONES = 7, KIND = 0x12, DIRECT = 0x04, FULL = 0x64, COLORS = 8, POWERED = 0x01 };

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x103C && f->product == 0x84FD && f->interface == 0 && hl_declared(f, 0x90, 0) == SIZE - 1;
}

static void write_zone(uint8_t out[SIZE], int zone, const uint8_t *rgb) /* zones count from 1 */
{
    memset(out, 0, SIZE);
    out[2] = KIND;
    out[3] = out[49] = DIRECT;
    out[4] = out[5] = 1; /* the first of one color */
    out[48] = out[COLORS + 4 * (zone - 1)] = FULL;
    memcpy(out + COLORS + 4 * (zone - 1) + 1, rgb, 3);
    out[54] = (uint8_t)zone;
    out[55] = POWERED;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    uint8_t good[SIZE];
    (void)h;
    if (way != HL_OUTPUT || size != SIZE || r[54] < 1 || r[54] > ZONES)
        return 0;
    write_zone(good, r[54], r + COLORS + 4 * (r[54] - 1) + 1);
    return !memcmp(r, good, SIZE);
}

static int start(struct hl *h) { h->lights = ZONES; return 0; }

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = 0;
    for (int i = 0; i < ZONES && !error; i++) {
        uint8_t out[SIZE];
        if (old && !memcmp(rgb + i * 3, old + i * 3, 3))
            continue;
        write_zone(out, i + 1, rgb + i * 3);
        error = hl_send(h, HL_OUTPUT, out, SIZE);
    }
    return error;
}

static int release(struct hl *h) { (void)h; return 0; }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0, /* no source says how fast it may go */
};
