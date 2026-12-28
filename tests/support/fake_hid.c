/* Test only: loaded with LD_PRELOAD, it answers for any USB light. A "device" is a folder with
 *     node         what the driver opens
 *     identity     "vendor product place", as hidraw tells them
 *     descriptor   the bytes of the report descriptor
 *     serial       the text of its serial number, if it has one
 *     answers      what it says, a line each: "o STARTS REPLY": after an output report that starts so, REPLY can be read.
 *                  "f STARTS REPLY": after such a feature report the next question gets REPLY. "a STARTS REPLY": to such a
 *                  question. "r STARTS REPLY": after such a feature report REPLY can be read, and here all lines that fit count.
 *                  All in hex with the report number in front; "-" is nothing. The first line that fits counts.
 *     sent         every report the driver sent: way (o, f or a), 8 bytes monotonic ns, 8 bytes size, the report
 *     gone, mute   if there: every call fails; nothing is answered. "after N gone" in the file `then` does it after N reports.
 *     awake        if there: the file `later` has the answers, no longer `answers`. "after N awake" in `then` does it from report N on.
 *     board        what /sys/class/dmi/id/board_name says to the thread that opened this node last. Without it that file is missing for it
 *     usb          if there, the node stands for the file of a whole USB device: these are its descriptors, "busy" makes a claim fail, and hidraw's calls do
 *                  too. A feature report that comes as a control transfer is noted like one through hidraw, with its number in front
 *     noise        "COUNT HEX": after each output report so many foreign ones can be read before the answer; -1: without end
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/usbdevice_fs.h>
#include <poll.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

enum { FILES = 1024, MOST = 8192, WAITING = 32 };
static struct { unsigned char data[WAITING][MOST]; size_t size[WAITING]; int count; unsigned char next[MOST], noise[MOST]; size_t next_size, noise_size; int noises; } *said[FILES];
#include <stdlib.h>

static const char *file(int fd, const char *name)
{
    static _Thread_local char path[4200];
    char link[64];
    snprintf(link, sizeof link, "/proc/self/fd/%d", fd);
    ssize_t n = fd >= 0 && fd < FILES ? readlink(link, path, 4096) : -1;
    if (n < 5 || memcmp(path + n - 5, "/node", 5))
        return NULL;
    strcpy(path + n - 4, name);
    return path;
}
static int is(int fd, const char *state) { return !access(file(fd, state), F_OK); }

static size_t bytes(const char *hex, unsigned char *out)
{
    size_t size = 0;
    unsigned value;
    while (size < MOST && sscanf(hex + size * 2, "%2x", &value) == 1)
        out[size++] = (unsigned char)value;
    return size;
}

static size_t content(int fd, const char *name, void *out, size_t size)
{
    FILE *f = fopen(file(fd, name), "rb");
    size_t got = f ? fread(out, 1, size, f) : 0;
    if (f)
        fclose(f);
    return got;
}

/* The reply to a report, or 0. nth: 0 for the first line that fits */
static size_t reply(int fd, char way, const unsigned char *report, size_t size, unsigned char *out, int nth)
{
    static _Thread_local char line[4 * MOST + 16], starts[2 * MOST + 2], text[2 * MOST + 2];
    static _Thread_local unsigned char begin[MOST];
    char kind;
    size_t found = 0;
    FILE *f = is(fd, "mute") ? NULL : fopen(file(fd, is(fd, "awake") ? "later" : "answers"), "r");
    while (f && !found && fgets(line, sizeof line, f))
        if (sscanf(line, "%c %16384s %16384s", &kind, starts, text) == 3 && kind == way) {
            size_t length = *starts == '-' ? 0 : bytes(starts, begin);
            if (length <= size && !memcmp(begin, report, length) && !nth--)
                found = *text == '-' ? 0 : bytes(text, out);
        }
    if (f)
        fclose(f);
    return found;
}

static void keep(int fd, char way, const void *report, size_t size)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    int64_t head[2] = {t.tv_sec * 1000000000ll + t.tv_nsec, (int64_t)size};
    FILE *f = fopen(file(fd, "sent"), "ab");
    fputc(way, f);
    fwrite(head, 1, sizeof head, f);
    fwrite(report, 1, size, f);
    fclose(f);
    int left;
    char state[16];
    if (!(f = fopen(file(fd, "then"), "r")))
        return;
    int read = fscanf(f, "after %d %15s", &left, state);
    fclose(f);
    if (read == 2 && --left >= 0) {
        f = fopen(file(fd, "then"), "w");
        fprintf(f, "after %d %s\n", left, state);
        fclose(f);
        if (!left)
            fclose(fopen(file(fd, state), "w"));
    }
}

int open(const char *path, int flags, ...)
{
    static _Thread_local char board[4200];
    int (*real)(const char *, int, ...) = (int (*)(const char *, int, ...))dlsym(RTLD_NEXT, "open");
    size_t n = strlen(path);
    va_list list;
    va_start(list, flags);
    int mode = flags & (O_CREAT | __O_TMPFILE) ? va_arg(list, int) : 0;
    va_end(list);
    if (n > 5 && n < 4096 && !strcmp(path + n - 5, "/node"))
        strcpy(stpncpy(board, path, n - 4), "board");
    if (*board && !strcmp(path, "/sys/class/dmi/id/board_name"))
        path = board;
    return real(path, flags, mode);
}

/* The calls to usbfs that native/hid_keys.h makes. Any other one, above all one that takes a driver away, fails and is noted. */
static int usbfs(int fd, unsigned long request, void *argument)
{
    struct usbdevfs_ctrltransfer *t = argument;
    unsigned char report[1 + 4096];
    if (request == USBDEVFS_DROP_PRIVILEGES)
        return 0;
    if (request == USBDEVFS_CLAIMINTERFACE) {
        errno = EBUSY;
        return is(fd, "busy") ? -1 : 0;
    }
    if (request == USBDEVFS_CONTROL && t->bRequestType == 0x81 && t->bRequest == 6 && t->wValue == 0x2200)
        return (int)content(fd, "descriptor", t->data, t->wLength);
    if (request == USBDEVFS_CONTROL && t->bRequestType == 0x21 && t->bRequest == 9 && t->wValue >> 8 == 3 && t->wLength <= 4096) {
        *report = (unsigned char)t->wValue;
        memcpy(report + !*report, t->data, t->wLength);
        keep(fd, 'f', report, t->wLength + !*report);
        return t->wLength;
    }
    keep(fd, 'x', &request, sizeof request);
    errno = EPERM;
    return -1;
}

int ioctl(int fd, unsigned long request, ...)
{
    va_list list;
    va_start(list, request);
    void *argument = va_arg(list, void *);
    va_end(list);
    if (!file(fd, "")) {
        int (*real)(int, unsigned long, ...) = (int (*)(int, unsigned long, ...))dlsym(RTLD_NEXT, "ioctl");
        return real(fd, request, argument);
    }
    if (is(fd, "gone")) {
        errno = ENODEV;
        return -1;
    }
    if (is(fd, "usb"))
        return usbfs(fd, request, argument);
    unsigned vendor = 0, product = 0;
    char place[200] = "";
    size_t size = _IOC_SIZE(request);
    FILE *f = fopen(file(fd, "identity"), "r");
    int known = f && fscanf(f, "%x %x %199s", &vendor, &product, place) == 3;
    if (f)
        fclose(f);
    if (_IOC_TYPE(request) != 'H' || !known) {
        errno = EINVAL;
        return -1;
    }
    unsigned char described[HID_MAX_DESCRIPTOR_SIZE];
    f = fopen(file(fd, "descriptor"), "rb");
    size_t length = f ? fread(described, 1, sizeof described, f) : 0;
    if (f)
        fclose(f);
    if (!said[fd])
        said[fd] = calloc(1, sizeof **said);
    switch (_IOC_NR(request)) {
    case 1: *(int *)argument = (int)length; return 0;
    case 2:
        memcpy(((struct hidraw_report_descriptor *)argument)->value, described, length);
        return 0;
    case 3: /* the first question after open(): what another device on this number had left to say is gone */
        said[fd]->count = 0;
        said[fd]->next_size = 0;
        said[fd]->noises = 0;
        *(struct hidraw_devinfo *)argument = (struct hidraw_devinfo){3, (short)vendor, (short)product};
        return 0;
    case 5: strncpy(argument, place, size); return (int)strlen(place) + 1;
    case 8:
        memset(argument, 0, size);
        if ((f = fopen(file(fd, "serial"), "r"))) {
            size_t got = fread(argument, 1, size - 1, f);
            fclose(f);
            return (int)got + 1;
        }
        return 1;
    case 6:
        keep(fd, 'f', argument, size);
        said[fd]->next_size = reply(fd, 'f', argument, size, said[fd]->next, 0);
        for (size_t got, i = 0; said[fd]->count < WAITING && (got = reply(fd, 'r', argument, size, said[fd]->data[said[fd]->count], (int)i)); i++)
            said[fd]->size[said[fd]->count++] = got;
        return (int)size;
    case 7: {
        static _Thread_local unsigned char out[MOST];
        keep(fd, 'a', argument, size);
        size_t got = said[fd]->next_size;
        if (got)
            memcpy(out, said[fd]->next, got);
        else
            got = reply(fd, 'a', argument, size, out, 0);
        said[fd]->next_size = 0;
        if (!got) {
            errno = ETIMEDOUT;
            return -1;
        }
        memcpy(argument, out, got < size ? got : size);
        return (int)(got < size ? got : size);
    }
    }
    errno = EINVAL;
    return -1;
}

ssize_t write(int fd, const void *data, size_t size)
{
    if (!file(fd, "")) {
        ssize_t (*real)(int, const void *, size_t) = (ssize_t (*)(int, const void *, size_t))dlsym(RTLD_NEXT, "write");
        return real(fd, data, size);
    }
    if (is(fd, "gone")) {
        errno = ENODEV;
        return -1;
    }
    if (!said[fd])
        said[fd] = calloc(1, sizeof **said);
    keep(fd, 'o', data, size);
    static _Thread_local char foreign[2 * MOST + 2];
    FILE *f = fopen(file(fd, "noise"), "r");
    if (f && fscanf(f, "%d %16384s", &said[fd]->noises, foreign) == 2)
        said[fd]->noise_size = bytes(foreign, said[fd]->noise);
    if (f)
        fclose(f);
    if (said[fd]->count < WAITING) {
        size_t got = reply(fd, 'o', data, size, said[fd]->data[said[fd]->count], 0);
        if (got)
            said[fd]->size[said[fd]->count++] = got;
    }
    return (ssize_t)size;
}

ssize_t read(int fd, void *data, size_t size)
{
    if (!file(fd, "")) {
        ssize_t (*real)(int, void *, size_t) = (ssize_t (*)(int, void *, size_t))dlsym(RTLD_NEXT, "read");
        return real(fd, data, size);
    }
    if (is(fd, "usb"))
        return (ssize_t)content(fd, "usb", data, size);
    if (!is(fd, "gone") && said[fd] && said[fd]->noises) {
        said[fd]->noises -= said[fd]->noises > 0;
        size = said[fd]->noise_size < size ? said[fd]->noise_size : size;
        memcpy(data, said[fd]->noise, size);
        return (ssize_t)size;
    }
    if (is(fd, "gone") || !said[fd] || !said[fd]->count) {
        errno = is(fd, "gone") ? ENODEV : EAGAIN;
        return -1;
    }
    size_t got = said[fd]->size[0] < size ? said[fd]->size[0] : size;
    memcpy(data, said[fd]->data[0], got);
    said[fd]->count--;
    memmove(said[fd]->data, said[fd]->data + 1, sizeof said[fd]->data[0] * (WAITING - 1));
    memmove(said[fd]->size, said[fd]->size + 1, sizeof said[fd]->size[0] * (WAITING - 1));
    return (ssize_t)got;
}
ssize_t __read_chk(int fd, void *data, size_t size, size_t room) { (void)room; return read(fd, data, size); }

int poll(struct pollfd *fds, nfds_t count, int timeout)
{
    if (count != 1 || !file(fds->fd, "")) {
        int (*real)(struct pollfd *, nfds_t, int) = (int (*)(struct pollfd *, nfds_t, int))dlsym(RTLD_NEXT, "poll");
        return real(fds, count, timeout);
    }
    if (is(fds->fd, "gone")) {
        fds->revents = POLLERR | POLLHUP;
        return 1;
    }
    if (said[fds->fd] && (said[fds->fd]->count || said[fds->fd]->noises)) {
        fds->revents = POLLIN;
        return 1;
    }
    usleep((unsigned)timeout * 1000);
    fds->revents = 0;
    return 0;
}
int __poll_chk(struct pollfd *fds, nfds_t count, int timeout, size_t room) { (void)room; return poll(fds, count, timeout); }
