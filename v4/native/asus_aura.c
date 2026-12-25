/*
 * asus_aura: the lights of ASUS mainboards, and the strips and fans on their addressable headers (USB 0b05).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Two kinds: the mainboards 18f3, 1939, 19af and 1bed, and the "Aura Addressable" controllers 1872 and 18a3, which have only headers.
 * Every report is an output report of 65 bytes. What is sent, and nothing else:
 *
 *     ec 82                              ask for the name of the firmware: ec 02 and 16 letters
 *     ec b0                              ask for the table: ec 30 .. .. and 60 bytes, with the number of headers and lights
 *     ec 31 channel, then ec b1          mainboards: ask what an effect channel drives: ec 31 channel, kind, 00, most lights
 *     ec 35 channel 00 00 mode           mainboards: ff takes colors, 05 is the board's own rainbow
 *     ec 36 mask mask 00                 mainboards: goes with a mode other than ff. The colors behind it are always 0 here
 *     ec 3b header 00 mode               the same modes for the addressable controllers
 *     ec 40 header first count colors    up to 20 lights in RGB. header + 80: the last one, show them. The mainboard is header 4
 *
 * From OpenRGB a4d6ce27, all GPL-2.0-or-later: AsusAuraUSBController.cpp lines 87 to 230 and AsusAuraMainboardController.cpp lines 18 to 214
 * and 287 to 353 by Martin Hartl, AsusAuraAddressableController.cpp and RGBController_AsusAuraUSB.cpp by Adam Honse,
 * RGBController_AsusAuraMainboard.cpp by rytypete. liquidctl 292dc561, aura_led.py (GPL-3.0-or-later), knows ec 82, b0, 35, 36 and 40 too.
 *
 * Stored: on a mainboard OpenRGB saves an effect only with a message of its own, ec 3f 55, which is never sent here. For the other
 * controllers it says that it can't save. Whether they keep anything by themselves is not known.
 *
 * Header lengths: a board can say the most that a header takes, not what hangs on it. So the user says it, and a header without a
 * length gets no colors, as in OpenRGB. The tables have more numbers for each header (OpenRGB issues 1086, 1532 and 5273), but no
 * source says what they mean, so they limit nothing.
 *
 * Before colors OpenRGB now sends ec 52 53 00 01 to every mainboard, and nobody says whether that is stored. This driver doesn't
 * send it, so it knows only the FIRMWARE that owners lit without it. A board with another one is asked for its name, no more.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
enum { HEADERS = 4 };
struct hl_state {
    int board, headers, lengths[HEADERS];         /* lights of the mainboard, and of each header */
    int channels, board_effect, effects[HEADERS]; /* effect channels, and which of them the mainboard and each header have */
};
#define HL_STATE
#include "hid_light.h"

enum { SIZE = 65, MOST = 120, PACKET = 20, CHANNELS = 16, SLOTS = 16 }; /* MOST: OpenRGB allows 500 on a header, no report says more than 120 */
enum { GET_NAME = 0x82, GET_TABLE = 0xB0, ABOUT = 0x31, GET_ABOUT = 0xB1, EFFECT = 0x35, EFFECT_COLOR = 0x36, HEADER_EFFECT = 0x3B, DIRECT = 0x40 };
enum { RAINBOW = 0x05, OWN_COLORS = 0xFF, BOARD = 4, LAST = 0x80 };

/* All of the 6K75 ones and AR32-0207 are from before that message. The numbers are issues of OpenRGB. */
static const struct { char name[16]; int product; } FIRMWARE[] = { /* product: 0 is any older one */
    {"AULA3-6K75-0109", 0}, /* 412: works, but the header and the board follow each other */
    {"AULA3-6K75-0202", 0}, /* 1374: works, once the case's own switch lets it */
    {"AULA3-6K75-0207", 0}, /* 1962: works. 1086: only with Aura switched on in the BIOS and by the reset button */
    {"AULA3-AR32-0207", 0}, /* 3078: works. 5624 and 6176: worked, and then no longer after an update of the system */
    {"AULA3-AR36-0104", 0x1BED}, /* 5755: works on a TUF GAMING B850M-PLUS WIFI7. The logs of these two show that OpenRGB lit them without that message */
    {"AULA3-AR36-0106", 0x1BED}, /* 6068: the strips work on a ROG STRIX X870E-E GAMING WIFI7 NEO. The board's own three lights are not in its table */
};

static int is_board(const struct hl_facts *f)
{
    return f->product == 0x18F3 || f->product == 0x1939 || f->product == 0x19AF || f->product == 0x1BED;
}

static int fits(const struct hl_facts *f)
{
    if (f->vendor != 0x0B05 || hl_declares(f, 0x59, 1)) /* a LampArray has a driver of its own */
        return 0;
    if (f->product == 0x1872)
        return f->interface == 0 && hl_declares(f, 0x00FF, 0x01);
    return (is_board(f) ? f->interface == 2 : f->product == 0x18A3 && f->interface == 0) && hl_declares(f, 0xFF72, 0xA1);
}

static int at_most(int count, int most) { return count < most ? count : most; }

/* Which colors belong to an effect channel, a bit each: all those of the mainboard, then one for each header. */
static int mask(const struct hl *h, int channel)
{
    if (h->own.board && channel == h->own.board_effect)
        return (1 << h->own.board) - 1;
    for (int i = 0; i < h->own.headers; i++)
        if (channel == h->own.effects[i])
            return 1 << (h->own.board + i);
    return 0;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    size_t used = 2; /* what is behind must be 0 */
    int known = 0, mainboard = is_board(&h->facts);
    if (way != HL_OUTPUT || size != SIZE || r[0] != 0xEC)
        return 0;
    if (r[1] == GET_NAME || r[1] == GET_TABLE || (mainboard && r[1] == GET_ABOUT)) {
        known = 1;
    } else if (r[1] == ABOUT) {
        known = mainboard && r[2] < CHANNELS;
        used = 3;
    } else if (r[1] == EFFECT) {
        known = mainboard && r[2] < h->own.channels && !r[3] && !r[4] && (r[5] == OWN_COLORS || r[5] == RAINBOW);
        used = 6;
    } else if (r[1] == EFFECT_COLOR) {
        for (int channel = 0; mainboard && channel < h->own.channels; channel++)
            known |= mask(h, channel) && (r[2] << 8 | r[3]) == mask(h, channel);
        used = 4;
    } else if (r[1] == HEADER_EFFECT) {
        known = !mainboard && r[2] < h->own.headers && h->own.lengths[r[2]] && !r[3] && (r[4] == OWN_COLORS || r[4] == RAINBOW);
        used = 5;
    } else if (r[1] == DIRECT) {
        int header = r[2] & ~LAST, left = (header < h->own.headers ? h->own.lengths[header] : header == BOARD ? h->own.board : 0) - r[3];
        known = left > 0 && r[3] % PACKET == 0 && r[4] == at_most(left, PACKET) && !(r[2] & LAST) == (left > PACKET);
        used = 5 + (size_t)at_most(r[4], PACKET) * 3;
    }
    while (used < size && !r[used])
        used++;
    return known && used == size;
}

static int send(struct hl *h, const uint8_t *begins, size_t length)
{
    uint8_t out[SIZE] = {0xEC};
    memcpy(out + 1, begins, length);
    return hl_send(h, HL_OUTPUT, out, sizeof out);
}
#define SEND(h, ...) send(h, (const uint8_t[]){__VA_ARGS__}, sizeof (const uint8_t[]){__VA_ARGS__})

static int ask(struct hl *h, uint8_t what, uint8_t answers, uint8_t in[SIZE])
{
    int error = SEND(h, what), got = error ? error : hl_answer(h, (const uint8_t[]){0xEC, answers}, 2, in, SIZE);
    return got < 0 ? got : got == SIZE ? 0 : -EPROTO;
}

/* Which effect channel the mainboard and each header have. The board tells; where it doesn't, OpenRGB goes by the firmware. */
static int find_effects(struct hl *h, int counts_from_header)
{
    uint8_t in[SIZE] = {0};
    int count = 0, board = -1, headers[HEADERS] = {-1, -1, -1, -1}, most[HEADERS], known;
    for (; count < CHANNELS; count++) {
        int error = SEND(h, ABOUT, (uint8_t)count);
        if (!error)
            error = ask(h, GET_ABOUT, ABOUT, in);
        if (error && error != -ETIMEDOUT)
            return error;
        if (error || in[2] != count || !in[3])
            break;
        if (in[3] >> 4 == 1 && board < 0)
            board = count;
        if (in[3] >> 4 == 2 && (in[3] & 15) < HEADERS)
            headers[in[3] & 15] = count, most[in[3] & 15] = in[5];
    }
    known = count && (board >= 0 || !h->own.board);
    for (int i = 0; i < h->own.headers; i++)
        known &= headers[i] >= 0;
    h->own.channels = known ? count : h->own.headers + !!h->own.board;
    h->own.board_effect = known ? board : counts_from_header ? h->own.headers : 0;
    for (int i = 0; i < h->own.headers; i++) {
        h->own.effects[i] = known ? headers[i] : i + (h->own.board && !counts_from_header);
        if (known && most[i]) /* the only number with a meaning that a source gives */
            h->own.lengths[i] = at_most(h->own.lengths[i], most[i]);
    }
    return 0;
}

static int start(struct hl *h)
{
    uint8_t name[SIZE], table[SIZE];
    int mainboard = is_board(&h->facts), known = !mainboard, newer = h->facts.product == 0x1BED, some = mainboard && !newer, error; /* a 1bed names no light of its own */
    for (int i = 0; i < HEADERS; i++)
        some |= h->outputs[i] > 0;
    if (!some) /* only headers, and nobody says what hangs on them: don't even ask */
        return -ENODATA;
    error = ask(h, GET_NAME, 0x02, name);
    if (error)
        return error;
    name[2 + 16] = 0;
    for (size_t i = 0; i < sizeof FIRMWARE / sizeof *FIRMWARE; i++)
        known |= newer == (FIRMWARE[i].product == 0x1BED) && !strcmp((char *)name + 2, FIRMWARE[i].name);
    if (!known)
        return -EOPNOTSUPP;
    const char *number = strrchr((char *)name + 2, '-');
    h->version = number ? (int)(strtoul(number + 1, NULL, 16) & 0xFFFF) : 0;
    error = ask(h, GET_TABLE, 0x30, table);
    if (error)
        return error;
    h->own.board = mainboard ? table[4 + 0x1B] : 0;
    h->own.headers = table[4 + 0x02];
    if (h->own.headers > HEADERS || h->own.board + h->own.headers > SLOTS)
        return -EPROTO;
    for (int i = 0; i < h->own.headers; i++)
        h->own.lengths[i] = h->outputs[i] < 0 ? 0 : at_most(h->outputs[i], MOST);
    if (mainboard)
        error = find_effects(h, !strncmp((char *)name + 2, "AULA3-AR32", 10));
    h->lights = h->own.board;
    for (int i = 0; i < h->own.headers && !error; i++) {
        error = hl_feed(h, h->lights, h->own.lengths[i], HL_PLUG); /* rog.asus.com, support FAQ 1056087: at most 3 A at 5 V for a header */
        h->lights += h->own.lengths[i];
    }
    return error ? error : h->lights ? 0 : -ENODATA;
}

/* A mainboard gets it for all its effect channels, also for headers without a length: OpenRGB does so when it starts, and some
 * boards keep their own effect as long as one channel has it (its issue 6194). The other controllers only where there are lights. */
static int modes(struct hl *h, uint8_t mode)
{
    int error = 0, mainboard = is_board(&h->facts);
    for (int i = 0; i < (mainboard ? h->own.channels : h->own.headers) && !error; i++) {
        if (mainboard)
            error = SEND(h, EFFECT, (uint8_t)i, 0, 0, mode);
        else if (h->own.lengths[i])
            error = SEND(h, HEADER_EFFECT, (uint8_t)i, 0, mode);
        if (!error && mainboard && mode != OWN_COLORS && mask(h, i))
            error = SEND(h, EFFECT_COLOR, (uint8_t)(mask(h, i) >> 8), (uint8_t)mask(h, i));
    }
    return error;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = old ? 0 : modes(h, OWN_COLORS);
    for (int header = -1; header < h->own.headers && !error; header++) {
        int count = header < 0 ? h->own.board : h->own.lengths[header];
        for (int at = 0; at < count && !error && (!old || memcmp(rgb, old, (size_t)count * 3)); at += PACKET) {
            int some = at_most(count - at, PACKET), last = at + some == count ? LAST : 0;
            uint8_t out[4 + PACKET * 3] = {DIRECT, (uint8_t)((header < 0 ? BOARD : header) | last), (uint8_t)at, (uint8_t)some};
            memcpy(out + 4, rgb + at * 3, (size_t)some * 3);
            error = send(h, out, sizeof out);
        }
        rgb += count * 3;
        old = old ? old + count * 3 : NULL;
    }
    return error;
}

/* The effect that was there before can't be asked for, so it is the device's own rainbow. Not saved on a mainboard. */
static int release(struct hl *h) { return modes(h, RAINBOW); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* No source says how fast it may go. Four headers of 120 are 24 reports, so this is at most 20 frames a second. */
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0,
};
