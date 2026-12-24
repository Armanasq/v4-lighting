/* The lighting channel of an MSI M99 Pro mouse (USB 04d9:a31c), over Linux usbfs: open it, ask it, set color and effect.
 * Used by mouse_light.c and tests/hardware/mouse_color.c. The program that includes this file defines spend().
 *
 * Every write may go to the mouse's permanent memory (it does on its sibling 04d9:a09f), and a wrong command can do lasting
 * harm: a sibling lost its sensor after writes to 03 until they were undone, and reading 09 hangs another one until it is
 * plugged in again. Hence the safety rules:
 *
 *  1. allowed() is the only way out. It knows five commands and checks every byte of them:
 *       80, 8C, 8D   which version, color and effect are you?
 *       0C R G B     take this color
 *       0D e p p     take this effect, with values that the makers' own programs use
 *     Never sent: 03, 06, 07, 08, 09, 89, 10, 11, 12 and everything else.
 *  2. Before every 0C and 0D spend() is asked, which counts writes and says no when there were enough.
 *  3. Only this very mouse, byte for byte as the owner's was read, and only after it answered with the version that USB
 *     reports. Only interface 2, which has no driver: all rights to the others are given up first.
 *
 * Sources: github.com/salahmak/holtek-a09f-config (docs/PROTOCOL.md) and .../Abnegation/Gaming-Fury-Mouse-for-Linux for the
 * siblings; a real a31c answered 80, 8C and 8D on 24 December 2026, see docs/MSI_M99_CAPTURE.md. */
#include <errno.h>
#include <fcntl.h>
#include <linux/usbdevice_fs.h>
#include <stdint.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

enum { CHANNEL = 2, PACKET = 8, PAUSE_US = 20000 /* as the makers' own programs */ };
enum { VERSION = 0x80, GET_COLOR = 0x8C, GET_EFFECT = 0x8D, SET_COLOR = 0x0C, SET_EFFECT = 0x0D };
static const char KEY[] = "FB1464";

/* The device and its configuration as read from an M99 Pro of release 3.06. Anything else is another mouse. */
static const uint8_t KNOWN[] = {
    0x12, 0x01, 0x00, 0x02, 0x00, 0x00, 0x00, 0x08, 0xd9, 0x04, 0x1c, 0xa3, 0x06, 0x03, 0x01, 0x02, 0x00, 0x01,
    0x09, 0x02, 0x54, 0x00, 0x03, 0x01, 0x00, 0xa0, 0x32, 0x09, 0x04, 0x00, 0x00, 0x01, 0x03, 0x01, 0x02, 0x00,
    0x09, 0x21, 0x10, 0x01, 0x00, 0x01, 0x22, 0x47, 0x00, 0x07, 0x05, 0x81, 0x03, 0x10, 0x00, 0x01, 0x09, 0x04,
    0x01, 0x00, 0x01, 0x03, 0x00, 0x00, 0x00, 0x09, 0x21, 0x10, 0x01, 0x00, 0x01, 0x22, 0x75, 0x00, 0x07, 0x05,
    0x82, 0x03, 0x20, 0x00, 0x02, 0x09, 0x04, 0x02, 0x00, 0x01, 0x03, 0x00, 0x00, 0x00, 0x09, 0x21, 0x10, 0x01,
    0x00, 0x01, 0x22, 0x1c, 0x00, 0x07, 0x05, 0x03, 0x03, 0x40, 0x00, 0x04};
/* The reports of its channel: 32 bytes output, 8 bytes feature. */
static const uint8_t REPORTS[] = {0x06, 0x00, 0xff, 0x0a, 0x00, 0xff, 0xa1, 0x01, 0x15, 0x00, 0x26, 0xff, 0x00, 0x75,
                                  0x08, 0x95, 0x20, 0x09, 0x21, 0x91, 0x02, 0x09, 0x22, 0x95, 0x08, 0xb1, 0x02, 0xc0};

/* May one more write reach the mouse? Counts it if so. Defined by the program. */
static int spend(void);

/* Places, key, 3 bits to the left, sums. */
static const uint8_t ADD[PACKET] = {0x25, 0xF6, 0xE4, 0x76, 0x47, 0x54, 0xE6, 0x76};

static void scramble(const uint8_t *p, const char *k, uint8_t *wire)
{
    const uint8_t q[PACKET] = {p[5], (uint8_t)(p[4] ^ k[0]), (uint8_t)(p[7] ^ k[1]), (uint8_t)(p[6] ^ k[2]),
                               (uint8_t)(p[1] ^ k[3]), (uint8_t)(p[0] ^ k[4]), (uint8_t)(p[3] ^ k[5]), p[2]};
    for (int i = 0; i < PACKET; i++)
        wire[i] = (uint8_t)((uint8_t)(q[i] << 3 | q[(i + 1) % PACKET] >> 5) + ADD[i]);
}

static void unscramble(const uint8_t *wire, const char *k, uint8_t *p)
{
    uint8_t t[PACKET], q[PACKET];
    for (int i = 0; i < PACKET; i++)
        t[i] = (uint8_t)(wire[i] - ADD[i]);
    for (int i = 0; i < PACKET; i++)
        q[i] = (uint8_t)(t[i] >> 3 | t[(i + 7) % PACKET] << 5);
    const uint8_t plain[PACKET] = {(uint8_t)(q[5] ^ k[4]), (uint8_t)(q[4] ^ k[3]), q[7], (uint8_t)(q[6] ^ k[5]),
                                   (uint8_t)(q[1] ^ k[0]), q[0], (uint8_t)(q[3] ^ k[2]), (uint8_t)(q[2] ^ k[1])};
    memcpy(p, plain, PACKET);
}

/* The effects of the siblings and the values their programs send: brightness 0 to ff; speed and length 0 to 4; colors
 * 0 (the one color), 1 or 2 (their table). Only what 1, 2 and 8 look like differs between the siblings, not their values. */
static int effect_allowed(uint8_t effect, uint8_t first, uint8_t second)
{
    switch (effect) {
    case 0: return !first && !second;                                    /* off */
    case 1: case 5: case 8: case 11: return second <= 2;                 /* brightness, colors */
    case 2: case 6: case 7: return first <= 4 && second <= 2;            /* speed or length, colors */
    case 3: case 4: return first <= 4;                                   /* speed, brightness */
    case 9: return (second & 15) <= 2 && second >> 4 <= 4;               /* brightness, speed and colors */
    case 10: return second <= 4;                                         /* brightness, speed */
    }
    return 0;
}

static int allowed(const uint8_t *p)
{
    uint8_t sum = 0;
    for (int i = 0; i < PACKET; i++)
        sum = (uint8_t)(sum + p[i]);
    if (sum != 0xFF || p[4] || p[5] || p[6])
        return 0;
    switch (p[0]) {
    case VERSION: case GET_COLOR: case GET_EFFECT: return !p[1] && !p[2] && !p[3];
    case SET_COLOR: return 1;
    case SET_EFFECT: return effect_allowed(p[1], p[2], p[3]);
    }
    return 0;
}

static int control(int fd, uint8_t type, uint8_t request, uint16_t value, uint8_t *data, uint16_t length)
{
    struct usbdevfs_ctrltransfer transfer = {type, request, value, CHANNEL, length, 1000, data};
    int moved = ioctl(fd, USBDEVFS_CONTROL, &transfer);
    return moved < 0 ? -errno : moved == length ? 0 : -EIO;
}

static int send_command(int fd, uint8_t command, const uint8_t *values)
{
    uint8_t plain[PACKET] = {command}, wire[PACKET];
    if (values)
        memcpy(plain + 1, values, 3);
    plain[7] = (uint8_t)(0xFF - command - plain[1] - plain[2] - plain[3]);
    if (!allowed(plain))
        return -EPERM;
    if (command < 0x80 && !spend())
        return -EDQUOT;
    scramble(plain, KEY, wire);
    int error = control(fd, 0x21, 9, 0x0300, wire, sizeof wire);
    usleep(PAUSE_US);
    return error;
}

/* Ask twice, and believe only two answers that agree. `values` gets the 3 bytes after the question. */
static int ask(int fd, uint8_t question, uint8_t *values)
{
    uint8_t wire[PACKET], answer[2][PACKET];
    for (int i = 0; i < 2; i++) {
        int error = send_command(fd, question, NULL);
        if (!error)
            error = control(fd, 0xA1, 1, 0x0300, wire, sizeof wire);
        if (error)
            return error;
        unscramble(wire, KEY, answer[i]);
    }
    if (answer[0][0] != question || memcmp(answer[0], answer[1], PACKET))
        return -EPROTO;
    memcpy(values, answer[0] + 1, 3);
    return 0;
}

/* Open the mouse behind a node such as /dev/bus/usb/001/010. Returns a file, or a negative error if anything is not as
 * it was read from the owner's mouse. */
static int open_mouse(const char *path)
{
    struct stat node;
    uint8_t found[sizeof KNOWN + 1], version[3];
    uint32_t only = 1u << CHANNEL;
    unsigned channel = CHANNEL;
    int fd = open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW), error = 0;
    if (fd < 0)
        return -errno;
    if (fstat(fd, &node) || !S_ISCHR(node.st_mode) || major(node.st_rdev) != 189 ||
        read(fd, found, sizeof found) != sizeof KNOWN || memcmp(found, KNOWN, sizeof KNOWN))
        error = -ENODEV;
    else if (ioctl(fd, USBDEVFS_DROP_PRIVILEGES, &only) || ioctl(fd, USBDEVFS_CLAIMINTERFACE, &channel))
        error = -errno;
    else if (!(error = control(fd, 0x81, 6, 0x2200, found, sizeof REPORTS)) && memcmp(found, REPORTS, sizeof REPORTS))
        error = -ENODEV;
    else if (!error && !(error = ask(fd, VERSION, version)) && (version[0] != KNOWN[13] || version[1] != KNOWN[12] || version[2]))
        error = -EPROTO;
    if (error) {
        close(fd); /* gives the channel back too */
        return error;
    }
    return fd;
}
