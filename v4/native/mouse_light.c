/* mouse-light: the only way from the app to the lighting of an MSI M99 Pro (04d9:a31c). A small program that runs as root:
 *
 *     mouse-light read                   what the mouse shows now, and how many changes are left
 *     mouse-light set RRGGBB EEPPPP      take this color and this effect with its two values
 *
 * It finds the mouse by itself, takes nothing else from its caller, and writes only what the mouse does not have already.
 * Every write may go to memory that wears out, so there is a hard limit: at most 6 in any minute, 50 in any day and 1000 in
 * any 365 days, counted in a file that only root can change. The flash of the chip that the mouse probably has stands 10,000 (docs/MSI_M99_CAPTURE.md),
 * so that is ten years of the most. The time for that is a clock of the file's own (set_clock below), as the date of the computer can be
 * wrong or be set. A write is counted before it is sent. If it can't be counted, it isn't sent. The file also keeps the lighting that the mouse had before this program, to give back even after a crash.
 *
 * Prints one line of JSON. Exit codes: 0 done; 1 failed; 2 wrong use; 3 the limit, nothing was changed; 4 no such mouse.
 * v4/system/setup-root.sh installs it. The safety rules for the mouse itself are in holtek_mouse.h. */
#include <dirent.h>
#include <inttypes.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/file.h>
#include <time.h>

#include "holtek_mouse.h"

#ifndef DEVICES /* the check has its own */
#define DEVICES "/sys/bus/usb/devices"
#endif
#ifndef LEDGER
#define LEDGER "/var/lib/v4-lighting/mouse"
#endif
#ifndef BOOT_ID
#define BOOT_ID "/proc/sys/kernel/random/boot_id"
#endif
enum { PER_MINUTE = 6, PER_DAY = 50, PER_YEAR = 1000, MINUTE = 60, DAY = 86400, YEAR = 365 * DAY, MOST_OFF = 30 * DAY };

static struct ledger {
    char magic[8];
    uint8_t state, first[6], last[6], spare[3]; /* color and effect: before our first change, and as we left them */
    int64_t writes[PER_YEAR];                   /* when, by the clock of this file; 0 = never. The first version had 50 */
    char boot[40];                              /* which start of the computer it was at the last save, */
    int64_t up, now, date, seen;                /* the seconds since then, this file's clock, the latest date ever, and this clock at that date */
} ledger;
enum { NEW, HALF, SURE }; /* state: never written; a change was begun; the mouse was seen to hold `last` */
static int ledger_file = -1;
static const char MAGIC[8] = "V4mouse2", FIRST[8] = "V4mouse1";
enum { FIRST_SIZE = offsetof(struct ledger, writes) + 50 * sizeof(int64_t) };

/* Seconds since the computer was started, asleep or not. Nobody can set them. */
static int64_t since_start(void)
{
    struct timespec up = {0};
    clock_gettime(CLOCK_BOOTTIME, &up);
    return up.tv_sec;
}

static int64_t time_now(void)
{
    return ledger.now + since_start() - ledger.up;
}

static int least(int a, int b)
{
    return a < b ? a : b;
}

static int left_at(int64_t now)
{
    int minute = 0, day = 0, year = 0;
    for (int i = 0; i < PER_YEAR; i++) {
        minute += ledger.writes[i] > now - MINUTE;
        day += ledger.writes[i] > now - DAY;
        year += ledger.writes[i] > now - YEAR;
    }
    return least(least(PER_MINUTE - minute, PER_DAY - day), PER_YEAR - year);
}

/* Seconds until `needed` writes are possible. */
static int64_t wait_for(int needed, int64_t now)
{
    static const int SPANS[] = {MINUTE, DAY, YEAR};
    int64_t best = left_at(now) >= needed ? 0 : YEAR;
    for (int i = 0; i < 3 * PER_YEAR; i++) { /* only when a write leaves its minute, day or year can it get better */
        int64_t then = ledger.writes[i / 3] + SPANS[i % 3] - now;
        if (then > 0 && then < best && left_at(now + then) >= needed)
            best = then;
    }
    return best;
}

static int save(void)
{
    return pwrite(ledger_file, &ledger, sizeof ledger, 0) == sizeof ledger && !fsync(ledger_file);
}

static int spend(void)
{
    const int64_t now = time_now();
    int oldest = 0;
    if (left_at(now) < 1)
        return 0;
    for (int i = 1; i < PER_YEAR; i++)
        if (ledger.writes[i] < ledger.writes[oldest])
            oldest = i;
    ledger.writes[oldest] = now;
    return save();
}

/* The clock of the count only goes forward, and never faster than time does: with the seconds since the start while the computer runs. How
 * long it was off, only the date can say. It counts if it was right the last time too and is later than any before, and for 30 days at most.
 * So a date that is wrong at each start gives nothing, and one that is wrong once gives the changes of a day too many, once. */
static int set_clock(void)
{
    char boot[sizeof ledger.boot] = "";
    const int64_t date = time(NULL), up = since_start();
    const int fd = open(BOOT_ID, O_RDONLY | O_CLOEXEC), size = fd < 0 ? -1 : (int)read(fd, boot, sizeof boot - 1);
    if (fd >= 0)
        close(fd);
    if (size < 36)
        return -EIO;
    int64_t recent = 0; /* times after this one are taken as now */
    if (!ledger.boot[0]) { /* new, or of the first version, which went by the date */
        ledger.now = date > 2 * YEAR ? date : 2 * YEAR; /* 0 has to be long ago */
        for (int i = 0; i < PER_YEAR; i++)
            ledger.now = ledger.writes[i] > ledger.now ? ledger.writes[i] : ledger.now;
    } else if (strncmp(ledger.boot, boot, sizeof boot)) {
        const int64_t off = ledger.now == ledger.seen ? date - up - ledger.date : 0;
        ledger.now += up + (off < 0 ? 0 : off > MOST_OFF ? MOST_OFF : off);
    } else if (up >= ledger.up)
        ledger.now += up - ledger.up;
    else /* can't be */
        recent = DAY;
    for (int i = 0; i < PER_YEAR; i++)
        if (ledger.writes[i] > ledger.now - recent)
            ledger.writes[i] = ledger.now;
    if (date >= ledger.date)
        ledger.date = date, ledger.seen = ledger.now;
    const int later = recent || strncmp(ledger.boot, boot, sizeof boot) || up - ledger.up >= 10 * MINUTE;
    memcpy(ledger.boot, boot, sizeof boot);
    ledger.up = up;
    if (later) /* else the time that the computer ran would be lost with the next start. Not saved, it is lost: that is on the safe side */
        save();
    return 0;
}

/* Open and lock the count. A damaged one is an error and not a new start. */
static int open_ledger(void)
{
    struct stat file;
    ledger_file = open(LEDGER, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (ledger_file < 0 || flock(ledger_file, LOCK_EX) || fstat(ledger_file, &file))
        return -errno;
    if (!file.st_size) {
        memset(&ledger, 0, sizeof ledger);
        memcpy(ledger.magic, MAGIC, sizeof MAGIC);
        const int error = set_clock();
        return error ? error : save() ? 0 : -EIO;
    }
    /* A file of the first version is the beginning of one of today. It is made longer first and renamed last: broken off between, it is
     * still one of the first version, with all that it has counted. */
    memset(&ledger, 0, sizeof ledger);
    if (file.st_size == FIRST_SIZE && pread(ledger_file, &ledger, FIRST_SIZE, 0) == FIRST_SIZE && !memcmp(ledger.magic, FIRST, sizeof FIRST) &&
        (ftruncate(ledger_file, sizeof ledger) || fsync(ledger_file) || fstat(ledger_file, &file)))
        return -EIO;
    if (file.st_size != sizeof ledger || pread(ledger_file, &ledger, sizeof ledger, 0) != sizeof ledger)
        return -EUCLEAN;
    if (!memcmp(ledger.magic, FIRST, sizeof FIRST)) {
        memcpy(ledger.magic, MAGIC, sizeof MAGIC);
        if (!save())
            return -EIO;
    }
    if (memcmp(ledger.magic, MAGIC, sizeof MAGIC))
        return -EUCLEAN;
    return set_clock();
}

/* A number in a file of /sys, or -1. */
static int number(const char *device, const char *name, int base)
{
    char path[512], text[16] = "", *end;
    if (snprintf(path, sizeof path, DEVICES "/%s/%s", device, name) >= (int)sizeof path)
        return -1;
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    ssize_t size = fd < 0 ? -1 : read(fd, text, sizeof text - 1);
    if (fd >= 0)
        close(fd);
    long value = strtol(text, &end, base);
    return size > 0 && end > text && value >= 0 && value <= 0xFFFF ? (int)value : -1;
}

/* The one mouse of this kind. With two, nobody could say which is meant. */
static int find_mouse(char *path, size_t size)
{
    DIR *folder = opendir(DEVICES);
    int found = 0;
    for (struct dirent *entry; folder && (entry = readdir(folder));)
        if (number(entry->d_name, "idVendor", 16) == 0x04D9 && number(entry->d_name, "idProduct", 16) == 0xA31C) {
            int bus = number(entry->d_name, "busnum", 10), device = number(entry->d_name, "devnum", 10);
            if (bus > 0 && device > 0)
                found++, snprintf(path, size, "/dev/bus/usb/%03d/%03d", bus, device);
        }
    if (folder)
        closedir(folder);
    return found == 1 ? 0 : found ? -ENOTUNIQ : -ENODEV;
}

static int six_digits(const char *text, uint8_t *bytes)
{
    return strlen(text) == 6 && strspn(text, "0123456789abcdef") == 6 && sscanf(text, "%2hhx%2hhx%2hhx", bytes, bytes + 1, bytes + 2) == 3;
}

static int read_both(int fd, uint8_t *now)
{
    int error = ask(fd, GET_COLOR, now);
    return error ? error : ask(fd, GET_EFFECT, now + 3);
}

static int work(int fd, const uint8_t *wanted, int *result)
{
    uint8_t now[6];
    int error = read_both(fd, now), needed = 0;
    if (error)
        return error;
    if (wanted) {
        const int color = memcmp(now, wanted, 3) != 0, effect = memcmp(now + 3, wanted + 3, 3) != 0;
        needed = color + effect;
        if (needed > left_at(time_now()))
            *result = 3;
        else if (needed) {
            if (ledger.state == NEW || (ledger.state == SURE && memcmp(ledger.last, now, 6))) /* another program changed it */
                memcpy(ledger.first, now, 6);
            ledger.state = HALF; /* spend() saves it */
            if ((color && (error = send_command(fd, SET_COLOR, wanted))) ||
                (effect && (error = send_command(fd, SET_EFFECT, wanted + 3))) || (error = read_both(fd, now)))
                return error;
            if (memcmp(now, wanted, 6))
                return -EBADMSG;
            memcpy(ledger.last, now, 6), ledger.state = SURE;
            if (!save())
                return -EIO;
            needed = 0;
        }
    }
    const int64_t now_is = time_now();
    const uint8_t *f = ledger.first;
    printf("{\"color\": \"%02x%02x%02x\", \"effect\": \"%02x%02x%02x\", \"release\": \"%x.%02x\", \"left\": %d, \"wait\": %" PRId64, now[0],
           now[1], now[2], now[3], now[4], now[5], KNOWN[13], KNOWN[12], left_at(now_is), wait_for(needed ? needed : 1, now_is));
    if (ledger.state == HALF || (ledger.state == SURE && !memcmp(ledger.last, now, 6))) /* what it shows is ours */
        printf(", \"first\": \"%02x%02x%02x %02x%02x%02x\"", f[0], f[1], f[2], f[3], f[4], f[5]);
    puts("}");
    return 0;
}

int main(int count, char **arguments)
{
    char path[64] = "";
    uint8_t wanted[6];
    const int set = count == 4 && !strcmp(arguments[1], "set");
    int result = 0, error;
    if (set ? !six_digits(arguments[2], wanted) || !six_digits(arguments[3], wanted + 3) || !effect_allowed(wanted[3], wanted[4], wanted[5])
            : count != 2 || strcmp(arguments[1], "read")) {
        fputs("use: mouse-light read, or mouse-light set RRGGBB EEPPPP\n", stderr);
        return 2;
    }
    if ((error = find_mouse(path, sizeof path)))
        result = 4;
    else if (!(error = open_ledger())) {
        int fd = open_mouse(path);
        error = fd < 0 ? fd : work(fd, set ? wanted : NULL, &result);
        if (fd >= 0)
            close(fd);
        result = error == -ENODEV ? 4 : result;
    }
    if (ledger_file >= 0)
        close(ledger_file);
    ledger_file = -1;
    if (error)
        fprintf(stderr, "mouse-light: %s\n", strerror(-error));
    return error && !result ? 1 : result;
}
