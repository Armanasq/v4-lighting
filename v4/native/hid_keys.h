/* hid_keys: the calls that hid_light.h makes, for native/key_light.c, which runs as root. Its drivers light devices whose colors go to a part
 * (USB interface) that also reports keys, or to one for which Linux makes no device file. docs/SAFETY.md says why, and what protects the user:
 *
 *  1. Nothing here can read what is typed. A device file is opened for writing only, so that Linux refuses each read. There is no read() here,
 *     and the one question that is passed on is for a feature report, never for an input report.
 *  2. "/dev/bus/usb/001/007#3" is interface 3 of a device without a device file for it. It is taken only if it is one for HID, can report
 *     nothing (no endpoint towards the computer), and Linux has no driver on it. No driver is ever detached. All rights to the other
 *     interfaces are given up first.
 *  3. Which of both ways a family needs is said by the family (.alone), and the other one is refused.
 *
 * One device is open at a time, as key_light.c needs it. Included by hid_light.h if HL_KEYS is defined.
 */
#ifndef HID_KEYS_H
#define HID_KEYS_H
#include <linux/usb/ch9.h>
#include <linux/usbdevice_fs.h>

static struct { int fd, interface; uint16_t vendor, product, declared; } hk = {.fd = -1};

static int hk_fail(int error) { errno = error; return -1; }

static int hk_control(uint8_t type, uint8_t request, uint16_t value, void *data, uint16_t length)
{
    struct usbdevfs_ctrltransfer transfer = {type, request, value, (uint16_t)hk.interface, length, 1000, data};
    return ioctl(hk.fd, USBDEVFS_CONTROL, &transfer);
}

/* What the device says about this interface. 0 only if nothing is unusual: one configuration, HID in each of its settings, no way to report. */
static int hk_silent(const uint8_t *d, size_t size)
{
    int ours = 0, found = 0;
    if (size < USB_DT_DEVICE_SIZE + USB_DT_CONFIG_SIZE || d[1] != USB_DT_DEVICE || d[17] != 1)
        return -ENODEV;
    hk.vendor = (uint16_t)(d[8] | d[9] << 8);
    hk.product = (uint16_t)(d[10] | d[11] << 8);
    hk.declared = 0;
    for (size_t at = USB_DT_DEVICE_SIZE; at < size; at += d[at]) {
        const uint8_t *one = d + at;
        if (size - at < 2 || one[0] < 2 || one[0] > size - at)
            return -ENODEV;
        if (one[1] == USB_DT_INTERFACE) {
            if (one[0] < USB_DT_INTERFACE_SIZE)
                return -ENODEV;
            ours = one[2] == hk.interface;
            if (ours && one[5] != USB_CLASS_HID)
                return -ENODEV;
            found |= ours;
        } else if (ours && one[1] == USB_DT_ENDPOINT && (one[0] < USB_DT_ENDPOINT_SIZE || one[2] & USB_DIR_IN)) {
            return -EACCES; /* it can report something, so it is not for this way */
        } else if (ours && one[1] == 0x21 && one[0] >= 9 && one[6] == 0x22) {
            hk.declared = (uint16_t)(one[7] | one[8] << 8);
        }
    }
    return found && hk.declared ? 0 : -ENODEV;
}

static int hk_open(const char *path, int flags, ...)
{
    char file[256];
    uint8_t described[4096];
    const char *mark = strrchr(path, '#');
    if ((flags & O_ACCMODE) != O_RDWR) /* a family's own file: none here has one */
        return hk_fail(EACCES);
    if (!mark)
        return open(path, O_WRONLY | O_CLOEXEC | O_NOFOLLOW);
    if (hk.fd >= 0 || (size_t)(mark - path) >= sizeof file)
        return hk_fail(EBUSY);
    memcpy(file, path, (size_t)(mark - path));
    file[mark - path] = 0;
    hk.interface = atoi(mark + 1);
    hk.fd = open(file, O_RDWR | O_CLOEXEC | O_NOFOLLOW); /* usbfs takes no request without both. Reading it gives the descriptors only */
    if (hk.fd < 0)
        return -1;
    uint32_t only = 1u << hk.interface;
    unsigned claimed = (unsigned)hk.interface;
    ssize_t size = read(hk.fd, described, sizeof described);
    int error = hk.interface < 0 || hk.interface > 31 || size < 0 ? -EINVAL : hk_silent(described, (size_t)size);
    if (!error && (ioctl(hk.fd, USBDEVFS_DROP_PRIVILEGES, &only) || ioctl(hk.fd, USBDEVFS_CLAIMINTERFACE, &claimed)))
        error = -errno; /* EBUSY: a driver has it, and keeps it */
    if (!error)
        return hk.fd;
    close(hk.fd);
    hk.fd = -1;
    return hk_fail(-error);
}

static int hk_close(int fd)
{
    if (fd == hk.fd)
        hk.fd = -1;
    return close(fd); /* gives the interface back too */
}

static int hk_ioctl(int fd, unsigned long request, void *argument)
{
    const unsigned number = _IOC_NR(request), size = _IOC_SIZE(request);
    const int alone = fd == hk.fd;
    if (_IOC_TYPE(request) != 'H')
        return hk_fail(EPERM);
    switch (number) {
    case _IOC_NR(HIDIOCGRDESCSIZE):
        if (alone)
            return *(int *)argument = hk.declared, 0;
        break;
    case _IOC_NR(HIDIOCGRDESC): {
        struct hidraw_report_descriptor *d = argument;
        if (alone)
            return d->size > sizeof d->value ? hk_fail(EINVAL) : hk_control(USB_DIR_IN | USB_RECIP_INTERFACE, USB_REQ_GET_DESCRIPTOR, 0x2200, d->value, (uint16_t)d->size) == (int)d->size ? 0 : hk_fail(EIO);
        break;
    }
    case _IOC_NR(HIDIOCGRAWINFO):
        if (alone)
            return *(struct hidraw_devinfo *)argument = (struct hidraw_devinfo){BUS_USB, (int16_t)hk.vendor, (int16_t)hk.product}, 0;
        break;
    case _IOC_NR(HIDIOCGRAWPHYS(0)):
        if (alone)
            return snprintf(argument, size, "usb/input%d", hk.interface) + 1;
        break;
    case _IOC_NR(HIDIOCSFEATURE(0)): /* as usbhid does it: a report without a number goes out without the 0 in front */
        if (alone) {
            uint8_t *report = argument;
            const unsigned skip = !report[0];
            int sent = hk_control(USB_DIR_OUT | USB_TYPE_CLASS | USB_RECIP_INTERFACE, 9, (uint16_t)(0x0300 | report[0]), report + skip, (uint16_t)(size - skip));
            return sent < 0 ? sent : sent + (int)skip;
        }
        break;
    case _IOC_NR(HIDIOCGFEATURE(0)):
        if (alone)
            return hk_fail(EPERM); /* no family asks one that has no device file */
        break;
    default:
        return hk_fail(EPERM); /* above all HIDIOCGINPUT, which says which keys are pressed */
    }
    return ioctl(fd, request, argument);
}

static ssize_t hk_write(int fd, const void *data, size_t size) { return fd == hk.fd ? hk_fail(EPERM) : write(fd, data, size); }
static ssize_t hk_read(int fd, void *data, size_t size) { (void)fd, (void)data, (void)size; return hk_fail(EPERM); }

#define open(...) hk_open(__VA_ARGS__)
#define close(fd) hk_close(fd)
#define ioctl(fd, request, argument) hk_ioctl(fd, request, (void *)(uintptr_t)(argument))
#define write(fd, data, size) hk_write(fd, data, size)
#define read(fd, data, size) hk_read(fd, data, size)
#endif
