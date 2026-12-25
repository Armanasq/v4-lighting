/*
 * steelseries: the lights of an MSI Titan GT77HX 13V, over Linux hidraw. Two controllers by SteelSeries:
 * the keys (KLC, USB 1038:113a) and the rear lights (ALC, 1038:1146).
 *
 * Both are built in. They can't be unplugged, and a mistake stored in them would stay. A bad effect report (0x0B),
 * stored with 0x09, has ended the backlight of two laptops for good (github.com/Askannz/msi-perkeyrgb/issues/24).
 * One owner's 1146 vanished from USB after a program had sent it zones it does not have. That this was the cause is
 * not proven (M-Control-Releases, docs/gt77-alc-usb-followup.md). Hence the safety rules:
 *
 *  1. Only the USB product that the caller names, only interface 0, and only if it declares exactly the reports expected
 *     here. Checked on the open file itself, not on its name. Interface 1 carries media keys.
 *  2. No color is sent until the controller has answered a read-only version query.
 *  3. allowed() is the only way out. It passes these reports, and checks every byte but the colors:
 *       output, 64 bytes    10, zeros                              what version are you?
 *       feature, 524 bytes  0c 00 66 00, 130 x (key, R, G, B)      113a only: show these colors, ff = no key
 *       feature, 524 bytes  0c 00 1d 00, 29 x (zone, R, G, B), 0s  1146 only: zones 0 to 28 in order, always all
 *     Never sent: 09 (store in flash), 0b (effects), 0e and 0d (the table that 09 stores), firmware.
 *  4. Colors are volatile: nothing is stored, and the next start brings back the laptop's own lights.
 *  5. Reports are spaced out, and one that did not change is not sent again.
 *
 * Sources that lit a 113a with this report: OpenRGB (MSILaptopController, merge requests 3670 and 4000),
 * and M-Helper (issue 9, pull request 11). Half a frame is 64 keys as in OpenRGB, because the firmware
 * ignores entries after about the 100th. tests/native/steelseries_check.sh compares with OpenRGB's code.
 *
 * No source has lit a 1146 with this report yet. What it rests on:
 *  - 29 zones, 0 to 28: M-Control-Releases v1.4.6, from SteelSeries' own description of this controller.
 *  - The layout, with the count of zones in byte 2: the same report lit its relatives 1132 (ge66-lighting), 114b and 1169
 *    (M-Helper) and 1161 (Linux kernel patch, applied in June 2026). On 1169 its owner saw that nothing is saved.
 *  - Zeros after the zones: SteelSeries' own software does so on 1169 (recorded by M-Helper), the Linux patch on 1161 up
 *    to version 7, and ge66-lighting on 1132. msi-raider-rgb and the Linux patch since version 8 have ff there, but their
 *    count includes unused entries (the patch: 4 zones, count 6), and zeros within the count would set zone 0. The 114b
 *    reads just as many entries as the count says. Should the 1146 read on, then zeros mean zone 0, which exists; ff does not.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <poll.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

enum { QUERY = 64, FEATURE = 524, HEADER = 4, ENTRY = 4, ENTRIES = (FEATURE - HEADER) / ENTRY };
enum { GET_VERSION = 0x10, SET_COLORS = 0x0C, KEYBOARD = 0x66, NO_KEY = 0xFF };
enum { HALVES = 2, HALF = 64, USAGES = 256, ZONES = 29 };
#define REPORT_GAP_NS 10000000L /* SteelSeries' own software and msi-perkeyrgb leave 10 ms */
#define FRAME_GAP_NS 50000000L  /* SteelSeries' own software sends 20 frames per second */
#define REFRESH_NS 1000000000L  /* resend everything, in case Fn keys or sleep changed the lights */
#define REST 0x80               /* gray level of every light after release */

/* USB HID usage codes of the 99 keys. 66 is the power key, f0 is Fn. */
static const uint8_t KEYS[] = {
    0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15,
    0x16, 0x17, 0x18, 0x19, 0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27,
    0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3A,
    0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x49, 0x4C, 0x4F, 0x50, 0x51, 0x52,
    0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x5F, 0x60, 0x61, 0x62, 0x63, 0x64,
    0x66, 0xE0, 0xE1, 0xE2, 0xE3, 0xE4, 0xE5, 0xE6, 0xF0,
};
enum { KEY_COUNT = sizeof KEYS };
_Static_assert((int)KEY_COUNT > (int)HALF && (int)KEY_COUNT <= HALVES * HALF, "every key has a place in one of the halves");

/* What interface 0 of both declares: vendor page, 64 bytes in, 64 out, 524 feature. */
static const uint8_t DESCRIPTOR[] = {
    0x06, 0xC0, 0xFF, 0x09, 0x01, 0xA1, 0x01, 0x06, 0xC1, 0xFF, 0x15, 0x00, 0x26, 0xFF, 0x00, 0x75, 0x08, 0x09, 0xF0,
    0x95, 0x40, 0x81, 0x02, 0x09, 0xF1, 0x95, 0x40, 0x91, 0x02, 0x09, 0xF2, 0x96, 0x0C, 0x02, 0xB1, 0x02, 0xC0,
};

struct steel_device {
    struct chip *chip; /* never changes, also when the handle is closed and given out again */
    int fd, version;
    struct steel_device *next;
};
/* There is one of each in the laptop, so what it shows is kept once and not for each handle. */
static struct chip {
    const uint16_t product;
    const int parts;     /* reports in a full frame */
    const size_t length; /* bytes of RGB in a frame */
    pthread_mutex_t lock;
    struct steel_device *closed; /* as in v4hid.c: kept, never freed, so a handle used after steel_close is an error */
    int drawn;
    struct timespec last_report, last_frame, last_refresh;
    uint8_t shown[HALVES][FEATURE + 1];
} chips[] = {
    {.product = 0x113A, .parts = HALVES, .length = USAGES * 3, .lock = PTHREAD_MUTEX_INITIALIZER},
    {.product = 0x1146, .parts = 1, .length = ZONES * 3, .lock = PTHREAD_MUTEX_INITIALIZER},
};
static int is_rear(const struct chip *chip) { return chip->product == 0x1146; }

#define RETURN_LOCKED(d, call) do { \
        if (!(d)) \
            return -EBADF; \
        pthread_mutex_lock(&(d)->chip->lock); \
        int result_ = (d)->fd >= 0 ? (call) : -EBADF; \
        pthread_mutex_unlock(&(d)->chip->lock); \
        return result_; \
    } while (0)

static int64_t since(const struct timespec *then)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (int64_t)(now.tv_sec - then->tv_sec) * 1000000000 + now.tv_nsec - then->tv_nsec;
}

/* Sleep until `gap` after `then`. */
static void keep_gap(const struct timespec *then, int64_t gap)
{
    int64_t early = gap - since(then);
    struct timespec left = {0, early};
    if (early > 0 && early <= gap)
        while (nanosleep(&left, &left) && errno == EINTR) {}
}

static int is_key(uint8_t usage)
{
    return memchr(KEYS, usage, KEY_COUNT) != NULL;
}

static int allowed(const struct chip *chip, const uint8_t *report, size_t size)
{
    size_t i = 1;
    if (size == QUERY && report[0] == GET_VERSION) {
        while (i < size && !report[i])
            i++;
        return i == size;
    }
    if (size != FEATURE || report[0] != SET_COLORS || report[1] || report[2] != (is_rear(chip) ? ZONES : KEYBOARD) || report[3])
        return 0;
    const uint8_t *entry = report + HEADER;
    if (is_rear(chip)) {
        for (i = 0; i < ZONES; i++, entry += ENTRY)
            if (entry[0] != i)
                return 0;
        while (entry < report + FEATURE && !*entry)
            entry++;
        return entry == report + FEATURE;
    }
    for (i = 0; i < HALF && is_key(entry[0]); i++)
        entry += ENTRY;
    if (!i)
        return 0;
    for (; i < ENTRIES; i++, entry += ENTRY)
        if (entry[0] != NO_KEY || entry[1] || entry[2] || entry[3])
            return 0;
    return 1;
}

/* `out` has one extra leading byte: hidraw's report number, always 0 here. */
static int send_report(struct chip *chip, int fd, const uint8_t *out, size_t size)
{
    if (out[0] || !allowed(chip, out + 1, size - 1))
        return -EPERM;
    keep_gap(&chip->last_report, REPORT_GAP_NS);
    ssize_t sent = size == QUERY + 1 ? write(fd, out, size) : ioctl(fd, HIDIOCSFEATURE(FEATURE + 1), out);
    int error = sent < 0 ? -errno : (size_t)sent == size ? 0 : -EIO;
    clock_gettime(CLOCK_MONOTONIC, &chip->last_report);
    return error;
}

/* Ask once and wait up to 0.4 s. The answer is minor, major, 0, 0. */
static int ask_version(struct chip *chip, int fd)
{
    uint8_t out[QUERY + 1] = {0, GET_VERSION}, in[QUERY];
    struct pollfd ready = {.fd = fd, .events = POLLIN};
    int error = send_report(chip, fd, out, sizeof out);
    if (error)
        return error;
    error = -ETIMEDOUT;
    for (int attempt = 0; attempt < 8; attempt++) {
        int count = poll(&ready, 1, 50);
        if (!count || (count < 0 && errno == EINTR))
            continue;
        ssize_t size = count < 0 ? count : read(fd, in, sizeof in);
        if (size < 0)
            return -errno;
        if (size == sizeof in && (in[0] || in[1]) && !in[2] && !in[3])
            return in[1] << 8 | in[0];
        error = -EPROTO; /* something else; the answer may still come */
    }
    return error;
}

static int is_lighting(const struct chip *chip, int fd)
{
    struct hidraw_devinfo info;
    struct hidraw_report_descriptor declared = {.size = sizeof DESCRIPTOR};
    char place[256] = "";
    int size = 0;
    if (ioctl(fd, HIDIOCGRAWINFO, &info) < 0 || ioctl(fd, HIDIOCGRAWPHYS(sizeof place - 1), place) < 0 ||
        ioctl(fd, HIDIOCGRDESCSIZE, &size) < 0 || ioctl(fd, HIDIOCGRDESC, &declared) < 0)
        return -errno;
    const char *end = strrchr(place, '/');
    return info.bustype == BUS_USB && (uint16_t)info.vendor == 0x1038 && (uint16_t)info.product == chip->product &&
           end && !strcmp(end, "/input0") && size == sizeof DESCRIPTOR &&
           !memcmp(declared.value, DESCRIPTOR, sizeof DESCRIPTOR) ? 0 : -ENODEV;
}

/* Open the hidraw node of USB product 0x113a or 0x1146. On failure returns NULL and stores a negative error in *error. */
struct steel_device *steel_open(const char *path, int product, int *error)
{
    struct steel_device *d = NULL;
    struct chip *chip = chips;
    while (chip < chips + sizeof chips / sizeof *chips && chip->product != product)
        chip++;
    if (chip == chips + sizeof chips / sizeof *chips) {
        *error = -ENODEV;
        return NULL;
    }
    int fd = open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW), version;
    pthread_mutex_lock(&chip->lock);
    /* A second copy of this driver on the same device would double what it gets. No other program asks for this lock. */
    version = fd < 0 ? -errno : flock(fd, LOCK_EX | LOCK_NB) ? -EBUSY : is_lighting(chip, fd);
    if (!version)
        version = ask_version(chip, fd);
    if (version > 0) {
        d = chip->closed ? chip->closed : malloc(sizeof *d);
        if (!d)
            version = -ENOMEM;
        else if (d == chip->closed)
            chip->closed = d->next;
    }
    chip->drawn = 0; /* it may have been reset since */
    if (d)
        *d = (struct steel_device){.chip = chip, .fd = fd, .version = version};
    else if (fd >= 0)
        close(fd);
    *error = d ? 0 : version;
    pthread_mutex_unlock(&chip->lock);
    return d;
}

/* The firmware version the controller gave when it was opened: major << 8 | minor. */
int steel_version(struct steel_device *d)
{
    RETURN_LOCKED(d, d->version);
}

static void set(uint8_t *entry, uint8_t light, const uint8_t *rgb)
{
    entry[0] = light;
    memcpy(entry + 1, rgb + light * 3, 3);
}

/* The color report for one part of a frame. */
static void fill(const struct chip *chip, int part, const uint8_t *rgb, uint8_t *report)
{
    uint8_t *entry = report + HEADER;
    memset(report, 0, FEATURE);
    report[0] = SET_COLORS;
    report[2] = is_rear(chip) ? ZONES : KEYBOARD;
    if (is_rear(chip))
        for (int zone = 0; zone < ZONES; zone++)
            set(entry + zone * ENTRY, (uint8_t)zone, rgb);
    else
        for (int i = 0; i < ENTRIES; i++, entry += ENTRY)
            if (i < HALF && part * HALF + i < KEY_COUNT)
                set(entry, KEYS[part * HALF + i], rgb);
            else
                entry[0] = NO_KEY;
}

static int frame(struct chip *chip, int fd, const uint8_t *rgb, size_t length)
{
    if (!rgb || length != chip->length)
        return -EINVAL;
    keep_gap(&chip->last_report, REPORT_GAP_NS); /* here too, so that the frame gap counts from its first report */
    keep_gap(&chip->last_frame, FRAME_GAP_NS);
    int refresh = !chip->drawn || since(&chip->last_refresh) >= REFRESH_NS, error = 0;
    clock_gettime(CLOCK_MONOTONIC, &chip->last_frame);
    if (refresh)
        chip->last_refresh = chip->last_frame;
    chip->drawn = 0; /* until every report has gone out, so an error leads to a full resend */
    for (int part = 0; part < chip->parts && !error; part++) {
        uint8_t out[FEATURE + 1] = {0};
        fill(chip, part, rgb, out + 1);
        if (!refresh && !memcmp(chip->shown[part], out, sizeof out))
            continue;
        memcpy(chip->shown[part], out, sizeof out);
        error = send_report(chip, fd, out, sizeof out);
    }
    chip->drawn = !error;
    return error;
}

/* Show one frame of RGB: 256 * 3 bytes for the keys, one color for each HID usage code, or 29 * 3 for the zones of the
 * rear lights. Returns 0 or a negative error. */
int steel_frame(struct steel_device *d, const uint8_t *rgb, size_t length)
{
    RETURN_LOCKED(d, frame(d->chip, d->fd, rgb, length));
}

static int release(struct chip *chip, int fd)
{
    uint8_t rgb[USAGES * 3];
    memset(rgb, REST, sizeof rgb);
    chip->drawn = 0;
    return frame(chip, fd, rgb, chip->length);
}

/* Leave every light soft white, so keys stay readable. There is no documented and harmless way back to the laptop's own
 * lights; those return at the next start of the computer. */
int steel_release(struct steel_device *d)
{
    RETURN_LOCKED(d, release(d->chip, d->fd));
}

void steel_close(struct steel_device *d)
{
    if (!d)
        return;
    pthread_mutex_lock(&d->chip->lock);
    if (d->fd >= 0) {
        close(d->fd);
        d->fd = -1;
        d->next = d->chip->closed;
        d->chip->closed = d;
    }
    pthread_mutex_unlock(&d->chip->lock);
}
