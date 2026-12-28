/* key-light: the only way from the app to the lights of devices whose colors go to a part (USB interface) that also reports keys, or to one
 * for which Linux makes no device file. A small program that runs as root, as long as one such light is on:
 *
 *     key-light hidraw7        the device file /dev/hidraw7
 *     key-light 3-2.1:1.3      interface 3 of the USB device 3-2.1, one without a device file
 *
 * Its caller gives it colors, never a message: the drivers (FAMILIES, each on hid_light.h) are in here, with their lists of what may go out and
 * their pauses. It has no call that reads keys. See docs/SAFETY.md, and hid_keys.h for what is opened and how.
 *
 * Once the device is open it gives up root, and can open nothing more. Then, all numbers of 4 bytes as this computer writes them:
 *
 *     out   0, the number of lights, the version of the device or 0
 *     in    3 bytes for each light, red, green and blue: a picture
 *     out   0, or the error of this picture. And so on
 *     in    the end of the line: the device gets its own light back, and the program ends
 *
 * If the device can't be opened it says that error first (see hl_open) and ends. Exit codes: 0 done; 1 failed; 2 wrong use.
 * v4/system/setup-root.sh installs it. Any program of the person at the computer can start it. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <unistd.h>

#ifndef HIDRAWS /* the checks have their own */
#define HIDRAWS "/sys/class/hidraw"
#define DEVICES "/sys/bus/usb/devices"
#define HID_FILE "/dev/%s"
#define USB_FILE "/dev/bus/usb/%03d/%03d"
#define FILES 1 /* it has more than one open, so it can open none */
#endif
enum { NOBODY = 65534, LIGHTS = 4096 };

struct hl;
/* The app's names for the drivers, as setup-root.sh builds them: the calls of each have its name in front. */
#define FAMILIES(X) X(hyperx_alone) X(razer_keys)
#define DECLARE(name) \
    struct hl *name##_hl_open(const char *path, int release, int *error, const int *outputs, int count); \
    int name##_hl_lights(struct hl *h); \
    int name##_hl_version(struct hl *h); \
    int name##_hl_frame(struct hl *h, const uint8_t *rgb, size_t length); \
    int name##_hl_release(struct hl *h); \
    void name##_hl_close(struct hl *h);
FAMILIES(DECLARE)
#define ROW(name) {name##_hl_open, name##_hl_lights, name##_hl_version, name##_hl_frame, name##_hl_release, name##_hl_close},
static const struct {
    struct hl *(*open)(const char *, int, int *, const int *, int);
    int (*lights)(struct hl *), (*version)(struct hl *), (*frame)(struct hl *, const uint8_t *, size_t), (*release)(struct hl *);
    void (*close)(struct hl *);
} DRIVERS[] = {FAMILIES(ROW)};

/* A number in a file of /sys, or -1. */
static int number(const char *folder, const char *name, int base)
{
    char path[512], text[16] = "", *end;
    if (snprintf(path, sizeof path, "%s/%s", folder, name) >= (int)sizeof path)
        return -1;
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    ssize_t size = fd < 0 ? -1 : read(fd, text, sizeof text - 1);
    if (fd >= 0)
        close(fd);
    long value = strtol(text, &end, base);
    return size > 0 && end > text && value >= 0 && value <= 0xFFFF ? (int)value : -1;
}

/* From the one argument to the file and the release of the device. Nothing but "hidraw" with a number and the name of a USB interface is taken. */
static int find(const char *said, char *path, size_t size, int *release)
{
    char folder[256], device[40];
    const size_t length = strlen(said), digits = strspn(said, "0123456789"), whole = strspn(said, "0123456789-.");
    if (length < sizeof device && !strncmp(said, "hidraw", 6) && length > 6 && length <= 10 && strspn(said + 6, "0123456789") == length - 6) {
        snprintf(folder, sizeof folder, HIDRAWS "/%s/device/../..", said);
        *release = number(folder, "bcdDevice", 16);
        return snprintf(path, size, HID_FILE, said) < (int)size ? 0 : -EINVAL;
    }
    /* 3-2.1:1.3: the port, configuration 1, interface 3 */
    if (length >= sizeof device || !digits || said[digits] != '-' || strncmp(said + whole, ":1.", 3) || strstr(said, "..") ||
        !said[whole + 3] || strspn(said + whole + 3, "0123456789") != length - whole - 3 || length - whole - 3 > 2)
        return -EINVAL;
    memcpy(device, said, whole);
    device[whole] = 0;
    snprintf(folder, sizeof folder, DEVICES "/%s", device);
    const int bus = number(folder, "busnum", 10), port = number(folder, "devnum", 10);
    *release = number(folder, "bcdDevice", 16);
    if (bus < 1 || port < 1)
        return -ENODEV;
    return snprintf(path, size, USB_FILE "#%d", bus, port, atoi(said + whole + 3)) < (int)size ? 0 : -EINVAL;
}

/* From here on it is nobody, whom no other process may look into, and it can open no file. */
static int give_up_root(void)
{
    const struct rlimit none = {0, 0}, one = {FILES, FILES};
    if (!geteuid() && (setgroups(0, NULL) || setresgid(NOBODY, NOBODY, NOBODY) || setresuid(NOBODY, NOBODY, NOBODY) || !setuid(0)))
        return -EPERM;
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) || prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) || setrlimit(RLIMIT_CORE, &none) || setrlimit(RLIMIT_NOFILE, &one))
        return -errno;
    return 0;
}

static volatile sig_atomic_t ended;
static void end(int number) { ended = number; }

/* All of it, or 0 at the end of the line. */
static int whole(uint8_t *data, size_t size)
{
    for (size_t got = 0; got < size;) {
        if (ended) /* ponytail: a signal between this line and read() is seen with the next picture. ppoll() if that ever matters */
            return 0;
        ssize_t more = read(0, data + got, size - got);
        if (more < 0 && errno == EINTR)
            continue;
        if (more <= 0)
            return 0;
        got += (size_t)more;
    }
    return 1;
}

static int say(const int32_t *numbers, size_t size) { return write(1, numbers, size) == (ssize_t)size; }

int main(int count, char **arguments)
{
    static uint8_t rgb[LIGHTS * 3];
    char path[600];
    int release = -1, error = -ENODEV, drawn = 0;
    size_t driver = 0;
    struct hl *h = NULL;
    /* What ends the caller must not cost the device its light: then this ends as at the end of the line. */
    const struct sigaction last = {.sa_handler = end};
    for (size_t i = 0; i < 3; i++)
        sigaction((const int[]){SIGINT, SIGHUP, SIGTERM}[i], &last, NULL);
    signal(SIGPIPE, SIG_IGN);
    if (count != 2 || find(arguments[1], path, sizeof path, &release) == -EINVAL)
        return fputs("use: key-light hidraw7, or key-light 3-2.1:1.3\n", stderr), 2;
    for (size_t i = 0; release >= 0 && !h && error == -ENODEV && i < sizeof DRIVERS / sizeof *DRIVERS; i++)
        h = DRIVERS[driver = i].open(path, release, &error, NULL, 0);
    const int kept = give_up_root();
    if (h && kept) {
        DRIVERS[driver].close(h);
        h = NULL;
        error = kept;
    }
    const int32_t first[3] = {h ? 0 : error, h ? DRIVERS[driver].lights(h) : 0, h ? DRIVERS[driver].version(h) : 0};
    int ok = say(first, sizeof first) && h;
    while (ok && whole(rgb, (size_t)first[1] * 3)) {
        const int32_t result = DRIVERS[driver].frame(h, rgb, (size_t)first[1] * 3);
        drawn = 1;
        ok = say(&result, sizeof result);
    }
    if (h && drawn)
        ok = !DRIVERS[driver].release(h);
    if (h)
        DRIVERS[driver].close(h);
    return !(h && (ok || !drawn));
}
