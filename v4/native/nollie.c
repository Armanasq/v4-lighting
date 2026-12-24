/*
 * nollie: hubs for the lights of fans and strips (5 V ARGB) by Nollie, some sold as PrismRGB.
 * See hid_light.h for the rules that every driver keeps.
 *
 * What is sent, and nothing else. All reports are output reports without a number, so 0 is in front:
 *
 *  small hubs, 65 bytes
 *     FC 03                                    how many lights are on each output? The answer: 2 bytes each, low first
 *     output * step + part, 21 lights          the colors of an output, 21 lights in a part
 *     FF                                       show them
 *  big hubs, 1025 bytes
 *     channel flag high low, up to 256 lights  the colors of an output and how many. Channel 15 has flag 1 and 31 flag 2, both are
 *                                              always sent, and 8 ms follow
 *  Nollie 16 with firmware 2 (2a16), 1025 bytes
 *     F9 08                                    how many lights?
 *     channel 0 0 0, up to 256 lights          the colors, then FF as above
 *
 * Nothing here is stored. FE 01, 02 and 03, 80, 88, F6 and FA set the hub's own effect, its counts or its power, and are never sent.
 * For the same reason 16d2:1f11 is not here: its sources tell it the number of lights with FE 03, and none says whether it keeps that.
 *
 * Sources, read for facts only:
 *  OpenRGB a4d6ce27, Controllers/NollieController (GPL-2.0-or-later): NollieController.cpp lines 137 to 248, NollieDevices.cpp lines 18
 *  to 210, RGBController_Nollie.cpp lines 146 to 194.
 *  The maker's own plug-ins, no license: github.com/NollieL/NollieController addd00a2, "Nollie8 v2.js" lines 79 to 171 (FC 03 and the
 *  frames of 16d2:1f01), "Nollie_28_12_1.2.js" (12 outputs of 42 lights; OpenRGB has only one of them), "Nollie L1_1.2.js" and "L2" (600
 *  lights in all, line 20).
 *  github.com/PrismRGB/PrismRGB-Plugins 26483078, "Prism_8/Prism 8.js" lines 78 to 225, no license: the same for 16d5:1f01.
 *  github.com/AbdulWasayWk/OpenNollie d5cd5bbd, docs/PROTOCOL.md (GPL-3.0): 16d5:2a16, seen on a real one.
 *  github.com/hyperb1iss/hypercolor 61632203, docs/specs/45-nollie-protocol-driver.md (Apache-2.0): firmware 2 goes back to its own effect
 *  half a second after the last frame, so an unchanged one is repeated.
 *
 * Power: the hub sends on whatever comes, so this driver counts. Read on nolliergb.com, the maker's site, on 25 December 2026:
 *  60 mA for a white light (guide "Why Nollie Controllers Use Molex Over SATA"), so 20 mA for a color at 255; and the products' own pages:
 *  Nollie 8: 2 fuses of 4 A, each for a group of outputs (the 8 PLUS: "4 A continuous per group"). No source says which outputs are a
 *  group, so all lights together may take what one fuse allows, and one output half of that.
 *  Nollie 16 and 32: one fuse of 15 A, and this driver stops at half. One output gets 3 A, usual for such a plug (signalrgb.com, "The
 *  ultimate guide to RGB controllers").
 *  Nollie 1: from USB, at most 2.6 A. This driver takes 0.5 A, what a USB 2 port gives.
 *  The fuses of the 28 12, L1, L2 and Prism 8 are in no source. 2 A for them is our assumption: half of the smallest fuse named above.
 *  16d5:1f01 can be a Prism 8, so it gets that too.
 * A dark light takes "just under 1 mA" (pjrc.com, "How much current do WS2812 NeoPixel LEDs really use"); that is counted. A frame that
 * needs more is dimmed as a whole. "Prism 8.js" also dims everything to 0.75 (line 33). It doesn't say why, and that alone would still let
 * 45 A through, so it is not repeated here.
 * Never tried by this project on a real one.
 */
#include <stdint.h>
struct hl_state { const struct model *model; };
#define HL_STATE
#include "hid_light.h"

enum { SMALL = 65, BIG = 1025, PART = 21, ASK = 0xFC, ASK_COUNTS = 3, ASK_2 = 0xF9, ASK_COUNTS_2 = 8, SHOW = 0xFF, NONE = 255 };

struct model {
    uint16_t vendor, product;
    uint8_t interface, outputs, step, green_first; /* step: from an output's first part to the next output's, 0 in big hubs */
    uint16_t most, all, mA_each, mA;               /* lights on one output and on all; what one may take, and all together */
    uint8_t ask, what;                             /* the question for the number of lights, if a source has one */
    const uint8_t *channel;                        /* of each output in a big hub */
};
static const uint8_t OF_32[] = {5, 4, 3, 2, 1, 0, 15, 14, 26, 27, 28, 29, 30, 31, 8, 9, 19, 18, 17, 16, 7, 6, 25, 24, 23, 22, 21, 20, 13, 12, 11, 10},
                     OF_16[] = {19, 18, 17, 16, 24, 25, 26, 27, 20, 21, 22, 23, 31, 30, 29, 28},
                     OF_16_2[] = {3, 2, 1, 0, 8, 9, 10, 11, 4, 5, 6, 7, 15, 14, 13, 12};
static const struct model MODELS[] = {
    {0x16D2, 0x1F01, 0, 8, 6, 1, 126, 1008, 2000, 4000, ASK, ASK_COUNTS, NULL}, /* Nollie 8 */
    {0x16D5, 0x1F01, 0, 8, 6, 1, 126, 1008, 2000, 2000, ASK, ASK_COUNTS, NULL}, /* Prism 8, Nollie 8 with firmware 2 */
    {0x16D5, 0x2A08, 2, 8, 6, 1, 126, 1008, 2000, 4000, 0, 0, NULL},            /* the same with firmware 2.1 */
    {0x16D5, 0x2C08, 2, 8, 6, 1, 126, 1008, 2000, 2000, 0, 0, NULL},
    {0x16D5, 0x1F11, 0, 1, 30, 1, 630, 630, 500, 500, 0, 0, NULL},              /* Nollie 1 */
    {0x16D5, 0x2A01, 2, 1, 30, 1, 630, 630, 500, 500, 0, 0, NULL},
    {0x16D2, 0x1616, 2, 12, 2, 0, 42, 504, 2000, 2000, 0, 0, NULL},             /* Nollie 28 12, L1 and L2 */
    {0x16D2, 0x1617, 2, 8, 25, 0, 525, 600, 2000, 2000, 0, 0, NULL},
    {0x16D2, 0x1618, 2, 8, 25, 0, 525, 600, 2000, 2000, 0, 0, NULL},
    {0x3061, 0x4716, 0, 16, 0, 1, 256, HL_LIGHTS, 3000, 7500, 0, 0, OF_16},     /* Nollie 16 */
    {0x16D5, 0x4716, 0, 16, 0, 1, 256, HL_LIGHTS, 3000, 7500, 0, 0, OF_16_2},
    {0x16D5, 0x2A16, 0, 16, 0, 1, 256, HL_LIGHTS, 3000, 7500, ASK_2, ASK_COUNTS_2, OF_16_2},
    {0x3061, 0x4714, 0, 32, 0, 1, 256, HL_LIGHTS, 3000, 7500, 0, 0, OF_32},     /* Nollie 32 */
    {0x16D5, 0x4714, 0, 32, 0, 1, 256, HL_LIGHTS, 3000, 7500, 0, 0, OF_32},
    {0x16D5, 0x2A32, 0, 32, 0, 1, 256, HL_LIGHTS, 3000, 7500, 0, 0, OF_32},
};

static const struct model *model_of(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (MODELS[i].vendor == f->vendor && MODELS[i].product == f->product)
            return MODELS + i;
    return NULL;
}
static size_t size_of(const struct model *m) { return m->step ? SMALL : BIG; }

static int fits(const struct hl_facts *f)
{
    const struct model *m = model_of(f);
    return m && f->interface == m->interface && hl_declared(f, 0x90, 0) == size_of(m) - 1;
}

static int empty(const uint8_t *bytes, size_t size)
{
    while (size && !*bytes)
        bytes++, size--;
    return !size;
}
static int output_of(const struct model *m, uint8_t channel)
{
    for (int i = 0; i < m->outputs; i++)
        if (m->channel[i] == channel)
            return i;
    return NONE;
}
/* What a channel of a big hub has in front of its colors; 0 if there is nothing to send. */
static int head(const struct hl *h, const struct model *m, uint8_t channel, uint8_t out[5])
{
    int output = output_of(m, channel), lights = output == NONE ? 0 : h->outputs[output];
    int flag = m->ask ? 0 : channel == 15 ? 1 : channel == 31 ? 2 : 0;
    memcpy(out, (uint8_t[]){0, channel, (uint8_t)flag, m->ask ? 0 : (uint8_t)(lights >> 8), m->ask ? 0 : (uint8_t)lights}, 5);
    return output != NONE && (lights || flag);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    const struct model *m = model_of(&h->facts);
    if (!m || way != HL_OUTPUT || size != size_of(m) || r[0])
        return 0;
    if (r[1] == SHOW && (m->step || m->ask))
        return empty(r + 2, size - 2);
    if (m->ask && r[1] == m->ask)
        return r[2] == m->what && empty(r + 3, size - 3);
    size_t used;
    if (m->step) {
        int output = r[1] / m->step, before = r[1] % m->step * PART;
        if (output >= m->outputs || before >= h->outputs[output])
            return 0;
        int lights = h->outputs[output] - before;
        used = 2 + 3 * (size_t)(lights < PART ? lights : PART);
    } else {
        uint8_t begins[5];
        if (r[1] >= HL_OUTPUTS || !head(h, m, r[1], begins) || memcmp(begins, r, 5))
            return 0;
        used = 5 + 3 * (size_t)h->outputs[output_of(m, r[1])];
    }
    return used <= size && empty(r + used, size - used);
}

/* The lights on each output: what the user said, or else what the hub says. */
static int start(struct hl *h)
{
    const struct model *m = h->own.model = model_of(&h->facts);
    uint8_t out[BIG] = {0, m->ask, m->what}, in[BIG];
    int said = 0, most = 0;
    for (int i = 0; i < HL_OUTPUTS; i++)
        said |= h->outputs[i];
    if (!said) {
        if (!m->ask)
            return -ENODATA;
        int error = hl_send(h, HL_OUTPUT, out, size_of(m));
        int got = error ? error : hl_answer(h, out, 0, in, sizeof in);
        if (got < m->outputs * 2)
            return got < 0 ? got : -EPROTO;
        for (int i = 0; i < m->outputs; i++)
            h->outputs[i] = in[2 * (m->channel ? m->channel[i] : i)] | in[2 * (m->channel ? m->channel[i] : i) + 1] << 8;
    }
    for (int i = 0; i < HL_OUTPUTS; i++) {
        if (h->outputs[i] < 0 || h->outputs[i] > (i < m->outputs ? m->most : 0))
            return said ? -E2BIG : -EPROTO;
        h->lights += h->outputs[i];
        most += h->outputs[i] == m->most;
    }
    /* A hub that nobody told says 0, or its most for every output. With more lights than mA it could not even keep them dark; no
     * model has an output for which that is true and not for all together. */
    return !said && (!h->lights || most == m->outputs) ? -ENODATA : h->lights > m->all || h->lights >= m->mA ? -E2BIG : 0;
}

/* What the colors of a frame are multiplied with: may / sum. */
struct dim { uint32_t may, sum; };

/* Dim more if these lights would take too much: 1 mA each, and 20 mA for a color at 255. */
static void limit(struct dim *dim, uint32_t sum, int lights, int mA)
{
    uint32_t may = (uint32_t)(mA - lights) * 255 / 20;
    if ((uint64_t)may * dim->sum < (uint64_t)dim->may * sum)
        *dim = (struct dim){may, sum};
}

/* The colors of some lights, dimmed and in the order of the hub. */
static void put(uint8_t *out, const struct model *m, const uint8_t *rgb, int lights, struct dim dim)
{
    for (int i = 0; i < lights * 3; i++)
        out[m->green_first && i % 3 < 2 ? i / 3 * 3 + 1 - i % 3 : i] = (uint8_t)((uint64_t)rgb[i] * dim.may / dim.sum);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    (void)old; /* a hub shows only what came since the last time, so every frame is whole */
    const struct model *m = h->own.model;
    uint8_t out[BIG];
    uint32_t sum = 0;
    struct dim dim = {1, 1};
    int error = 0, first[HL_OUTPUTS + 1] = {0};
    for (int i = 0; i < HL_OUTPUTS; i++) {
        uint32_t before = sum;
        first[i + 1] = first[i] + h->outputs[i];
        for (int k = first[i] * 3; k < first[i + 1] * 3; k++)
            sum += rgb[k];
        limit(&dim, sum - before, h->outputs[i], m->mA_each);
    }
    limit(&dim, sum, h->lights, m->mA);
    for (int i = 0; m->step && i < m->outputs; i++)
        for (int part = 0; part * PART < h->outputs[i] && !error; part++) {
            int lights = h->outputs[i] - part * PART;
            memset(out, 0, SMALL);
            out[1] = (uint8_t)(i * m->step + part);
            put(out + 2, m, rgb + (first[i] + part * PART) * 3, lights < PART ? lights : PART, dim);
            error = hl_send(h, HL_OUTPUT, out, SMALL);
        }
    for (int channel = 0; !m->step && channel < HL_OUTPUTS && !error; channel++) {
        memset(out, 0, BIG);
        if (!head(h, m, (uint8_t)channel, out))
            continue;
        int output = output_of(m, (uint8_t)channel);
        put(out + 5, m, rgb + first[output] * 3, h->outputs[output], dim);
        error = hl_send(h, HL_OUTPUT, out, BIG);
        if (out[2])
            hl_keep(&h->last_report, 8 * HL_MS);
    }
    if (error || (!m->step && !m->ask))
        return error;
    memset(out, 0, sizeof out);
    out[1] = SHOW;
    return hl_send(h, HL_OUTPUT, out, size_of(m));
}

/* Dark, as the maker's plug-ins leave it. Firmware 2 then goes back to its own effect by itself. */
static int release(struct hl *h)
{
    static const uint8_t DARK[HL_LIGHTS * 3];
    return frame(h, DARK, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    /* The maker's plug-ins send up to 60 frames a second, without a gap between the reports. */
    .report_gap = 0, .frame_gap = 33 * HL_MS, .again = 200 * HL_MS,
};
