/* Runs v4/native/bus_light.c, the root helper for lights on a memory bus or on a graphics card's bus, on a bus in memory. Run it with
 * tests/native/bus_light_check.sh, in an empty folder. No real bus is opened: open, ioctl, fstat and close of the program end here.
 *
 * The bus writes down every transfer and stops the check at the first that isn't on its own short list (allowed_here below, written from liquidctl's
 * driver/nvidia.py and driver/ddr4.py and not from the program), at anything but a read or write of one byte, at I2C_SLAVE_FORCE or I2C_RDWR, and at
 * a write before the sign was read since the address was chosen.
 *
 * Pass criteria, written before the first run:
 *  B1  the known answer. liquidctl 292dc561 was run on a bus that only wrote down (28 December 2026). Red: 07=01 04=ff 05=00 06=00, in this order;
 *      breathing 123456: 07=02 04=12 05=34 06=56; its rainbow: only 07=04; at 29 and at 2A. Corsair memory in slot 2, red, at 5A: a4=00 b0=ff b1=00
 *      b2=00 a7=01 a6=00. Before that only reads of 20 and 21 (they must be 15 89) or of a6 (ba), and of 04 to 07
 *  B2  each of the 83 cards of the list is found by its four numbers and gets a color at its address. With any one of the four numbers different:
 *      exit code 4, no bus opened. Two listed cards: 1, no bus opened
 *  B3  no write at all, and exit code 1, if the chip at the address reads all 00, all FF, 15 and then an error, or the sign of another family; if the
 *      address is a driver's (EBUSY); if every address answers 0 and a settings chip sits at 50; if the computer has only other buses, two that fit,
 *      or the bus is another one than it was; if the device file is not the bus of that number
 *  B4  a write that is lost: exit code 1. An error at the n-th transfer, for every n: exit code 1, and no write after it
 *  B5  `read` never writes to the chip. The same `set` again writes nothing and costs nothing. Only registers that differ are written
 *  B6  with a caller that never stops asking the chip gets at most 6 changes in 60 s, 50 in 86400 s, 1000 in 365 days, over 400 simulated days; the first
 *      two are reached. At the limit: exit code 3 and no write; "wait" is right to the second. The same for memory modules. On a computer that
 *      starts each hour with a date years ahead, long ago or right, no day has more than 100 changes; with a right one in every other start, 50
 *  B7  a count that is damaged, too short, a link, or can't be saved: exit code 1, nothing sent
 *  B8  wrong words, a wrong color, a mode of another family: 2 or 1, nothing written. "flashing" is taken only to give back what the card had
 *  B9  "first" is what the card had before our first change, also after a crash in the middle and after more changes; another card starts anew; what
 *      isn't on the list of modes is never "first"
 *  B10 modules: only ordinary DDR4 modules with maker 029E, a part number that begins with CMR, and the kernel's driver ee1004. If the second of two
 *      doesn't show its sign, the first gets nothing either. None: exit code 4
 *  B12 (written on 28 December 2026, before it was built) at each transfer the saved count says that a run is on its way, and after each run that none
 *      is, however it ended. If one says so at the start, as after a computer that stopped: 1 for `read` and `set`, no bus opened, now and later
 *  B11 the serial number of a module is never in what the program says */
#include <errno.h>
#include <fcntl.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <time.h>
#include <unistd.h>

static const char *part = "";
static char said[600];
#define CHECK(ok, ...) do { if (!(ok)) { dprintf(9, "FAIL  %s: ", part); dprintf(9, __VA_ARGS__); dprintf(9, "; it said %s\n", said); _exit(1); } } while (0)

static struct {
    uint8_t reg[128][256];
    int there[128], busy[128];       /* somebody answers; a driver has it */
    int zeros;                       /* everybody else answers 0 */
    int number, wrong_file;          /* of the bus that may be opened; its file is another device */
    int open, address, signs;        /* now: signs = how much of the sign was read since the address was chosen */
    int transfers, writes, fail_at, lost, broken_from; /* fail_at: this transfer fails; lost: writes change nothing */
    int opened, wrote_after_error, failed;
    int deny_save, saves;            /* from this save of a run on, none works; 0: all do */
    char log[4000];
    int64_t now, up;                 /* the date, and the seconds since the start */
} bus;
static int stopped;                  /* the last run did not end */
static int here;                     /* which card or module the check has put there: the family 0 to 3 */

/* What may reach a chip, from liquidctl and, for Galax and Palit, from the tables in docs/research/memory-bus.md. */
static int allowed_here(int address, int write, int place, int value)
{
    if (here == 0 && (address == 0x29 || address == 0x2A))
        return write ? (place >= 4 && place <= 6) || (place == 7 && value >= 1 && value <= 4) : place == 0x20 || place == 0x21 || (place >= 4 && place <= 7);
    if (here == 1 && address == 0x23)
        return write ? (place >= 2 && place <= 4) || (place == 5 && (value == 0 || value == 4 || value == 0x84)) ||
                           (place == 6 && (value <= 2 || value == 0x40)) : !place || (place >= 2 && place <= 6);
    if (here == 2 && address == 0x08)
        return write ? (place >= 3 && place <= 5) || (place == 6 && value == 0xFF) : place >= 3 && place <= 11;
    if (here == 3 && address >= 0x58 && address <= 0x5F)
        return write ? (place >= 0xB0 && place <= 0xB2) || (place == 0xA4 && !value) || (place == 0xA6 && !value) || (place == 0xA7 && value == 1) : place == 0xA6;
    return 0;
}

static int noted(void); /* whether the saved count says that a run is on its way */

static int fake_open(const char *path, int flags, ...)
{
    if (strncmp(path, "/dev/", 5)) {
        va_list rest;
        va_start(rest, flags);
        const int mode = flags & O_CREAT ? va_arg(rest, int) : 0;
        va_end(rest);
        return open(path, flags, mode);
    }
    char mine[40];
    snprintf(mine, sizeof mine, "/dev/i2c-%d", bus.number);
    CHECK(!strcmp(path, mine) && flags & O_NOFOLLOW && flags & O_CLOEXEC && !bus.open, "it opens %s", path);
    bus.open = 1, bus.address = -1, bus.opened++;
    return 77;
}
static int fake_close(int fd)
{
    if (fd != 77)
        return close(fd);
    return bus.open = 0;
}
static int fake_fstat(int fd, struct stat *about)
{
    if (fd != 77)
        return fstat(fd, about);
    memset(about, 0, sizeof *about);
    about->st_mode = S_IFCHR, about->st_rdev = makedev(89, bus.number + !!bus.wrong_file);
    return 0;
}
static int fake_ioctl(int fd, unsigned long request, ...)
{
    va_list rest;
    va_start(rest, request);
    void *what = va_arg(rest, void *);
    va_end(rest);
    CHECK(fd == 77 && bus.open, "ioctl on another file");
    if (request == I2C_SLAVE) {
        const int address = (int)(long)what;
        if (address > 0 && address < 128 && bus.busy[address])
            return errno = EBUSY, -1; /* as Linux does: the address before stays */
        bus.address = address, bus.signs = 0;
        return 0;
    }
    CHECK(request == I2C_SMBUS, "ioctl %lx", request);
    struct i2c_smbus_ioctl_data *it = what;
    const int address = bus.address, write = it->read_write == I2C_SMBUS_WRITE, place = it->command;
    CHECK(it->size == I2C_SMBUS_BYTE_DATA && address > 0, "a transfer of kind %u at %x", it->size, address);
    CHECK(allowed_here(address, write, place, it->data->byte), "%s %02x %02x of %02x is not on the list", write ? "write" : "read", address, place, it->data->byte);
    const int needed = here == 0 ? 2 : here == 2 ? 5 : 1;
    CHECK(!write || bus.signs >= needed, "a write before the sign was read");
    CHECK(!bus.failed, "a transfer after an error");
    CHECK(noted(), "a transfer that is not noted before");
    bus.transfers++;
    if (bus.transfers == bus.fail_at || (!bus.there[address] && !bus.zeros) || (bus.broken_from && !write && place == bus.broken_from))
        return bus.failed = here != 1, errno = EIO, -1; /* Galax may have either of two signs, and is asked again */
    if (write) {
        bus.writes++;
        snprintf(bus.log + strlen(bus.log), sizeof bus.log - strlen(bus.log), "%02x:%02x=%02x ", address, place, it->data->byte);
        if (!bus.lost && here != 3)
            bus.reg[address][place] = it->data->byte;
    } else {
        it->data->byte = bus.there[address] ? bus.reg[address][place] : 0;
        const uint8_t *r = bus.reg[address];
        if ((here == 0 && ((place == 0x20 && r[0x20] == 0x15) || (place == 0x21 && r[0x21] == 0x89))) || (here == 1 && !place && (r[0] == 0x27 || r[0] == 0x30)) ||
            (here == 2 && place >= 7 && r[place] == "PALIT"[place - 7]) || (here == 3 && r[place] == 0xBA))
            bus.signs++;
    }
    return 0;
}
static ssize_t fake_pwrite(int fd, const void *data, size_t size, off_t at)
{
    return ++bus.saves >= bus.deny_save && bus.deny_save ? (errno = ENOSPC, -1) : pwrite(fd, data, size, at);
}
static int fake_clock(clockid_t which, struct timespec *t)
{
    CHECK(which == CLOCK_BOOTTIME, "another clock");
    return t->tv_sec = bus.up, t->tv_nsec = 0, 0;
}
static time_t fake_time(time_t *t) { (void)t; return bus.now; }

#define open(...) fake_open(__VA_ARGS__)
#define close(fd) fake_close(fd)
#define fstat(fd, about) fake_fstat(fd, about)
#define ioctl(...) fake_ioctl(__VA_ARGS__)
#define pwrite(...) fake_pwrite(__VA_ARGS__)
#define fsync(fd) 0
#define clock_gettime(...) fake_clock(__VA_ARGS__)
#define time(t) fake_time(t)
#define alarm(seconds) (void)(seconds)
#define main program
#define PCI "pci"
#define MODULES "modules"
#define LEDGER "count-"
#define BOOT_ID "boot"
#ifndef PROGRAM
#define PROGRAM "../../v4/native/bus_light.c"
#endif
#include PROGRAM
#undef main
#undef open
#undef close
#undef fstat
#undef time

static int noted(void)
{
    uint8_t is = 0;
    const int file = open(here == 3 ? LEDGER "memory" : LEDGER "card", O_RDONLY);
    if (file >= 0)
        pread(file, &is, 1, offsetof(__typeof__(ledger), asking)), close(file);
    return is;
}

static int go(const char *what, const char *kind, const char *mode, const char *color)
{
    char *arguments[] = {"bus-light", (char *)what, (char *)kind, (char *)mode, (char *)color, NULL};
    bus.transfers = bus.writes = bus.opened = bus.failed = bus.saves = 0, bus.log[0] = 0;
    freopen("out", "w+", stdout);
    freopen("err", "w+", stderr);
    const int result = program(1 + !!what + !!kind + !!mode + !!color, arguments);
    fflush(stdout), fflush(stderr);
    rewind(stdout);
    said[fread(said, 1, sizeof said - 1, stdout)] = 0;
    CHECK(!bus.open && ledger_file < 0, "something is still open");
    CHECK(bus.deny_save || stopped || !noted(), "the end is not noted");
    CHECK(result ? !said[0] || result == 3 || result == 1 : said[0] == '{', "exit code %d", result);
    return result;
}
static long says(const char *name)
{
    char key[32];
    snprintf(key, sizeof key, "\"%s\": ", name);
    const char *at = strstr(said, key);
    return at ? strtol(at + strlen(key), NULL, 10) : -999;
}
static void put(const char *path, const void *data, size_t size)
{
    FILE *f = fopen(path, "w");
    CHECK(f && fwrite(data, 1, size, f) == size && !fclose(f), "%s", path);
}
static void put_bus(const char *slot, int number, const char *name)
{
    char path[200], text[100];
    snprintf(path, sizeof path, "pci/%s/i2c-%d", slot, number);
    mkdir(path, 0700);
    strcat(path, "/name");
    snprintf(text, sizeof text, "%s\n", name);
    put(path, text, strlen(text));
}
static void put_card(const char *slot, const uint16_t *numbers)
{
    static const char *const FILES[] = {"vendor", "device", "subsystem_vendor", "subsystem_device"};
    char path[200], text[20];
    snprintf(path, sizeof path, "pci/%s", slot);
    mkdir(path, 0700);
    for (int i = 0; i < 4; i++) {
        snprintf(path, sizeof path, "pci/%s/%s", slot, FILES[i]);
        snprintf(text, sizeof text, "0x%04x\n", numbers[i]);
        put(path, text, 7);
    }
}
static void put_module(int number, int address, const char *driver, int type, int form, int maker, const char *name, size_t size)
{
    uint8_t data[512] = {0x23, 0x11, (uint8_t)type, (uint8_t)form};
    char path[200], text[32];
    data[320] = (uint8_t)(maker >> 8), data[321] = (uint8_t)maker;
    memcpy(data + 325, "SeRi", 4);
    memset(data + 329, ' ', 20), memcpy(data + 329, name, strlen(name));
    snprintf(path, sizeof path, "modules/%d-%04x", number, address);
    mkdir(path, 0700);
    strcat(path, "/eeprom"), put(path, data, size);
    snprintf(path, sizeof path, "modules/%d-%04x/name", number, address);
    snprintf(text, sizeof text, "%s\n", driver), put(path, text, strlen(text));
}
static void chip_at(int address, int family)
{
    here = family, bus.there[address] = 1;
    memset(bus.reg[address], family == 3 ? 0xBA : 0x5C, 256);
    if (family == 0)
        bus.reg[address][0x20] = 0x15, bus.reg[address][0x21] = 0x89, memcpy(bus.reg[address] + 4, "\x01\x02\x03\x02", 4);
    if (family == 1)
        memcpy(bus.reg[address], "\x27\x10\x01\x02\x03\x04\x00", 7);
    if (family == 2)
        memcpy(bus.reg[address] + 3, "\x01\x02\x03\xFFPALIT", 9);
}
static const char *BOOT = "11111111-2222-3333-4444-555555555555\n";
static void fresh(void) /* no card, no count */
{
    system("rm -rf pci modules count-card count-memory boot; mkdir pci modules");
    memset(&bus, 0, sizeof bus), here = 0, chip.fd = -1;
    bus.number = 7, bus.now = 1800000000, bus.up = 1000;
    put("boot", BOOT, strlen(BOOT));
}
static const struct card *asus_card(int address)
{
    for (int i = 0; i < CARD_COUNT; i++)
        if (CARDS[i].family == ASUS && CARDS[i].address == address)
            return &CARDS[i];
    return NULL;
}
static void with(const struct card *card) /* a computer with this card, and other things on its PCI bus */
{
    fresh();
    put_card("0000:01:00.0", card->numbers);
    put_card("0000:00:1f.4", (uint16_t[]){0x8086, 0xA323, 0x1043, 0x8694});
    put_bus("0000:00:1f.4", 0, "SMBus I801 adapter at efa0");
    if (card->numbers[0] == 0x10DE) {
        put_bus("0000:01:00.0", 7, "NVIDIA i2c adapter 1 at 1:00.0");
        put_bus("0000:01:00.0", 8, "NVIDIA i2c adapter 3 at 1:00.0");
        put_bus("0000:01:00.0", 17, "NVIDIA i2c adapter 10 at 1:00.0");
    } else {
        put_bus("0000:01:00.0", 6, "AMDGPU DM i2c hw bus 0");
        put_bus("0000:01:00.0", 7, "AMDGPU i2c bit bus OEM 0x97");
    }
    chip_at(card->address, card->family);
}

static void b1(void)
{
    static const struct { const char *mode, *color, *sent; } KNOWN[] = {
        {"steady", "ff0000", "07=01 04=ff 05=00 06=00 "}, {"breathing", "123456", "07=02 04=12 05=34 06=56 "}, {"cycle", "abcdef", "07=04 "}};
    part = "B1";
    for (int address = 0x29; address <= 0x2A; address++)
        for (int i = 0; i < 3; i++) {
            char expected[200] = "", one[20];
            with(asus_card(address));
            bus.reg[address][7] = 3, memcpy(bus.reg[address] + 4, "\x77\x77\x77", 3);
            CHECK(!go("set", "card", KNOWN[i].mode, KNOWN[i].color), "red");
            for (const char *at = KNOWN[i].sent; *at; at += 6)
                snprintf(one, sizeof one, "%02x:%.6s", address, at), strcat(expected, one);
            CHECK(!strcmp(bus.log, expected), "sent %s and not %s", bus.log, expected);
            CHECK(says("left") == 5, "left");
        }
    fresh();
    put_module(7, 0x52, "ee1004", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 512);
    chip_at(0x5A, 3);
    CHECK(!go("set", "memory", "steady", "ff0000") && !strcmp(bus.log, "5a:a4=00 5a:b0=ff 5a:b1=00 5a:b2=00 5a:a7=01 5a:a6=00 "), "sent %s", bus.log);
}

static void b2(void)
{
    part = "B2";
    CHECK(CARD_COUNT == 83, "%d cards", CARD_COUNT);
    for (int i = 0; i < CARD_COUNT; i++) {
        with(&CARDS[i]);
        CHECK(!go("set", "card", "steady", "0a0b0c") && bus.writes, "card %d", i);
        const uint8_t *r = bus.reg[CARDS[i].address] + (CARDS[i].family == GALAX ? 2 : CARDS[i].family == PALIT ? 3 : 4);
        CHECK(r[0] == 10 && r[1] == 11 && r[2] == 12, "card %d shows another color", i);
    }
    for (int i = 0; i < CARD_COUNT; i++) /* the bus on which whole computers stopped is not opened, whatever card has it */
        if (CARDS[i].numbers[0] == 0x1002) {
            fresh(), put_card("0000:01:00.0", CARDS[i].numbers), put_bus("0000:01:00.0", 7, "AMDGPU DM i2c OEM bus 5"), chip_at(CARDS[i].address, CARDS[i].family);
            CHECK(go("set", "card", "steady", "ff0000") == 1 && !bus.opened, "card %d is asked on the other bus", i);
        }
    for (int i = 0; i < 4; i++) {
        struct card other = *asus_card(0x29);
        other.numbers[i] ^= 0x0100;
        with(&other);
        CHECK(go("set", "card", "steady", "ff0000") == 4 && !bus.opened, "number %d is another", i);
    }
    with(asus_card(0x29));
    put_card("0000:02:00.0", asus_card(0x2A)->numbers), put_bus("0000:02:00.0", 7, "NVIDIA i2c adapter 1 at 2:00.0");
    CHECK(go("set", "card", "steady", "ff0000") == 1 && !bus.opened, "two cards");
}

static void nothing_written(const char *what)
{
    const int result = go("set", "card", "steady", "ff0000");
    CHECK(result == 1 && !bus.writes, "%s: exit code %d, sent %s", what, result, bus.log);
}
static void b3(void)
{
    part = "B3";
    const struct card *all[3] = {asus_card(0x29), NULL, NULL};
    for (int i = 0; i < CARD_COUNT; i++)
        if (CARDS[i].family != ASUS)
            all[CARDS[i].family] = &CARDS[i];
    for (int i = 0; i < 3; i++) {
        const int a = all[i]->address;
        with(all[i]), memset(bus.reg[a], 0, 256), nothing_written("a chip that reads 00");
        with(all[i]), memset(bus.reg[a], 0xFF, 256), nothing_written("a chip that reads FF");
        for (int k = 0; k < 3; k++)
            if (k != i)
                with(all[i]), chip_at(a, k), here = i, nothing_written("the chip of another family");
        with(all[i]), bus.busy[a] = 1, nothing_written("a driver has the address");
        CHECK(!bus.transfers, "asked after EBUSY");
        with(all[i]), bus.there[a] = 0, nothing_written("nobody there");
        with(all[i]), bus.there[a] = 0, bus.zeros = 1, bus.there[0x50] = 1, nothing_written("0 at every address");
        with(all[i]), bus.wrong_file = 1, nothing_written("the file is another device");
        CHECK(!bus.transfers, "asked another device");
        with(all[i]), system("rm -r pci/0000:01:00.0/i2c-7"), nothing_written("only other buses");
        CHECK(!bus.opened, "opened another bus");
        with(all[i]), put_bus("0000:01:00.0", 9, "NVIDIA i2c adapter 1 at 1:00.0"), nothing_written("two buses that fit");
        CHECK(!bus.opened, "opened one of two");
    }
    with(all[0]), bus.broken_from = 0x21, nothing_written("15, then an error");
    with(all[0]), bus.reg[0x29][0x21] = 0x88, nothing_written("15 88");
    with(all[0]), bus.reg[0x29][0x20] = 0x14, nothing_written("14 89");
    for (int i = 0; i < 5; i++)
        with(all[2]), bus.reg[8][7 + i]++, nothing_written("not quite PALIT");
    for (int i = 0; i < CARD_COUNT; i++)
        if (CARDS[i].numbers[0] == 0x1002) { /* and an AMD card with a bus that calls itself NVIDIA's */
            with(&CARDS[i]), system("rm -r pci/0000:01:00.0/i2c-*"), put_bus("0000:01:00.0", 7, "NVIDIA i2c adapter 1 at 1:00.0"), nothing_written("NVIDIA's bus");
            break;
        }
}

static void b4(void)
{
    part = "B4";
    with(asus_card(0x2A)), bus.lost = 1;
    CHECK(go("set", "card", "steady", "ff0000") == 1 && bus.writes, "a lost write");
    const int all = 2 + 4 + 4 + 4;
    for (int n = 1; n <= all; n++) {
        with(asus_card(0x2A)), bus.fail_at = n;
        CHECK(go("set", "card", "steady", "ff0000") == 1, "error at transfer %d", n);
    }
    with(asus_card(0x2A));
    CHECK(!go("set", "card", "steady", "ff0000") && bus.transfers == all, "%d transfers", bus.transfers);
    fresh();
    put_module(7, 0x50, "ee1004", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 512);
    for (int n = 1; n <= 8; n++) {
        chip_at(0x58, 3), bus.fail_at = n, bus.now += 100, bus.up += 100;
        CHECK(go("set", "memory", "steady", "ff0000") == 1, "error at transfer %d of the memory", n);
    }
}

static void b5(void)
{
    part = "B5";
    with(asus_card(0x29));
    CHECK(!go("read", "card", NULL, NULL) && !bus.writes && strstr(said, "\"now\": \"breathing 010203\"") && says("left") == 6 && !strstr(said, "first"), "read");
    CHECK(!go("set", "card", "steady", "01ff03") && !strcmp(bus.log, "29:07=01 29:05=ff "), "sent %s", bus.log);
    CHECK(!go("set", "card", "steady", "01ff03") && !bus.writes && says("left") == 5, "again");
    CHECK(!go("set", "card", "cycle", "000000") && !go("set", "card", "cycle", "ffffff") && !bus.writes && says("left") == 4, "cycle again");
    CHECK(!go("read", "card", NULL, NULL) && says("wait") == 0, "wait");
}

static void limits(const char *kind, int days)
{
    static int64_t when[2100]; 
    int sent = 0, most[2] = {0, 0}, full = 0;
    const int64_t end = bus.up + (int64_t)days * 86400;
    while (bus.up < end) {
        char color[8];
        snprintf(color, sizeof color, "%06x", sent + 1);
        const int result = go("set", kind, "steady", color);
        if (!result) {
            CHECK(sent < 2100, "too many");
            when[sent++] = bus.up;
            int in[3] = {0, 0, 0};
            for (int i = 0; i < sent; i++)
                in[0] += when[i] > bus.up - 60, in[1] += when[i] > bus.up - 86400, in[2] += when[i] > bus.up - 365 * 86400ll;
            CHECK(in[0] <= 6 && in[1] <= 50 && in[2] <= 1000, "%d in a minute, %d in a day, %d in a year", in[0], in[1], in[2]);
            most[0] = in[0] > most[0] ? in[0] : most[0], most[1] = in[1] > most[1] ? in[1] : most[1], full |= in[2] == 1000;
            continue;
        }
        CHECK(result == 3 && !bus.writes, "exit code %d", result);
        const long wait = says("wait");
        CHECK(wait > 0, "wait %ld", wait);
        bus.up += wait - 1, bus.now += wait - 1;
        CHECK(go("set", kind, "steady", color) == 3, "a second too early");
        bus.up++, bus.now++;
        CHECK(!go("read", kind, NULL, NULL) && says("wait") == 0 && says("left") >= 1, "the wait was not right");
    }
    CHECK(most[0] == 6 && most[1] == 50 && (days < 365 || full), "%d and %d reached", most[0], most[1]);
}
static void b6(void)
{
    part = "B6";
    with(asus_card(0x29)), limits("card", 400);
    fresh(), put_module(7, 0x50, "ee1004", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 512), chip_at(0x58, 3), limits("memory", 3);
    /* Computers that start every hour and never rest, with a date that is wrong. `real` is a clock that nothing sets */
    for (int kind = 0; kind < 2; kind++) { /* 0: years ahead, long ago, right, and so on; 1: right in every other start */
        with(asus_card(0x29));
        static int64_t when[4000];
        int sent = 0, most = 0;
        int64_t real = 0;
        for (int start = 0; start < 100; start++) {
            char boot[48];
            snprintf(boot, sizeof boot, "%08d-2222-3333-4444-555555555555\n", start);
            put("boot", boot, 37);
            real += 30, bus.up = 30, bus.now = 1800000000 + real;
            if (kind ? start % 2 : start % 3 != 2)
                bus.now = !kind && start % 3 == 0 ? 4000000000 : 1000;
            for (int k = 0; k < 60; k++, bus.up += 60, bus.now += 60, real += 60)
                for (int i = 0; i < 7; i++) {
                    char color[8];
                    snprintf(color, sizeof color, "%06x", sent + 1);
                    if (go("set", "card", "steady", color))
                        break;
                    int in = 1;
                    for (int j = 0; j < sent; j++)
                        in += when[j] > real - 86400;
                    when[sent++] = real, most = in > most ? in : most;
                }
        }
        CHECK(most >= 50 && most <= (kind ? 50 : 100), "%d changes in one day, dates of kind %d", most, kind);
    }
}

static void b7(void)
{
    part = "B7";
    for (int kind = 0; kind < 6; kind++) {
        with(asus_card(0x29));
        if (kind == 0)
            put("count-card", "rubbish", 7);
        else if (kind == 1)
            CHECK(!go("read", "card", NULL, NULL) && !truncate("count-card", 100), "prepare");
        else if (kind == 2)
            symlink("elsewhere", "count-card");
        else if (kind == 3)
            bus.deny_save = 1;
        else {
            CHECK(!go("read", "card", NULL, NULL), "prepare");
            bus.deny_save = kind - 3; /* the note that a run begins can't be saved, or only the count of the change after it */
        }
        nothing_written("the count can't be used");
    }
    with(asus_card(0x29)), remove("boot"), nothing_written("no number of the start");
    struct stat about;
    with(asus_card(0x29)), umask(0), go("read", "card", NULL, NULL);
    CHECK(!stat("count-card", &about) && (about.st_mode & 0777) == 0600, "the count is open to others");
}

static void b8(void)
{
    static const char *const WRONG[][4] = {{NULL}, {"read"}, {"set"}, {"read", "bus"}, {"set", "card"}, {"set", "card", "steady"}, {"set", "card", "steady", "ff000"},
        {"set", "card", "steady", "FF0000"}, {"set", "card", "steady", "ff00000"}, {"set", "card", "steady", "gg0000"}, {"set", "card", "off", "000000"},
        {"set", "card", "", "000000"}, {"set", "memory", "breathing", "ff0000"}, {"read", "card", "steady"}, {"read", "card", "steady", "ff0000"},
        {"store", "card", "steady", "ff0000"}, {"set", "29", "steady", "ff0000"}, {"set", "card", "7", "ff0000"}, {"set", "card", "steady", "0x0000"}};
    part = "B8";
    with(asus_card(0x29));
    for (size_t i = 0; i < sizeof WRONG / sizeof *WRONG; i++)
        CHECK(go(WRONG[i][0], WRONG[i][1], WRONG[i][2], WRONG[i][3]) == 2 && !bus.opened && access("count-card", F_OK), "line %zu", i);
    CHECK(go("set", "card", "breathing-cycle", "ff0000") == 1 && !bus.writes, "a mode of Galax");
    CHECK(go("set", "card", "flashing", "ff0000") == 1 && !bus.writes, "flashing");
    with(asus_card(0x29)), bus.reg[0x29][7] = 3;
    CHECK(!go("set", "card", "steady", "ff0000") && strstr(said, "\"first\": \"flashing 010203\"") && !go("set", "card", "flashing", "010203") && bus.reg[0x29][7] == 3,
          "give back flashing");
}

static void b9(void)
{
    part = "B9";
    with(asus_card(0x29));
    CHECK(!go("set", "card", "steady", "ff0000") && strstr(said, "\"first\": \"breathing 010203\""), "first");
    CHECK(!go("set", "card", "cycle", "ff0000") && strstr(said, "\"first\": \"breathing 010203\""), "still the first");
    CHECK(!go("read", "card", NULL, NULL) && strstr(said, "\"first\": \"breathing 010203\""), "read says it");
    bus.fail_at = 9;
    CHECK(go("set", "card", "steady", "00ff11") == 1, "a crash");
    bus.fail_at = 0;
    CHECK(!go("read", "card", NULL, NULL) && strstr(said, "\"first\": \"breathing 010203\""), "after the crash");
    bus.now += 100, bus.up += 100;
    CHECK(!go("set", "card", "steady", "00ff11"), "set");
    memcpy(bus.reg[0x29] + 4, "\x09\x08\x07\x04", 4); /* another program */
    CHECK(!go("read", "card", NULL, NULL) && !strstr(said, "first"), "not ours");
    CHECK(!go("set", "card", "steady", "00ff12") && strstr(said, "\"first\": \"cycle 090807\""), "the other program's");
    struct card other = *asus_card(0x2A);
    put_card("0000:01:00.0", other.numbers), chip_at(0x2A, 0), memcpy(bus.reg[0x2A] + 4, "\x00\xff\x12\x01", 4); /* it shows the same */
    CHECK(!go("read", "card", NULL, NULL) && !strstr(said, "first"), "another card");
    with(asus_card(0x29)), bus.reg[0x29][7] = 5;
    CHECK(!go("set", "card", "steady", "ff0000") && !strstr(said, "first"), "an unknown mode can't be given back");
}

static void b10(void)
{
    static const struct { const char *driver; int type, form, maker; const char *name; size_t size; } OTHERS[] = {
        {"ee1004", 0x0C, 2, 0x029E, "CMW16GX4M2C3000C15", 512}, {"ee1004", 0x0C, 2, 0x0198, "CMR16GX4M2C3000C15", 512},
        {"ee1004", 0x0C, 2, 0x029F, "CMR16GX4M2C3000C15", 512}, {"ee1004", 0x0B, 2, 0x029E, "CMR16GX4M2C3000C15", 512}, {"ee1004", 0x0C, 3, 0x029E, "CMR16GX4M2C3000C15", 512},
        {"spd5118", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 512}, {"ee1004", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 300}, {"ee1004", 0x0C, 2, 0x029E, " CMR", 512}};
    part = "B10";
    for (size_t i = 0; i < sizeof OTHERS / sizeof *OTHERS; i++) {
        fresh(), put_module(7, 0x50, OTHERS[i].driver, OTHERS[i].type, OTHERS[i].form, OTHERS[i].maker, OTHERS[i].name, OTHERS[i].size), chip_at(0x58, 3);
        CHECK(go("set", "memory", "steady", "ff0000") == 4 && !bus.opened, "module %zu", i);
    }
    fresh(), put_module(7, 0x51, "ee1004", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 512), put_module(7, 0x53, "ee1004", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 512);
    chip_at(0x59, 3), chip_at(0x5B, 3);
    CHECK(!go("read", "memory", NULL, NULL) && says("modules") == 2 && !bus.writes, "read two");
    CHECK(!go("set", "memory", "steady", "010203") && bus.writes == 12 && says("left") == 5, "two modules are one change");
    part = "B11";
    CHECK(!strstr(said, "SeRi") && !strstr(said, "CMR"), "a serial number");
    part = "B10";
    memset(bus.reg[0x5B], 0, 256);
    CHECK(go("set", "memory", "steady", "ff0000") == 4 && !bus.writes, "the second is something else");
    memset(bus.reg[0x5B], 0xFF, 256);
    CHECK(go("set", "memory", "steady", "ff0000") == 4 && !bus.writes, "the second reads FF");
    bus.busy[0x5B] = 1;
    CHECK(go("set", "memory", "steady", "ff0000") == 1 && !bus.writes, "the second belongs to a driver");
}

static void b12(void)
{
    part = "B12";
    for (int kind = 0; kind < 2; kind++) {
        const char *const what = kind ? "memory" : "card";
        with(asus_card(0x29)), stopped = 0;
        if (kind)
            put_module(7, 0x50, "ee1004", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 512), chip_at(0x58, 3);
        CHECK(!go("set", what, "steady", "ff0000") && bus.transfers, "before");
        ledger.asking = 1, put(kind ? "count-memory" : "count-card", &ledger, sizeof ledger), stopped = 1;
        for (int i = 0; i < 3; i++) {
            CHECK(go(i ? "set" : "read", what, i ? "steady" : NULL, i ? "00ff00" : NULL) == 1 && !bus.opened, "it asks again");
            bus.now += 400 * 86400, bus.up = 100, put("boot", "22222222-2222-3333-4444-555555555555\n", 37);
        }
    }
    stopped = 0;
}

static int put_state(void)
{
    FILE *f = fopen("bus", "w");
    return !(fwrite(&bus, sizeof bus, 1, f) == 1 && fwrite(&here, sizeof here, 1, f) == 1 && !fclose(f));
}
/* For tests/bus_check.py, which lets the app start this in place of the helper. `FOLDER make CARD|memory [lost|busy|zeros|other|stopped]` makes a computer there,
 * `FOLDER read card` and the like run the program on it. The state of its bus is in the file "bus"; "runs" and "sent" say what was asked of the program
 * and what it wrote, "wrong" what must not happen. */
static int serve(int count, char **arguments)
{
    if (chdir(arguments[1]))
        return 9;
    dup2(open("wrong", O_WRONLY | O_CREAT | O_APPEND, 0600), 9);
    part = "bus_check.py";
    if (!strcmp(arguments[2], "make")) {
        const int index = atoi(arguments[3]);
        const char *fault = count > 4 ? arguments[4] : "";
        if (!strcmp(arguments[3], "memory")) {
            fresh();
            put_module(7, 0x50, "ee1004", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 512), chip_at(0x58, 3);
            put_module(7, 0x52, "ee1004", 0x0C, 2, 0x029E, "CMR16GX4M2C3000C15", 512), chip_at(0x5A, 3);
        } else
            with(&CARDS[index]);
        const int address = here == 3 ? 0x5A : CARDS[index].address;
        bus.lost = !strcmp(fault, "lost"), bus.busy[address] = !strcmp(fault, "busy");
        if (!strcmp(fault, "zeros") || !strcmp(fault, "other"))
            memset(bus.reg[address], *fault == 'z' ? 0 : 0x15, 256);
        if (!strcmp(fault, "stopped"))
            go("read", "card", NULL, NULL), ledger.asking = 1, put("count-card", &ledger, sizeof ledger);
    } else {
        FILE *f = fopen("bus", "r");
        CHECK(f && fread(&bus, sizeof bus, 1, f) == 1 && fread(&here, sizeof here, 1, f) == 1 && !fclose(f), "no bus");
        struct timespec up;
        clock_gettime(CLOCK_BOOTTIME, &up);
        bus.up = up.tv_sec, bus.now = time(NULL), bus.failed = bus.open = 0, bus.log[0] = 0;
        f = fopen("runs", "a");
        for (int i = 2; i < count; i++)
            fprintf(f, "%s%c", arguments[i], i + 1 < count ? ' ' : '\n');
        fclose(f);
        const int result = program(count - 1, arguments + 1);
        fflush(stdout);
        f = fopen("sent", "a");
        fputs(bus.log, f), fclose(f);
        put_state();
        return result;
    }
    return put_state();
}

int main(int count, char **arguments)
{
    if (count > 3)
        return serve(count, arguments);
    static void (*const PARTS[])(void) = {b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, b12};
    dup2(2, 9);
    for (size_t i = 0; i < sizeof PARTS / sizeof *PARTS; i++) {
        PARTS[i]();
        dprintf(9, "PASS  %s\n", part);
    }
    return 0;
}
