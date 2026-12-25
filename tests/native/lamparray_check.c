/*
 * Attacks the LampArray driver (v4/native/lamparray.c, included below) with simulated devices. Run it with
 * tests/native/lamparray_check.sh. It never opens a file under /dev: every system call of the driver is replaced,
 * and time is simulated.
 *
 * Two devices. The first has the real report descriptor of a Razer BlackWidow V4, read from /sys. The other was
 * written by hand to be as different as the standard allows: other report numbers, another order, 32 bit lamp ids,
 * gaps, colors next to their lamp, fewer lamps in an update than places, no autonomous mode. The places of all fields
 * are typed in below as plain numbers, counted by hand from the descriptors, and shared with nothing in the driver.
 *
 * Pass criteria, written before the first run. Any miss ends the run with exit code 1.
 *  After every report that leaves the driver:
 *   L1  it is legal by chapter 26 of the HID Usage Tables: one of the three reports, of the declared size, all lamps
 *       exist and are named once, no channel is above the level count of its lamp, a lamp of fixed color gets
 *       no red, green or blue, and every place without a meaning is zero
 *   L2  the interface is a LampArray and nothing else
 *   L3  the device's interval has passed since the last completed update, and since autonomous mode went off
 *  After every call:
 *   L4  a frame that reports success is what the device shows, on every lamp, to the nearest level. The simulated device
 *       ignores a report with any mistake, and shows colors only after "complete", as the standard says
 *   L5  what the driver tells about the lamps is what the device said
 *   L6  no leaked or twice closed file, no more than 30 simulated seconds, and never more reports than needed
 *   L7  without an injected fault everything succeeds; wrong lengths, NULL and closed handles give an error and no report
 *   L8  after a release the device is in autonomous mode, or dark if it has none
 *  In total:
 *   L9  the gate says the same as the hand-written rules about 1000000 reports with random changes
 *   L10 300000 damaged descriptors, and 1000000 random calls with faults: no finding from the sanitizers
 *   L11 refused: descriptors of a keyboard, a mouse, a maker's own channel, a LampArray together with a keyboard
 *       in either order, one with an input report, and every descriptor that was cut short
 *   L12 four threads on one device: one call at a time
 *   L13 with something else on the interface, understand() finds the same reports as without it, if that is a maker's own
 *       channel, on either side. Refused: keys, a mouse, a second LampArray, and a feature report of others with a number
 *       of the LampArray. 300000 damaged ones of these: no finding from the sanitizers. (Added later, when such interfaces
 *       were allowed. L2 and L11 are about parse(), which gets only the LampArray.)
 *  Known answers: the sizes of the reports in Microsoft's list (ArduinoHidForWindows, LampArrayReportDescriptor.h):
 *  22, 2, 28, 50 and 1 bytes after the report number. A first frame for 156 lamps is 1 + 20 reports, the same frame
 *  again 0, one changed lamp 1. After a second the driver takes over again, 1 report, and the frame after that is
 *  all 20, so that a device that was reset by sleep is right after two frames. (First written as 21 at once. That broke
 *  L3 on a device that had been reset, in the first run, so the driver and this line were changed.)
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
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
static long calls, reports, faults;

static uint32_t rnd(uint32_t limit) /* xorshift64* */
{
    state ^= state >> 12, state ^= state << 25, state ^= state >> 27;
    return (uint32_t)((state * 2685821657736338717ull) >> 32) % limit;
}

/* ---- the simulated devices ---- */
static const uint8_t RAZER[] = "\x05\x59\x09\x01\xa1\x01\x85\x01\x09\x02\xa1\x02\x09\x03\x15\x00\x27\xff\xff\x00\x00\x75\x10\x95\x01\xb1"
    "\x03\x09\x04\x09\x05\x09\x06\x09\x07\x09\x08\x15\x00\x27\xff\xff\xff\x7f\x75\x20\x95\x05\xb1\x03\xc0\x85"
    "\x02\x09\x20\xa1\x02\x09\x21\x15\x00\x27\xff\xff\x00\x00\x75\x10\x95\x01\xb1\x02\xc0\x85\x03\x09\x22\xa1"
    "\x02\x09\x21\x15\x00\x27\xff\xff\x00\x00\x75\x10\x95\x01\xb1\x02\x09\x23\x09\x24\x09\x25\x09\x27\x09\x26"
    "\x15\x00\x27\xff\xff\xff\x7f\x75\x20\x95\x05\xb1\x02\x09\x28\x09\x29\x09\x2a\x09\x2b\x09\x2c\x09\x2d\x15"
    "\x00\x26\xff\x00\x75\x08\x95\x06\xb1\x02\xc0\x85\x04\x09\x50\xa1\x02\x09\x03\x09\x55\x15\x00\x25\x08\x75"
    "\x08\x95\x02\xb1\x02\x09\x21\x15\x00\x27\xff\xff\x00\x00\x75\x10\x95\x08\xb1\x02\x09\x51\x09\x52\x09\x53"
    "\x09\x54\x09\x51\x09\x52\x09\x53\x09\x54\x09\x51\x09\x52\x09\x53\x09\x54\x09\x51\x09\x52\x09\x53\x09\x54"
    "\x09\x51\x09\x52\x09\x53\x09\x54\x09\x51\x09\x52\x09\x53\x09\x54\x09\x51\x09\x52\x09\x53\x09\x54\x09\x51"
    "\x09\x52\x09\x53\x09\x54\x15\x00\x26\xff\x00\x75\x08\x95\x20\xb1\x02\xc0\x85\x05\x09\x60\xa1\x02\x09\x55"
    "\x15\x00\x25\x08\x75\x08\x95\x01\xb1\x02\x09\x61\x09\x62\x15\x00\x27\xff\xff\x00\x00\x75\x10\x95\x02\xb1"
    "\x02\x09\x51\x09\x52\x09\x53\x09\x54\x15\x00\x26\xff\x00\x75\x08\x95\x04\xb1\x02\xc0\x85\x06\x09\x70\xa1"
    "\x02\x09\x71\x15\x00\x25\x01\x75\x08\x95\x01\xb1\x02\xc0\xc0";
static const uint8_t OTHER[] =
    "\x05\x59\x09\x01\xa1\x01\x15\x00"
    "\x85\x11\x09\x02\xa1\x02\x27\xff\xff\xff\x7f\x75\x20\x95\x01\x09\x08\xb1\x03\x75\x10\x09\x03\xb1\x03"
    "\x75\x08\xb1\x03\x75\x20\x95\x04\x09\x04\x09\x05\x09\x06\x09\x07\xb1\x03\xc0"
    "\x85\x12\x09\x20\xa1\x02\x95\x01\x09\x21\xb1\x02\xc0"
    "\x85\x13\x09\x22\xa1\x02\x09\x21\xb1\x02\x75\x08\x95\x05\x09\x28\x09\x29\x09\x2a\x09\x2b\x09\x2c\xb1\x02"
    "\x75\x10\x95\x01\x09\x2d\xb1\x02\x75\x20\x95\x05\x09\x23\x09\x24\x09\x25\x09\x26\x09\x27\xb1\x02\xc0"
    "\x85\x14\x09\x50\xa1\x02\x75\x08\x95\x01\x25\x01\x09\x55\xb1\x02\x26\xff\x00"
#define SLOT "\x75\x10\x95\x01\x09\x21\xb1\x02\x75\x08\x95\x04\x09\x51\x09\x52\x09\x53\x09\x54\xb1\x02"
    SLOT SLOT SLOT SLOT "\x25\x03\x95\x01\x09\x03\xb1\x02\xc0\xc0";
static const uint8_t KEYS[] = "\x05\x01\x09\x06\xa1\x01\x85\x09\x05\x07\x19\xe0\x29\xe7\x15\x00\x25\x01\x75\x01\x95\x08\x81\x02\xc0";
static const uint8_t MOUSE[] = "\x05\x01\x09\x02\xa1\x01\x09\x01\xa1\x00\x05\x09\x19\x01\x29\x05\x15\x00\x25\x01\x75\x01\x95\x05\x81\x02\xc0\xc0";
static const uint8_t EMPTY[] = "\x05\x59\x09\x01\xa1\x01\xc0"; /* a second LampArray */
static const uint8_t VENDOR[] = "\x06\xc0\xff\x09\x01\xa1\x01\x06\xc1\xff\x15\x00\x26\xff\x00\x75\x08\x09\xf0\x95\x40\xb1\x02\xc0";

struct place { int at, size; };
struct model {
    const uint8_t *descriptor;
    int length, attributes, request, response, update, control; /* report numbers */
    int attributes_size, request_size, response_size, update_size;
    struct place count, width, height, depth, kind, interval, asked, id, x, y, z, purposes, latency, level, programmable, key;
    int places, most; /* lamps in an update: places for them, and how many it takes */
    struct place told, flags, lamp, channel;
    int lamp_step, channel_step, channel_next, lamps, us;
};
static const struct model MODELS[] = {
    {RAZER, sizeof RAZER - 1, 1, 2, 3, 4, 6, 23, 3, 29, 51, {1, 2}, {3, 4}, {7, 4}, {11, 4}, {15, 4}, {19, 4}, {1, 2},
     {1, 2}, {3, 4}, {7, 4}, {11, 4}, {19, 4}, {15, 4}, {23, 1}, {27, 1}, {28, 1}, 8, 8, {1, 1}, {2, 1}, {3, 2}, {19, 1}, 2, 4, 1, 156, 8000},
    {OTHER, sizeof OTHER - 1, 0x11, 0x12, 0x13, 0x14, 0, 24, 5, 32, 27, {5, 2}, {8, 4}, {12, 4}, {16, 4}, {20, 4}, {1, 4}, {1, 4},
     {1, 4}, {12, 4}, {16, 4}, {20, 4}, {24, 4}, {28, 4}, {5, 1}, {9, 1}, {10, 2}, 4, 3, {26, 1}, {1, 1}, {2, 2}, {4, 1}, 6, 6, 1, 7, 33000},
};
enum { FILES = 24, LAMPS = 156 };
struct lamp_facts { uint32_t x, y, z, purposes, latency, key; uint8_t level[4], programmable; };
struct sim {
    const struct model *is;
    struct lamp_facts lamp[LAMPS];
    uint8_t waiting[LAMPS][4], shown[LAMPS][4];
    int next, autonomous;
    int64_t completed;
} sims[2];
static struct file { struct sim *of; int open, gone; } files[FILES];
static struct sim *next_sim;
static int64_t now_ns = 100000000000, call_started;
static int fault_percent, threads;
static long call_reports, call_faults, call_steps;
static atomic_int inside;

static uint32_t number(const uint8_t *r, struct place p)
{
    uint32_t v = 0;
    memcpy(&v, r + p.at, (size_t)p.size); /* little endian, as this computer */
    return v;
}
static void set(uint8_t *r, struct place p, uint32_t v) { memcpy(r + p.at, &v, (size_t)p.size); }
static struct place nth(struct place p, int by) { return (struct place){p.at + by, p.size}; }
static struct place channel(const struct model *m, int slot, int c) { return nth(m->channel, slot * m->channel_step + c * m->channel_next); }

static int fault(void) { return fault_percent && (int)rnd(1000) < fault_percent; }
static int failed(int error) { faults++, call_faults++; errno = error; return -1; }
static int any_error(void)
{
    static const int ERRORS[] = {ENODEV, EPIPE, ETIMEDOUT, EINTR, EIO, EPROTO, EOVERFLOW};
    return failed(ERRORS[rnd(sizeof ERRORS / sizeof *ERRORS)]);
}

/* L1. Returns NULL if the report is legal, or what is wrong with it. */
static const char *legal(const struct sim *s, const uint8_t *r, size_t size)
{
    const struct model *m = s->is;
    uint8_t used[64] = {1};
#define USE(p) memset(used + (p).at, 1, (size_t)(p).size)
    if (r[0] == m->request) {
        if (size != (size_t)m->request_size) return "request of the wrong size";
        if (number(r, m->asked) >= (uint32_t)m->lamps) return "asks about a lamp that does not exist";
        USE(m->asked);
    } else if (m->control && r[0] == m->control) {
        if (size != 2 || r[1] > 1) return "control";
        used[1] = 1;
    } else if (r[0] == m->update) {
        if (size != (size_t)m->update_size) return "update of the wrong size";
        uint32_t count = number(r, m->told);
        if (!count || count > (uint32_t)m->most) return "number of lamps in an update";
        if (number(r, m->flags) > 1) return "unknown flag";
        USE(m->told);
        USE(m->flags);
        for (int i = 0; i < (int)count; i++) {
            uint32_t lamp = number(r, nth(m->lamp, i * m->lamp_step));
            if (lamp >= (uint32_t)m->lamps) return "lamp that does not exist";
            for (int k = 0; k < i; k++)
                if (number(r, nth(m->lamp, k * m->lamp_step)) == lamp) return "the same lamp twice";
            USE(nth(m->lamp, i * m->lamp_step));
            for (int c = 0; c < 4; c++) {
                uint32_t v = number(r, channel(m, i, c));
                if (v > s->lamp[lamp].level[c]) return "level that the lamp does not have";
                if (c < 3 && v && !s->lamp[lamp].programmable) return "color for a lamp of fixed color";
                USE(channel(m, i, c));
            }
        }
    } else
        return "report number";
    for (size_t i = 0; i < size; i++)
        if (!used[i] && r[i]) return "something in a place without a meaning";
    return NULL;
}

static int device_set(struct file *f, const uint8_t *r, size_t size)
{
    struct sim *s = f->of;
    CHECK(s, "L2 wrote to something that is no LampArray");
    const struct model *m = s->is;
    const char *wrong = legal(s, r, size);
    CHECK(!wrong, "L1 illegal report %02x of %zu bytes: %s", r[0], size, wrong);
    if (r[0] == m->update)
        CHECK(now_ns - s->completed >= m->us * 1000ll, "L3 an update %lld us after the last", (long long)(now_ns - s->completed) / 1000);
    reports++, call_reports++;
    int result = (int)size, lost = f->gone;
    if (f->gone)
        result = failed(ENODEV);
    else if (fault()) {
        result = rnd(3) ? any_error() : (int)rnd((uint32_t)size);
        if (result >= 0)
            faults++, call_faults++;
        lost = (int)rnd(2); /* a failed transfer may or may not have arrived */
    }
    if (!lost && r[0] == m->request)
        s->next = (int)number(r, m->asked);
    if (!lost && m->control && r[0] == m->control) {
        if (s->autonomous && !r[1])
            s->completed = now_ns;
        s->autonomous = r[1];
    }
    if (!lost && r[0] == m->update && !s->autonomous) {
        for (int i = 0; i < (int)number(r, m->told); i++)
            for (int c = 0; c < 4; c++)
                s->waiting[number(r, nth(m->lamp, i * m->lamp_step))][c] = (uint8_t)number(r, channel(m, i, c));
        if (number(r, m->flags) & 1) {
            memcpy(s->shown, s->waiting, sizeof s->shown);
            s->completed = now_ns;
        }
    }
    now_ns += rnd(300000);
    return result;
}

static int device_get(struct file *f, uint8_t *r, size_t size)
{
    struct sim *s = f->of;
    CHECK(s, "L2 asked something that is no LampArray");
    const struct model *m = s->is;
    if (f->gone)
        return failed(ENODEV);
    if (fault() && rnd(2))
        return any_error();
    uint8_t full[64] = {r[0]};
    int length;
    if (r[0] == m->attributes) {
        length = m->attributes_size;
        set(full, m->count, (uint32_t)m->lamps), set(full, m->width, 466000), set(full, m->height, 152000), set(full, m->depth, 40000);
        set(full, m->kind, 1), set(full, m->interval, (uint32_t)m->us);
    } else {
        CHECK(r[0] == m->response, "asked for report %02x", r[0]);
        const struct lamp_facts *l = &s->lamp[s->next];
        length = m->response_size;
        set(full, m->id, (uint32_t)s->next), set(full, m->x, l->x), set(full, m->y, l->y), set(full, m->z, l->z);
        set(full, m->purposes, l->purposes), set(full, m->latency, l->latency), set(full, m->key, l->key);
        set(full, m->programmable, l->programmable);
        for (int c = 0; c < 4; c++)
            set(full, nth(m->level, c), l->level[c]);
        s->next = (s->next + 1) % m->lamps;
    }
    CHECK((size_t)length == size, "report %02x has %d bytes, not %zu", r[0], length, size);
    if (fault()) {
        faults++, call_faults++;
        switch (rnd(5)) {
        case 0: length = (int)rnd((uint32_t)length); memset(full + length, 0, sizeof full - (size_t)length); break;
        case 1: full[0] = (uint8_t)(full[0] + 1); break;
        case 2: if (r[0] == m->response) set(full, m->id, 9999); break;
        case 3: s->next = (int)rnd((uint32_t)m->lamps); break; /* another program asked in between */
        case 4: set(full, r[0] == m->response ? m->x : m->width, 0x7FFFFFFF); break;
        }
    }
    memcpy(r, full, size);
    now_ns += rnd(300000);
    return length;
}

static int fake_ioctl(int fd, unsigned long request, void *data)
{
    CHECK(!atomic_exchange(&inside, 1), "L12 two threads talk to the device at once");
    if (threads)
        sched_yield();
    CHECK(fd >= 0 && fd < FILES && files[fd].open, "L6 file %d is used, but not open", fd);
    CHECK(++call_steps <= 2000 || threads, "L6 endless");
    struct file *f = &files[fd];
    const struct model *m = f->of ? f->of->is : NULL;
    int result = 0;
    if (request == HIDIOCGRDESCSIZE)
        result = fault() ? any_error() : (*(int *)data = m->length, 0);
    else if (request == HIDIOCGRDESC) {
        struct hidraw_report_descriptor *d = data;
        CHECK(d->size == (uint32_t)m->length, "asked for a descriptor of %u bytes", d->size);
        memcpy(d->value, m->descriptor, d->size);
    } else if (_IOC_TYPE(request) == 'H' && _IOC_NR(request) == 6)
        result = device_set(f, data, _IOC_SIZE(request));
    else if (_IOC_TYPE(request) == 'H' && _IOC_NR(request) == 7)
        result = device_get(f, data, _IOC_SIZE(request));
    else
        FAIL("unknown ioctl %lx", request);
    atomic_store(&inside, 0);
    return result;
}

static int fake_open(const char *path, int flags)
{
    CHECK(!strcmp(path, "fake"), "opened %s", path);
    CHECK((flags & O_ACCMODE) == O_RDWR && flags & O_CLOEXEC && flags & O_NOFOLLOW, "open flags %x", flags);
    if (fault())
        return any_error();
    for (int fd = 0; fd < FILES; fd++)
        if (!files[fd].open) {
            files[fd] = (struct file){.of = next_sim, .open = 1};
            return fd;
        }
    return failed(EMFILE);
}

static int fake_close(int fd)
{
    CHECK(fd >= 0 && fd < FILES && files[fd].open, "L6 closed file %d, which is not open", fd);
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
    int64_t ns = wanted->tv_sec * 1000000000ll + wanted->tv_nsec, done = ns;
    CHECK(wanted->tv_nsec >= 0 && wanted->tv_nsec < 1000000000 && ns <= 2000000000, "sleeps %lld ns", (long long)ns);
    if (ns && fault_percent && rnd(4) == 0) /* a signal */
        done = rnd((uint32_t)ns);
    now_ns += done;
    if (done == ns)
        return 0;
    *left = (struct timespec){(ns - done) / 1000000000, (ns - done) % 1000000000};
    errno = EINTR;
    return -1;
}

#define open(path, flags) fake_open(path, flags)
#define flock(fd, how) 0 /* tests/service_check.py locked */
#define close(fd) fake_close(fd)
#define ioctl(fd, request, data) fake_ioctl(fd, request, (void *)(data))
#define clock_gettime(clock, t) fake_clock(clock, t)
#define nanosleep(wanted, left) fake_nanosleep(wanted, left)
#ifndef DRIVER
#define DRIVER "../../v4/native/lamparray.c"
#endif
#include DRIVER
#undef open
#undef close
#undef ioctl
#undef clock_gettime
#undef nanosleep

/* ---- calls, each checked on return ---- */
enum { HANDLES = 6 };
static struct la_device *devices[HANDLES];

static void begin(void) { calls++, call_reports = call_faults = call_steps = 0, call_started = now_ns; }
static void end(void)
{
    int open_files = 0, open_devices = 0;
    for (int i = 0; i < FILES; i++)
        open_files += files[i].open;
    for (int i = 0; i < HANDLES; i++)
        open_devices += devices[i] != NULL;
    CHECK(open_files == open_devices, "L6 %d open files for %d devices", open_files, open_devices);
    CHECK(now_ns - call_started <= 30000000000, "L6 the call took %lld ms", (long long)(now_ns - call_started) / 1000000);
}

static void reset(int which)
{
    struct sim *s = &sims[which];
    memset(s, 0, sizeof *s);
    s->is = &MODELS[which], s->autonomous = MODELS[which].control != 0;
    s->completed = now_ns - 10000000000;
    for (int i = 0; i < s->is->lamps; i++) {
        s->lamp[i] = (struct lamp_facts){rnd(466001), rnd(152001), rnd(40001), 1 + rnd(63), rnd(50000), rnd(232),
                                         {255, 255, 255, 1}, 1};
        if (which && i == 1) memcpy(s->lamp[i].level, "\x01\x01\x00\x01", 4);       /* red, yellow or green */
        if (which && i == 2) memcpy(s->lamp[i].level, "\x10\x10\x10\x20", 4);
        if (which && i == 3) memcpy(s->lamp[i].level, "\xff\x80\x00\x01", 4), s->lamp[i].programmable = 0; /* orange, on or off */
        if (which && i == 4) memcpy(s->lamp[i].level, "\xff\xff\xff\xff", 4), s->lamp[i].programmable = 0; /* white, dimmable */
        if (which && i == 5) memcpy(s->lamp[i].level, "\x00\x00\x00\x00", 4);
    }
}

static struct sim *sim_of(struct la_device *d) { return files[d->fd].of; }

static int do_open(int slot, int which)
{
    int error = 12345;
    next_sim = &sims[which];
    begin();
    struct la_device *d = devices[slot] = la_open("fake", &error);
    end();
    CHECK(d ? error == 0 : error < 0, "open gave %p and error %d", (void *)d, error);
    CHECK(d || call_faults, "L7 open failed (%d) without a fault", error);
    if (d) {
        const struct sim *s = &sims[which];
        int32_t info[6], l[7];
        CHECK(!la_info(d, info) && info[0] == s->is->lamps && info[1] == 466000 && info[2] == 152000 && info[3] == 40000 &&
              info[4] == 1 && info[5] == s->is->us, "L5 the device is %d lamps, %d x %d x %d, kind %d, %d us", info[0], info[1], info[2], info[3], info[4], info[5]);
        for (int i = 0; i < s->is->lamps; i++) {
            const struct lamp_facts *t = &s->lamp[i];
            CHECK(!la_lamp(d, (uint32_t)i, l) && l[0] == (int)t->x && l[1] == (int)t->y && l[2] == (int)t->z && l[3] == (int)t->purposes &&
                  l[4] == (int)t->latency && l[5] == (int)t->key && l[6] == t->programmable, "L5 lamp %d is not what the device said", i);
        }
        CHECK(la_lamp(d, (uint32_t)s->is->lamps, l) == -EINVAL, "L5 a lamp too many");
        CHECK(!fault_percent ? call_reports == 1 : 1, "L6 %ld requests to read the lamps", call_reports);
    }
    return error;
}

static void shows(const struct sim *s, const uint8_t *rgb)
{
    for (int i = 0; i < s->is->lamps; i++) {
        const uint8_t *want = rgb + 3 * i, *level = s->lamp[i].level;
        int bright = want[0] > want[1] ? want[0] : want[1];
        bright = bright > want[2] ? bright : want[2];
        for (int c = 0; c < 4; c++) {
            int target = c == 3 ? (s->lamp[i].programmable ? 255 : bright) : s->lamp[i].programmable ? want[c] : 0;
            int off = 2 * abs(s->shown[i][c] * 255 - target * level[c]); /* at most half a level */
            CHECK(off <= 255, "L4 lamp %d channel %d shows %d of %d for %d", i, c, s->shown[i][c], level[c], target);
        }
    }
}

static int do_frame(struct la_device *d, const uint8_t *rgb, size_t length)
{
    struct sim *s = sim_of(d);
    const size_t right = (size_t)s->is->lamps * 3;
    uint8_t *exact = malloc(length ? length : 1); /* so that one byte too far is seen */
    memcpy(exact, rgb, length);
    begin();
    int result = la_frame(d, exact, length);
    end();
    free(exact);
    if (length != right) {
        CHECK(result == -EINVAL && !call_reports, "L7 frame of %zu bytes gave %d", length, result);
        return result;
    }
    CHECK(call_reports <= 2 + (s->is->lamps + s->is->most - 1) / s->is->most, "L6 %ld reports for a frame", call_reports);
    if (result)
        CHECK(result < 0 && call_faults, "L7 frame failed (%d) without a fault", result);
    else
        shows(s, rgb);
    return result;
}

static int do_release(struct la_device *d)
{
    struct sim *s = sim_of(d);
    static const uint8_t dark[4 * LAMPS];
    begin();
    int result = la_release(d);
    end();
    CHECK(result ? result < 0 && call_faults : 1, "L7 release failed (%d) without a fault", result);
    if (!result && s->is->control)
        CHECK(s->autonomous, "L8 not in autonomous mode after a release");
    else if (!result)
        for (int i = 0; i < s->is->lamps; i++)
            CHECK(!memcmp(s->shown[i], dark, 3), "L8 lamp %d is not dark after a release", i);
    return result;
}

static void do_close(int slot)
{
    struct la_device *d = devices[slot];
    devices[slot] = NULL;
    begin();
    la_close(d);
    end();
    int32_t out[7];
    uint8_t rgb[3 * LAMPS] = {0};
    begin();
    CHECK(la_frame(d, rgb, sizeof rgb) == -EBADF && la_release(d) == -EBADF && la_info(d, out) == -EBADF && la_lamp(d, 0, out) == -EBADF &&
          la_frame(NULL, rgb, sizeof rgb) == -EBADF, "L7 a closed device still answers");
    la_close(d);
    la_close(NULL);
    end();
    CHECK(!call_reports, "L7 a closed device got a report");
}

static void colors(uint8_t *rgb) { for (int i = 0; i < 3 * LAMPS; i++) rgb[i] = (uint8_t)rnd(256); }

static void known_answers(void)
{
    static struct layout l;
    uint8_t rgb[3 * LAMPS];
    part = "known answers";
    CHECK(!parse(&l, RAZER, sizeof RAZER - 1), "the real descriptor is refused");
    CHECK(l.report[ATTRIBUTES].size == 1 + 22 && l.report[REQUEST].size == 1 + 2 && l.report[RESPONSE].size == 1 + 28 &&
          l.report[UPDATE].size == 1 + 50 && l.report[CONTROL].size == 1 + 1 && l.slots == 8, "sizes differ from Microsoft's list");
    CHECK(!parse(&l, OTHER, sizeof OTHER - 1) && l.slots == 3, "the descriptor made by hand is refused");
    for (int which = 0; which < 2; which++) {
        const int full = which ? 3 : 20, take = !which;
        reset(which);
        do_open(0, which);
        colors(rgb);
        CHECK(sims[which].autonomous == !which, "opening already takes the lights over");
        do_frame(devices[0], rgb, (size_t)MODELS[which].lamps * 3);
        CHECK(call_reports == full + take, "%ld reports for the first frame", call_reports);
        do_frame(devices[0], rgb, (size_t)MODELS[which].lamps * 3);
        CHECK(call_reports == 0, "%ld reports for the same frame again", call_reports);
        rgb[0] ^= 0x80;
        do_frame(devices[0], rgb, (size_t)MODELS[which].lamps * 3);
        CHECK(call_reports == 1, "%ld reports for one changed lamp", call_reports);
        now_ns += 1000000000;
        reset(which); /* sleep made it forget */
        begin();
        CHECK(!la_frame(devices[0], rgb, (size_t)MODELS[which].lamps * 3) && call_reports == take, "%ld reports after a second", call_reports);
        do_frame(devices[0], rgb, (size_t)MODELS[which].lamps * 3);
        CHECK(call_reports == full, "%ld reports in the frame after that", call_reports);
        do_release(devices[0]);
        do_close(0);
    }
}

static void joined(uint8_t *out, const uint8_t *a, size_t n, const uint8_t *b, size_t m) { memcpy(out, a, n); memcpy(out + n, b, m); }

static void descriptors(void)
{
    static struct layout l;
    uint8_t both[1024];
    part = "descriptors";
    CHECK(parse(&l, KEYS, sizeof KEYS - 1), "L11 a keyboard was accepted");
    CHECK(parse(&l, MOUSE, sizeof MOUSE - 1), "L11 a mouse was accepted");
    CHECK(parse(&l, VENDOR, sizeof VENDOR - 1), "L11 a maker's own channel was accepted");
    const struct { const uint8_t *data; size_t size; } more[] = {{KEYS, sizeof KEYS - 1}, {MOUSE, sizeof MOUSE - 1}, {VENDOR, sizeof VENDOR - 1},
                                                               {EMPTY, sizeof EMPTY - 1}};
    for (int i = 0; i < 4; i++) {
        joined(both, RAZER, sizeof RAZER - 1, more[i].data, more[i].size);
        CHECK(parse(&l, both, sizeof RAZER - 1 + more[i].size), "L11 accepted with something after the LampArray");
        joined(both, more[i].data, more[i].size, RAZER, sizeof RAZER - 1);
        CHECK(parse(&l, both, sizeof RAZER - 1 + more[i].size), "L11 accepted with something before the LampArray");
    }
    memcpy(both, RAZER, sizeof RAZER - 1);
    memcpy(both + sizeof RAZER - 2, "\x81\x02\xc0", 3);
    CHECK(parse(&l, both, sizeof RAZER + 1), "L11 accepted with an input report");
    for (size_t n = 0; n < sizeof RAZER - 1; n++) {
        uint8_t *cut = malloc(n ? n : 1);
        memcpy(cut, RAZER, n);
        CHECK(parse(&l, cut, n), "L11 accepted after %zu bytes", n);
        free(cut);
    }
    long accepted = 0;
    for (int i = 0; i < 300000; i++) {
        const struct model *m = &MODELS[i & 1];
        size_t n = (size_t)m->length;
        uint8_t *bad = malloc(n);
        memcpy(bad, m->descriptor, n);
        for (uint32_t k = 1 + rnd(4); k; k--)
            bad[rnd((uint32_t)n)] = (uint8_t)rnd(256);
        if (!parse(&l, bad, n)) {
            accepted++;
            CHECK(l.slots >= 1 && l.slots <= MAX_SLOTS && l.report[UPDATE].size <= MAX_REPORT && l.report[UPDATE].id, "L10 an impossible layout");
            for (uint32_t s = 0; s < l.slots; s++)
                CHECK(l.slot[s].lamp.at + l.slot[s].lamp.size <= l.report[UPDATE].size, "L10 a lamp outside its report");
        }
        free(bad);
    }
    printf("PASS  descriptors: 300000 damaged ones, %ld still make sense\n", accepted);
}

/* L9. Legal reports with a few random changes, or none. */
static void gate(void)
{
    part = "gate";
    long passed = 0;
    for (int which = 0; which < 2; which++) {
        reset(which);
        do_open(0, which);
        const struct model *m = &MODELS[which];
        for (int n = 0; n < 500000; n++) {
            uint8_t r[80] = {0};
            size_t size;
            switch (rnd(8)) {
            case 0: r[0] = (uint8_t)m->request, size = (size_t)m->request_size, set(r, m->asked, rnd((uint32_t)m->lamps + 2)); break;
            case 1: r[0] = (uint8_t)(m->control ? m->control : 6), size = 2, r[1] = (uint8_t)rnd(3); break;
            default: {
                r[0] = (uint8_t)m->update, size = (size_t)m->update_size;
                int count = 1 + (int)rnd((uint32_t)m->most);
                set(r, m->told, (uint32_t)count), set(r, m->flags, rnd(2));
                uint32_t lamp = rnd((uint32_t)m->lamps);
                for (int i = 0; i < count; i++, lamp = (lamp + 1) % (uint32_t)m->lamps) {
                    set(r, nth(m->lamp, i * m->lamp_step), lamp);
                    for (int c = 0; c < 4; c++)
                        set(r, channel(m, i, c), c < 3 && !sims[which].lamp[lamp].programmable ? 0 : rnd(sims[which].lamp[lamp].level[c] + 1u));
                }
            }
            }
            if (rnd(2))
                for (uint32_t k = 1 + rnd(2); k; k--)
                    r[rnd((uint32_t)size)] = (uint8_t)(rnd(2) ? rnd(256) : rnd(10));
            if (!rnd(20))
                size += rnd(3) - 1;
            const char *wrong = legal(&sims[which], r, size);
            CHECK(!wrong == !!allowed(devices[0], r, size), "L9 the gate %s a report %02x: %s", wrong ? "passes" : "stops", r[0], wrong ? wrong : "legal");
            passed += !wrong;
        }
        do_close(0);
    }
    printf("PASS  gate: agrees on 1000000 reports, %ld of them legal\n", passed);
}

static void random_calls(long many)
{
    uint8_t rgb[3 * LAMPS + 8];
    part = "random calls";
    reset(0), reset(1);
    long shown_frames = 0;
    for (long n = 0; n < many; n++) {
        const int slot = (int)rnd(HANDLES), which = slot & 1;
        struct la_device *d = devices[slot];
        fault_percent = rnd(4) ? 0 : 1 + (int)rnd(30);
        if (!d) {
            /* One handle for each device at a time, as the interval is kept by the handle. */
            int busy = 0;
            for (int i = which; i < HANDLES; i += 2)
                busy |= devices[i] != NULL;
            if (!busy)
                reset(which), do_open(slot, which);
            continue;
        }
        const size_t right = (size_t)MODELS[which].lamps * 3;
        switch (rnd(40)) {
        case 0: do_release(d); break;
        case 1: do_close(slot); break;
        case 2: files[d->fd].gone = 1; break;
        case 3: do_frame(d, rgb, rnd(2) ? right + rnd(3) - 1 : rnd((uint32_t)right)); break;
        case 4: now_ns += rnd(2000000000); break;
        case 5: begin(); CHECK(la_frame(d, NULL, right) == -EINVAL, "L7 NULL was accepted"); break;
        case 6: colors(rgb); /* fall through */
        default:
            rgb[rnd((uint32_t)right)] = (uint8_t)rnd(256);
            shown_frames += !do_frame(d, rgb, right);
        }
    }
    part = "opening";
    for (int i = 0; i < HANDLES; i++)
        if (devices[i])
            do_close(i);
    long opened = 0;
    for (int n = 0; n < 20000; n++) {
        fault_percent = n & 1 ? 100 : 5; /* per thousand */
        if (!do_open(0, n & 1))
            opened++, do_close(0);
    }
    printf("PASS  opening: %ld of 20000 worked in spite of faults, all with the right map\n", opened);
    fault_percent = 0;
    for (int i = 0; i < HANDLES; i++)
        if (devices[i])
            do_close(i);
    printf("PASS  random calls: %ld calls, %ld reports, %ld frames shown, %ld faults\n", calls, reports, shown_frames, faults);
}

static void *worker(void *data)
{
    uint8_t rgb[3 * LAMPS];
    unsigned char own = (unsigned char)(uintptr_t)data;
    for (int i = 0; i < 2000; i++) {
        memset(rgb, own + i, sizeof rgb);
        int result = i % 100 == 99 ? la_release(devices[0]) : la_frame(devices[0], rgb, sizeof rgb);
        CHECK(!result, "L12 a thread got %d", result);
    }
    return NULL;
}

static void shared(void)
{
    static struct layout l, alone;
    static const uint8_t SAME[] = "\x06\xc0\xff\x09\x01\xa1\x01\x85\x04\x09\xf0\x75\x08\x95\x40\xb1\x02\xc0";
    static const uint8_t THEIRS[] = "\x06\xc0\xff\x09\x01\xa1\x01\x85\x40\x09\xf0\x75\x08\x95\x40\xb1\x02\x09\xf1\x81\x02\xc0";
    const struct { const uint8_t *data; size_t size; int fine; const char *name; } more[] = {{THEIRS, sizeof THEIRS - 1, 1, "a maker's channel"},
        {KEYS, sizeof KEYS - 1, 0, "keys"}, {MOUSE, sizeof MOUSE - 1, 0, "a mouse"}, {EMPTY, sizeof EMPTY - 1, 0, "a second LampArray"},
        {SAME, sizeof SAME - 1, 0, "the same report number"}};
    uint8_t both[1024];
    part = "shared";
    CHECK(!parse(&alone, RAZER, sizeof RAZER - 1), "the real descriptor is refused");
    for (int i = 0; i < 5; i++)
        for (int first = 0; first < 2; first++) {
            const size_t n = sizeof RAZER - 1 + more[i].size;
            if (first) joined(both, more[i].data, more[i].size, RAZER, sizeof RAZER - 1);
            else joined(both, RAZER, sizeof RAZER - 1, more[i].data, more[i].size);
            const int error = understand(&l, both, n);
            CHECK((error == 0) == more[i].fine, "L13 %s %s the LampArray gave %d", more[i].name, first ? "before" : "after", error);
            CHECK(error || !memcmp(&l, &alone, sizeof l), "L13 other reports with %s", more[i].name);
        }
    for (int i = 0; i < 300000; i++) {
        const size_t n = sizeof RAZER - 1 + sizeof THEIRS - 1;
        uint8_t *bad = malloc(n);
        joined(bad, RAZER, sizeof RAZER - 1, THEIRS, sizeof THEIRS - 1);
        for (uint32_t k = 1 + rnd(4); k; k--)
            bad[rnd((uint32_t)n)] = (uint8_t)rnd(256);
        understand(&l, bad, n);
        free(bad);
    }
    puts("PASS  shared: a maker's channel changes nothing, keys and mice are refused, 300000 damaged ones");
}

int main(int count, char **words)
{
    long many = count > 1 ? atol(words[1]) : 100000;
    seed = count > 2 ? strtoull(words[2], NULL, 10) : 1;
    state = seed * 0x9E3779B97F4A7C15ull | 1;
    known_answers();
    puts("PASS  known answers: sizes, 21 reports for 156 lamps, 0 for the same frame, 1 for one lamp, all after a second");
    descriptors();
    shared();
    gate();
    random_calls(many);
    part = "threads";
    reset(0);
    do_open(0, 0);
    threads = 1;
    pthread_t thread[4];
    for (uintptr_t i = 0; i < 4; i++)
        pthread_create(&thread[i], NULL, worker, (void *)(i * 50));
    for (int i = 0; i < 4; i++)
        pthread_join(thread[i], NULL);
    threads = 0;
    do_close(0);
    puts("PASS  threads: four on one device, one call at a time");
    return 0;
}
