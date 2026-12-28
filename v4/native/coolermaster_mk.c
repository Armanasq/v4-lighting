/*
 * coolermaster_mk: the second generation of Cooler Master's keyboards: MK730 to MK850, CK530, CK550 / CK552 and SK620 to SK653. See hid_light.h for the rules that every driver keeps.
 *
 * Every report is an output report of 64 bytes without a number, so 0 is in front. The keyboard answers each one, with ff aa if it refuses it. What
 * is sent, and nothing else:
 *
 *     41 00                          the keyboard controls its lights. First, and at the end
 *     12 20                          which version? The answer has "V1.07.00" or the like in UTF-16 from byte 8 on
 *     41 05                          the computer controls the lights; the CK552 gets 41 80 behind it
 *     56 81 00 00 01 00 00 00 n ...  so many reports with colors follow; bb three or four times, as in the source.
 *                                    Not to SK630 and SK650
 *     56 83 i 00 colors              red, green and blue of each number, 60 bytes; in the first report 40, behind a head
 *     51 28 00 00 ff                 show them
 *
 * Adapted from OpenRGB a4d6ce27 (GPL-2.0-or-later), Controllers/CoolerMasterController/CMKeyboardController: CMKeyboardV2Controller.cpp and the numbers of
 * the keys in CMKeyboardDevices.cpp, by Tam D (too.manyhobbies), 30 Nov 2023.
 *
 * Not as there: it calls n "magic" and says 1 to the CK552. An owner of one found that the keyboard then refuses all but the first report and that with
 * 10 all its keys light up, so n is the number of the reports (OpenRGB issue 6204, 20 Dec 2026). Where it says 9 but sends 10, 9 are sent here, and the
 * tenth has no light. SK652 and SK653 are told 12 there and sent 10, and so here. A refused report is an error here and unnoticed there.
 *
 * Left out, though the source sends it first: 51 00 with 5 or 12, "SetActiveProfile", as another profile may have other keys (CK530, CK550 V2, MK730,
 * SK630, SK650); 12, 12 01, 12 22, 42 and 43, of which it says "No idea what it does" (SK622, SK652, SK653). So these ten may stay dark.
 *
 * Stored: the source marks its whole page as saving by itself but never sends 50 55, which saves. So this counts as stored.
 * Never tried by this project on a real one.
 */
#include "hid_light.h"

enum { SIZE = 65, HEAD = 20, EACH = 60, REPORTS = 10, KEYBOARD = 0, COMPUTER = 5, DIRECT = 0x80, NO = 255 };

/* The number of each light by its place, row after row. */
static const uint8_t CK552_KEYS[6 * 22] = { /* this one and the MK850 in the app's grid of 6 x 22, whose first column is for macro keys */
     NO,   0,  NO,  18,  24,  30,  36,  48,  54,  60,  66,  72,  78,  84,  90,  96, 102, 108,  NO,  NO,  NO,  NO,
     NO,   1,  13,  19,  25,  31,  37,  43,  49,  55,  61,  67,  73,  79,  91,  97, 103, 109, 115, 121, 127, 133,
     NO,   2,  14,  20,  26,  32,  38,  44,  50,  56,  62,  68,  74,  80,  92,  98, 104, 110, 116, 122, 128, 134,
     NO,   3,  15,  21,  27,  33,  39,  45,  51,  57,  63,  69,  75,  87,  93,  NO,  NO,  NO, 117, 123, 129,  NO,
     NO,   4,  10,  16,  22,  28,  34,  40,  46,  52,  58,  64,  70,  NO,  94,  NO, 106,  NO, 118, 124, 130, 136,
     NO,   5,  11,  17,  NO,  NO,  NO,  41,  NO,  NO,  NO,  65,  71,  77,  95, 101, 107, 113,  NO, 125, 131,  NO,
};
static const uint8_t MK850_KEYS[6 * 22] = { /* Num Lock is 254 in the source, which its reports do not reach, and an ISO keyboard's two keys are not in it */
     NO,   6,  NO,  27,  34,  41,  48,  62,  69,  76,  83,  90,  97, 104, 111, 118, 125, 132,  NO,  NO,  NO,  NO,
      0,   7,  21,  28,  35,  42,  49,  56,  63,  70,  77,  84,  91,  98, 112, 119, 126, 133,  NO, 147, 154, 161,
      1,   8,  22,  29,  36,  43,  50,  57,  64,  71,  78,  85,  92,  99, 113, 120, 127, 134, 141, 148, 155, 162,
      2,   9,  23,  30,  37,  44,  51,  58,  65,  72,  79,  86,  93,  NO, 114,  NO,  NO,  NO, 142, 149, 156,  NO,
      3,  10,  NO,  24,  31,  38,  45,  52,  59,  66,  73,  80,  87,  NO, 115,  NO, 129,  NO, 143, 150, 157, 164,
      4,  11,  18,  25,  NO,  NO,  NO,  53,  NO,  NO,  NO,  81,  88,  95, 116, 123, 130, 137,  NO, 144, 158,  NO,
};
static const uint8_t MK750_KEYS[7 * 23] = { /* with a light at each end of four rows, and those below the keys */
     NO,   7,  NO,  28,  35,  42,  49,  63,  70,  77,  84,  91,  98, 105, 112, 119, 136, 133, 140, 147, 154, 161,  NO,
      1,   8,  22,  29,  36,  43,  50,  57,  64,  71,  78,  85,  92,  99, 113, 120, 127, 134,   0, 148, 155, 162, 170,
      2,   9,  23,  30,  37,  44,  51,  58,  65,  72,  79,  86,  93, 100, 114, 121, 128, 135, 142, 149, 156, 163, 171,
      3,  10,  24,  31,  38,  45,  52,  59,  66,  73,  80,  87,  94, 108, 115,  NO,  NO,  NO, 143, 150, 157,  NO, 172,
      4,  11,  18,  25,  32,  39,  46,  53,  60,  67,  74,  81,  88,  NO, 116,  NO, 130,  NO, 144, 151, 158, 165, 173,
     NO,  12,  19,  26,  NO,  NO,  NO,  54,  NO,  NO,  NO,  82,  89,  96, 117, 124, 131, 138,  NO, 152, 159,  NO,  NO,
     NO,  NO,  27,  34,  41,  55,  62,  69,  76,  83,  90, 104, 111, 118, 125, 132, 146, 153, 160,  NO,  NO,  NO,  NO,
};
static const uint8_t SK620_KEYS[7 * 17] = { /* and SK622. With lights all around. 6 is left out in the source's own window */
      7,  14,  21,  28,  35,  42,  49,  56,  63,  70,  77,  84,  91,  98, 105,  NO,  NO,
      0,   8,  15,  22,  29,  36,  43,  50,  57,  64,  71,  78,  85,  92, 106,  NO, 112,
      1,   9,  23,  30,  37,  44,  51,  58,  65,  72,  79,  86,  93, 100,  NO,  NO, 113,
      2,  10,  24,  31,  38,  45,  52,  59,  66,  73,  80,  87,  94, 101, 108,  NO, 114,
      3,  11,  18,  25,  32,  39,  46,  53,  60,  67,  74,  81,  88,  95, 102, 109, 115,
      4,  12,  19,  26,  NO,  NO,  NO,  54,  NO,  NO,  NO,  82,  89,  96, 103, 110, 116,
      6,  20,  27,  34,  41,  48,  55,  62,  69,  76,  83,  90,  97, 104, 111, 118,  NO,
};
static const uint8_t CK530_KEYS[6 * 18] = {
     NO,   6,  NO,  21,  27,  34,  41,  55,  62,  69,  76,  83,  90,  97, 104, 111, 118, 125,
     NO,   7,  15,  22,  28,  35,  42,  49,  56,  63,  70,  77,  84,  91, 105, 112, 119, 126,
     NO,   8,  16,  23,  29,  36,  43,  50,  57,  64,  71,  78,  85,  92, 106, 113, 120, 127,
     NO,   9,  17,  24,  30,  37,  44,  51,  58,  65,  72,  79,  86,  93, 107,  NO,  NO,  NO,
     NO,  10,  18,  25,  31,  38,  45,  52,  59,  66,  73,  80,  87,  NO, 108,  NO, 122,  NO,
     NO,  11,  12,  19,  NO,  NO,  NO,  46,  NO,  NO,  NO,  74,  81,  88, 109, 116, 123, 130,
};
static const uint8_t CK530_V2_KEYS[6 * 18] = { /* the dot and the slash, 88 and 81, are the other way round than in the others, as in the source */
     NO,   7,  NO,  28,  35,  42,  49,  63,  70,  77,  84,  91,  98, 105, 112, 119, 126, 133,
     NO,   8,  22,  29,  36,  43,  50,  57,  64,  71,  78,  85,  92,  99, 113, 120, 127, 134,
     NO,   9,  23,  30,  37,  44,  51,  58,  65,  72,  79,  86,  93, 100, 114, 121, 128, 135,
     NO,  10,  24,  31,  38,  45,  52,  59,  66,  73,  80,  87,  94, 108, 115,  NO,  NO,  NO,
     NO,  11,  18,  25,  32,  39,  46,  53,  60,  67,  74,  88,  81,  NO, 116,  NO, 130,  NO,
     NO,  12,  19,  26,  NO,  NO,  NO,  54,  NO,  NO,  NO,  82,  89,  96, 117, 124, 131, 138,
};
static const uint8_t CK550_V2_KEYS[6 * 22] = { /* like the CK552, and the three lights of the locks behind Pause */
     NO,   0,  NO,  18,  24,  30,  36,  48,  54,  60,  66,  72,  78,  84,  90,  96, 102, 108, 120, 126, 132,  NO,
     NO,   1,  13,  19,  25,  31,  37,  43,  49,  55,  61,  67,  73,  79,  91,  97, 103, 109, 115, 121, 127, 133,
     NO,   2,  14,  20,  26,  32,  38,  44,  50,  56,  62,  68,  74,  80,  92,  98, 104, 110, 116, 122, 128, 134,
     NO,   3,  15,  21,  27,  33,  39,  45,  51,  57,  63,  69,  75,  87,  93,  NO,  NO,  NO, 117, 123, 129,  NO,
     NO,   4,  10,  16,  22,  28,  34,  40,  46,  52,  58,  64,  70,  NO,  94,  NO, 106,  NO, 118, 124, 130, 136,
     NO,   5,  11,  17,  NO,  NO,  NO,  41,  NO,  NO,  NO,  65,  71,  77,  95, 101, 107, 113,  NO, 125, 131,  NO,
};
static const uint8_t MK730_KEYS[7 * 19] = { /* with a light at each end of four rows, and those below the keys */
      7,  NO,  28,  35,  42,  49,  63,  70,  77,  84,  91,  98, 105, 112, 119, 126, 133,  NO,  NO,
      1,   8,  22,  29,  36,  43,  50,  57,  64,  71,  78,  85,  92,  99, 113, 120, 127, 134, 141,
      2,   9,  23,  30,  37,  44,  51,  58,  65,  72,  79,  86,  93, 100, 114, 121, 128, 135, 142,
      3,  10,  24,  31,  38,  45,  52,  59,  66,  73,  80,  87,  94, 108, 115,  NO,  NO,  NO, 143,
      4,  11,  18,  25,  32,  39,  46,  53,  60,  67,  74,  81,  88,  NO, 116,  NO, 130,  NO, 144,
     12,  19,  26,  NO,  NO,  NO,  54,  NO,  NO,  NO,  82,  89,  96, 117, 124, 131, 138,  NO,  NO,
     NO,  NO,  20,  27,  34,  41,  55,  62,  69,  NO,  76,  90, 104, 111, 118, 125,  NO,  NO,  NO,
};
static const uint8_t SK630_KEYS[6 * 18] = {
     NO,   9,  NO,  33,  41,  49,  57,  73,  81,  89,  97, 105, 113, 121, 129, 137, 145, 153,
     NO,  10,  26,  34,  42,  50,  58,  66,  74,  82,  90,  98, 106, 114, 130, 138, 146, 154,
     NO,  11,  27,  35,  43,  51,  59,  67,  75,  83,  91,  99, 107, 115, 131, 139, 147, 155,
     NO,  12,  28,  36,  44,  52,  60,  68,  76,  84,  92, 100, 108, 116, 132,  NO,  NO,  NO,
     NO,  13,  21,  29,  37,  45,  53,  61,  69,  77,  85,  93, 101,  NO, 133,  NO, 149,  NO,
     NO,  14,  22,  30,  NO,  NO,  NO,  62,  NO,  NO,  NO,  94, 102, 110, 134, 142, 150, 158,
};
static const uint8_t SK650_KEYS[6 * 22] = {
     NO,   0,  NO,  24,  32,  40,  48,  64,  72,  80,  88,  96, 104, 112, 120, 128, 136, 144,  NO,  NO,  NO,  NO,
     NO,   1,  17,  25,  33,  41,  49,  57,  65,  73,  81,  89,  97, 105, 121, 129, 137, 145, 153, 161, 169, 177,
     NO,   2,  18,  26,  34,  42,  50,  58,  66,  74,  82,  90,  98, 106, 122, 130, 138, 146, 154, 162, 170, 178,
     NO,   3,  19,  27,  35,  43,  51,  59,  67,  75,  83,  91,  99, 107, 123,  NO,  NO,  NO, 155, 163, 171,  NO,
     NO,   4,  20,  28,  36,  44,  52,  60,  68,  76,  84,  92, 100,  NO, 124,  NO, 140,  NO, 156, 164, 172, 180,
     NO,   5,  13,  21,  NO,  NO,  NO,  53,  NO,  NO,  NO,  85,  93, 101, 125, 133, 141, 149,  NO, 165, 173,  NO,
};
static const uint8_t SK652_KEYS[6 * 22] = { /* and SK653, for which the source has another table that it does not use. 9 more than the SK650 */
     NO,   9,  NO,  33,  41,  49,  57,  73,  81,  89,  97, 105, 113, 121, 129, 137, 145, 153,  NO,  NO,  NO,  NO,
     NO,  10,  26,  34,  42,  50,  58,  66,  74,  82,  90,  98, 106, 114, 130, 138, 146, 154, 162, 170, 178, 186,
     NO,  11,  27,  35,  43,  51,  59,  67,  75,  83,  91,  99, 107, 115, 131, 139, 147, 155, 163, 171, 179, 187,
     NO,  12,  28,  36,  44,  52,  60,  68,  76,  84,  92, 100, 108, 116, 132,  NO,  NO,  NO, 164, 172, 180,  NO,
     NO,  13,  21,  29,  37,  45,  53,  61,  69,  77,  85,  93, 101,  NO, 133,  NO, 149,  NO, 165, 173, 181, 189,
     NO,  14,  22,  30,  NO,  NO,  NO,  62,  NO,  NO,  NO,  94, 102, 110, 134, 142, 150, 158,  NO, 174, 182,  NO,
};

struct model {
    uint16_t product;
    uint8_t rows, columns, said, reports, marks, direct; /* n; how many reports with colors; how often bb; whether it gets 41 80 */
    const uint8_t *keys;
};
static const struct model MODELS[] = {
    {0x007F, 6, 22, 10, 10, 4, 1, CK552_KEYS}, {0x0069, 6, 22, 10, 10, 3, 0, MK850_KEYS}, {0x0067, 7, 23, 10, 10, 3, 0, MK750_KEYS},
    {0x0157, 7, 17, 9, 9, 4, 0, SK620_KEYS}, {0x0159, 7, 17, 9, 9, 4, 0, SK620_KEYS}, {0x0149, 7, 17, 9, 9, 4, 0, SK620_KEYS},
    {0x014B, 7, 17, 9, 9, 4, 0, SK620_KEYS}, {0x009F, 6, 18, 10, 10, 4, 0, CK530_KEYS}, {0x0147, 6, 18, 10, 10, 4, 0, CK530_V2_KEYS},
    {0x0145, 6, 22, 9, 9, 4, 0, CK550_V2_KEYS}, {0x008F, 7, 19, 10, 10, 4, 0, MK730_KEYS}, {0x015D, 6, 22, 12, 10, 4, 0, SK652_KEYS},
    {0x01AB, 6, 22, 12, 10, 4, 0, SK652_KEYS}, {0x0089, 6, 18, 0, 10, 0, 0, SK630_KEYS}, {0x008D, 6, 22, 0, 10, 0, 0, SK650_KEYS},
};
/* Before the colors of the first report. c1: 193 numbers. The rest is not explained. */
static const uint8_t FIRST[HEAD] = {1, 0, 0, 0, 0x80, 1, 0, 0xC1, 0, 0, 0, 0, 0xFF, 0xFF, 0xFF, 0xFF};

static const struct model *model_of(const struct hl_facts *f)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (MODELS[i].product == f->product)
            return MODELS + i;
    return NULL;
}

static int fits(const struct hl_facts *f)
{
    return f->vendor == 0x2516 && model_of(f) && f->interface == 1 && hl_declares(f, 0xFF00, 1) && hl_declared(f, 0x90, 0) == SIZE - 1 &&
           hl_declared(f, 0x80, 0) == SIZE - 1;
}

static void announce(const struct model *m, uint8_t out[SIZE])
{
    memcpy(out, (uint8_t[SIZE]){0, 0x56, 0x81, 0, 0, 1, 0, 0, 0, m->said, 0, 0, 0, 0xBB, 0xBB, 0xBB, m->marks == 4 ? 0xBB : 0}, SIZE);
}

static int allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    const struct model *m = model_of(&h->facts);
    uint8_t is[SIZE] = {0};
    if (way != HL_OUTPUT || size != SIZE || r[0])
        return 0;
    switch (r[1] << 8 | r[2]) {
    case 0x4100 | KEYBOARD: case 0x4100 | COMPUTER: case 0x1220:
        memcpy(is + 1, r + 1, 2);
        break;
    case 0x4100 | DIRECT:
        if (!m->direct)
            return 0;
        memcpy(is + 1, r + 1, 2);
        break;
    case 0x5681:
        if (!m->said)
            return 0;
        announce(m, is);
        break;
    case 0x5128:
        memcpy(is + 1, (uint8_t[]){0x51, 0x28, 0, 0, 0xFF}, 5);
        break;
    case 0x5683:
        if (r[3] >= m->reports || r[4] || (!r[3] && memcmp(r + 5, FIRST, HEAD)))
            return 0;
        for (int at = r[3] ? 0 : HEAD; at < EACH; at++) /* a color only where a light is */
            if (r[5 + at] && !memchr(m->keys, (r[3] * EACH + at - HEAD) / 3, (size_t)m->rows * m->columns))
                return 0;
        return 1;
    default:
        return 0;
    }
    return !memcmp(r, is, SIZE);
}

/* Send a report and read what the keyboard says to it. */
static int say(struct hl *h, const uint8_t out[SIZE], uint8_t in[SIZE])
{
    uint8_t heard[SIZE];
    in = in ? in : heard;
    hl_drop(h);
    int error = hl_send(h, HL_OUTPUT, out, SIZE), got = error ? error : hl_answer(h, out, 0, in, SIZE);
    return got < 0 ? got : got < 2 || (in[0] == 0xFF && in[1] == 0xAA) ? -EPROTO : got;
}

static int control(struct hl *h, uint8_t who) { return say(h, (uint8_t[SIZE]){0, 0x41, who}, NULL); }

static int start(struct hl *h)
{
    const struct model *m = model_of(&h->facts);
    uint8_t in[SIZE] = {0};
    h->lights = m->rows * m->columns;
    int got = control(h, KEYBOARD);
    if (got < 0 || (got = say(h, (uint8_t[SIZE]){0, 0x12, 0x20}, in)) < 0)
        return got;
    return got >= 12 && in[8] == 'V' && !in[9] && in[10] >= '0' && in[10] <= '9' && !in[11] ? 0 : -EPROTONOSUPPORT;
}

static int frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    const struct model *m = model_of(&h->facts);
    uint8_t out[SIZE], all[REPORTS * EACH] = {0};
    (void)old; /* a picture is always sent as a whole */
    memcpy(all, FIRST, HEAD);
    for (int i = 0; i < h->lights; i++)
        if (m->keys[i] != NO)
            memcpy(all + HEAD + m->keys[i] * 3, rgb + i * 3, 3);
    announce(m, out);
    int error = control(h, COMPUTER);
    if (error >= 0 && m->direct)
        error = control(h, DIRECT);
    if (error >= 0 && m->said)
        error = say(h, out, NULL);
    for (int i = 0; i < m->reports && error >= 0; i++) {
        memcpy(out, (uint8_t[]){0, 0x56, 0x83, (uint8_t)i, 0}, 5);
        memcpy(out + 5, all + i * EACH, EACH);
        error = say(h, out, NULL);
    }
    if (error >= 0)
        error = say(h, (uint8_t[SIZE]){0, 0x51, 0x28, 0, 0, 0xFF}, NULL);
    return error < 0 ? error : 0;
}

static int release(struct hl *h)
{
    int error = control(h, KEYBOARD);
    return error < 0 ? error : 0;
}

static const struct hl_family FAMILY = {
    .fits = fits, .allowed = allowed, .start = start, .frame = frame, .release = release,
    .report_gap = 1 * HL_MS, .frame_gap = 500 * HL_MS, .again = 0, /* no source says how fast it may go */
};
