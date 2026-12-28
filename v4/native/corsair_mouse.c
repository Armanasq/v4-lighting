/*
 * corsair_mouse: the lights of fourteen wired Corsair mice of the older protocol (USB 1b1c): M65, Scimitar, Sabre, Glaive, Harpoon, Ironclaw and
 * Nightsword. See hid_light.h for the rules that every driver keeps.
 *
 * Interface 1, and only if it declares the page FFC2 and no keys. What is sent, output reports of 65 bytes, and nothing else:
 *
 *     00, 07 04 02                     the program controls it. The buttons for pointer speed, sniper and profiles then only report
 *     00, 07 40 count 00, (button, C0) what each button does: C0 is what it does by itself, and it also reports it. All buttons, or none
 *     00, 07 22 count 01, (zone, RGB)  the colors. Zones: 1 front, 2 logo, 3 beside the speed button, 4 wheel, 5 thumb, 6 side or back
 *     00, 07 04 01                     the mouse has everything back. Replugging does the same
 *
 * The list of buttons is there because without it the twelve thumb buttons of a Scimitar were dead until it was replugged (OpenRGB issue 580). A
 * mouse whose buttons no source lists gets none; of those owners only report the speed buttons as resting (issue 5262). Clicks, wheel,
 * back and forward go on in both cases. Never 07 13: pointer speed and what else the sensor does, some of it stored.
 *
 * From OpenLinkHub 4bf0a064, src/devices (m65prorgb, m65rgbelite, scimitarrgb, scimitarprorgb, scimitarrgbelite, glaivergb, glaivergbpro,
 * harpoonrgbpro, ironclaw, nightswordrgb: setSoftwareMode, setupKeyAssignment, setDeviceColor), by Nikola Jurkovic, GPL-3.0 or later: the messages,
 * their order, the buttons and zones of these ten. Code written new.
 * Only facts from ckb-next e22eaf2f, src/daemon/led_mouse.c and device_mouse.c, src/gui/keymap.cpp (the ckb-next developers, GPL-2.0): the same
 * color message, the zones of the M65, Harpoon and both Sabres. And from OpenRGB a4d6ce27, CorsairPeripheralControllerDetect.cpp and
 * CorsairPeripheralController.cpp line 690 (Adam Honse, GPL-2.0-or-later): interface, page, and that all of them need 07 04 02.
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { REPORT = 65 };

struct mouse { uint16_t product; const char *zones, *buttons; }; /* the numbers of both as bytes */
#define TWENTY "\1\2\3\6\7\11\12\13\14\15\16\17\20\21\22\23\24" /* without 4, 5 and 8 */
static const struct mouse MICE[] = {
    {0x1B12, "\1\2\3", ""},                              /* M65 */
    {0x1B2E, "\1\2\3", "\1\2\3\4\5\6\7\10"},             /* M65 PRO */
    {0x1B5A, "\2\3\4", "\1\2\3\4\5\6\7\10"},             /* M65 RGB Elite */
    {0x1B1E, "\1\2\3\4\5", TWENTY},                      /* Scimitar */
    {0x1B3E, "\1\2\3\4\5", TWENTY},                      /* Scimitar PRO */
    {0x1B8B, "\1\2\3\4\5", TWENTY},                      /* Scimitar Elite */
    {0x1B2F, "\1\2\3\4", ""},                            /* Sabre */
    {0x1B32, "\1\2\3\4", ""},                            /* Sabre Optical */
    {0x1B34, "\1\2\6", "\1\2\3\4\5\6"},                  /* Glaive */
    {0x1B74, "\1\2\6", "\1\2\3\4\5\6\7"},                /* Glaive PRO */
    {0x1B3C, "\3", ""},                                  /* Harpoon */
    {0x1B75, "\3", "\1\2\3\4\5\6"},                      /* Harpoon PRO */
    {0x1B5D, "\2\4", "\1\2\3\4\5\6\31"},                 /* Ironclaw */
    {0x1B5C, "\1\2\4\6", "\1\2\3\4\5\6\7\10\31\32"},     /* Nightsword */
};

static const struct mouse *mouse(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof MICE / sizeof *MICE; i++)
        if (f->vendor == 0x1B1C && f->product == MICE[i].product)
            return MICE + i;
    return NULL;
}

static int fits(const struct hl_facts *f) { return mouse(f) && f->interface == 1 && hl_declares(f, 0xFFC2, HL_ANY); }

/* A report with a number and one or more bytes for each of `of`: the buttons, or the zones, whose colors are left 0. */
static size_t build(uint8_t out[REPORT], uint8_t what, uint8_t how, const char *of, int each)
{
    size_t count = strlen(of);
    memset(out, 0, REPORT);
    out[1] = 0x07;
    out[2] = what;
    out[3] = (uint8_t)count;
    out[4] = how;
    for (size_t i = 0; i < count; i++) {
        out[5 + i * (size_t)each] = (uint8_t)of[i];
        if (what == 0x40)
            out[6 + i * 2] = 0xC0;
    }
    return count;
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    const struct mouse *m = mouse(&h->facts);
    if (way != HL_OUTPUT || size != REPORT)
        return 0;
    uint8_t known[REPORT] = {0, 0x07, 0x04, r[3] == 2 ? 2 : 1};
    if (r[2] == 0x40 && *m->buttons)
        build(known, 0x40, 0, m->buttons, 2);
    if (r[2] == 0x22)
        for (size_t i = 0, count = build(known, 0x22, 1, m->zones, 4); i < count; i++)
            memcpy(known + 6 + i * 4, r + 6 + i * 4, 3);
    return !memcmp(r, known, REPORT);
}

static int start(struct hl *h)
{
    h->lights = (int)strlen(mouse(&h->facts)->zones);
    return 0;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    const struct mouse *m = mouse(&h->facts);
    uint8_t out[REPORT] = {0, 0x07, 0x04, 2};
    int error = old ? 0 : hl_send(h, HL_OUTPUT, out, sizeof out);
    if (!old && !error && *m->buttons) {
        build(out, 0x40, 0, m->buttons, 2);
        error = hl_send(h, HL_OUTPUT, out, sizeof out);
    }
    for (size_t i = 0, count = build(out, 0x22, 1, m->zones, 4); i < count; i++)
        memcpy(out + 6 + i * 4, rgb + i * 3, 3);
    return error ? error : hl_send(h, HL_OUTPUT, out, sizeof out);
}

static int release(struct hl *h) { return hl_send(h, HL_OUTPUT, (const uint8_t[REPORT]){0, 0x07, 0x04, 1}, REPORT); }

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 10 * HL_MS, .frame_gap = 40 * HL_MS, /* ckb-next waits up to 10 ms with mice, and says it is a guess */
};
