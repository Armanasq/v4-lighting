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
 *  S2   v4_layout returns the first byte of a good answer, and never asks the mousepad (added with it)
 *   P9  wrong lengths, NULL and closed handles give an error and no report
 *   P11 a setting that reports success has the asked value in the device, and one that was only
 *       accepted, refused, unsupported or unanswered gives its own error, never success
 *   P12 a v4_release that reports success has put back every setting as it was before the first
 *       change, apart from those the caller asked to keep; one that can't be read is not written
 *   P13 two changes of one setting are 50 ms apart (polling rate 1 s), or nothing is sent
 *  Of the gate allowed() alone, without chance:
 *   P14 for every legal report, and that report with any one byte changed to any value, it
 *       passes exactly what legal() passes; one device's reports are judged as the other's too;
 *       and with any class, any command and any storage byte other than 0 nothing passes at all.
 *       While an effect is stored, the same holds with storage byte 1, and nothing but an effect passes
 *   P16 v4_store_effect sends one report or none, never a second one by itself, and none within a second of the last one; the
 *       storage byte is 1 in no other call. After it v4_release sends that effect with storage byte 0
 *  Against OpenRazer's own C code (driver_check.sh, OPENRAZER_SRC):
 *   P15 every effect with every option, every setting with every value and every read is
 *       byte for byte OpenRazer's report, except that OpenRazer's storage byte is 1 where ours
 *       is 0, and the checksum that follows from it. Where OpenRazer itself uses 0 (light
 *       frames, polling rate, writing the macro light effect) all 90 bytes are the same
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
#include <sys/file.h>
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
    {3, 0x1532, 0x0220, "usb-0000:00:14.0-6/input3", 0},
    {3, 0x046D, 0x0287, "usb-0000:00:14.0-6/input3", 0},
    {5, 0x1532, 0x0287, "usb-0000:00:14.0-6/input3", 0}, /* same numbers, but over Bluetooth */
};
enum { IDENTITY_COUNT = sizeof IDENTITIES / sizeof *IDENTITIES, FILES = 24 };

enum { BRIGHT, GAME, MACRO, BLINK, POLL, KINDS };
struct file {
    const struct identity *is;
    int open, gone, trusted, effect;
    int64_t last_report, last_frame;
    uint8_t last[90], previous[90], sent[8][69], shown[8][69];
    uint8_t value[KINDS];       /* the settings in the device */
    int before[KINDS], kept;    /* what a release must put back, or -1; an effect to leave running */
    int64_t changed[KINDS + 2]; /* the last two: an effect, and one to store */
    int assumed;                /* the brightness and 1 that a device which can't be read was to keep, after an unclear answer */
    int rest;                   /* the effect that a release brings and 1, once one was stored */
    int lied[KINDS];            /* told a wrong but possible value: no driver can notice that */
    int deaf;                   /* accepts settings and ignores them */
};
static struct file files[FILES];
static const struct identity *next_identity;
static int64_t now_ns = 100000000000;
static int fault_percent, only_fault;       /* only_fault: force one kind, 0 = any */
static long call_ioctls, call_sets, call_reports, call_faults;
static int frame_begins;                    /* the next report is the first of a frame */
static int reply_complete, reply_good, reply_status, reply_version, serial_good, layout_good;
static char reply_serial[23];
static atomic_int inside;
static int threads;
static int faults_on_replies_only, gone_after = -1; /* unplug before this report of a call */

static int fault(void) { return fault_percent && (int)rnd(100) < fault_percent; }
static int failed(int error) { faults++, call_faults++; errno = error; return -1; }
static int any_error(void)
{
    static const int ERRORS[] = {ENODEV, EPIPE, ETIMEDOUT, EINTR, EIO, ENOMEM, EPROTO, EOVERFLOW};
    return failed(ERRORS[rnd(sizeof ERRORS / sizeof *ERRORS)]);
}

/* Which setting a report is about, from OpenRazer's razer_attr_* functions for 0x0287 and 0x0C02. */
static int setting_of(uint16_t product, const uint8_t *r, int *write)
{
    const int keyboard = product == 0x0287, key = r[6] << 8 | r[7];
    *write = r[7] < 0x80;
    if (keyboard && r[1] == 0x1F && (key == 0x0040 || key == 0x00C0)) return POLL;
    if (key == 0x0F04 || (keyboard && key == 0x0F84))
        return r[1] == (keyboard ? 0x1F : 0x3F) && r[9] == (keyboard ? 5 : 0) ? BRIGHT : -1;
    if (!keyboard) return -1;
    if (r[1] == 0xFF && (key == 0x0300 || key == 0x0380)) return r[9] == 8 ? GAME : r[9] == 7 ? MACRO : -1;
    if (((r[1] == 0x1F && key == 0x0302) || (r[1] == 0xFF && key == 0x0382)) && r[9] == 7) return BLINK;
    return -1;
}

/* P1, from OpenRazer's source. Returns NULL if the report is legal, or what is wrong with it. */
static int storing; /* 1 while v4_store_effect runs: then nothing but an effect of the device itself, with storage byte 1, may go out */
static const char *legal_when(uint16_t product, const uint8_t *r, int store)
{
    const int keyboard = product == 0x0287;
    int end, sum = 0, write;
    if (r[0] != 0) return "status byte";
    if (r[2] || r[3] || r[4] || r[89]) return "header or reserved byte";
    if (r[8] != store) return "STORAGE BYTE: this would write to flash"; /* whatever the command */
    if (store && (r[6] != 0x0F || r[7] != 0x02 || r[10] == 0x08)) return "STORAGE BYTE: only an effect is stored";
    if (r[6] == 0x00 && r[7] == 0x81) {
        if (r[1] != (keyboard ? 0xFF : 0x3F) || r[5] != 2) return "version query header";
        end = 8;
    } else if (r[6] == 0x00 && r[7] == 0x82) { /* get_serial in razerkbd_driver.c and razeraccessory_driver.c */
        if (r[1] != 0xFF || r[5] != 0x16) return "serial query header";
        end = 8;
    } else if (r[6] == 0x00 && r[7] == 0x86) { /* razer_attr_read_kbd_layout: keyboards only */
        if (!keyboard || r[1] != 0xFF || r[5] != 2) return "layout query header";
        end = 8;
    } else if (r[6] == 0x0F && r[7] == 0x03) {
        if (r[1] != (keyboard ? 0x1F : 0x3F)) return "transaction";
        if (r[5] != 0x47) return "frame size";
        if (r[9] || r[11]) return "frame region";
        if (r[10] > (keyboard ? 7 : 0)) return "row";
        if (r[12] != (keyboard ? 22 : 0)) return "last column";
        end = keyboard ? 13 + 69 : 13 + 3;
    } else if (r[6] == 0x0F && r[7] == 0x02) {
        if (r[1] != (keyboard ? 0x1F : 0x3F)) return "transaction";
        if (r[10] == 0x08) { /* show the frame */
            if (r[9] != 0 || r[5] != 0x0C) return "effect";
            end = 11;
        } else {
            const int mode = r[11], speed = r[12], colors = r[13];
            if (r[9] != (keyboard ? 5 : 0)) return "light";
            if (colors > 2 || r[5] != 6 + 3 * colors) return "effect size";
            end = 14 + 3 * colors;
            switch (r[10]) {
            case 0x00: case 0x03: if (mode || speed || colors) return "none or spectrum"; break;
            case 0x01: if (mode || speed || colors != 1) return "static"; break;
            case 0x02: if (speed || mode != colors) return "breathing"; break;
            case 0x04: case 0x0A: if (!keyboard || mode < 1 || mode > 2 || speed != 0x28 || colors) return "wave or wheel"; break;
            case 0x05: if (mode || speed < 1 || speed > 4 || colors != 1) return "reactive"; break;
            case 0x07: if (!keyboard || mode || speed < 1 || speed > 3) return "starlight"; break;
            default: return "effect";
            }
        }
    } else {
        const int kind = setting_of(product, r, &write);
        if (kind < 0) return "command";
        if (kind == POLL) {
            if (r[5] != (write ? 2 : 1)) return "polling size";
            if (write && r[9] != 1 && r[9] != 2 && r[9] != 4 && r[9] != 8 && r[9] != 16 && r[9] != 32 && r[9] != 64) return "polling rate";
            end = write ? 10 : 8;
        } else {
            if (r[5] != 3) return "setting size";
            if (write && kind != BRIGHT && r[10] > 1) return "switch";
            end = write ? 11 : 10;
        }
    }
    for (int i = end; i < 88; i++)
        if (r[i]) return "bytes after the data";
    for (int i = 2; i < 88; i++)
        sum ^= r[i];
    return sum == r[88] ? NULL : "checksum";
}

static const char *legal(uint16_t product, const uint8_t *r) { return legal_when(product, r, 0); }

static int device_set(struct file *f, size_t size, const uint8_t *data)
{
    CHECK(size == 91 && data[0] == 0, "report of %zu bytes, number %d", size, data[0]);
    const uint8_t *r = data + 1;
    CHECK(f->is->good, "P2 wrote to %04x:%04x %s", f->is->vendor, f->is->product, f->is->place);
    const char *wrong = legal_when(f->is->product, r, storing);
    CHECK(!wrong, "P1 illegal report, %s: size %02x class %02x command %02x arguments %02x %02x %02x %02x %02x",
          wrong, r[5], r[6], r[7], r[8], r[9], r[10], r[11], r[12]);
    CHECK(f->trusted || (r[6] == 0 && r[7] == 0x81), "P3 wrote before a version answer");
    CHECK(now_ns - f->last_report >= 600000, "P4 %lld ns after the last report", (long long)(now_ns - f->last_report));
    if (frame_begins) {
        CHECK(now_ns - f->last_frame >= 15000000, "P4 %lld ns after the last frame", (long long)(now_ns - f->last_frame));
        f->last_frame = now_ns;
        frame_begins = 0;
    }
    if (call_reports == gone_after)
        f->gone = 1;
    reports++, call_reports++;
    int result = 91;
    if (f->gone)
        result = failed(ENODEV);
    else if (!faults_on_replies_only && fault()) {
        if (rnd(3) == 0 && only_fault != 1)
            result = (int)rnd(91), faults++, call_faults++; /* cut short */
        else
            result = any_error();
        if (rnd(2) || result >= 0) /* a failed transfer may or may not have arrived */
            goto lost;
    }
    if (!f->gone) {
        int write, kind = setting_of(f->is->product, r, &write);
        memcpy(f->previous, f->last, 90);
        memcpy(f->last, r, 90);
        if (kind >= 0 && write && !f->deaf)
            f->value[kind] = r[kind == POLL ? 9 : 10];
        if (r[6] == 0x0F && r[7] == 0x03)
            memcpy(f->sent[r[10]], r + 13, f->is->product == 0x0287 ? 69 : 3);
        if (r[6] == 0x0F && r[7] == 0x02 && (f->effect = r[10]) == 0x08)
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
    if (r[6] == 0 && r[7] == 0x86)
        r[8] = 0x0A;
    int write;
    const int kind = setting_of(f->is->product, r, &write);
    if (kind >= 0 && !write)
        r[kind == POLL ? 9 : 10] = f->value[kind];
    if (fault()) {
        faults++, call_faults++;
        switch (only_fault ? only_fault : 1 + (int)rnd(13)) {
        case 1: return any_error();
        case 2: length = (int)rnd(91); break;                     /* a short reply that looks fine */
        case 3: r[0] = 1; break;                                  /* busy */
        case 4: r[0] = (uint8_t)rnd(256); break;
        case 5: r[2 + rnd(2)] = (uint8_t)(1 + rnd(255)); break;   /* one part of a longer answer */
        case 6: r[6] = 0x0F, r[7] = 0x03; break;                  /* the reply to an earlier frame */
        case 7: for (int i = 0; i < 90; i++) r[i] = (uint8_t)rnd(256); break;
        case 9: r[8 + rnd(23)] = (uint8_t)rnd(256); break;        /* a good answer with odd content */
        case 13: r[0] = 3; break;                                 /* refused */
        case 10: r[0] = 5; break;                                 /* not supported */
        case 11: memset(r, 0, 90); break;                         /* nothing to say */
        case 12: r[9] ^= 15, r[10] ^= 1; break;                   /* about the other light */
        case 8: r[0] = 2, r[6] = 0, r[7] = (uint8_t)rnd(256), r[8] = (uint8_t)rnd(256); break;
        }
    }
    if (kind >= 0 && !write && r[kind == POLL ? 9 : 10] != f->value[kind])
        f->lied[kind] = 1;
    memcpy(data, reply, (size_t)length);
    reply_complete = length == 91;
    reply_status = r[0];
    reply_good = reply_complete && r[0] == 2 && !r[2] && !r[3] && !r[6] && r[7] == 0x81;
    reply_version = r[8] * 256 + r[9];
    layout_good = reply_complete && r[0] == 2 && !r[2] && !r[3] && !r[6] && r[7] == 0x86;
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
    case 0x06: call_sets++, result = device_set(f, size, data); break;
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
            files[fd] = (struct file){.is = next_identity, .open = 1, .last_report = now_ns - 1000000000, .last_frame = now_ns - 1000000000,
                                      .value = {255, 0, 0, 0, 8}, .before = {-1, -1, -1, -1, -1}};
            if (next_identity->product == 0x0287)
                files[fd].value[BRIGHT] = (uint8_t)rnd(256), files[fd].value[GAME] = (uint8_t)rnd(2), files[fd].value[POLL] = (uint8_t)(1 << rnd(7));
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
#define flock(fd, how) 0 /* tests/service_check.py locked */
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

static void begin(void) { calls++, call_ioctls = call_sets = call_reports = call_faults = 0, frame_begins = 0; }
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
    struct file *f = file_of(d);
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
        f->kept = 0;
        CHECK(f->effect == 8, "P7 frame reported as shown, but the effect is %d", f->effect);
        for (size_t row = 0; row < right / width; row++)
            CHECK(!memcmp(f->shown[row], rgb + row * width, width), "P7 frame reported as shown, but row %zu is not", row);
    } else {
        CHECK(result < 0 && call_faults, "P7 frame failed (%d) without a fault", result);
        f->kept = 0;
    }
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

static int do_layout(struct v4_device *d)
{
    const int keyboard = file_of(d)->is->product == 0x0287;
    begin();
    layout_good = 0;
    int result = v4_layout(d);
    end();
    if (!keyboard)
        CHECK(result == -EOPNOTSUPP && !call_reports, "S2 asked the mousepad for a keyboard layout");
    else
        CHECK(result < 0 ? call_faults > 0 : layout_good && result == reply_version >> 8, "S2 layout %d, good reply %d", result, layout_good);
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
    struct file *f = file_of(d);
    const int was = f->effect;
    begin();
    int result = v4_release(d);
    end();
    CHECK(result == 0 || (result < 0 && (call_faults || (f->deaf && result == -EBADMSG))), "P7 release gave %d without a fault", result);
    if (result == 0) {
        CHECK(f->effect == (f->kept ? was : f->rest ? f->rest - 1 : 3), "P7 release gave 0, effect %d", f->effect);
        for (int kind = 0; kind < KINDS; kind++) {
            CHECK(f->before[kind] < 0 || f->lied[kind] || f->value[kind] == f->before[kind], "P12 setting %d is %d after a release, it was %d",
                  kind, f->value[kind], f->before[kind]);
            f->before[kind] = -1;
            f->lied[kind] = 0;
        }
    }
    return result;
}

static int put(struct v4_device *d, int kind, int value, int keep)
{
    switch (kind) {
    case BRIGHT: return v4_set_brightness(d, value, keep);
    case GAME: return v4_set_game_mode(d, value, keep);
    case MACRO: return v4_set_macro_light(d, value, keep);
    case BLINK: return v4_set_macro_blink(d, value, keep);
    default: return v4_set_polling_rate(d, value, keep);
    }
}

static int look(struct v4_device *d, int kind)
{
    switch (kind) {
    case BRIGHT: return v4_brightness(d);
    case GAME: return v4_game_mode(d);
    case MACRO: return v4_macro_light(d);
    case BLINK: return v4_macro_blink(d);
    default: return v4_polling_rate(d);
    }
}

static int value_ok(int kind, int value)
{
    if (kind != POLL)
        return value >= 0 && value <= (kind == BRIGHT ? 255 : 1);
    return value == 125 || value == 250 || value == 500 || value == 1000 || value == 2000 || value == 4000 || value == 8000;
}

static int do_put(struct v4_device *d, int kind, int value, int keep)
{
    struct file *f = file_of(d);
    const int keyboard = f->is->product == 0x0287, was = !keyboard && f->assumed ? f->assumed - 1 : f->value[kind];
    const int64_t start = now_ns, gap = kind == POLL ? 1000000000 : 50000000;
    begin();
    int result = put(d, kind, value, keep);
    end();
    if (!keyboard && kind != BRIGHT)
        CHECK(result == -EOPNOTSUPP && !call_reports, "P11 the mousepad took setting %d: %d", kind, result);
    else if (!value_ok(kind, value))
        CHECK(result == -EINVAL && !call_reports, "P9 setting %d to %d gave %d", kind, value, result);
    else if (result == -EAGAIN)
        CHECK(!call_reports && start - f->changed[kind] < gap, "P13 setting %d: too soon after %lld ns", kind, (long long)(start - f->changed[kind]));
    else {
        CHECK(start - f->changed[kind] >= gap, "P13 setting %d changed again after %lld ns", kind, (long long)(start - f->changed[kind]));
        f->changed[kind] = start;
        const int raw = kind == POLL ? 8000 / value : value;
        f->assumed = 0;
        if (result == 0) {
            CHECK(f->value[kind] == raw || f->lied[kind], "P11 setting %d reported as %d, but it is %d", kind, raw, f->value[kind]);
            if (keep)
                f->before[kind] = -1, f->lied[kind] = 0;
            else if (f->before[kind] < 0 && was != raw)
                f->before[kind] = was;
        } else {
            CHECK(result < 0 && (call_faults || (f->deaf && result == -EBADMSG)), "P11 setting %d to %d failed (%d) without a fault", kind, value, result);
            /* sent, but nobody knows whether it is there: what the user wants to stay is not put back */
            if (keep && call_sets > keyboard && result != -EOPNOTSUPP && result != -EREMOTEIO && result != -EBADMSG)
                f->before[kind] = -1, f->lied[kind] = 0, f->assumed = raw + 1;
            else if (f->before[kind] < 0 && f->value[kind] != was)
                f->before[kind] = was;
        }
    }
    return result;
}

static int do_look(struct v4_device *d, int kind)
{
    const struct file *f = file_of(d);
    const int keyboard = f->is->product == 0x0287;
    begin();
    reply_good = reply_complete = 0;
    int result = look(d, kind);
    end();
    const int is = kind == POLL ? 8000 / f->value[kind] : f->value[kind];
    if (!keyboard)
        CHECK(result == -EOPNOTSUPP && !call_reports, "the mousepad answered setting %d: %d", kind, result);
    else if (!call_faults)
        CHECK(result == is, "P8 setting %d reads as %d, it is %d", kind, result, is);
    else
        CHECK(result < 0 || reply_complete, "P8 setting %d reads as %d from a bad reply", kind, result);
    return result;
}

/* name, options, colors, on the mousepad: from OpenRazer's effect functions and METHODS lists. */
static const int EFFECT_FACTS[12][3] = {{0, 0, 1}, {0, 1, 1}, {0, 0, 1}, {0, 0, 1}, {0, 1, 1}, {0, 2, 1},
                                        {2, 0, 0}, {2, 0, 0}, {4, 1, 1}, {3, 0, 0}, {3, 1, 0}, {3, 2, 0}};
static int do_effect(struct v4_device *d, int name, int option, uint32_t color1, uint32_t color2, int keep)
{
    struct file *f = file_of(d);
    const int64_t start = now_ns;
    begin();
    int result = v4_effect(d, name, option, color1, color2, keep);
    end();
    const int known = name >= 0 && name < 12 && (f->is->product == 0x0287 || EFFECT_FACTS[name][2]);
    if (!known)
        CHECK(result == -EOPNOTSUPP && !call_reports, "P11 effect %d gave %d", name, result);
    else if ((EFFECT_FACTS[name][0] ? option < 1 || option > EFFECT_FACTS[name][0] : option != 0) || color1 >> 24 || color2 >> 24)
        CHECK(result == -EINVAL && !call_reports, "P9 effect %d option %d gave %d", name, option, result);
    else if (result == -EAGAIN)
        CHECK(!call_reports && start - f->changed[KINDS] < 50000000, "P13 effect too soon after %lld ns", (long long)(start - f->changed[KINDS]));
    else {
        static const uint8_t IDS[12] = {0, 1, 3, 2, 2, 2, 4, 10, 5, 7, 7, 7};
        CHECK(start - f->changed[KINDS] >= 50000000, "P13 effect again after %lld ns", (long long)(start - f->changed[KINDS]));
        f->changed[KINDS] = start;
        CHECK(result == 0 ? f->effect == IDS[name] : call_faults > 0, "P11 effect %d gave %d, the device runs %d", name, result, f->effect);
        f->kept = keep && result == 0;
    }
    return result;
}

/* P16 */
static int do_store(struct v4_device *d, int name, int option, uint32_t color1, uint32_t color2)
{
    static const uint8_t IDS[12] = {0, 1, 3, 2, 2, 2, 4, 10, 5, 7, 7, 7};
    struct file *f = file_of(d);
    const int64_t start = now_ns;
    begin();
    storing = 1;
    int result = v4_store_effect(d, name, option, color1, color2);
    storing = 0;
    end();
    if (name < 0 || name >= 12 || (f->is->product != 0x0287 && !EFFECT_FACTS[name][2]))
        CHECK(result == -EOPNOTSUPP && !call_reports, "P11 storing effect %d gave %d", name, result);
    else if ((EFFECT_FACTS[name][0] ? option < 1 || option > EFFECT_FACTS[name][0] : option != 0) || color1 >> 24 || color2 >> 24)
        CHECK(result == -EINVAL && !call_reports, "P9 storing effect %d option %d gave %d", name, option, result);
    else if (result == -EAGAIN)
        CHECK(!call_reports && start - f->changed[KINDS + 1] < 1000000000, "P16 too soon after %lld ns", (long long)(start - f->changed[KINDS + 1]));
    else {
        CHECK(call_reports == 1, "P16 %ld reports to store one effect", call_reports);
        CHECK(start - f->changed[KINDS + 1] >= 1000000000, "P16 stored again after %lld ns", (long long)(start - f->changed[KINDS + 1]));
        f->changed[KINDS + 1] = start;
        CHECK(result == 0 ? f->effect == IDS[name] : call_faults > 0, "P11 storing effect %d gave %d, the device runs %d", name, result, f->effect);
        f->kept = 0;
        if (result == 0)
            f->rest = IDS[name] + 1;
    }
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
    CHECK(v4_effect(d, 0, 0, 0, 0, 0) == -EBADF, "P9 effect on a closed device");
    CHECK(v4_store_effect(d, 0, 0, 0, 0) == -EBADF && v4_rest(d, 0, 0, 0, 0) == -EBADF, "P9 storing on a closed device");
    for (int kind = 0; kind < KINDS; kind++)
        CHECK(put(d, kind, kind == POLL ? 1000 : 1, 1) == -EBADF && look(d, kind) == -EBADF, "P9 setting on a closed device");
    v4_close(d);
    CHECK(!call_ioctls, "P9 a closed device was used");
    end();
}

/* Every legal report of a model, one after the other: returns 0 when there is no such number. */
static int example(int keyboard, int number, uint8_t *r)
{
    const uint8_t main_id = keyboard ? 0x1F : 0x3F, light = keyboard ? 5 : 0;
    const int rows = keyboard ? 8 : 1;
    memset(r, 0, 90);
    r[1] = main_id;
    if (number == 0) {
        r[1] = keyboard ? 0xFF : 0x3F, r[5] = 2, r[7] = 0x81;
        return 1;
    }
    if (number == 1) {
        r[1] = 0xFF, r[5] = 0x16, r[7] = 0x82;
        return 1;
    }
    r[6] = 0x0F;
    if ((number -= 2) < rows) {
        r[5] = 0x47, r[7] = 3, r[10] = (uint8_t)number, r[12] = keyboard ? 22 : 0;
        memset(r + 13, 0xA5, keyboard ? 69 : 3);
        return 1;
    }
    r[7] = 2;
    if ((number -= rows) == 0) {
        r[5] = 0x0C, r[10] = 8;
        return 1;
    }
    r[9] = light, number--;
    for (int name = 0; name < 12; name++) {
        static const uint8_t IDS[12] = {0, 1, 3, 2, 2, 2, 4, 10, 5, 7, 7, 7};
        const int options = EFFECT_FACTS[name][0], colors = EFFECT_FACTS[name][1];
        if (!keyboard && !EFFECT_FACTS[name][2])
            continue;
        if (number >= (options ? options : 1)) {
            number -= options ? options : 1;
            continue;
        }
        r[5] = (uint8_t)(6 + 3 * colors), r[10] = IDS[name], r[13] = (uint8_t)colors;
        r[11] = name == 4 ? 1 : name == 5 ? 2 : name == 6 || name == 7 ? (uint8_t)(number + 1) : 0;
        r[12] = name == 6 || name == 7 ? 0x28 : options ? (uint8_t)(number + 1) : 0;
        memset(r + 14, 0x5A, 3u * (unsigned)colors);
        return 1;
    }
    static const uint8_t WRITES[][6] = { /* transaction, size, class, command, light, value */
        {0x1F, 3, 0x0F, 0x04, 5, 200}, {0xFF, 3, 0x03, 0x00, 8, 1}, {0xFF, 3, 0x03, 0x00, 7, 1}, {0x1F, 3, 0x03, 0x02, 7, 1},
        {0x1F, 3, 0x0F, 0x84, 5, 0}, {0xFF, 2, 0x00, 0x86, 0, 0}, {0xFF, 3, 0x03, 0x80, 8, 0}, {0xFF, 3, 0x03, 0x80, 7, 0}, {0xFF, 3, 0x03, 0x82, 7, 0},
        {0x1F, 1, 0x00, 0xC0, 0, 0}, {0x1F, 2, 0x00, 0x40, 1, 0}, {0x1F, 2, 0x00, 0x40, 2, 0}, {0x1F, 2, 0x00, 0x40, 4, 0},
        {0x1F, 2, 0x00, 0x40, 8, 0}, {0x1F, 2, 0x00, 0x40, 16, 0}, {0x1F, 2, 0x00, 0x40, 32, 0}, {0x1F, 2, 0x00, 0x40, 64, 0}};
    static const uint8_t PAD_WRITE[6] = {0x3F, 3, 0x0F, 0x04, 0, 200};
    if (number >= (keyboard ? (int)(sizeof WRITES / sizeof *WRITES) : 1))
        return 0;
    const uint8_t *w = keyboard ? WRITES[number] : PAD_WRITE;
    r[1] = w[0], r[5] = w[1], r[6] = w[2], r[7] = w[3], r[9] = w[4], r[10] = w[5];
    return 1;
}

static void seal(uint8_t *r)
{
    r[88] = 0;
    for (int i = 2; i < 88; i++)
        r[88] ^= r[i];
}

/* P14, not by chance but one after the other. */
static void gate(void)
{
    part = "gate";
    long tried = 0, passed = 0, examples = 0, kept = 0;
    for (int m = 0; m < 2; m++) {
        const struct model *model = &MODELS[m];
        uint8_t base[90], r[90];
        for (int number = 0; example(model->product == 0x0287, number, base); number++, examples++) {
            seal(base);
            const char *wrong = legal(model->product, base);
            CHECK(!wrong && allowed(model, base, 0), "P14 example %d of %04x: %s", number, model->product, wrong ? wrong : "refused by the driver");
            for (int other = 0; other < 2; other++)
                CHECK(allowed(&MODELS[other], base, 0) == !legal(MODELS[other].product, base), "P14 example %d of %04x on the other device", number, model->product);
            for (int store = 0; store < 2; store++)
            for (int byte = 0; byte < 90; byte++)
                for (int value = 0; value < 256; value++) {
                    if (byte == 88)
                        continue; /* computed by the driver after everything else */
                    memcpy(r, base, 90);
                    r[8] = (uint8_t)store;
                    r[byte] = (uint8_t)value;
                    seal(r);
                    const int ours = allowed(model, r, store), right = !legal_when(model->product, r, store);
                    CHECK(ours == right, "P14 example %d of %04x with byte %d = %02x, to store %d: the driver %s it%s", number, model->product, byte, value, store,
                          ours ? "passes" : "refuses", ours && (r[8] || store) ? ", STORAGE BYTE" : "");
                    tried++, passed += ours, kept += ours && store;
                }
            for (int command = 0; command < 65536; command++) { /* any class and command, stored */
                memcpy(r, base, 90);
                r[6] = (uint8_t)(command >> 8), r[7] = (uint8_t)command;
                r[8] = (uint8_t)(command % 5 ? 1 : 1 + rnd(255));
                CHECK(allowed(model, r, 1) == !legal_when(model->product, (seal(r), r), 1), "P14 STORAGE BYTE %02x, to store, with class %02x command %02x", r[8], r[6], r[7]);
                CHECK(!allowed(model, r, 0), "P14 STORAGE BYTE %02x passed with class %02x command %02x", r[8], r[6], r[7]);
                r[8] = 0;
                seal(r);
                CHECK(allowed(model, r, 0) == !legal(model->product, r), "P14 class %02x command %02x on example %d", r[6], r[7], number);
                tried += 2;
            }
        }
    }
    printf("PASS  gate: %ld legal examples, %ld changed copies, %ld of them legal too, %ld of these to store an effect; else no storage byte but 0 passes\n", examples, tried, passed, kept);
    CHECK(kept > 1000, "P14 only %ld to store", kept);
}

/* The same through send_report, with two or more bytes wrong and any length. */
static void do_gate(struct v4_device *d)
{
    const uint16_t product = file_of(d)->is->product;
    uint8_t r[90], arguments[256] = {0};
    if (!example(product == 0x0287, (int)rnd(46), r))
        return;
    size_t count = 80;
    while (count && !r[7 + count])
        count--;
    for (uint32_t changes = rnd(4); changes; changes--)
        switch (rnd(5)) {
        case 0: r[(int[]){1, 5, 6, 7}[rnd(4)]] = (uint8_t)rnd(256); break;
        case 1: r[8 + rnd(6)] = (uint8_t)rnd(rnd(2) ? 256 : 10); break;
        case 2: count = rnd(rnd(4) ? 81 : 257); break;
        case 3: r[8 + rnd(80)] = (uint8_t)rnd(256); break;
        case 4: r[6] = 3, r[7] = (uint8_t)(rnd(3) + 128 * rnd(2)), r[9] = (uint8_t)(7 + rnd(2)); break;
        }
    memcpy(arguments, r + 8, 80);
    if (count < 80)
        memset(r + 8 + count, 0, 80 - count);
    seal(r);
    const int expected = count <= 80 && !legal(product, r);
    uint8_t *exact = malloc(count ? count : 1);
    memcpy(exact, arguments, count);
    struct file saved = *file_of(d);
    begin();
    int result = send_report(d, r[1], r[6], r[7], r[5], exact, count);
    end();
    CHECK(call_reports == expected, "P1 the gate %s a report: %02x %02x size %02x, %zu arguments",
          expected ? "refused a legal" : "passed an illegal", r[6], r[7], r[5], count);
    CHECK(expected || result == -EPERM || result == -EINVAL, "gate gave %d", result);
    free(exact);
    memcpy(file_of(d)->value, saved.value, sizeof saved.value); /* behind the back of set() */
    d->drawn = 0; /* the device no longer shows what the driver remembers */
}

/* P15. The other side is OpenRazer's own code, compiled by driver_check.sh. */
#ifdef OPENRAZER
void openrazer(int product, int what, int option, int storage, uint8_t *out);
static void compare(uint16_t product, int what, int option, int storage, const uint8_t *ours, long *same, long *stored)
{
    uint8_t theirs[90], as_ours[90];
    openrazer(product, what, option, storage, theirs);
    memcpy(as_ours, theirs, 90);
    as_ours[8] = 0; /* the one difference: OpenRazer stores, this driver does not */
    seal(as_ours);
    for (int i = 0; i < 90; i++)
        CHECK(as_ours[i] == ours[i], "P15 %04x report %d option %d: byte %d is %02x, OpenRazer has %02x", product, what, option, i, ours[i], as_ours[i]);
    CHECK(theirs[8] == (storage ? 1 : 0), "P15 OpenRazer has storage byte %d in report %d", theirs[8], what);
    CHECK(storage || !memcmp(theirs, ours, 90), "P15 report %d differs", what);
    ++*(storage ? stored : same);
}

/* As it is: here ours stores too. */
static void compare_stored(uint16_t product, int what, int option, const uint8_t *ours)
{
    uint8_t theirs[90];
    openrazer(product, what, option, 1, theirs);
    CHECK(theirs[8] == 1 && !memcmp(theirs, ours, 90), "P15 %04x effect %d option %d is not stored as OpenRazer does", product, what, option);
}

static void against_openrazer(void)
{
    part = "openrazer";
    long same = 0, stored = 0, kept = 0;
    for (int m = 0; m < 2; m++) {
        const int keyboard = !m;
        CHECK(do_open(0, &IDENTITIES[m]) == 0, "open");
        struct v4_device *d = devices[0];
        struct file *f = file_of(d);
        const uint16_t product = f->is->product;
        compare(product, 200, 0, 0, f->last, &same, &stored);
        CHECK(do_serial(d) == 0, "serial");
        compare(product, 202, 0, 0, f->last, &same, &stored);
        if (keyboard) {
            CHECK(do_layout(d) == 0x0A, "S2 known layout 0A");
            compare(product, 203, 0, 0, f->last, &same, &stored);
        }
        for (int name = 0; name < 12; name++)
            for (int option = EFFECT_FACTS[name][0] ? 1 : 0; option <= EFFECT_FACTS[name][0]; option++) {
                if (!keyboard && !EFFECT_FACTS[name][2])
                    continue;
                now_ns += 60000000;
                CHECK(do_effect(d, name, option, 0x123456, 0x789ABC, 0) == 0, "effect");
                compare(product, name, option, 1, f->last, &same, &stored);
                now_ns += 1000000000;
                CHECK(do_store(d, name, option, 0x123456, 0x789ABC) == 0, "store");
                compare_stored(product, name, option, f->last), kept++;
                CHECK(do_release(d) == 0, "release");
                compare(product, name, option, 1, f->last, &same, &stored);
            }
        for (int kind = 0; kind < (keyboard ? KINDS : 1); kind++)
            for (int value = 0; value <= (kind == BRIGHT ? 255 : kind == POLL ? 8000 : 1); value++) {
                if (!value_ok(kind, value))
                    continue;
                const struct setting *s = find(d, kind);
                begin();
                CHECK(write_setting(d, s, (uint8_t)(kind == POLL ? 8000 / value : value)) == 0, "write");
                compare(product, 100 + kind, value, kind != POLL && kind != BLINK, s->read ? f->previous : f->last, &same, &stored);
            }
        for (int kind = 0; keyboard && kind < KINDS; kind++) {
            do_look(d, kind);
            compare(product, 150 + kind, 0, kind != POLL, f->last, &same, &stored);
        }
        uint8_t rgb[552];
        for (int i = 0; i < 552; i++)
            rgb[i] = (uint8_t)(i * 5 + 3);
        CHECK(do_frame(d, rgb, keyboard ? 552 : 3) == 0, "frame");
        compare(product, 201, 0, 0, f->last, &same, &stored);
        for (int row = 0; row < (keyboard ? 8 : 1); row++) {
            uint8_t arguments[74] = {0, 0, (uint8_t)row, 0, keyboard ? 22 : 0};
            memcpy(arguments + 5, rgb + row * 69, keyboard ? 69 : 3);
            begin();
            CHECK(send_report(d, f->is->product == 0x0287 ? 0x1F : 0x3F, 0x0F, 3, 0x47, arguments, keyboard ? 74 : 8) == 0, "row");
            compare(product, 210 + row, 0, 0, f->last, &same, &stored);
        }
        do_close(0);
    }
    printf("PASS  openrazer: %ld reports with all 90 bytes the same, %ld that differ only in the storage byte (ours 0, theirs 1) and checksum, %ld stored just as there\n", same, stored, kept);
}
#endif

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
                CHECK(send_report(devices[0], product ? 0x3F : 0xFF, 0, 0x81, 2, NULL, 0) == 0, "query failed");
                uint8_t in[91];
                fault_percent = 100, only_fault = kind;
                int status = read_reply(devices[0], in);
                fault_percent = 0, only_fault = 0;
                end();
                if (kind == 1 || kind == 2)
                    CHECK(status < 0, "P8 kind %d read as status %d", kind, status);
                if (kind == 3)
                    CHECK(status == -ETIMEDOUT && call_ioctls == 30, "busy gave %d after %ld ioctls", status, call_ioctls);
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
                CHECK(send_report(d, 0x1F, 0x0F, 3, 0x47, arguments, 74) == 0, "row %d", row);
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

    part = "settings";
    struct v4_device *board = devices[0], *pad = devices[1];
    struct file *f = file_of(board);
    static const int FIRST[KINDS] = {10, 1, 1, 1, 125}, SECOND[KINDS] = {20, 0, 0, 0, 500};
    memcpy(f->value, (uint8_t[]){77, 0, 0, 0, 8}, KINDS); /* polling code 8 is 1000 Hz */
    CHECK(do_look(board, BRIGHT) == 77 && do_look(board, POLL) == 1000, "known values 77 and 1000 Hz");
    for (int kind = 0; kind < KINDS; kind++) {
        const int was = f->value[kind];
#define LATER now_ns += 1000000000
        LATER; CHECK(do_put(board, kind, FIRST[kind], 0) == 0 && call_reports == 3, "P11 read, write, read: %ld", call_reports);
        CHECK(do_put(board, kind, SECOND[kind], 0) == -EAGAIN, "P13 no pause for setting %d", kind);
        LATER; CHECK(do_put(board, kind, FIRST[kind], 0) == 0 && call_reports == 1, "wrote the value it had");
        LATER; CHECK(do_put(board, kind, kind == POLL ? 500 : 0, 0) == 0, "second change");
        CHECK(do_release(board) == 0 && f->value[kind] == was, "P12 setting %d not put back", kind);
        CHECK(do_release(board) == 0 && call_reports == 1, "put back twice");
        LATER; CHECK(do_put(board, kind, FIRST[kind], 0) == 0, "a change");
        LATER; CHECK(do_put(board, kind, kind == POLL ? 8000 / was : was, 0) == 0 && do_release(board) == 0 && call_reports == 1, "P12 setting %d put back twice", kind);
        LATER; CHECK(do_put(board, kind, FIRST[kind], 1) == 0 && do_release(board) == 0 && call_reports == 1, "P12 kept setting %d was touched", kind);
        /* every kind of bad answer has its own error, and none passes for success */
        static const struct { int fault, error; } ANSWERS[] = {{2, -EPROTO}, {3, -ETIMEDOUT}, {5, -EPROTO}, {6, -EPROTO}, {13, -EREMOTEIO}, {10, -EOPNOTSUPP}, {11, -ETIMEDOUT}};
        for (size_t i = 0; i < sizeof ANSWERS / sizeof *ANSWERS; i++) {
            const int value = f->value[kind];
            LATER; fault_percent = 100, only_fault = ANSWERS[i].fault;
            faults_on_replies_only = 1;
            const int put_error = do_put(board, kind, SECOND[kind], 0), put_reports = (int)call_reports, look_error = do_look(board, kind);
            fault_percent = only_fault = faults_on_replies_only = 0;
            CHECK(put_error == ANSWERS[i].error && look_error == ANSWERS[i].error, "P11 answer %d gave %d and %d", ANSWERS[i].fault, put_error, look_error);
            CHECK(put_reports == 1 && f->value[kind] == value, "P12 wrote setting %d without knowing its old value", kind);
        }
        /* accepted, but ignored: what the keyboard may do with storage 0 */
        f->deaf = 1;
        LATER; CHECK(do_put(board, kind, SECOND[kind], 1) == -EBADMSG, "P11 an ignored setting passed for success");
        f->deaf = 0;
        CHECK(do_release(board) == 0, "release");
        LATER; CHECK(do_put(board, kind, SECOND[kind], 0) == 0, "a change to put back");
        f->deaf = 1;
        CHECK(do_release(board) == -EBADMSG, "P12 an ignored release passed for success");
        f->deaf = 0;
        CHECK(do_release(board) == 0, "P12 the next release tries again");
        /* unplugged before each of the three reports */
        for (int at = 0; at < 3; at++) {
            LATER; gone_after = at;
            CHECK(do_put(board, kind, f->value[kind] == (kind == POLL ? 64 : FIRST[kind]) ? SECOND[kind] : FIRST[kind], 0) == -ENODEV && call_reports == at + 1, "unplugged at report %d of setting %d", at, kind);
            f->gone = 0, gone_after = -1;
            CHECK(do_release(board) == 0, "release after an unplug");
        }
    }
    LATER; fault_percent = 100, only_fault = 12, faults_on_replies_only = 1;
    CHECK(do_look(board, GAME) == -EPROTO && do_look(board, MACRO) == -EPROTO, "P8 took the answer about another light");
    fault_percent = only_fault = faults_on_replies_only = 0;
    CHECK(do_put(pad, BRIGHT, 40, 0) == 0 && do_look(pad, BRIGHT) == -EOPNOTSUPP && do_release(pad) == 0 && file_of(pad)->value[BRIGHT] == 255, "mousepad brightness");
    for (int kind = 0; kind < KINDS; kind++)
        for (int value = -300; value < 9000; value++)
            if (!value_ok(kind, value))
                do_put(board, kind, value, 0);

    part = "effects";
    LATER; CHECK(do_effect(board, 6, 2, 0, 0, 1) == 0 && do_release(board) == 0 && f->effect == 4, "a kept wave");
    CHECK(do_frame(board, rgb, 552) == 0 && do_release(board) == 0 && f->effect == 3, "a frame ends a kept effect");
    LATER; CHECK(do_effect(board, 1, 0, 0xFF8000, 0, 0) == 0 && do_frame(board, rgb, 552) == 0 && call_reports == 9, "a full frame after an effect");
    for (int name = -2; name < 15; name++)
        for (int option = -1; option < 7; option++) {
            LATER; do_effect(board, name, option, 0x010203, 0x040506, 0);
            do_effect(pad, name, option, 0x010203, 0x040506, 0);
            do_effect(board, name, option, 0x1000000, 0, 0);
        }
    struct v4_abilities can;
    CHECK(v4_abilities(0x0287, &can) == 0 && can.rows == 8 && can.columns == 23 && can.settings == 31 && can.readable == 31, "keyboard abilities");
    for (int name = 0; name < 12; name++)
        CHECK(can.effects[name] == 1 && can.options[name] == EFFECT_FACTS[name][0] && can.colors[name] == EFFECT_FACTS[name][1], "ability %d", name);
    CHECK(v4_abilities(0x0C02, &can) == 0 && can.rows == 1 && can.settings == 1 && can.readable == 0, "mousepad abilities");
    for (int name = 0; name < 12; name++)
        CHECK(can.effects[name] == EFFECT_FACTS[name][2], "mousepad ability %d", name);
    CHECK(v4_abilities(0x0FFF, &can) == -ENODEV, "abilities of a strange device");
    do_release(board), do_release(pad);

    part = "closed handles"; /* what RazerLight.release() does if SIGTERM lands inside release() */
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
    if (!getenv("SKIP_GATE")) /* set by driver_check.sh, to see that the simulated device notices too */
        gate();
#ifdef OPENRAZER
    against_openrazer();
#endif
    targeted();
    const long first = calls, first_reports = reports;
    part = "random";
    static uint8_t pictures[HANDLES][552];
    long kinds[12] = {0}, shown = 0;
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
        if (rnd(300) == 0 && file_of(d)->is->product == 0x0287) /* a deaf mousepad can't be noticed: it has no read-back */
            file_of(d)->deaf = !file_of(d)->deaf;
        if (rnd(12) == 0)
            now_ns += 50000000;
        const uint32_t what = rnd(134);
        if (what >= 130) {
            kinds[11]++, do_store(d, (int)rnd(14) - 1, (int)rnd(5), rnd(1 << 24), rnd(1 << 24) * (rnd(50) ? 1 : 300));
            continue;
        }
        if (what >= 100) {
            const int kind = (int)rnd(KINDS), good = kind == BRIGHT ? (int)rnd(256) : kind == POLL ? 8000 >> rnd(7) : (int)rnd(2);
            if (what < 112)
                kinds[8]++, do_put(d, kind, rnd(20) ? good : (int)rnd(9000) - 300, rnd(3) == 0);
            else if (what < 119)
                kinds[9]++, do_look(d, kind);
            else
                kinds[10]++, do_effect(d, (int)rnd(14) - 1, (int)rnd(5), rnd(1 << 24), rnd(1 << 24) * (rnd(50) ? 1 : 300), rnd(3) == 0);
            continue;
        }
        if (what < 45) {
            const size_t right = file_of(d)->is->product == 0x0287 ? 552 : 3;
            for (uint32_t changes = rnd(4); changes; changes--)
                pictures[slot][rnd((uint32_t)right)] = (uint8_t)rnd(256);
            kinds[1]++;
            shown += do_frame(d, pictures[slot], rnd(20) ? right : rnd(553)) == 0;
        } else if (what < 70)
            kinds[2]++, do_gate(d);
        else if (what < 78)
            kinds[3]++, rnd(3) ? rnd(2) ? do_version(d) : do_serial(d) : do_layout(d);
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
           "      %ld release, %ld on closed handles, %ld close, %ld set, %ld get, %ld effects; %ld reports, all legal; %ld injected faults; 4 threads\n",
           random_calls, (unsigned long long)seed, kinds[0], refused, kinds[1], shown, kinds[2], kinds[3], kinds[4], kinds[5], kinds[6], kinds[7], kinds[8], kinds[9], kinds[10],
           reports - first_reports, faults);
    return 0;
}
