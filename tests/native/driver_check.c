/*
 * Attacks the real light driver (v4/native/v4hid.c, included below) with a scripted device.
 * Run it with tests/native/driver_check.sh. It never opens a file under /dev: open, close, ioctl and both
 * clock calls of the driver are replaced, and time is simulated.
 *
 * Pass criteria, written before the first run. Any miss ends the run with exit code 1.
 *  After every single report that leaves the driver:
 *   P1  it is on the allow-list of legal() below, which is written from OpenRazer's source
 *       (razerchromacommon.c, razercommon.h) with plain numbers and shares nothing with the driver:
 *       storage byte 0, right device, transaction, sizes, zero padding, checksum
 *   P2  the open file is a Razer BlackWidow V4 or Goliathus, over USB, on its lighting interface
 *   P3  apart from the version query, the device has given a good version answer on this open file
 *   P4  at least 0.6 ms have passed since the last report to it, and 15 ms since the last frame began
 *  After every call:
 *   P5  no more than 40 ioctls were made (no endless loop), and none on a closed file
 *   P6  the number of open files equals the number of open devices (no leak, no double close)
 *   P7  a frame that reports success is exactly what the simulated device shows, and with no
 *       injected fault a legal frame always succeeds
 *   P8  a version or status is returned only if a complete, matching reply carried it
 *   S1  a serial number is returned only if a complete, matching reply carried exactly it, and only
 *       letters and digits: 22 at most, never empty (added with v4_serial, before its first run)
 *   P9  wrong lengths, NULL and closed handles give an error and no report
 *  In total: P10  at least 1000000 random calls, no finding from the address and undefined
 *  behaviour sanitizers, and one call at a time on a device shared by four threads.
 *  Known answers: the version reply 01 04 reads as 0x0104, and a first frame is 10 reports
 *  (query, 8 rows, show). driver_check.sh also breaks the driver on purpose; every break must fail.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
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

/* ---- the simulated devices ---- */
struct identity { unsigned bus; uint16_t vendor, product; const char *place; int good; };
#define LONG "usb-0000:00:14.0-1.2.3.4.5.6.7.8.9.10.11.12.13.14.15.16.17.18.19.20/usb-0000:00:14.0-1.2.3.4.5.6.7.8.9"
static const struct identity IDENTITIES[] = {
    {3, 0x1532, 0x0287, "usb-0000:00:14.0-6/input3", 1},
    {3, 0x1532, 0x0C02, "usb-0000:00:14.0-7/input0", 1},
    {3, 0x1532, 0x0287, "usb-0000:00:14.0-6/input0", 0}, /* the interface that types */
    {3, 0x1532, 0x0287, "usb-0000:00:14.0-6/input13", 0},
    {3, 0x1532, 0x0287, "usb-0000:00:14.0-6/input3/input0", 0},
    {3, 0x1532, 0x0287, "usb-0000:00:14.0-6/input33", 0},
    {3, 0x1532, 0x0287, "input3", 0},
    {3, 0x1532, 0x0287, "", 0},
    {3, 0x1532, 0x0287, LONG LONG LONG "/input3", 0}, /* cut off by the kernel, with no final NUL */
    {3, 0x1532, 0x0C02, "usb-0000:00:14.0-7/input3", 0},
    {3, 0x1532, 0x0221, "usb-0000:00:14.0-6/input3", 0},
    {3, 0x046D, 0x0287, "usb-0000:00:14.0-6/input3", 0},
    {5, 0x1532, 0x0287, "usb-0000:00:14.0-6/input3", 0}, /* same numbers, but over Bluetooth */
};
enum { IDENTITY_COUNT = sizeof IDENTITIES / sizeof *IDENTITIES, FILES = 24 };

struct file {
    const struct identity *is;
    int open, gone, trusted, effect;
    int64_t last_report, last_frame;
    uint8_t last[90], sent[8][69], shown[8][69];
};
static struct file files[FILES];
static const struct identity *next_identity;
static int64_t now_ns = 100000000000;
static int fault_percent, only_fault;       /* only_fault: force one kind, 0 = any */
static long call_ioctls, call_reports, call_faults;
static int frame_begins;                    /* the next report is the first of a frame */
static int reply_complete, reply_good, reply_status, reply_version, serial_good;
static char reply_serial[23];
static atomic_int inside;
static int threads;

static int fault(void) { return fault_percent && (int)rnd(100) < fault_percent; }
static int failed(int error) { faults++, call_faults++; errno = error; return -1; }
static int any_error(void)
{
    static const int ERRORS[] = {ENODEV, EPIPE, ETIMEDOUT, EINTR, EIO, ENOMEM, EPROTO, EOVERFLOW};
    return failed(ERRORS[rnd(sizeof ERRORS / sizeof *ERRORS)]);
}

/* P1, from OpenRazer's source. Returns NULL if the report is legal, or what is wrong with it. */
static const char *legal(uint16_t product, const uint8_t *r)
{
    const int keyboard = product == 0x0287;
    int end, sum = 0;
    if (r[0] != 0) return "status byte";
    if (r[2] || r[3] || r[4] || r[89]) return "header or reserved byte";
    if (r[6] == 0x00 && r[7] == 0x81) {
        if (r[1] != (keyboard ? 0xFF : 0x3F) || r[5] != 2) return "version query header";
        end = 8;
    } else if (r[6] == 0x00 && r[7] == 0x82) { /* get_serial in razerkbd_driver.c and razeraccessory_driver.c */
        if (r[1] != 0xFF || r[5] != 0x16) return "serial query header";
        end = 8;
    } else if (r[6] == 0x0F && (r[7] == 0x02 || r[7] == 0x03)) {
        if (r[8] != 0) return "STORAGE BYTE: this would write to flash";
        if (r[1] != (keyboard ? 0x1F : 0x3F)) return "transaction";
        if (r[7] == 0x03) {
            if (r[5] != 0x47) return "frame size";
            if (r[9] || r[11]) return "frame region";
            if (r[10] > (keyboard ? 7 : 0)) return "row";
            if (r[12] != (keyboard ? 22 : 0)) return "last column";
            end = keyboard ? 13 + 69 : 13 + 3;
        } else {
            if (r[10] == 0x08 ? r[9] != 0 || r[5] != 0x0C
                              : r[10] != 0x03 || r[9] != (keyboard ? 5 : 0) || r[5] != 0x06) return "effect";
            end = 11;
        }
    } else
        return "command";
    for (int i = end; i < 88; i++)
        if (r[i]) return "bytes after the data";
    for (int i = 2; i < 88; i++)
        sum ^= r[i];
    return sum == r[88] ? NULL : "checksum";
}

static int device_set(struct file *f, size_t size, const uint8_t *data)
{
    CHECK(size == 91 && data[0] == 0, "report of %zu bytes, number %d", size, data[0]);
    const uint8_t *r = data + 1;
    CHECK(f->is->good, "P2 wrote to %04x:%04x %s", f->is->vendor, f->is->product, f->is->place);
    const char *wrong = legal(f->is->product, r);
    CHECK(!wrong, "P1 illegal report, %s: size %02x class %02x command %02x arguments %02x %02x %02x %02x %02x",
          wrong, r[5], r[6], r[7], r[8], r[9], r[10], r[11], r[12]);
    CHECK(f->trusted || r[7] == 0x81, "P3 wrote before a version answer");
    CHECK(now_ns - f->last_report >= 600000, "P4 %lld ns after the last report", (long long)(now_ns - f->last_report));
    if (frame_begins) {
        CHECK(now_ns - f->last_frame >= 15000000, "P4 %lld ns after the last frame", (long long)(now_ns - f->last_frame));
        f->last_frame = now_ns;
        frame_begins = 0;
    }
    reports++, call_reports++;
    int result = 91;
    if (f->gone)
        result = failed(ENODEV);
    else if (fault()) {
        if (rnd(3) == 0 && only_fault != 1)
            result = (int)rnd(91), faults++, call_faults++; /* cut short */
        else
            result = any_error();
        if (rnd(2) || result >= 0) /* a failed transfer may or may not have arrived */
            goto lost;
    }
    if (!f->gone) {
        memcpy(f->last, r, 90);
        if (r[7] == 0x03)
            memcpy(f->sent[r[10]], r + 13, f->is->product == 0x0287 ? 69 : 3);
        if (r[7] == 0x02 && (f->effect = r[10]) == 0x08)
            memcpy(f->shown, f->sent, sizeof f->sent);
    }
lost:
    now_ns += rnd(1000000);
    f->last_report = now_ns;
    return result;
}

static int device_get(struct file *f, size_t size, uint8_t *data)
{
    uint8_t reply[91] = {0}, *r = reply + 1;
    int length = 91;
    CHECK(size == 91 && data[0] == 0, "asked for %zu bytes, number %d", size, data[0]);
    now_ns += rnd(1000000);
    reply_complete = reply_good = serial_good = 0;
    if (f->gone)
        return failed(ENODEV);
    memcpy(r, f->last, 90);
    r[0] = 2;
    if (r[6] == 0 && r[7] == 0x81)
        r[8] = 1, r[9] = 4;
    if (r[6] == 0 && r[7] == 0x82)
        memcpy(r + 8, "PM0123456789XyZ", 15);
    if (fault()) {
        faults++, call_faults++;
        switch (only_fault ? only_fault : 1 + (int)rnd(9)) {
        case 1: return any_error();
        case 2: length = (int)rnd(91); break;                     /* a short reply that looks fine */
        case 3: r[0] = 1; break;                                  /* busy */
        case 4: r[0] = (uint8_t)rnd(256); break;
        case 5: r[2 + rnd(2)] = (uint8_t)(1 + rnd(255)); break;   /* one part of a longer answer */
        case 6: r[6] = 0x0F, r[7] = 0x03; break;                  /* the reply to an earlier frame */
        case 7: for (int i = 0; i < 90; i++) r[i] = (uint8_t)rnd(256); break;
        case 8: r[0] = 2, r[6] = 0, r[7] = (uint8_t)rnd(256), r[8] = (uint8_t)rnd(256); break;
        case 9: r[8 + rnd(23)] = (uint8_t)rnd(256); break;        /* a good answer with odd content */
        }
    }
    memcpy(data, reply, (size_t)length);
    reply_complete = length == 91;
    reply_status = r[0];
    reply_good = reply_complete && r[0] == 2 && !r[2] && !r[3] && !r[6] && r[7] == 0x81;
    reply_version = r[8] * 256 + r[9];
    memcpy(reply_serial, r + 8, 22);
    serial_good = reply_complete && r[0] == 2 && !r[2] && !r[3] && !r[6] && r[7] == 0x82 && reply_serial[0];
    for (const char *c = reply_serial; *c; c++)
        serial_good &= strchr("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", *c) != NULL;
    f->trusted |= reply_good;
    return length;
}

static int fake_ioctl(int fd, unsigned long request, void *data)
{
    CHECK(!atomic_exchange(&inside, 1), "P10 two threads talk to the device at once");
    if (threads)
        sched_yield();
    CHECK(fd >= 0 && fd < FILES && files[fd].open, "P5 ioctl on file %d, which is not open", fd);
    CHECK(threads || ++call_ioctls <= 40, "P5 more than 40 ioctls in one call");
    struct file *f = &files[fd];
    const size_t size = _IOC_SIZE(request);
    int result = -1;
    CHECK(_IOC_TYPE(request) == 'H', "unknown ioctl %lx", request);
    switch (_IOC_NR(request)) {
    case 0x03:
        CHECK(request == HIDIOCGRAWINFO, "unknown ioctl %lx", request);
        if (fault())
            result = any_error();
        else {
            *(struct hidraw_devinfo *)data = (struct hidraw_devinfo){f->is->bus, (int16_t)f->is->vendor, (int16_t)f->is->product};
            result = 0;
        }
        break;
    case 0x05: { /* like hidraw_ioctl(): cut to size, then without a final NUL */
        size_t length = strlen(f->is->place) + 1;
        if (length > size)
            length = size;
        if (fault())
            result = any_error();
        else
            memcpy(data, f->is->place, length), result = (int)length;
        break;
    }
    case 0x06: result = device_set(f, size, data); break;
    case 0x07: result = device_get(f, size, data); break;
    default: FAIL("unknown ioctl %lx", request);
    }
    atomic_store(&inside, 0);
    return result;
}

static int fake_open(const char *path, int flags)
{
    CHECK(!strcmp(path, "fake"), "opened %s", path);
    CHECK((flags & O_ACCMODE) == O_RDWR && flags & O_CLOEXEC, "open flags %x", flags);
    if (fault())
        return any_error();
    for (int fd = 0; fd < FILES; fd++) /* the lowest free number, as in the kernel */
        if (!files[fd].open) {
            files[fd] = (struct file){.is = next_identity, .open = 1, .last_report = now_ns - 1000000000, .last_frame = now_ns - 1000000000};
            return fd;
        }
    return failed(EMFILE);
}

static int fake_close(int fd)
{
    CHECK(fd >= 0 && fd < FILES && files[fd].open, "P6 closed file %d, which is not open", fd);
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
    CHECK(wanted->tv_sec == 0 && wanted->tv_nsec >= 0 && wanted->tv_nsec <= 15000000, "sleeps %ld s %ld ns", (long)wanted->tv_sec, wanted->tv_nsec);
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
#define ioctl(fd, request, data) fake_ioctl(fd, request, data)
#define clock_gettime(clock, t) fake_clock(clock, t)
#define nanosleep(wanted, left) fake_nanosleep(wanted, left)
#ifndef DRIVER
#define DRIVER "../../v4/native/v4hid.c"
#endif
#include DRIVER
#undef open
#undef close
#undef ioctl
#undef clock_gettime
#undef nanosleep

/* ---- calls, each checked on return ---- */
enum { HANDLES = 6, OLD = 8 };
static struct v4_device *devices[HANDLES], *old[OLD];

static void begin(void) { calls++, call_ioctls = call_reports = call_faults = 0, frame_begins = 0; }
static void end(void)
{
    int open_files = 0, open_devices = 0;
    for (int i = 0; i < FILES; i++)
        open_files += files[i].open;
    for (int i = 0; i < HANDLES; i++)
        open_devices += devices[i] != NULL;
    CHECK(open_files == open_devices, "P6 %d open files for %d devices", open_files, open_devices);
}
static struct file *file_of(const struct v4_device *d) { return &files[d->fd]; }

static int do_open(int slot, const struct identity *identity)
{
    int error = 12345;
    next_identity = identity;
    begin();
    struct v4_device *d = devices[slot] = v4_open("fake", &error);
    end();
    CHECK(identity->good || !d, "P2 accepted %04x:%04x bus %u %s", identity->vendor, identity->product, identity->bus, identity->place);
    CHECK(identity->good || !call_reports, "P2 wrote to a strange device");
    CHECK(d ? error == 0 : error < 0, "open gave %p and error %d", (void *)d, error);
    CHECK(!d || reply_good, "P8 opened without a good version answer");
    CHECK(d || !identity->good || call_faults, "open failed (%d) without a fault", error);
    CHECK(call_reports <= 1, "%ld reports while opening", call_reports);
    if (!d)
        refused++;
    return error;
}

static int do_frame(struct v4_device *d, const uint8_t *rgb, size_t length)
{
    const struct file *f = file_of(d);
    const int keyboard = f->is->product == 0x0287;
    const size_t right = keyboard ? 552 : 3, width = keyboard ? 69 : 3;
    uint8_t *exact = malloc(length ? length : 1); /* so that one byte too far is seen */
    if (length)
        memcpy(exact, rgb, length);
    begin();
    frame_begins = 1;
    int result = v4_frame(d, exact, length);
    end();
    if (length != right)
        CHECK(result == -EINVAL && !call_reports, "P9 frame of %zu bytes gave %d", length, result);
    else if (result == 0) {
        CHECK(f->effect == 8, "P7 frame reported as shown, but the effect is %d", f->effect);
        for (size_t row = 0; row < right / width; row++)
            CHECK(!memcmp(f->shown[row], rgb + row * width, width), "P7 frame reported as shown, but row %zu is not", row);
    } else
        CHECK(result < 0 && call_faults, "P7 frame failed (%d) without a fault", result);
    free(exact);
    return result;
}

static int do_version(struct v4_device *d)
{
    begin();
    reply_good = 0;
    int result = v4_version(d);
    end();
    CHECK(result < 0 ? call_faults > 0 : reply_good && result == reply_version, "P8 version %d, good reply %d", result, reply_good);
    return result;
}

static int do_serial(struct v4_device *d)
{
    char *text = malloc(23); /* exactly the promised size, so the sanitizer sees any more */
    begin();
    serial_good = 0;
    int result = v4_serial(d, text);
    end();
    CHECK(result < 0 ? call_faults > 0 : serial_good && !strcmp(text, reply_serial), "S1 serial %d, good reply %d", result, serial_good);
    free(text);
    return result;
}

static int do_status(struct v4_device *d)
{
    begin();
    reply_complete = 0;
    int result = v4_status(d);
    end();
    CHECK(result < 0 ? call_faults > 0 : reply_complete && result == reply_status, "P8 status %d, complete reply %d", result, reply_complete);
    return result;
}

static int do_release(struct v4_device *d)
{
    begin();
    int result = v4_release(d);
    end();
    CHECK(result < 0 ? call_faults > 0 : file_of(d)->effect == 3, "P7 release gave %d, effect %d", result, file_of(d)->effect);
    return result;
}

static void do_close(int slot)
{
    struct v4_device *d = devices[slot];
    begin();
    devices[slot] = NULL;
    v4_close(d);
    end();
    if (d)
        old[rnd(OLD)] = d;
}

/* P9: every function on a closed or NULL handle. */
static void do_closed(struct v4_device *d)
{
    static const uint8_t rgb[552];
    for (int i = 0; i < HANDLES; i++)
        if (d && devices[i] == d)
            return; /* the driver has given this handle out again */
    begin();
    CHECK(v4_frame(d, rgb, 552) == -EBADF && v4_frame(d, rgb, 3) == -EBADF, "P9 frame on a closed device");
    char text[23];
    CHECK(v4_serial(d, text) == -EBADF, "P9 serial on a closed device");
    CHECK(v4_release(d) == -EBADF && v4_version(d) == -EBADF && v4_status(d) == -EBADF, "P9 call on a closed device");
    v4_close(d);
    CHECK(!call_ioctls, "P9 a closed device was used");
    end();
}

/* The gate itself: whatever is asked of send_report, it passes exactly what legal() passes. */
static void do_gate(struct v4_device *d)
{
    static const uint8_t COMMANDS[][3] = {{0x0F, 0x03, 0x47}, {0x0F, 0x02, 0x0C}, {0x0F, 0x02, 0x06}, {0x00, 0x81, 0x02}, {0x00, 0x82, 0x16}};
    const int keyboard = file_of(d)->is->product == 0x0287;
    const uint8_t *base = COMMANDS[rnd(5)];
    uint8_t command[3] = {base[0], base[1], base[2]}, r[90] = {0};
    size_t count = command[1] == 0x81 || command[1] == 0x82 ? 0 : command[1] == 0x02 ? 3 : keyboard ? 74 : 8;
    uint8_t arguments[256] = {0};
    if (command[1] == 0x03) {
        arguments[2] = (uint8_t)rnd(keyboard ? 8 : 1);
        arguments[4] = keyboard ? 22 : 0;
        for (size_t i = 5; i < count; i++)
            arguments[i] = (uint8_t)rnd(256);
    } else if (command[1] == 0x02) {
        arguments[2] = command[2] == 0x0C ? 8 : 3;
        arguments[1] = arguments[2] == 3 && keyboard ? 5 : 0;
    }
    for (uint32_t changes = rnd(3); changes; changes--) /* none, one or two bytes wrong */
        switch (rnd(4)) {
        case 0: command[rnd(3)] = (uint8_t)rnd(256); break;
        case 1: arguments[rnd(6)] = (uint8_t)rnd(rnd(2) ? 256 : 10); break;
        case 2: count = rnd(rnd(4) ? 81 : 257); break;
        case 3: arguments[rnd(80)] = (uint8_t)rnd(256); break;
        }
    r[1] = command[1] == 0x82 ? 0xFF : command[1] == 0x81 ? (keyboard ? 0xFF : 0x3F) : keyboard ? 0x1F : 0x3F;
    r[5] = command[2], r[6] = command[0], r[7] = command[1];
    memcpy(r + 8, arguments, count < 80 ? count : 80);
    for (int i = 2; i < 88; i++)
        r[88] ^= r[i];
    const int expected = count <= 80 && !legal(file_of(d)->is->product, r);
    uint8_t *exact = malloc(count ? count : 1);
    memcpy(exact, arguments, count);
    begin();
    int result = send_report(d, command[0], command[1], command[2], exact, count);
    end();
    CHECK(call_reports == expected, "P1 the gate %s a report: %02x %02x size %02x, %zu arguments",
          expected ? "refused a legal" : "passed an illegal", command[0], command[1], command[2], count);
    CHECK(expected || result == -EPERM || result == -EINVAL, "gate gave %d", result);
    free(exact);
    d->drawn = 0; /* the device no longer shows what the driver remembers */
}

/* ---- targeted cases, one for each way it could go wrong ---- */
static void targeted(void)
{
    uint8_t rgb[600];
    for (size_t i = 0; i < sizeof rgb; i++)
        rgb[i] = (uint8_t)(i * 7 + 1);

    part = "identity";
    for (int i = 0; i < IDENTITY_COUNT; i++) {
        do_open(0, &IDENTITIES[i]);
        do_close(0);
    }

    part = "version answer"; /* every bad kind of answer, always: the driver must refuse and stay silent */
    fault_percent = 0;
    for (int product = 0; product < 2; product++)
        for (int kind = 1; kind <= 7; kind++)
            for (int again = 0; again < 200; again++) {
                /* faults hit only the reply: open the device by hand, then ask for its version */
                CHECK(do_open(0, &IDENTITIES[product]) == 0, "a good device was refused");
                begin();
                CHECK(send_report(devices[0], 0, 0x81, 2, NULL, 0) == 0, "query failed");
                uint8_t in[91];
                fault_percent = 100, only_fault = kind;
                int status = read_reply(devices[0], in);
                fault_percent = 0, only_fault = 0;
                end();
                if (kind == 1 || kind == 2)
                    CHECK(status < 0, "P8 kind %d read as status %d", kind, status);
                if (kind == 3)
                    CHECK(status == -ETIMEDOUT && call_ioctls == 21, "busy gave %d after %ld ioctls", status, call_ioctls);
                do_close(0);
            }
    CHECK(do_open(0, &IDENTITIES[0]) == 0 && do_version(devices[0]) == 0x0104, "known version 01 04");
    CHECK(do_status(devices[0]) == 2, "known status 2");
    char text[23];
    CHECK(do_serial(devices[0]) == 0 && !v4_serial(devices[0], text) && !strcmp(text, "PM0123456789XyZ"), "S1 known serial");

    part = "frames";
    const long before = reports;
    CHECK(do_frame(devices[0], rgb, 552) == 0 && reports - before == 9, "first frame: %ld reports", reports - before);
    CHECK(do_frame(devices[0], rgb, 552) == 0 && call_reports == 0, "same frame: %ld reports", call_reports);
    rgb[551] ^= 1;
    CHECK(do_frame(devices[0], rgb, 552) == 0 && call_reports == 2, "one new row: %ld reports", call_reports);
    now_ns += 1000000000;
    file_of(devices[0])->effect = 1; /* somebody pressed an Fn key */
    CHECK(do_frame(devices[0], rgb, 552) == 0 && call_reports == 9, "refresh: %ld reports", call_reports);
    for (size_t length = 0; length < sizeof rgb; length++)
        if (length != 552)
            do_frame(devices[0], rgb, length);
    begin();
    CHECK(v4_frame(devices[0], NULL, 552) == -EINVAL && !call_reports, "P9 NULL colors");
    CHECK(do_open(1, &IDENTITIES[1]) == 0 && do_frame(devices[1], rgb, 3) == 0 && call_reports == 2, "pad frame");
    do_frame(devices[1], rgb, 552);
    CHECK(do_release(devices[1]) == 0 && do_frame(devices[1], rgb, 3) == 0, "frame straight after a release");

    part = "unplug at every report";
    for (int at = 0; at < 9; at++)
        for (int kind = 0; kind < 3; kind++) {
            struct v4_device *d = devices[0];
            struct file *f = file_of(d);
            do_release(d);
            begin();
            /* rows go out by hand up to the point where the plug is pulled */
            uint8_t arguments[74] = {0};
            for (int row = 0; row < at && row < 8; row++) {
                arguments[2] = (uint8_t)row, arguments[4] = 22;
                memcpy(arguments + 5, rgb + row * 69, 69);
                CHECK(send_report(d, 0x0F, 3, 0x47, arguments, 74) == 0, "row %d", row);
            }
            f->gone = 1;
            CHECK(do_frame(d, rgb, 552) == -ENODEV && call_reports == 1, "went on after an unplug");
            CHECK(do_frame(d, rgb, 552) == -ENODEV && call_reports == 1, "retry after an unplug");
            CHECK(do_release(d) == -ENODEV && do_version(d) == -ENODEV && do_status(d) == -ENODEV, "calls after an unplug");
            if (kind) { /* the same open file comes back: only in this simulation, but it must resend */
                f->gone = 0;
                CHECK(do_frame(d, rgb, 552) == 0 && call_reports == 9, "P7 full resend, not %ld", call_reports);
            } else {
                do_close(0);
                CHECK(do_open(0, &IDENTITIES[0]) == 0, "replug");
            }
        }

    part = "closed handles"; /* what outputs.Direct.close() does if SIGTERM lands inside release() */
    struct v4_device *first = devices[0], *second = devices[1];
    do_close(0), do_close(1);
    do_closed(first), do_closed(second), do_closed(first), do_closed(NULL);
    CHECK(do_open(0, &IDENTITIES[0]) == 0, "open after closing twice");
    CHECK(do_open(1, &IDENTITIES[1]) == 0 && devices[0] != devices[1], "two devices share one handle");
    do_close(0), do_close(1);
}

/* ---- one device, four threads, closed while in use ---- */
static struct v4_device *shared;
static atomic_int stop, busy_threads;
static void *worker(void *number)
{
    static const uint8_t rgb[552];
    int started = 0;
    for (int closed_calls = 0; closed_calls < 100;) {
        int result = v4_frame(shared, rgb, 552);
        if (result != -EBADF)
            result = number ? v4_version(shared) : v4_release(shared);
        if (result != -EBADF)
            result = v4_status(shared);
        if (result != -EBADF && !started++)
            busy_threads++;
        CHECK(result >= 0 || result == -EBADF || result == -EPROTO, "thread got %d", result);
        CHECK(result != -EBADF || stop, "device closed too early");
        closed_calls += result == -EBADF;
    }
    return NULL;
}

static void parallel(void)
{
    part = "threads";
    pthread_t thread[4];
    for (int round = 0; round < 50; round++) {
        CHECK(do_open(0, &IDENTITIES[0]) == 0, "open");
        shared = devices[0];
        stop = busy_threads = 0;
        threads = 1;
        for (intptr_t i = 0; i < 4; i++)
            CHECK(!pthread_create(&thread[i], NULL, worker, (void *)i), "no thread");
        while (busy_threads < 4) /* close it only once all of them are using it */
            sched_yield();
        stop = 1;
        v4_close(shared);
        for (int i = 0; i < 4; i++)
            pthread_join(thread[i], NULL);
        devices[0] = NULL;
        threads = 0;
        end();
    }
}

int main(int count, char **values)
{
    const long wanted = count > 1 ? atol(values[1]) : 1000000;
    state = seed = count > 2 ? strtoull(values[2], NULL, 0) | 1 : 1;
    alarm(50);
    targeted();
    const long first = calls, first_reports = reports;
    part = "random";
    static uint8_t pictures[HANDLES][552];
    long kinds[8] = {0}, shown = 0;
    while (calls - first < wanted) {
        const int slot = (int)rnd(HANDLES);
        struct v4_device *d = devices[slot];
        if (calls % 64 == 0) /* calm, bad and hopeless times */
            fault_percent = (int[]){0, 0, 2, 10, 50, 100}[rnd(6)];
        if (rnd(200) == 0)
            now_ns += rnd(2000000000);
        if (!d) {
            kinds[0]++;
            do_open(slot, &IDENTITIES[rnd(2) ? rnd(2) : rnd(IDENTITY_COUNT)]);
            continue;
        }
        if (rnd(500) == 0)
            file_of(d)->gone = !file_of(d)->gone;
        const uint32_t what = rnd(100);
        if (what < 45) {
            const size_t right = file_of(d)->is->product == 0x0287 ? 552 : 3;
            for (uint32_t changes = rnd(4); changes; changes--)
                pictures[slot][rnd((uint32_t)right)] = (uint8_t)rnd(256);
            kinds[1]++;
            shown += do_frame(d, pictures[slot], rnd(20) ? right : rnd(553)) == 0;
        } else if (what < 70)
            kinds[2]++, do_gate(d);
        else if (what < 78)
            kinds[3]++, rnd(2) ? do_version(d) : do_serial(d);
        else if (what < 84)
            kinds[4]++, do_status(d);
        else if (what < 90)
            kinds[5]++, do_release(d);
        else if (what < 96)
            kinds[6]++, do_closed(rnd(8) ? old[rnd(OLD)] : NULL);
        else
            kinds[7]++, do_close(slot);
    }
    const long random_calls = calls - first;
    CHECK(shown > wanted / 20 && kinds[0] > wanted / 100 && refused > wanted / 200 && faults > wanted / 20,
          "the random run was too tame: %ld frames shown, %ld refused opens, %ld faults", shown, refused, faults);
    for (int i = 0; i < HANDLES; i++)
        do_close(i);
    fault_percent = 0;
    parallel();
    printf("PASS  %ld random calls, seed %llu: %ld opens (%ld refused), %ld frames (%ld shown), %ld gate, %ld version and serial, %ld status,\n"
           "      %ld release, %ld on closed handles, %ld close; %ld reports, all legal; %ld injected faults; 4 threads\n",
           random_calls, (unsigned long long)seed, kinds[0], refused, kinds[1], shown, kinds[2], kinds[3], kinds[4], kinds[5], kinds[6], kinds[7],
           reports - first_reports, faults);
    return 0;
}
