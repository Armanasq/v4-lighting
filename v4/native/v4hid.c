/*
 * v4hid: the lights of a Razer BlackWidow V4 and Goliathus Extended Chroma, over Linux hidraw.
 *
 * It runs in user space, so a mistake here can end this program but not the system. Safety rules:
 *
 *  1. Only these two USB products, and only the interface that carries lighting. Checked on the
 *     open file itself, not on its name.
 *  2. Nothing is written until the device has answered a read-only version query.
 *  3. allowed() is the only way out. It passes the version and serial number queries, light frames
 *     and two built-in effects. Firmware, device mode, key maps, polling rate and brightness are never sent.
 *  4. Everything is volatile (STORE_NONE). The device's flash memory is never written, so
 *     unplugging the device always brings back its own settings.
 *  5. Reports are spaced out, and rows that did not change are not sent again.
 *
 * Report: 90 bytes. status, transaction, remaining(2), protocol, size, class, command,
 * arguments(80), checksum (xor of bytes 2..87), reserved. The protocol was documented by the
 * OpenRazer project; the smoke test compares every report here with OpenRazer's own code.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

enum { REPORT = 90, ARGUMENTS = 8, CHECKSUM = 88, MAX_ROWS = 8, MAX_COLUMNS = 23 };
enum { CLASS_INFO = 0x00, GET_VERSION = 0x81, GET_SERIAL = 0x82, CLASS_LIGHT = 0x0F, SET_EFFECT = 0x02, SET_FRAME = 0x03 };
enum { STORE_NONE = 0x00, EFFECT_SPECTRUM = 0x03, EFFECT_FRAME = 0x08 };
enum { SERIAL_TRANSACTION = 0xFF, SERIAL_SIZE = 0x16 }; /* 22 characters, for both devices */
enum { VERSION_SIZE = 0x02, FRAME_SIZE = 0x47, SHOW_FRAME_SIZE = 0x0C, SPECTRUM_SIZE = 0x06 };
enum { REPLY_BUSY = 0x01, REPLY_OK = 0x02 };
#define REPORT_GAP_NS 600000L   /* the pause OpenRazer leaves after each report */
#define FRAME_GAP_NS 15000000L  /* at most 66 frames per second */
#define REFRESH_NS 1000000000L  /* resend everything, in case Fn keys changed the effect */

struct model {
    uint16_t product;
    uint8_t interface, transaction, version_transaction, light, rows, columns;
};
static const struct model MODELS[] = {
    {0x0287, 3, 0x1F, 0xFF, 0x05, 8, 23}, /* BlackWidow V4 */
    {0x0C02, 0, 0x3F, 0x3F, 0x00, 1, 1},  /* Goliathus Extended Chroma */
};

struct v4_device {
    int fd, drawn;
    const struct model *model;
    struct timespec last_frame, last_refresh;
    uint8_t shown[MAX_ROWS][MAX_COLUMNS * 3];
    struct v4_device *next;
};

/* Closed devices are kept for the next v4_open, never freed, so using or closing a handle again
 * after v4_close is an error and not a write to a stranger's memory or file.
 * One lock for all devices: enough for the app's single drawing thread. */
static struct v4_device *closed;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
#define RETURN_LOCKED(d, call) do { \
        pthread_mutex_lock(&lock); \
        int result_ = (d) && (d)->fd >= 0 ? (call) : -EBADF; \
        pthread_mutex_unlock(&lock); \
        return result_; \
    } while (0)

static void pause_ns(long ns)
{
    struct timespec left = {0, ns};
    while (nanosleep(&left, &left) && errno == EINTR) {}
}

static int64_t since(const struct timespec *then)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    return (int64_t)(now.tv_sec - then->tv_sec) * 1000000000 + now.tv_nsec - then->tv_nsec;
}

/* Every byte is checked, apart from the colors and the checksum. */
static int allowed(const struct model *model, const uint8_t *report)
{
    const uint8_t *a = report + ARGUMENTS;
    int used; /* bytes from here to the checksum must be zero */
    if (report[0] || report[2] || report[3] || report[4] || report[CHECKSUM + 1])
        return 0;
    if (report[6] == CLASS_INFO) {
        int get_version = report[7] == GET_VERSION && report[5] == VERSION_SIZE && report[1] == model->version_transaction;
        int get_serial = report[7] == GET_SERIAL && report[5] == SERIAL_SIZE && report[1] == SERIAL_TRANSACTION;
        if (!get_version && !get_serial)
            return 0;
        used = ARGUMENTS;
    } else {
        if (report[6] != CLASS_LIGHT || report[1] != model->transaction || a[0] != STORE_NONE)
            return 0;
        if (report[7] == SET_FRAME) {
            if (report[5] != FRAME_SIZE || a[1] || a[2] >= model->rows || a[3] || a[4] != model->columns - 1)
                return 0;
            used = ARGUMENTS + 5 + model->columns * 3;
        } else {
            int show = a[2] == EFFECT_FRAME && a[1] == 0 && report[5] == SHOW_FRAME_SIZE;
            int spectrum = a[2] == EFFECT_SPECTRUM && a[1] == model->light && report[5] == SPECTRUM_SIZE;
            if (report[7] != SET_EFFECT || !(show || spectrum))
                return 0;
            used = ARGUMENTS + 3;
        }
    }
    while (used < CHECKSUM)
        if (report[used++])
            return 0;
    return 1;
}

/* `out` and `in` have one extra leading byte: hidraw's report number, always 0 here. */
static int send_report(struct v4_device *d, uint8_t command_class, uint8_t command, uint8_t size,
                       const uint8_t *arguments, size_t count)
{
    uint8_t out[REPORT + 1] = {0}, *report = out + 1;
    if (count > CHECKSUM - ARGUMENTS)
        return -EINVAL;
    report[1] = command == GET_VERSION ? d->model->version_transaction
              : command == GET_SERIAL ? SERIAL_TRANSACTION : d->model->transaction;
    report[5] = size;
    report[6] = command_class;
    report[7] = command;
    if (count)
        memcpy(report + ARGUMENTS, arguments, count);
    for (int i = 2; i < CHECKSUM; i++)
        report[CHECKSUM] ^= report[i];
    if (!allowed(d->model, report))
        return -EPERM;
    int result = ioctl(d->fd, HIDIOCSFEATURE(sizeof out), out);
    int error = result < 0 ? -errno : result == sizeof out ? 0 : -EIO;
    pause_ns(REPORT_GAP_NS);
    return error;
}

/* Read the reply to the last report. Returns its status byte, or a negative error. */
static int read_reply(struct v4_device *d, uint8_t *in)
{
    for (int attempt = 0; attempt < 20; attempt++) {
        memset(in, 0, REPORT + 1);
        int result = ioctl(d->fd, HIDIOCGFEATURE(REPORT + 1), in);
        if (result < 0)
            return -errno;
        if (result != REPORT + 1)
            return -EPROTO;
        if (in[1] != REPLY_BUSY)
            return in[1];
        pause_ns(REPORT_GAP_NS);
    }
    return -ETIMEDOUT;
}

static int set_effect(struct v4_device *d, uint8_t light, uint8_t effect, uint8_t size)
{
    const uint8_t arguments[3] = {STORE_NONE, light, effect};
    return send_report(d, CLASS_LIGHT, SET_EFFECT, size, arguments, sizeof arguments);
}

/* Ask for a fact. On success returns 0 and the answer is in in[1 + ARGUMENTS] and on. */
static int query(struct v4_device *d, uint8_t command, uint8_t size, uint8_t *in)
{
    int status = send_report(d, CLASS_INFO, command, size, NULL, 0);
    if (!status)
        status = read_reply(d, in);
    if (status < 0)
        return status;
    const uint8_t *reply = in + 1;
    if (status != REPLY_OK || reply[2] || reply[3] || reply[6] != CLASS_INFO || reply[7] != command)
        return -EPROTO;
    return 0;
}

static int version(struct v4_device *d)
{
    uint8_t in[REPORT + 1];
    int error = query(d, GET_VERSION, VERSION_SIZE, in);
    return error ? error : in[1 + ARGUMENTS] << 8 | in[2 + ARGUMENTS];
}

static int serial(struct v4_device *d, char *text)
{
    uint8_t in[REPORT + 1];
    int error = query(d, GET_SERIAL, SERIAL_SIZE, in), n = 0;
    if (error)
        return error;
    for (const uint8_t *c = in + 1 + ARGUMENTS; n < SERIAL_SIZE && c[n]; n++) {
        if (!((c[n] >= '0' && c[n] <= '9') || (c[n] >= 'A' && c[n] <= 'Z') || (c[n] >= 'a' && c[n] <= 'z')))
            return -EPROTO;
        text[n] = (char)c[n];
    }
    text[n] = 0;
    return n ? 0 : -ENODATA;
}

/* The device's firmware version as major << 8 | minor, or a negative error. */
int v4_version(struct v4_device *d)
{
    RETURN_LOCKED(d, version(d));
}

/* The serial number into text[23]. Returns 0 or a negative error. It is private: never log it. */
int v4_serial(struct v4_device *d, char *text)
{
    RETURN_LOCKED(d, serial(d, text));
}

/* The device's answer to the last report: 2 means it was accepted. For diagnosis. */
int v4_status(struct v4_device *d)
{
    uint8_t in[REPORT + 1];
    RETURN_LOCKED(d, read_reply(d, in));
}

void v4_close(struct v4_device *d)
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

/* Open a hidraw node. On failure returns NULL and stores a negative error in *error. */
struct v4_device *v4_open(const char *path, int *error)
{
    struct hidraw_devinfo info;
    char place[256] = "", expected[16] = "/inputN";
    struct v4_device *d = NULL, found = {.fd = open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW)};
    if (found.fd < 0 || ioctl(found.fd, HIDIOCGRAWINFO, &info) < 0 ||
        ioctl(found.fd, HIDIOCGRAWPHYS(sizeof place - 1), place) < 0) {
        *error = -errno;
        goto fail;
    }
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++) {
        const char *end = strrchr(place, '/');
        expected[6] = (char)('0' + MODELS[i].interface);
        if (info.bustype == BUS_USB && (uint16_t)info.vendor == 0x1532 && (uint16_t)info.product == MODELS[i].product &&
            end && !strcmp(end, expected))
            found.model = &MODELS[i];
    }
    if (!found.model) {
        *error = -ENODEV;
        goto fail;
    }
    *error = version(&found);
    if (*error < 0)
        goto fail;
    pthread_mutex_lock(&lock);
    d = closed;
    if (d)
        closed = d->next;
    pthread_mutex_unlock(&lock);
    if (!d)
        d = malloc(sizeof *d);
    if (!d) {
        *error = -ENOMEM;
        goto fail;
    }
    *d = found;
    *error = 0;
    return d;
fail:
    if (found.fd >= 0)
        close(found.fd);
    return NULL;
}

static int frame(struct v4_device *d, const uint8_t *rgb, size_t length)
{
    const struct model *m = d->model;
    const size_t width = m->columns * 3u;
    uint8_t arguments[5 + MAX_COLUMNS * 3] = {0};
    if (!rgb || length != m->rows * width)
        return -EINVAL;
    int64_t early = FRAME_GAP_NS - since(&d->last_frame);
    if (early > 0 && early <= FRAME_GAP_NS)
        pause_ns((long)early);
    int refresh = !d->drawn || since(&d->last_refresh) >= REFRESH_NS, changed = 0, error = 0;
    clock_gettime(CLOCK_MONOTONIC, &d->last_frame);
    if (refresh)
        d->last_refresh = d->last_frame;
    d->drawn = 0; /* until every report has gone out, so an error leads to a full resend */
    for (uint8_t row = 0; row < m->rows && !error; row++, rgb += width) {
        if (!refresh && !memcmp(d->shown[row], rgb, width))
            continue;
        arguments[2] = row;
        arguments[4] = m->columns - 1;
        memcpy(arguments + 5, rgb, width);
        memcpy(d->shown[row], rgb, width);
        error = send_report(d, CLASS_LIGHT, SET_FRAME, FRAME_SIZE, arguments, 5 + width);
        changed = 1;
    }
    if (changed && !error)
        error = set_effect(d, 0, EFFECT_FRAME, SHOW_FRAME_SIZE); /* show the rows just sent */
    d->drawn = !error;
    return error;
}

/* Show one frame: rows * columns * 3 bytes of RGB. Returns 0 or a negative error. */
int v4_frame(struct v4_device *d, const uint8_t *rgb, size_t length)
{
    RETURN_LOCKED(d, frame(d, rgb, length));
}

static int release(struct v4_device *d)
{
    d->drawn = 0;
    return set_effect(d, d->model->light, EFFECT_SPECTRUM, SPECTRUM_SIZE);
}

/* Hand the lights back to the device's own spectrum effect, without storing it. */
int v4_release(struct v4_device *d)
{
    RETURN_LOCKED(d, release(d));
}
