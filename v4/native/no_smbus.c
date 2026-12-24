/*
 * no_smbus: loaded into OpenRGB with LD_PRELOAD when this app starts it, unless the user allowed the search of the
 * memory and the motherboard. The chips there hang on the SMBus, /dev/i2c-*, or on I/O ports, /dev/port. OpenRGB finds
 * them by trying addresses. Here they look as they do to a user without permission, which OpenRGB is made for.
 */
#define _GNU_SOURCE
#undef _FORTIFY_SOURCE /* its inline open() would stand in the way of the ones below */
#include <errno.h>
#include <fcntl.h>
#include <stdarg.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

static int checked_open(int folder, const char *path, int flags, int mode)
{
    if (path && (!strncmp(path, "/dev/i2c", 8) || !strcmp(path, "/dev/port"))) {
        errno = EACCES;
        return -1;
    }
    return (int)syscall(SYS_openat, folder, path, flags, mode);
}

#define OPEN(name, folder, ...) int name(__VA_ARGS__, ...) { \
        va_list rest; \
        va_start(rest, flags); \
        int mode = flags & (O_CREAT | O_TMPFILE) ? va_arg(rest, int) : 0; \
        va_end(rest); \
        return checked_open(folder, path, flags, mode); \
    }
OPEN(open, AT_FDCWD, const char *path, int flags)
OPEN(open64, AT_FDCWD, const char *path, int flags)
OPEN(openat, folder, int folder, const char *path, int flags)
OPEN(openat64, folder, int folder, const char *path, int flags)
/* What programs built with _FORTIFY_SOURCE call instead. */
int __open_2(const char *path, int flags);
int __open_2(const char *path, int flags) { return checked_open(AT_FDCWD, path, flags, 0); }
int __open64_2(const char *path, int flags);
int __open64_2(const char *path, int flags) { return checked_open(AT_FDCWD, path, flags, 0); }
int __openat_2(int folder, const char *path, int flags);
int __openat_2(int folder, const char *path, int flags) { return checked_open(folder, path, flags, 0); }
int __openat64_2(int folder, const char *path, int flags);
int __openat64_2(int folder, const char *path, int flags) { return checked_open(folder, path, flags, 0); }
