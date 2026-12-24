/* qmk.h: what the drivers for keyboards with QMK firmware share: vialrgb.c, keychron.c and via.c. See hid_light.h for the rules.
 *
 * They talk over QMK's "raw HID", an interface of its own with usage FF60:61 (tmk_core/protocol/usb_descriptor.c, RawReport): 32 bytes each way,
 * without a report number. The keyboard answers each message with the same message, in which it has filled in what was asked,
 * or with FF in front if it doesn't know it (quantum/via.c, raw_hid_receive). The next one is sent only after that answer.
 * The same channel changes keys and macros, and in most firmware tells which keys are pressed. So allowed() of each driver knows whole messages.
 *
 * Read in qmk_firmware 8994cbeb and 0.18.0 to 0.27.0, vial-qmk dd43959a and Keychron's qmk_firmware 57e682ca, all GPL-2.0-or-later.
 */
#ifndef QMK_H
#define QMK_H
#include <stddef.h>
#include "hid_light.h"

enum { MESSAGE = 32, REPORT = MESSAGE + 1, PACKET = 9 }; /* PACKET: the most lights in a message */

static inline int qmk_fits(const struct hl_facts *f) { return hl_declares(f, 0xFF60, 0x61); }

/* What else to know of a keyboard whose effect is 0, which is "off": the firmware only switches the light off when that is set, and keeps the effect
 * that was there last (quantum/via.c, vialrgb.c, rgb_matrix.c). It never tells which one that is while the light is off. So after our own effect
 * nobody could put the old one back: the next press of the light key would show ours, and store it. Such a keyboard is not lit,
 * whatever hl_recall() has. */
static inline int qmk_lit(int effect) { return effect ? 0 : -ESHUTDOWN; }

/* An output report with number 0 and nothing behind the first `used` bytes of its message. */
static inline int qmk_whole(enum hl_way way, const uint8_t *report, size_t size, size_t used)
{
    static const uint8_t NONE[MESSAGE];
    return way == HL_OUTPUT && size == REPORT && !report[0] && used <= MESSAGE && !memcmp(report + 1 + used, NONE, MESSAGE - used);
}

/* Send a message and wait for its answer, which starts with the same `same` bytes. Others are for another program. */
static inline int qmk_ask(struct hl *h, const uint8_t *message, size_t size, size_t same, uint8_t answer[MESSAGE])
{
    uint8_t out[REPORT] = {0};
    memcpy(out + 1, message, size);
    int got = hl_send(h, HL_OUTPUT, out, sizeof out);
    for (int others = 0; !got && others < 16; others++) {
        got = hl_answer(h, message, 0, answer, MESSAGE);
        if (got == MESSAGE && !memcmp(answer + 1, message + 1, same - 1) && (answer[0] == message[0] || answer[0] == 0xFF))
            return answer[0] == message[0] ? 0 : -EPROTONOSUPPORT;
        got = got < 0 ? got : 0;
    }
    return got ? got : -EPROTO;
}
#define ASK(h, same, answer, ...) qmk_ask(h, (const uint8_t[]){__VA_ARGS__}, sizeof(uint8_t[]){__VA_ARGS__}, same, answer)

/* Give the brightness of all lights back that message 08 told, on this channel. Where the keyboard has a limit below 255 it rounds down both times,
 * so each time would be a little darker. Then one more is right, for every value and limit (quantum/via.c). */
static inline int qmk_brightness(struct hl *h, uint8_t channel, uint8_t brightness)
{
    uint8_t in[MESSAGE];
    int error = ASK(h, 3, in, 7, channel, 1, brightness);
    error = error ? error : ASK(h, 3, in, 8, channel, 1);
    return error || in[3] >= brightness || brightness == 255 ? error : ASK(h, 3, in, 7, channel, 1, (uint8_t)(brightness + 1));
}

/* The hue, saturation and value that quantum/color.c, hsv_to_rgb_impl(), turns back into nearly this color: a channel is off by 4 of 255 at
 * most, by 0.85 on average. */
static inline void qmk_hsv(const uint8_t rgb[3], uint8_t hsv[3])
{
    int r = rgb[0], g = rgb[1], b = rgb[2], most = r > g ? r : g, least = r < g ? r : g;
    most = b > most ? b : most;
    least = b < least ? b : least;
    int range = most - least, turn = most == r ? 85 * (g - b) : most == g ? 170 * range + 85 * (b - r) : 340 * range + 85 * (r - g);
    int saturation = most ? 255 - (least * 256 + most - 1) / most : 0;
    turn += turn < 0 ? 510 * range : 0;
    hsv[0] = range ? (uint8_t)((turn + range) / (2 * range)) : 0;
    hsv[1] = saturation < 0 ? 0 : (uint8_t)saturation;
    hsv[2] = (uint8_t)most;
}
#endif
