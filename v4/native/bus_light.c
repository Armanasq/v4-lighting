/* bus-light: the only way from the app to lights that hang on a memory bus or on a graphics card's own bus. A small program that runs as root:
 *
 *     bus-light read card                     what the card shows now, and how many changes are left
 *     bus-light set card MODE RRGGBB          take this mode and this color
 *     bus-light read memory                   how many memory modules with such lights there are
 *     bus-light set memory steady RRGGBB      one color for all of them
 *
 * Its caller can't name a bus, an address or a register. The program finds the card by four PCI numbers that all have to be in bus_cards.h, and the
 * bus among that card's own; memory modules by what the kernel shows of their settings chips. Then:
 *  - an address is only chosen by I2C_SLAVE, never by force, and the answer is checked. If a driver of the kernel has it, we stop
 *  - each transfer goes through transfer() and has to be in ALLOWED: this family, this register, this value. Only reads and writes of one byte: no
 *    "quick write", no blocks, no look around. Messages that store something aren't in the list (0E on ASUS cards) and nowhere in this file
 *  - nothing is written before the chip has shown its sign, which is only read, in this same run
 *  - what was written is read back. If it differs, that is an error, and the app doesn't try again
 *  - if the computer stops while it asks a light, it never asks again: see begin()
 *  - at most 6 changes in any minute, 50 in any day, 1000 in any 365 days, counted in a file that only root can change, before they are sent. Nobody
 *    has measured whether these chips keep a color in memory that wears out
 *
 * The messages are from OpenRGB a4d6ce2 (GPL-2.0-or-later; Jan Rettig, Niels Westphal, TheRogueZeta, Manatsawin
 * Hanmongkolchai, Adam Honse) and from liquidctl 292dc561
 * (GPL-3.0-or-later; Marshall Asch, Jonas Malaco), which agree where both know a family. docs/research/memory-bus.md says what is known about each.
 *
 * Prints one line of JSON. Exit codes: 0 done; 1 failed; 2 wrong use; 3 the limit, nothing was changed; 4 no such card or module.
 * v4/system/setup-root.sh installs it. */
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <time.h>
#include <unistd.h>

#ifndef PCI /* the check has its own */
#define PCI "/sys/bus/pci/devices"
#endif
#ifndef MODULES
#define MODULES "/sys/bus/i2c/devices"
#endif
#ifndef BUS
#define BUS "/dev/i2c-"
#endif
#ifndef LEDGER
#define LEDGER "/var/lib/v4-lighting/bus-"
#endif
#ifndef BOOT_ID
#define BOOT_ID "/proc/sys/kernel/random/boot_id"
#endif

enum { I2C_MAJOR = 89 }; /* Documentation/admin-guide/devices.txt of Linux */
enum family { ASUS, GALAX, PALIT, CORSAIR };
static const struct card { uint16_t numbers[4]; uint8_t address, family; } CARDS[] = {
#define CARD(vendor, device, maker, model, address, family) {{vendor, device, maker, model}, address, family},
#include "bus_cards.h"
};
enum { CARD_COUNT = sizeof CARDS / sizeof *CARDS };

/* All that may ever be sent. Registers and values from .. to. */
static const struct { uint8_t family, write, first, last, from, to; } ALLOWED[] = {
    {ASUS, 0, 0x20, 0x21, 0, 0},       /* the sign */
    {ASUS, 0, 0x04, 0x07, 0, 0},       /* red, green, blue, mode */
    {ASUS, 1, 0x04, 0x06, 0x00, 0xFF},
    {ASUS, 1, 0x07, 0x07, 0x01, 0x04},
    {GALAX, 0, 0x00, 0x00, 0, 0},
    {GALAX, 0, 0x02, 0x06, 0, 0},      /* red, green, blue, two for the mode */
    {GALAX, 1, 0x02, 0x04, 0x00, 0xFF},
    {GALAX, 1, 0x05, 0x05, 0x00, 0x00},
    {GALAX, 1, 0x05, 0x05, 0x04, 0x04},
    {GALAX, 1, 0x05, 0x05, 0x84, 0x84},
    {GALAX, 1, 0x06, 0x06, 0x00, 0x02},
    {GALAX, 1, 0x06, 0x06, 0x40, 0x40},
    {PALIT, 0, 0x03, 0x0B, 0, 0},      /* red, green, blue, on; the name of the maker */
    {PALIT, 1, 0x03, 0x05, 0x00, 0xFF},
    {PALIT, 1, 0x06, 0x06, 0xFF, 0xFF},
    {CORSAIR, 0, 0xA6, 0xA6, 0, 0},
    {CORSAIR, 1, 0xA4, 0xA4, 0x00, 0x00}, /* no change over time */
    {CORSAIR, 1, 0xB0, 0xB2, 0x00, 0xFF},
    {CORSAIR, 1, 0xA7, 0xA7, 0x01, 0x01}, /* one color */
    {CORSAIR, 1, 0xA6, 0xA6, 0x00, 0x00}, /* steady */
};

/* The modes of the chips themselves. `color`: it shows ours. `given`: only to give back what the card had, as nobody knows how fast it flashes. */
static const struct { uint8_t family; const char *name; uint8_t values[2], color, given; } MODES[] = {
    {ASUS, "steady", {0x01}, 1, 0},           {ASUS, "breathing", {0x02}, 1, 0},       {ASUS, "flashing", {0x03}, 1, 1},
    {ASUS, "cycle", {0x04}, 0, 0},            {GALAX, "steady", {0x00, 0x01}, 1, 0},   {GALAX, "breathing", {0x04, 0x00}, 1, 0},
    {GALAX, "cycle", {0x84, 0x02}, 0, 0},     {GALAX, "breathing-cycle", {0x84, 0x40}, 0, 0},
    {PALIT, "steady", {0xFF}, 1, 0},          {CORSAIR, "steady", {0x00}, 1, 0},
};
enum { MODE_COUNT = sizeof MODES / sizeof *MODES, UNKNOWN = 255 };
static const struct { uint8_t color, mode, mode_size, mode_first; } PLACES[] = {
    [ASUS] = {0x04, 0x07, 1, 1}, [GALAX] = {0x02, 0x05, 2, 1}, [PALIT] = {0x03, 0x06, 1, 0}, [CORSAIR] = {0xB0, 0xA6, 1, 0}};

/* ---- The count. ponytail: as in mouse_light.c, but for the first version of its file; one header for both with that program's next change, as each
 * change of it asks the owner for his password. */
enum { PER_MINUTE = 6, PER_DAY = 50, PER_YEAR = 1000, MINUTE = 60, DAY = 86400, YEAR = 365 * DAY, MOST_OFF = 30 * DAY };
struct look { uint8_t mode, color[3]; }; /* mode: a place in MODES, or UNKNOWN */
static struct ledger {
    char magic[8];
    uint16_t card[4];                            /* whose the next two are */
    struct look first, last;                     /* before our first change, and as we left it */
    uint8_t state, asking, spare[6];             /* asking: a run has begun to talk to the light and has not come to its end */
    int64_t writes[PER_YEAR];                    /* when, by the clock of this file; 0 = never */
    char boot[40];                               /* which start of the computer it was at the last save, */
    int64_t up, now, date, seen;                 /* the seconds since then, this file's clock, the latest date ever, and this clock at that date */
} ledger;
enum { NEW, HALF, SURE }; /* state: never written; a change was begun; the card was seen to hold `last` */
static int ledger_file = -1;
static const char MAGIC[8] = "V4busL01";

static int64_t since_start(void) /* seconds, asleep or not. Nobody can set them */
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

static int64_t wait_time(int64_t now) /* seconds until a change is possible */
{
    static const int SPANS[] = {MINUTE, DAY, YEAR};
    int64_t best = left_at(now) >= 1 ? 0 : YEAR;
    for (int i = 0; i < 3 * PER_YEAR; i++) { /* only when a change leaves its minute, day or year can it get better */
        const int64_t then = ledger.writes[i / 3] + SPANS[i % 3] - now;
        if (then > 0 && then < best && left_at(now + then) >= 1)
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
    for (int i = 1; i < PER_YEAR; i++)
        if (ledger.writes[i] < ledger.writes[oldest])
            oldest = i;
    ledger.writes[oldest] = now;
    return save();
}

/* The clock of the count only goes forward, and never faster than time does: with the seconds since the start while the computer runs. How
 * long it was off, only the date can say. It counts if it was right the last time too and is later than any before, and for 30 days at most. */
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
    if (!ledger.boot[0])
        ledger.now = date > 2 * YEAR ? date : 2 * YEAR; /* 0 has to be long ago */
    else if (strncmp(ledger.boot, boot, sizeof boot)) {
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
static int open_ledger(const char *kind)
{
    char path[200];
    struct stat file;
    snprintf(path, sizeof path, LEDGER "%s", kind);
    ledger_file = open(path, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (ledger_file < 0 || flock(ledger_file, LOCK_EX) || fstat(ledger_file, &file))
        return -errno;
    memset(&ledger, 0, sizeof ledger);
    if (!file.st_size) {
        memcpy(ledger.magic, MAGIC, sizeof MAGIC);
        const int error = set_clock();
        return error ? error : save() ? 0 : -EIO;
    }
    if (file.st_size != sizeof ledger || pread(ledger_file, &ledger, sizeof ledger, 0) != sizeof ledger || memcmp(ledger.magic, MAGIC, sizeof MAGIC))
        return -EUCLEAN;
    return set_clock();
}

/* Some computers stopped when another program looked for lights on a card, and did so again at each start. So a run that did not come to its
 * end was the last one: until an administrator deletes the file, nothing is sent any more. */
static int begin(void)
{
    if (ledger.asking)
        return -EOWNERDEAD;
    ledger.asking = 1;
    return save() ? 0 : -EIO;
}

/* ---- The bus. One chip at a time: this family, chosen on this file, and whether it has shown its sign. */
static struct { int fd; uint8_t family, known; } chip = {.fd = -1};

/* Read (value NULL) or write one register: the byte that was read, 0, or an error below 0. */
static int transfer(uint8_t place, const uint8_t *value)
{
    union i2c_smbus_data data = {.byte = value ? *value : 0};
    struct i2c_smbus_ioctl_data message = {value ? I2C_SMBUS_WRITE : I2C_SMBUS_READ, place, I2C_SMBUS_BYTE_DATA, &data};
    size_t i = 0;
    while (i < sizeof ALLOWED / sizeof *ALLOWED &&
           !(ALLOWED[i].family == chip.family && ALLOWED[i].write == !!value && place >= ALLOWED[i].first && place <= ALLOWED[i].last &&
             (!value || (*value >= ALLOWED[i].from && *value <= ALLOWED[i].to))))
        i++;
    if (i == sizeof ALLOWED / sizeof *ALLOWED || (value && !chip.known))
        return -EPERM;
    if (ioctl(chip.fd, I2C_SMBUS, &message) < 0)
        return -errno;
    return value ? 0 : data.byte;
}

static int same(uint8_t first, const char *bytes) /* do the registers from `first` on hold this? */
{
    for (int i = 0; bytes[i]; i++) {
        const int got = transfer((uint8_t)(first + i), NULL);
        if (got != (uint8_t)bytes[i])
            return got < 0 ? got : -ENODEV;
    }
    return 0;
}

/* Choose the address and read the sign. Nothing is written here, and without the sign nothing can be. */
static int meet(uint8_t family, uint8_t address)
{
    chip.family = family, chip.known = 0;
    if (ioctl(chip.fd, I2C_SLAVE, (unsigned long)address)) /* EBUSY: it belongs to a driver. The address before would still be chosen */
        return -errno;
    int error;
    if (family == GALAX)
        error = same(0x00, "\x27") && same(0x00, "\x30") ? -ENODEV : 0;
    else
        error = family == ASUS ? same(0x20, "\x15\x89") : family == PALIT ? same(0x07, "PALIT") : same(0xA6, "\xBA");
    chip.known = !error;
    return error;
}

static int open_bus(int number)
{
    char path[64];
    struct stat about;
    snprintf(path, sizeof path, BUS "%d", number);
    chip.fd = open(path, O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (chip.fd < 0)
        return -errno;
    return fstat(chip.fd, &about) || !S_ISCHR(about.st_mode) || major(about.st_rdev) != I2C_MAJOR || (int)minor(about.st_rdev) != number ? -ENODEV : 0;
}

static void close_bus(void)
{
    if (chip.fd >= 0)
        close(chip.fd);
    chip.fd = -1, chip.known = 0;
}

/* The first bytes of a file below /sys, with a 0 behind them, or -1. */
static int look(char *to, size_t size, const char *folder, const char *device, const char *name)
{
    char path[600];
    if (snprintf(path, sizeof path, "%s/%s/%s", folder, device, name) >= (int)sizeof path)
        return -1;
    const int fd = open(path, O_RDONLY | O_CLOEXEC);
    size_t got = 0;
    for (ssize_t more = 1; fd >= 0 && more > 0 && got < size - 1; got += more > 0 ? (size_t)more : 0)
        more = read(fd, to + got, size - 1 - got);
    if (fd >= 0)
        close(fd);
    to[got] = 0;
    return fd < 0 ? -1 : (int)got;
}

/* The number of a name such as "i2c-7", or -1. */
static int number_of(const char *name)
{
    char *end;
    if (strncmp(name, "i2c-", 4) || name[4] < '0' || name[4] > '9')
        return -1;
    const long number = strtol(name + 4, &end, 10);
    return *end || number > 0xFFFFF ? -1 : (int)number;
}

/* The one bus of this card that has its lights. */
static int find_bus(const char *slot, uint16_t vendor)
{
    /* NVIDIA's own driver gives a card several, with their numbers in the name. AMD's gives cards with Polaris this one since Linux 6.15, which nothing
     * else uses. Newer ones have "AMDGPU DM i2c OEM bus" instead, on which whole computers stopped (OpenRGB 4888, cause unknown): never that one */
    static const char *const NAMES[] = {"NVIDIA i2c adapter 1 at ", "AMDGPU i2c bit bus OEM 0x97"};
    char path[300], inside[600], name[80];
    int found = 0, number = -ENXIO;
    snprintf(path, sizeof path, PCI "/%s", slot);
    DIR *folder = opendir(path);
    for (struct dirent *entry; folder && (entry = readdir(folder));) {
        if (number_of(entry->d_name) < 0 || snprintf(inside, sizeof inside, "%s/%s", path, entry->d_name) >= (int)sizeof inside ||
            look(name, sizeof name, path, entry->d_name, "name") < 0)
            continue;
        const char *const wanted = NAMES[vendor == 0x10DE ? 0 : 1];
        if (!strncmp(name, wanted, strlen(wanted)))
            found++, number = number_of(entry->d_name);
    }
    if (folder)
        closedir(folder);
    return found > 1 ? -ENOTUNIQ : number;
}

/* The one listed card. ponytail: with two, nobody could say which is meant; let the caller name the slot when somebody has two. */
static int find_card(const struct card **card, int *bus)
{
    static const char *const FILES[] = {"vendor", "device", "subsystem_vendor", "subsystem_device"};
    DIR *folder = opendir(PCI);
    int found = 0;
    for (struct dirent *entry; folder && (entry = readdir(folder));) {
        uint16_t numbers[4] = {0};
        char text[16];
        for (int i = 0; i < 4 && look(text, sizeof text, PCI, entry->d_name, FILES[i]) > 0; i++)
            numbers[i] = (uint16_t)strtol(text, NULL, 16);
        for (int i = 0; i < CARD_COUNT; i++)
            if (!memcmp(numbers, CARDS[i].numbers, sizeof numbers))
                found++, *card = &CARDS[i], *bus = find_bus(entry->d_name, numbers[0]);
    }
    if (folder)
        closedir(folder);
    return found == 1 ? least(*bus, 0) : found ? -ENOTUNIQ : -ENODEV;
}

/* What the card shows. A mode that isn't in the list is UNKNOWN. */
static int read_look(struct look *now)
{
    const uint8_t color = PLACES[chip.family].color, mode = PLACES[chip.family].mode, size = PLACES[chip.family].mode_size;
    int values[2] = {0, 0}, got;
    for (int i = 0; i < 3; i++) {
        if ((got = transfer((uint8_t)(color + i), NULL)) < 0)
            return got;
        now->color[i] = (uint8_t)got;
    }
    for (int i = 0; i < size; i++)
        if ((values[i] = transfer((uint8_t)(mode + i), NULL)) < 0)
            return values[i];
    now->mode = UNKNOWN;
    for (int i = 0; i < MODE_COUNT; i++)
        if (MODES[i].family == chip.family && MODES[i].values[0] == values[0] && MODES[i].values[1] == values[1])
            now->mode = (uint8_t)i;
    return 0;
}

static int write_mode(uint8_t mode)
{
    int error = 0;
    for (int i = 0; !error && i < PLACES[chip.family].mode_size; i++)
        error = transfer((uint8_t)(PLACES[chip.family].mode + i), &MODES[mode].values[i]);
    return error;
}

static int write_look(const struct look *now, const struct look *wanted)
{
    const uint8_t first = PLACES[chip.family].mode_first;
    int error = 0;
    if (first && now->mode != wanted->mode)
        error = write_mode(wanted->mode);
    for (int i = 0; !error && MODES[wanted->mode].color && i < 3; i++)
        if (now->color[i] != wanted->color[i])
            error = transfer((uint8_t)(PLACES[chip.family].color + i), &wanted->color[i]);
    if (!error && !first && now->mode != wanted->mode)
        error = write_mode(wanted->mode);
    return error;
}

/* A mode without a color of ours is the same with any. */
static int equal(const struct look *a, const struct look *b)
{
    return a->mode == b->mode && (a->mode == UNKNOWN || !MODES[a->mode].color || !memcmp(a->color, b->color, 3)) &&
           (a->mode != UNKNOWN || !memcmp(a->color, b->color, 3));
}

static void say_look(const char *name, const struct look *it)
{
    printf("\"%s\": \"%s %02x%02x%02x\", ", name, it->mode == UNKNOWN ? "unknown" : MODES[it->mode].name, it->color[0], it->color[1], it->color[2]);
}

static int card_work(const struct card *card, const char *mode, const uint8_t *color, int *result)
{
    struct look now, wanted = {UNKNOWN, {0}};
    int error = meet(card->family, card->address);
    if (error || (error = read_look(&now)))
        return error;
    if (memcmp(ledger.card, card->numbers, sizeof ledger.card)) /* another card than the last time */
        memcpy(ledger.card, card->numbers, sizeof ledger.card), ledger.state = NEW;
    if (mode) {
        for (int i = 0; i < MODE_COUNT; i++)
            if (MODES[i].family == card->family && !strcmp(MODES[i].name, mode) &&
                (!MODES[i].given || (ledger.state != NEW && ledger.first.mode == i)))
                wanted.mode = (uint8_t)i;
        if (wanted.mode == UNKNOWN)
            return -EOPNOTSUPP;
        memcpy(wanted.color, color, 3);
        if (!equal(&now, &wanted)) {
            if (left_at(time_now()) < 1)
                *result = 3;
            else {
                if (ledger.state == NEW || (ledger.state == SURE && !equal(&ledger.last, &now))) /* another program changed it */
                    ledger.first = now;
                ledger.state = HALF;
                if (!spend())
                    return -EIO;
                if ((error = write_look(&now, &wanted)) || (error = read_look(&now)))
                    return error;
                if (!equal(&now, &wanted))
                    return -EBADMSG;
                ledger.last = now, ledger.state = SURE;
                if (!save())
                    return -EIO;
            }
        }
    }
    printf("{\"card\": \"%04x:%04x %04x:%04x\", ", card->numbers[0], card->numbers[1], card->numbers[2], card->numbers[3]);
    say_look("now", &now);
    if (ledger.first.mode != UNKNOWN && (ledger.state == HALF || (ledger.state == SURE && equal(&ledger.last, &now)))) /* what it shows is ours */
        say_look("first", &ledger.first);
    return 0;
}

/* The slots with a Corsair Vengeance RGB DDR4 module: from the settings chips, as the kernel shows them. It reads those by itself. */
static int find_modules(int (*at)[2])
{
    DIR *folder = opendir(MODULES);
    int found = 0;
    for (struct dirent *entry; folder && (entry = readdir(folder));) {
        char driver[16], chip_data[385];
        int bus, address, end = 0;
        if (sscanf(entry->d_name, "%d-%4x%n", &bus, &address, &end) != 2 || entry->d_name[end] || bus < 0 || address < 0x50 || address > 0x57 ||
            look(driver, sizeof driver, MODULES, entry->d_name, "name") < 0 || strcmp(driver, "ee1004\n") ||
            look(chip_data, sizeof chip_data, MODULES, entry->d_name, "eeprom") != 384)
            continue;
        /* DDR4; an ordinary module for a desktop; Corsair; the part number */
        if (chip_data[2] == 0x0C && chip_data[3] == 0x02 && (chip_data[320] & 0x7F) == 0x02 && (uint8_t)chip_data[321] == 0x9E &&
            !memcmp(chip_data + 329, "CMR", 3) && found < 8)
            at[found][0] = bus, at[found++][1] = address;
    }
    if (folder)
        closedir(folder);
    return found;
}

/* Every module gets the same color. These chips answer BA to every question, so nothing can be read back, and what they had can't be given back. */
static int memory_work(const uint8_t *color, int *result)
{
    static const uint8_t NONE = 0, ONE = 1;
    int at[8][2], error = 0;
    const int count = find_modules(at);
    if (!count)
        return -ENODEV;
    if (color && left_at(time_now()) < 1)
        *result = 3;
    for (int round = 0; round < (color && !*result ? 2 : 1); round++) { /* all have to show their sign before the first is written */
        if (round && !spend())
            return -EIO;
        for (int i = 0; i < count && !error; i++) {
            if (!(error = open_bus(at[i][0])) && !(error = meet(CORSAIR, (uint8_t)(0x58 | (at[i][1] & 7)))) && round &&
                !(error = transfer(0xA4, &NONE)) && !(error = transfer(0xB0, color)) && !(error = transfer(0xB1, color + 1)) &&
                !(error = transfer(0xB2, color + 2)) && !(error = transfer(0xA7, &ONE)))
                error = transfer(0xA6, &NONE);
            close_bus();
        }
    }
    if (!error)
        printf("{\"modules\": %d, ", count);
    return error;
}

int main(int count, char **arguments)
{
    const int set = count == 5 && !strcmp(arguments[1], "set"), memory = count >= 3 && !strcmp(arguments[2], "memory");
    const char *mode = set ? arguments[3] : NULL;
    uint8_t color[3];
    int result = 0, error, bus, known = 0;
    for (int i = 0; set && i < MODE_COUNT; i++)
        known |= !strcmp(mode, MODES[i].name) && (!memory || MODES[i].family == CORSAIR);
    if ((!set && (count != 3 || strcmp(arguments[1], "read"))) || (!memory && strcmp(arguments[2], "card")) ||
        (set && (!known || strlen(arguments[4]) != 6 || strspn(arguments[4], "0123456789abcdef") != 6 ||
                 sscanf(arguments[4], "%2hhx%2hhx%2hhx", color, color + 1, color + 2) != 3))) {
        fputs("use: bus-light read card|memory, or bus-light set card|memory MODE RRGGBB\n", stderr);
        return 2;
    }
    alarm(10); /* a bus that hangs */
    const struct card *card = NULL, *again = NULL;
    if (!memory && (error = find_card(&card, &bus)))
        result = error == -ENODEV ? 4 : 1;
    else if (!(error = open_ledger(arguments[2])) && !(error = begin())) {
        if (memory)
            error = memory_work(set ? color : NULL, &result);
        else if (!(error = open_bus(bus))) { /* the number may have gone to another bus since we looked */
            const int first = bus;
            error = find_card(&again, &bus);
            error = error ? error : again != card || bus != first ? -ENODEV : card_work(card, mode, color, &result);
        }
        if (!error) {
            const int64_t now = time_now();
            printf("\"left\": %d, \"wait\": %" PRId64 "}\n", left_at(now), wait_time(now));
        }
        if (memory && error == -ENODEV)
            result = 4;
        ledger.asking = 0;
        if (!save() && !error)
            error = -EIO;
    }
    close_bus();
    if (ledger_file >= 0)
        close(ledger_file);
    ledger_file = -1;
    if (error)
        fprintf(stderr, "bus-light: %s\n", strerror(-error));
    return error && !result ? 1 : result;
}
