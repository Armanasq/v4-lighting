/* Read, from an MSI M99 Pro (04d9:a31c), what its lighting channel holds. It sends the mouse no command and no setting.
 *
 *     gcc -O2 -Wall -Wextra -o mouse_read tests/hardware/mouse_read.c
 *     pkexec "$PWD/mouse_read" /dev/bus/usb/001/006                what the channel holds now
 *     pkexec "$PWD/mouse_read" /dev/bus/usb/001/006 FB1255         ask for version, color and effect, with this key
 *
 * Without a key only two requests reach the mouse, both standard reads: its report descriptor (as every computer reads
 * from every HID device when it is plugged in) and, if that descriptor declares an 8-byte feature report, that report.
 *
 * With a key it also asks the three questions 80, 8C and 8D, which on the sibling 04d9:a09f return the firmware version,
 * the color and the effect (github.com/salahmak/holtek-a09f-config, docs/PROTOCOL.md). They change nothing there. The first
 * answer has to be 80 and the release that USB reports, a second source; otherwise the other two are not asked. A wrong
 * key spoils the checksum, and the mouse then ignores the question. No other command can leave this program.
 *
 * It opens nothing but this exact mouse, first gives up the right to touch any interface but number 2, which has no
 * driver, and so can neither reset the mouse nor take it from the pointer. */
#include <errno.h>
#include <fcntl.h>
#include <linux/usbdevice_fs.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

enum { CHANNEL = 2, REPORT_SIZE = 8, DESCRIPTOR_SIZE = 28 };

/* The device and its configuration as read from an M99 Pro of release 3.06. Anything else is another mouse. */
static const uint8_t KNOWN[] = {
    0x12, 0x01, 0x00, 0x02, 0x00, 0x00, 0x00, 0x08, 0xd9, 0x04, 0x1c, 0xa3, 0x06, 0x03, 0x01, 0x02, 0x00, 0x01,
    0x09, 0x02, 0x54, 0x00, 0x03, 0x01, 0x00, 0xa0, 0x32, 0x09, 0x04, 0x00, 0x00, 0x01, 0x03, 0x01, 0x02, 0x00,
    0x09, 0x21, 0x10, 0x01, 0x00, 0x01, 0x22, 0x47, 0x00, 0x07, 0x05, 0x81, 0x03, 0x10, 0x00, 0x01, 0x09, 0x04,
    0x01, 0x00, 0x01, 0x03, 0x00, 0x00, 0x00, 0x09, 0x21, 0x10, 0x01, 0x00, 0x01, 0x22, 0x75, 0x00, 0x07, 0x05,
    0x82, 0x03, 0x20, 0x00, 0x02, 0x09, 0x04, 0x02, 0x00, 0x01, 0x03, 0x00, 0x00, 0x00, 0x09, 0x21, 0x10, 0x01,
    0x00, 0x01, 0x22, 0x1c, 0x00, 0x07, 0x05, 0x03, 0x03, 0x40, 0x00, 0x04};

static int fail(const char *what, int error)
{
    fprintf(stderr, "STOP  %s: %s\n", what, strerror(error));
    return 1;
}

static void show(const char *what, const uint8_t *data, int length)
{
    printf("%s ", what);
    for (int i = 0; i < length; i++)
        printf("%02x", data[i]);
    printf("\n");
}

/* Does the descriptor declare a feature report of 8 x 8 bits without a report id? */
static int feature_of_8(const uint8_t *d, int length)
{
    unsigned size = 0, count = 0, bits = 0;
    for (int i = 0; i < length;) {
        int data = d[i] & 3;
        data = data == 3 ? 4 : data;
        if (d[i] == 0xFE || i + data >= length)
            return 0;
        unsigned value = 0;
        for (int k = data; k > 0; k--)
            value = value << 8 | d[i + k];
        switch (d[i] & 0xFC) {
        case 0x74: size = value; break;
        case 0x94: count = value; break;
        case 0x84: return 0; /* report ids: not the layout known from a09f */
        case 0xB0: bits += size * count; break;
        }
        i += 1 + data;
    }
    return bits == REPORT_SIZE * 8;
}

/* The sibling's scrambling: places, key, 3 bits to the left, sums. */
static const uint8_t ADD[REPORT_SIZE] = {0x25, 0xF6, 0xE4, 0x76, 0x47, 0x54, 0xE6, 0x76};

static void scramble(const uint8_t *p, const char *k, uint8_t *wire)
{
    const uint8_t q[REPORT_SIZE] = {p[5], (uint8_t)(p[4] ^ k[0]), (uint8_t)(p[7] ^ k[1]), (uint8_t)(p[6] ^ k[2]),
                                    (uint8_t)(p[1] ^ k[3]), (uint8_t)(p[0] ^ k[4]), (uint8_t)(p[3] ^ k[5]), p[2]};
    for (int i = 0; i < REPORT_SIZE; i++)
        wire[i] = (uint8_t)((uint8_t)(q[i] << 3 | q[(i + 1) % REPORT_SIZE] >> 5) + ADD[i]);
}

static void unscramble(const uint8_t *wire, const char *k, uint8_t *p)
{
    uint8_t t[REPORT_SIZE], q[REPORT_SIZE];
    for (int i = 0; i < REPORT_SIZE; i++)
        t[i] = (uint8_t)(wire[i] - ADD[i]);
    for (int i = 0; i < REPORT_SIZE; i++)
        q[i] = (uint8_t)(t[i] >> 3 | t[(i + 7) % REPORT_SIZE] << 5);
    const uint8_t plain[REPORT_SIZE] = {(uint8_t)(q[5] ^ k[4]), (uint8_t)(q[4] ^ k[3]), q[7], (uint8_t)(q[6] ^ k[5]),
                                        (uint8_t)(q[1] ^ k[0]), q[0], (uint8_t)(q[3] ^ k[2]), (uint8_t)(q[2] ^ k[1])};
    memcpy(p, plain, REPORT_SIZE);
}

static int get(int fd, uint8_t type, uint8_t request, uint16_t value, uint8_t *data, uint16_t length)
{
    struct usbdevfs_ctrltransfer read = {type, request, value, CHANNEL, length, 1000, data};
    return ioctl(fd, USBDEVFS_CONTROL, &read);
}

static int ask(int fd, const char *key, uint8_t question, uint8_t *answer)
{
    uint8_t plain[REPORT_SIZE] = {question, 0, 0, 0, 0, 0, 0, (uint8_t)(0xFF - question)}, wire[REPORT_SIZE];
    if (question != 0x80 && question != 0x8C && question != 0x8D)
        return fail("this question is not allowed", EPERM);
    scramble(plain, key, wire);
    if (get(fd, 0x21, 9, 0x0300, wire, sizeof wire) != sizeof wire)
        return fail("question", errno);
    usleep(20000); /* as the makers' own tools */
    if (get(fd, 0xA1, 1, 0x0300, wire, sizeof wire) != sizeof wire)
        return fail("answer", errno);
    unscramble(wire, key, answer);
    show(question == 0x80 ? "version" : question == 0x8C ? "color" : "effect", answer, REPORT_SIZE);
    return 0;
}

int main(int count, char **arguments)
{
    struct stat node;
    uint8_t found[sizeof KNOWN + 1], descriptor[DESCRIPTOR_SIZE], report[REPORT_SIZE];
    uint32_t only = 1u << CHANNEL;
    unsigned channel = CHANNEL;
    int result = 1, got;
    const char *key = count == 3 ? arguments[2] : NULL;

    if (key && (strlen(key) != 6 || strspn(key, "0123456789ABCDEF") != 6))
        return fail("a key is 6 of the characters 0-9 and A-F", EINVAL);
    if (count < 2 || count > 3 || strncmp(arguments[1], "/dev/bus/usb/", 13) || strstr(arguments[1], ".."))
        return fail("one argument is needed, /dev/bus/usb/BUS/DEVICE", EINVAL);
    int fd = open(arguments[1], O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0)
        return fail("open", errno);
    if (fstat(fd, &node) || !S_ISCHR(node.st_mode) || major(node.st_rdev) != 189)
        fail("this is not a USB device", ENODEV);
    else if (read(fd, found, sizeof found) != sizeof KNOWN || memcmp(found, KNOWN, sizeof KNOWN))
        fail("this is not the known M99 Pro", ENODEV);
    else if (ioctl(fd, USBDEVFS_DROP_PRIVILEGES, &only))
        fail("giving up rights", errno);
    else if (ioctl(fd, USBDEVFS_CLAIMINTERFACE, &channel))
        fail("the lighting channel is in use", errno);
    else {
        if ((got = get(fd, 0x81, 6, 0x2200, descriptor, sizeof descriptor)) != sizeof descriptor)
            fail("report descriptor", got < 0 ? errno : EIO);
        else {
            show("descriptor", descriptor, got);
            if (!feature_of_8(descriptor, got))
                fail("no 8-byte feature report; nothing more was asked", ENOTSUP);
            else if ((got = get(fd, 0xA1, 1, 0x0300, report, sizeof report)) < 0)
                fail("feature report", errno);
            else {
                show("feature", report, got);
                result = 0;
                if (key) {
                    if (ask(fd, key, 0x80, report) || report[0] != 0x80 || report[1] != KNOWN[13] || report[2] != KNOWN[12])
                        result = fail("this is not the answer of a mouse that knows this key", EPROTO);
                    else
                        result = ask(fd, key, 0x8C, report) || ask(fd, key, 0x8D, report);
                }
            }
        }
        ioctl(fd, USBDEVFS_RELEASEINTERFACE, &channel);
    }
    close(fd);
    return result;
}
