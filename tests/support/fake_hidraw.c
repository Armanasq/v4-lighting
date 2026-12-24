/* Test only: loaded with LD_PRELOAD, it answers hidraw calls the way the devices do.
 * A "device" is a folder with: node (opened by the driver), identity ("vendor product place"),
 * sent (every report written, 90 bytes each). A file named gone or mute makes it fail. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <linux/hidraw.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

static unsigned char last[1024][90];

int ioctl(int fd, unsigned long request, ...)
{
    va_list list;
    va_start(list, request);
    void *data = va_arg(list, void *);
    va_end(list);
    if (_IOC_TYPE(request) != 'H') {
        int (*real)(int, unsigned long, ...) = (int (*)(int, unsigned long, ...))dlsym(RTLD_NEXT, "ioctl");
        return real(fd, request, data);
    }
    char link[64], folder[4096], path[4200], place[200];
    unsigned vendor, product;
    snprintf(link, sizeof link, "/proc/self/fd/%d", fd);
    ssize_t n = readlink(link, folder, sizeof folder - 1);
    folder[n > 0 ? n : 0] = 0;
    *strrchr(folder, '/') = 0;
    snprintf(path, sizeof path, "%s/gone", folder);
    if (!access(path, F_OK))
        return errno = ENODEV, -1;
    snprintf(path, sizeof path, "%s/identity", folder);
    FILE *f = fopen(path, "r");
    if (!f || fscanf(f, "%x %x %199s", &vendor, &product, place) != 3)
        return errno = EIO, -1;
    fclose(f);
    int size = _IOC_SIZE(request);
    switch (_IOC_NR(request)) {
    case 0x03:
        *(struct hidraw_devinfo *)data = (struct hidraw_devinfo){3, (short)vendor, (short)product};
        return 0;
    case 0x05:
        strncpy(data, place, size);
        return strlen(place) + 1;
    case 0x06:
        if (size != 91 || *(unsigned char *)data)
            return errno = EINVAL, -1;
        memcpy(last[fd], (char *)data + 1, 90);
        snprintf(path, sizeof path, "%s/sent", folder);
        f = fopen(path, "ab");
        fwrite(last[fd], 1, 90, f);
        fclose(f);
        return size;
    case 0x07:
        *(unsigned char *)data = 0;
        memcpy((char *)data + 1, last[fd], 90);
        snprintf(path, sizeof path, "%s/mute", folder);
        ((unsigned char *)data)[1] = access(path, F_OK) ? 2 : 5;
        ((unsigned char *)data)[9] = 1;
        ((unsigned char *)data)[10] = 4;
        if (last[fd][7] == 0x82)
            memcpy((char *)data + 9, product == 0x0287 ? "TESTKEYBOARD01" : "TESTPAD02", product == 0x0287 ? 14 : 9);
        return size;
    }
    return errno = ENOTTY, -1;
}
