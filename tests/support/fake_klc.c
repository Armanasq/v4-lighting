/* Test only: loaded with LD_PRELOAD, it answers for a SteelSeries KLC keyboard. A "device" is a folder with
 * node (opened by the driver) and identity ("vendor product place"). Every report the driver sends is added to
 * sent: 8 bytes monotonic time in ns, 8 bytes size, the report. A file named gone makes every call fail, mute keeps the
 * version query unanswered, and refuse makes the keyboard refuse colors. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <linux/hidraw.h>
#include <poll.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

static const unsigned char DESCRIPTOR[] = "\x06\xc0\xff\x09\x01\xa1\x01\x06\xc1\xff\x15\x00\x26\xff\x00\x75\x08\x09\xf0"
    "\x95\x40\x81\x02\x09\xf1\x95\x40\x91\x02\x09\xf2\x96\x0c\x02\xb1\x02\xc0"; /* read from the laptop's /sys */
static int asked[1024];

/* The path of a file in the folder of this device, or NULL if fd is something else. */
static const char *file(int fd, const char *name)
{
    static _Thread_local char path[4200];
    char link[64];
    snprintf(link, sizeof link, "/proc/self/fd/%d", fd);
    ssize_t n = readlink(link, path, 4096);
    if (n < 5 || fd >= 1024 || memcmp(path + n - 5, "/node", 5))
        return NULL;
    strcpy(path + n - 4, name);
    return path;
}
static int is(int fd, const char *state) { return !access(file(fd, state), F_OK); }

static void keep(int fd, const void *report, size_t size)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    int64_t head[2] = {t.tv_sec * 1000000000ll + t.tv_nsec, (int64_t)size};
    FILE *f = fopen(file(fd, "sent"), "ab");
    fwrite(head, 1, sizeof head, f);
    fwrite(report, 1, size, f);
    fclose(f);
}

int ioctl(int fd, unsigned long request, ...)
{
    va_list list;
    va_start(list, request);
    void *data = va_arg(list, void *);
    va_end(list);
    if (_IOC_TYPE(request) != 'H' || !file(fd, "")) {
        int (*real)(int, unsigned long, ...) = (int (*)(int, unsigned long, ...))dlsym(RTLD_NEXT, "ioctl");
        return real(fd, request, data);
    }
    if (is(fd, "gone"))
        return errno = ENODEV, -1;
    unsigned vendor, product;
    char place[200];
    FILE *f = fopen(file(fd, "identity"), "r");
    if (!f || fscanf(f, "%x %x %199s", &vendor, &product, place) != 3)
        return errno = EIO, -1;
    fclose(f);
    switch (_IOC_NR(request)) {
    case 1:
        *(int *)data = sizeof DESCRIPTOR - 1;
        return 0;
    case 2:
        memcpy(((struct hidraw_report_descriptor *)data)->value, DESCRIPTOR, sizeof DESCRIPTOR - 1);
        return 0;
    case 3:
        *(struct hidraw_devinfo *)data = (struct hidraw_devinfo){3, (short)vendor, (short)product};
        return 0;
    case 5:
        strncpy(data, place, _IOC_SIZE(request));
        return (int)strlen(place) + 1;
    case 6:
        keep(fd, data, _IOC_SIZE(request));
        return is(fd, "refuse") ? (errno = EPIPE, -1) : (int)_IOC_SIZE(request);
    }
    return errno = ENOTTY, -1;
}

ssize_t write(int fd, const void *data, size_t size)
{
    ssize_t (*real)(int, const void *, size_t) = (ssize_t (*)(int, const void *, size_t))dlsym(RTLD_NEXT, "write");
    if (!file(fd, ""))
        return real(fd, data, size);
    if (is(fd, "gone"))
        return errno = ENODEV, -1;
    keep(fd, data, size);
    asked[fd] = !is(fd, "mute");
    return (ssize_t)size;
}

int poll(struct pollfd *p, nfds_t count, int ms)
{
    int (*real)(struct pollfd *, nfds_t, int) = (int (*)(struct pollfd *, nfds_t, int))dlsym(RTLD_NEXT, "poll");
    if (count != 1 || !file(p->fd, ""))
        return real(p, count, ms);
    if (!asked[p->fd])
        return usleep((useconds_t)ms * 1000), 0;
    p->revents = POLLIN;
    return 1;
}

ssize_t read(int fd, void *data, size_t size)
{
    ssize_t (*real)(int, void *, size_t) = (ssize_t (*)(int, void *, size_t))dlsym(RTLD_NEXT, "read");
    if (!file(fd, "") || !asked[fd])
        return real(fd, data, size);
    asked[fd] = 0;
    memset(data, 0, size);
    ((unsigned char *)data)[0] = 13; /* like the USB release 01.13 in this laptop */
    return (ssize_t)size;
}
