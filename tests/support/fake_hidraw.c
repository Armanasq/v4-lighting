/* Test only: loaded with LD_PRELOAD, it answers hidraw calls the way the devices do.
 * A "device" is a folder with: node (opened by the driver), identity ("vendor product place"),
 * sent (every report written, 90 bytes each). A file named gone or mute makes it fail, and one named
 * deaf makes it accept settings without changing them. With one named leaves, the keyboard is gone
 * right after its polling rate was changed. Settings last as long as this process. With one named busy it always
 * says so, and with one named asleep it answers as a receiver does whose mouse is not there. One named ends has a
 * number: the device is unplugged once it got that many reports.
 * A file named has-0405 holds the 80 arguments of the setting that class 04, command 05 writes and command 85 reads.
 * What has no such file is not known to the device, and one that is deaf does not change them. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <linux/hidraw.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <sys/ioctl.h>
#include <unistd.h>

static unsigned char last[1024][90];
static struct timespec when[sizeof last / sizeof *last]; /* its last report came */
/* The settings of the keyboard: brightness, Game Mode, macro light, macro blink, polling rate (1000 Hz). */
static unsigned char settings[5] = {200, 0, 0, 0, 8};

static unsigned char *setting(const unsigned char *report)
{
    switch (report[6] << 8 | (report[7] & 0x7F)) {
    case 0x0F04: return &settings[0];
    case 0x0300: return &settings[report[9] == 8 ? 1 : 2];
    case 0x0302: return &settings[3];
    case 0x0040: return &settings[4];
    }
    return NULL;
}

/* The file of a setting that is not about light, or 0 if the report is about something else. */
static int gear(const char *folder, const unsigned char *report, char *path, size_t size)
{
    const int class = report[6], command = report[7] & 0x7F;
    if (class != 2 && class != 4 && class != 7 && !(class == 0 && (command == 5 || command == 0x40)))
        return 0;
    snprintf(path, size, "%s/has-%02x%02x", folder, class, command);
    return 1;
}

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
        snprintf(path, sizeof path, "%s/deaf", folder);
        if (product == 0x0287 && last[fd][7] < 0x80 && setting(last[fd]) && access(path, F_OK))
            *setting(last[fd]) = last[fd][last[fd][6] ? 10 : 9];
        char kept[4200];
        if (product != 0x0287 && last[fd][7] < 0x80 && gear(folder, last[fd], kept, sizeof kept) && access(path, F_OK) && !access(kept, F_OK)) {
            f = fopen(kept, "wb");
            fwrite(last[fd] + 8, 1, 80, f);
            fclose(f);
        }
        snprintf(path, sizeof path, "%s/leaves", folder);
        if (last[fd][6] == 0 && last[fd][7] == 0x40 && !access(path, F_OK)) {
            snprintf(path, sizeof path, "%s/gone", folder);
            fclose(fopen(path, "w"));
        }
        snprintf(path, sizeof path, "%s/sent", folder);
        f = fopen(path, "ab");
        fwrite(last[fd], 1, 90, f);
        clock_gettime(CLOCK_MONOTONIC, &when[fd]);
        long got = ftell(f) / 90, most;
        fclose(f);
        snprintf(path, sizeof path, "%s/ends", folder);
        if ((f = fopen(path, "r"))) {
            int known = fscanf(f, "%ld", &most) == 1 && got >= most;
            fclose(f);
            snprintf(path, sizeof path, "%s/gone", folder);
            if (known)
                fclose(fopen(path, "w"));
        }
        return size;
    case 0x07:
        *(unsigned char *)data = 0;
        memcpy((char *)data + 1, last[fd], 90);
        snprintf(path, sizeof path, "%s/mute", folder);
        ((unsigned char *)data)[1] = access(path, F_OK) ? 2 : 5;
        snprintf(path, sizeof path, "%s/busy", folder);
        if (!access(path, F_OK))
            ((unsigned char *)data)[1] = 1;
        snprintf(path, sizeof path, "%s/slow", folder); /* holds the milliseconds for which it is busy with a change */
        if (last[fd][7] < 0x80 && (f = fopen(path, "r"))) {
            long ms = 0;
            struct timespec now;
            clock_gettime(CLOCK_MONOTONIC, &now);
            if (fscanf(f, "%ld", &ms) == 1 && (now.tv_sec - when[fd].tv_sec) * 1000 + (now.tv_nsec - when[fd].tv_nsec) / 1000000 < ms)
                ((unsigned char *)data)[1] = 1;
            fclose(f);
        }
        snprintf(path, sizeof path, "%s/asleep", folder);
        if (!access(path, F_OK))
            ((unsigned char *)data)[1] = 4;
        if (product == 0x0287 && last[fd][7] >= 0x80 && setting(last[fd]))
            ((unsigned char *)data)[last[fd][6] ? 11 : 10] = *setting(last[fd]);
        else if (last[fd][6] == 0 && last[fd][7] == 0x81)
            ((unsigned char *)data)[9] = 1, ((unsigned char *)data)[10] = 4;
        if (product != 0x0287 && ((unsigned char *)data)[1] == 2 && gear(folder, last[fd], path, sizeof path)) {
            f = fopen(path, "rb");
            if (!f)
                ((unsigned char *)data)[1] = 5;
            else {
                if (last[fd][7] >= 0x80 && fread((char *)data + 9, 1, 80, f) != 80)
                    ((unsigned char *)data)[1] = 3;
                fclose(f);
            }
        }
        if (last[fd][6] == 0 && last[fd][7] == 0x86)
            ((unsigned char *)data)[9] = 6;
        if (last[fd][6] == 0 && last[fd][7] == 0x82)
            memcpy((char *)data + 9, product == 0x0287 ? "TESTKEYBOARD01" : "TESTPAD02", product == 0x0287 ? 14 : 9);
        return size;
    }
    return errno = ENOTTY, -1;
}
