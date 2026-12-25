/* Test only: a simulated MSI M99 Pro, 04d9:a31c. Include it before the program under test; every system call that
 * could reach a device then ends here. The mouse unscrambles with its own code, written from another description
 * (JConradoN/pcyes-argus-mouse-linux: swap pairs, key, turn 64 bits) than the driver's, and stops the test at the first
 * command that is not on its short list. Time is simulated. Other files are real, so that a program can keep its own.
 * With FAKE_MOUSE set to a file, the mouse lives there between several programs. FAKE_NOW is then added to the clock. */
#include <errno.h>
#include <fcntl.h>
#include <linux/usbdevice_fs.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <time.h>
#include <unistd.h>

static struct {
    uint8_t color[3], effect[3];  /* what it holds */
    uint8_t answer[8];            /* what the next GET returns, still scrambled */
    int writes[2], questions, transfers; /* writes: 0C, 0D */
    int open, claimed, dropped, slept_us;
    int other_mouse, other_reports, other_version, deaf; /* deaf: agrees to writes, but keeps its old values */
    int fail_from, fail_to, applied;  /* these transfers fail; whether the mouse got them all the same */
    int gone_from;                    /* from this transfer on it is unplugged */
    int signal_at, waits;             /* this wait ends with Ctrl+C */
    uint8_t seen[3][2];               /* first bytes of color and effect at each wait */
    int64_t now;                      /* the clock; 0 is the real one */
    int full;                         /* nothing can be saved: 1 pwrite fails, 2 fsync fails */
} mouse;

__attribute__((constructor)) static void mouse_load(void)
{
    FILE *file = getenv("FAKE_MOUSE") ? fopen(getenv("FAKE_MOUSE"), "rb") : NULL;
    if (file && fread(&mouse, sizeof mouse, 1, file) != 1)
        exit(8);
    if (file)
        fclose(file);
}
__attribute__((destructor)) static void mouse_store(void)
{
    FILE *file = getenv("FAKE_MOUSE") ? fopen(getenv("FAKE_MOUSE"), "r+b") : NULL; /* not "wb": a reader would find it empty */
    if (file) {
        fwrite(&mouse, sizeof mouse, 1, file);
        fclose(file);
    }
}

#define MOUSE_FAIL(...) do { printf("FAIL  the mouse got: " __VA_ARGS__); puts(""); fflush(stdout); _exit(9); } while (0)
static const uint8_t MOUSE_ADD[8] = {0x25, 0xf6, 0xe4, 0x76, 0x47, 0x54, 0xe6, 0x76};

/* The other way to write the scrambling, as one 64-bit number. */
static void mouse_encrypt(const uint8_t *b, const char *key, uint8_t *wire)
{
    const uint8_t n[8] = {b[5], b[4], b[7], b[6], b[1], b[0], b[3], b[2]};
    uint64_t v = 0;
    for (int i = 0; i < 8; i++)
        v = v << 8 | (uint8_t)(i % 7 ? n[i] ^ key[i - 1] : n[i]);
    v = v << 3 | v >> 61;
    for (int i = 0; i < 8; i++)
        wire[i] = (uint8_t)((v >> (56 - 8 * i)) + MOUSE_ADD[i]);
}

static void mouse_decrypt(const uint8_t *wire, const char *key, uint8_t *b)
{
    uint64_t v = 0;
    for (int i = 0; i < 8; i++)
        v = v << 8 | (uint8_t)(wire[i] - MOUSE_ADD[i]);
    v = v >> 3 | v << 61;
    uint8_t n[8];
    for (int i = 0; i < 8; i++)
        n[i] = (uint8_t)((uint8_t)(v >> (56 - 8 * i)) ^ (i % 7 ? key[i - 1] : 0));
    const uint8_t plain[8] = {n[5], n[4], n[7], n[6], n[1], n[0], n[3], n[2]};
    memcpy(b, plain, 8);
}

/* The commands that may reach it, with plain numbers. */
static int mouse_knows(const uint8_t *p)
{
    int sum = 0;
    for (int i = 0; i < 8; i++)
        sum += p[i];
    if (sum % 256 != 255 || p[4] || p[5] || p[6])
        return 0;
    if (p[0] == 0x80 || p[0] == 0x8c || p[0] == 0x8d)
        return p[1] == 0 && p[2] == 0 && p[3] == 0;
    return p[0] == 0x0c || (p[0] == 0x0d && p[1] <= 11);
}

static int fake_open(const char *path, int flags, ...)
{
    if (strncmp(path, "/dev/", 5)) {
        va_list rest;
        va_start(rest, flags);
        int mode = flags & O_CREAT ? va_arg(rest, int) : 0;
        va_end(rest);
        return open(path, flags, mode);
    }
    if (strncmp(path, "/dev/bus/usb/", 13) || !(flags & O_NOFOLLOW) || !(flags & O_CLOEXEC) || mouse.open)
        MOUSE_FAIL("open %s with %x", path, flags);
    if (mouse.gone_from == 0)
        return errno = ENOENT, -1;
    mouse.open = 1;
    return 77;
}
static int fake_close(int fd)
{
    if (fd != 77)
        return close(fd);
    if (!mouse.open)
        MOUSE_FAIL("close %d", fd);
    mouse.open = mouse.claimed = mouse.dropped = 0;
    return 0;
}
static int fake_fstat(int fd, struct stat *s)
{
    if (fd != 77)
        return fstat(fd, s);
    memset(s, 0, sizeof *s);
    s->st_mode = S_IFCHR, s->st_rdev = makedev(189, 9);
    return 0;
}
static ssize_t fake_read(int fd, void *data, size_t size)
{
    static const char USB[] = "\x12\x01\x00\x02\x00\x00\x00\x08\xd9\x04\x1c\xa3\x06\x03\x01\x02\x00\x01" /* from the owner's /sys */
        "\x09\x02\x54\x00\x03\x01\x00\xa0\x32\x09\x04\x00\x00\x01\x03\x01\x02\x00\x09\x21\x10\x01\x00\x01\x22\x47\x00\x07\x05\x81\x03"
        "\x10\x00\x01\x09\x04\x01\x00\x01\x03\x00\x00\x00\x09\x21\x10\x01\x00\x01\x22\x75\x00\x07\x05\x82\x03\x20\x00\x02\x09\x04\x02"
        "\x00\x01\x03\x00\x00\x00\x09\x21\x10\x01\x00\x01\x22\x1c\x00\x07\x05\x03\x03\x40\x00\x04";
    if (fd != 77)
        return read(fd, data, size);
    if (size < sizeof USB - 1)
        MOUSE_FAIL("read of %zu", size);
    memcpy(data, USB, sizeof USB - 1);
    if (mouse.other_mouse)
        ((uint8_t *)data)[10] = 0x9f, ((uint8_t *)data)[11] = 0xa0;
    return sizeof USB - 1;
}

static int mouse_control(struct usbdevfs_ctrltransfer *t)
{
    static const char REPORT[] = "\x06\x00\xff\x0a\x00\xff\xa1\x01\x15\x00\x26\xff\x00\x75\x08\x95\x20\x09\x21\x91\x02\x09\x22\x95\x08\xb1\x02\xc0";
    const int number = ++mouse.transfers;
    int fails = number >= mouse.fail_from && number < mouse.fail_to;
    if (!mouse.claimed || !mouse.dropped || t->wIndex != 2 || !t->timeout || t->timeout > 5000)
        MOUSE_FAIL("a request with interface %d claimed %d, rights dropped %d", t->wIndex, mouse.claimed, mouse.dropped);
    if (mouse.gone_from >= 0 && number >= mouse.gone_from)
        return errno = ENODEV, -1;
    if (fails && !mouse.applied)
        return errno = EPIPE, -1;
    if (t->bRequestType == 0x81 && t->bRequest == 6 && t->wValue == 0x2200 && t->wLength == 28) {
        memcpy(t->data, REPORT, 28);
        ((uint8_t *)t->data)[24] ^= (uint8_t)mouse.other_reports;
    } else if (t->bRequestType == 0xa1 && t->bRequest == 1 && t->wValue == 0x0300 && t->wLength == 8) {
        if (mouse.slept_us < 20000)
            MOUSE_FAIL("an early question for the answer");
        memcpy(t->data, mouse.answer, 8);
    } else if (t->bRequestType == 0x21 && t->bRequest == 9 && t->wValue == 0x0300 && t->wLength == 8) {
        uint8_t p[8], a[8] = {0};
        mouse_decrypt(t->data, "FB1464", p);
        if (!mouse_knows(p))
            MOUSE_FAIL("%02x %02x %02x %02x %02x %02x %02x %02x", p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7]);
        if (mouse.transfers > 4 && mouse.slept_us < 20000)
            MOUSE_FAIL("a command %d us after the last", mouse.slept_us);
        if (p[0] < 0x80) {
            mouse.writes[p[0] == 0x0d]++;
            if (!mouse.deaf)
                memcpy(p[0] == 0x0c ? mouse.color : mouse.effect, p + 1, 3);
        } else {
            mouse.questions++;
            a[0] = p[0];
            memcpy(a + 1, p[0] == 0x80 ? (const uint8_t[]){3, 6, 0} : p[0] == 0x8c ? mouse.color : mouse.effect, 3);
            a[2] ^= (uint8_t)(p[0] == 0x80 ? mouse.other_version : 0);
        }
        mouse_encrypt(a, "FB1464", mouse.answer);
        mouse.slept_us = 0;
    } else
        MOUSE_FAIL("request %02x %02x %04x of %d bytes", t->bRequestType, t->bRequest, t->wValue, t->wLength);
    return fails ? (errno = ETIMEDOUT, -1) : t->wLength;
}

static int fake_ioctl(int fd, unsigned long request, void *data)
{
    if (fd != 77 || !mouse.open)
        MOUSE_FAIL("ioctl on %d", fd);
    if (request == USBDEVFS_DROP_PRIVILEGES && *(uint32_t *)data == 4 && !mouse.claimed)
        return mouse.dropped = 1, 0;
    if (request == USBDEVFS_CLAIMINTERFACE && *(unsigned *)data == 2 && mouse.dropped)
        return mouse.claimed = 1, 0;
    if (request != USBDEVFS_CONTROL)
        MOUSE_FAIL("ioctl %lx", request);
    return mouse_control(data);
}
__attribute__((unused)) static ssize_t fake_pwrite(int fd, const void *data, size_t size, off_t at)
{
    return mouse.full == 1 ? (errno = ENOSPC, -1) : pwrite(fd, data, size, at);
}
__attribute__((unused)) static int fake_fsync(int fd) { return mouse.full == 2 ? (errno = EIO, -1) : fsync(fd); }
__attribute__((unused)) static time_t fake_time(void) { return mouse.now ? mouse.now : time(NULL) + (getenv("FAKE_NOW") ? atol(getenv("FAKE_NOW")) : 0); }
/* Seconds since the computer was started, asleep or not. They go with the clock, but for what a check puts between them. Beside `mouse`, whose
 * form other checks know. */
static int64_t mouse_lag = 1700000000;
__attribute__((unused)) static int fake_clock(struct timespec *at) { return *at = (struct timespec){.tv_sec = fake_time() - mouse_lag}, 0; }
static int fake_usleep(unsigned us) { mouse.slept_us += (int)us; return 0; }
__attribute__((unused)) static int fake_sigtimedwait(const sigset_t *signals, siginfo_t *info, const struct timespec *time)
{
    (void)info;
    if (!sigismember(signals, SIGINT) || !sigismember(signals, SIGTERM) || !sigismember(signals, SIGHUP))
        MOUSE_FAIL("a wait that Ctrl+C would cut short");
    if (mouse.waits < 3)
        mouse.seen[mouse.waits][0] = mouse.color[1], mouse.seen[mouse.waits][1] = mouse.effect[0];
    if (time->tv_sec && time->tv_sec != 12)
        MOUSE_FAIL("a wait of %ld s", (long)time->tv_sec);
    return ++mouse.waits == mouse.signal_at ? SIGINT : (errno = EAGAIN, -1);
}

#define open(...) fake_open(__VA_ARGS__)
#define close(fd) fake_close(fd)
#define fstat(fd, s) fake_fstat(fd, s)
#define read(fd, data, size) fake_read(fd, data, size)
#define ioctl(fd, request, data) fake_ioctl(fd, request, (void *)(data))
#define usleep(us) fake_usleep(us)
#define sigtimedwait(signals, info, time) fake_sigtimedwait(signals, info, time)
#define pwrite(fd, data, size, at) fake_pwrite(fd, data, size, at)
#define fsync(fd) fake_fsync(fd)
#define time(where) fake_time()
#define clock_gettime(which, at) fake_clock(at)
