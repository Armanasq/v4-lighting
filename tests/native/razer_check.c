/*
 * Attacks v4/native/v4hid.c (included below) with every model that gets only colors, and every one with no lights and only settings (0 rows). razer_check.sh runs it, and
 * tests/razer_check.py makes its input: all reports that OpenRazer's own code sends to each model, and for each of its settings
 * one that reads it and one that writes a value.
 * It opens no device: open, close, ioctl and the clock calls of the driver are replaced, and time is simulated.
 *
 * Pass criteria, written before the first run. The known answer is legal(): a report is legal for a model if, without its colors
 * and checksum, it is one of those that OpenRazer sends to it. That list knows nothing of the driver. Any miss ends the run.
 * A write of a setting (GEAR in the driver) is legal if it is OpenRazer's own but for its values, and those are ones that possible() here lists.
 *  G1  allowed() passes every report of OpenRazer for its own model, and for each other model exactly what is legal there
 *  G2  for each report, with any one byte changed to any value: it passes exactly what is legal
 *  G3  for each report, with any class and command: it passes exactly what is legal. All 65536, on every model; for a report about a
 *      setting the classes up to 0F, which hold all of both kinds
 *  G4  1000000 reports with 2 to 6 random bytes: the same
 *  D1  random calls of every function of the driver on devices of all models, with failed, short, busy, odd and
 *      missing answers: each report that leaves is legal for that model, goes to the interface that OpenRazer uses, comes after a
 *      good version answer (or is that query), and the pause that OpenRazer leaves after a report has passed since the last one
 *      A model with 0 rows gets the version and its settings, and nothing about light: its one "light" report is the version.
 *  D2  a frame that reports success was sent with the right colors for every row, and shown after it
 *  D4  a setting that was changed without an error is what was asked for, in the memory of the simulated device. One that was refused, or
 *      that the device had already, was not written. No call writes twice, but the one model whose polling rate OpenRazer sends in two
 *      ways. Only v4_set_gear writes any, so nothing is put back at the end
 *  D3  no more than 60 ioctls and no more than 1.2 s in one call; no file stays open; settings and effects are refused without a
 *      report
 *  And no finding of the address and undefined behaviour sanitizers. razer_check.sh breaks the driver on purpose: each must fail.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <pthread.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define CHECK(condition, ...) do { if (!(condition)) { printf("FAIL  %s, call %ld: ", part, calls); printf(__VA_ARGS__); puts(""); fflush(stdout); _exit(1); } } while (0)
static const char *part = "input";
static long calls, reports, faults;
static uint64_t state = 88172645463325252ull;
static uint32_t rnd(uint32_t limit)
{
    state ^= state << 13, state ^= state >> 7, state ^= state << 17;
    return (uint32_t)(state >> 20) % limit;
}

static struct known { uint16_t product; uint8_t interface, rows, columns, count; uint32_t pause; uint8_t (*reports)[90]; struct own { uint8_t name, writes; uint16_t most; uint8_t (*reports)[90]; } own[10]; int owns; } known[256];
static int models;

/* Where the colors of a report begin, or 88 if it has none; then only the checksum is left out. */
static int colors_at(const uint8_t *r)
{
    const int key = r[6] << 8 | r[7];
    return key == 0x0F03 ? 13 : key == 0x030B ? 12 : key == 0x030C ? 10 : 88;
}

/* Names in the order of the driver's interface, written here again from the messages in OpenRazer's razerchromacommon.c. */
enum { ITS_DPI, ITS_STAGES, ITS_RATE, ITS_SLEEP, ITS_LOW, ITS_WHEEL, ITS_BATTERY = 8 };

/* A resolution of one byte each way, in steps of 450/17 dpi, as OpenRazer's service converts it: 4 (105 dpi) to the byte of the most. */
static int one_byte(const struct own *o) { return o->name == ITS_DPI && o->writes && o->reports[1][7] == 0x01; }
static int stepped(int dpi) { return (dpi * 17 + 2) / 450 * 450 / 17; }

/* Whether these are arguments of a write with values that make sense: a pointer that can be used, 60 to 900 seconds, and so on. */
static int possible(const struct own *o, const uint8_t *a)
{
    int used, good = 1;
    if (one_byte(o)) {
        const int most = (o->most * 17 + 2) / 450;
        good = a[0] >= 4 && a[0] <= most && a[1] >= 4 && a[1] <= most, used = 2;
    } else if (o->name == ITS_DPI || o->name == ITS_STAGES) {
        const int first = o->name == ITS_DPI ? 1 : 4, step = 7, count = o->name == ITS_DPI ? 1 : a[2];
        good = a[0] == 1 && count >= 1 && count <= 5 && (o->name == ITS_DPI || (a[1] >= 1 && a[1] <= count));
        for (int i = 0; i < count && good; i++) {
            const uint8_t *p = a + first + step * i;
            const int x = p[0] * 256 + p[1], y = p[2] * 256 + p[3];
            good = x >= 100 && x <= o->most && y >= 100 && y <= o->most && !p[4] && !p[5] && (o->name == ITS_DPI || p[-1] == i);
        }
        used = o->name == ITS_DPI ? 5 : 3 + 7 * count;
    } else if (o->name == ITS_RATE) { /* most: one bit for each code, 0x100: the newer message, whose first argument legal() compares */
        const int code = a[o->most >> 8];
        good = (code == 1 || code == 2 || code == 4 || code == 8 || code == 16 || code == 32 || code == 64) && (o->most & code);
        used = 1 + (o->most >> 8);
    } else if (o->name == ITS_SLEEP)
        good = a[0] * 256 + a[1] >= 60 && a[0] * 256 + a[1] <= 900, used = 2;
    else if (o->name == ITS_LOW)
        good = a[0] >= 0x0C && a[0] <= 0x3F, used = 1;
    else
        good = a[0] == 1 && a[1] <= 1, used = 2;
    for (int i = used; i < 80 && good; i++)
        good = !a[i];
    return good;
}

/* The setting that a report writes or reads, if it is legal for the model, or NULL. */
static const struct own *about(const struct known *k, const uint8_t *r)
{
    for (int i = 0; i < k->owns; i++) {
        const struct own *o = &k->own[i];
        if (o->reports[0][6] != r[6]) /* another class: most of them, and memcmp is slow with a sanitizer */
            continue;
        if (!memcmp(o->reports[0], r, 88) && o->reports[0][89] == r[89])
            return o;
        for (int w = 1; w <= o->writes; w++)
            if (!memcmp(o->reports[w], r, 8) && o->reports[w][89] == r[89] && (o->name != ITS_RATE || o->most < 256 || o->reports[w][8] == r[8]) && possible(o, r + 8))
                return o;
    }
    return NULL;
}

static int legal(const struct known *k, const uint8_t *r)
{
    if (about(k, r))
        return 1;
    const int from = colors_at(r), to = from == 88 ? 88 : from + 3 * k->columns;
    for (int i = 0; i < k->count; i++) {
        const uint8_t *theirs = k->reports[i];
        if (!memcmp(theirs, r, (size_t)from) && !memcmp(theirs + to, r + to, (size_t)(88 - to)) && theirs[89] == r[89])
            return 1;
    }
    return 0;
}

/* ---- the simulated devices: file number = 100 + slot ---- */
enum { SLOTS = 6 };
static struct file { const struct known *k; int open, trusted, gone; int64_t last; uint8_t report[90], sent[9][75], shown[9][75], kept[10][80]; } files[SLOTS];
static int writes; /* of settings, in one call */
static const struct known *next;
static int next_interface, percent;
static int64_t now = 1000000000, began;
static long call_ioctls, call_reports;

static int failing(void) { return percent && (int)rnd(100) < percent && ++faults; }
static int fail(int error) { errno = error; return -1; }

static int fake_ioctl(int fd, unsigned long request, void *data)
{
    CHECK(fd >= 100 && fd < 100 + SLOTS && files[fd - 100].open, "file %d is not open", fd);
    CHECK(++call_ioctls <= 60, "D3 more than 60 ioctls in one call");
    struct file *f = &files[fd - 100];
    const size_t size = _IOC_SIZE(request);
    uint8_t *bytes = data;
    switch (_IOC_NR(request)) {
    case 0x03:
        *(struct hidraw_devinfo *)data = (struct hidraw_devinfo){BUS_USB, 0x1532, (int16_t)f->k->product};
        return failing() ? fail(EIO) : 0;
    case 0x05:
        return failing() ? fail(EIO) : snprintf(data, size, "usb-0000:00:14.0-6/input%d", next_interface) + 1;
    case 0x06:
        CHECK(size == 91 && !bytes[0], "a report of %zu bytes", size);
        CHECK(legal(f->k, bytes + 1), "D1 %04x got a report that OpenRazer never sends: %02x size %02x class %02x command %02x arguments %02x %02x %02x %02x %02x", f->k->product,
              bytes[2], bytes[6], bytes[7], bytes[8], bytes[9], bytes[10], bytes[11], bytes[12], bytes[13]);
        CHECK(next_interface == f->k->interface || !f->trusted, "D1 %04x on interface %d", f->k->product, next_interface);
        CHECK(f->trusted || (!bytes[7] && bytes[8] == 0x81), "D1 %04x got a report before its version answer", f->k->product);
        CHECK(now - f->last >= f->k->pause * 1000ll, "D1 %04x got a report after %lld ns", f->k->product, (long long)(now - f->last));
        reports++, call_reports++;
        if (f->gone || failing())
            return f->gone || rnd(2) ? fail(ENODEV) : (int)rnd(91);
        memcpy(f->report, bytes + 1, 90);
        f->last = now;
        const struct own *o = about(f->k, f->report);
        if (o && f->report[7] < 0x80) {
            CHECK(++writes <= o->writes, "D4 %04x: setting %d was written %d times in one call", f->k->product, o->name, writes);
            memcpy(f->kept[o->name], f->report + 8, 80);
        }
        const int at = o ? 88 : colors_at(f->report), row = at == 13 ? f->report[10] : at == 12 ? f->report[9] : 0;
        if (at < 88)
            memcpy(f->sent[row], f->report + at, 3u * f->k->columns);
        else if ((f->report[6] == 0x0F && f->report[10] == 8) || (f->report[6] == 3 && f->report[7] == 0x0A && f->report[8] == 5))
            memcpy(f->shown, f->sent, sizeof f->sent);
        else if (f->report[6] && !o)
            memset(f->shown, 0xEE, sizeof f->shown); /* its own effect */
        return 91;
    case 0x07:
        CHECK(size == 91 && !bytes[0], "asked for %zu bytes", size);
        now += 1000;
        if (f->gone)
            return fail(ENODEV);
        memcpy(bytes + 1, f->report, 90), bytes[1] = 2;
        const struct own *read = f->report[7] >= 0x80 ? about(f->k, f->report) : NULL;
        if (read)
            memcpy(bytes + 9, f->kept[read->name], 80);
        if (failing())
            switch (rnd(5)) {
            case 0: return fail(EPIPE);
            case 1: return (int)rnd(91);
            case 2: bytes[1] = (uint8_t)rnd(256); break;
            case 3: bytes[1 + (read && rnd(2) ? 8 + rnd(4) : rnd(90))] ^= (uint8_t)(1 + rnd(255)); break;
            case 4: bytes[1] = 1; break;
            }
        if (bytes[1] == 2 && !bytes[3] && !bytes[4] && bytes[7] == 0 && bytes[8] == 0x81) /* good, though maybe about another version */
            f->trusted = 1;
        return 91;
    }
    CHECK(0, "ioctl %lx", request);
    return -1;
}
static int fake_open(const char *path, int flags)
{
    CHECK(!strcmp(path, "fake") && flags == (O_RDWR | O_CLOEXEC | O_NOFOLLOW), "opened %s", path);
    for (int i = 0; i < SLOTS; i++)
        if (!files[i].open) {
            files[i] = (struct file){.k = next, .open = 1, .last = now - 1000000000};
            for (int o = 0; o < next->owns; o++) /* what it has in its memory at first */
                if (next->own[o].writes)
                    memcpy(files[i].kept[next->own[o].name], next->own[o].reports[1] + 8, 80);
                else
                    files[i].kept[next->own[o].name][1] = next->own[o].name == ITS_BATTERY ? 200 : 1;
            return 100 + i;
        }
    return fail(EMFILE);
}
static int fake_close(int fd)
{
    CHECK(fd >= 100 && files[fd - 100].open, "closed file %d", fd);
    return files[fd - 100].open = 0;
}
static int fake_gettime(int id, struct timespec *t) { (void)id; *t = (struct timespec){now / 1000000000, now % 1000000000}; return 0; }
static int fake_sleep(const struct timespec *t, struct timespec *left)
{
    (void)left;
    CHECK(t->tv_sec >= 0 && t->tv_nsec >= 0 && t->tv_nsec < 1000000000, "slept %ld ns", t->tv_nsec);
    now += t->tv_sec * 1000000000 + t->tv_nsec;
    return 0;
}
#define ioctl(fd, request, data) fake_ioctl(fd, request, data)
#define open(path, flags) fake_open(path, flags)
#define flock(fd, how) 0 /* tests/service_check.py locked */
#define close(fd) fake_close(fd)
#define clock_gettime(id, t) fake_gettime(id, t)
#define nanosleep(t, left) fake_sleep(t, left)
#include DRIVER

static const struct model *model_of(const struct known *k)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if (MODELS[i].product == k->product)
            return &MODELS[i];
    CHECK(0, "%04x is not in the driver", k->product);
    return NULL;
}

enum { SHARES = 4 };
static long tried, passed;
static void judge(const struct known *k, const struct model *m, const uint8_t *r, const char *what)
{
    const int ours = allowed(m, r, 0), right = legal(k, r);
    CHECK(!allowed(m, r, 1), "%s for %04x: the driver would store it", what, k->product); /* these models store no light */
    CHECK(ours == right, "%s for %04x: the driver %s size %02x class %02x command %02x arguments %02x %02x %02x %02x %02x", what, k->product, ours ? "passes" : "refuses",
          r[5], r[6], r[7], r[8], r[9], r[10], r[11], r[12]);
    tried++, passed += ours;
}

/* All reports of a model: about its lights, and then to read and to write each setting. */
static int all_of(const struct known *k)
{
    int n = k->count;
    for (int i = 0; i < k->owns; i++)
        n += 1 + k->own[i].writes;
    return n;
}
static const uint8_t *report_of(const struct known *k, int number)
{
    if (number < k->count)
        return k->reports[number];
    number -= k->count;
    for (int i = 0; i < k->owns; number -= 1 + k->own[i++].writes)
        if (number <= k->own[i].writes)
            return k->own[i].reports[number];
    CHECK(0, "no report %d", number);
    return NULL;
}

/* Every `of`th model, from `share` on. The random ones are all in the first share. */
static void gate(int share, int of)
{
    uint8_t r[90];
    part = "gate";
    for (int i = share; i < models; i += of) {
        const struct known *k = &known[i];
        const struct model *m = model_of(k);
        CHECK(m->rows == k->rows && m->columns == k->columns && m->interface == k->interface && m->pause_us == k->pause && !m->effects, "%04x has other values in the driver", k->product);
        for (int j = 0; j < all_of(k); j++) {
            const uint8_t *theirs = report_of(k, j);
            CHECK(allowed(m, theirs, 0), "G1 report %d of %04x is refused: class %02x command %02x", j, k->product, theirs[6], theirs[7]);
            for (int other = 0; other < models; other++) {
                judge(&known[other], model_of(&known[other]), theirs, "G1");
                if (!known[other].rows) { /* its transactions for light are 0 in the driver: only the driver's own refusal keeps light from it */
                    memcpy(r, theirs, 90), r[1] = 0;
                    judge(&known[other], model_of(&known[other]), r, "G1");
                }
            }
            for (int byte = 0; byte < 90; byte++)
                for (int value = 0; value < 256; value++) {
                    memcpy(r, theirs, 90);
                    r[byte] = (uint8_t)value;
                    judge(k, m, r, "G2");
                }
            memcpy(r, theirs, 90);
            for (int command = 0; command < (j < k->count ? 65536 : 0x1000); command++) {
                r[6] = (uint8_t)(command >> 8), r[7] = (uint8_t)command;
                judge(k, m, r, "G3");
            }
        }
    }
    for (int i = 0; !share && i < 1000000; i++) {
        const struct known *k = &known[rnd((uint32_t)models)];
        memcpy(r, report_of(k, (int)rnd((uint32_t)all_of(k))), 90);
        for (int n = 2 + (int)rnd(5); n; n--)
            r[rnd(3) ? rnd(16) : rnd(90)] = (uint8_t)(rnd(2) ? rnd(256) : rnd(18));
        judge(k, model_of(k), r, "G4");
    }
    printf("PASS  gate %d of %d: %ld reports, %ld of them legal\n", share + 1, of, tried, passed);
}

/* What the memory of the device says about a setting, in the units of v4_set_gear. Returns how many numbers. */
static int kept(const struct own *o, const uint8_t *a, int *out)
{
    int n = 0;
    if (one_byte(o))
        return out[0] = a[0] * 450 / 17, out[1] = a[1] * 450 / 17, 2;
    if (o->name == ITS_DPI)
        return out[0] = a[1] * 256 + a[2], out[1] = a[3] * 256 + a[4], 2;
    if (o->name == ITS_STAGES) {
        out[n++] = a[1];
        for (int i = 0; i < a[2] && i < 5; i++)
            out[n++] = a[4 + 7 * i] * 256 + a[5 + 7 * i], out[n++] = a[6 + 7 * i] * 256 + a[7 + 7 * i];
        return n;
    }
    out[0] = o->name == ITS_RATE ? (o->most > 255 ? 8000 / (a[1] ? a[1] : 1) : 1000 / (a[0] ? a[0] : 1)) : o->name == ITS_SLEEP ? a[0] * 256 + a[1] : o->name == ITS_LOW ? (a[0] * 200 + 255) / 510 :
             o->name == ITS_BATTERY ? (a[1] * 200 + 255) / 510 : a[1];
    return 1;
}

/* A value for a setting, mostly one that is possible. Returns how many numbers. */
static int some_value(const struct own *o, int *v)
{
    static const int rates[] = {8000, 4000, 2000, 1000, 500, 250, 125}, odd[] = {0, -1, 1, 99, 65535, 65536, 0x7FFFFFFF, INT32_MIN, 901, 59, 26, 4, 1001, 333};
    int n = 1;
    if (o->name == ITS_DPI || o->name == ITS_STAGES) {
        const int count = o->name == ITS_DPI ? 1 : 1 + (int)rnd(5);
        n = 0;
        if (o->name == ITS_STAGES)
            v[n++] = 1 + (int)rnd((uint32_t)count);
        for (int i = 0; i < 2 * count; i++)
            v[n++] = 100 + (int)rnd((uint32_t)o->most - 99);
    } else
        v[0] = o->name == ITS_RATE ? rates[rnd(7)] : o->name == ITS_SLEEP ? 60 + (int)rnd(841) : o->name == ITS_LOW ? 5 + (int)rnd(21) : (int)rnd(2);
    if (!rnd(4))
        v[rnd((uint32_t)n)] = odd[rnd(sizeof odd / sizeof *odd)];
    if (!rnd(10))
        n = (int)rnd(14) - 1;
    return n;
}

static void begin(void) { calls++, writes = 0, call_ioctls = 0, call_reports = 0, began = now; }
static void end(const char *what)
{
    CHECK(now - began <= 1200000000, "D3 %s took %lld ms", what, (long long)(now - began) / 1000000);
}

static void drive(long count)
{
    struct { struct v4_device *d; struct file *f; } held[SLOTS] = {0};
    static uint8_t rgb[9 * 25 * 3 + 1];
    long opened = 0, refused = 0, frames = 0, changed = 0;
    part = "driver";
    while (calls < count) {
        const int slot = (int)rnd(SLOTS);
        struct v4_device *d = held[slot].d;
        struct file *f = held[slot].f;
        int error = 0;
        percent = calls % 3000 < 1000 ? 0 : (int)rnd(40);
        now += rnd(20000000);
        begin();
        if (!d) {
            next = &known[rnd((uint32_t)models)];
            next_interface = rnd(4) ? next->interface : (int)rnd(4);
            const int good = next_interface == next->interface, clean = !percent;
            d = v4_open("fake", &error);
            CHECK(!d == !!error && (!d || good) && (!clean || !good || d), "open gave %d on interface %d of %04x", error, next_interface, next->product);
            end("open");
            int open_files = 0, handles = !!d;
            for (int i = 0; i < SLOTS; i++)
                open_files += files[i].open, handles += !!held[i].d;
            CHECK(open_files == handles, "D3 %d open files for %d devices", open_files, handles);
            if (d) {
                CHECK(files[d->fd - 100].trusted, "D1 opened without a version answer");
                held[slot].d = d, held[slot].f = &files[d->fd - 100], opened++;
            } else
                refused++;
            continue;
        }
        next_interface = f->k->interface;
        const size_t size = (size_t)f->k->rows * f->k->columns * 3;
        switch (rnd(14)) {
        case 12: case 13: {
            int value[14] = {0}, before[11], after[11], got[11];
            const int name = f->k->owns && rnd(8) ? f->k->own[rnd((uint32_t)f->k->owns)].name : (int)rnd(14) - 2;
            const struct own *o = NULL;
            for (int i = 0; i < f->k->owns; i++)
                o = f->k->own[i].name == name ? &f->k->own[i] : o;
            if (!o) {
                CHECK(v4_gear(d, name, got) == UNSUPPORTED && v4_set_gear(d, name, value, 1) == UNSUPPORTED && !call_reports, "D4 %04x has no setting %d", f->k->product, name);
                break;
            }
            now += rnd(2) ? 1000000000 : 0; /* the time between two calls */
            began = now;
            const int had = kept(o, f->kept[name], before), known_before = f->gone;
            if (rnd(2)) {
                error = v4_gear(d, name, got);
                CHECK(error < 0 ? percent || known_before : percent || (error == had && !memcmp(got, before, (size_t)had * sizeof *got)), "D4 %04x: setting %d reads as %d numbers, %d", f->k->product, name, error, got[0]);
                CHECK(!writes, "D4 reading wrote");
                end("read a setting");
                break;
            }
            int n = some_value(o, value);
            error = v4_set_gear(d, name, value, n);
            int want[14];
            memcpy(want, value, sizeof want);
            for (int i = 0; one_byte(o) && i < 2; i++)
                if (want[i] >= 0 && want[i] <= 0xFFFF)
                    want[i] = stepped(want[i]);
            const int have = kept(o, f->kept[name], after), same = n == had && (!memcmp(value, before, (size_t)had * sizeof *before) || !memcmp(want, before, (size_t)had * sizeof *before));
            if (!error)
                CHECK(percent || (have == n && (!memcmp(want, after, (size_t)n * sizeof *after) || !memcmp(value, after, (size_t)n * sizeof *after))), "D4 %04x: setting %d is %d, not %d", f->k->product, name, after[0], value[0]);
            CHECK(percent || known_before || !error || error == TOO_SOON || error == -EINVAL || (!o->writes && error == UNSUPPORTED), "D4 %04x: setting %d gave %d", f->k->product, name, error);
            CHECK(!writes || (error != TOO_SOON && error != -EINVAL && error != UNSUPPORTED) || percent, "D4 written though it was refused");
            CHECK(!writes || percent || !same, "D4 %04x: setting %d was written, and had that value", f->k->product, name);
            changed += !error && writes;
            CHECK(v4_set_gear(d, name, NULL, 1) < 0 && v4_gear(d, name, NULL) == -EINVAL, "no values");
            end("change a setting");
            break;
        }
        case 0:
            error = v4_release(d);
            /* the DeathAdder V2 (0084) stops when it gets an effect (OpenRGB issue 2890): a soft white stays */
            CHECK(!writes, "D4 a setting was written at the end");
            CHECK(percent || f->gone || (!error && (!f->k->rows ? !call_reports : f->shown[0][0] == (f->k->product == 0x0084 ? 32 : 0xEE))), "release gave %d", error);
            end("release");
            break;
        case 1:
            v4_close(d);
            CHECK(v4_frame(d, rgb, size) == -EBADF && v4_release(d) == -EBADF, "a closed device was used");
            held[slot].d = NULL;
            break;
        case 2:
            error = v4_version(d);
            CHECK(percent || f->gone || error == (f->report[8] << 8 | f->report[9]), "version gave %d", error);
            end("version");
            break;
        case 3: {
            char text[23];
            const long before = reports;
            CHECK(v4_effect(d, (int)rnd(14) - 1, (int)rnd(4), 1, 2, 0) < 0 && v4_set_brightness(d, (int)rnd(256), 1) < 0 && v4_brightness(d) < 0 && v4_set_game_mode(d, 1, 1) < 0 &&
                  v4_set_macro_light(d, 1, 0) < 0 && v4_set_macro_blink(d, 1, 0) < 0 && v4_set_polling_rate(d, 1000, 0) < 0 && v4_polling_rate(d) < 0 && v4_layout(d) < 0 &&
                  v4_serial(d, text) < 0 && reports == before, "D3 a setting or effect of a model that gets only colors");
            break;
        }
        case 4:
            CHECK(v4_frame(d, rgb, rnd(2) ? size - 1 - rnd(3) : size + 1) == -EINVAL && v4_frame(d, NULL, size) == -EINVAL && !call_reports, "a frame of a wrong length");
            break;
        case 5:
            f->gone |= !rnd(20);
            break;
        default:
            for (size_t i = 0; i < size; i++)
                if (rnd(3) == 0)
                    rgb[i] = (uint8_t)rnd(255);
            error = v4_frame(d, rgb, size);
            frames += !error;
            CHECK(percent || f->gone || !error, "a frame gave %d", error);
            for (int row = 0; row < f->k->rows && !error; row++)
                CHECK(!memcmp(f->shown[row], rgb + row * f->k->columns * 3, 3u * f->k->columns), "D2 row %d of %04x is not shown", row, f->k->product);
            end("frame");
        }
    }
    for (int i = 0; i < SLOTS; i++)
        v4_close(held[i].d);
    for (int i = 0; i < SLOTS; i++)
        CHECK(!files[i].open, "D3 a file stays open");
    printf("PASS  %ld calls: %ld opens, %ld refused, %ld frames shown, %ld settings changed, %ld reports, all legal; %ld faults\n", calls, opened, refused, frames, changed, reports, faults);
    CHECK(count < 1000 || changed, "D4 no setting was changed");
}

int main(int argc, char **argv)
{
    FILE *f = fopen(argc > 2 ? argv[1] : "", "rb");
    CHECK(f, "usage: razer_check <reports> <calls>");
    uint8_t head[10];
    for (; fread(head, 1, 10, f) == 10; models++) {
        struct known *k = &known[models];
        *k = (struct known){.product = (uint16_t)(head[0] | head[1] << 8), .interface = head[2], .rows = head[3], .columns = head[4], .count = head[5], .pause = head[6] | (uint32_t)head[7] << 8 | (uint32_t)head[8] << 16};
        k->reports = malloc(90u * k->count);
        CHECK(k->reports && k->count && fread(k->reports, 90, k->count, f) == k->count, "model %d is cut short", models);
        k->owns = fgetc(f);
        CHECK(k->owns >= 0 && k->owns <= 10, "model %d is cut short", models);
        for (int i = 0; i < k->owns; i++) {
            struct own *o = &k->own[i];
            CHECK(fread(head, 1, 4, f) == 4, "model %d is cut short", models);
            *o = (struct own){head[0], head[1], (uint16_t)(head[2] | head[3] << 8), malloc(90u * (head[1] + 1u))};
            CHECK(o->reports && fread(o->reports, 90, head[1] + 1u, f) == head[1] + 1u, "model %d is cut short", models);
        }
    }
    fclose(f);
    CHECK(models + 2 == (int)(sizeof MODELS / sizeof *MODELS), "%d models here, %d in the driver", models, (int)(sizeof MODELS / sizeof *MODELS) - 2);
    if (!getenv("SKIP_GATE")) { /* a minute or more of computing: shared out */
        pid_t shares[SHARES];
        int status;
        fflush(stdout);
        for (int share = 0; share < SHARES; share++) {
            CHECK((shares[share] = fork()) >= 0, "no process for the gate");
            if (!shares[share])
                return gate(share, SHARES), 0;
        }
        for (int share = 0; share < SHARES; share++)
            if (wait(&status) < 0 || status) { /* that one has said why */
                for (int i = 0; i < SHARES; i++)
                    kill(shares[i], SIGKILL);
                return 1;
            }
    }
    drive(atol(argv[2]));
    return 0;
}
