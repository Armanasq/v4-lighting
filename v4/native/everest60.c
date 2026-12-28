/*
 * everest60: the Mountain Everest 60 keyboard, its light bar and the number pad that can be put beside it. See hid_light.h for the rules that every
 * driver keeps.
 *
 * Feature reports of 64 bytes without a number. Each begins with a command and 46 23 ea, and one is read after each. What is sent, and nothing else:
 *
 *     16 .. 01 00 00 00 07       choose the picture that the computer sends
 *     34 .. 64 c0                a picture follows, with full brightness
 *     35 .. 0e 00 00 00 colors   14 lights: number, red, green, blue. The last report has 0a, 7 lights, and ff behind them
 *     36 ..                      it is complete
 *     08 ..                      the source sends this every 500 ms "so that leds get updated"
 *
 * Never sent: 1a, which stores, 17, an effect, and 03. The source sends 03 whenever it opens the keyboard and calls it reset, but not what it resets.
 * For an owner the colors changed only after it (OpenRGB issue 5469), so the keyboard may ignore this driver.
 *
 * Facts only, from OpenRGB a4d6ce27, Controllers/MountainKeyboardController: Mountain60KeyboardController.cpp, RGBController_Mountain60Keyboard.cpp and
 * their headers (O'D.Sæzl, Jan 2025). They are GPL-2.0-only, so no code was taken from them, only what the keyboard understands.
 *
 * How it gets its own effect back is in no source, so a soft white stays. Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 65, HEAD = 9, EACH = 14, ROWS = 7, COLUMNS = 23, COUNT = 147, REPORTS = (COUNT + EACH - 1) / EACH, BRIGHTEST = 100, NO = 255 };

/* The number of each light by its place, row after row, on a keyboard with US keys. */
static const uint8_t KEYS[ROWS * COLUMNS] = {
     169,  126,  127,  128,  129,  130,  131,  132,  133,  134,  135,  136,  137,  138,  139,  140,  141,  191,  170,  171,  172,  173,  174,
     168,    0,   22,   23,   24,   25,   26,   27,   28,   29,   30,   31,   32,   33,   34,   NO,  142,  190,   38,   39,   40,   41,  175,
     167,   42,   43,   44,   45,   46,   47,   48,   49,   50,   51,   52,   53,   54,   55,   NO,  143,  189,   59,   60,   61,   62,  176,
     166,   63,   64,   65,   66,   67,   68,   69,   70,   71,   72,   73,   74,   NO,   76,   NO,  144,  188,   80,   81,   82,   NO,  177,
     165,   84,   NO,   85,   86,   87,   88,   89,   90,   91,   92,   93,   94,   97,   99,   56,  145,  187,  101,  102,  103,   NO,  178,
     164,  105,  106,  107,   NO,   NO,   NO,  110,   NO,   NO,   NO,  113,  115,  119,  120,  121,  146,  186,  122,   NO,  124,  125,  179,
     163,  162,  161,  160,  159,  158,  157,  156,  155,  154,  153,  152,  151,  150,  149,  148,  147,  185,  184,  183,  182,  181,  180,
};

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x3282 && (f->product == 5 || f->product == 6) && f->interface == 2 && hl_declares(f, 0xFFFF, 1) && hl_declared(f, 0xB0, 0) == SIZE - 1;
}

/* Report `number` of a picture in rgb, or dark without one. */
static void fill(uint8_t out[SIZE], int number, const uint8_t *rgb)
{
    int light = 0, last = number == REPORTS - 1;
    memset(out, 0xFF, SIZE);
    memcpy(out, (uint8_t[]){0, 0x35, 0x46, 0x23, 0xEA, last ? 0x0A : 0x0E, 0, 0, 0}, HEAD);
    out += HEAD;
    for (int place = 0; place < ROWS * COLUMNS; place++)
        if (KEYS[place] != NO && light++ / EACH == number) {
            *out++ = KEYS[place];
            for (int color = 0; color < 3; color++)
                *out++ = rgb ? rgb[place * 3 + color] : 0;
        }
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    uint8_t is[SIZE] = {0};
    (void)h;
    if (size != SIZE || r[0])
        return 0;
    if (way == HL_ASK)
        return !memcmp(r, is, SIZE);
    if (way != HL_FEATURE)
        return 0;
    if (r[1] == 0x35) {
        for (int number = 0; number < REPORTS; number++) {
            fill(is, number, NULL);
            for (int at = HEAD; at < SIZE; at++) /* colors are free: three of four bytes, where a light is */
                if ((at - HEAD) % 4 && (at - HEAD) / 4 < (number < REPORTS - 1 ? EACH : COUNT % EACH))
                    is[at] = r[at];
            if (!memcmp(r, is, SIZE))
                return 1;
        }
        return 0;
    }
    memcpy(is, r[1] == 0x16 ? (uint8_t[HEAD + 1]){0, 0x16, 0x46, 0x23, 0xEA, 1, 0, 0, 0, 7} : r[1] == 0x34 ? (uint8_t[HEAD + 1]){0, 0x34, 0x46, 0x23, 0xEA, BRIGHTEST, 0xC0} :
           (uint8_t[HEAD + 1]){0, r[1] == 8 ? 8 : 0x36, 0x46, 0x23, 0xEA}, HEAD + 1);
    return !memcmp(r, is, SIZE);
}

/* Send a report, and read one as the source does. What it says is in no source. */
static int say(struct hl *h, const uint8_t out[SIZE])
{
    uint8_t in[SIZE] = {0};
    int error = hl_send(h, HL_FEATURE, out, SIZE), got = error ? error : hl_ask(h, in, SIZE);
    return got < 0 ? got : 0;
}

static int start(struct hl *h)
{
    h->lights = ROWS * COLUMNS;
    return say(h, (uint8_t[SIZE]){0, 0x16, 0x46, 0x23, 0xEA, 1, 0, 0, 0, 7});
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    uint8_t out[SIZE];
    int error = say(h, (uint8_t[SIZE]){0, 0x34, 0x46, 0x23, 0xEA, BRIGHTEST, 0xC0});
    (void)old; /* a picture is always sent as a whole */
    for (int number = 0; number < REPORTS && !error; number++) {
        fill(out, number, rgb);
        error = say(h, out);
    }
    if (!error)
        error = say(h, (uint8_t[SIZE]){0, 0x36, 0x46, 0x23, 0xEA});
    return error ? error : say(h, (uint8_t[SIZE]){0, 8, 0x46, 0x23, 0xEA});
}

static int release(struct hl *h)
{
    uint8_t soft[ROWS * COLUMNS * 3];
    memset(soft, 32, sizeof soft);
    return frame(h, soft, NULL);
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 2 * HL_MS, .frame_gap = 200 * HL_MS, .again = 500 * HL_MS, /* the first two are in no source */
};
