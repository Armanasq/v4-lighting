/* hid_windows: what hid_light.h needs of Linux, on Windows. A "hidraw node" here is one USB HID interface, named by the instance id of
 * its device, and made of the collections that Windows splits it into: each report goes to the collection that has its number. What a
 * driver reads and writes is as with hidraw. The implementation is hid_windows.c; a driver gets this instead of Linux's headers.
 *
 * Where Windows differs:
 *  - It gives no report descriptor. One is written from what it kept of it: the usage of each collection, its report numbers and their
 *    sizes, and the usage pages in it. A driver that asks for the exact bytes or size of a descriptor can't work here.
 *  - A report goes out in exactly the length that the device declares. A shorter one is filled up with zeros, as hidapi does; a longer
 *    one, or one whose size Windows does not tell, is refused.
 *  - Windows lets no program read or write a mouse or keyboard collection. Feature reports of a mouse collection still pass.
 */
#ifndef HID_WINDOWS_H
#define HID_WINDOWS_H
#define tell hw_crt_tell /* the C library has a tell() of its own, and drivers have that name too */
#include <direct.h>
#include <errno.h>
#include <fcntl.h>
#include <io.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>
#undef tell

/* As Python on Windows numbers them, which is what the app compares with */
#undef EPROTO
#undef ENODATA
#undef ETIMEDOUT
#undef EOPNOTSUPP
#undef EPROTONOSUPPORT
#undef ESHUTDOWN
#define EPROTO 134
#define ENODATA 120
#define ETIMEDOUT 10060
#define EOPNOTSUPP 10045
#define EPROTONOSUPPORT 10043
#define ESHUTDOWN 10058
#define EREMOTEIO 121 /* Linux's, which a driver gives for an error that the device tells */

#ifndef O_CLOEXEC
#define O_CLOEXEC 0
#endif
#ifndef O_NOFOLLOW
#define O_NOFOLLOW 0
#endif

enum { HID_MAX_DESCRIPTOR_SIZE = 4096, BUS_USB = 3 };
struct hidraw_devinfo { uint32_t bustype; int16_t vendor, product; };
struct hidraw_report_descriptor { uint32_t size; uint8_t value[HID_MAX_DESCRIPTOR_SIZE]; };
#define HIDIOCGRAWINFO 1u
#define HIDIOCGRDESCSIZE 2u
#define HIDIOCGRDESC 3u
#define HIDIOCGRAWPHYS(length) (0x100000u | (uint32_t)(length))
#define HIDIOCGRAWUNIQ(length) (0x200000u | (uint32_t)(length))
#define HIDIOCSFEATURE(length) (0x300000u | (uint32_t)(length))
#define HIDIOCGFEATURE(length) (0x400000u | (uint32_t)(length))

enum { POLLIN = 1, POLLERR = 8, POLLHUP = 16 };
struct pollfd { int fd; short events, revents; };
enum { LOCK_EX = 2, LOCK_NB = 4 };
typedef struct { void *slim; } pthread_mutex_t; /* a SRWLOCK */
#define PTHREAD_MUTEX_INITIALIZER {0}

#define HL_EXPORT __declspec(dllexport)

int hw_open(const char *path, int flags, ...);
int hw_close(int fd);
int hw_read(int fd, void *data, size_t size);
int hw_write(int fd, const void *data, size_t size);
int hw_ioctl(int fd, uint32_t request, void *argument);
int hw_poll(struct pollfd *fds, unsigned count, int ms);
int hw_flock(int fd, int how);
int hw_clock(struct timespec *now);
int hw_sleep(const struct timespec *time);
int hw_mkdir(const char *path);
int hw_unlink(const char *path);
const char *hw_memory(void); /* the folder for hl_recall(), or NULL */
void hw_lock(pthread_mutex_t *lock);
void hw_unlock(pthread_mutex_t *lock);

#ifndef HID_WINDOWS_C
#define open(...) hw_open(__VA_ARGS__)
#define close(fd) hw_close(fd)
#define read(fd, data, size) hw_read(fd, data, size)
#define write(fd, data, size) hw_write(fd, data, size)
#define ioctl(fd, request, argument) hw_ioctl(fd, request, (void *)(argument)) /* a report to send is const */
#define poll(fds, count, ms) hw_poll(fds, count, ms)
#define flock(fd, how) hw_flock(fd, how)
#define mkdir(path, mode) hw_mkdir(path)
#define unlink(path) hw_unlink(path)
#define CLOCK_MONOTONIC 1
#define clock_gettime(clock, now) hw_clock(now)
#define nanosleep(time, left) hw_sleep(time)
#define pthread_mutex_init(lock, attributes) ((lock)->slim = 0)
#define pthread_mutex_lock(lock) hw_lock(lock)
#define pthread_mutex_unlock(lock) hw_unlock(lock)

static inline void explicit_bzero(void *data, size_t size)
{
    for (volatile char *byte = data; size; size--)
        *byte++ = 0;
}

static inline void *memmem(const void *all, size_t size, const void *part, size_t length)
{
    for (size_t at = 0; length && at + length <= size; at++)
        if (!memcmp((const char *)all + at, part, length))
            return (char *)all + at;
    return NULL;
}
#endif
#endif
