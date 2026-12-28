/* hid_table: for families whose device takes the same few reports for every frame. Such a driver is a table of reports: all their
 * fixed bytes, and where the colors go. This file fills them in, sends those that changed, and lets nothing else out.
 * The driver defines TABLES and FAMILY. The rules of hid_light.h hold here too.
 */
#ifndef HID_TABLE_H
#define HID_TABLE_H
struct table;
#include <time.h>
struct hl_state {
    const struct table *table;
    int asleep;           /* it did not answer the last report, */
    struct timespec when; /* sent then */
};
#define HL_STATE
#include "hid_light.h"

#define QUIET (30000 * HL_MS) /* no color for a sleeping device in this time. As long as hid.py waits for one that failed */
enum { DARK = 0xFF }; /* a place of the device that shows no light of the frame */

struct message {
    enum hl_way way;
    uint16_t size;        /* with the report number in front */
    const uint8_t *bytes; /* all of them, colors 0 */
    /* Where color 0, 1 or 2 (red, green, blue) of a light goes in this report. 0: it is not in there. NULL: no colors at all */
    uint16_t (*spot)(const struct message *m, int light, int color);
    uint16_t at, step, first, count; /* for spot(): of the first light in this report to the next one, and which lights */
    uint8_t twice;        /* the colors stand there again, so many bytes further on */
    uint8_t rest;         /* ms that nothing comes behind it, if that is more than the family's report_gap */
    void (*seal)(uint8_t *report, uint16_t size); /* puts in a checksum once the colors are there */
    uint8_t sum, inverse; /* where the sum of all bytes after the report number up to there goes. 0: none. inverse: 0xFF minus the sum */
};
#define PLAIN(way_, size_, bytes_) {.way = way_, .size = size_, .bytes = bytes_}

struct table {
    const uint32_t *products; /* vendor << 16 | product, up to a 0 */
    uint8_t interface;
    uint16_t page;            /* of the collection that must be there. 0: the source asks for none, see hello and room() */
    uint32_t usage;           /* or HL_ANY */
    uint16_t lights;          /* of the device */
    const uint8_t *cells;     /* which light of the frame each of them shows, or NULL: the same one */
    uint16_t shown;           /* lights of the frame, if there are cells */
    uint8_t count, before;    /* messages; the first `before` go out before a whole frame only */
    const struct message *messages, *back; /* back: to the device's own effect. NULL: the source has none, a soft white stays */
    uint8_t backs;            /* how many reports `back` is. 0 means one */
    uint8_t whole, fades;     /* any change sends everything, or with 2 everything but the `before` ones; the device goes back by itself when nothing comes any more */
    uint8_t answers;          /* each report gets an answer, which must be read. Without one the device sleeps */
    uint8_t once;             /* never repeated: it has a battery, or may store each color, or no source repeats */
    uint8_t slower;           /* ms between two frames at least, if more than the family leaves */
    uint8_t unsure;           /* a device may refuse the `before` ones and still show the colors */
    uint8_t sized;            /* taken only if its descriptor has each of these reports in just this size */
    const struct message *question; /* for the family's own start() */
    uint8_t pause;            /* ms after each report, if this device needs more than FAMILY.report_gap */
    /* Asked before anything else. It changes nothing, and every source that has it reads an answer. A device that says nothing is another one with
     * the same number, as a boot loader can be, and gets nothing more */
    const struct message *hello;
};

static inline uint16_t in_a_row(const struct message *m, int light, int color)
{
    return light >= m->first && light < m->first + m->count ? (uint16_t)(m->at + (light - m->first) * m->step + color) : 0;
}

static void fill(const struct table *t, const struct message *m, const uint8_t *rgb, uint8_t *report)
{
    memcpy(report, m->bytes, m->size);
    for (int light = 0; m->spot && light < t->lights; light++)
        for (int color = 0; color < 3; color++) {
            uint16_t at = m->spot(m, light, color);
            int from = t->cells ? t->cells[light] : light;
            if (at && !(t->cells && from == DARK))
                report[at] = report[at + m->twice] = rgb[from * 3 + color];
        }
    if (m->seal)
        m->seal(report, m->size);
    if (m->sum) {
        uint8_t sum = 0;
        for (int i = 1; i < m->sum; i++)
            sum += report[i];
        report[m->sum] = m->inverse ? 0xFF - sum : sum;
    }
}

/* Is it this message for some frame? The colors are taken out, filled in again, and all bytes compared. */
static int same(const struct table *t, const struct message *m, enum hl_way way, const uint8_t *r, size_t size)
{
    uint8_t rgb[256 * 3] = {0}, again[HL_REPORT];
    if (!m || way != m->way || size != m->size)
        return 0;
    for (int light = 0; m->spot && light < t->lights; light++)
        for (int color = 0; color < 3; color++) {
            uint16_t at = m->spot(m, light, color);
            if (at)
                rgb[(t->cells ? t->cells[light] : light) * 3 + color] = r[at];
        }
    fill(t, m, rgb, again);
    return !memcmp(again, r, size);
}

static const struct tables { const struct table *rows; int count; } TABLES;

static int lists(const struct table *t, const struct hl_facts *f)
{
    for (const uint32_t *p = t->products; *p; p++)
        if (*p == ((uint32_t)f->vendor << 16 | f->product))
            return 1;
    return 0;
}

/* Does the descriptor have this report, as long as the source sends it? A device without report numbers has only 0, which is then not
 * the first of the bytes that it gets, or is put in front of them. */
static int sized(const struct hl_facts *f, const struct message *m)
{
    const uint8_t kind = m->way == HL_OUTPUT ? 0x90 : 0xB0;
    size_t bytes = hl_declared(f, kind, m->bytes[0]);
    return bytes ? bytes == m->size - 1u : m->bytes[0] && hl_declared(f, kind, 0) == m->size;
}

static int all_sized(const struct table *t, const struct hl_facts *f)
{
    for (int m = 0; t->sized && m < t->count; m++)
        if (!sized(f, &t->messages[m]))
            return 0;
    for (int m = 0; t->sized && t->back && (!m || m < t->backs); m++)
        if (!sized(f, &t->back[m]))
            return 0;
    return !t->sized || !t->question || sized(f, t->question);
}

/* Where no source tells a page and none has a question: does the descriptor have room for each report? */
static int room(const struct table *t, const struct hl_facts *f)
{
    for (int i = 0; i < t->count; i++)
        if (hl_declared(f, t->messages[i].way == HL_OUTPUT ? 0x90 : 0xB0, t->messages[i].bytes[0]) + 1 < t->messages[i].size)
            return 0;
    return 1;
}

static const struct table *table_for(const struct hl_facts *f)
{
    for (int i = 0; i < TABLES.count; i++)
        if (lists(&TABLES.rows[i], f) && TABLES.rows[i].interface == f->interface &&
            (TABLES.rows[i].page ? hl_declares(f, TABLES.rows[i].page, TABLES.rows[i].usage) : TABLES.rows[i].hello || room(&TABLES.rows[i], f)) && all_sized(&TABLES.rows[i], f))
            return &TABLES.rows[i];
    return NULL;
}

static int table_fits(const struct hl_facts *f) { return table_for(f) != NULL; }

/* Only what stands in a table of this very product. */
static int table_allowed(const struct hl *h, enum hl_way way, const uint8_t *r, size_t size)
{
    for (int i = 0; i < TABLES.count; i++) {
        const struct table *t = &TABLES.rows[i];
        if (!lists(t, &h->facts))
            continue;
        if (same(t, t->question, way, r, size) || same(t, t->hello, way, r, size))
            return 1;
        for (int m = 0; t->back && (!m || m < t->backs); m++)
            if (same(t, &t->back[m], way, r, size))
                return 1;
        for (int m = 0; m < t->count; m++)
            if (same(t, &t->messages[m], way, r, size))
                return 1;
    }
    return 0;
}

static int table_start(struct hl *h)
{
    h->own.table = table_for(&h->facts);
    h->steady = h->own.table->once;
    h->slower = h->own.table->slower * HL_MS;
    h->lights = h->own.table->cells ? h->own.table->shown : h->own.table->lights;
    const struct message *hello = h->own.table->hello;
    if (!hello)
        return 0;
    uint8_t answer[64];
    hl_drop(h);
    hl_keep(&h->last_report, h->own.table->pause * HL_MS);
    int error = hl_send(h, hello->way, hello->bytes, hello->size), got = error ? error : hl_answer(h, answer, 0, answer, sizeof answer);
    return got < 0 ? got : 0;
}

static int table_send(struct hl *h, const struct message *m, const uint8_t *report)
{
    uint8_t answer[64];
    if (h->own.table->answers)
        hl_drop(h);
    hl_keep(&h->last_report, h->own.table->pause * HL_MS);
    int error = hl_send(h, m->way, report, m->size);
    hl_keep(&h->last_report, m->rest * HL_MS);
    if (!error && h->own.table->answers) {
        int got = hl_answer(h, answer, 0, answer, sizeof answer);
        h->own.asleep = got == -ETIMEDOUT;
        h->own.when = h->last_report;
        error = got < 0 && !h->own.asleep ? got : 0;
    }
    return error;
}

static int table_frame(struct hl *h, const uint8_t *rgb, const uint8_t *old)
{
    const struct table *t = h->own.table;
    uint8_t report[HL_REPORT], before[HL_REPORT];
    int error = 0, changed = 0;
    if (h->own.asleep && hl_since(&h->own.when) < QUIET)
        return 0; /* ponytail: a picture that stands still from here on is not shown when it wakes, only the next change */
    if (t->whole == 1 || h->own.asleep)
        old = NULL;
    h->own.asleep = 0;
    for (int i = 0; i < t->count && !error && !h->own.asleep; i++) {
        const struct message *m = &t->messages[i];
        fill(t, m, rgb, report);
        if (m->spot && old && !t->whole) {
            fill(t, m, old, before);
            if (!memcmp(report, before, m->size))
                continue;
        }
        if (!m->spot && (i < t->before ? old != NULL : !changed))
            continue;
        error = table_send(h, m, report);
        if (error == -EPIPE && t->unsure && i < t->before)
            error = 0;
        changed |= m->spot != NULL;
    }
    return error;
}

static int table_release(struct hl *h)
{
    const struct table *t = h->own.table;
    static const uint8_t SOFT[HL_LIGHTS * 3] = {[0 ... HL_LIGHTS * 3 - 1] = 32};
    if (t->fades || !t->back)
        return t->fades ? 0 : table_frame(h, SOFT, NULL);
    uint8_t report[HL_REPORT];
    int error = 0;
    for (int m = 0; !error && (!m || m < t->backs); m++) {
        fill(t, &t->back[m], SOFT, report);
        error = table_send(h, &t->back[m], report);
    }
    return error;
}
#endif
