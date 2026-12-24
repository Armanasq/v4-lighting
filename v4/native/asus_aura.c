/*
 * asus_aura: the lights of ASUS mainboards, and the strips and fans on their addressable headers (USB 0b05).
 * See hid_light.h for the rules that every driver keeps.
 *
 * Two kinds: the mainboards 18f3, 1939 and 19af, and the "Aura Addressable" controllers 1872 and 18a3, which have only headers.
 * Every report is an output report of 65 bytes. What is sent, and nothing else:
 *
 *     ec 82                              ask for the name of the firmware: ec 02 and 16 letters
 *     ec b0                              ask for the table: ec 30 .. .. and 60 bytes, with the number of headers and lights
 *     ec 35 channel 00 00 mode           mainboards: ff takes colors, 05 is the board's own rainbow
 *     ec 36 mask mask 00                 mainboards: goes with a mode other than ff. The colors behind it are always 0 here
 *     ec 3b channel 00 mode              the same modes for the addressable controllers
 *     ec 40 channel first count colors   up to 20 lights in RGB. channel + 80: the last one, show them. The mainboard is channel 4
 *
 * From OpenRGB (GPL-2.0-or-later), c82a6052 and a4d6ce27: AsusAuraUSBController.cpp lines 87 to 230 and AsusAuraAddressableController.cpp
 * lines 15 to 96, and AsusAuraMainboardController.cpp of c82a6052, which numbers the channels as here. Only a message of its own,
 * ec 3f 55, saves an effect on a mainboard (RGBController_AsusAuraMainboard.cpp lines 30 to 78). It is never sent. The other
 * controllers can't save at all (RGBController_AsusAuraUSB.cpp line 18).
 *
 * Since 1b01bbb7 (September 2025) OpenRGB first sends ec 52 53 00 01 to every mainboard, and nobody says whether that is stored.
 * This driver doesn't send it, so it knows only the FIRMWARE that OpenRGB lit without it, as owners' reports from before show.
 * A board with another one is asked for its name and nothing more.
 * Never tried by this project on a real one. How many lights hang on a header can't be asked, so each is driven as if it had CHAIN.
 */
#include <stdint.h>
#include "hid_light.h"

enum { SIZE = 65, CHAIN = 120, PACKET = 20, HEADERS = 4, MASK = 16 }; /* CHAIN: 120 is also in the boards' tables. OpenRGB allows 500 */
enum { GET_NAME = 0x82, GET_TABLE = 0xB0, EFFECT = 0x35, EFFECT_COLOR = 0x36, HEADER_EFFECT = 0x3B, DIRECT = 0x40 };
enum { RAINBOW = 0x05, OWN_COLORS = 0xFF, BOARD = 4, LAST = 0x80 };

static int is_board(const struct hl_facts *f)
{
    return f->product == 0x18F3 || f->product == 0x1939 || f->product == 0x19AF;
}

static int fits(const struct hl_facts *f)
{
    if (f->vendor != 0x0B05 || hl_declares(f, 0x59, 1)) /* a LampArray has a driver of its own */
        return 0;
    if (f->product == 0x1872)
        return f->interface == 0 && hl_declares(f, 0x00FF, 0x01);
    return (is_board(f) ? f->interface == 2 : f->product == 0x18A3 && f->interface == 0) && hl_declares(f, 0xFF72, 0xA1);
}

/* The mainboard's own lights, the headers behind them, and the channels that have an effect. */
static int board(const struct hl *h) { return h->lights % CHAIN; }
static int headers(const struct hl *h) { return h->lights / CHAIN; }
static int channels(const struct hl *h) { return headers(h) + !!board(h); }
static int at_most(int count, int most) { return count < most ? count : most; }

/* Which colors belong to a channel, a bit each: all those of the mainboard, then one for each header. */
static int mask(const struct hl *h, int channel)
{
    return !board(h) ? 1 << channel : channel ? 1 << (board(h) + channel - 1) : (1 << board(h)) - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    size_t used = 2; /* what is behind must be 0 */
    int known = 0, mainboard = is_board(&h->facts);
    if (way != HL_OUTPUT || size != SIZE || r[0] != 0xEC)
        return 0;
    if (r[1] == GET_NAME || r[1] == GET_TABLE) {
        known = 1;
    } else if (r[1] == EFFECT) {
        known = mainboard && r[2] < channels(h) && !r[3] && !r[4] && (r[5] == OWN_COLORS || r[5] == RAINBOW);
        used = 6;
    } else if (r[1] == EFFECT_COLOR) {
        for (int channel = 0; mainboard && channel < channels(h); channel++)
            known |= (r[2] << 8 | r[3]) == mask(h, channel);
        used = 4;
    } else if (r[1] == HEADER_EFFECT) {
        known = !mainboard && r[2] < headers(h) && !r[3] && (r[4] == OWN_COLORS || r[4] == RAINBOW);
        used = 5;
    } else if (r[1] == DIRECT) {
        int channel = r[2] & ~LAST, left = (channel < headers(h) ? CHAIN : channel == BOARD ? board(h) : 0) - r[3];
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

static int start(struct hl *h)
{
    static const char FIRMWARE[][16] = {"AULA3-6K75-0109", "AULA3-6K75-0202", "AULA3-6K75-0206", "AULA3-6K75-0207", "AULA3-AR32-0207"};
    uint8_t name[SIZE], table[SIZE];
    int mainboard = is_board(&h->facts), known = !mainboard, error = ask(h, GET_NAME, 0x02, name);
    if (error)
        return error;
    name[2 + 16] = 0;
    for (size_t i = 0; i < sizeof FIRMWARE / sizeof *FIRMWARE; i++)
        known |= !strcmp((char *)name + 2, FIRMWARE[i]);
    if (!known)
        return -EOPNOTSUPP;
    const char *number = strrchr((char *)name + 2, '-');
    h->version = number ? (int)(strtoul(number + 1, NULL, 16) & 0xFFFF) : 0;
    error = ask(h, GET_TABLE, 0x30, table);
    if (error)
        return error;
    int own = mainboard ? table[4 + 0x1B] : 0, chains = table[4 + 0x02];
    if (chains > HEADERS || own + chains > MASK)
        return -EPROTO;
    h->lights = own + chains * CHAIN;
    return 0;
}

static int mode(struct hl *h, int channel, uint8_t mode)
{
    return is_board(&h->facts) ? SEND(h, EFFECT, (uint8_t)channel, 0, 0, mode) : SEND(h, HEADER_EFFECT, (uint8_t)channel, 0, mode);
}

static int colors(struct hl *h, int channel, const uint8_t *rgb, int count)
{
    int error = 0;
    for (int at = 0; at < count && !error; at += PACKET) {
        int some = at_most(count - at, PACKET), last = at + some == count ? LAST : 0;
        uint8_t out[4 + PACKET * 3] = {DIRECT, (uint8_t)(channel | last), (uint8_t)at, (uint8_t)some};
        memcpy(out + 4, rgb + at * 3, (size_t)some * 3);
        error = send(h, out, sizeof out);
    }
    return error;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    int error = 0;
    /* All of them, also of headers with nothing on them: else some boards keep their effect (OpenRGB issue 6194). */
    for (int channel = 0; !old && channel < channels(h) && !error; channel++)
        error = mode(h, channel, OWN_COLORS);
    for (int header = board(h) ? -1 : 0, at = 0, count; header < headers(h) && !error; header++, at += count * 3) {
        count = header < 0 ? board(h) : CHAIN;
        if (!old || memcmp(rgb + at, old + at, (size_t)count * 3))
            error = colors(h, header < 0 ? BOARD : header, rgb + at, count);
    }
    return error;
}

/* The effect that was there before can't be asked for. The board's own rainbow, not saved. */
static int release(struct hl *h)
{
    int error = 0;
    for (int channel = 0; channel < channels(h) && !error; channel++) {
        error = mode(h, channel, RAINBOW);
        if (!error && is_board(&h->facts))
            error = SEND(h, EFFECT_COLOR, (uint8_t)(mask(h, channel) >> 8), (uint8_t)mask(h, channel));
    }
    return error;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* No source says how fast it may go. Four full headers are 24 reports, so this is at most 20 frames a second. */
    .report_gap = 1 * HL_MS, .frame_gap = 50 * HL_MS, .again = 0,
};
