/*
 * v4hid: the lights of Razer devices, over Linux hidraw. The BlackWidow V4 and the Goliathus Extended
 * Chroma were tried on real ones. The others get only frames of colors, as OpenRazer sends them.
 *
 * First comes what any light on USB HID needs: hid_open, hid_send, hid_read. Then what is Razer's.
 *
 * It runs in user space, so a mistake here can end this program but not the system. Safety rules:
 *
 *  1. Only the USB products in MODELS, and only the interface that carries lighting. Checked on the
 *     open file itself, not on its name.
 *  2. Nothing is written until the device has answered a read-only version query.
 *  3. allowed() is the only way out. It passes the version and serial number queries, light frames,
 *     and what the tables EFFECTS and SETTINGS list. Firmware, device mode and key maps are never sent.
 *     Models without effects in MODELS get even less, see only_colors().
 *  4. Every report about light that has a storage byte has 0 (STORE_NONE) in it, so the device's flash
 *     memory is not written and unplugging brings back its own settings. It is the first argument, but the
 *     second of the older command that shows a frame. An effect without that byte is not stored.
 *     The one exception is v4_store_effect, for what the user keeps in the device on purpose: one report,
 *     never a frame, never repeated. OpenRazer stores every effect of these models, on each change.
 *     v4/devices/controls.py asks the user first and counts them.
 *     Polling rate is the one command where nobody has documented what that argument means.
 *  5. Reports are spaced out, and rows that did not change are not sent again.
 *  6. A setting is read before it is changed; one that can't be read is left alone. v4_release
 *     puts back what was there, unless the caller asked to keep the new value.
 *  7. What GEAR lists is not about light: resolution, sleep time and so on of mice and keyboards. Its
 *     writes are the only ones that a device may keep in its memory, as OpenRazer knows no other form
 *     of them. So they never repeat, go out only if the value is another one, and are never put back:
 *     that would be one more. v4/devices/controls.py asks the user first and counts them.
 *     A model with 0 rows in MODELS has no lights that this driver sets: it gets the version and what GEAR has, and nothing else.
 *
 * Report: 90 bytes. status, transaction, remaining(2), protocol, size, class, command,
 * arguments(80), checksum (xor of bytes 2..87), reserved. The protocol was documented by the
 * OpenRazer project; the smoke test compares every report here with OpenRazer's own code.
 *
 * The numbers in MODELS come from OpenRazer 3.12.1 (GPL-2.0-or-later), driver/razerkbd_driver.c, razermouse_driver.c,
 * razeraccessory_driver.c and razerchromacommon.c, Copyright (c) 2015 Terri Cain, and razercommon.c, Copyright (c) 2015 Tim Theede,
 * 2015 Terri Cain. So do those in GEAR and the messages in ASKS, with daemon/openrazer_daemon/hardware (the largest resolution of each) and
 * dbus_services/dbus_methods/nagahex.py (how a resolution becomes one byte).
 *
 * Models whose row in makers/razer.json names only OpenRGB come from OpenRGB (https://gitlab.com/CalcProgrammer1/OpenRGB, commit a4d6ce27,
 * GPL-2.0-or-later), Controllers/RazerController: RazerController/RazerController.cpp by Adam Honse (CalcProgrammer1), 22 Jan 2021 (lines
 * 207-258, 795-832, 933-952, 974-992: the same four reports), RazerDevices.cpp and RazerControllerDetect.cpp (the numbers). Facts only. OpenRGB asks
 * these for their effects and serial number too, and writes a brightness; this driver doesn't.
 */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

/* ---- What any light on USB HID needs ---- */

#define ANSWER_NS 250000000L     /* how long a device may say that it is busy */
#define LOOK_NS 10000000L         /* the longest pause between two looks for its answer, unless the device needs more */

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

/* Open a hidraw node and say what it is. The interface is -1 for anything but one of a USB device.
 * Returns the file or a negative error. */
static int hid_open(const char *path, struct hidraw_devinfo *info, int *interface)
{
    char place[256] = "";
    int fd = open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0)
        return -errno;
    if (flock(fd, LOCK_EX | LOCK_NB)) { /* another copy of this driver has it. No other program asks for this lock */
        close(fd);
        return -EBUSY;
    }
    if (ioctl(fd, HIDIOCGRAWINFO, info) < 0 || ioctl(fd, HIDIOCGRAWPHYS(sizeof place - 1), place) < 0) {
        int error = -errno;
        close(fd);
        return error;
    }
    const char *end = strrchr(place, '/');
    int known = end && !strncmp(end, "/input", 6) && end[6] >= '0' && end[6] <= '9' && !end[7];
    *interface = info->bustype == BUS_USB && known ? end[6] - '0' : -1;
    return fd;
}

/* The one way out. `allowed` is the verdict of the family's own list on this very report. `out` begins
 * with the report number. Every device needs its pause before the next one. */
static int hid_send(int fd, uint8_t *out, size_t size, long gap_ns, int allowed)
{
    if (!allowed)
        return -EPERM;
    int result = ioctl(fd, HIDIOCSFEATURE(size), out);
    int error = result < 0 ? -errno : (size_t)result == size ? 0 : -EIO;
    pause_ns(gap_ns);
    return error;
}

/* Read a report into in[size], again for as long as in[at] says `busy`, but not forever, and after longer and longer pauses. */
static int hid_read(int fd, uint8_t *in, size_t size, long gap_ns, size_t at, uint8_t busy)
{
    for (long waited = 0, wait = gap_ns; waited < ANSWER_NS; waited += wait, wait = wait * 2 < LOOK_NS ? wait * 2 : gap_ns > LOOK_NS ? gap_ns : LOOK_NS) {
        memset(in, 0, size);
        int result = ioctl(fd, HIDIOCGFEATURE(size), in);
        if (result < 0)
            return -errno;
        if ((size_t)result != size)
            return -EPROTO;
        if (in[at] != busy)
            return 0;
        pause_ns(wait);
    }
    return -ETIMEDOUT;
}

/* ---- What is Razer's ---- */

enum { REPORT = 90, ARGUMENTS = 8, CHECKSUM = 88, MAX_ROWS = 9, MAX_COLUMNS = 25 };
enum { CLASS_INFO = 0x00, GET_VERSION = 0x81, GET_SERIAL = 0x82, GET_LAYOUT = 0x86, CLASS_LIGHT = 0x0F, SET_EFFECT = 0x02, SET_FRAME = 0x03 };
enum { CLASS_OLD_LIGHT = 0x03, OLD_EFFECT = 0x0A, OLD_FRAME = 0x0B, OLD_ONE_ROW = 0x0C, OLD_MOUSE_EFFECT = 0x0D };
enum { OLD_EFFECT_SPECTRUM = 0x04, OLD_EFFECT_FRAME = 0x05 };
enum { STORE_NONE = 0x00, STORE_KEEP = 0x01, EFFECT_SPECTRUM = 0x03, EFFECT_FRAME = 0x08 };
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
#define FRAME_GAP_NS 15000000L  /* at most 66 frames per second */
#define REFRESH_NS 1000000000L  /* resend everything, in case Fn keys changed the effect */
#define CHANGE_GAP_NS 50000000L /* between two changes of one setting, as from a dragged slider */
#define POLLING_GAP_NS 1000000000L /* the keyboard may reconnect after each change */

/* How a model gets the colors of a row and is told to show them. The size is a number in the report,
 * not its length: OpenRazer's is always the same, that of the EXACT ones counts the arguments. STANDARD
 * has the number of a frame where EXTENDED has the storage byte. */
enum frames { EXTENDED, EXTENDED_EXACT, STANDARD, ONE_ROW, STANDARD_EXACT };
/* How its lights are handed back to its own spectrum effect. */
enum back { BACK_EXTENDED, BACK_MOUSE, BACK_STANDARD, BACK_NONE /* it stops when it gets an effect: a soft white frame */ };

struct model {
    uint16_t product;
    uint8_t interface, frames, transaction, show_transaction, back_transaction, version_transaction, back;
    uint8_t lights[4], lights_count; /* each gets the effect that hands it back */
    uint8_t no_checksum;             /* OpenRazer sends the frames of these with 0 in its place */
    uint16_t pause_us;               /* what OpenRazer leaves after each report */
    uint8_t rows, columns;
    uint32_t effects;                /* one bit for each effect_name; with none, it gets only colors */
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
    {0x0287, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 8, 23, (1u << EFFECTS_COUNT) - 1}, /* BlackWidow V4 */
    {0x0C02, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 1, PAD_EFFECTS}, /* Goliathus Extended Chroma */
    // make_razer.py writes from here: tests/support/make_razer.py, from OpenRazer's source. None of these was tried.
    {0x0044, 0, ONE_ROW, 0x80, 0xFF, 0xFF, 0xFF, BACK_STANDARD, {0x00}, 1, 0, 600, 1, 15, 0}, /* Mamba (Wired) */
    {0x0045, 0, ONE_ROW, 0x80, 0x80, 0xFF, 0xFF, BACK_STANDARD, {0x00}, 1, 0, 600, 1, 15, 0}, /* Mamba (Wireless) */
    {0x0046, 0, ONE_ROW, 0xFF, 0xFF, 0xFF, 0xFF, BACK_STANDARD, {0x00}, 1, 0, 600, 1, 16, 0}, /* Mamba Tournament Edition */
    {0x004C, 0, ONE_ROW, 0xFF, 0xFF, 0xFF, 0xFF, BACK_STANDARD, {0x00}, 1, 0, 600, 1, 21, 0}, /* Diamondback Chroma */
    {0x0050, 0, STANDARD, 0x3F, 0x3F, 0x3F, 0x3F, BACK_MOUSE, {0x04, 0x01, 0x05}, 3, 0, 600, 1, 3, 0}, /* Naga Hex V2 */
    {0x0053, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_MOUSE, {0x04, 0x01, 0x05}, 3, 0, 600, 1, 3, 0}, /* Naga Chroma */
    {0x0059, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04, 0x01, 0x11, 0x10}, 4, 0, 600, 1, 16, 0}, /* Lancehead (Wired) */
    {0x005A, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04, 0x01, 0x11, 0x10}, 4, 0, 600, 1, 16, 0}, /* Lancehead (Wireless) */
    {0x005C, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04, 0x01}, 2, 0, 600, 1, 2, 0}, /* DeathAdder Elite */
    {0x0060, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04, 0x01, 0x11, 0x10}, 4, 0, 600, 1, 16, 0}, /* Lancehead Tournament Edition */
    {0x0064, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04, 0x01}, 2, 0, 600, 1, 2, 0}, /* Basilisk */
    {0x0065, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04}, 1, 0, 600, 1, 1, 0}, /* Basilisk Essential */
    {0x0067, 0, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 3, 0}, /* Naga Trinity */
    {0x0069, 0, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 1000, 1, 2, 0}, /* Mamba Hyperflux (Wired) */
    {0x006A, 0, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 1, 0}, /* Abyssus Elite (D.Va Edition) */
    {0x006B, 0, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 1, 0}, /* Abyssus Essential */
    {0x006C, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x04, 0x01, 0x11, 0x10}, 4, 0, 600, 1, 20, 0}, /* Mamba Elite (Wired) */
    {0x006E, 0, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 2, 0}, /* DeathAdder Essential */
    {0x006F, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04, 0x01, 0x11, 0x10}, 4, 0, 31000, 1, 16, 0}, /* Lancehead Wireless (Receiver) */
    {0x0070, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04, 0x01, 0x11, 0x10}, 4, 0, 31000, 1, 16, 0}, /* Lancehead Wireless (Wired) */
    {0x0071, 0, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 2, 0}, /* DeathAdder Essential (White Edition) */
    {0x0072, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04, 0x01}, 2, 0, 31000, 1, 16, 0}, /* Mamba Wireless (Receiver) */
    {0x0073, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04, 0x01}, 2, 0, 31000, 1, 16, 0}, /* Mamba Wireless (Wired) */
    {0x0078, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x04}, 1, 0, 600, 1, 1, 0}, /* Viper */
    {0x007A, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x04}, 1, 0, 59900, 1, 1, 0}, /* Viper Ultimate (Wired) */
    {0x007B, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x04}, 1, 0, 59900, 1, 1, 0}, /* Viper Ultimate (Wireless) */
    {0x007C, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04}, 1, 0, 59900, 1, 1, 0}, /* DeathAdder V2 Pro (Wired) */
    {0x007D, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04}, 1, 0, 59900, 1, 1, 0}, /* DeathAdder V2 Pro (Wireless) */
    {0x007E, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 1, 0}, /* Mouse Dock */
    {0x0084, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_NONE, {0x04, 0x01}, 2, 0, 600, 1, 1, 0}, /* DeathAdder V2 */
    {0x0085, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x04, 0x01}, 2, 0, 600, 1, 2, 0}, /* Basilisk V2 */
    {0x0086, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x04, 0x01, 0x11, 0x10}, 4, 0, 31000, 1, 14, 0}, /* Basilisk Ultimate (Wired) */
    {0x0088, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x04, 0x01, 0x11, 0x10}, 4, 0, 31000, 1, 14, 0}, /* Basilisk Ultimate (Receiver) */
    {0x008A, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x04}, 1, 0, 600, 1, 1, 0}, /* Viper Mini */
    {0x008C, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x04}, 1, 0, 600, 1, 1, 0}, /* DeathAdder V2 Mini */
    {0x008D, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x04, 0x01, 0x10}, 3, 0, 600, 1, 3, 0}, /* Naga Left-Handed Edition */
    {0x008F, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_MOUSE, {0x05}, 1, 0, 600, 1, 3, 0}, /* Naga Pro (Wired) */
    {0x0090, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_MOUSE, {0x05}, 1, 0, 31000, 1, 3, 0}, /* Naga Pro (Wireless) */
    {0x0091, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 1, 0}, /* Viper 8KHz */
    {0x0093, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 1000, 1, 3, 0}, /* Naga Classic */
    {0x0096, 3, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x01, 0x11}, 2, 0, 600, 1, 2, 0}, /* Naga X */
    {0x0098, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 1000, 1, 2, 0}, /* DeathAdder Essential (2021) */
    {0x0099, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 11, 0}, /* Basilisk V3 */
    {0x00A1, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x04}, 1, 0, 600, 1, 1, 0}, /* DeathAdder V2 Lite */
    {0x00A3, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 1, 0}, /* Cobra */
    {0x00A7, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 3, 0}, /* Naga V2 Pro (Wired) */
    {0x00A8, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 3, 0}, /* Naga V2 Pro (Wireless) */
    {0x00AA, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 13, 0}, /* Basilisk V3 Pro (Wired) */
    {0x00AB, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 13, 0}, /* Basilisk V3 Pro (Wireless) */
    {0x00AF, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 11, 0}, /* Cobra Pro (Wired) */
    {0x00B0, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 11, 0}, /* Cobra Pro (Wireless) */
    {0x00B9, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 1, 0}, /* Basilisk V3 X HyperSpeed */
    {0x00CB, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 13, 0}, /* Basilisk V3 35K */
    {0x00CC, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 13, 0}, /* Basilisk V3 Pro 35K (Wired) */
    {0x00CD, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 13, 0}, /* Basilisk V3 Pro 35K (Wireless) */
    {0x00D6, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 12, 0}, /* Basilisk V3 Pro 35K Phantom Green Edition (Wired) */
    {0x00D7, 0, EXTENDED, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 12, 0}, /* Basilisk V3 Pro 35K Phantom Green Edition (Wireless) */
    {0x00E2, 3, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 1000, 1, 13, 0}, /* Basilisk V4 Pro (Wired) */
    {0x00E3, 3, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 13, 0}, /* Basilisk V4 Pro (Wireless) */
    {0x00F1, 3, EXTENDED_EXACT, 0xFF, 0xFF, 0xFF, 0xFF, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 8, 0}, /* Mouse Dock V2 Pro */
    {0x0203, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 22, 0}, /* BlackWidow Chroma */
    {0x0204, 2, ONE_ROW, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 1, 12, 0}, /* DeathStalker Chroma */
    {0x0205, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade Stealth */
    {0x0209, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 22, 0}, /* BlackWidow Tournament Edition Chroma */
    {0x020F, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade QHD */
    {0x0210, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 25, 0}, /* Blade Pro (Late 2016) */
    {0x0211, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 22, 0}, /* BlackWidow Chroma (Overwatch) */
    {0x0215, 0, STANDARD, 0xFF, 0xFF, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 600, 1, 9, 0}, /* Core */
    {0x0216, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 22, 0}, /* BlackWidow X Chroma */
    {0x021A, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 22, 0}, /* BlackWidow X Tournament Edition Chroma */
    {0x021E, 2, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Ornata Chroma */
    {0x0220, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade Stealth (Late 2016) */
    {0x0221, 2, STANDARD, 0x3F, 0x3F, 0x3F, 0xFF, BACK_STANDARD, {0x00}, 1, 0, 600, 6, 22, 0}, /* BlackWidow Chroma V2 */
    {0x0224, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade (Late 2016) */
    {0x0225, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 25, 0}, /* Blade Pro (2017) */
    {0x0226, 2, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 9, 22, 0}, /* Huntsman Elite */
    {0x0227, 2, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Huntsman */
    {0x0228, 2, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* BlackWidow Elite */
    {0x022A, 2, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Cynosa Chroma */
    {0x022B, 2, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 1000, 4, 6, 0}, /* Tartarus V2 */
    {0x022D, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade Stealth (Mid 2017) */
    {0x022F, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 25, 0}, /* Blade Pro FullHD (2017) */
    {0x0232, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade Stealth (Late 2017) */
    {0x0233, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 (2018) */
    {0x0234, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade Pro 17 (2019) */
    {0x0239, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade Stealth (2019) */
    {0x023A, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Advanced (2019) */
    {0x023B, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Base (2018) */
    {0x023F, 2, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 1, 0}, /* Cynosa Lite */
    {0x0240, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Mercury (2018) */
    {0x0241, 2, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 6, 22, 0}, /* BlackWidow (2019) */
    {0x0243, 2, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 18, 0}, /* Huntsman Tournament Edition */
    {0x0244, 2, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 1, 21, 0}, /* Tartarus Pro */
    {0x0245, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Mercury (Mid 2019) */
    {0x0246, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 1, 1, 0}, /* Blade 15 Base (Mid 2019) */
    {0x024A, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 1, 1, 0}, /* Blade Stealth (Late 2019) */
    {0x024C, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade Pro (Late 2019) */
    {0x024D, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Studio Edition (2019) */
    {0x024E, 3, EXTENDED, 0x1F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* BlackWidow V3 */
    {0x0252, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 1, 1, 0}, /* Blade Stealth (Early 2020) */
    {0x0253, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Advanced (2020) */
    {0x0255, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 1, 16, 0}, /* Blade 15 Base (Early 2020) */
    {0x0256, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade Pro 17 (Early 2020) */
    {0x0257, 2, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 5, 15, 0}, /* Huntsman Mini */
    {0x0258, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 5, 16, 0}, /* BlackWidow V3 Mini HyperSpeed (Wired) */
    {0x0259, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 1, 16, 0}, /* Blade Stealth (Late 2020) */
    {0x025A, 2, EXTENDED, 0x1F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* BlackWidow V3 Pro (Wired) */
    {0x025C, 2, EXTENDED, 0x9F, 0x9F, 0x9F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 4900, 6, 22, 0}, /* BlackWidow V3 Pro (Wireless) */
    {0x025D, 2, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Ornata V2 */
    {0x025E, 2, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Cynosa V2 */
    {0x0266, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 8, 22, 0}, /* Huntsman V2 Analog */
    {0x0268, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Base (Late 2020) */
    {0x0269, 2, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 5, 15, 0}, /* Huntsman Mini (JP) */
    {0x026A, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Book 13 (2020) */
    {0x026B, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 18, 0}, /* Huntsman V2 TKL */
    {0x026C, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Huntsman V2 */
    {0x026D, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Advanced (Early 2021) */
    {0x026F, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 1, 16, 0}, /* Blade 15 Base (Early 2021) */
    {0x0270, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 14 (2021) */
    {0x0271, 3, EXTENDED, 0x9F, 0x9F, 0x9F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 4900, 5, 16, 0}, /* BlackWidow V3 Mini HyperSpeed (Wireless) */
    {0x0276, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Advanced (Mid 2021) */
    {0x0279, 2, STANDARD_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 17 Pro (Mid 2021) */
    {0x027A, 2, STANDARD_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_STANDARD, {0x00}, 1, 0, 1000, 1, 16, 0}, /* Blade 15 (2021 Base) */
    {0x0282, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 5, 15, 0}, /* Huntsman Mini Analog */
    {0x028A, 2, STANDARD_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 15 Advanced (Early 2022) */
    {0x028C, 2, STANDARD_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 14 (2022) */
    {0x028D, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 1, 600, 8, 23, 0}, /* BlackWidow V4 Pro */
    {0x028F, 2, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 1, 10, 0}, /* Ornata V3 */
    {0x0290, 2, EXTENDED, 0x9F, 0x9F, 0x9F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 4900, 6, 22, 0}, /* DeathStalker V2 Pro (Wireless) */
    {0x0292, 3, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* DeathStalker V2 Pro (Wired) */
    {0x0293, 2, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* BlackWidow V4 X */
    {0x0294, 2, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 1, 0}, /* Ornata V3 X */
    {0x0295, 3, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* DeathStalker V2 */
    {0x0296, 2, EXTENDED, 0x9F, 0x9F, 0x9F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 4900, 6, 17, 0}, /* DeathStalker V2 Pro TKL (Wireless) */
    {0x0298, 3, EXTENDED, 0x3F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 17, 0}, /* DeathStalker V2 Pro TKL (Wired) */
    {0x029D, 2, STANDARD_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_STANDARD, {0x00}, 1, 0, 1000, 6, 16, 0}, /* Blade 14 (2023) */
    {0x02A1, 2, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 1, 10, 0}, /* Ornata V3 */
    {0x02A2, 2, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 1, 0}, /* Ornata V3 X */
    {0x02A3, 2, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 1, 8, 0}, /* Ornata V3 Tenkeyless */
    {0x02A5, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 1, 600, 6, 16, 0}, /* BlackWidow V4 75% */
    {0x02A6, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Huntsman V3 Pro */
    {0x02A7, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Huntsman V3 Pro TKL */
    {0x02B0, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 5, 15, 0}, /* Huntsman V3 Pro Mini */
    {0x02B3, 3, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 6, 18, 0}, /* Blackwidow V4 Pro 75% (Wired) */
    {0x02B4, 2, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x05}, 1, 0, 31000, 6, 18, 0}, /* Blackwidow V4 Pro 75% (Wireless) */
    {0x02B9, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 5, 14, 0}, /* BlackWidow V4 Mini HyperSpeed (Wired) */
    {0x02BA, 3, EXTENDED, 0x9F, 0x9F, 0x9F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 4900, 5, 14, 0}, /* BlackWidow V4 Mini HyperSpeed (Wireless) */
    {0x02CD, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 1, 600, 6, 16, 0}, /* Joro */
    {0x02CF, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Huntsman V3 Pro 8KHz */
    {0x02D2, 2, EXTENDED, 0x9F, 0x9F, 0x9F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 4900, 6, 18, 0}, /* BlackWidow V4 Low-profile Tenkeyless HyperSpeed (Wireless) */
    {0x02D4, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 18, 0}, /* BlackWidow V4 Low-profile Tenkeyless HyperSpeed (Wired) */
    {0x02D5, 2, EXTENDED, 0x9F, 0x9F, 0x9F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 4900, 6, 18, 0}, /* BlackWidow V4 Tenkeyless HyperSpeed (Wireless) */
    {0x02D7, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 18, 0}, /* BlackWidow V4 Tenkeyless HyperSpeed (Wired) */
    {0x02E3, 2, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 5, 16, 0}, /* Reclusa X Mini 65% */
    {0x02E4, 3, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 6, 22, 0}, /* Huntsman V3 HE Magnetic Mini */
    {0x02EA, 3, EXTENDED, 0x1F, 0x1F, 0x1F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 22, 0}, /* Huntsman V3 HE Magnetic Tenkeyless 8KHz */
    {0x0517, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 2, 24, 0}, /* Nommo Chroma */
    {0x0518, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 2, 8, 0}, /* Nommo Pro */
    {0x0A24, 2, EXTENDED, 0x1F, 0x3F, 0x3F, 0xFF, BACK_EXTENDED, {0x05}, 1, 0, 600, 6, 18, 0}, /* BlackWidow V3 Tenkeyless */
    {0x0C00, 0, ONE_ROW, 0xFF, 0xFF, 0x3F, 0x3F, BACK_STANDARD, {0x00}, 1, 0, 600, 1, 15, 0}, /* Firefly */
    {0x0C01, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 1, 0}, /* Goliathus */
    {0x0C04, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 19, 0}, /* Firefly V2 */
    {0x0C05, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 19, 0}, /* Strider Chroma */
    {0x0C06, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 1, 0}, /* Goliathus Chroma 3XL */
    {0x0C08, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 17, 0}, /* Firefly V2 Pro */
    {0x0F03, 0, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 17, 0}, /* Tiamat 7.1 V2 */
    {0x0F08, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 15, 0}, /* Base Station Chroma */
    {0x0F09, 0, EXTENDED, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 4, 16, 0}, /* Chroma Hardware Development Kit (HDK) */
    {0x0F0D, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 16, 0}, /* Laptop Stand Chroma */
    {0x0F0E, 2, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 2, 16, 0}, /* Chroma PC Case Lighting Kit */
    {0x0F13, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 600, 4, 16, 0}, /* Lian Li O11 Dynamic - Razer Edition */
    {0x0F19, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 4, 0}, /* Kraken Kitty Edition */
    {0x0F1A, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 16, 0}, /* Core X Chroma */
    {0x0F1B, 0, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 4, 16, 0}, /* Seiren Emote */
    {0x0F1D, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 8, 0}, /* Mouse Bungee V3 Chroma */
    {0x0F20, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 8, 0}, /* Base Station V2 Chroma */
    {0x0F21, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 31000, 1, 12, 0}, /* Thunderbolt 4 Dock Chroma */
    {0x0F28, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x3F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 12, 0}, /* Raptor 27 (165Hz) */
    {0x0F2B, 0, EXTENDED_EXACT, 0x1F, 0x1F, 0x1F, 0x1F, BACK_EXTENDED, {0x00}, 1, 0, 600, 1, 15, 0}, /* Laptop Stand Chroma V2 */
    {0x0F52, 0, EXTENDED_EXACT, 0x3F, 0x3F, 0x3F, 0x3F, BACK_EXTENDED, {0x05}, 1, 0, 1000, 1, 12, 0}, /* Thunderbolt 5 Dock Chroma */
    {0x0015, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Naga: no lights */
    {0x001F, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Naga Epic: no lights */
    {0x0020, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Abyssus 1800: no lights */
    {0x002E, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Naga 2012: no lights */
    {0x002F, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Imperator 2012: no lights */
    {0x0032, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Ouroboros 2012: no lights */
    {0x0034, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Taipan: no lights */
    {0x0036, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Naga Hex (Red): no lights */
    {0x0037, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* DeathAdder 2013: no lights */
    {0x0038, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* DeathAdder 1800: no lights */
    {0x0039, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Orochi 2013: no lights */
    {0x003F, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Naga Epic Chroma (Wireless): no lights */
    {0x0040, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Naga 2014: no lights */
    {0x0041, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Naga Hex: no lights */
    {0x0042, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Abyssus 2014: no lights */
    {0x0048, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Orochi (Wired): no lights */
    {0x004F, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* DeathAdder 2000: no lights */
    {0x0054, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* DeathAdder 3500: no lights */
    {0x005B, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Abyssus V2: no lights */
    {0x005E, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* Abyssus 2000: no lights */
    {0x005F, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* DeathAdder 2000: no lights */
    {0x0077, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Pro Click (Receiver): no lights */
    {0x0080, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Pro Click (Wired): no lights */
    {0x0083, 0, EXTENDED, 0, 0, 0, 0xFF, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Basilisk X HyperSpeed: no lights */
    {0x009A, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Pro Click Mini (Receiver): no lights */
    {0x009C, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* DeathAdder V2 X HyperSpeed: no lights */
    {0x009E, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 59900, 0, 0, 0}, /* Viper Mini Signature Edition (Wired): no lights */
    {0x009F, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 59900, 0, 0, 0}, /* Viper Mini Signature Edition (Wireless): no lights */
    {0x00A5, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Viper V2 Pro (Wired): no lights */
    {0x00A6, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Viper V2 Pro (Wireless): no lights */
    {0x00B2, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 600, 0, 0, 0}, /* DeathAdder V3: no lights */
    {0x00B3, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 59900, 0, 0, 0}, /* HyperPolling Wireless Dongle: no lights */
    {0x00B4, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Naga V2 HyperSpeed (Receiver): no lights */
    {0x00B6, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* DeathAdder V3 Pro (Wired): no lights */
    {0x00B7, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* DeathAdder V3 Pro (Wireless): no lights */
    {0x00B8, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 59900, 0, 0, 0}, /* Viper V3 HyperSpeed: no lights */
    {0x00BE, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* DeathAdder V4 Pro (Wired): no lights */
    {0x00BF, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* DeathAdder V4 Pro (Wireless): no lights */
    {0x00C0, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Viper V3 Pro (Wired): no lights */
    {0x00C1, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 59900, 0, 0, 0}, /* Viper V3 Pro (Wireless): no lights */
    {0x00C2, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* DeathAdder V3 Pro (Wired): no lights */
    {0x00C3, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* DeathAdder V3 Pro (Wireless): no lights */
    {0x00C4, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* DeathAdder V3 HyperSpeed (Wired): no lights */
    {0x00C5, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* DeathAdder V3 HyperSpeed (Wireless): no lights */
    {0x00C7, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Pro Click V2 Vertical Edition (Wired): no lights */
    {0x00C8, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Pro Click V2 Vertical Edition (Wireless): no lights */
    {0x00D0, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Pro Click V2 (Wired): no lights */
    {0x00D1, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Pro Click V2 (Wireless): no lights */
    {0x00D3, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Basilisk Mobile (Wired): no lights */
    {0x00D4, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Basilisk Mobile (Receiver): no lights */
    {0x00DA, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Cobra HyperSpeed (Wired): no lights */
    {0x00DB, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Cobra HyperSpeed (Wireless): no lights */
    {0x00DE, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 31000, 0, 0, 0}, /* Viper V3 Pro SE (Wired): no lights */
    {0x00DF, 0, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 59900, 0, 0, 0}, /* Viper V3 Pro SE (Wireless): no lights */
    {0x00E5, 3, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 59900, 0, 0, 0}, /* Viper V4 Pro (Wired): no lights */
    {0x00E6, 3, EXTENDED, 0, 0, 0, 0x1F, BACK_EXTENDED, {0x00}, 0, 0, 59900, 0, 0, 0}, /* Viper V4 Pro (Wireless): no lights */
    // to here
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

/* What else mice and keyboards have. The order up to CHARGING is part of the interface. RATE_NEW is RATE in another message. */
/* DPI_BYTE and DPI_KEPT are DPI in other messages: one byte for each direction, and read from what is stored and not from what is in use. */
enum gear_name { DPI, STAGES, RATE, SLEEP, LOW_BATTERY, WHEEL_FREE, WHEEL_FASTER, WHEEL_SMART, BATTERY, CHARGING, GEAR_COUNT, RATE_NEW = GEAR_COUNT,
                 DPI_BYTE, DPI_KEPT };
enum { DPI_LEAST = 100, STAGES_MOST = 5, SLEEP_LEAST = 60, SLEEP_MOST = 900, LOW_LEAST = 0x0C, LOW_MOST = 0x3F, GEAR_VALUES = 1 + 2 * STAGES_MOST };
enum { BYTE_LEAST = 4 }; /* 3 would be 79 DPI */
/* The messages. `store` and `asked` are the first argument of the write and of the read, as OpenRazer sends them: STORE_KEEP is its
 * VARSTORE. It has no other form of the writes with one, so nobody knows whether a device takes 0 there. RATE, SLEEP and
 * LOW_BATTERY have no such argument, so nobody knows whether they are kept, and they are treated as if they were. write == 0: only to read. */
static const struct { uint8_t class, write, read, size, read_size, store, asked; } ASKS[] = {
    [DPI] = {0x04, 0x05, 0x85, 0x07, 0x07, STORE_KEEP, STORE_NONE},
    [STAGES] = {0x04, 0x06, 0x86, 0x26, 0x26, STORE_KEEP, STORE_KEEP},
    [RATE] = {0x00, 0x05, 0x85, 0x01, 0x01, 0, 0},
    [SLEEP] = {0x07, 0x03, 0x83, 0x02, 0x02, 0, 0},
    [LOW_BATTERY] = {0x07, 0x01, 0x81, 0x01, 0x01, 0, 0},
    [WHEEL_FREE] = {0x02, 0x14, 0x94, 0x02, 0x02, STORE_KEEP, STORE_KEEP},
    [WHEEL_FASTER] = {0x02, 0x16, 0x96, 0x02, 0x02, STORE_KEEP, STORE_KEEP},
    [WHEEL_SMART] = {0x02, 0x17, 0x97, 0x02, 0x02, STORE_KEEP, STORE_KEEP},
    [BATTERY] = {0x07, 0, 0x80, 0, 0x02, 0, 0},
    [CHARGING] = {0x07, 0, 0x84, 0, 0x02, 0, 0},
    [RATE_NEW] = {0x00, 0x40, 0xC0, 0x02, 0x01, 0, 0},
    [DPI_BYTE] = {0x04, 0x01, 0x81, 0x03, 0x03, 0, 0}, /* no byte says where it stays, so it counts as stored too */
    [DPI_KEPT] = {0x04, 0x05, 0x85, 0x07, 0x07, STORE_KEEP, STORE_KEEP},
};
/* Which model has what, and the transaction of its write and its read. `again`: this one gets the new polling rate a second time, with 1 as its
 * first argument and this transaction. `most`: the largest resolution; for a polling rate the codes that it takes, one bit each. */
static const struct gear { uint16_t product; uint8_t name, write, read, again; uint16_t most; } GEAR[] = {
    // make_razer.py writes gear from here: from OpenRazer's source. None of these was tried.
    {0x0015, DPI_BYTE, 0xFF, 0xFF, 0, 5600}, /* Naga */
    {0x0015, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x001F, DPI_BYTE, 0xFF, 0xFF, 0, 5600}, /* Naga Epic */
    {0x001F, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x001F, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x001F, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x001F, BATTERY, 0, 0xFF, 0, 0},
    {0x001F, CHARGING, 0, 0xFF, 0, 0},
    {0x0020, DPI_BYTE, 0xFF, 0xFF, 0, 1800}, /* Abyssus 1800 */
    {0x0020, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x002E, DPI_BYTE, 0xFF, 0xFF, 0, 5600}, /* Naga 2012 */
    {0x002E, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x002F, DPI_KEPT, 0xFF, 0xFF, 0, 6400}, /* Imperator 2012 */
    {0x002F, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0032, DPI, 0xFF, 0xFF, 0, 8200}, /* Ouroboros 2012 */
    {0x0032, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0032, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0032, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0032, BATTERY, 0, 0xFF, 0, 0},
    {0x0032, CHARGING, 0, 0xFF, 0, 0},
    {0x0034, DPI, 0xFF, 0xFF, 0, 8200}, /* Taipan */
    {0x0034, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0036, DPI_BYTE, 0xFF, 0xFF, 0, 5600}, /* Naga Hex (Red) */
    {0x0036, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0037, DPI_BYTE, 0xFF, 0xFF, 0, 6400}, /* DeathAdder 2013 */
    {0x0037, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0038, RATE, 0xFF, 0xFF, 0, 0x0B}, /* DeathAdder 1800 */
    {0x0039, DPI_KEPT, 0xFF, 0xFF, 0, 6400}, /* Orochi 2013 */
    {0x0039, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x003F, DPI, 0xFF, 0xFF, 0, 8200}, /* Naga Epic Chroma (Wireless) */
    {0x003F, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x003F, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x003F, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x003F, BATTERY, 0, 0xFF, 0, 0},
    {0x003F, CHARGING, 0, 0xFF, 0, 0},
    {0x0040, DPI, 0xFF, 0xFF, 0, 8200}, /* Naga 2014 */
    {0x0040, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0041, DPI_BYTE, 0xFF, 0xFF, 0, 5600}, /* Naga Hex */
    {0x0041, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0042, RATE, 0xFF, 0xFF, 0, 0x0B}, /* Abyssus 2014 */
    {0x0044, DPI, 0xFF, 0xFF, 0, 16000}, /* Mamba (Wired) */
    {0x0044, RATE, 0x3F, 0xFF, 0, 0x0B},
    {0x0044, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0044, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0044, BATTERY, 0, 0xFF, 0, 0},
    {0x0044, CHARGING, 0, 0xFF, 0, 0},
    {0x0045, DPI, 0xFF, 0xFF, 0, 16000}, /* Mamba (Wireless) */
    {0x0045, RATE, 0x3F, 0xFF, 0, 0x0B},
    {0x0045, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0045, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0045, BATTERY, 0, 0xFF, 0, 0},
    {0x0045, CHARGING, 0, 0xFF, 0, 0},
    {0x0046, DPI, 0xFF, 0xFF, 0, 16000}, /* Mamba Tournament Edition */
    {0x0048, DPI, 0xFF, 0xFF, 0, 8200}, /* Orochi (Wired) */
    {0x0048, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0048, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0048, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x004C, DPI, 0xFF, 0xFF, 0, 16000}, /* Diamondback Chroma */
    {0x004F, DPI, 0xFF, 0xFF, 0, 2000}, /* DeathAdder 2000 */
    {0x004F, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0050, DPI, 0x3F, 0x3F, 0, 16000}, /* Naga Hex V2 */
    {0x0050, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x0053, DPI, 0xFF, 0xFF, 0, 16000}, /* Naga Chroma */
    {0x0053, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0054, DPI, 0xFF, 0xFF, 0, 3500}, /* DeathAdder 3500 */
    {0x0054, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0059, DPI, 0x3F, 0x3F, 0, 16000}, /* Lancehead (Wired) */
    {0x0059, STAGES, 0xFF, 0xFF, 0, 16000},
    {0x0059, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x0059, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0059, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0059, BATTERY, 0, 0x3F, 0, 0},
    {0x0059, CHARGING, 0, 0x3F, 0, 0},
    {0x005A, DPI, 0x3F, 0x3F, 0, 16000}, /* Lancehead (Wireless) */
    {0x005A, STAGES, 0xFF, 0xFF, 0, 16000},
    {0x005A, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x005A, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x005A, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x005A, BATTERY, 0, 0x3F, 0, 0},
    {0x005A, CHARGING, 0, 0x3F, 0, 0},
    {0x005B, DPI, 0xFF, 0xFF, 0, 5000}, /* Abyssus V2 */
    {0x005B, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x005C, DPI, 0x3F, 0x3F, 0, 16000}, /* DeathAdder Elite */
    {0x005C, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x005E, DPI, 0xFF, 0xFF, 0, 2000}, /* Abyssus 2000 */
    {0x005E, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x005F, DPI, 0xFF, 0xFF, 0, 2000}, /* DeathAdder 2000 */
    {0x005F, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0060, DPI, 0x3F, 0x3F, 0, 16000}, /* Lancehead Tournament Edition */
    {0x0060, STAGES, 0xFF, 0xFF, 0, 16000},
    {0x0060, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x0064, DPI, 0x3F, 0x3F, 0, 16000}, /* Basilisk */
    {0x0064, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x0065, DPI, 0x3F, 0x3F, 0, 6400}, /* Basilisk Essential */
    {0x0065, STAGES, 0xFF, 0xFF, 0, 6400},
    {0x0065, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x0067, DPI, 0xFF, 0xFF, 0, 16000}, /* Naga Trinity */
    {0x0067, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x006A, DPI, 0xFF, 0xFF, 0, 7200}, /* Abyssus Elite (D.Va Edition) */
    {0x006A, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x006B, DPI, 0xFF, 0xFF, 0, 7200}, /* Abyssus Essential */
    {0x006B, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x006C, DPI, 0x1F, 0x1F, 0, 16000}, /* Mamba Elite (Wired) */
    {0x006C, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x006E, DPI, 0xFF, 0xFF, 0, 6400}, /* DeathAdder Essential */
    {0x006E, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x006F, DPI, 0x3F, 0x3F, 0, 16000}, /* Lancehead Wireless (Receiver) */
    {0x006F, STAGES, 0xFF, 0xFF, 0, 16000},
    {0x006F, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x006F, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x006F, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x006F, BATTERY, 0, 0x1F, 0, 0},
    {0x006F, CHARGING, 0, 0x1F, 0, 0},
    {0x0070, DPI, 0x3F, 0x3F, 0, 16000}, /* Lancehead Wireless (Wired) */
    {0x0070, STAGES, 0xFF, 0xFF, 0, 16000},
    {0x0070, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x0070, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0070, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0070, BATTERY, 0, 0x1F, 0, 0},
    {0x0070, CHARGING, 0, 0x1F, 0, 0},
    {0x0071, DPI, 0xFF, 0xFF, 0, 6400}, /* DeathAdder Essential (White Edition) */
    {0x0071, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0072, DPI, 0x3F, 0x3F, 0, 16000}, /* Mamba Wireless (Receiver) */
    {0x0072, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x0072, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0072, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0072, BATTERY, 0, 0x3F, 0, 0},
    {0x0072, CHARGING, 0, 0x3F, 0, 0},
    {0x0073, DPI, 0x3F, 0x3F, 0, 16000}, /* Mamba Wireless (Wired) */
    {0x0073, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x0073, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0073, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0073, BATTERY, 0, 0x3F, 0, 0},
    {0x0073, CHARGING, 0, 0x3F, 0, 0},
    {0x0077, DPI, 0x1F, 0x1F, 0, 16000}, /* Pro Click (Receiver) */
    {0x0077, STAGES, 0x1F, 0x1F, 0, 16000},
    {0x0077, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x0077, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0077, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0077, BATTERY, 0, 0x1F, 0, 0},
    {0x0077, CHARGING, 0, 0x1F, 0, 0},
    {0x0078, DPI, 0xFF, 0xFF, 0, 16000}, /* Viper */
    {0x0078, STAGES, 0xFF, 0xFF, 0, 16000},
    {0x0078, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x007A, DPI, 0xFF, 0xFF, 0, 20000}, /* Viper Ultimate (Wired) */
    {0x007A, STAGES, 0xFF, 0xFF, 0, 20000},
    {0x007A, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x007A, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x007A, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x007A, BATTERY, 0, 0xFF, 0, 0},
    {0x007A, CHARGING, 0, 0xFF, 0, 0},
    {0x007B, DPI, 0xFF, 0xFF, 0, 20000}, /* Viper Ultimate (Wireless) */
    {0x007B, STAGES, 0xFF, 0xFF, 0, 20000},
    {0x007B, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x007B, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x007B, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x007B, BATTERY, 0, 0xFF, 0, 0},
    {0x007B, CHARGING, 0, 0xFF, 0, 0},
    {0x007C, DPI, 0x3F, 0x3F, 0, 20000}, /* DeathAdder V2 Pro (Wired) */
    {0x007C, STAGES, 0xFF, 0xFF, 0, 20000},
    {0x007C, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x007C, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x007C, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x007C, BATTERY, 0, 0x3F, 0, 0},
    {0x007C, CHARGING, 0, 0x3F, 0, 0},
    {0x007D, DPI, 0x3F, 0x3F, 0, 20000}, /* DeathAdder V2 Pro (Wireless) */
    {0x007D, STAGES, 0xFF, 0xFF, 0, 20000},
    {0x007D, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x007D, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x007D, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x007D, BATTERY, 0, 0x3F, 0, 0},
    {0x007D, CHARGING, 0, 0x3F, 0, 0},
    {0x0080, DPI, 0x1F, 0x1F, 0, 16000}, /* Pro Click (Wired) */
    {0x0080, STAGES, 0x1F, 0x1F, 0, 16000},
    {0x0080, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x0080, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0080, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0080, BATTERY, 0, 0x1F, 0, 0},
    {0x0080, CHARGING, 0, 0x1F, 0, 0},
    {0x0083, DPI, 0xFF, 0xFF, 0, 16000}, /* Basilisk X HyperSpeed */
    {0x0083, STAGES, 0xFF, 0xFF, 0, 16000},
    {0x0083, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0083, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0083, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0083, BATTERY, 0, 0xFF, 0, 0},
    {0x0084, DPI, 0x3F, 0x3F, 0, 20000}, /* DeathAdder V2 */
    {0x0084, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x0085, DPI, 0x1F, 0x1F, 0, 20000}, /* Basilisk V2 */
    {0x0085, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x0086, DPI, 0x1F, 0x1F, 0, 20000}, /* Basilisk Ultimate (Wired) */
    {0x0086, RATE, 0x1F, 0xFF, 0, 0x0B},
    {0x0086, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0086, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0086, BATTERY, 0, 0x1F, 0, 0},
    {0x0086, CHARGING, 0, 0x1F, 0, 0},
    {0x0088, DPI, 0x1F, 0x1F, 0, 20000}, /* Basilisk Ultimate (Receiver) */
    {0x0088, RATE, 0x1F, 0xFF, 0, 0x0B},
    {0x0088, SLEEP, 0xFF, 0xFF, 0, 0},
    {0x0088, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x0088, BATTERY, 0, 0x1F, 0, 0},
    {0x0088, CHARGING, 0, 0x1F, 0, 0},
    {0x008A, DPI, 0xFF, 0xFF, 0, 8500}, /* Viper Mini */
    {0x008A, STAGES, 0xFF, 0xFF, 0, 8500},
    {0x008A, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x008C, DPI, 0x3F, 0x3F, 0, 8500}, /* DeathAdder V2 Mini */
    {0x008C, STAGES, 0xFF, 0xFF, 0, 8500},
    {0x008C, RATE, 0x3F, 0x3F, 0, 0x0B},
    {0x008D, DPI, 0x1F, 0x1F, 0, 20000}, /* Naga Left-Handed Edition */
    {0x008D, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x008F, DPI, 0x1F, 0x1F, 0, 20000}, /* Naga Pro (Wired) */
    {0x008F, STAGES, 0x1F, 0x1F, 0, 20000},
    {0x008F, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x008F, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x008F, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x008F, BATTERY, 0, 0x1F, 0, 0},
    {0x008F, CHARGING, 0, 0x1F, 0, 0},
    {0x0090, DPI, 0x1F, 0x1F, 0, 20000}, /* Naga Pro (Wireless) */
    {0x0090, STAGES, 0x1F, 0x1F, 0, 20000},
    {0x0090, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x0090, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x0090, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x0090, BATTERY, 0, 0x1F, 0, 0},
    {0x0090, CHARGING, 0, 0x1F, 0, 0},
    {0x0091, DPI, 0xFF, 0xFF, 0, 20000}, /* Viper 8KHz */
    {0x0091, STAGES, 0xFF, 0xFF, 0, 20000},
    {0x0091, RATE_NEW, 0x1F, 0x1F, 0xFF, 0x5F},
    {0x0096, DPI, 0x1F, 0x1F, 0, 18000}, /* Naga X */
    {0x0096, STAGES, 0xFF, 0xFF, 0, 18000},
    {0x0096, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x0098, DPI, 0xFF, 0xFF, 0, 6400}, /* DeathAdder Essential (2021) */
    {0x0098, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x0099, DPI, 0x1F, 0x1F, 0, 26000}, /* Basilisk V3 */
    {0x0099, STAGES, 0xFF, 0xFF, 0, 26000},
    {0x0099, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x0099, WHEEL_FREE, 0x1F, 0x1F, 0, 0},
    {0x0099, WHEEL_FASTER, 0x1F, 0x1F, 0, 0},
    {0x0099, WHEEL_SMART, 0x1F, 0x1F, 0, 0},
    {0x009A, DPI, 0x1F, 0x1F, 0, 12000}, /* Pro Click Mini (Receiver) */
    {0x009A, STAGES, 0x1F, 0x1F, 0, 12000},
    {0x009A, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x009A, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x009A, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x009A, BATTERY, 0, 0x1F, 0, 0},
    {0x009A, CHARGING, 0, 0x1F, 0, 0},
    {0x009C, DPI, 0x1F, 0x1F, 0, 14000}, /* DeathAdder V2 X HyperSpeed */
    {0x009C, STAGES, 0x1F, 0x1F, 0, 14000},
    {0x009C, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x009C, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x009C, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x009C, BATTERY, 0, 0x1F, 0, 0},
    {0x009E, DPI, 0x1F, 0x1F, 0, 30000}, /* Viper Mini Signature Edition (Wired) */
    {0x009E, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x009E, RATE_NEW, 0x1F, 0x1F, 0x1F, 0x58},
    {0x009E, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x009E, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x009E, BATTERY, 0, 0x1F, 0, 0},
    {0x009E, CHARGING, 0, 0x1F, 0, 0},
    {0x009F, DPI, 0x1F, 0x1F, 0, 30000}, /* Viper Mini Signature Edition (Wireless) */
    {0x009F, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x009F, RATE_NEW, 0x1F, 0x1F, 0x1F, 0x5F},
    {0x009F, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x009F, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x009F, BATTERY, 0, 0x1F, 0, 0},
    {0x009F, CHARGING, 0, 0x1F, 0, 0},
    {0x00A1, DPI, 0x1F, 0x1F, 0, 8500}, /* DeathAdder V2 Lite */
    {0x00A1, STAGES, 0xFF, 0xFF, 0, 8500},
    {0x00A1, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00A3, DPI, 0xFF, 0xFF, 0, 8500}, /* Cobra */
    {0x00A3, STAGES, 0xFF, 0xFF, 0, 8500},
    {0x00A3, RATE, 0xFF, 0xFF, 0, 0x0B},
    {0x00A5, DPI, 0x1F, 0x1F, 0, 30000}, /* Viper V2 Pro (Wired) */
    {0x00A5, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00A5, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00A5, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00A5, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00A5, BATTERY, 0, 0x1F, 0, 0},
    {0x00A5, CHARGING, 0, 0x1F, 0, 0},
    {0x00A6, DPI, 0x1F, 0x1F, 0, 30000}, /* Viper V2 Pro (Wireless) */
    {0x00A6, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00A6, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00A6, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00A6, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00A6, BATTERY, 0, 0x1F, 0, 0},
    {0x00A6, CHARGING, 0, 0x1F, 0, 0},
    {0x00A7, DPI, 0x1F, 0x1F, 0, 30000}, /* Naga V2 Pro (Wired) */
    {0x00A7, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00A7, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00A7, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00A7, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00A7, BATTERY, 0, 0x1F, 0, 0},
    {0x00A7, CHARGING, 0, 0x1F, 0, 0},
    {0x00A8, DPI, 0x1F, 0x1F, 0, 30000}, /* Naga V2 Pro (Wireless) */
    {0x00A8, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00A8, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00A8, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00A8, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00A8, BATTERY, 0, 0x1F, 0, 0},
    {0x00A8, CHARGING, 0, 0x1F, 0, 0},
    {0x00AA, DPI, 0x1F, 0x1F, 0, 30000}, /* Basilisk V3 Pro (Wired) */
    {0x00AA, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00AA, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00AA, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00AA, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00AA, WHEEL_FREE, 0x1F, 0x1F, 0, 0},
    {0x00AA, WHEEL_FASTER, 0x1F, 0x1F, 0, 0},
    {0x00AA, WHEEL_SMART, 0x1F, 0x1F, 0, 0},
    {0x00AA, BATTERY, 0, 0x1F, 0, 0},
    {0x00AA, CHARGING, 0, 0x1F, 0, 0},
    {0x00AB, DPI, 0x1F, 0x1F, 0, 30000}, /* Basilisk V3 Pro (Wireless) */
    {0x00AB, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00AB, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00AB, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00AB, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00AB, WHEEL_FREE, 0x1F, 0x1F, 0, 0},
    {0x00AB, WHEEL_FASTER, 0x1F, 0x1F, 0, 0},
    {0x00AB, WHEEL_SMART, 0x1F, 0x1F, 0, 0},
    {0x00AB, BATTERY, 0, 0x1F, 0, 0},
    {0x00AB, CHARGING, 0, 0x1F, 0, 0},
    {0x00AF, DPI, 0x1F, 0x1F, 0, 30000}, /* Cobra Pro (Wired) */
    {0x00AF, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00AF, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00AF, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00AF, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00AF, BATTERY, 0, 0x1F, 0, 0},
    {0x00AF, CHARGING, 0, 0x1F, 0, 0},
    {0x00B0, DPI, 0x1F, 0x1F, 0, 30000}, /* Cobra Pro (Wireless) */
    {0x00B0, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00B0, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00B0, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00B0, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00B0, BATTERY, 0, 0x1F, 0, 0},
    {0x00B0, CHARGING, 0, 0x1F, 0, 0},
    {0x00B2, DPI, 0x1F, 0x1F, 0, 30000}, /* DeathAdder V3 */
    {0x00B2, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00B2, RATE_NEW, 0x1F, 0x1F, 0x1F, 0x5F},
    {0x00B3, DPI, 0x1F, 0x1F, 0, 30000}, /* HyperPolling Wireless Dongle */
    {0x00B3, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00B3, RATE_NEW, 0x1F, 0x1F, 0xFF, 0x5F},
    {0x00B3, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00B3, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00B3, BATTERY, 0, 0x1F, 0, 0},
    {0x00B3, CHARGING, 0, 0x1F, 0, 0},
    {0x00B4, DPI, 0x1F, 0x1F, 0, 30000}, /* Naga V2 HyperSpeed (Receiver) */
    {0x00B4, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00B4, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00B4, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00B4, LOW_BATTERY, 0xFF, 0x1F, 0, 0},
    {0x00B4, BATTERY, 0, 0x1F, 0, 0},
    {0x00B6, DPI, 0x1F, 0x1F, 0, 35000}, /* DeathAdder V3 Pro (Wired) */
    {0x00B6, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00B6, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00B6, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00B6, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00B6, BATTERY, 0, 0x1F, 0, 0},
    {0x00B6, CHARGING, 0, 0x1F, 0, 0},
    {0x00B7, DPI, 0x1F, 0x1F, 0, 35000}, /* DeathAdder V3 Pro (Wireless) */
    {0x00B7, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00B7, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00B7, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00B7, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00B7, BATTERY, 0, 0x1F, 0, 0},
    {0x00B7, CHARGING, 0, 0x1F, 0, 0},
    {0x00B8, DPI, 0x1F, 0x1F, 0, 30000}, /* Viper V3 HyperSpeed */
    {0x00B8, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00B8, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00B8, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00B8, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00B8, BATTERY, 0, 0x1F, 0, 0},
    {0x00B9, DPI, 0x1F, 0x1F, 0, 18000}, /* Basilisk V3 X HyperSpeed */
    {0x00B9, STAGES, 0x1F, 0x1F, 0, 18000},
    {0x00B9, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00B9, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00B9, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00B9, BATTERY, 0, 0x1F, 0, 0},
    {0x00BE, DPI, 0x1F, 0x1F, 0, 45000}, /* DeathAdder V4 Pro (Wired) */
    {0x00BE, STAGES, 0x1F, 0x1F, 0, 45000},
    {0x00BE, RATE_NEW, 0x1F, 0x1F, 0x1F, 0x5F},
    {0x00BE, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00BE, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00BE, BATTERY, 0, 0x1F, 0, 0},
    {0x00BE, CHARGING, 0, 0x1F, 0, 0},
    {0x00BF, DPI, 0x1F, 0x1F, 0, 45000}, /* DeathAdder V4 Pro (Wireless) */
    {0x00BF, STAGES, 0x1F, 0x1F, 0, 45000},
    {0x00BF, RATE_NEW, 0x1F, 0x1F, 0x1F, 0x5F},
    {0x00BF, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00BF, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00BF, BATTERY, 0, 0x1F, 0, 0},
    {0x00BF, CHARGING, 0, 0x1F, 0, 0},
    {0x00C0, DPI, 0x1F, 0x1F, 0, 35000}, /* Viper V3 Pro (Wired) */
    {0x00C0, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00C0, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00C0, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00C0, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00C0, BATTERY, 0, 0x1F, 0, 0},
    {0x00C0, CHARGING, 0, 0x1F, 0, 0},
    {0x00C1, DPI, 0x1F, 0x1F, 0, 35000}, /* Viper V3 Pro (Wireless) */
    {0x00C1, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00C1, RATE_NEW, 0x1F, 0x1F, 0x1F, 0x5F},
    {0x00C1, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00C1, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00C1, BATTERY, 0, 0x1F, 0, 0},
    {0x00C1, CHARGING, 0, 0x1F, 0, 0},
    {0x00C2, DPI, 0x1F, 0x1F, 0, 35000}, /* DeathAdder V3 Pro (Wired) */
    {0x00C2, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00C2, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00C2, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00C2, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00C2, BATTERY, 0, 0x1F, 0, 0},
    {0x00C2, CHARGING, 0, 0x1F, 0, 0},
    {0x00C3, DPI, 0x1F, 0x1F, 0, 35000}, /* DeathAdder V3 Pro (Wireless) */
    {0x00C3, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00C3, RATE_NEW, 0x1F, 0x1F, 0xFF, 0x5F},
    {0x00C3, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00C3, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00C3, BATTERY, 0, 0x1F, 0, 0},
    {0x00C3, CHARGING, 0, 0x1F, 0, 0},
    {0x00C4, DPI, 0x1F, 0x1F, 0, 26000}, /* DeathAdder V3 HyperSpeed (Wired) */
    {0x00C4, STAGES, 0x1F, 0x1F, 0, 26000},
    {0x00C4, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00C4, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00C4, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00C4, BATTERY, 0, 0x1F, 0, 0},
    {0x00C4, CHARGING, 0, 0x1F, 0, 0},
    {0x00C5, DPI, 0x1F, 0x1F, 0, 26000}, /* DeathAdder V3 HyperSpeed (Wireless) */
    {0x00C5, STAGES, 0x1F, 0x1F, 0, 26000},
    {0x00C5, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00C5, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00C5, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00C5, BATTERY, 0, 0x1F, 0, 0},
    {0x00C5, CHARGING, 0, 0x1F, 0, 0},
    {0x00C7, DPI, 0x1F, 0x1F, 0, 30000}, /* Pro Click V2 Vertical Edition (Wired) */
    {0x00C7, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00C7, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00C7, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00C7, BATTERY, 0, 0x1F, 0, 0},
    {0x00C7, CHARGING, 0, 0x1F, 0, 0},
    {0x00C8, DPI, 0x1F, 0x1F, 0, 30000}, /* Pro Click V2 Vertical Edition (Wireless) */
    {0x00C8, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00C8, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00C8, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00C8, BATTERY, 0, 0x1F, 0, 0},
    {0x00C8, CHARGING, 0, 0x1F, 0, 0},
    {0x00CB, DPI, 0x1F, 0x1F, 0, 35000}, /* Basilisk V3 35K */
    {0x00CB, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00CB, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00CB, WHEEL_FREE, 0x1F, 0x1F, 0, 0},
    {0x00CB, WHEEL_FASTER, 0x1F, 0x1F, 0, 0},
    {0x00CB, WHEEL_SMART, 0x1F, 0x1F, 0, 0},
    {0x00CC, DPI, 0x1F, 0x1F, 0, 35000}, /* Basilisk V3 Pro 35K (Wired) */
    {0x00CC, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00CC, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00CC, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00CC, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00CC, WHEEL_FREE, 0x1F, 0x1F, 0, 0},
    {0x00CC, WHEEL_FASTER, 0x1F, 0x1F, 0, 0},
    {0x00CC, WHEEL_SMART, 0x1F, 0x1F, 0, 0},
    {0x00CC, BATTERY, 0, 0x1F, 0, 0},
    {0x00CC, CHARGING, 0, 0x1F, 0, 0},
    {0x00CD, DPI, 0x1F, 0x1F, 0, 35000}, /* Basilisk V3 Pro 35K (Wireless) */
    {0x00CD, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00CD, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00CD, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00CD, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00CD, WHEEL_FREE, 0x1F, 0x1F, 0, 0},
    {0x00CD, WHEEL_FASTER, 0x1F, 0x1F, 0, 0},
    {0x00CD, WHEEL_SMART, 0x1F, 0x1F, 0, 0},
    {0x00CD, BATTERY, 0, 0x1F, 0, 0},
    {0x00CD, CHARGING, 0, 0x1F, 0, 0},
    {0x00D0, DPI, 0x1F, 0x1F, 0, 30000}, /* Pro Click V2 (Wired) */
    {0x00D0, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00D0, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00D0, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00D0, BATTERY, 0, 0x1F, 0, 0},
    {0x00D0, CHARGING, 0, 0x1F, 0, 0},
    {0x00D1, DPI, 0x1F, 0x1F, 0, 30000}, /* Pro Click V2 (Wireless) */
    {0x00D1, STAGES, 0x1F, 0x1F, 0, 30000},
    {0x00D1, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00D1, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00D1, BATTERY, 0, 0x1F, 0, 0},
    {0x00D1, CHARGING, 0, 0x1F, 0, 0},
    {0x00D3, DPI, 0x1F, 0x1F, 0, 18000}, /* Basilisk Mobile (Wired) */
    {0x00D3, STAGES, 0x1F, 0x1F, 0, 18000},
    {0x00D3, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00D3, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00D3, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00D3, BATTERY, 0, 0x1F, 0, 0},
    {0x00D4, DPI, 0x1F, 0x1F, 0, 18000}, /* Basilisk Mobile (Receiver) */
    {0x00D4, STAGES, 0x1F, 0x1F, 0, 18000},
    {0x00D4, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00D4, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00D4, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00D4, BATTERY, 0, 0x1F, 0, 0},
    {0x00D6, DPI, 0x1F, 0x1F, 0, 35000}, /* Basilisk V3 Pro 35K Phantom Green Edition (Wired) */
    {0x00D6, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00D6, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00D6, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00D6, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00D6, WHEEL_FREE, 0x1F, 0x1F, 0, 0},
    {0x00D6, WHEEL_FASTER, 0x1F, 0x1F, 0, 0},
    {0x00D6, WHEEL_SMART, 0x1F, 0x1F, 0, 0},
    {0x00D6, BATTERY, 0, 0x1F, 0, 0},
    {0x00D6, CHARGING, 0, 0x1F, 0, 0},
    {0x00D7, DPI, 0x1F, 0x1F, 0, 35000}, /* Basilisk V3 Pro 35K Phantom Green Edition (Wireless) */
    {0x00D7, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00D7, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00D7, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00D7, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00D7, WHEEL_FREE, 0x1F, 0x1F, 0, 0},
    {0x00D7, WHEEL_FASTER, 0x1F, 0x1F, 0, 0},
    {0x00D7, WHEEL_SMART, 0x1F, 0x1F, 0, 0},
    {0x00D7, BATTERY, 0, 0x1F, 0, 0},
    {0x00D7, CHARGING, 0, 0x1F, 0, 0},
    {0x00DA, DPI, 0x1F, 0x1F, 0, 26000}, /* Cobra HyperSpeed (Wired) */
    {0x00DA, STAGES, 0x1F, 0x1F, 0, 26000},
    {0x00DA, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00DA, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00DA, LOW_BATTERY, 0xFF, 0xFF, 0, 0},
    {0x00DA, BATTERY, 0, 0x1F, 0, 0},
    {0x00DA, CHARGING, 0, 0x1F, 0, 0},
    {0x00DB, DPI, 0x1F, 0x1F, 0, 26000}, /* Cobra HyperSpeed (Wireless) */
    {0x00DB, STAGES, 0x1F, 0x1F, 0, 26000},
    {0x00DB, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00DB, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00DB, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00DB, BATTERY, 0, 0x1F, 0, 0},
    {0x00DB, CHARGING, 0, 0x1F, 0, 0},
    {0x00DE, DPI, 0x1F, 0x1F, 0, 35000}, /* Viper V3 Pro SE (Wired) */
    {0x00DE, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00DE, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00DE, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00DE, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00DE, BATTERY, 0, 0x1F, 0, 0},
    {0x00DE, CHARGING, 0, 0x1F, 0, 0},
    {0x00DF, DPI, 0x1F, 0x1F, 0, 35000}, /* Viper V3 Pro SE (Wireless) */
    {0x00DF, STAGES, 0x1F, 0x1F, 0, 35000},
    {0x00DF, RATE, 0x1F, 0x1F, 0, 0x0B},
    {0x00DF, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00DF, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00DF, BATTERY, 0, 0x1F, 0, 0},
    {0x00DF, CHARGING, 0, 0x1F, 0, 0},
    {0x00E5, DPI, 0x1F, 0x1F, 0, 50000}, /* Viper V4 Pro (Wired) */
    {0x00E5, STAGES, 0x1F, 0x1F, 0, 50000},
    {0x00E5, RATE_NEW, 0x1F, 0x1F, 0x1F, 0x5F},
    {0x00E5, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00E5, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00E5, BATTERY, 0, 0x1F, 0, 0},
    {0x00E5, CHARGING, 0, 0x1F, 0, 0},
    {0x00E6, DPI, 0x1F, 0x1F, 0, 50000}, /* Viper V4 Pro (Wireless) */
    {0x00E6, STAGES, 0x1F, 0x1F, 0, 50000},
    {0x00E6, RATE_NEW, 0x1F, 0x1F, 0x1F, 0x5F},
    {0x00E6, SLEEP, 0x1F, 0x1F, 0, 0},
    {0x00E6, LOW_BATTERY, 0x1F, 0x1F, 0, 0},
    {0x00E6, BATTERY, 0, 0x1F, 0, 0},
    {0x00E6, CHARGING, 0, 0x1F, 0, 0},
    {0x0258, BATTERY, 0, 0x1F, 0, 0}, /* BlackWidow V3 Mini HyperSpeed (Wired) */
    {0x0258, CHARGING, 0, 0x1F, 0, 0},
    {0x025A, LOW_BATTERY, 0xFF, 0xFF, 0, 0}, /* BlackWidow V3 Pro (Wired) */
    {0x025A, BATTERY, 0, 0x3F, 0, 0},
    {0x025A, CHARGING, 0, 0x3F, 0, 0},
    {0x025C, LOW_BATTERY, 0xFF, 0xFF, 0, 0}, /* BlackWidow V3 Pro (Wireless) */
    {0x025C, BATTERY, 0, 0x9F, 0, 0},
    {0x025C, CHARGING, 0, 0x9F, 0, 0},
    {0x026B, RATE_NEW, 0x1F, 0x1F, 0, 0x7F}, /* Huntsman V2 TKL */
    {0x026C, RATE_NEW, 0x1F, 0x1F, 0, 0x7F}, /* Huntsman V2 */
    {0x0271, BATTERY, 0, 0x9F, 0, 0}, /* BlackWidow V3 Mini HyperSpeed (Wireless) */
    {0x0271, CHARGING, 0, 0x9F, 0, 0},
    {0x028D, RATE_NEW, 0x1F, 0x1F, 0, 0x7F}, /* BlackWidow V4 Pro */
    {0x0290, BATTERY, 0, 0x9F, 0, 0}, /* DeathStalker V2 Pro (Wireless) */
    {0x0290, CHARGING, 0, 0x9F, 0, 0},
    {0x0292, BATTERY, 0, 0x1F, 0, 0}, /* DeathStalker V2 Pro (Wired) */
    {0x0292, CHARGING, 0, 0x1F, 0, 0},
    {0x0296, BATTERY, 0, 0x9F, 0, 0}, /* DeathStalker V2 Pro TKL (Wireless) */
    {0x0296, CHARGING, 0, 0x9F, 0, 0},
    {0x0298, BATTERY, 0, 0x1F, 0, 0}, /* DeathStalker V2 Pro TKL (Wired) */
    {0x0298, CHARGING, 0, 0x1F, 0, 0},
    {0x02A5, RATE_NEW, 0x1F, 0x1F, 0, 0x7F}, /* BlackWidow V4 75% */
    {0x02B9, BATTERY, 0, 0x1F, 0, 0}, /* BlackWidow V4 Mini HyperSpeed (Wired) */
    {0x02B9, CHARGING, 0, 0x1F, 0, 0},
    {0x02BA, BATTERY, 0, 0x9F, 0, 0}, /* BlackWidow V4 Mini HyperSpeed (Wireless) */
    {0x02BA, CHARGING, 0, 0x9F, 0, 0},
    {0x02CD, BATTERY, 0, 0x1F, 0, 0}, /* Joro */
    {0x02CD, CHARGING, 0, 0x1F, 0, 0},
    {0x02D2, RATE_NEW, 0x9F, 0x9F, 0, 0x78}, /* BlackWidow V4 Low-profile Tenkeyless HyperSpeed (Wireless) */
    {0x02D2, BATTERY, 0, 0x9F, 0, 0},
    {0x02D2, CHARGING, 0, 0x9F, 0, 0},
    {0x02D4, RATE_NEW, 0x1F, 0x1F, 0, 0x78}, /* BlackWidow V4 Low-profile Tenkeyless HyperSpeed (Wired) */
    {0x02D4, BATTERY, 0, 0x1F, 0, 0},
    {0x02D4, CHARGING, 0, 0x1F, 0, 0},
    {0x02D5, RATE_NEW, 0x9F, 0x9F, 0, 0x78}, /* BlackWidow V4 Tenkeyless HyperSpeed (Wireless) */
    {0x02D5, BATTERY, 0, 0x9F, 0, 0},
    {0x02D5, CHARGING, 0, 0x9F, 0, 0},
    {0x02D7, RATE_NEW, 0x1F, 0x1F, 0, 0x78}, /* BlackWidow V4 Tenkeyless HyperSpeed (Wired) */
    {0x02D7, BATTERY, 0, 0x1F, 0, 0},
    {0x02D7, CHARGING, 0, 0x1F, 0, 0},
    // gear to here
};
enum { GEAR_ROWS = sizeof GEAR / sizeof *GEAR };

struct v4_device {
    int fd, drawn;
    const struct model *model;
    struct timespec last_frame, last_refresh;
    uint8_t shown[MAX_ROWS][MAX_COLUMNS * 3];
    int keep_effect, storing;                                   /* storing: only while v4_store_effect sends its one report */
    struct { uint8_t name, option; uint32_t colors[2]; } rest;  /* the effect that it gets back on release */
    struct { uint8_t saved, before; } settings[SETTINGS_COUNT]; /* to put back on release */
    struct timespec changed[SETTINGS_COUNT + 2];                /* the last two are for effects and for what it stores */
    uint8_t brightness;                                         /* the last one set, for the mousepad */
    struct v4_device *next;
    pthread_mutex_t lock; /* the last member: v4_open fills in all before it */
};

/* Closed devices are kept for the next v4_open, never freed, so using or closing a handle again
 * after v4_close is an error and not a write to a stranger's memory or file.
 * Each device has its own lock: a wireless mouse with its long pauses must not hold up a keyboard. */
static struct v4_device *closed;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER; /* for `closed` */
#define RETURN_LOCKED(d, call) do { \
        if (!(d)) \
            return -EBADF; \
        pthread_mutex_lock(&(d)->lock); \
        int result_ = (d)->fd >= 0 ? (call) : -EBADF; \
        pthread_mutex_unlock(&(d)->lock); \
        return result_; \
    } while (0)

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
            if (!(model->effects >> i & 1) || a[1] != model->lights[0] || a[2] != e->id || a[5] != e->colors ||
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

/* The whole list for a model without effects: its version, its frames, to show them, and the spectrum
 * effect that hands it back. Class, command, size and all arguments, in the numbers of the protocol. */
static int only_colors(const struct model *model, const uint8_t *report)
{
    if (!model->rows && (report[6] || report[7] != GET_VERSION)) /* no light of it is ever touched */
        return 0;
    const uint8_t transaction = report[1], size = report[5], last = model->columns - 1;
    const uint8_t *a = report + ARGUMENTS;
    const int bytes = model->columns * 3, extended = model->frames == EXTENDED || model->frames == EXTENDED_EXACT;
    int used = -1;
    if (report[0] || report[2] || report[3] || report[4] || report[CHECKSUM + 1])
        return 0;
    switch (report[6] << 8 | report[7]) {
    case 0x0081:
        if (transaction == model->version_transaction && size == 2)
            used = 0;
        break;
    case 0x0F03:
        if (extended && transaction == model->transaction && size == (model->frames == EXTENDED ? 0x47 : 5 + bytes) &&
            !a[0] && !a[1] && a[2] < model->rows && !a[3] && a[4] == last)
            used = 5 + bytes;
        break;
    case 0x030B:
        if ((model->frames == STANDARD || model->frames == STANDARD_EXACT) && transaction == model->transaction &&
            size == (model->frames == STANDARD ? 0x46 : 4 + bytes) &&
            a[0] == 0xFF && a[1] < model->rows && !a[2] && a[3] == last)
            used = 4 + bytes;
        break;
    case 0x030C:
        if (model->frames == ONE_ROW && transaction == model->transaction && size == 0x32 && !a[0] && a[1] == last)
            used = 2 + bytes;
        break;
    case 0x0F02:
        if (extended && transaction == model->show_transaction && size == 0x0C && !a[0] && !a[1] && a[2] == 8)
            used = 3;
        if (model->back == BACK_EXTENDED && transaction == model->back_transaction && size == 6 && !a[0] && a[2] == 3 &&
            memchr(model->lights, a[1], model->lights_count))
            used = 3;
        break;
    case 0x030A:
        if (!extended && transaction == model->show_transaction && size == 2 && a[0] == 5 && !a[1])
            used = 2;
        if (model->back == BACK_STANDARD && transaction == model->back_transaction && size == 1 && a[0] == 4)
            used = 1;
        break;
    case 0x030D:
        if (model->back == BACK_MOUSE && transaction == model->back_transaction && size == 3 && !a[0] && a[2] == 4 &&
            memchr(model->lights, a[1], model->lights_count))
            used = 3;
        break;
    }
    if (used < 0)
        return 0;
    for (int i = used; i < CHECKSUM - ARGUMENTS; i++)
        if (a[i])
            return 0;
    return 1;
}

static int pair(const uint8_t *a) { return a[0] << 8 | a[1]; }

/* A resolution, across and along: never one with which the pointer stands still or can't be held. */
static int usable(const uint8_t *a, int most) { return pair(a) >= DPI_LEAST && pair(a) <= most && pair(a + 2) >= DPI_LEAST && pair(a + 2) <= most; }

/* OpenRazer's service for a resolution of one byte: int(round(dpi / 6750 * 255, 2)), and int(round(byte / 255 * 6750, 2)) back. */
static int to_byte(int dpi) { return (dpi * 17 + 2) / 450; }
static int from_byte(int byte) { return byte * 450 / 17; }

/* How many arguments a write to GEAR uses, or -1 if one of them is not possible. */
static int fits(const struct gear *g, const uint8_t *a)
{
    switch (g->name) {
    case DPI: case DPI_KEPT:
        return a[0] == STORE_KEEP && usable(a + 1, g->most) ? 5 : -1;
    case DPI_BYTE:
        return a[0] >= BYTE_LEAST && a[0] <= to_byte(g->most) && a[1] >= BYTE_LEAST && a[1] <= to_byte(g->most) ? 2 : -1;
    case STAGES:
        if (a[0] != STORE_KEEP || a[2] < 1 || a[2] > STAGES_MOST || a[1] < 1 || a[1] > a[2])
            return -1;
        for (int i = 0; i < a[2]; i++)
            if (a[3 + 7 * i] != i || !usable(a + 4 + 7 * i, g->most) || a[8 + 7 * i] || a[9 + 7 * i])
                return -1;
        return 3 + 7 * a[2];
    case RATE:
        return a[0] && !(a[0] & (a[0] - 1)) && (a[0] & g->most) ? 1 : -1;
    case RATE_NEW:
        return a[1] && !(a[1] & (a[1] - 1)) && (a[1] & g->most) ? 2 : -1;
    case SLEEP:
        return pair(a) >= SLEEP_LEAST && pair(a) <= SLEEP_MOST ? 2 : -1;
    case LOW_BATTERY:
        return a[0] >= LOW_LEAST && a[0] <= LOW_MOST ? 1 : -1;
    case WHEEL_FREE: case WHEEL_FASTER: case WHEEL_SMART:
        return a[0] == STORE_KEEP && a[1] <= 1 ? 2 : -1;
    }
    return -1;
}

/* The list for what GEAR has for a model. */
static int only_gear(const struct model *model, const uint8_t *report)
{
    const uint8_t transaction = report[1], size = report[5], command = report[7], *a = report + ARGUMENTS;
    int used = -1;
    if (report[6] > 0x07 || report[0] || report[2] || report[3] || report[4] || report[CHECKSUM + 1]) /* no class in ASKS is higher */
        return 0;
    for (int i = 0; i < GEAR_ROWS && used < 0; i++) {
        const struct gear *g = &GEAR[i];
        if (g->product != model->product || ASKS[g->name].class != report[6])
            continue;
        if (command == ASKS[g->name].read && size == ASKS[g->name].read_size && transaction == g->read && a[0] == ASKS[g->name].asked)
            used = 1;
        if (ASKS[g->name].write && command == ASKS[g->name].write && size == ASKS[g->name].size &&
            (g->name == RATE_NEW && a[0] ? a[0] == 1 && g->again && transaction == g->again : transaction == g->write))
            used = fits(g, a);
    }
    if (used < 0)
        return 0;
    for (int i = used; i < CHECKSUM - ARGUMENTS; i++)
        if (a[i])
            return 0;
    return 1;
}

/* Every byte is checked, apart from the colors and the checksum. `storing`: nothing but one of the device's own effects, to be stored. */
static int allowed(const struct model *model, const uint8_t *report, int storing)
{
    if (!model->effects)
        return !storing && (only_colors(model, report) || only_gear(model, report));
    const int used = listed(model, report);
    if (used < 0 || report[ARGUMENTS] != (storing ? STORE_KEEP : STORE_NONE))
        return 0;
    if (storing && (report[6] != CLASS_LIGHT || report[7] != SET_EFFECT || report[ARGUMENTS + 2] == EFFECT_FRAME))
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
    if (!d->model->no_checksum || command_class != CLASS_LIGHT || (command != SET_FRAME && size != SHOW_FRAME_SIZE))
        for (int i = 2; i < CHECKSUM; i++)
            report[CHECKSUM] ^= report[i];
    return hid_send(d->fd, out, sizeof out, d->model->pause_us * 1000L, allowed(d->model, report, d->storing));
}

/* Read the reply to the last report. Returns its status byte, or a negative error. */
static int read_reply(struct v4_device *d, uint8_t *in)
{
    int error = hid_read(d->fd, in, REPORT + 1, d->model->pause_us * 1000L, 1, REPLY_BUSY);
    return error ? error : in[1];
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
    if (!d)
        return;
    pthread_mutex_lock(&d->lock);
    if (d->fd >= 0) {
        close(d->fd);
        d->fd = -1;
        pthread_mutex_lock(&lock);
        d->next = closed;
        closed = d;
        pthread_mutex_unlock(&lock);
    }
    pthread_mutex_unlock(&d->lock);
}

/* Open a hidraw node. On failure returns NULL and stores a negative error in *error. */
struct v4_device *v4_open(const char *path, int *error)
{
    struct hidraw_devinfo info;
    int interface = -1;
    struct v4_device *d = NULL, found = {.fd = hid_open(path, &info, &interface)};
    if (found.fd < 0) {
        *error = found.fd;
        return NULL;
    }
    for (size_t i = 0; i < sizeof MODELS / sizeof *MODELS; i++)
        if ((uint16_t)info.vendor == 0x1532 && (uint16_t)info.product == MODELS[i].product && interface == MODELS[i].interface)
            found.model = &MODELS[i];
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
    if (!d && (d = malloc(sizeof *d)))
        pthread_mutex_init(&d->lock, NULL);
    if (!d) {
        *error = -ENOMEM;
        goto fail;
    }
    found.rest.name = SPECTRUM;
    found.brightness = 255; /* OpenRazer: a mousepad always starts at full brightness */
    pthread_mutex_lock(&d->lock);
    memcpy(d, &found, offsetof(struct v4_device, lock));
    pthread_mutex_unlock(&d->lock);
    *error = 0;
    return d;
fail:
    close(found.fd);
    return NULL;
}

/* One row of colors, in the order of `enum frames`: where its number, last column and colors go. */
static const struct { uint8_t class, command, size, row, last, colors; } ROWS[] = {
    [EXTENDED] = {CLASS_LIGHT, SET_FRAME, FRAME_SIZE, 2, 4, 5},
    [EXTENDED_EXACT] = {CLASS_LIGHT, SET_FRAME, 0, 2, 4, 5}, /* the size is that of the arguments */
    [STANDARD] = {CLASS_OLD_LIGHT, OLD_FRAME, 0x46, 1, 3, 4},
    [ONE_ROW] = {CLASS_OLD_LIGHT, OLD_ONE_ROW, 0x32, 0, 1, 2},
    [STANDARD_EXACT] = {CLASS_OLD_LIGHT, OLD_FRAME, 0, 1, 3, 4},
};

static int frame(struct v4_device *d, const uint8_t *rgb, size_t length)
{
    const struct model *m = d->model;
    const size_t width = m->columns * 3u;
    const int f = m->frames, old = f != EXTENDED && f != EXTENDED_EXACT, standard = f == STANDARD || f == STANDARD_EXACT;
    static const uint8_t show[3] = {STORE_NONE, 0, EFFECT_FRAME}, old_show[2] = {OLD_EFFECT_FRAME, STORE_NONE}; /* the rows just sent */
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
        if (standard)
            arguments[0] = 0xFF; /* the number of the frame */
        arguments[ROWS[f].row] = row;
        arguments[ROWS[f].last] = m->columns - 1;
        memcpy(arguments + ROWS[f].colors, rgb, width);
        memcpy(d->shown[row], rgb, width);
        error = send_report(d, m->transaction, ROWS[f].class, ROWS[f].command, ROWS[f].size ? ROWS[f].size : (uint8_t)(ROWS[f].colors + width),
                            arguments, ROWS[f].colors + width);
        changed = 1;
    }
    if (changed && !error)
        error = old ? send_report(d, m->show_transaction, CLASS_OLD_LIGHT, OLD_EFFECT, sizeof old_show, old_show, sizeof old_show)
                    : send_report(d, m->show_transaction, CLASS_LIGHT, SET_EFFECT, SHOW_FRAME_SIZE, show, sizeof show);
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
    a[0] = STORE_NONE, a[1] = m->lights[0], a[2] = e->id, a[3] = e->mode, a[4] = e->speed, a[5] = e->colors;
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

/* Whether the model has this effect and it can be so. Returns 0 or an error. */
static int wrong_effect(const struct model *m, int name, int option, uint32_t color1, uint32_t color2)
{
    if (name < 0 || name >= EFFECTS_COUNT || !(m->effects >> name & 1))
        return UNSUPPORTED;
    const struct effect *e = &EFFECTS[name];
    return (e->option ? option < 1 || option > e->options : option != 0) || color1 > 0xFFFFFF || color2 > 0xFFFFFF ? -EINVAL : 0;
}

/* What the device goes back to on release, in place of its spectrum effect: the one that it stores. Sends nothing. */
static int rest(struct v4_device *d, int name, int option, uint32_t color1, uint32_t color2)
{
    const int error = wrong_effect(d->model, name, option, color1, color2);
    if (!error)
        d->rest.name = (uint8_t)name, d->rest.option = (uint8_t)option, d->rest.colors[0] = color1, d->rest.colors[1] = color2;
    return error;
}

static int run_effect(struct v4_device *d, int name, int option, uint32_t color1, uint32_t color2, int keep, int store)
{
    uint8_t arguments[12], in[REPORT + 1];
    int error = wrong_effect(d->model, name, option, color1, color2);
    if (error)
        return error;
    const struct effect *e = &EFFECTS[name];
    if (store ? too_soon(d, SETTINGS_COUNT + 1, POLLING_GAP_NS) : too_soon(d, SETTINGS_COUNT, CHANGE_GAP_NS))
        return TOO_SOON;
    size_t count = describe(d->model, e, (uint8_t)option, color1, color2, arguments);
    if (store)
        arguments[0] = STORE_KEEP;
    d->drawn = 0; /* so the next frame is sent in full */
    d->storing = store;
    error = query(d, d->model->transaction, CLASS_LIGHT, SET_EFFECT, (uint8_t)(EFFECT_SIZE + 3 * e->colors), arguments, count, in);
    d->storing = 0;
    d->keep_effect = keep && !error;
    return error || !store ? error : rest(d, name, option, color1, color2);
}

/* Run one of the device's own effects: a number from effect_name, its option (direction or speed,
 * from 1; 0 if it has none) and colors as 0xRRGGBB. With keep, v4_release leaves it running. */
int v4_effect(struct v4_device *d, int name, int option, uint32_t color1, uint32_t color2, int keep)
{
    RETURN_LOCKED(d, run_effect(d, name, option, color1, color2, keep, 0));
}

/* The same, but the device stores it: it shows it from then on whenever no program lights it, also on another computer.
 * This wears its memory, so it is only for what the user did on purpose. One report, sent once, whatever the answer. */
int v4_store_effect(struct v4_device *d, int name, int option, uint32_t color1, uint32_t color2)
{
    RETURN_LOCKED(d, run_effect(d, name, option, color1, color2, 0, 1));
}

/* What an earlier v4_store_effect stored, so that v4_release gives the device that light back and not the spectrum. Sends nothing. */
int v4_rest(struct v4_device *d, int name, int option, uint32_t color1, uint32_t color2)
{
    RETURN_LOCKED(d, rest(d, name, option, color1, color2));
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
    if (error && (error != NO_ANSWER || !s->read)) /* one that is slow to answer may have done it */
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
    /* What the user wants to stay is not put back if the device may have taken it. If it clearly did not, an older change still is. */
    if (keep ? error != UNSUPPORTED && error != REFUSED && error != NO_EFFECT : !error && value == d->settings[name].before) {
        d->settings[name].saved = 0;
        if (!s->read)
            d->brightness = (uint8_t)value;
    }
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

static const struct gear *gear_of(int product, int name)
{
    for (int i = 0; i < GEAR_ROWS; i++)
        if (GEAR[i].product == product && name >= 0 && name < GEAR_COUNT && (GEAR[i].name == name || (name == RATE && GEAR[i].name == RATE_NEW) ||
                                                                            (name == DPI && (GEAR[i].name == DPI_BYTE || GEAR[i].name == DPI_KEPT))))
            return &GEAR[i];
    return NULL;
}

/* A write as its arguments. Returns how many there are, or -1 if there are too many or too few values, or one that no byte holds. */
static int packed(const struct gear *g, const int *values, int count, uint8_t *a)
{
    int n = 0;
    const int dpi = g->name == DPI || g->name == DPI_BYTE || g->name == DPI_KEPT;
    if (g->name == STAGES ? count < 3 || count > GEAR_VALUES || count % 2 == 0 : count != 1 + dpi)
        return -1;
    for (int i = 0; i < count; i++)
        if (values[i] < 0 || values[i] > 0xFFFF)
            return -1;
    if (ASKS[g->name].store)
        a[n++] = ASKS[g->name].store;
    switch (g->name) {
    case STAGES:
        if (values[0] > STAGES_MOST)
            return -1;
        a[n++] = (uint8_t)values[0], a[n++] = (uint8_t)(count / 2);
        for (int i = 1; i < count; i += 2) {
            a[n] = (uint8_t)(i / 2); /* OpenRazer counts them from 0 here, and says that the answer counts from 1 */
            a[n + 1] = (uint8_t)(values[i] >> 8), a[n + 2] = (uint8_t)values[i];
            a[n + 3] = (uint8_t)(values[i + 1] >> 8), a[n + 4] = (uint8_t)values[i + 1];
            n += 7;
        }
        return n;
    case DPI_BYTE:
        for (int i = 0; i < count; i++) {
            if (values[i] > g->most)
                return -1;
            a[n++] = (uint8_t)to_byte(values[i]);
        }
        return n;
    case DPI: case DPI_KEPT: case SLEEP:
        for (int i = 0; i < count; i++)
            a[n++] = (uint8_t)(values[i] >> 8), a[n++] = (uint8_t)values[i];
        return n;
    case RATE: case RATE_NEW: { /* a part of 1000 or of 8000 Hz */
        const int all = g->name == RATE ? 1000 : 8000;
        if (values[0] < 125 || values[0] > all || all % values[0])
            return -1;
        n = g->name == RATE_NEW;
        a[n++] = (uint8_t)(all / values[0]);
        return n;
    }
    case LOW_BATTERY: /* percent */
        a[n++] = (uint8_t)(values[0] > 100 ? 0 : values[0] * 255 / 100);
        return n;
    }
    a[n++] = (uint8_t)(values[0] > 1 ? 0xFF : values[0]);
    return n;
}

/* Values: DPI across and along; STAGES the number of the active one, from 1, and then each across and along; RATE in Hz; SLEEP in
 * seconds; BATTERY and LOW_BATTERY in percent; the others 0 or 1. Returns how many, or an error. */
static int read_gear(struct v4_device *d, const struct gear *g, int *values)
{
    uint8_t in[REPORT + 1];
    const int error = query(d, g->read, ASKS[g->name].class, ASKS[g->name].read, ASKS[g->name].read_size, &ASKS[g->name].asked, 1, in);
    const uint8_t *a = in + 1 + ARGUMENTS;
    int n = 0;
    if (error)
        return error;
    switch (g->name) {
    case DPI: case DPI_KEPT:
        values[n++] = pair(a + 1), values[n++] = pair(a + 3);
        return values[0] && values[1] ? n : ODD_ANSWER;
    case DPI_BYTE:
        values[n++] = from_byte(a[0]), values[n++] = from_byte(a[1]);
        return values[0] && values[1] ? n : ODD_ANSWER;
    case STAGES:
        if (a[2] < 1 || a[2] > STAGES_MOST || a[1] < 1 || a[1] > a[2])
            return ODD_ANSWER;
        values[n++] = a[1];
        for (int i = 0; i < a[2]; i++) {
            values[n++] = pair(a + 4 + 7 * i), values[n++] = pair(a + 6 + 7 * i);
            if (!values[n - 1] || !values[n - 2])
                return ODD_ANSWER;
        }
        return n;
    case RATE: case RATE_NEW: {
        const int code = a[g->name == RATE_NEW];
        if (!code || code & (code - 1) || !(code & g->most))
            return ODD_ANSWER;
        values[0] = (g->name == RATE ? 1000 : 8000) / code;
        return 1;
    }
    case SLEEP:
        values[0] = pair(a);
        return 1;
    case BATTERY: case LOW_BATTERY:
        values[0] = (a[g->name == BATTERY] * 100 + 127) / 255;
        return g->name == BATTERY && !a[1] ? ODD_ANSWER : 1; /* OpenRazer's service takes a charge of 0 for no answer */
    }
    values[0] = a[1];
    return a[1] <= 1 ? 1 : ODD_ANSWER;
}

/* Read it, and if it is another value, write it once and read it back. */
static int write_gear(struct v4_device *d, const struct gear *g, const int *values, int count)
{
    int now[GEAR_VALUES];
    uint8_t arguments[CHECKSUM - ARGUMENTS] = {0}, in[REPORT + 1];
    if (!ASKS[g->name].write)
        return UNSUPPORTED;
    const int n = !values ? -1 : packed(g, values, count, arguments);
    if (n < 0 || fits(g, arguments) != n)
        return -EINVAL;
    if (too_soon(d, SETTINGS_COUNT + 1, POLLING_GAP_NS))
        return TOO_SOON;
    int got = read_gear(d, g, now);
    if (got < 0)
        return got;
    int kept[GEAR_VALUES]; /* what it will say that it holds: of one byte for each direction not every number */
    for (int i = 0; i < count; i++)
        kept[i] = g->name == DPI_BYTE ? from_byte(to_byte(values[i])) : values[i];
    if (got == count && (!memcmp(now, values, (size_t)count * sizeof *now) || !memcmp(now, kept, (size_t)count * sizeof *now)))
        return 0;
    int error = query(d, g->write, ASKS[g->name].class, ASKS[g->name].write, ASKS[g->name].size, arguments, (size_t)n, in);
    if (!error && g->again) {
        arguments[0] = 1;
        error = query(d, g->again, ASKS[g->name].class, ASKS[g->name].write, ASKS[g->name].size, arguments, (size_t)n, in);
    }
    if (error && error != NO_ANSWER) /* one that is slow to answer may have done it */
        return error;
    got = read_gear(d, g, now);
    return got < 0 ? got : got == count && !memcmp(now, kept, (size_t)count * sizeof *now) ? 0 : NO_EFFECT;
}

static int gear(struct v4_device *d, int name, int *values, const int *set, int count)
{
    const struct gear *g = gear_of(d->model->product, name);
    return !g ? UNSUPPORTED : values ? read_gear(d, g, values) : write_gear(d, g, set, count);
}

/* What GEAR has: a number from gear_name. Reads into values[11] and returns how many, or a negative error. */
int v4_gear(struct v4_device *d, int name, int *values)
{
    if (!values)
        return -EINVAL;
    RETURN_LOCKED(d, gear(d, name, values, NULL, 0));
}

/* Changes it. The device may keep it for good, so this is only for what the user did on purpose. Returns 0 or a negative error. */
int v4_set_gear(struct v4_device *d, int name, const int *values, int count)
{
    RETURN_LOCKED(d, gear(d, name, NULL, values, count));
}

/* The resolution that a model will say that it holds after this one was asked for. */
int v4_held(int product, int dpi)
{
    const struct gear *g = gear_of(product, DPI);
    return g && g->name == DPI_BYTE && dpi >= 0 && dpi <= 0xFFFF ? from_byte(to_byte(dpi)) : dpi;
}

/* Whether a model has it, without an open device: 0, or for DPI and STAGES the largest resolution (one byte for each direction: 0x10000
 * more), for RATE one bit for each eighth of 1000 Hz (new: of 8000 Hz, and 0x100 more), and 1 for all others. */
int v4_has_gear(int product, int name)
{
    const struct gear *g = gear_of(product, name);
    return !g ? 0 : g->name == RATE_NEW ? g->most | 0x100 : g->name == DPI_BYTE ? g->most | 0x10000 : g->most ? g->most : 1;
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

/* The spectrum effect for each light of a model that gets only colors, or a soft white if it stands no effect. */
static int hand_back(struct v4_device *d)
{
    const struct model *m = d->model;
    int error = 0;
    d->drawn = 0;
    if (m->back == BACK_NONE) {
        uint8_t soft[MAX_ROWS * MAX_COLUMNS * 3];
        memset(soft, 32, sizeof soft);
        return frame(d, soft, m->rows * m->columns * 3u);
    }
    for (int i = 0; i < m->lights_count; i++) {
        const uint8_t spectrum[3] = {STORE_NONE, m->lights[i], EFFECT_SPECTRUM}, mouse[3] = {STORE_NONE, m->lights[i], OLD_EFFECT_SPECTRUM};
        const uint8_t standard = OLD_EFFECT_SPECTRUM, id = m->back_transaction;
        int failed = m->back == BACK_EXTENDED ? send_report(d, id, CLASS_LIGHT, SET_EFFECT, EFFECT_SIZE, spectrum, 3)
                   : m->back == BACK_MOUSE ? send_report(d, id, CLASS_OLD_LIGHT, OLD_MOUSE_EFFECT, 3, mouse, 3)
                   : send_report(d, id, CLASS_OLD_LIGHT, OLD_EFFECT, 1, &standard, 1);
        error = error ? error : failed;
    }
    return error;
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
    const struct effect *e = &EFFECTS[d->rest.name];
    size_t count = describe(d->model, e, d->rest.option, d->rest.colors[0], d->rest.colors[1], arguments);
    int failed = send_report(d, d->model->transaction, CLASS_LIGHT, SET_EFFECT, (uint8_t)(EFFECT_SIZE + 3 * e->colors), arguments, count);
    return error ? error : failed;
}

/* Put back the settings that were changed, then hand the lights back to the device's own spectrum
 * effect, or to the one that the user stored, see v4_rest, without storing it. Returns 0 or the first error; it always tries everything. */
int v4_release(struct v4_device *d)
{
    RETURN_LOCKED(d, d->model->effects ? release(d) : hand_back(d));
}
