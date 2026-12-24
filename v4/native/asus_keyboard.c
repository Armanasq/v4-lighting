/*
 * asus_keyboard: ASUS ROG and TUF keyboards (USB 0b05). See hid_light.h for the rules that every driver keeps.
 *
 * All reports have 64 bytes and no number. What is sent, and nothing else:
 *
 *     12 12                              which keys has it? Not asked if they are all the same for the lights. Answer: 12 12, two
 *                                        bytes, the hundreds of the region (1 or 2) and its rest: 1 17 is US, 2 4 is UK
 *     C0 81 count 00, then count times   the colors of up to 15 lights, by their numbers. Each model has its own; they are the
 *         number red green blue          tables below. The K1 and K5 have five lights, all of number 0, told apart by their order
 *
 * In both sources 50 55 is what stores, and 51 2C sets an effect of the keyboard. Neither can be sent.
 *
 * Adapted from OpenRGB a4d6ce27, "Driver for ASUS Aura keyboard", by Mola19, (c) the OpenRGB project, GPL-2.0-or-later, in
 * Controllers/AsusAuraUSBController/AsusAuraKeyboardController: AsusAuraKeyboardController.cpp lines 155 to 173, 277 to 311 and
 * 718 to 732 (messages), RGBController_AsusAuraKeyboard.cpp lines 421 to 517 (which table), AsusAuraKeyboardLayouts.h (tables) and
 * AsusAuraKeyboardControllerDetect.cpp (products and interfaces). Facts only from g-helper ddece35f, by seerge, GPL-3.0, in
 * app/Peripherals/Keyboard: AsusKeyboard.cs lines 367 to 373 (the answer begins with the question) and 787 to 794 (what stores),
 * AuraKeyboardLayouts.cs. Its tables agree with OpenRGB's on every key but one of the Azoth, and add three things: the keys I, K,
 * left Alt and left Windows of the Scope TKL, which OpenRGB leaves out so that its picture of that keyboard is shifted; the
 * Scope II 96 RX with US keys; and the K3 Gen II with ISO keys.
 * Never tried by this project on a real one. ASUS has no public document about these messages.
 */
#define _GNU_SOURCE /* memmem */
#include <stdint.h>
struct hl_state { int iso; };
#define HL_STATE
#include "hid_light.h"

enum { REPORT = 65, AT_ONCE = 15, SOFT = 32 }; /* REPORT: with the number, always 0, in front */

/* Two hex digits for each place, row by row: the number of the light there, or none. */
static const char K7[] =
    "00..18202830..4048505860687078..808890.........."
    "0111192129313941495159616979....818991..99a1a9b1"
    "02..121a222a323a424a525a626a7a..828a92..9aa2aab2"
    "03..131b232b333b434b535b63..7b..........9ba3ab.."
    "04..141c242c343c444c545c..7c......8c....9ca4acb4"
    "050d15......35......4d5d65..7d..858d95..9d..ad..";
static const char AZOTH[] =
    "00081018202830384048505860......"
    "0109111921293139414951596169..79"
    "02..0a121a222a323a424a525a626a7a"
    "03..0b131b232b333b434b535b..6b7b"
    "04..141c242c343c444c545c64..747c"
    "050d15......35......555d656d757d";
static const char SCOPE[] =
    "00..18202830..4048505860687078..808890......a8b0"
    "0111192129313941495159616979....818991..99a1a9b1"
    "02..121a222a323a424a525a626a7a..828a92..9aa2aab2"
    "03..131b232b333b434b535b63..7b..........9ba3ab.."
    "04..141c242c343c444c545c..7c......8c....9ca4acb4"
    "05151d......35......4d5d65..7d..858d95..9d..ad..";
static const char SCOPE_TKL[] =
    "00..18202830..404850586068707880..90................"
    "0111192129313941495159616979..818991................"
    "02..121a222a323a424a525a626a7a828a92................"
    "03..131b232b333b434b535b636b7b......................"
    "040c141c242c343c444c545c..7c....8c.................."
    "05151d......35......4d5d65..7d858d95................"
    "060e161e262e363e464e565e666e767e868e969ea6aeb6bec6ce";
static const char SCOPE_II[] =
    "00..18202830..4048505860687078..808890....a0...."
    "0111192129313941495159616979....818991..99a1a9b1"
    "02..121a222a323a424a525a626a7a..828a92..9aa2aab2"
    "03..131b232b333b434b535b63..7b..........9ba3ab.."
    "04..141c242c343c444c545c..7c......8c....9ca4acb4"
    "050d15....2d353d....4d5d65..7d..858d95..9d..ad..";
static const char SCOPE_II_96[] =
    "0008101820283038404850586068707880..88"
    "0109111921293139414951596169..79818991"
    "020a121a222a323a424a525a626a..7a828a92"
    "030b131b232b333b434b535b..6b..7b838b.."
    "04..141c242c343c444c545c64..747c848c94"
    "050d15....2d353d....555d656d757d858d..";
static const char SCOPE_II_96_RX[] =
    "000810182028303840485058606870788088.."
    "0109111921293139414951596169..79818991"
    "020a121a222a323a424a525a626a..7a828a92"
    "030b131b232b333b434b535b..6b..7b838b.."
    "04..141c242c343c444c545c64..747c848c94"
    "050d15..252d353d45..555d656d757d858d..";
static const char FLARE[] =
    "..00..18202830..4048505860687078..808890..b8........"
    "..0111192129313941495159616979....818991..99a1a9b1.."
    "..02..121a222a323a424a525a626a7a..828a92..9aa2aab2.."
    "b903..131b232b333b434b535b63..7b..........9ba3ab..ba"
    "..04..141c242c343c444c545c..7c......8c....9ca4acb4.."
    "..050d15......35......4d5d65..7d..858d95..9d..ad....";
static const char FLARE_II[] =
    "....................................................b0a8...."
    "00..18202830..4048505860687078........808890................"
    "0111192129313941495159616979..........818991........99a1a9b1"
    "02..121a222a323a424a525a626a7a........828a92........9aa2aab2"
    "03..131b232b333b434b535b63..7b......................9ba3ab.."
    "04..141c242c343c444c545c..7c............8c..........9ca4acb4"
    "05151d......35......4d5d65..7d........858d95........9d..ad..";
static const char FLARE_II_ANIMATE[] =
    "00..18202830..4048505860687078........808890................"
    "0111192129313941495159616979..........818991........99a1a9b1"
    "02..121a222a323a424a525a626a7a........828a92........9aa2aab2"
    "03..131b232b333b434b535b63..7b......................9ba3ab.."
    "04..141c242c343c444c545c..7c............8c..........9ca4acb4"
    "05151d......35......4d5d65..7d........858d95........9d..ad.."
    "060e161e262e363e464e565e666e767e868e969ea6aeb6bec6ced6dee6ee";
static const char FALCHION[] =
    "0008101820283038404850586068..70"
    "01..0911192129313941495159616971"
    "02..0a121a222a323a424a525a..6a72"
    "03..131b232b333b434b535b63..6b73"
    "040c14......34......4c545c646c74";
static const char K3_GEN_II[] =
    "00..10182028..303840485860687080788890"
    "0109111921293139414951596171..79818991"
    "02..0a121a222a323a424a525a62727a828a92"
    "03..0b131b232b333b434b535b73..7b838b.."
    "04..141c242c343c444c545c6c..747c848c94"
    "050d15......35......555d..6d757d858d..";
static const char FIVE[] =
    "0000000000";

/* What is different with ISO keys: row, column and the number of the light there now. */
static const char ISO[] = "2e..3d6b410c", ISO_AZOTH[] = "2e..3d6b3e6a410c", ISO_96[] = "2d..3c63410c", ISO_FLARE[] = "2f..3e6b420c",
                  ISO_FLARE_II[] = "3e..4d6b510c", ISO_FALCHION[] = "1e..2d62310b", ISO_K3_GEN_II[] = "2e..3d6b3e73410c";

static const struct model { uint16_t product; int interface, columns; const char *keys, *iso; } MODELS[] = {
    {0x18AA, 1, 24, K7, ISO},                        {0x194B, 1, 24, K7, ISO},
    {0x1A83, 1, 16, AZOTH, ISO_AZOTH},               {0x1A85, 1, 16, AZOTH, ISO_AZOTH},
    {0x18F8, 1, 24, SCOPE, ISO},                     {0x1951, 1, 24, SCOPE, ISO},
    {0x1B12, 1, 24, SCOPE, ISO},                     {0x19F6, 1, 24, SCOPE, ISO},
    {0x19F8, 1, 24, SCOPE, ISO},                     {0x190C, 1, 26, SCOPE_TKL, ""},
    {0x1954, 1, 26, SCOPE_TKL, ""},                  {0x1A05, 1, 26, SCOPE_TKL, ""},
    {0x19D0, 1, 26, SCOPE_TKL, ""},                  {0x1AB3, 1, 24, SCOPE_II, ISO},
    {0x1AB5, 1, 24, SCOPE_II, ISO},                  {0x1AAE, 1, 19, SCOPE_II_96, ISO_96},
    {0x1B78, 1, 19, SCOPE_II_96_RX, ISO_96},         {0x1875, 1, 26, FLARE, ISO_FLARE},
    {0x18CF, 1, 26, FLARE, ISO_FLARE},               {0x18AF, 1, 26, FLARE, ISO_FLARE},
    {0x19FE, 1, 30, FLARE_II, ISO_FLARE_II},         {0x19FC, 1, 30, FLARE_II_ANIMATE, ISO},
    {0x193C, 1, 16, FALCHION, ISO_FALCHION},         {0x193E, 1, 16, FALCHION, ISO_FALCHION},
    {0x1B30, 1, 19, K3_GEN_II, ISO_K3_GEN_II},       {0x1C5E, 1, 19, K3_GEN_II, ISO_K3_GEN_II},
    {0x1945, 2, 5, FIVE, ""},                        {0x1899, 2, 5, FIVE, ""},
};

static const struct model *model(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (f->vendor == 0x0B05 && f->product == MODELS[i].product)
            return &MODELS[i];
    return NULL;
}

static int digit(char c) { return c <= '9' ? c - '0' : c - 'a' + 10; }

/* The number of the light at a place, or -1. */
static int number(const struct hl *h, int place)
{
    const struct model *m = model(&h->facts);
    const char *at = m->keys + 2 * place;
    for (const char *new = h->own.iso ? m->iso : ""; *new; new += 4)
        if (digit(new[0]) * m->columns + digit(new[1]) == place)
            at = new + 2;
    return *at == '.' ? -1 : digit(at[0]) << 4 | digit(at[1]);
}

static int fits(const struct hl_facts *f)
{
    const struct model *m = model(f);
    return m && f->interface == m->interface && memmem(f->descriptor, f->size, "\x06\x00\xFF", 3); /* usage page ff00 */
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    static const uint8_t NONE[REPORT];
    if (way != HL_OUTPUT || size != REPORT || r[0])
        return 0;
    if (r[1] == 0x12)
        return r[2] == 0x12 && !memcmp(r + 3, NONE, REPORT - 3);
    if (r[1] != 0xC0 || r[2] != 0x81 || r[3] < 1 || r[3] > AT_ONCE || r[4] || memcmp(r + 5 + 4 * r[3], NONE, REPORT - 5 - 4 * r[3]))
        return 0;
    for (int i = 0; i < r[3]; i++) { /* only lights that this model has */
        int place = 0;
        while (place < h->lights && number(h, place) != r[5 + 4 * i])
            place++;
        if (place == h->lights)
            return 0;
    }
    return 1;
}

static int start(struct hl *h)
{
    static const uint8_t KEYS[REPORT] = {0, 0x12, 0x12};
    uint8_t answer[REPORT] = {0};
    h->lights = (int)strlen(model(&h->facts)->keys) / 2;
    if (!*model(&h->facts)->iso)
        return 0; /* the same for all */
    int error = hl_send(h, HL_OUTPUT, KEYS, sizeof KEYS), got = error ? error : hl_answer(h, KEYS + 1, 2, answer, sizeof answer);
    h->own.iso = answer[5] != 17 && (answer[5] == 4 || answer[4] == 2);
    return got < 0 ? got : got < 6 ? -EPROTO : 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    (void)old; /* always all lights, as the source does it */
    uint8_t out[REPORT] = {0, 0xC0, 0x81};
    int error = 0;
    for (int place = 0; place < h->lights && !error; place++) {
        int light = number(h, place);
        if (light >= 0) {
            uint8_t *next = out + 5 + 4 * out[3]++;
            *next = (uint8_t)light;
            memcpy(next + 1, rgb + 3 * place, 3);
        }
        if (out[3] == AT_ONCE || (out[3] && place == h->lights - 1)) {
            error = hl_say(h, out, sizeof out, 20); /* ms, as the source waits */
            memset(out + 3, 0, sizeof out - 3);
        }
    }
    return error;
}

/* No source knows how to bring back the keyboard's own effect without setting a new one, so it ends in soft white. What ends that is
 * not known. */
static int release(struct hl *h)
{
    uint8_t rest[HL_LIGHTS * 3];
    memset(rest, SOFT, sizeof rest);
    return frame(h, rest, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* The keyboard sets the pace with its answers. At most 25 frames a second. */
    .report_gap = 1 * HL_MS, .frame_gap = 40 * HL_MS, .again = 1000 * HL_MS,
};
