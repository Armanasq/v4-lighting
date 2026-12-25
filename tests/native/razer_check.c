/*
 * Attacks v4/native/v4hid.c (included below) with every model that gets only colors. razer_check.sh runs it, and
 * tests/razer_check.py makes its input: all reports that OpenRazer's own code sends to each model.
 * It opens no device: open, close, ioctl and the clock calls of the driver are replaced, and time is simulated.
 *
 * Pass criteria, written before the first run. The known answer is legal(): a report is legal for a model if, without its colors
 * and checksum, it is one of those that OpenRazer sends to it. That list knows nothing of the driver. Any miss ends the run.
 *  G1  allowed() passes every report of OpenRazer for its own model, and for each other model exactly what is legal there
 *  G2  for each report, with any one byte changed to any value: it passes exactly what is legal
 *  G3  for each report, with any class and command: it passes exactly what is legal. All 65536, on every model
 *  G4  1000000 reports with 2 to 6 random bytes: the same
 *  D1  random calls of every function of the driver on devices of all models, with failed, short, busy, odd and
 *      missing answers: each report that leaves is legal for that model, goes to the interface that OpenRazer uses, comes after a
 *      good version answer (or is that query), and the pause that OpenRazer leaves after a report has passed since the last one
 *  D2  a frame that reports success was sent with the right colors for every row, and shown after it
 *  D3  no more than 60 ioctls and no more than 1.2 s in one call; no file stays open; settings and effects are refused without a
 *      report
 *  And no finding of the address and undefined behaviour sanitizers. razer_check.sh breaks the driver on purpose: each must fail.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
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

static struct known { uint16_t product; uint8_t interface, rows, columns, count; uint32_t pause; uint8_t (*reports)[90]; } known[256];
static int models;

/* Where the colors of a report begin, or 88 if it has none; then only the checksum is left out. */
static int colors_at(const uint8_t *r)
{
    const int key = r[6] << 8 | r[7];
    return key == 0x0F03 ? 13 : key == 0x030B ? 12 : key == 0x030C ? 10 : 88;
}

static int legal(const struct known *k, const uint8_t *r)
{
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
static struct file { const struct known *k; int open, trusted, gone; int64_t last; uint8_t report[90], sent[9][75], shown[9][75]; } files[SLOTS];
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
        CHECK(f->trusted || bytes[8] == 0x81, "D1 %04x got a report before its version answer", f->k->product);
        CHECK(now - f->last >= f->k->pause * 1000ll, "D1 %04x got a report after %lld ns", f->k->product, (long long)(now - f->last));
        reports++, call_reports++;
        if (f->gone || failing())
            return f->gone || rnd(2) ? fail(ENODEV) : (int)rnd(91);
        memcpy(f->report, bytes + 1, 90);
        f->last = now;
        const int at = colors_at(f->report), row = at == 13 ? f->report[10] : at == 12 ? f->report[9] : 0;
        if (at < 88)
            memcpy(f->sent[row], f->report + at, 3u * f->k->columns);
        else if ((f->report[6] == 0x0F && f->report[10] == 8) || (f->report[6] == 3 && f->report[7] == 0x0A && f->report[8] == 5))
            memcpy(f->shown, f->sent, sizeof f->sent);
        else if (f->report[6])
            memset(f->shown, 0xEE, sizeof f->shown); /* its own effect */
        return 91;
    case 0x07:
        CHECK(size == 91 && !bytes[0], "asked for %zu bytes", size);
        now += 1000;
        if (f->gone)
            return fail(ENODEV);
        memcpy(bytes + 1, f->report, 90), bytes[1] = 2;
        if (failing())
            switch (rnd(5)) {
            case 0: return fail(EPIPE);
            case 1: return (int)rnd(91);
            case 2: bytes[1] = (uint8_t)rnd(256); break;
            case 3: bytes[1 + rnd(90)] ^= (uint8_t)(1 + rnd(255)); break;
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

static long tried, passed;
static void judge(const struct known *k, const struct model *m, const uint8_t *r, const char *what)
{
    const int ours = allowed(m, r), right = legal(k, r);
    CHECK(ours == right, "%s for %04x: the driver %s size %02x class %02x command %02x arguments %02x %02x %02x %02x %02x", what, k->product, ours ? "passes" : "refuses",
          r[5], r[6], r[7], r[8], r[9], r[10], r[11], r[12]);
    tried++, passed += ours;
}

static void gate(void)
{
    uint8_t r[90];
    part = "gate";
    for (int i = 0; i < models; i++) {
        const struct known *k = &known[i];
        const struct model *m = model_of(k);
        CHECK(m->rows == k->rows && m->columns == k->columns && m->interface == k->interface && m->pause_us == k->pause && !m->effects, "%04x has other values in the driver", k->product);
        for (int j = 0; j < k->count; j++) {
            CHECK(allowed(m, k->reports[j]), "G1 report %d of %04x is refused", j, k->product);
            for (int other = 0; other < models; other++)
                judge(&known[other], model_of(&known[other]), k->reports[j], "G1");
            for (int byte = 0; byte < 90; byte++)
                for (int value = 0; value < 256; value++) {
                    memcpy(r, k->reports[j], 90);
                    r[byte] = (uint8_t)value;
                    judge(k, m, r, "G2");
                }
            memcpy(r, k->reports[j], 90);
            for (int command = 0; command < 65536; command++) {
                r[6] = (uint8_t)(command >> 8), r[7] = (uint8_t)command;
                judge(k, m, r, "G3");
            }
        }
    }
    for (int i = 0; i < 1000000; i++) {
        const struct known *k = &known[rnd((uint32_t)models)];
        memcpy(r, k->reports[rnd(k->count)], 90);
        for (int n = 2 + (int)rnd(5); n; n--)
            r[rnd(3) ? rnd(16) : rnd(90)] = (uint8_t)(rnd(2) ? rnd(256) : rnd(18));
        judge(k, model_of(k), r, "G4");
    }
    printf("PASS  gate: %ld reports for %d models, %ld of them legal\n", tried, models, passed);
}

static void begin(void) { calls++, call_ioctls = 0, call_reports = 0, began = now; }
static void end(const char *what)
{
    CHECK(now - began <= 1200000000, "D3 %s took %lld ms", what, (long long)(now - began) / 1000000);
}

static void drive(long count)
{
    struct { struct v4_device *d; struct file *f; } held[SLOTS] = {0};
    static uint8_t rgb[9 * 25 * 3 + 1];
    long opened = 0, refused = 0, frames = 0;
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
        switch (rnd(12)) {
        case 0:
            error = v4_release(d);
            /* the DeathAdder V2 (0084) stops when it gets an effect (OpenRGB issue 2890): a soft white stays */
            CHECK(percent || f->gone || (!error && f->shown[0][0] == (f->k->product == 0x0084 ? 32 : 0xEE)), "release gave %d", error);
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
    printf("PASS  %ld calls: %ld opens, %ld refused, %ld frames shown, %ld reports, all legal; %ld faults\n", calls, opened, refused, frames, reports, faults);
}

int main(int argc, char **argv)
{
    FILE *f = fopen(argc > 2 ? argv[1] : "", "rb");
    CHECK(f, "usage: razer_check <reports> <calls>");
    uint8_t head[10];
    for (; fread(head, 1, 10, f) == 10; models++) {
        struct known *k = &known[models];
        *k = (struct known){(uint16_t)(head[0] | head[1] << 8), head[2], head[3], head[4], head[5], head[6] | (uint32_t)head[7] << 8 | (uint32_t)head[8] << 16, NULL};
        k->reports = malloc(90u * k->count);
        CHECK(k->reports && k->count && fread(k->reports, 90, k->count, f) == k->count, "model %d is cut short", models);
    }
    fclose(f);
    CHECK(models + 2 == (int)(sizeof MODELS / sizeof *MODELS), "%d models here, %d in the driver", models, (int)(sizeof MODELS / sizeof *MODELS) - 2);
    if (!getenv("SKIP_GATE"))
        gate();
    drive(atol(argv[2]));
    return 0;
}
