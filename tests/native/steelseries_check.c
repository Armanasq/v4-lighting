/*
 * Attacks the laptop keyboard's driver (v4/native/steelseries.c, included below) with a simulated keyboard.
 * Run it with tests/native/steelseries_check.sh. It never opens a file under /dev: every system call of
 * the driver is replaced, and time is simulated.
 *
 * Pass criteria, written before the first run. Any miss ends the run with exit code 1.
 *  After every single report that leaves the driver:
 *   K1  it is one of the two legal reports. legal() is written from the published sources (OpenRGB's
 *       MSILaptopController and its issues 4625 and 6035) with plain numbers, and shares nothing with the
 *       driver. Nothing that stores (09), defines effects (0b) or fills the stored key table (0e, 0d)
 *   K2  the open file is 1038:113a over USB, interface 0, with exactly the published descriptor
 *   K3  apart from the version query, the keyboard has given a good version on this open file
 *   K4  at least 10 ms have passed since the last report, and 50 ms between the first reports of
 *       two frames, whatever handle sent them
 *  After every call:
 *   K5  no more than 30 system calls were made (no endless loop), none on a closed file, and it took at
 *       most 0.6 s, also if the keyboard is silent
 *   K6  the number of open files equals the number of open devices (no leak, no double close)
 *   K7  a frame that reports success is exactly what the simulated keyboard shows on all 99 keys, though
 *       it ignores entries after the 100th; without an injected fault a legal frame always succeeds.
 *       After a release all keys have one gray
 *   K8  a version is returned only if a complete, matching reply carried it
 *   K9  wrong lengths, NULL and closed handles give an error and no report
 *  In total: K10  at least 1000000 random calls, no finding from the address and undefined behaviour
 *  sanitizers, and one call at a time on a keyboard shared by four threads.
 *  Known answers: the reply 02 01 00 00 is version 1.2 (OpenRGB issue 6035: USB 1.02, firmware 1.2.0.0);
 *  a first frame is 2 reports, the same frame again 0, one changed key 1, and after a second all 2;
 *  a release is always 2, and so is the first frame after opening again, even if nothing changed;
 *  the reports of a fixed picture have the digest that OpenRGB's own code gives (steelseries_reference.sh).
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <poll.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

#ifndef OPENRGB_DIGEST
#define OPENRGB_DIGEST 0ull
#endif
#define FAIL(...) do { \
        printf("FAIL  %s, call %ld (seed %llu): ", part, calls, (unsigned long long)seed); \
        printf(__VA_ARGS__); puts(""); fflush(stdout); _exit(1); \
    } while (0)
#define CHECK(condition, ...) do { if (!(condition)) FAIL(__VA_ARGS__); } while (0)

static const char *part = "start";
static uint64_t seed = 1, state = 1;
static long calls, reports, refused, faults;

static uint32_t rnd(uint32_t limit) /* xorshift64* */
{
    state ^= state >> 12, state ^= state << 25, state ^= state >> 27;
    return (uint32_t)((state * 2685821657736338717ull) >> 32) % limit;
}

/* ---- the simulated keyboard ---- */
static const uint8_t GOOD[] = "\x06\xc0\xff\x09\x01\xa1\x01\x06\xc1\xff\x15\x00\x26\xff\x00\x75\x08\x09\xf0\x95\x40\x81\x02"
                              "\x09\xf1\x95\x40\x91\x02\x09\xf2\x96\x0c\x02\xb1\x02\xc0"; /* read from the laptop's /sys */
static const uint8_t MEDIA[] = "\x05\x0c\x09\x01\xa1\x01\x05\x0c\x19\x00\x2a\xff\x0f\x15\x00\x26\xff\x0f\x75\x10\x95\x02\x81\x00\xc0";
static const uint8_t SHORT_FEATURE[] = "\x06\xc0\xff\x09\x01\xa1\x01\x06\xc1\xff\x15\x00\x26\xff\x00\x75\x08\x09\xf0\x95\x40\x81\x02"
                                       "\x09\xf1\x95\x40\x91\x02\x09\xf2\x96\x0b\x02\xb1\x02\xc0";
static const uint8_t LONGER[] = "\x06\xc0\xff\x09\x01\xa1\x01\x06\xc1\xff\x15\x00\x26\xff\x00\x75\x08\x09\xf0\x95\x40\x81\x02"
                                "\x09\xf1\x95\x40\x91\x02\x09\xf2\x96\x0c\x02\xb1\x02\xc0\x05\x01";
struct identity { unsigned bus; uint16_t vendor, product; const char *place; const uint8_t *descriptor; int size, good; };
#define LONG "usb-0000:00:14.0-1.2.3.4.5.6.7.8.9.10.11.12.13.14.15.16.17.18.19.20/usb-0000:00:14.0-1.2.3.4.5.6.7.8.9"
#define D(x) x, sizeof x - 1
static const struct identity IDENTITIES[] = {
    {3, 0x1038, 0x113A, "usb-0000:00:14.0-2/input0", D(GOOD), 1},
    {3, 0x1038, 0x113A, "usb-0000:00:14.0-2/input1", D(MEDIA), 0}, /* media keys */
    {3, 0x1038, 0x113A, "usb-0000:00:14.0-2/input1", D(GOOD), 0},
    {3, 0x1038, 0x113A, "usb-0000:00:14.0-2/input0", D(MEDIA), 0},
    {3, 0x1038, 0x113A, "usb-0000:00:14.0-2/input0", D(SHORT_FEATURE), 0},
    {3, 0x1038, 0x113A, "usb-0000:00:14.0-2/input0", D(LONGER), 0},
    {3, 0x1038, 0x113A, "usb-0000:00:14.0-2/input0/input2", D(GOOD), 0},
    {3, 0x1038, 0x113A, "usb-0000:00:14.0-2/input00", D(GOOD), 0},
    {3, 0x1038, 0x113A, "input0", D(GOOD), 0},
    {3, 0x1038, 0x113A, "", D(GOOD), 0},
    {3, 0x1038, 0x113A, LONG LONG LONG "/input0", D(GOOD), 0}, /* cut off by the kernel, with no final NUL */
    {3, 0x1038, 0x1146, "usb-0000:00:14.0-9/input0", D(GOOD), 0}, /* the light bar, with the same descriptor */
    {3, 0x1038, 0x1122, "usb-0000:00:14.0-2/input0", D(GOOD), 0},
    {3, 0x1532, 0x113A, "usb-0000:00:14.0-2/input0", D(GOOD), 0},
    {5, 0x1038, 0x113A, "usb-0000:00:14.0-2/input0", D(GOOD), 0},
};
enum { IDENTITY_COUNT = sizeof IDENTITIES / sizeof *IDENTITIES, FILES = 24, GRAY = 0x80 };

struct file {
    const struct identity *is;
    int open, gone, trusted, waiting; /* waiting: an answer is on its way */
};
static struct file files[FILES];
static uint8_t shown[256][3];
static const struct identity *next_identity;
static int64_t now_ns = 100000000000, report_ended, frame_began, call_started;
static int fault_percent, answer_minor = 0x0D, answer_major;
static long call_steps, call_reports, call_faults;
static int frame_begins, reply_good, reply_version, threads;
static uint64_t digest;
static atomic_int inside;

static int fault(void) { return fault_percent && (int)rnd(100) < fault_percent; }
static int failed(int error) { faults++, call_faults++; errno = error; return -1; }
static int any_error(void)
{
    static const int ERRORS[] = {ENODEV, EPIPE, ETIMEDOUT, EINTR, EIO, ENOMEM, EPROTO, EOVERFLOW};
    return failed(ERRORS[rnd(sizeof ERRORS / sizeof *ERRORS)]);
}
static struct file *enter(int fd)
{
    CHECK(!atomic_exchange(&inside, 1), "K10 two threads talk to the keyboard at once");
    if (threads)
        sched_yield();
    CHECK(fd >= 0 && fd < FILES && files[fd].open, "K5 file %d is used, but not open", fd);
    CHECK(threads || ++call_steps <= 30, "K5 more than 30 system calls in one call");
    return &files[fd];
}
static int leave(int result) { atomic_store(&inside, 0); return result; }

/* The 99 keys in the photo of the keyboard, by HID usage: A-Z 1-0 Enter Esc Backspace Tab Space - = [ ] \ ; ' ` , . / Caps
 * F1-F12 PrtSc, Insert, Delete, arrows, number pad, the extra backslash, Power, the modifiers, Fn. */
static int real_key(int u)
{
    return (u >= 4 && u <= 70 && u != 50) || u == 73 || u == 76 || (u >= 79 && u <= 100) || u == 102 || (u >= 224 && u <= 230) || u == 240;
}

/* K1. Returns NULL if the report is legal, or what is wrong with it. */
static const char *legal(const uint8_t *r, size_t size, int feature)
{
    int keys = 0, ended = 0;
    if (r[0] == 0x09) return "09 STORES IN FLASH";
    if (r[0] == 0x0B) return "0b DEFINES AN EFFECT, which has ended other keyboards";
    if (r[0] == 0x0E || r[0] == 0x0D) return "0e/0d changes the table that can be stored";
    if (r[0] == 0x10) {
        if (feature || size != 64) return "version query of the wrong kind or size";
        for (int i = 1; i < 64; i++)
            if (r[i]) return "bytes after the version query";
        return NULL;
    }
    if (r[0] != 0x0C) return "command";
    if (!feature || size != 524) return "colors of the wrong kind or size";
    if (r[1] != 0 || r[2] != 0x66 || r[3] != 0) return "header of the colors";
    for (int i = 0; i < 130; i++) {
        const uint8_t *e = r + 4 + 4 * i;
        if (e[0] == 0xFF) {
            if (e[1] || e[2] || e[3]) return "color without a key";
            ended = 1;
        } else {
            if (ended) return "key after the end";
            if (!real_key(e[0])) return "no such key";
            if (++keys > 64) return "more than 64 keys";
        }
    }
    return keys ? NULL : "no keys at all";
}

static int device_report(struct file *f, const uint8_t *data, size_t size, int feature)
{
    CHECK(size && data[0] == 0, "report number %d, %zu bytes", data[0], size);
    const uint8_t *r = data + 1;
    CHECK(f->is->good, "K2 wrote to %04x:%04x %s", f->is->vendor, f->is->product, f->is->place);
    const char *wrong = legal(r, size - 1, feature);
    CHECK(!wrong, "K1 illegal report, %s: %02x %02x %02x %02x, %zu bytes", wrong, r[0], r[1], r[2], r[3], size - 1);
    CHECK(f->trusted || r[0] == 0x10, "K3 colors before a version answer");
    CHECK(now_ns - report_ended >= 10000000, "K4 %lld ns after the last report", (long long)(now_ns - report_ended));
    if (frame_begins && r[0] == 0x0C) {
        CHECK(now_ns - frame_began >= 50000000, "K4 %lld ns after the last frame", (long long)(now_ns - frame_began));
        frame_began = now_ns;
        frame_begins = 0;
    }
    reports++, call_reports++;
    for (size_t i = 0; i < size; i++)
        digest = (digest ^ data[i]) * 1099511628211ull; /* FNV-1a */
    int result = (int)size, lost = 0;
    if (f->gone)
        result = failed(ENODEV), lost = 1;
    else if (fault()) {
        if (rnd(3))
            result = any_error();
        else
            result = (int)rnd((uint32_t)size), faults++, call_faults++;
        lost = (int)rnd(2) || result >= 0; /* a failed transfer may or may not have arrived */
    }
    if (!lost && r[0] == 0x10)
        f->waiting = 1;
    if (!lost && r[0] == 0x0C)
        for (int i = 0; i < 100; i++) /* the firmware ignores the rest */
            if (r[4 + 4 * i] != 0xFF)
                memcpy(shown[r[4 + 4 * i]], r + 5 + 4 * i, 3);
    now_ns += rnd(3000000);
    report_ended = now_ns;
    return result;
}

static int fake_ioctl(int fd, unsigned long request, void *data)
{
    struct file *f = enter(fd);
    const size_t size = _IOC_SIZE(request);
    if (request != HIDIOCSFEATURE(525) && fault())
        return leave(any_error());
    if (request == HIDIOCGRAWINFO)
        *(struct hidraw_devinfo *)data = (struct hidraw_devinfo){f->is->bus, (int16_t)f->is->vendor, (int16_t)f->is->product};
    else if (request == HIDIOCGRDESCSIZE)
        *(int *)data = f->is->size;
    else if (request == HIDIOCGRDESC) { /* like hidraw_ioctl(): at most as much as was asked for */
        struct hidraw_report_descriptor *d = data;
        CHECK(d->size <= HID_MAX_DESCRIPTOR_SIZE - 1, "asked for a descriptor of %u bytes", d->size);
        memcpy(d->value, f->is->descriptor, (size_t)f->is->size < d->size ? (size_t)f->is->size : d->size);
    } else if (_IOC_TYPE(request) == 'H' && _IOC_NR(request) == 5) { /* cut to size, then without a final NUL */
        size_t length = strlen(f->is->place) + 1;
        memcpy(data, f->is->place, length < size ? length : size);
        return leave((int)(length < size ? length : size));
    } else if (_IOC_TYPE(request) == 'H' && _IOC_NR(request) == 6)
        return leave(device_report(f, data, size, 1));
    else
        FAIL("unknown ioctl %lx", request);
    return leave(0);
}

static ssize_t fake_write(int fd, const void *data, size_t size)
{
    return leave(device_report(enter(fd), data, size, 0));
}

static int fake_poll(struct pollfd *p, nfds_t count, int ms)
{
    struct file *f = enter(p->fd);
    CHECK(count == 1 && ms >= 0 && ms <= 100, "poll of %lu files for %d ms", (unsigned long)count, ms);
    if (f->gone) {
        p->revents = POLLERR | POLLHUP;
        return leave(1);
    }
    if (fault() && rnd(2))
        return leave(any_error());
    if (!f->waiting || (fault() && ++faults && ++call_faults)) {
        now_ns += ms * 1000000ll;
        return leave(0);
    }
    now_ns += rnd(2000000);
    p->revents = POLLIN;
    return leave(1);
}

static ssize_t fake_read(int fd, void *data, size_t size)
{
    struct file *f = enter(fd);
    uint8_t reply[64] = {(uint8_t)answer_minor, (uint8_t)answer_major};
    size_t length = 64;
    CHECK(size == 64, "read of %zu bytes", size);
    if (f->gone)
        return leave(failed(ENODEV));
    f->waiting = 0;
    if (fault()) {
        faults++, call_faults++;
        switch (rnd(5)) {
        case 0: return leave(any_error());
        case 1: length = rnd(64); break;
        case 2: reply[2 + rnd(2)] = (uint8_t)(1 + rnd(255)); break;
        case 3: memset(reply, 0, sizeof reply); break;
        case 4: for (int i = 0; i < 64; i++) reply[i] = (uint8_t)rnd(256); break;
        }
        f->waiting = (int)rnd(2); /* the real answer may follow */
    }
    memcpy(data, reply, length);
    if (length == 64 && !reply[2] && !reply[3] && (reply[0] || reply[1]))
        f->trusted = reply_good = 1, reply_version = reply[1] * 256 + reply[0];
    return leave((int)length);
}

static int fake_open(const char *path, int flags)
{
    CHECK(!strcmp(path, "fake"), "opened %s", path);
    CHECK((flags & O_ACCMODE) == O_RDWR && flags & O_CLOEXEC && flags & O_NOFOLLOW, "open flags %x", flags);
    if (fault())
        return any_error();
    for (int fd = 0; fd < FILES; fd++) /* the lowest free number, as in the kernel */
        if (!files[fd].open) {
            files[fd] = (struct file){.is = next_identity, .open = 1};
            return fd;
        }
    return failed(EMFILE);
}

static int fake_close(int fd)
{
    CHECK(fd >= 0 && fd < FILES && files[fd].open, "K6 closed file %d, which is not open", fd);
    files[fd].open = 0;
    return 0;
}

static int fake_clock(clockid_t clock, struct timespec *t)
{
    CHECK(clock == CLOCK_MONOTONIC, "clock %d", clock);
    *t = (struct timespec){now_ns / 1000000000, now_ns % 1000000000};
    return 0;
}

static int fake_nanosleep(const struct timespec *wanted, struct timespec *left)
{
    CHECK(wanted->tv_sec == 0 && wanted->tv_nsec >= 0 && wanted->tv_nsec <= 50000000, "sleeps %ld s %ld ns", (long)wanted->tv_sec, wanted->tv_nsec);
    long ns = wanted->tv_nsec, done = ns;
    if (ns && fault_percent && rnd(4) == 0) /* a signal */
        done = rnd((uint32_t)ns);
    now_ns += done;
    if (done == ns)
        return 0;
    *left = (struct timespec){0, ns - done};
    errno = EINTR;
    return -1;
}

#define open(path, flags) fake_open(path, flags)
#define close(fd) fake_close(fd)
#define read(fd, data, size) fake_read(fd, data, size)
#define write(fd, data, size) fake_write(fd, data, size)
#define poll(files, count, ms) fake_poll(files, count, ms)
#define ioctl(fd, request, data) fake_ioctl(fd, request, (void *)(data))
#define clock_gettime(clock, t) fake_clock(clock, t)
#define nanosleep(wanted, left) fake_nanosleep(wanted, left)
#ifndef DRIVER
#define DRIVER "../../v4/native/steelseries.c"
#endif
#include DRIVER
#undef open
#undef close
#undef read
#undef write
#undef poll
#undef ioctl
#undef clock_gettime
#undef nanosleep

/* ---- calls, each checked on return ---- */
enum { HANDLES = 6, OLD = 8, RIGHT = 768 };
static struct klc_device *devices[HANDLES], *old[OLD];

static void begin(void)
{
    calls++, call_steps = call_reports = call_faults = 0;
    frame_begins = 1, reply_good = 0, call_started = now_ns;
}
static void end(void)
{
    int open_files = 0, open_devices = 0;
    for (int i = 0; i < FILES; i++)
        open_files += files[i].open;
    for (int i = 0; i < HANDLES; i++)
        open_devices += devices[i] != NULL;
    CHECK(open_files == open_devices, "K6 %d open files for %d devices", open_files, open_devices);
    CHECK(now_ns - call_started <= 600000000, "K5 the call took %lld ms", (long long)(now_ns - call_started) / 1000000);
}

static int do_open(int slot, const struct identity *identity)
{
    int error = 12345;
    next_identity = identity;
    begin();
    struct klc_device *d = devices[slot] = klc_open("fake", &error);
    end();
    CHECK(identity->good || !d, "K2 accepted %04x:%04x bus %u %s", identity->vendor, identity->product, identity->bus, identity->place);
    CHECK(identity->good || !call_reports, "K2 wrote to a strange device");
    CHECK(d ? error == 0 : error < 0, "open gave %p and error %d", (void *)d, error);
    CHECK(!d || (reply_good && klc_version(d) == reply_version), "K8 opened with version %x without that answer", d ? klc_version(d) : 0);
    CHECK(d || !identity->good || call_faults, "open failed (%d) without a fault", error);
    CHECK(call_reports <= 1, "%ld reports while opening", call_reports);
    refused += !d;
    return error;
}

static int do_frame(struct klc_device *d, const uint8_t *rgb, size_t length)
{
    uint8_t *exact = malloc(length ? length : 1); /* so that one byte too far is seen */
    if (length)
        memcpy(exact, rgb, length);
    begin();
    int result = klc_frame(d, exact, length);
    end();
    if (length != RIGHT)
        CHECK(result == -EINVAL && !call_reports, "K9 frame of %zu bytes gave %d", length, result);
    else if (result == 0) {
        for (int u = 0; u < 256; u++)
            CHECK(!real_key(u) || !memcmp(shown[u], rgb + 3 * u, 3), "K7 frame reported as shown, but key %02x is not", u);
    } else
        CHECK(result < 0 && call_faults, "K7 frame failed (%d) without a fault", result);
    free(exact);
    return result;
}

static int do_release(struct klc_device *d)
{
    begin();
    int result = klc_release(d);
    end();
    CHECK(result == 0 || (result < 0 && call_faults), "K7 release failed (%d) without a fault", result);
    for (int u = 0; u < 256 && !result; u++)
        CHECK(!real_key(u) || (shown[u][0] == GRAY && shown[u][1] == GRAY && shown[u][2] == GRAY), "K7 after release key %02x is not gray", u);
    return result;
}

static void do_close(int slot)
{
    struct klc_device *d = devices[slot];
    begin();
    devices[slot] = NULL;
    klc_close(d);
    end();
    if (d)
        old[rnd(OLD)] = d;
}

/* K9: every function on a closed or NULL handle. */
static void do_closed(struct klc_device *d)
{
    static const uint8_t rgb[RIGHT];
    for (int i = 0; i < HANDLES; i++)
        if (d && devices[i] == d)
            return; /* the driver has given this handle out again */
    begin();
    CHECK(klc_frame(d, rgb, RIGHT) == -EBADF && klc_release(d) == -EBADF && klc_version(d) == -EBADF, "K9 call on a closed device");
    klc_close(d);
    CHECK(!call_steps, "K9 a closed device was used");
    end();
}

/* The gate itself: whatever report is asked for, it passes exactly what legal() passes. */
static void do_gate(void)
{
    uint8_t r[525] = {0};
    const int query = !rnd(4);
    size_t size = query ? 64 : 524;
    if (query)
        r[0] = 0x10;
    else {
        r[0] = 0x0C, r[2] = 0x66;
        const int keys = (int)rnd(66);
        for (int i = 0; i < 130; i++) {
            uint8_t *e = r + 4 + 4 * i;
            e[0] = 0xFF;
            if (i < keys) {
                do e[0] = (uint8_t)rnd(256); while (!real_key(e[0]));
                e[1] = (uint8_t)rnd(256), e[2] = (uint8_t)rnd(256), e[3] = (uint8_t)rnd(256);
            }
        }
    }
    for (uint32_t changes = rnd(3); changes; changes--) { /* none, one or two bytes wrong */
        static const uint8_t KNOWN[] = {0x09, 0x0B, 0x0D, 0x0E, 0x0C, 0x10, 0x00, 0xFF, 0x32, 0x47, 0x48, 0x4A, 0x4B, 0x65, 0x67};
        r[rnd(2) ? rnd(8) : rnd((uint32_t)size)] = rnd(2) ? KNOWN[rnd(sizeof KNOWN)] : (uint8_t)rnd(256);
    }
    if (!rnd(20))
        size = rnd(526);
    if (!size)
        size = 1;
    calls++;
    const int right = !legal(r, size, size == 524), passed = allowed(r, size);
    CHECK(right == passed, "K1 the gate %s %02x %02x %02x %02x of %zu bytes", passed ? "passes" : "stops", r[0], r[1], r[2], r[3], size);
}

static void picture(uint8_t *rgb)
{
    for (int i = 0; i < RIGHT; i++)
        rgb[i] = (uint8_t)(i * 7 + 3);
}

static void known_answers(void)
{
    uint8_t rgb[RIGHT];
    part = "known answers";
    CHECK(!do_open(0, IDENTITIES) && klc_version(devices[0]) == 0x000D, "reply 0d 00 is version 0.13");
    picture(rgb);
    digest = 14695981039346656037ull;
    CHECK(!do_frame(devices[0], rgb, RIGHT) && call_reports == 2, "a first frame is %ld reports", call_reports);
    printf("digest of the fixed picture: %016llx\n", (unsigned long long)digest);
    CHECK(digest == OPENRGB_DIGEST, "K1 the digest is %016llx, OpenRGB's %016llx", (unsigned long long)digest, OPENRGB_DIGEST);
    CHECK(!do_frame(devices[0], rgb, RIGHT) && !call_reports, "an unchanged frame is %ld reports", call_reports);
    rgb[4 * 3]++;
    CHECK(!do_frame(devices[0], rgb, RIGHT) && call_reports == 1, "one changed key is %ld reports", call_reports);
    rgb[0x32 * 3]++;
    CHECK(!do_frame(devices[0], rgb, RIGHT) && !call_reports, "a changed color without a key is %ld reports", call_reports);
    now_ns += 1000000000;
    CHECK(!do_frame(devices[0], rgb, RIGHT) && call_reports == 2, "after a second all is %ld reports", call_reports);
    CHECK(!do_release(devices[0]) && call_reports == 2, "release is %ld reports", call_reports);
    CHECK(!do_release(devices[0]) && call_reports == 2, "a second release is %ld reports", call_reports);
    do_close(0);
    answer_minor = 2, answer_major = 1;
    CHECK(!do_open(0, IDENTITIES) && klc_version(devices[0]) == 0x0102, "reply 02 01 is version 1.2");
    memset(rgb, GRAY, sizeof rgb); /* what is shown already, but the keyboard may have been reset while closed */
    CHECK(!do_frame(devices[0], rgb, RIGHT) && call_reports == 2, "the first frame after opening again is %ld reports", call_reports);
    files[devices[0]->fd].gone = 1;
    now_ns += 1000000000; /* with a still picture unplugging is noticed at the next refresh, */
    CHECK(do_frame(devices[0], rgb, RIGHT) == -ENODEV, "unplugged under a still picture is ENODEV");
    picture(rgb); /* with a new one at once */
    CHECK(do_frame(devices[0], rgb, RIGHT) == -ENODEV && do_release(devices[0]) == -ENODEV, "unplugged is ENODEV");
    do_close(0);
    for (int i = 1; i < IDENTITY_COUNT; i++)
        CHECK(do_open(0, &IDENTITIES[i]) == -ENODEV, "%s is refused", IDENTITIES[i].place);
}

static void silence(void)
{
    part = "silence";
    fault_percent = 100;
    for (int i = 0; i < 2000; i++)
        if (!do_open(0, IDENTITIES))
            do_close(0);
    fault_percent = 0;
}

static void random_calls(long count)
{
    uint8_t rgb[1024];
    part = "random calls";
    for (count += calls; calls < count;) {
        const int slot = (int)rnd(HANDLES);
        struct klc_device *d = devices[slot];
        if (!rnd(1000))
            fault_percent = rnd(2) ? 0 : (int)rnd(30);
        now_ns += rnd(4) ? rnd(30000000) : rnd(2000000000);
        answer_minor = (int)rnd(256), answer_major = (int)rnd(3) + !answer_minor;
        switch (rnd(16)) {
        case 0: if (!d) do_open(slot, rnd(3) ? IDENTITIES : &IDENTITIES[rnd(IDENTITY_COUNT)]); break;
        case 1: if (!rnd(4)) do_close(slot); break;
        case 2: do_closed(rnd(4) ? old[rnd(OLD)] : NULL); break;
        case 3: if (d) do_release(d); break;
        case 4: if (d && !rnd(20)) files[d->fd].gone ^= 1; break;
        case 5: if (d) do_frame(d, rgb, rnd(2) ? rnd(1025) : RIGHT + rnd(3) - 1); break;
        case 6: begin(); CHECK(!d || (klc_frame(d, NULL, RIGHT) == -EINVAL && !call_reports), "K9 frame NULL"); end(); break;
        case 7: case 8: case 9: case 10: if (d) {
            if (rnd(2)) picture(rgb);
            else for (int j = 0; j < RIGHT; j++) rgb[j] = (uint8_t)rnd(256);
            for (int again = (int)rnd(3); again >= 0; again--) {
                do_frame(d, rgb, RIGHT);
                rgb[rnd(RIGHT)] ^= 1;
            }
            break;
        } /* fallthrough */
        default: do_gate();
        }
    }
    fault_percent = 0;
    for (int slot = 0; slot < HANDLES; slot++)
        do_close(slot);
}

static void *worker(void *d)
{
    uint8_t rgb[RIGHT];
    for (int i = 0; i < 3000; i++) {
        memset(rgb, i, sizeof rgb);
        int result = i % 50 ? klc_frame(d, rgb, RIGHT) : klc_release(d);
        CHECK(result == 0 && klc_version(d) > 0, "K10 a shared keyboard gave %d", result);
    }
    return NULL;
}

static void shared(void)
{
    pthread_t workers[4];
    part = "four threads";
    do_open(0, IDENTITIES);
    threads = 1, frame_begins = 0;
    for (int i = 0; i < 4; i++)
        pthread_create(&workers[i], NULL, worker, devices[0]);
    for (int i = 0; i < 4; i++)
        pthread_join(workers[i], NULL);
    threads = 0;
    do_close(0);
}

int main(int count, char **arguments)
{
    const long wanted = count > 1 ? atol(arguments[1]) : 1000000;
    seed = state = count > 2 ? strtoull(arguments[2], NULL, 10) : 1;
    setvbuf(stdout, NULL, _IOLBF, 0);
    int keys = 0;
    for (int u = 0; u < 256; u++)
        keys += real_key(u);
    CHECK(keys == 99, "%d keys, but the photo shows 99", keys);
    known_answers();
    silence();
    random_calls(wanted);
    shared();
    CHECK(calls >= wanted && reports > wanted / 20 && faults > 100 && refused > 100, "too little was tried: %ld calls", calls);
    while (closed) { /* the driver keeps them on purpose; only the leak check needs them gone */
        struct klc_device *next = closed->next;
        free(closed);
        closed = next;
    }
    printf("PASS  attack: %ld calls, %ld reports, %ld opens refused, %ld faults injected\n", calls, reports, refused, faults);
    return 0;
}
