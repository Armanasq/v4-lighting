/*
 * drgb: light hubs that speak DeepRGB's protocol, sold as DeepRGB, Airgoo, YICO, NEEDMAX and JPU (5 V ARGB).
 * See hid_light.h for the rules that every driver keeps.
 *
 * What is sent, and nothing else. Reports without a number, so 0 is in front. Colors are RGB, counts have the high byte first:
 *
 *  version 4, 1025 bytes
 *     100+i 99+n count, 1020 bytes           report i of n, and how many lights it has. All 1020 bytes together: 72 bytes with the count of
 *                                            each output, then the colors of all
 *  versions 3 and 1, 65 bytes
 *     60 BB (version 1: 46 BB), the counts   how many lights each output has
 *     100+i, 21 lights                       the colors. The last report has 200+i. (Version 1: 71+i, and 163+i)
 *  version 2, 65 bytes
 *     part, parts, output, BB, 20 lights     the colors of one output; parts count from 1
 *
 * The hub goes back to its own light half a second after the last report, so nothing is stored, a whole frame goes out again after 0.4 s, and
 * there is nothing to send at the end. OpenRGB sends a report 65 for that, of another size than the hub's in version 4: not needed here.
 *
 * No fans here. The hubs with an F also rule fans, over the same interface: messages that begin with 00 30 33, one of which changes fans and
 * light together. None of them is sent, and nobody says what these fans do while colors come, so 2486:3616, 3628, 3636, 3f16, 3f28, 3217, 3229,
 * 3232 and 2023:1408 are not here.
 *
 * Adapted from OpenRGB a4d6ce27, Controllers/DRGBController (DRGBController.cpp lines 190 to 285, RGBController_DRGB.cpp lines 134 to 262,
 * DRGBDevices.cpp), by Zhi Yan, 2024, GPL-2.0-or-later. Its faults that are not here: it cuts the count of an output to one byte, so 256
 * lights become none; in version 3 the mark of the last report runs over above 1176 lights, so more are refused here; and an output without
 * lights stops the whole hub, says the next source, so it gets one dark light here.
 * github.com/murdarch/airgoo-led-driver f5f7635c, airgoo.py (MIT), tried by its author on a 2486:3216: version 4, the half second, the
 * output without lights. The other versions have OpenRGB as their only source.
 * github.com/Rin010/FanControl.DRGB 2f9e2ebd, docs/protocol.md (MIT): what the hubs with fans take. Facts only.
 *
 * Power: no maker's figure was found. signalrgb.com, "The ultimate guide to RGB controllers", gives the Airgoo AG-DRGB16 22.5 W, which is also
 * what the 5 V pins of one SATA plug carry. So all lights together get 80% of 4.5 A in every hub here, and one output what hid_light.h gives
 * a plug. That the others have such a plug too is our assumption.
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SMALL = 65, BIG = 1025, COUNTS = 72, PART = 21, PART_2 = 20, TOTAL_MA = 3600 };

static const struct model {
    uint16_t vendor, product;
    uint8_t interface, outputs, first, last; /* versions 3 and 1: the first report with colors, and what the last one has more */
    uint16_t most;                           /* lights on an output */
    uint8_t version;
} MODELS[] = {
    {0x2486, 0x3608, 0, 8, 0, 0, 512, 4},       /* DeepRGB LED V4 */
    {0x2486, 0x3204, 0, 4, 0, 0, 256, 4},       /* Airgoo AG-DRGB04 */
    {0x2486, 0x3216, 0, 16, 0, 0, 256, 4},      /* Airgoo AG-DRGB16 */
    {0x2486, 0x3F08, 0, 8, 0, 0, 256, 4},       /* Airgoo AG-DRGB08 */
    {0x2486, 0x3208, 0, 8, 0, 0, 512, 4},       /* DeepRGB L8 V5 */
    {0x2486, 0x3215, 0, 16, 0, 0, 256, 4},      /* DeepRGB U16 V5 */
    {0x2486, 0x3228, 0, 32, 0, 0, 256, 4},      /* DeepRGB C16 V5 */
    {0x2486, 0x1616, 0, 16, 0, 0, 256, 4},      /* YICO 16 ELITE */
    {0x2023, 0x1209, 0, 8, 100, 100, 256, 3},   /* DeepRGB LED V3 */
    {0x2023, 0x1221, 0, 16, 100, 100, 256, 3},  /* DeepRGB ULTRA V3 */
    {0x2023, 0x1226, 0, 30, 100, 100, 256, 3},  /* DeepRGB CORE V3 */
    {0x1368, 0x6077, 0, 8, 100, 100, 256, 3},   /* YICO 8 ELITE */
    {0x1368, 0x6078, 0, 8, 100, 100, 256, 3},   /* YICO 08 ELITE */
    {0x1368, 0x6079, 0, 8, 100, 100, 132, 3},
    {0x2023, 0x1208, 0, 8, 0, 0, 256, 2},       /* DeepRGB LED Controller */
    {0x2023, 0x1220, 0, 16, 0, 0, 256, 2},      /* DeepRGB ULTRA */
    {0x2023, 0x1210, 0, 16, 0, 0, 256, 2},      /* DeepRGB SIG AB */
    {0x2023, 0x1211, 0, 6, 0, 0, 256, 2},       /* DeepRGB SIG CD */
    {0x2023, 0x1215, 0, 6, 0, 0, 256, 2},       /* DeepRGB Strimer Controller */
    {0x2023, 0x1407, 0, 8, 71, 92, 132, 1},     /* DeepRGB E8 */
    {0x2023, 0x1416, 0, 16, 71, 92, 132, 1},    /* DeepRGB E16 */
    {0x2023, 0x1410, 0, 10, 71, 92, 132, 1},    /* NEEDMAX 10 ELITE */
    {0x2023, 0x1412, 0, 12, 71, 92, 60, 1},     /* JPU ELITE */
    {0x2023, 0x1614, 0, 14, 71, 92, 132, 1},    /* YICO 14 LCD */
};

static const struct model *model_of(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (MODELS[i].vendor == f->vendor && MODELS[i].product == f->product)
            return MODELS + i;
    return NULL;
}
static size_t size_of(const struct model *m) { return m->version == 4 ? BIG : SMALL; }

static int fits(const struct hl_facts *f)
{
    const struct model *m = model_of(f);
    return m && f->interface == m->interface && hl_declared(f, 0x90, 0) == size_of(m) - 1;
}

static int least(int a, int b) { return a < b ? a : b; }
static int parts_of(int lights, int part) { return (lights + part - 1) / part; }

/* The counts as the hub gets them, an output without lights as one. Returns their sum. */
static int count(const struct hl *h, const struct model *m, uint8_t *out)
{
    int all = 0;
    for (int i = 0; i < m->outputs; i++) {
        int lights = h->outputs[i] ? h->outputs[i] : 1;
        out[2 * i] = (uint8_t)(lights >> 8);
        out[2 * i + 1] = (uint8_t)lights;
        all += lights;
    }
    return all;
}

/* The begin of each report: how many bytes stand before the colors, and in *lights how many colors follow. 0: there is no such report. */
static int head(const struct hl *h, const struct model *m, int output, int part, uint8_t *out, int *lights)
{
    uint8_t counts[COUNTS] = {0};
    int all = count(h, m, counts);
    if (m->version == 4) {
        int parts = parts_of(COUNTS + 3 * all, BIG - 5), before = part ? part * (BIG - 5) - COUNTS : 0;
        *lights = least(all - before / 3, (BIG - 5 - (part ? 0 : COUNTS)) / 3);
        if (part >= parts)
            return 0;
        memcpy(out, (uint8_t[]){0, (uint8_t)(100 + part), (uint8_t)(99 + parts), (uint8_t)(*lights >> 8), (uint8_t)*lights}, 5);
        if (part)
            return 5;
        memcpy(out + 5, counts, COUNTS);
        return 5 + COUNTS;
    }
    if (m->version == 2) {
        int parts = parts_of(h->outputs[output], PART_2);
        *lights = least(h->outputs[output] - part * PART_2, PART_2);
        memcpy(out, (uint8_t[]){0, (uint8_t)(part + 1), (uint8_t)parts, (uint8_t)output, 0xBB}, 5);
        return part < parts ? 5 : 0;
    }
    if (!part) {
        *lights = 0;
        out[1] = m->version == 1 ? 0x46 : 0x60;
        out[2] = 0xBB;
        memcpy(out + 3, counts, 2 * (size_t)m->outputs);
        return 3 + 2 * m->outputs;
    }
    part--;
    int parts = parts_of(all, PART);
    *lights = least(all - part * PART, PART);
    out[1] = (uint8_t)(m->first + part + (part == parts - 1 ? m->last : 0));
    return part < parts ? 2 : 0;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    const struct model *m = model_of(&h->facts);
    if (!m || way != HL_OUTPUT || size != size_of(m))
        return 0;
    uint8_t out[BIG];
    for (int output = 0; output < (m->version == 2 ? m->outputs : 1); output++)
        for (int part = 0, begins, lights;; part++) {
            memset(out, 0, sizeof out);
            begins = head(h, m, output, part, out, &lights);
            if (!begins)
                break;
            size_t used = (size_t)(begins + lights * 3);
            if (!memcmp(out, r, (size_t)begins) && !memcmp(out + used, r + used, size - used))
                return 1;
        }
    return 0;
}

static int start(struct hl *h)
{
    const struct model *m = model_of(&h->facts);
    uint8_t counts[COUNTS];
    int error = hl_told(h, m->outputs, m->most, HL_PLUG);
    if (!error && m->version != 2 && count(h, m, counts) > (m->version == 4 ? HL_LIGHTS : m->version == 3 ? 56 * PART : 1800))
        error = -E2BIG;
    return error ? error : hl_feed(h, 0, h->lights, TOTAL_MA);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    (void)old; /* a hub shows only what came in the last half second, so every frame is whole */
    const struct model *m = model_of(&h->facts);
    uint8_t all[(HL_LIGHTS + HL_OUTPUTS) * 3], *to = all, out[BIG];
    int error = 0;
    for (int i = 0; i < m->outputs; rgb += 3 * h->outputs[i++]) {
        size_t bytes = 3 * (size_t)h->outputs[i];
        memcpy(to, rgb, bytes);
        if (!bytes && m->version != 2)
            memset(to, 0, bytes = 3);
        to += bytes;
    }
    to = all;
    for (int output = 0; output < (m->version == 2 ? m->outputs : 1); output++)
        for (int part = 0, begins, lights; !error; part++) {
            memset(out, 0, sizeof out);
            begins = head(h, m, output, part, out, &lights);
            if (!begins)
                break;
            memcpy(out + begins, to, 3 * (size_t)lights);
            to += 3 * lights;
            error = hl_send(h, HL_OUTPUT, out, size_of(m));
        }
    return error;
}

static int release(struct hl *h)
{
    (void)h;
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 0, .frame_gap = 50 * HL_MS, .again = 400 * HL_MS,
};
