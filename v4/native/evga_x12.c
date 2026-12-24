/*
 * evga_x12: the three lights of the EVGA X12 mouse by cable (3842:2422): side, wheel and logo.
 * See hid_light.h for the rules that every driver keeps.
 *
 * Every report is feature report 7 with 40 bytes. What is sent, and nothing else:
 *
 *     07 ea 01 01, then read 07       ask for the mode of its 4 slots: 0 off, 1 one color
 *     07 ea 01 02, then read 07       ask for brightness, red, green and blue of the 4 slots
 *     07 ea 02 02 4 x 4 bytes 1 1 1 1 set these. OpenRGB calls the last four "start with profile". At the end they are as they were read
 *     07 ea 02 01 4 modes             set the modes
 *
 * Slots 0, 2 and 3 are the lights. Slot 1 stays 0, as in OpenRGB. At the end all four get back what was read at the beginning.
 *
 * From OpenRGB a4d6ce27, EVGAX12Controller.cpp lines 19 to 34, 110 to 126 and 140 to 268 and .h lines 28 to 44, by QuickMythril, GPL-2.0-or-later.
 * Adapted. OpenRGB reads the colors after each change and sends them up to three times, because the mouse drops reports that come too fast
 * without a word. Here only what gives the lights back is read again, the modes too; a frame is sent again each second. After a crash the mouse
 * still shows the last frame: what was there before is then taken from hl_recall(). OpenRGB's RGBController_EVGAX12.cpp, lines 22 and 23: "Lighting changes are
 * volatile and revert to the onboard profile when the mouse is reconnected". Its issue 5776 tells of the tests on a real mouse.
 * EVGA has no public document about these messages.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { uint8_t modes[4], slots[20]; }; /* as they were before */
#define HL_STATE
#include "hid_light.h"

enum { NUMBER = 7, SIZE = 40, HEAD = 0xEA, GET = 1, SET = 2, MODES = 1, SLOTS = 2, ONE_COLOR = 1, TRIES = 5, WRITES = 3 };
static const uint8_t SLOT_OF[] = {0, 2, 3}, OURS[] = {ONE_COLOR, 0, ONE_COLOR, ONE_COLOR}, FLAGS[] = {1, 1, 1, 1};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x3842 && f->product == 0x2422 && f->interface == 1 && hl_declares(f, 8, 0x4B) && hl_declared(f, 0xB0, NUMBER) == SIZE - 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    size_t used = 4; /* what is behind must be 0 */
    if (way == HL_OUTPUT || size != SIZE || r[0] != NUMBER)
        return 0;
    if (way == HL_ASK) {
        used = 1;
    } else if (r[1] != HEAD || (r[3] != MODES && r[3] != SLOTS) || (r[2] != GET && r[2] != SET)) {
        return 0;
    } else if (r[2] == SET && r[3] == MODES) {
        for (int i = 0; i < 4; i++)
            if (r[4 + i] != (i == 1 ? 0 : ONE_COLOR) && r[4 + i] != h->own.modes[i])
                return 0;
        used = 8;
    } else if (r[2] == SET) {
        if ((memcmp(r + 8, (uint8_t[4]){0}, 4) && memcmp(r + 8, h->own.slots + 4, 4)) || (memcmp(r + 20, FLAGS, 4) && memcmp(r + 20, h->own.slots + 16, 4)))
            return 0;
        used = 24;
    }
    while (used < size && !r[used])
        used++;
    return used == size;
}

static int ask(struct hl *h, uint8_t what, uint8_t *to, size_t size)
{
    uint8_t out[SIZE] = {NUMBER, HEAD, GET, what};
    int error = hl_send(h, HL_FEATURE, out, SIZE);
    for (int i = 0; i < TRIES && !error; i++) {
        uint8_t in[SIZE] = {NUMBER};
        int got = hl_ask(h, in, SIZE);
        if (got < 0)
            return got;
        if (got == SIZE && in[1] == HEAD && in[3] == what) {
            memcpy(to, in + 4, size);
            return 0;
        }
    }
    return error ? error : -EPROTO;
}

static int start(struct hl *h)
{
    struct hl_state before;
    uint8_t *slots = h->own.slots;
    int error = ask(h, MODES, h->own.modes, sizeof h->own.modes);
    h->lights = sizeof SLOT_OF;
    if (error || (error = ask(h, SLOTS, slots, sizeof h->own.slots)) || !hl_recall(h, &h->own, &before, sizeof before))
        return error;
    if (!memcmp(h->own.modes, OURS, 4)) /* still as frame() sets them */
        memcpy(h->own.modes, before.modes, 4);
    if (slots[0] == 255 && !memcmp(slots + 4, (uint8_t[4]){0}, 4) && slots[8] == 255 && slots[12] == 255 && !memcmp(slots + 16, FLAGS, 4))
        memcpy(slots, before.slots, sizeof before.slots);
    return 0;
}

static int set(struct hl *h, uint8_t what, const uint8_t *data, size_t size)
{
    uint8_t out[SIZE] = {NUMBER, HEAD, SET, what};
    memcpy(out + 4, data, size);
    return hl_send(h, HL_FEATURE, out, SIZE);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t slots[20] = {0};
    memcpy(slots + 16, FLAGS, 4);
    for (size_t i = 0; i < sizeof SLOT_OF; i++) {
        slots[SLOT_OF[i] * 4] = 255; /* brightness */
        memcpy(slots + SLOT_OF[i] * 4 + 1, rgb + i * 3, 3);
    }
    int error = set(h, SLOTS, slots, sizeof slots);
    return error || old ? error : set(h, MODES, OURS, sizeof OURS);
}

/* Set it until the mouse says that it has it. */
static int give_back(struct hl *h, uint8_t what, const uint8_t *data, size_t size)
{
    uint8_t now[20] = {0};
    int error = 0;
    for (int i = 0; i < WRITES; i++)
        if ((error = set(h, what, data, size)) || (error = ask(h, what, now, size)) || !memcmp(now, data, size))
            return error;
    return -EIO;
}

static int release(struct hl *h)
{
    int error = give_back(h, SLOTS, h->own.slots, sizeof h->own.slots), after = give_back(h, MODES, h->own.modes, sizeof h->own.modes);
    return error ? error : after;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 10 * HL_MS, .frame_gap = 50 * HL_MS, .again = 1000 * HL_MS, /* OpenRGB waits 5 ms */
};
