/*
 * steelseries: the keys of an MSI Titan GT77HX 13V (SteelSeries KLC, USB 1038:113a), over Linux hidraw.
 *
 * This keyboard is built in. It can't be unplugged, and a mistake stored in it would stay. A bad effect
 * report (0x0B), stored with 0x09, has ended the backlight of two such laptops for good:
 * github.com/Askannz/msi-perkeyrgb/issues/24. Hence the safety rules:
 *
 *  1. Only this USB product, only interface 0, and only if it declares exactly the reports expected here.
 *     Checked on the open file itself, not on its name. Interface 1 carries media keys.
 *  2. No color is sent until the controller has answered a read-only version query.
 *  3. allowed() is the only way out. It passes two reports, and checks every byte but the colors:
 *       output, 64 bytes    10, zeros                          what version are you?
 *       feature, 524 bytes  0c 00 66 00, 130 x (key, R, G, B)  show these colors, ff = no key
 *     Never sent: 09 (store in flash), 0b (effects), 0e and 0d (the key table that 09 stores), firmware.
 *  4. Colors are volatile: nothing is stored, and the next start brings back the keyboard's own lights.
 *  5. Reports are spaced out, and a half that did not change is not sent again.
 *
 * Sources that lit a 113a with this report: OpenRGB (MSILaptopController, merge requests 3670 and 4000),
 * and M-Helper (issue 9, pull request 11). Half a frame is 64 keys as in OpenRGB, because the firmware
 * ignores entries after about the 100th. tests/native/steelseries_check.sh compares with OpenRGB's code.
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
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

enum { QUERY = 64, FEATURE = 524, HEADER = 4, ENTRY = 4, ENTRIES = (FEATURE - HEADER) / ENTRY };
enum { GET_VERSION = 0x10, SET_COLORS = 0x0C, KEYBOARD = 0x66, NO_KEY = 0xFF };
enum { HALVES = 2, HALF = 64, USAGES = 256 };
#define REPORT_GAP_NS 10000000L /* SteelSeries' own software and msi-perkeyrgb leave 10 ms */
#define FRAME_GAP_NS 50000000L  /* SteelSeries' own software sends 20 frames per second */
#define REFRESH_NS 1000000000L  /* resend everything, in case Fn keys or sleep changed the lights */
#define REST 0x80               /* gray level of every key after release */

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

/* What interface 0 declares: vendor page, 64 bytes in, 64 out, 524 feature. */
static const uint8_t DESCRIPTOR[] = {
    0x06, 0xC0, 0xFF, 0x09, 0x01, 0xA1, 0x01, 0x06, 0xC1, 0xFF, 0x15, 0x00, 0x26, 0xFF, 0x00, 0x75, 0x08, 0x09, 0xF0,
    0x95, 0x40, 0x81, 0x02, 0x09, 0xF1, 0x95, 0x40, 0x91, 0x02, 0x09, 0xF2, 0x96, 0x0C, 0x02, 0xB1, 0x02, 0xC0,
};

struct klc_device {
    int fd, version;
    struct klc_device *next;
};
/* There is one such keyboard, so what it shows is kept once and not for each handle. */
static struct {
    int drawn;
    struct timespec last_report, last_frame, last_refresh;
    uint8_t shown[HALVES][FEATURE + 1];
} keyboard;

/* As in v4hid.c: closed devices are kept, never freed, so a handle used after klc_close is an error. */
static struct klc_device *closed;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
#define RETURN_LOCKED(d, call) do { \
        pthread_mutex_lock(&lock); \
        int result_ = (d) && (d)->fd >= 0 ? (call) : -EBADF; \
        pthread_mutex_unlock(&lock); \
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

static int allowed(const uint8_t *report, size_t size)
{
    size_t i = 1;
    if (size == QUERY && report[0] == GET_VERSION) {
        while (i < size && !report[i])
            i++;
        return i == size;
    }
    if (size != FEATURE || report[0] != SET_COLORS || report[1] || report[2] != KEYBOARD || report[3])
        return 0;
    const uint8_t *entry = report + HEADER;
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
static int send_report(int fd, const uint8_t *out, size_t size)
{
    if (out[0] || !allowed(out + 1, size - 1))
        return -EPERM;
    keep_gap(&keyboard.last_report, REPORT_GAP_NS);
    ssize_t sent = size == QUERY + 1 ? write(fd, out, size) : ioctl(fd, HIDIOCSFEATURE(FEATURE + 1), out);
    int error = sent < 0 ? -errno : (size_t)sent == size ? 0 : -EIO;
    clock_gettime(CLOCK_MONOTONIC, &keyboard.last_report);
    return error;
}

/* Ask once and wait up to 0.4 s. The answer is minor, major, 0, 0. */
static int ask_version(int fd)
{
    uint8_t out[QUERY + 1] = {0, GET_VERSION}, in[QUERY];
    struct pollfd ready = {.fd = fd, .events = POLLIN};
    int error = send_report(fd, out, sizeof out);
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

static int is_lighting(int fd)
{
    struct hidraw_devinfo info;
    struct hidraw_report_descriptor declared = {.size = sizeof DESCRIPTOR};
    char place[256] = "";
    int size = 0;
    if (ioctl(fd, HIDIOCGRAWINFO, &info) < 0 || ioctl(fd, HIDIOCGRAWPHYS(sizeof place - 1), place) < 0 ||
        ioctl(fd, HIDIOCGRDESCSIZE, &size) < 0 || ioctl(fd, HIDIOCGRDESC, &declared) < 0)
        return -errno;
    const char *end = strrchr(place, '/');
    return info.bustype == BUS_USB && (uint16_t)info.vendor == 0x1038 && (uint16_t)info.product == 0x113A &&
           end && !strcmp(end, "/input0") && size == sizeof DESCRIPTOR &&
           !memcmp(declared.value, DESCRIPTOR, sizeof DESCRIPTOR) ? 0 : -ENODEV;
}

/* Open a hidraw node. On failure returns NULL and stores a negative error in *error. */
struct klc_device *klc_open(const char *path, int *error)
{
    struct klc_device *d = NULL;
    int fd = open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW), version;
    pthread_mutex_lock(&lock);
    version = fd < 0 ? -errno : is_lighting(fd);
    if (!version)
        version = ask_version(fd);
    if (version > 0) {
        d = closed ? closed : malloc(sizeof *d);
        if (!d)
            version = -ENOMEM;
        else if (d == closed)
            closed = d->next;
    }
    keyboard.drawn = 0; /* it may have been reset since */
    if (d)
        *d = (struct klc_device){.fd = fd, .version = version};
    else if (fd >= 0)
        close(fd);
    *error = d ? 0 : version;
    pthread_mutex_unlock(&lock);
    return d;
}

/* The firmware version the keyboard gave when it was opened: major << 8 | minor. */
int klc_version(struct klc_device *d)
{
    RETURN_LOCKED(d, d->version);
}

static int frame(int fd, const uint8_t *rgb, size_t length)
{
    if (!rgb || length != USAGES * 3)
        return -EINVAL;
    keep_gap(&keyboard.last_report, REPORT_GAP_NS); /* here too, so that the frame gap counts from its first report */
    keep_gap(&keyboard.last_frame, FRAME_GAP_NS);
    int refresh = !keyboard.drawn || since(&keyboard.last_refresh) >= REFRESH_NS, error = 0;
    clock_gettime(CLOCK_MONOTONIC, &keyboard.last_frame);
    if (refresh)
        keyboard.last_refresh = keyboard.last_frame;
    keyboard.drawn = 0; /* until every report has gone out, so an error leads to a full resend */
    for (int half = 0; half < HALVES && !error; half++) {
        uint8_t out[FEATURE + 1] = {0, SET_COLORS, 0, KEYBOARD};
        for (int i = 0; i < ENTRIES; i++) {
            const int key = half * HALF + i;
            uint8_t *entry = out + 1 + HEADER + i * ENTRY;
            entry[0] = i < HALF && key < KEY_COUNT ? KEYS[key] : NO_KEY;
            if (entry[0] != NO_KEY)
                memcpy(entry + 1, rgb + entry[0] * 3, 3);
        }
        if (!refresh && !memcmp(keyboard.shown[half], out, sizeof out))
            continue;
        memcpy(keyboard.shown[half], out, sizeof out);
        error = send_report(fd, out, sizeof out);
    }
    keyboard.drawn = !error;
    return error;
}

/* Show one frame: 256 * 3 bytes of RGB, one color for each HID usage code. Returns 0 or a negative error. */
int klc_frame(struct klc_device *d, const uint8_t *rgb, size_t length)
{
    RETURN_LOCKED(d, frame(d->fd, rgb, length));
}

static int release(int fd)
{
    uint8_t rgb[USAGES * 3];
    memset(rgb, REST, sizeof rgb);
    keyboard.drawn = 0;
    return frame(fd, rgb, sizeof rgb);
}

/* Leave every key readable. The keyboard has no documented and harmless way back to its own lights;
 * those return at the next start of the computer. */
int klc_release(struct klc_device *d)
{
    RETURN_LOCKED(d, release(d->fd));
}

void klc_close(struct klc_device *d)
{
    pthread_mutex_lock(&lock);
    if (d && d->fd >= 0) {
        close(d->fd);
        d->fd = -1;
        d->next = closed;
        closed = d;
    }
    pthread_mutex_unlock(&lock);
}
