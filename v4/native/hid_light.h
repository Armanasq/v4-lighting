/* hid_light: what the drivers of all USB lights share. A driver is one .c file for one protocol ("family"). It includes this
 * file, defines FAMILY and nothing that is visible outside. The app loads each driver by itself, so all have the same names:
 *
 *     hl_open  hl_lights  hl_place  hl_version  hl_frame  hl_release  hl_close
 *
 * Over Linux hidraw, in user space: a mistake here can end this program but not the system. Rules that hold for every family:
 *
 *  1. An interface that can report keys is refused, whatever the family says: this app never reads what is typed. Only native/key_light.c,
 *     which root runs, is built with HL_KEYS and lights such ones, without a way to read them: see hid_keys.h.
 *  2. Nothing is sent before FAMILY.fits() knows exactly this product, interface and release, from the open file itself.
 *  3. FAMILY.allowed() sees every report before it goes out, all bytes of it. hl_send() and hl_ask() are the only ways out.
 *  4. Reports and frames keep the gaps of the family. A frame that shows nothing new is sent again only after FAMILY.again.
 *  5. Every wait ends. A device that says nothing costs an error, not a thread that hangs.
 *     One that leaves HL_PATIENCE reports in a row without the answer that it always gives gets a frame each HL_QUIET, until it answers: it may hang.
 *  6. After an error the next frame is sent whole.
 *  7. A family that gives back what it read at the start calls hl_recall(), so that a crash doesn't lose it.
 *  8. Where the user's own strips and fans hang on a plug of the device, start() calls hl_feed() for each plug, and for all together if
 *     that has a figure. Every frame is then dimmed as a whole until none of them takes more. No figure from the maker: HL_PLUG.
 *
 * Simulated devices for tests: tests/support/fake_hid.c.
 */
#ifndef HID_LIGHT_H
#define HID_LIGHT_H
#ifdef _WIN32
#include "hid_windows.h" /* the same calls, over Windows' HID: see there for what differs */
struct hl;
HL_EXPORT struct hl *hl_open(const char *path, int release, int *error, const int *outputs, int count);
HL_EXPORT int hl_lights(struct hl *h);
HL_EXPORT int hl_version(struct hl *h);
HL_EXPORT int hl_place(struct hl *h, int light, int32_t place[3]);
HL_EXPORT int hl_frame(struct hl *h, const uint8_t *rgb, size_t length);
HL_EXPORT int hl_release(struct hl *h);
HL_EXPORT void hl_close(struct hl *h);
#else
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <poll.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#ifdef HL_KEYS
#include "hid_keys.h" /* the same calls, for what the app itself never opens */
#endif
#endif

enum { HL_LIGHTS = 4096, HL_REPORT = 4096, HL_ANSWER_MS = 400, HL_OUTPUTS = 32, HL_PATIENCE = 25 };
#define HL_MS 1000000LL /* in ns, for the gaps */
#define HL_QUIET (5000 * HL_MS)
/* mA for a plug: 80% of what its maker allows. HL_PLUG is that of 3 A, which ASUS names for its headers and JST for the usual plug. A light
 * of 5 V takes 1 mA dark (pjrc.com measured "just under") and 20 more for each color at 255 (Adafruit: 60 mA for white). */
enum { HL_PLUG = 2400, HL_DARK = 1, HL_COLOR = 20 };
#ifndef HL_OPEN_MS
#define HL_OPEN_MS 10000 /* for all questions of start() together: a slow device must not hold up the search for the others */
#endif

enum hl_way { HL_OUTPUT, HL_FEATURE, HL_ASK }; /* a report to the device, a feature report to it, and a question for one */

struct hl_facts {
    uint16_t vendor, product, release; /* release: bcdDevice, 0 if the app could not read it */
    int interface;
    size_t size;                       /* of the descriptor */
    uint8_t descriptor[HID_MAX_DESCRIPTOR_SIZE];
};
struct hl_feed { int first, lights, mA; }; /* a stretch of the frame that hangs on one plug, or on all of them */
struct hl_state; /* what a family keeps between frames; it defines this before it includes this file, or not at all */
struct hl;
struct hl_family {
    int (*fits)(const struct hl_facts *facts);
    int (*allowed)(const struct hl *h, enum hl_way way, const uint8_t *report, size_t size); /* report[0] is the report number */
    int (*start)(struct hl *h);                                       /* asks what it needs; sets h->lights. 0 or an error */
    int (*frame)(struct hl *h, const uint8_t *rgb, const uint8_t *old); /* old: what is shown, or NULL if all must be sent */
    int (*release)(struct hl *h);                                     /* gives the lights back, stores nothing */
    int (*place)(struct hl *h, int light, int32_t place[3]);          /* or NULL. x and y in um or -1, key as a HID usage or 0 */
    int64_t report_gap, frame_gap, again;                             /* ns. again 0: an unchanged frame is never repeated */
    const char *serial;                                               /* what the USB serial text must contain, or NULL */
    int asks;                                                         /* start() changes nothing on the device */
    int keyed;                                                        /* for native/key_light.c only: its interface also reports keys, */
    int alone;                                                        /* or it can report nothing, so that Linux makes no device file for it */
};
static const struct hl_family FAMILY;

struct hl {
    int fd, lights, version, drawn;
    int steady; /* start() may set it: this one of the family's devices is not to get FAMILY.again */
    int64_t slower; /* start() may set it: at least this gap between two frames of this one, in ns */
    int unheard; /* reports since the last answer, see hl_say() */
    int begun; /* a frame was sent, perhaps only in part, since it was opened or given back, or one from before is still shown (hl_take) */
    int opening;
    struct timespec opened;
    int outputs[HL_OUTPUTS]; /* of a hub: the lights on each output, as the user said, or all 0. start() may fill it */
    int feeds;               /* see hl_feed() */
    struct hl_feed feed[HL_OUTPUTS + 1];
    struct hl_facts facts;
    struct timespec last_report, last_frame, last_sent;
    pthread_mutex_t lock;
    struct hl *next;
    void *before; /* what hl_draw() writes to the file `memory` before the first report, `kept` bytes */
    size_t kept;
    char memory[512];
    uint8_t shown[HL_LIGHTS * 3];
#ifdef HL_STATE
    struct hl_state own;
#endif
};

static inline int64_t hl_since(const struct timespec *then)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (int64_t)(now.tv_sec - then->tv_sec) * 1000000000 + now.tv_nsec - then->tv_nsec;
}

/* Sleep until `gap` after `then`. */
static inline void hl_keep(const struct timespec *then, int64_t gap)
{
    int64_t early = gap - hl_since(then);
    struct timespec left = {early / 1000000000, early % 1000000000};
    if (early > 0 && early <= gap)
        while (nanosleep(&left, &left) && errno == EINTR) {}
}

/* Can this interface report keys? Also yes if the descriptor can't be read to its end. */
static inline int hl_has_keys(const uint8_t *d, size_t size)
{
    uint32_t page = 0;
    size_t at = 0;
    while (at < size) {
        uint8_t head = d[at++];
        size_t length = head == 0xFE ? (at < size ? (size_t)d[at] + 2 : 0) : (size_t[]){0, 1, 2, 4}[head & 3];
        uint32_t value = 0;
        if ((head == 0xFE && !length) || at + length > size)
            return 1;
        for (size_t i = 0; head != 0xFE && i < length; i++)
            value |= (uint32_t)d[at + i] << 8 * i;
        at += length;
        if (head == 0xFE)
            continue;
        if ((head & 0xFC) == 0x04)
            page = value;
        /* a usage: its own page if it is given with one. 7 is the keyboard page, 1:6 and 1:7 are keyboard and keypad */
        uint32_t own = length == 4 ? value >> 16 : page, usage = value & 0xFFFF;
        if (((head & 0xFC) == 0x04 && value == 7) || ((head & 0xCC) == 0x08 && (head & 0xFC) <= 0x28 && own == 7) ||
            ((head & 0xFC) == 0x08 && own == 1 && (usage == 6 || usage == 7)))
            return 1;
    }
    return 0;
}

/* Does the descriptor declare this usage for a whole collection? */
enum { HL_ANY = 0x10000 }; /* any usage of that page */
static inline int hl_declares(const struct hl_facts *f, uint16_t wanted_page, uint32_t wanted)
{
    uint32_t page = 0, last_page = 0, last = 0;
    int depth = 0;
    for (size_t at = 0; at < f->size;) {
        uint8_t head = f->descriptor[at++];
        size_t length = head == 0xFE ? (at < f->size ? (size_t)f->descriptor[at] + 2 : 0) : (size_t[]){0, 1, 2, 4}[head & 3];
        uint32_t value = 0;
        if (at + length > f->size)
            return 0;
        for (size_t i = 0; i < length && i < 4; i++)
            value |= (uint32_t)f->descriptor[at + i] << 8 * i;
        at += length;
        if (head == 0xFE)
            continue;
        if ((head & 0xFC) == 0x04) {
            page = value;
        } else if ((head & 0xFC) == 0x08) {
            last_page = length == 4 ? value >> 16 : page;
            last = value & 0xFFFF;
        } else if ((head & 0xFC) == 0xA0) {
            if (!depth++ && last_page == wanted_page && (last == wanted || wanted == HL_ANY))
                return 1;
        } else if ((head & 0xFC) == 0xC0) {
            depth--;
        }
    }
    return 0;
}

/* The bytes of a report without its number, as the descriptor declares it. kind: 0x80 input, 0x90 output, 0xB0 feature. */
static inline size_t hl_declared(const struct hl_facts *f, uint8_t kind, uint8_t number)
{
    uint32_t size = 0, count = 0, now = 0, bits = 0;
    for (size_t at = 0; at < f->size;) {
        uint8_t head = f->descriptor[at++];
        size_t length = head == 0xFE ? (at < f->size ? (size_t)f->descriptor[at] + 2 : 0) : (size_t[]){0, 1, 2, 4}[head & 3];
        uint32_t value = 0;
        if (at + length > f->size)
            return 0;
        for (size_t i = 0; i < length && i < 4; i++)
            value |= (uint32_t)f->descriptor[at + i] << 8 * i;
        at += length;
        if (head == 0xFE)
            continue;
        if ((head & 0xFC) == 0x74)
            size = value;
        else if ((head & 0xFC) == 0x94)
            count = value;
        else if ((head & 0xFC) == 0x84)
            now = value;
        else if ((head & 0xFC) == kind && now == number)
            bits += size * count;
    }
    return bits / 8;
}

static inline int hl_late(const struct hl *h) { return h->opening && hl_since(&h->opened) > HL_OPEN_MS * HL_MS; }

/* Send a report. report[0] is its number, 0 if the device has only one. */
static inline int hl_send(struct hl *h, enum hl_way way, const uint8_t *report, size_t size)
{
    if (way == HL_ASK || !size || size > HL_REPORT || !FAMILY.allowed(h, way, report, size))
        return -EPERM;
    if (hl_late(h))
        return -ETIMEDOUT;
    hl_keep(&h->last_report, FAMILY.report_gap);
    ssize_t sent = way == HL_OUTPUT ? write(h->fd, report, size) : ioctl(h->fd, HIDIOCSFEATURE(size), report);
    int error = sent < 0 ? -errno : (size_t)sent == size ? 0 : -EIO;
    clock_gettime(CLOCK_MONOTONIC, &h->last_report);
    return error;
}

/* Read a feature report; report[0] says which. Returns its size or an error. */
static inline int hl_ask(struct hl *h, uint8_t *report, size_t size)
{
    if (!size || size > HL_REPORT || !FAMILY.allowed(h, HL_ASK, report, size))
        return -EPERM;
    if (hl_late(h))
        return -ETIMEDOUT;
    hl_keep(&h->last_report, FAMILY.report_gap);
    int got = ioctl(h->fd, HIDIOCGFEATURE(size), report);
    got = got < 0 ? -errno : got;
    clock_gettime(CLOCK_MONOTONIC, &h->last_report);
    return got;
}

/* The next report that starts with `begins`, within HL_ANSWER_MS. Others are passed over. Returns its size or an error. */
static inline int hl_answer(struct hl *h, const uint8_t *begins, size_t length, uint8_t *report, size_t size)
{
    struct timespec start;
    clock_gettime(CLOCK_MONOTONIC, &start);
    for (int64_t left; (left = HL_ANSWER_MS - hl_since(&start) / HL_MS) > 0;) {
        struct pollfd ready = {.fd = h->fd, .events = POLLIN};
        int count = poll(&ready, 1, (int)left);
        if (!count || (count < 0 && errno == EINTR))
            continue;
        ssize_t got = count < 0 || !(ready.revents & POLLIN) ? -1 : read(h->fd, report, size);
        if (got < 0)
            return count < 0 || ready.revents & POLLIN ? -errno : -ENODEV;
        if ((size_t)got >= length && !memcmp(report, begins, length))
            return (int)got;
    }
    return -ETIMEDOUT;
}

/* Drop what is still to be read, so that the next answer is not an old one. */
static inline void hl_drop(struct hl *h)
{
    uint8_t heard[HL_REPORT];
    struct pollfd ready = {.fd = h->fd, .events = POLLIN};
    for (int i = 0; i < 64 && poll(&ready, 1, 0) > 0 && ready.revents & POLLIN && read(h->fd, heard, sizeof heard) > 0; i++) {}
}

/* For start(), if a device may still show our own colors when it is opened, because nobody gave the lights back: after a crash, or
 * a night's sleep. `before` is what has to be given back. If a file has it from then, it is read into `found`, and the result is 1.
 * The family has to see whether the device still shows what this driver set; if not, what the device says now counts.
 * Without XDG_RUNTIME_DIR, as for a service, there is no memory. A restart of the computer empties it. On Windows it is in the app's
 * data folder, and counts only if it was written since the computer started. */
static inline int hl_recall(struct hl *h, void *before, void *found, size_t size)
{
    char place[200] = "";
#ifdef _WIN32
    const char *folder = hw_memory();
    if (!folder || ioctl(h->fd, HIDIOCGRAWPHYS(sizeof place - 1), place) < 0)
        return 0;
#else
    const char *folder = getenv("XDG_RUNTIME_DIR");
    if (!folder || *folder != '/' || ioctl(h->fd, HIDIOCGRAWPHYS(sizeof place - 1), place) < 0)
        return 0;
#endif
    for (char *c = place; *c; c++)
        *c = *c == '/' ? '_' : *c;
    int length = snprintf(h->memory, sizeof h->memory, "%s/v4-lighting/lights-%04x-%04x-%s", folder, h->facts.vendor, h->facts.product, place);
    if (length < 0 || (size_t)length >= sizeof h->memory) {
        *h->memory = 0;
        return 0;
    }
    h->before = before;
    h->kept = size;
    int file = open(h->memory, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    struct stat about;
    int whole = file >= 0 && !fstat(file, &about) && about.st_size == (off_t)size && read(file, found, size) == (ssize_t)size;
    if (file >= 0)
        close(file);
    return whole;
}

/* The device still shows what this driver set: `found` is what has to be given back, also if no frame comes. */
static inline void hl_take(struct hl *h, const void *found)
{
    memcpy(h->before, found, h->kept);
    h->begun = 1;
}

/* A file that can't be written costs the memory, not the light. */
static inline void hl_remember(struct hl *h)
{
    if (!*h->memory)
        return;
    char *end = strrchr(h->memory, '/');
    *end = 0;
    mkdir(h->memory, 0700);
    *end = '/';
    int file = open(h->memory, O_WRONLY | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (file < 0)
        return;
    int whole = write(file, h->before, h->kept) == (ssize_t)h->kept && !ftruncate(file, (off_t)h->kept);
    close(file);
    if (!whole)
        unlink(h->memory);
}

/* Send an output report to a device that answers every one: what was still to be read is dropped, then its answer is waited
 * for, at most `ms`, and dropped too. So the device sets the pace, and one that doesn't answer is only slower. */
static inline int hl_say(struct hl *h, const uint8_t *report, size_t size, int ms)
{
    uint8_t heard[HL_REPORT];
    struct pollfd ready = {.fd = h->fd, .events = POLLIN};
    hl_drop(h);
    int error = hl_send(h, HL_OUTPUT, report, size);
    if (error)
        return error;
    if (poll(&ready, 1, ms) <= 0 || !(ready.revents & POLLIN))
        h->unheard += h->unheard < HL_PATIENCE;
    else if (read(h->fd, heard, sizeof heard) < 0)
        error = -errno;
    else
        h->unheard = 0;
    return error;
}

/* For start(): the `lights` of a frame from `first` on hang on a plug that may take `mA`. -E2BIG if they would take that even when they are dark. */
static inline int hl_feed(struct hl *h, int first, int lights, int mA)
{
    if (lights < 1)
        return 0;
    if (first < 0 || first + lights > HL_LIGHTS || lights * HL_DARK >= mA || h->feeds == HL_OUTPUTS + 1)
        return -E2BIG;
    h->feed[h->feeds++] = (struct hl_feed){first, lights, mA};
    return 0;
}

/* For start() of a hub that can't say what hangs on it: takes the lights that the user entered, at most `most` on each of its `count`
 * outputs, each of them a plug of `mA`. -ENODATA if nobody entered any. */
static inline int hl_told(struct hl *h, int count, int most, int mA)
{
    int error = 0;
    for (int i = 0; i < HL_OUTPUTS && !error; h->lights += h->outputs[i++])
        error = h->outputs[i] < 0 || h->outputs[i] > (i < count ? most : 0) ? -E2BIG : hl_feed(h, h->lights, h->outputs[i], mA);
    return error ? error : h->lights ? 0 : -ENODATA;
}

/* Dim the whole frame until each plug stands it, rounded down. */
static inline void hl_dim(const struct hl *h, const uint8_t *rgb, uint8_t *out, size_t length)
{
    uint64_t may = 1, sum = 1;
    for (int i = 0; i < h->feeds; i++) {
        const struct hl_feed *f = h->feed + i;
        uint64_t mine = 0, most = (uint64_t)(f->mA - f->lights * HL_DARK) * 255 / HL_COLOR;
        for (size_t k = (size_t)f->first * 3; k < (size_t)(f->first + f->lights) * 3 && k < length; k++)
            mine += rgb[k];
        if (most * sum < may * mine)
            may = most, sum = mine;
    }
    for (size_t i = 0; i < length; i++)
        out[i] = (uint8_t)(rgb[i] * may / sum);
}

static inline int hl_know(int fd, int release, struct hl_facts *f)
{
    struct hidraw_devinfo info;
    struct hidraw_report_descriptor declared;
    char place[256] = "";
    int size = 0;
    if (ioctl(fd, HIDIOCGRAWINFO, &info) < 0 || ioctl(fd, HIDIOCGRAWPHYS(sizeof place - 1), place) < 0 ||
        ioctl(fd, HIDIOCGRDESCSIZE, &size) < 0)
        return -errno;
    const char *end = strstr(place, "/input");
    if (info.bustype != BUS_USB || size <= 0 || size > HID_MAX_DESCRIPTOR_SIZE || !end)
        return -ENODEV;
    memset(&declared, 0, sizeof declared);
    declared.size = (uint32_t)size;
    if (ioctl(fd, HIDIOCGRDESC, &declared) < 0)
        return -errno;
    *f = (struct hl_facts){.vendor = (uint16_t)info.vendor, .product = (uint16_t)info.product, .release = (uint16_t)release,
                           .interface = atoi(end + 6), .size = (size_t)size};
    memcpy(f->descriptor, declared.value, (size_t)size);
    int fits = FAMILY.fits(f);
    if (fits && FAMILY.serial) { /* the text is private: compared here, kept nowhere */
        char text[256] = "";
        fits = ioctl(fd, HIDIOCGRAWUNIQ(sizeof text - 1), text) >= 0 && strstr(text, FAMILY.serial);
        explicit_bzero(text, sizeof text);
    }
#ifdef HL_KEYS /* root has no business with an interface that the app can open by itself */
    return !fits ? -ENODEV : FAMILY.alone ? fd == hk.fd ? 0 : -EACCES : FAMILY.keyed && fd != hk.fd && hl_has_keys(f->descriptor, f->size) ? 0 : -EACCES;
#else
    return hl_has_keys(f->descriptor, f->size) ? -EACCES : fits ? 0 : -ENODEV;
#endif
}

/* Kept, never freed, so that a handle used after hl_close() is an error and not a crash. */
static struct hl *hl_closed;
static pthread_mutex_t hl_list = PTHREAD_MUTEX_INITIALIZER;

#define HL_LOCKED(h, call) do { \
        if (!(h)) \
            return -EBADF; \
        pthread_mutex_lock(&(h)->lock); \
        int result_ = (h)->fd >= 0 ? (call) : -EBADF; \
        pthread_mutex_unlock(&(h)->lock); \
        return result_; \
    } while (0)

void hl_close(struct hl *h);

/* Open a hidraw node. `release` is bcdDevice, which hidraw does not tell. On failure NULL and a negative error in *error:
 * -ENODEV another device, -EACCES an interface with keys or no permission, -ETIMEDOUT no answer, -EBUSY another copy of this driver has it, -ENODATA nobody says how many
 * lights a hub has, -E2BIG too many lights, -EPROTONOSUPPORT it answers, but does not speak this protocol, -ESHUTDOWN its light is off and could
 * not be given back like that. `outputs`: the lights on each of its first `count`
 * outputs, if the user said so. */
struct hl *hl_open(const char *path, int release, int *error, const int *outputs, int count)
{
    pthread_mutex_lock(&hl_list);
    struct hl *h = hl_closed;
    if (h)
        hl_closed = h->next;
    pthread_mutex_unlock(&hl_list);
    if (!h) {
        h = calloc(1, sizeof *h);
        if (!h) {
            *error = -ENOMEM;
            return NULL;
        }
        pthread_mutex_init(&h->lock, NULL);
    }
    pthread_mutex_lock(&h->lock);
    h->fd = open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    h->lights = h->version = h->drawn = h->steady = h->begun = h->feeds = h->unheard = 0;
    h->slower = 0;
    h->opening = 1;
    clock_gettime(CLOCK_MONOTONIC, &h->opened);
    h->last_frame = h->last_sent = (struct timespec){0};
    h->last_report = h->opened; /* somebody may have sent the device something just now: our hand-back before this opening, or another program */
    *h->memory = 0;
    for (int i = 0; i < HL_OUTPUTS; i++)
        h->outputs[i] = i < count ? outputs[i] : 0;
#ifdef HL_STATE
    memset(&h->own, 0, sizeof h->own);
#endif
    /* A second copy of this driver on the same device would double what it gets. The lock stops only those who ask for it, so no other program. */
    *error = h->fd < 0 ? -errno : flock(h->fd, LOCK_EX | LOCK_NB) ? -EBUSY : count > HL_OUTPUTS ? -E2BIG : hl_know(h->fd, release, &h->facts);
    if (!*error)
        *error = FAMILY.start(h);
    if (!*error && (h->lights < 1 || h->lights > HL_LIGHTS))
        *error = h->lights < 1 ? -EPROTO : -E2BIG;
    h->opening = 0;
    pthread_mutex_unlock(&h->lock);
    if (!*error)
        return h;
    int kept = *error;
    hl_close(h);
    *error = kept;
    return NULL;
}

int hl_lights(struct hl *h) { HL_LOCKED(h, h->lights); }
int hl_version(struct hl *h) { HL_LOCKED(h, h->version); }

/* x and y in um from the top left corner, or -1 if only the key is known, and the HID usage of the key there or 0. -EOPNOTSUPP: the
 * device doesn't tell. */
int hl_place(struct hl *h, int light, int32_t place[3])
{
    HL_LOCKED(h, !FAMILY.place ? -EOPNOTSUPP : light < 0 || light >= h->lights ? -EINVAL : FAMILY.place(h, light, place));
}

static int hl_draw(struct hl *h, const uint8_t *wanted, size_t length)
{
    uint8_t rgb[HL_LIGHTS * 3];
    if (!wanted || length != (size_t)h->lights * 3)
        return -EINVAL;
    hl_dim(h, wanted, rgb, length);
    int again = h->drawn && !h->steady && FAMILY.again && hl_since(&h->last_sent) >= FAMILY.again;
    if (h->drawn && !again && !memcmp(h->shown, rgb, length))
        return 0;
    if (h->unheard >= HL_PATIENCE && hl_since(&h->last_frame) < HL_QUIET)
        return 0; /* not kept as shown, so the newest picture goes out then */
    hl_keep(&h->last_frame, h->slower > FAMILY.frame_gap ? h->slower : FAMILY.frame_gap);
    clock_gettime(CLOCK_MONOTONIC, &h->last_frame);
    int whole = !h->drawn || again;
    if (!h->drawn)
        hl_remember(h);
    h->drawn = 0; /* until every report has gone out */
    h->begun = 1;
    int error = FAMILY.frame(h, rgb, whole ? NULL : h->shown);
    if (error)
        return error;
    memcpy(h->shown, rgb, length);
    h->drawn = 1;
    if (whole)
        clock_gettime(CLOCK_MONOTONIC, &h->last_sent);
    return 0;
}

/* Show one color for each light, 3 bytes of RGB. */
int hl_frame(struct hl *h, const uint8_t *rgb, size_t length) { HL_LOCKED(h, hl_draw(h, rgb, length)); }

/* Of a family whose start() only asks, a device that got no frame and shows none from before gets nothing here either. */
static int hl_back(struct hl *h)
{
    int error = h->begun || !FAMILY.asks ? FAMILY.release(h) : 0;
    h->drawn = h->begun = 0;
    if (!error && *h->memory)
        unlink(h->memory);
    return error;
}
int hl_release(struct hl *h) { HL_LOCKED(h, hl_back(h)); }

void hl_close(struct hl *h)
{
    if (!h)
        return;
    pthread_mutex_lock(&h->lock);
    int had = h->fd;
    if (had >= 0)
        close(had);
    h->fd = -1;
    pthread_mutex_unlock(&h->lock);
    pthread_mutex_lock(&hl_list);
    struct hl *known = hl_closed;
    while (known && known != h)
        known = known->next;
    if (!known) {
        h->next = hl_closed;
        hl_closed = h;
    }
    pthread_mutex_unlock(&hl_list);
}
#endif
