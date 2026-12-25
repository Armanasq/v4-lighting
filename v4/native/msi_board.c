/*
 * msi_board: the lights of MSI mainboards (1462:7cxx to 7exx, "Mystic Light") that take messages of 185 bytes, and the strips and fans on their
 * JRAINBOW headers. See hid_light.h for the rules that every driver keeps.
 *
 * MSI has sold boards that look the same over USB and take messages of 112, 162, 185 or 761 bytes. The last byte of a message says "store this
 * for good", so one of a wrong length can store nonsense: that has killed the light controller of several boards (OpenRGB issue 389, where its
 * maintainer names this as the cause), and with it the display of temperatures and the fan control of some. So this driver:
 *
 *   - knows 52 boards, each with a line in docs/research/msi-boards.json that says why, and refuses all others;
 *   - refuses one whose name in /sys/class/dmi/id/board_name does not end with the number that it has on USB, "(MS-7C90)" for 1462:7c90;
 *   - refuses one whose description has another size than those that owners showed, or declares other sizes for the messages 52 and 53;
 *   - refuses one that answers with anything but 185 bytes (an owner of an MS-7E26 got 183, issue 6082). OpenRGB takes 186 too, and tries 51 next;
 *   - sends 0 as the last byte, always, and can't send another.
 *
 * All are feature reports. What is sent, and nothing else:
 *
 *     52 (read, 185 bytes)            what each zone shows
 *     52 .. 00 (185 bytes)            switch to a color for each light (see STEADY), or give back what was read
 *     53 25 06 00 00 colors           240 places: the lights of the board, then 40 each for JRAINBOW1 and 2 and 120 for JRAINBOW3 or JCORSAIR
 *     53 25 04 00 00, 04 01 00 and 05 00 00 colors      JRAINBOW1, 2 and 3 by themselves, if one has more than 40 lights
 *
 * From OpenRGB a4d6ce27, MSIMotherboard185Controller.cpp lines 25 to 37, 54 to 330, 460 to 562, 740 to 830 and 1355 to 1445, and
 * MSIMotherboardCommon.h, by T-bond, Adam Honse and others, after mystic-why by Aleksandr Garashchenko. GPL-2.0-or-later. Adapted.
 *
 * Other than there: 13 ms also between the message 52 and the first colors; a header with more lights than MSI allows is refused; colors go out for
 * boards that have only JRGB headers too; what was there before is given back.
 *
 * Stored: nothing. The last byte "is the save flag" and is only set "to save the active configuration to flash" (OpenRGB,
 * MSIMotherboard162Controller.cpp, line 97; the later formats have the byte at their end too).
 * A recording of MSI's own program on an MS-7D78 has message 52 with the same 185 bytes, the zones at the same places, and 0 as the last byte.
 * None of these messages is about a fan or pump. No source says that the lights change how a board cools.
 *
 * MSI: at most 75 lights of the kind WS2812B on a JRAINBOW header, 3 A (manual of the MPG Z590M, page 41). So more is refused, and hl_feed() dims.
 * JCORSAIR stays dark, because no source says what it may feed. JRGB is one color for a whole strip of 12 V, which the frame can't dim by its need.
 * Never tried by this project on a real one.
 */
#include <stddef.h>
#include <stdint.h>
enum { INFO = 185, SLOTS = 240, GROUPS = 4, HEADERS = 3 };
enum { ON = 1, P1 = 2, P2 = 4, G1 = 8, G2 = 16, R1 = 32, R2 = 64, R3 = 128, CO = 256 }; /* onboard, pipe, JRGB, JRAINBOW, JCORSAIR */
struct hl_state {
    uint8_t before[INFO], on[INFO];     /* what is given back, and what switches to our colors */
    uint8_t goes[GROUPS];               /* whether this color report is sent for this board and these headers */
    uint16_t light[GROUPS][SLOTS];      /* 1 + the light in each place, or 0 */
};
#define HL_STATE
#include "hid_light.h"

enum { COLORS = 5 + 3 * SLOTS, SYNCED = 40, MOST = 75, SAVE = INFO - 1, ONBOARD = 74, FLAGS = 82, EACH = 0x25, ALONE = 0xB1 };
static const uint8_t GROUP[GROUPS][2] = {{4, 0}, {4, 1}, {5, 0}, {6, 0}}; /* in the order in which they go out: 06 00 last */

/* Which board, the size of its description, how many lights are onboard, on pipe 1 and 2 and on JRGB, and which zones OpenRGB lists. A zone
 * that counts but is not listed keeps its place and stays dark. */
static const struct board { uint16_t product, size; uint8_t count[4]; uint16_t zones; } BOARDS[] = {
    {0x7C71, 154, {6, 6, 0, 1}, ON | P1 | G1 | R1 | R2 | CO}, /* MEG Z490 ACE */
    {0x7C73, 154, {6, 4, 0, 1}, ON | P1 | G1 | R1 | R2 | CO}, /* MPG Z490 GAMING CARBON WIFI */
    {0x7C75, 154, {6, 0, 0, 1}, ON | G1 | R1 | R2}, /* MPG Z490 GAMING PLUS */
    {0x7C77, 154, {0, 0, 0, 0}, R1 | R2}, /* MEG Z490I UNIFY */
    {0x7C79, 154, {6, 0, 0, 2}, ON | G1 | G2 | R1 | R2}, /* MPG Z490 GAMING EDGE WIFI */
    {0x7C80, 154, {6, 0, 0, 2}, ON | G1 | G2 | R1 | R2}, /* MAG Z490 TOMAHAWK */
    {0x7C81, 154, {6, 0, 0, 2}, ON | G1 | G2 | R1 | R2}, /* MAG B460 TOMAHAWK */
    {0x7C82, 154, {6, 0, 0, 1}, G1 | R1}, /* MAG B460M MORTAR WIFI */
    {0x7C87, 154, {6, 0, 0, 2}, G1 | G2 | R1 | R2}, /* B450M BAZOOKA MAX WIFI */
    {0x7C90, 154, {6, 4, 0, 1}, ON | P1 | G1 | R1 | R2 | CO}, /* MPG B550 GAMING CARBON WIFI */
    {0x7C91, 154, {6, 0, 0, 2}, ON | G1 | G2 | R1 | R2}, /* MAG B550 TOMAHAWK */
    {0x7C92, 154, {6, 0, 0, 0}, R1}, /* MPG B550I GAMING EDGE WIFI */
    {0x7C94, 154, {6, 0, 0, 1}, G1 | R1 | R2}, /* MAG B550M MORTAR */
    {0x7C95, 154, {6, 0, 0, 2}, ON | G1 | G2 | R1 | R2}, /* B550M PRO-VDH WIFI */
    {0x7C98, 154, {6, 0, 0, 1}, G1 | R1}, /* Z490 PLUS */
    {0x7D03, 154, {0, 15, 18, 1}, P1 | P2 | G1 | R1 | R2 | CO}, /* MPG Z590 GODLIKE */
    {0x7D06, 154, {4, 4, 0, 1}, ON | P1 | G1 | R1 | R2 | CO}, /* MPG Z590 GAMING FORCE */
    {0x7D07, 154, {4, 5, 0, 2}, ON | P1 | G1 | G2 | R1 | R2}, /* MPG Z590 GAMING EDGE WIFI */
    {0x7D08, 154, {6, 0, 0, 2}, ON | G1 | G2 | R1 | R2}, /* MAG Z590 TOMAHAWK */
    {0x7D09, 154, {6, 0, 0, 2}, G1 | R1 | R2}, /* Z590-A PRO WIFI */
    {0x7D13, 154, {6, 0, 0, 1}, G1 | R1 | R2 | CO}, /* MEG B550 UNIFY */
    {0x7D14, 154, {6, 0, 0, 1}, G1 | R1}, /* A520M PRO */
    {0x7D15, 154, {6, 0, 0, 2}, ON | G1 | G2 | R1 | R2}, /* MAG B560 TOMAHAWK WIFI */
    {0x7D17, 154, {6, 0, 0, 2}, G1 | R1 | R2}, /* MAG B560M MORTAR */
    {0x7D18, 154, {6, 0, 0, 2}, G1 | R1}, /* MAG B560M PRO-VDH */
    {0x7D19, 154, {6, 0, 0, 2}, G1 | R1}, /* MPG B560I GAMIING EDGE WIFI */
    {0x7D25, 154, {6, 0, 0, 2}, G1 | R1 | R2}, /* PRO Z690-A WIFI DDR4 */
    {0x7D28, 154, {6, 0, 0, 1}, G1 | R1 | R2 | CO}, /* MEG Z690 UNIFY-X */
    {0x7D30, 154, {6, 6, 0, 2}, ON | P1 | G1 | R1 | R2 | CO}, /* MPG Z690 CARBON WIFI */
    {0x7D31, 154, {4, 8, 0, 2}, ON | P1 | G1 | R1 | R2 | R3}, /* MPG EDGE WIFI DDR4 */
    {0x7D36, 154, {6, 0, 0, 2}, G1 | R1}, /* PRO Z690-P DDR4 */
    {0x7D37, 154, {6, 0, 0, 2}, G1 | R1 | R2}, /* PRO B760M-VC WIFI (MS-7D37) - fans on JRAINBOW2 */
    {0x7D40, 254, {0, 0, 0, 1}, G1 | R1}, /* MPG B760i EDGE WIFI DDR4 */
    {0x7D41, 154, {6, 0, 0, 2}, G1 | G2 | R1 | R2}, /* MAG B660M TOMAHAWK WIFI DDR4 */
    {0x7D42, 154, {6, 0, 0, 2}, G1 | R1 | R2}, /* MAG B660 MORTAR WIFI DDR4 */
    {0x7D43, 154, {0, 0, 0, 2}, G1 | R1 | R2}, /* PRO B660M-A WIFI DDR4 */
    {0x7D50, 154, {6, 12, 0, 1}, ON | P1 | G1 | R1 | R2 | CO}, /* MEG X570S ACE MAX */
    {0x7D52, 154, {6, 14, 0, 1}, ON | P1 | G1 | R1 | R2 | CO}, /* MPG X570S CARBON EK X */
    {0x7D53, 154, {6, 0, 0, 2}, ON | G1 | G2 | R1 | R2}, /* MPG X570S EDGE MAX WIFI */
    {0x7D54, 154, {6, 0, 0, 2}, ON | G1 | G2 | R1 | R2}, /* MAG X570S TOMAHAWK MAX WIFI */
    {0x7D59, 154, {0, 0, 0, 2}, G1 | R1 | R2}, /* PRO B660-A DDR4 */
    {0x7D69, 254, {9, 2, 4, 1}, ON | P1 | P2 | G1 | R1 | R2 | R3}, /* MEG X670E ACE */
    {0x7D70, 254, {0, 6, 0, 1}, P1 | G1 | R1 | R2 | CO}, /* MPG X670E Carbon WIFI */
    {0x7D73, 254, {1, 0, 0, 0}, R1}, /* MPG B650I EDGE WIFI */
    {0x7D76, 254, {0, 0, 0, 2}, G1 | G2 | R1 | R2}, /* MAG B650M MORTAR WIFI */
    {0x7D89, 254, {0, 6, 0, 1}, P1 | G1 | R1 | R2 | R3}, /* MPG Z790 CARBON WIFI */
    {0x7D91, 254, {1, 0, 0, 1}, G1 | R1 | R2 | R3}, /* MAG Z790 TOMAHAWK WIFI */
    {0x7D96, 254, {0, 0, 0, 2}, G1 | G2 | R1 | R2}, /* MAG B760 TOMAHAWK WIFI DDR5 */
    {0x7D97, 254, {6, 0, 0, 2}, G1 | R1 | R2}, /* MAG B660 MORTAR MAX WIFI DDR4 */
    {0x7D99, 254, {6, 0, 0, 1}, G1 | R1 | R2}, /* PRO B760M-A WIFI DDR4 */
    {0x7E06, 254, {0, 0, 0, 2}, G1 | R1 | R2}, /* PRO Z790-P WIFI DDR4 */
    {0x7E07, 254, {0, 0, 0, 2}, G1 | R1 | R2 | R3}, /* PRO Z790-A WIFI DDR4 */
};

#define ZONE(flags, more) 1, 0, 0, 0, flags, 0, 0, 0, more, 0
static const uint8_t STEADY[INFO] = {
    0x52, ZONE(0x08, 0x80), ZONE(0x2A, 0x80), ZONE(0x2A, 0x80),                 /* JRGB1, pipe 1, pipe 2 */
    ZONE(0x29, 0x80), 40, ZONE(0x29, 0x80), 40, ZONE(0x29, 0x82), 120,          /* JRAINBOW1, 2, and 3 or JCORSAIR, with their places */
    ZONE(0x28, 0x80), EACH, 0, 0, 0, 0xA9, 0, 0, 0, 0xBF, 0,                    /* JCORSAIR outside, onboard: leads all others */
    ZONE(0x28, 0x80), ZONE(0x28, 0x80), ZONE(0x28, 0x80), ZONE(0x28, 0x80), ZONE(0x28, 0x80), ZONE(0x28, 0x80), ZONE(0x28, 0x80), ZONE(0x28, 0x80),
    ZONE(0x28, 0x80), ZONE(0x2A, 0x80), 0,                                      /* onboard 1 to 9, JRGB2, and: don't store */
};
/* where the three headers are in it, and their places when each is by itself */
static const struct { uint8_t at, last, places; } HEADER[HEADERS] = {{31, 41, 200}, {42, 52, 240}, {53, 63, 240}};

static const struct board *board_of(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof BOARDS / sizeof *BOARDS; i++)
        if (f->vendor == 0x1462 && f->product == BOARDS[i].product)
            return &BOARDS[i];
    return NULL;
}

static int fits(const struct hl_facts *f)
{
    const struct board *b = board_of(f);
    return b && f->interface == 0 && f->size == b->size && hl_declared(f, 0xB0, 0x52) == INFO - 1 && hl_declared(f, 0xB0, 0x53) == COLORS - 1;
}

/* Is this computer built on the board that the USB number names? */
static int here(uint16_t product)
{
    char name[128], wanted[16];
    int file = open("/sys/class/dmi/id/board_name", O_RDONLY | O_CLOEXEC), length = snprintf(wanted, sizeof wanted, " (MS-%04X)\n", product);
    ssize_t got = file < 0 ? -1 : read(file, name, sizeof name);
    if (file >= 0)
        close(file);
    return got > length && !memcmp(name + got - length, wanted, (size_t)length);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    if (way == HL_ASK)
        return size == INFO && r[0] == 0x52;
    if (way == HL_FEATURE && size == INFO)
        return r[0] == 0x52 && !r[SAVE] && (!memcmp(r, h->own.on, INFO) || !memcmp(r, h->own.before, INFO));
    if (way != HL_FEATURE || size != COLORS || r[0] != 0x53 || r[1] != EACH || r[4])
        return 0;
    for (int g = 0; g < GROUPS; g++) {
        if (!h->own.goes[g] || r[2] != GROUP[g][0] || r[3] != GROUP[g][1])
            continue;
        for (int i = 0; i < 3 * SLOTS; i++)
            if (r[5 + i] && !h->own.light[g][i / 3])
                return 0;
        return 1;
    }
    return 0;
}

static int start(struct hl *h)
{
    const struct board *b = board_of(&h->facts);
    const uint16_t zones = b->zones, bits[HEADERS] = {R1, R2, R3};
    uint8_t before[INFO] = {0x52}, found[INFO];
    int count[HEADERS] = {0}, most = 0, used = 0, slot = 0, error;
    if (!here(h->facts.product))
        return -EOPNOTSUPP;
    for (int i = 0; i < HEADERS; i++) {
        if (!(zones & bits[i]))
            continue;
        count[i] = h->outputs[used++];
        most = count[i] > most ? count[i] : most;
        if (count[i] < 0 || count[i] > MOST)
            return -E2BIG;
    }
    for (int i = used; i < HL_OUTPUTS; i++)
        if (h->outputs[i])
            return -E2BIG;
    for (int zone = 0; zone < 4; zone++) /* the board's own, one zone after the other. JRGB2 is behind JRGB1 */
        for (int i = 0; i < b->count[zone]; i++, slot++)
            if (zones & (zone < 3 ? ON << zone : G1 << i))
                h->own.light[3][slot] = (uint16_t)++h->lights;
    int together = most <= SYNCED;
    memcpy(h->own.on, STEADY, INFO);
    h->own.goes[3] = 1;
    for (int i = 0; i < HEADERS; i++) {
        if (!together && zones & (i == 2 ? R3 | CO : bits[i])) {
            h->own.on[HEADER[i].at] = EACH;
            h->own.on[HEADER[i].last] = HEADER[i].places;
            h->own.goes[i] = 1;
        }
        error = hl_feed(h, h->lights, count[i], HL_PLUG);
        if (error)
            return error;
        for (int k = 0; k < count[i]; k++)
            h->own.light[together ? 3 : i][(together ? slot + SYNCED * i : 0) + k] = (uint16_t)++h->lights;
    }
    if (!together)
        h->own.on[FLAGS] = ALONE;
    if (!h->lights)
        return -ENODATA;

    int got = hl_ask(h, before, INFO), known = hl_recall(h, h->own.before, found, INFO);
    if (got < 0)
        return got;
    if (got != INFO || before[0] != 0x52)
        return -EPROTONOSUPPORT;
    before[SAVE] = 0;
    memcpy(h->own.before, before, INFO);
    if (known && before[ONBOARD] == EACH && found[0] == 0x52 && !found[SAVE]) /* our own, from before a crash */
        hl_take(h, found);
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = old ? 0 : hl_send(h, HL_FEATURE, h->own.on, INFO);
    for (int g = 0; g < GROUPS && !error; g++) {
        uint8_t r[COLORS] = {0x53, EACH, GROUP[g][0], GROUP[g][1]};
        int changed = !old;
        for (int i = 0; i < SLOTS; i++) {
            size_t at = h->own.light[g][i] * 3u;
            if (!at)
                continue;
            memcpy(r + 5 + 3 * i, rgb + at - 3, 3);
            changed |= old && memcmp(rgb + at - 3, old + at - 3, 3);
        }
        if (h->own.goes[g] && changed)
            error = hl_send(h, HL_FEATURE, r, sizeof r);
    }
    return error;
}

static int release(struct hl *h) { return hl_send(h, HL_FEATURE, h->own.before, INFO); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 13 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0, .asks = 1,
};
