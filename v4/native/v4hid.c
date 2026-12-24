/*
 * v4hid: the lights of a Razer BlackWidow V4 and Goliathus Extended Chroma, over Linux hidraw.
 *
 * It runs in user space, so a mistake here can end this program but not the system. Safety rules:
 *
 *  1. Only these two USB products, and only the interface that carries lighting. Checked on the
 *     open file itself, not on its name.
 *  2. Nothing is written until the device has answered a read-only version query.
 *  3. allowed() is the only way out. It passes the version and serial number queries, light frames,
 *     and what the tables EFFECTS and SETTINGS list. Firmware, device mode and key maps are never sent.
 *  4. The first argument is the storage byte, and it is 0 (STORE_NONE) in every report, so the
 *     device's flash memory is not written and unplugging brings back its own settings.
 *     Polling rate is the one command where nobody has documented what that argument means.
 *  5. Reports are spaced out, and rows that did not change are not sent again.
 *  6. A setting is read before it is changed; one that can't be read is left alone. v4_release
 *     puts back what was there, unless the caller asked to keep the new value.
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
enum { CLASS_INFO = 0x00, GET_VERSION = 0x81, GET_SERIAL = 0x82, GET_LAYOUT = 0x86, CLASS_LIGHT = 0x0F, SET_EFFECT = 0x02, SET_FRAME = 0x03 };
enum { STORE_NONE = 0x00, EFFECT_SPECTRUM = 0x03, EFFECT_FRAME = 0x08 };
enum { SERIAL_TRANSACTION = 0xFF, SERIAL_SIZE = 0x16 }; /* 22 characters, for both devices */
enum { LAYOUT_TRANSACTION = 0xFF, LAYOUT_SIZE = 0x02, KEYBOARD = 0x0287 }; /* OpenRazer asks only keyboards */
enum { VERSION_SIZE = 0x02, FRAME_SIZE = 0x47, SHOW_FRAME_SIZE = 0x0C, EFFECT_SIZE = 0x06 };
enum { REPLY_NEW = 0x00, REPLY_BUSY = 0x01, REPLY_OK = 0x02, REPLY_REFUSED = 0x03, REPLY_TIMEOUT = 0x04, REPLY_UNSUPPORTED = 0x05 };
/* What calls return besides the errors of the system itself. v4/controls.py has the same list. */
enum {
    UNSUPPORTED = -EOPNOTSUPP, /* this device has no such feature, or says so */
    REFUSED = -EREMOTEIO,      /* the device understood, and said no */
    NO_ANSWER = -ETIMEDOUT,    /* still busy or silent after the last attempt */
    ODD_ANSWER = -EPROTO,      /* an answer to something else, or a value that makes no sense */
    NO_EFFECT = -EBADMSG,      /* the device said yes, but reading back gives another value */
    TOO_SOON = -EAGAIN,        /* nothing was sent; try again with the newest value */
};
#define REPORT_GAP_NS 600000L   /* the pause OpenRazer leaves after each report */
#define FRAME_GAP_NS 15000000L  /* at most 66 frames per second */
#define REFRESH_NS 1000000000L  /* resend everything, in case Fn keys changed the effect */
#define CHANGE_GAP_NS 50000000L /* between two changes of one setting, as from a dragged slider */
#define POLLING_GAP_NS 1000000000L /* the keyboard may reconnect after each change */

struct model {
    uint16_t product;
    uint8_t interface, transaction, version_transaction, light, rows, columns;
    uint32_t effects; /* one bit for each effect_name */
};
/* Effects that run in the device itself. The order is part of the interface. */
enum effect_name {
    NONE, STATIC, SPECTRUM, BREATHING_RANDOM, BREATHING_ONE, BREATHING_TWO, WAVE, WHEEL,
    REACTIVE, STARLIGHT_RANDOM, STARLIGHT_ONE, STARLIGHT_TWO, EFFECTS_COUNT
};
/* Arguments: storage, light, id, mode, speed, number of colors, colors. `option` says which of
 * them is the caller's (3: direction 1..options, 4: speed 1..options), or 0 if there is none. */
static const struct effect { uint8_t id, mode, speed, colors, option, options; } EFFECTS[EFFECTS_COUNT] = {
    [NONE] = {0x00, 0, 0, 0, 0, 0},
    [STATIC] = {0x01, 0, 0, 1, 0, 0},
    [SPECTRUM] = {EFFECT_SPECTRUM, 0, 0, 0, 0, 0},
    [BREATHING_RANDOM] = {0x02, 0, 0, 0, 0, 0},
    [BREATHING_ONE] = {0x02, 1, 0, 1, 0, 0},
    [BREATHING_TWO] = {0x02, 2, 0, 2, 0, 0},
    [WAVE] = {0x04, 0, 0x28, 0, 3, 2}, /* OpenRazer always sends speed 0x28; no other is tried here */
    [WHEEL] = {0x0A, 0, 0x28, 0, 3, 2},
    [REACTIVE] = {0x05, 0, 0, 1, 4, 4},
    [STARLIGHT_RANDOM] = {0x07, 0, 0, 0, 4, 3},
    [STARLIGHT_ONE] = {0x07, 0, 0, 1, 4, 3},
    [STARLIGHT_TWO] = {0x07, 0, 0, 2, 4, 3},
};
#define PAD_EFFECTS (1u << NONE | 1u << STATIC | 1u << SPECTRUM | 1u << BREATHING_RANDOM | \
                     1u << BREATHING_ONE | 1u << BREATHING_TWO | 1u << REACTIVE)

static const struct model MODELS[] = {
    {0x0287, 3, 0x1F, 0xFF, 0x05, 8, 23, (1u << EFFECTS_COUNT) - 1}, /* BlackWidow V4 */
    {0x0C02, 0, 0x3F, 0x3F, 0x00, 1, 1, PAD_EFFECTS}, /* Goliathus Extended Chroma */
};

/* One value each. The order is part of the interface. */
enum setting_name { BRIGHTNESS, GAME_MODE, MACRO_LIGHT, MACRO_BLINK, POLLING, SETTINGS_COUNT };
/* Arguments: storage, light, value. For polling: argument 0, value. OpenRazer sends 0 as that
 * first argument and does not know its meaning: "maybe varstore?". So 0 is all that is sent.
 * OpenRazer uses storage 1 for all of these but MACRO_BLINK. Whether the keyboard takes storage 0
 * here is only known once a value has been read back from it: hence NO_EFFECT.
 * read == 0: the device can't tell. OpenRazer never asks the mousepad for its brightness either. */
static const struct setting {
    uint16_t product;
    uint8_t name, class, write, read, write_transaction, read_transaction, size, read_size, light, value;
} SETTINGS[] = {
    {0x0287, BRIGHTNESS, 0x0F, 0x04, 0x84, 0x1F, 0x1F, 3, 3, 0x05, 2},
    {0x0287, GAME_MODE, 0x03, 0x00, 0x80, 0xFF, 0xFF, 3, 3, 0x08, 2},
    {0x0287, MACRO_LIGHT, 0x03, 0x00, 0x80, 0xFF, 0xFF, 3, 3, 0x07, 2},
    {0x0287, MACRO_BLINK, 0x03, 0x02, 0x82, 0x1F, 0xFF, 3, 3, 0x07, 2},
    {0x0287, POLLING, 0x00, 0x40, 0xC0, 0x1F, 0x1F, 2, 1, 0, 1},
    {0x0C02, BRIGHTNESS, 0x0F, 0x04, 0, 0x3F, 0, 3, 0, 0x00, 2},
};
enum { SETTINGS_ROWS = sizeof SETTINGS / sizeof *SETTINGS };

struct v4_device {
    int fd, drawn;
    const struct model *model;
    struct timespec last_frame, last_refresh;
    uint8_t shown[MAX_ROWS][MAX_COLUMNS * 3];
    int keep_effect;
    struct { uint8_t saved, before; } settings[SETTINGS_COUNT]; /* to put back on release */
    struct timespec changed[SETTINGS_COUNT + 1];                /* the last one is for effects */
    uint8_t brightness;                                         /* the last one set, for the mousepad */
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

static int valid(uint8_t setting, uint8_t value)
{
    if (setting == POLLING) /* 8000 Hz divided by 1, 2, 4 ... 64 */
        return value && value <= 0x40 && !(value & (value - 1));
    return setting == BRIGHTNESS || value <= 1;
}

/* The number of arguments the report may use, or -1 if it is not on the list. */
static int listed(const struct model *model, const uint8_t *report)
{
    const uint8_t transaction = report[1], size = report[5], class = report[6], command = report[7];
    const uint8_t *a = report + ARGUMENTS;
    if (class == CLASS_INFO && command == GET_VERSION)
        return size == VERSION_SIZE && transaction == model->version_transaction ? 0 : -1;
    if (class == CLASS_INFO && command == GET_SERIAL)
        return size == SERIAL_SIZE && transaction == SERIAL_TRANSACTION ? 0 : -1;
    if (class == CLASS_INFO && command == GET_LAYOUT)
        return model->product == KEYBOARD && size == LAYOUT_SIZE && transaction == LAYOUT_TRANSACTION ? 0 : -1;
    if (class == CLASS_LIGHT && command == SET_FRAME)
        return size == FRAME_SIZE && transaction == model->transaction && !a[1] && a[2] < model->rows && !a[3] &&
               a[4] == model->columns - 1 ? 5 + model->columns * 3 : -1;
    if (class == CLASS_LIGHT && command == SET_EFFECT) {
        if (transaction != model->transaction)
            return -1;
        if (a[2] == EFFECT_FRAME)
            return size == SHOW_FRAME_SIZE && !a[1] ? 3 : -1;
        for (int i = 0; i < EFFECTS_COUNT; i++) {
            const struct effect *e = &EFFECTS[i];
            if (!(model->effects >> i & 1) || a[1] != model->light || a[2] != e->id || a[5] != e->colors ||
                size != EFFECT_SIZE + 3 * e->colors)
                continue;
            if ((e->option == 3 ? a[3] >= 1 && a[3] <= e->options : a[3] == e->mode) &&
                (e->option == 4 ? a[4] >= 1 && a[4] <= e->options : a[4] == e->speed))
                return 6 + 3 * e->colors;
        }
        return -1;
    }
    for (int i = 0; i < SETTINGS_ROWS; i++) {
        const struct setting *s = &SETTINGS[i];
        if (s->product != model->product || s->class != class || (s->value == 2 && a[1] != s->light))
            continue;
        if (command == s->write && size == s->size && transaction == s->write_transaction && valid(s->name, a[s->value]))
            return s->value + 1;
        if (s->read && command == s->read && size == s->read_size && transaction == s->read_transaction)
            return s->value == 2 ? 2 : 0;
    }
    return -1;
}

/* Every byte is checked, apart from the colors and the checksum. */
static int allowed(const struct model *model, const uint8_t *report)
{
    const int used = listed(model, report);
    if (used < 0 || report[ARGUMENTS] != STORE_NONE)
        return 0;
    if (report[0] || report[2] || report[3] || report[4] || report[CHECKSUM + 1])
        return 0;
    for (int i = ARGUMENTS + used; i < CHECKSUM; i++)
        if (report[i])
            return 0;
    return 1;
}

/* `out` and `in` have one extra leading byte: hidraw's report number, always 0 here. */
static int send_report(struct v4_device *d, uint8_t transaction, uint8_t command_class, uint8_t command, uint8_t size,
                       const uint8_t *arguments, size_t count)
{
    uint8_t out[REPORT + 1] = {0}, *report = out + 1;
    if (count > CHECKSUM - ARGUMENTS)
        return -EINVAL;
    report[1] = transaction;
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

/* Send a report and read the whole answer to it into in[REPORT + 1]: the values are in
 * in[1 + ARGUMENTS] and on. Returns 0 or an error. */
static int query(struct v4_device *d, uint8_t transaction, uint8_t command_class, uint8_t command, uint8_t size,
                 const uint8_t *arguments, size_t count, uint8_t *in)
{
    const uint8_t *reply = in + 1;
    int status = send_report(d, transaction, command_class, command, size, arguments, count);
    if (!status)
        status = read_reply(d, in);
    if (status < 0)
        return status;
    if (status == REPLY_NEW || status == REPLY_TIMEOUT)
        return NO_ANSWER;
    if (reply[2] || reply[3] || reply[6] != command_class || reply[7] != command)
        return ODD_ANSWER;
    return status == REPLY_OK ? 0 : status == REPLY_REFUSED ? REFUSED : status == REPLY_UNSUPPORTED ? UNSUPPORTED : ODD_ANSWER;
}

static int version(struct v4_device *d)
{
    uint8_t in[REPORT + 1];
    int error = query(d, d->model->version_transaction, CLASS_INFO, GET_VERSION, VERSION_SIZE, NULL, 0, in);
    return error ? error : in[1 + ARGUMENTS] << 8 | in[2 + ARGUMENTS];
}

static int serial(struct v4_device *d, char *text)
{
    uint8_t in[REPORT + 1];
    int error = query(d, SERIAL_TRANSACTION, CLASS_INFO, GET_SERIAL, SERIAL_SIZE, NULL, 0, in), n = 0;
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

static int layout(struct v4_device *d)
{
    uint8_t in[REPORT + 1];
    if (d->model->product != KEYBOARD)
        return UNSUPPORTED;
    int error = query(d, LAYOUT_TRANSACTION, CLASS_INFO, GET_LAYOUT, LAYOUT_SIZE, NULL, 0, in);
    return error ? error : in[1 + ARGUMENTS];
}

/* The keyboard's code for its language version, 0 to 255, or a negative error. */
int v4_layout(struct v4_device *d)
{
    RETURN_LOCKED(d, layout(d));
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
    found.brightness = 255; /* OpenRazer: a mousepad always starts at full brightness */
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
    static const uint8_t show[3] = {STORE_NONE, 0, EFFECT_FRAME}; /* show the rows just sent */
    uint8_t arguments[5 + MAX_COLUMNS * 3] = {STORE_NONE};
    if (!rgb || length != m->rows * width)
        return -EINVAL;
    int64_t early = FRAME_GAP_NS - since(&d->last_frame);
    if (early > 0 && early <= FRAME_GAP_NS)
        pause_ns((long)early);
    int refresh = !d->drawn || since(&d->last_refresh) >= REFRESH_NS, changed = 0, error = 0;
    clock_gettime(CLOCK_MONOTONIC, &d->last_frame);
    if (refresh)
        d->last_refresh = d->last_frame;
    d->keep_effect = 0;
    d->drawn = 0; /* until every report has gone out, so an error leads to a full resend */
    for (uint8_t row = 0; row < m->rows && !error; row++, rgb += width) {
        if (!refresh && !memcmp(d->shown[row], rgb, width))
            continue;
        arguments[2] = row;
        arguments[4] = m->columns - 1;
        memcpy(arguments + 5, rgb, width);
        memcpy(d->shown[row], rgb, width);
        error = send_report(d, m->transaction, CLASS_LIGHT, SET_FRAME, FRAME_SIZE, arguments, 5 + width);
        changed = 1;
    }
    if (changed && !error)
        error = send_report(d, m->transaction, CLASS_LIGHT, SET_EFFECT, SHOW_FRAME_SIZE, show, sizeof show);
    d->drawn = !error;
    return error;
}

/* Show one frame: rows * columns * 3 bytes of RGB. Returns 0 or a negative error. */
int v4_frame(struct v4_device *d, const uint8_t *rgb, size_t length)
{
    RETURN_LOCKED(d, frame(d, rgb, length));
}

/* The arguments of an effect. Returns how many there are. */
static size_t describe(const struct model *m, const struct effect *e, uint8_t option, uint32_t color1, uint32_t color2, uint8_t *a)
{
    const uint32_t colors[2] = {color1, color2};
    a[0] = STORE_NONE, a[1] = m->light, a[2] = e->id, a[3] = e->mode, a[4] = e->speed, a[5] = e->colors;
    if (e->option)
        a[e->option] = option;
    for (int i = 0; i < e->colors; i++) {
        a[6 + 3 * i] = (uint8_t)(colors[i] >> 16);
        a[7 + 3 * i] = (uint8_t)(colors[i] >> 8);
        a[8 + 3 * i] = (uint8_t)colors[i];
    }
    return 6 + 3u * e->colors;
}

/* True once every `gap`, for each kind of change. */
static int too_soon(struct v4_device *d, int what, int64_t gap)
{
    if (since(&d->changed[what]) < gap)
        return 1;
    clock_gettime(CLOCK_MONOTONIC, &d->changed[what]);
    return 0;
}

static int run_effect(struct v4_device *d, int name, int option, uint32_t color1, uint32_t color2, int keep)
{
    uint8_t arguments[12], in[REPORT + 1];
    if (name < 0 || name >= EFFECTS_COUNT || !(d->model->effects >> name & 1))
        return UNSUPPORTED;
    const struct effect *e = &EFFECTS[name];
    if ((e->option ? option < 1 || option > e->options : option != 0) || color1 > 0xFFFFFF || color2 > 0xFFFFFF)
        return -EINVAL;
    if (too_soon(d, SETTINGS_COUNT, CHANGE_GAP_NS))
        return TOO_SOON;
    size_t count = describe(d->model, e, (uint8_t)option, color1, color2, arguments);
    d->drawn = 0; /* so the next frame is sent in full */
    int error = query(d, d->model->transaction, CLASS_LIGHT, SET_EFFECT, (uint8_t)(EFFECT_SIZE + 3 * e->colors), arguments, count, in);
    d->keep_effect = keep && !error;
    return error;
}

/* Run one of the device's own effects: a number from effect_name, its option (direction or speed,
 * from 1; 0 if it has none) and colors as 0xRRGGBB. With keep, v4_release leaves it running. */
int v4_effect(struct v4_device *d, int name, int option, uint32_t color1, uint32_t color2, int keep)
{
    RETURN_LOCKED(d, run_effect(d, name, option, color1, color2, keep));
}

static const struct setting *find(const struct v4_device *d, int name)
{
    for (int i = 0; i < SETTINGS_ROWS; i++)
        if (SETTINGS[i].product == d->model->product && SETTINGS[i].name == name)
            return &SETTINGS[i];
    return NULL;
}

static int read_setting(struct v4_device *d, const struct setting *s)
{
    const uint8_t arguments[2] = {STORE_NONE, s->light};
    uint8_t in[REPORT + 1];
    if (!s->read)
        return UNSUPPORTED;
    int error = query(d, s->read_transaction, s->class, s->read, s->read_size, arguments, s->value == 2 ? 2 : 0, in);
    const uint8_t *value = in + 1 + ARGUMENTS;
    if (error)
        return error;
    /* Game Mode and the macro light share a command, so an old answer may be about the other. */
    if ((s->value == 2 && value[1] != s->light) || !valid(s->name, value[s->value]))
        return ODD_ANSWER;
    return value[s->value];
}

/* Write it, and read it back where the device can tell. */
static int write_setting(struct v4_device *d, const struct setting *s, uint8_t value)
{
    uint8_t arguments[3] = {STORE_NONE, s->light, 0}, in[REPORT + 1];
    arguments[s->value] = value;
    int error = query(d, s->write_transaction, s->class, s->write, s->size, arguments, s->value + 1u, in);
    if (error)
        return error;
    if (s->read) {
        const int after = read_setting(d, s);
        return after < 0 ? after : after == value ? 0 : NO_EFFECT;
    }
    d->brightness = value;
    return 0;
}

static int get(struct v4_device *d, int name)
{
    const struct setting *s = find(d, name);
    return s ? read_setting(d, s) : UNSUPPORTED;
}

static int set(struct v4_device *d, int name, int value, int keep)
{
    const struct setting *s = find(d, name);
    if (!s)
        return UNSUPPORTED;
    if (value < 0 || value > 255 || !valid(s->name, (uint8_t)value))
        return -EINVAL;
    if (too_soon(d, name, name == POLLING ? POLLING_GAP_NS : CHANGE_GAP_NS))
        return TOO_SOON;
    const int now = s->read ? read_setting(d, s) : d->brightness, first = !d->settings[name].saved;
    if (now < 0)
        return now;
    int error = 0;
    if (now != value || !s->read) {
        if (first)
            d->settings[name].saved = 1, d->settings[name].before = (uint8_t)now;
        error = write_setting(d, s, (uint8_t)value);
        if (first && (error == UNSUPPORTED || error == REFUSED) && read_setting(d, s) == now)
            d->settings[name].saved = 0; /* so there is nothing to put back */
    }
    if (!error && (keep || value == d->settings[name].before))
        d->settings[name].saved = 0;
    return error;
}

/* Settings. Each reads as a value of 0 or more, or a negative error. With keep, the new value stays
 * after v4_release, until the device is unplugged. The mousepad has only brightness, and can't
 * tell what it is. */
int v4_brightness(struct v4_device *d) { RETURN_LOCKED(d, get(d, BRIGHTNESS)); }
int v4_set_brightness(struct v4_device *d, int value, int keep) { RETURN_LOCKED(d, set(d, BRIGHTNESS, value, keep)); }
/* Game Mode is this keyboard light, and by OpenRazer's description the mode itself. But OpenRazer
 * also blocks the Windows key in its own kernel module, so this alone may not lock that key. */
int v4_game_mode(struct v4_device *d) { RETURN_LOCKED(d, get(d, GAME_MODE)); }
int v4_set_game_mode(struct v4_device *d, int on, int keep) { RETURN_LOCKED(d, set(d, GAME_MODE, on, keep)); }
int v4_macro_light(struct v4_device *d) { RETURN_LOCKED(d, get(d, MACRO_LIGHT)); }
int v4_set_macro_light(struct v4_device *d, int on, int keep) { RETURN_LOCKED(d, set(d, MACRO_LIGHT, on, keep)); }
int v4_macro_blink(struct v4_device *d) { RETURN_LOCKED(d, get(d, MACRO_BLINK)); }
int v4_set_macro_blink(struct v4_device *d, int on, int keep) { RETURN_LOCKED(d, set(d, MACRO_BLINK, on, keep)); }

static int polling_rate(struct v4_device *d)
{
    const int code = get(d, POLLING);
    return code > 0 ? 8000 / code : code;
}

/* In Hz: 8000, 4000, 2000, 1000, 500, 250 or 125. The keyboard may reconnect after a change; then
 * this returns an error and the device has to be opened again, which also forgets the old rate. */
int v4_polling_rate(struct v4_device *d)
{
    RETURN_LOCKED(d, polling_rate(d));
}

int v4_set_polling_rate(struct v4_device *d, int hz, int keep)
{
    const int code = hz >= 125 && hz <= 8000 && 8000 % hz == 0 ? 8000 / hz : -1;
    RETURN_LOCKED(d, set(d, POLLING, code, keep));
}

/* What a model has, for the window to show. Needs no open device. Returns 0 or -ENODEV. */
struct v4_abilities {
    uint8_t rows, columns, settings, readable; /* one bit for each setting_name */
    uint8_t effects[EFFECTS_COUNT];            /* 1 if the device has it */
    uint8_t options[EFFECTS_COUNT];            /* directions or speeds: 1 to this, 0 if none */
    uint8_t colors[EFFECTS_COUNT];
};
int v4_abilities(int product, struct v4_abilities *out)
{
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++) {
        const struct model *m = &MODELS[i];
        if (m->product != product)
            continue;
        *out = (struct v4_abilities){.rows = m->rows, .columns = m->columns};
        for (int e = 0; e < EFFECTS_COUNT; e++) {
            out->effects[e] = m->effects >> e & 1;
            out->options[e] = EFFECTS[e].options;
            out->colors[e] = EFFECTS[e].colors;
        }
        for (int s = 0; s < SETTINGS_ROWS; s++)
            if (SETTINGS[s].product == product) {
                out->settings |= (uint8_t)(1 << SETTINGS[s].name);
                out->readable |= (uint8_t)(!!SETTINGS[s].read << SETTINGS[s].name);
            }
        return 0;
    }
    return -ENODEV;
}

static int release(struct v4_device *d)
{
    uint8_t arguments[12];
    int error = 0;
    for (int row = 0; row < SETTINGS_ROWS; row++) {
        const struct setting *s = &SETTINGS[row];
        if (s->product != d->model->product || !d->settings[s->name].saved)
            continue;
        int failed = write_setting(d, s, d->settings[s->name].before);
        if (!failed)
            d->settings[s->name].saved = 0;
        else if (!error)
            error = failed;
    }
    d->drawn = 0;
    if (d->keep_effect)
        return error;
    size_t count = describe(d->model, &EFFECTS[SPECTRUM], 0, 0, 0, arguments);
    int failed = send_report(d, d->model->transaction, CLASS_LIGHT, SET_EFFECT, EFFECT_SIZE, arguments, count);
    return error ? error : failed;
}

/* Put back the settings that were changed, then hand the lights back to the device's own spectrum
 * effect, without storing it. Returns 0 or the first error; it always tries everything. */
int v4_release(struct v4_device *d)
{
    RETURN_LOCKED(d, release(d));
}
