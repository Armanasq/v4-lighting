/*
 * lianli_uni: the lights of fans on Lian Li's UNI hubs SL (USB 0cf2:a100), SL V2 (a103, a105) and AL V2 (a104), and the Strimer Plus cables (a200).
 * See hid_light.h for the rules that every driver keeps.
 *
 * The hubs also turn the fans, over the same interface: 2x sets a speed, 50 asks for it, and 10 with 31 (SL) or 62 (the V2) lets them follow
 * the mainboard. 10 is also the effect of port 0, so an effect with such a number would rule fans: only the steady one, 01, can go out.
 * What is sent, and nothing else, behind the report number E0. "Set-up" is a feature report, but for a103 and a105, which take all in output reports:
 *
 *     a100         10 30 00, 10 34; 10 32 output*16+fans            the lights don't follow the mainboard, fans on an output
 *     a103, a105   10 60 output*16+fans
 *     a104         10 61 00; 10 60 output+1 fans; at the end 10 63 00 01 02 03
 *     a200         10 40 00, 2C 00 00; at the end 2C and a bit for each output that is lit
 *     all          3x colors                                        an output report: the lights of port x, red, blue, green
 *                  1x 01 00 00 00                                   they are steady
 *     a100, a104   60 00 01                                         shows them
 *
 * On an a104 each ring of the fans is a port: 8 lights inside, 12 outside. A light gets at most 460 for its three colors together, as in unihub_rgb.py.
 * Nobody says whether these hubs store what they show, or what they showed before, so an unchanged picture is never repeated, moving ones are
 * refused by the app, and nothing is sent at the end.
 *
 * Sources, read for facts only (OpenRGB's driver for the a100 is GPL-2.0-only, and no line of it is here):
 *  a100         github.com/Fallstop/w-connect, docs/protocol.md lines 31 to 85 (MIT: the descriptor of a real one, the messages, 20 ms between two) and
 *               github.com/sgtaziz/lian-li-linux 896593b3, ene6k77/controller.rs lines 103 to 147 and 473 (MIT). Both give a fan one color; that its
 *               16 lights can differ is only said (protocol.md line 85), and shown by nobody.
 *  a103, a105   github.com/artemistomaras/lianli-unihub-rgb, unihub_rgb.py lines 23 to 143 (MIT, on a real a105)
 *  a104, a200   github.com/ronaldorcampos/louver, louver/devices.py lines 144 to 473 (GPL-2.0, on real ones: it waits 40 ms with the a200)
 *  OpenRGB a4d6ce27, Controllers/LianLiController: the order of colors. It sends an a105 shorter reports, which that throws away without a word
 *  (OpenRGB issue 5539), and the a200 output reports in place of feature reports; here the size comes from the device's own description.
 * a101 and a102 speak like these, but nobody has written down the size of their reports, so they are not here.
 * Nobody says how much current an output stands. Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { NUMBER = 0xE0, LONGEST = 353, SPARE = 8, STEADY = 1, INNER = 8, SUM = 460 };
enum kind { SL, SL_V2, AL_V2, STRIMER };
static const struct model {
    uint16_t vendor, product;
    uint8_t interface, outputs, fan, setup; /* lights of a fan, and the bytes of a set-up report or 0 if that is an output report */
    uint16_t most, colors;                  /* lights on an output, and the bytes of an output report */
    enum kind kind;
} MODELS[] = {
    {0x0CF2, 0xA100, 1, 4, 16, 11, 64, 353, SL},
    {0x0CF2, 0xA103, 1, 4, 16, 0, 96, 353, SL_V2},
    {0x0CF2, 0xA105, 1, 4, 16, 0, 96, 353, SL_V2},
    {0x0CF2, 0xA104, 1, 4, 20, 7, 120, 353, AL_V2},
    {0x0CF2, 0xA200, 1, 12, 27, 7, 27, 255, STRIMER},
};
struct setup { uint8_t bytes[SPARE]; }; /* a set-up report behind its number, and all behind it is 0 */
static const struct setup FREE[][2] = {[SL] = {{{0x10, 0x30}}, {{0x10, 0x34}}}, [AL_V2] = {{{0x10, 0x61}}}, [STRIMER] = {{{0x10, 0x40}}, {{0x2C}}}};
static const struct setup SHOW = {{0x60, 0, 1}}, ORDER = {{0x10, 0x63, 0, 1, 2, 3}}, NONE;

static const struct model *model_of(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (MODELS[i].vendor == f->vendor && MODELS[i].product == f->product)
            return MODELS + i;
    return NULL;
}

static int fits(const struct hl_facts *f)
{
    const struct model *m = model_of(f);
    return m && f->interface == m->interface && hl_declares(f, 0xFF72, 0xA1) && hl_declared(f, 0x90, NUMBER) == m->colors - 1u &&
           (!m->setup || hl_declared(f, 0xB0, NUMBER) == m->setup - 1u);
}

/* The i-th message before, or behind, all colors of a whole frame. */
static struct setup before(const struct model *m, int i) { return i < 2 ? FREE[m->kind][i] : NONE; }
static struct setup behind(const struct hl *h, const struct model *m, int i)
{
    if (m->kind == STRIMER && !i) {
        unsigned lit = 0;
        for (int output = 0; output < m->outputs; output++)
            lit |= (h->outputs[output] > 0) << output;
        return (struct setup){{0x2C, (uint8_t)(lit >> 8), (uint8_t)lit}};
    }
    return m->kind != SL && m->kind != AL_V2 ? NONE : !i ? SHOW : i == 1 && m->kind == AL_V2 ? ORDER : NONE;
}
static struct setup fans(const struct hl *h, const struct model *m, int output)
{
    int count = (h->outputs[output] + m->fan - 1) / m->fan;
    if (m->kind == STRIMER)
        return NONE;
    if (m->kind == AL_V2)
        return (struct setup){{0x10, 0x60, (uint8_t)(output + 1), (uint8_t)count}};
    return (struct setup){{0x10, m->kind == SL ? 0x32 : 0x60, (uint8_t)(output << 4 | count)}};
}
static struct setup steady(int port) { return (struct setup){{(uint8_t)(0x10 | port), STEADY}}; }

/* Lights of a port: those of an output, or of one ring of its fans. */
static int rings(const struct model *m) { return m->kind == AL_V2 ? 2 : 1; }
static int on_port(const struct model *m, int light, int ring) { return m->kind != AL_V2 || (light % m->fan < INNER) == !ring; }

static int same(const struct setup *known, const uint8_t *r, size_t size)
{
    if (!known->bytes[0])
        return 0;
    for (size_t i = 0; i < size - 1; i++)
        if (r[1 + i] != (i < SPARE ? known->bytes[i] : 0))
            return 0;
    return 1;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    const struct model *m = model_of(&h->facts);
    if (!m || !size || r[0] != NUMBER)
        return 0;
    int port = size > 1 ? r[1] & 0x0F : 0, output = port / rings(m), lights = 0;
    if (way == HL_OUTPUT && size == m->colors && r[1] >> 4 == 3) {
        if (output >= m->outputs || !h->outputs[output])
            return 0;
        for (int i = 0; i < h->outputs[output]; i++)
            lights += on_port(m, i, port % rings(m));
        for (size_t i = 2 + (size_t)lights * 3; i < size; i++)
            if (r[i])
                return 0;
        return 1;
    }
    if (way != (m->setup ? HL_FEATURE : HL_OUTPUT) || size != (m->setup ? m->setup : m->colors))
        return 0;
    struct setup known[4] = {before(m, 0), before(m, 1), behind(h, m, 0), behind(h, m, 1)};
    for (int i = 0; i < 4; i++)
        if (same(known + i, r, size))
            return 1;
    for (output = 0; output < m->outputs; output++) {
        if (!h->outputs[output])
            continue;
        known[0] = fans(h, m, output);
        known[1] = steady(output * rings(m));
        known[2] = steady(output * rings(m) + rings(m) - 1);
        if (same(known, r, size) || same(known + 1, r, size) || same(known + 2, r, size))
            return 1;
    }
    return 0;
}

static int start(struct hl *h)
{
    const struct model *m = model_of(&h->facts);
    return hl_told(h, m->outputs, m->most, HL_PLUG);
}

static int put(struct hl *h, const struct model *m, enum hl_way way, const uint8_t *out, size_t size)
{
    if (m->kind == STRIMER)
        hl_keep(&h->last_report, 40 * HL_MS);
    return hl_send(h, way, out, size);
}
static int tell(struct hl *h, const struct model *m, struct setup what)
{
    uint8_t out[LONGEST] = {NUMBER};
    if (!what.bytes[0])
        return 0;
    memcpy(out + 1, what.bytes, m->setup && m->setup <= SPARE ? m->setup - 1u : SPARE);
    return put(h, m, m->setup ? HL_FEATURE : HL_OUTPUT, out, m->setup ? m->setup : m->colors);
}

static int colors(struct hl *h, const struct model *m, int output, int ring, const uint8_t *rgb)
{
    uint8_t out[LONGEST] = {NUMBER, (uint8_t)(0x30 | (output * rings(m) + ring))}, *to = out + 2;
    for (int i = 0; i < h->outputs[output]; i++, rgb += 3) {
        int sum = rgb[0] + rgb[1] + rgb[2], most = sum > SUM ? SUM : sum;
        if (!on_port(m, i, ring))
            continue;
        for (int c = 0; c < 3; c++)
            *to++ = (uint8_t)(sum ? rgb[(3 - c) % 3] * most / sum : 0);
    }
    return put(h, m, HL_OUTPUT, out, m->colors);
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    const struct model *m = model_of(&h->facts);
    int error = 0;
    for (int i = 0; i < 2 && !old && !error; i++)
        error = tell(h, m, before(m, i));
    for (int output = 0, at = 0; output < m->outputs && !error; at += h->outputs[output++] * 3) {
        if (!h->outputs[output] || (old && !memcmp(rgb + at, old + at, (size_t)h->outputs[output] * 3)))
            continue;
        if (!old || m->kind == SL_V2)
            error = tell(h, m, fans(h, m, output));
        for (int ring = 0; ring < rings(m) && !error; ring++) {
            struct setup effect = steady(output * rings(m) + ring);
            error = m->kind == STRIMER ? tell(h, m, effect) : 0;
            if (!error)
                error = colors(h, m, output, ring, rgb + at);
            if (!error && m->kind != STRIMER)
                error = tell(h, m, effect);
        }
    }
    for (int i = 0; i < 2 && !error; i++)
        error = tell(h, m, behind(h, m, i));
    return error;
}

static int release(struct hl *h)
{
    (void)h;
    return 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 20 * HL_MS, .frame_gap = 250 * HL_MS, .again = 0,
};
