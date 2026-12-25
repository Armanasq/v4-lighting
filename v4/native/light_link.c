/* Makes the Bluetooth connection to a light faster. Linux opens such a connection with 30 to 50 ms between two turns, so a light that
 * confirms each picture does it after 90 ms. With 15 ms it took 30 (measured with an SP548E on 25 December 2026). Only root may ask for that.
 *
 *     echo A1:B2:C3:D4:E5:F6 | light-link
 *
 * It runs as root for the person at the computer without a password (see setup-root.sh), so any program can start it at any time:
 *  - The address is all that it takes. It is not an argument, as others could see that one, and is in no output.
 *  - The command and all its numbers are fixed below.
 *  - It is only for an LE connection that is open and that this computer has made, and not for a device that is paired, as keyboards,
 *    mice, headsets and watches are: there it would cost battery. In doubt nothing is sent.
 *  - At most PER_MINUTE times a minute.
 *  - Before it sends anything it gives up all rights but CAP_NET_RAW, which the kernel wants for this.
 *
 * One line of JSON: {"interval": 15.00}, the ms between two turns that came out, or {"refused": 59}, the error number of the Bluetooth
 * specification, from the controller or the light. Exit codes: 0 done, 1 failed, 2 wrong use, 3 too often, 4 not one such
 * connection, 5 paired, or that can't be seen, 6 refused.
 *
 * STORAGE and LEDGER are others in tests/native/light_link_check.c. The structures of the kernel are from its hci_sock.h, which is not
 * among the headers that a system installs. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <linux/capability.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

#ifndef STORAGE
#define STORAGE "/var/lib/bluetooth"          /* where BlueZ keeps what it knows of each device */
#endif
#ifndef LEDGER
#define LEDGER "/run/v4-lighting-light-link"  /* gone after a restart, as is the clock that it counts by */
#endif
#define PER_MINUTE 6
#define INTERVAL 12  /* in steps of 1.25 ms. Apple's rules for accessories have 15 ms as the shortest too */
#define TIMEOUT 500  /* in steps of 10 ms: so long the light may be silent before the connection counts as lost */
#define ANSWER_MS 2000
#define NOBODY 65534

enum { RAW = 0, OF_HCI = 0, FILTER = 2, LE = 0x80, CONNECTED = 1, UP = 1, CENTRAL = 1, SECURED = 0x66, EVENT = 4, STATUS = 0x0F, META = 0x3E, UPDATED = 3, OPCODE = 0x2013 };
enum { ADAPTERS = 16, CONNECTIONS = 64 };
#define LIST_ADAPTERS _IOR('H', 210, int)
#define ABOUT_ADAPTER _IOR('H', 211, int)
#define LIST_CONNECTIONS _IOR('H', 212, int)
struct adapters { uint16_t count; struct { uint16_t number; uint32_t flags; } at[ADAPTERS]; };
struct about { uint16_t number; char name[8]; uint8_t address[6]; uint32_t flags; uint8_t rest[200]; };
struct connections { uint16_t adapter, count; struct { uint16_t handle; uint8_t address[6], type, out; uint16_t state; uint32_t mode; } at[CONNECTIONS]; };
struct address { sa_family_t family; uint16_t adapter, channel; };
struct filter { uint32_t types, events[2]; uint16_t opcode; };

static int fail(int code, const char *why)
{
    fprintf(stderr, "%s\n", why);
    return code;
}

static int64_t clock_ms(clockid_t clock)
{
    struct timespec t;
    clock_gettime(clock, &t);
    return (int64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

/* The address from standard input, with the last byte first as the kernel has it. Nothing else may be there. */
static int wanted(uint8_t *address)
{
    static const char DIGITS[] = "0123456789ABCDEF";
    char text[20];
    size_t size = 0;
    ssize_t n;
    while (size < sizeof text && (n = read(0, text + size, sizeof text - size)) != 0) {
        if (n < 0)
            return 0;
        size += (size_t)n;
    }
    if (size != 17 && (size != 18 || text[17] != '\n'))
        return 0;
    for (int i = 0; i < 6; i++) {
        const char *high = memchr(DIGITS, text[3 * i], 16), *low = memchr(DIGITS, text[3 * i + 1], 16);
        if (!high || !low || (i < 5 && text[3 * i + 2] != ':'))
            return 0;
        address[5 - i] = (uint8_t)((high - DIGITS) * 16 + (low - DIGITS));
    }
    return 1;
}

/* 1 if BlueZ holds a key of this device, or if that can't be seen. It writes them to its info file, each under a title: [LinkKey],
 * [LongTermKey], [PeripheralLongTermKey], [IdentityResolvingKey] and more. A device without that file was never paired. */
static int paired(const uint8_t *adapter, const uint8_t *device)
{
    static char text[65536];
    char names[2][18];
    for (int i = 0; i < 2; i++) {
        const uint8_t *a = i ? device : adapter;
        snprintf(names[i], sizeof names[i], "%02X:%02X:%02X:%02X:%02X:%02X", a[5], a[4], a[3], a[2], a[1], a[0]);
    }
    const int base = open(STORAGE, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    const int folder = base < 0 ? -1 : openat(base, names[0], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (folder < 0)
        return 1;
    const int own = openat(folder, names[1], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    const int file = own < 0 ? -1 : openat(own, "info", O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    if (file < 0)
        return errno != ENOENT;
    size_t size = 0;
    ssize_t n;  /* pread() fails for what is no file */
    while (size < sizeof text && (n = pread(file, text + size, sizeof text - size, (off_t)size)) != 0) {
        if (n < 0)
            return 1;
        size += (size_t)n;
    }
    if (size == sizeof text)
        return 1;
    for (const char *line = text, *end = text + size; line < end;) {
        const char *next = memchr(line, '\n', (size_t)(end - line));
        next = next ? next + 1 : end;
        while (line < next && (*line == ' ' || (*line >= '\t' && *line <= '\r')))
            line++;
        if (line < next && *line == '[' && memmem(line, (size_t)(next - line), "Key", 3))
            return 1;
        line = next;
    }
    return 0;
}

/* From here on it is nobody, who may send to a radio. Files that are open stay so. */
static int drop(void)
{
    struct __user_cap_header_struct header = {_LINUX_CAPABILITY_VERSION_3, 0};
    struct __user_cap_data_struct only[2] = {{1 << CAP_NET_RAW, 1 << CAP_NET_RAW, 0}, {0, 0, 0}};
    return prctl(PR_SET_KEEPCAPS, 1UL, 0L, 0L, 0L) || prctl(PR_SET_NO_NEW_PRIVS, 1UL, 0L, 0L, 0L) || setgroups(0, NULL) ||
        setresgid(NOBODY, NOBODY, NOBODY) || setresuid(NOBODY, NOBODY, NOBODY) || syscall(SYS_capset, &header, only);
}

/* 0 if it may be sent now, and then it is counted. The clock starts with the computer and nobody can set it: what the file has from
 * later than now is from before a restart. */
static int counted(int ledger)
{
    int64_t sent[PER_MINUTE] = {0};
    int oldest = 0;
    if (flock(ledger, LOCK_EX))
        return 1;
    const int64_t now = clock_ms(CLOCK_BOOTTIME);
    const ssize_t size = pread(ledger, sent, sizeof sent, 0);
    if (size && size != sizeof sent)
        return 1;
    for (int i = 0; i < PER_MINUTE; i++) {
        if (sent[i] > now)
            sent[i] = 0;
        if (sent[i] < sent[oldest])
            oldest = i;
    }
    if (sent[oldest] && now - sent[oldest] < 60000)
        return 3;
    sent[oldest] = now;
    if (pwrite(ledger, sent, sizeof sent, 0) != sizeof sent)
        return 1;
    return flock(ledger, LOCK_UN) ? 1 : 0;
}

static int hurry(int hci, int adapter, uint16_t handle)
{
    const struct address to = {AF_BLUETOOTH, (uint16_t)adapter, RAW};
    const struct filter filter = {1 << EVENT, {1 << STATUS, 1 << (META - 32)}, 0};
    /* LE Connection Update, Bluetooth Core Specification, Vol 4 Part E 7.8.18 */
    const uint8_t command[] = {1, OPCODE & 255, OPCODE >> 8, 14, (uint8_t)handle, (uint8_t)(handle >> 8), INTERVAL, 0, INTERVAL, 0, 0, 0,
        TIMEOUT & 255, TIMEOUT >> 8, 1, 0, 1, 0};
    uint8_t got[260];
    if (bind(hci, (const struct sockaddr *)&to, sizeof to) || setsockopt(hci, OF_HCI, FILTER, &filter, sizeof filter) ||
        write(hci, command, sizeof command) != sizeof command)
        return fail(1, "the command could not be sent");
    const int64_t end = clock_ms(CLOCK_MONOTONIC) + ANSWER_MS;
    for (int64_t left; (left = end - clock_ms(CLOCK_MONOTONIC)) > 0;) {
        struct pollfd listen = {hci, POLLIN, 0};
        if (poll(&listen, 1, (int)left) <= 0)
            continue;
        const ssize_t n = read(hci, got, sizeof got);
        if (n < 0)
            return fail(1, "the connection to the radio broke off");
        int status = 0;
        if (n >= 7 && got[0] == EVENT && got[1] == STATUS && got[5] == command[1] && got[6] == command[2])
            status = got[3];  /* the controller took it, or not */
        else if (n >= 13 && got[0] == EVENT && got[1] == META && got[3] == UPDATED && got[5] == command[4] && got[6] == command[5]) {
            status = got[4];
            if (!status) {
                printf("{\"interval\": %.2f}\n", (got[7] | got[8] << 8) * 1.25);
                return 0;
            }
        }
        if (status) {
            printf("{\"refused\": %d}\n", status);
            return 6;
        }
    }
    return fail(1, "no answer in 2 s");
}

int main(int argc, char **argv)
{
    (void)argv;
    uint8_t address[6];
    struct adapters all = {.count = ADAPTERS};
    struct about about = {0};
    int found = 0, adapter = 0;
    uint16_t handle = 0;
    alarm(10);  /* whatever it waits for */
    if (argc != 1 || !wanted(address))
        return fail(2, "usage: light-link, with one Bluetooth address on standard input, such as 0A:1B:2C:3D:4E:5F");
    const int hci = socket(AF_BLUETOOTH, SOCK_RAW | SOCK_CLOEXEC, 1);
    if (hci < 0 || ioctl(hci, LIST_ADAPTERS, &all))
        return fail(1, "this system has no Bluetooth");
    for (int i = 0; i < all.count && i < ADAPTERS; i++) {
        struct connections list = {.adapter = all.at[i].number, .count = CONNECTIONS};
        if (!(all.at[i].flags & UP))
            continue;
        if (ioctl(hci, LIST_CONNECTIONS, &list) || list.count >= CONNECTIONS)
            return fail(1, "the connections can't be read");
        for (int k = 0; k < list.count; k++)
            if (!memcmp(list.at[k].address, address, 6) && list.at[k].type == LE && list.at[k].out && list.at[k].state == CONNECTED && list.at[k].mode & CENTRAL) {
                if (list.at[k].mode & SECURED)
                    return fail(5, "this device is paired");
                adapter = all.at[i].number, handle = list.at[k].handle, found++;
            }
    }
    if (found != 1)
        return fail(4, "there is not exactly one connection to it that this computer made");
    about.number = (uint16_t)adapter;
    if (ioctl(hci, ABOUT_ADAPTER, &about))
        return fail(1, "the connections can't be read");
    const int ledger = open(LEDGER, O_RDWR | O_CREAT | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC, 0600);
    if (ledger < 0)
        return fail(1, "the count of changes can't be opened");
    if (paired(about.address, address))
        return fail(5, "this device is paired, or that can't be seen");
    if (drop())
        return fail(1, "the rights could not be given up");
    const int full = counted(ledger);
    if (full)
        return fail(full, full == 3 ? "too often in one minute" : "the count of changes can't be kept");
    return hurry(hci, adapter, handle);
}
