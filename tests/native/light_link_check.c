/* Runs v4/native/light_link.c, the root helper, on a simulated Bluetooth radio. Run it with tests/native/light_link_check.sh, in an
 * empty folder: STORAGE is ./bluetooth and LEDGER is ./ledger there. Every call that could reach a radio ends in this file.
 *
 * Pass criteria, written before the program:
 *  S1  the bytes of the one command are those worked out by hand from the Bluetooth Core Specification, Vol 4 Part E 7.8.18 and 5.4.1:
 *        01           an HCI command
 *        13 20        opcode: group 0x08 (LE) << 10 | command 0x0013 = 0x2013, the low byte first, as all numbers here
 *        0E           14 bytes follow
 *        hh hh        the connection's handle
 *        0C 00 0C 00  interval from 12 to 12, in steps of 1.25 ms: 15 ms
 *        00 00        latency 0
 *        F4 01        timeout 500, in steps of 10 ms: 5 s
 *        01 00 01 00  length of an event from 1 to 1, in steps of .625 ms: what hcitool sent when it was measured on a real one
 *      It goes to the adapter that has the connection. The interval that came out is printed, exit code 0
 *  S2  refused, with the right exit code and no byte sent: no connection to this address (4), one that is not LE (4), one that the
 *      other side made (4), where we are the peripheral (4), that is still being made (4), on an adapter that is down (4), on two
 *      adapters at once (4), a list that may be cut off (1), encrypted or authenticated (5)
 *  S3  paired: each of the groups that BlueZ 5.64 writes for a key, also with spaces before it, is refused with 5. So is an info file that
 *      is a link, a folder, a pipe, too long or unreadable, a device's folder that is a link, and an adapter's folder that is missing.
 *      A name such as "Key]" is no key. A device without a folder was never paired
 *  S4  a hostile standard input: empty, too short, too long, lower case, "..", a slash, a zero byte, more after the line, two addresses:
 *      2, and no socket and no file is opened. So for any argument. One that never ends is over in time, by the alarm
 *  S5  at most 6 commands in any 60 s over an hour of a caller that never stops, though each call is a new program. 6 are reached. A count from before
 *      a restart doesn't stop anybody. A count that is damaged, a link, or can't be saved: 1, nothing sent
 *  S6  a radio that never answers: 1, after 2 s and not later, though it sends a thousand other messages. A refusal by the controller, or by the
 *      light: 6, with its number. An update of another connection is not taken for ours
 *  S7  all rights but CAP_NET_RAW are gone before the command is sent, and never before the info file was read. If one step of that fails: 1, nothing sent
 *  S8  no output has an address, in any of the runs above, nor any part of it */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/capability.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <grp.h>

#define LAMP "A1:B2:C3:D4:E5:F6"
#define OTHER "11:22:33:44:55:66"
static const uint8_t LAMP_[6] = {0xF6, 0xE5, 0xD4, 0xC3, 0xB2, 0xA1}, OTHER_[6] = {0x66, 0x55, 0x44, 0x33, 0x22, 0x11}; /* the last byte first */

struct link { int adapter; const uint8_t *address; uint16_t handle; uint8_t type, out; uint16_t state; uint32_t mode; };
enum { ANSWERS, SILENT, NOISY, CONTROLLER_REFUSES, LIGHT_REFUSES, ANOTHER_FIRST };
static struct {
    int adapters, down;          /* how many there are, and which of them is off, from 1 */
    struct link links[80];
    int count, behaves;
    int64_t boot, mono;          /* clocks, in ms */
    int rights_fail, disk_full;  /* the number of the step that fails */
    /* what the program did */
    int socket, bound, filtered, sent, step, dropped, info_read, info_after, waited;
    uint8_t bytes[64];
    size_t size;
    int reads;
} hci;

static const char *part = "";
static long runs;
static char said[4000];
static int input[2], report = 2;  /* the program gets another standard error */
#define CHECK(ok, ...) do { if (!(ok)) { dprintf(report, "FAIL  %s, run %ld: ", part, runs); dprintf(report, __VA_ARGS__); dprintf(report, "; it said %s\n", said); _exit(1); } } while (0)

static int fake_socket(int family, int type, int protocol)
{
    CHECK(family == 31 && type == (SOCK_RAW | SOCK_CLOEXEC) && protocol == 1, "a socket of %d %d %d", family, type, protocol);
    hci.socket++;
    return 77;
}
static int fake_ioctl(int fd, unsigned long request, void *data)
{
    CHECK(fd == 77, "ioctl on %d", fd);
    uint8_t *d = data;
    uint16_t number = (uint16_t)(d[0] | d[1] << 8);
    if (request == 0x800448d2) { /* HCIGETDEVLIST: count, then number and flags of each */
        CHECK(number >= 1 && number <= 1024, "a list of %d adapters", number);
        d[0] = (uint8_t)hci.adapters, d[1] = 0;
        for (int i = 0; i < hci.adapters; i++) {
            uint8_t *a = d + 4 + 8 * i;
            memset(a, 0, 8);
            a[0] = (uint8_t)i, a[4] = i + 1 == hci.down ? 0x04 : 0x05;
        }
        return 0;
    }
    if (request == 0x800448d3) { /* HCIGETDEVINFO: the address is at 10 */
        CHECK(number < hci.adapters, "asked for adapter %d", number);
        memset(d, 0, 92);
        d[0] = (uint8_t)number;
        memset(d + 10, 0xA0 + number, 6);
        return 0;
    }
    CHECK(request == 0x800448d4, "ioctl %lx", request); /* HCIGETCONNLIST: adapter, count, then 16 bytes for each */
    const int most = d[2] | d[3] << 8;
    int n = 0;
    CHECK(most >= 1 && most <= 512, "a list of %d connections", most);
    for (int i = 0; i < hci.count && n < most; i++)
        if (hci.links[i].adapter == number) {
            const struct link *l = &hci.links[i];
            uint8_t *c = d + 4 + 16 * n++;
            memset(c, 0, 16);
            c[0] = (uint8_t)l->handle, c[1] = (uint8_t)(l->handle >> 8);
            memcpy(c + 2, l->address, 6);
            c[8] = l->type, c[9] = l->out, c[10] = (uint8_t)l->state;
            memcpy(c + 12, &l->mode, 4);
        }
    d[2] = (uint8_t)n, d[3] = 0;
    return 0;
}
static int fake_bind(int fd, const void *address, socklen_t size)
{
    const uint16_t *a = address;
    CHECK(fd == 77 && size == 6 && a[0] == 31 && a[2] == 0, "bind of %d bytes", (int)size);
    hci.bound = a[1] + 1;
    return 0;
}
static int fake_setsockopt(int fd, int level, int option, const void *value, socklen_t size)
{
    const uint32_t *v = value;
    CHECK(fd == 77 && level == 0 && option == 2 && size >= 14, "option %d %d of %d bytes", level, option, (int)size);
    CHECK(v[0] == 1 << 4 && v[1] == 1 << 0x0F && v[2] == 1 << (0x3E - 32), "a filter of %x %x %x", v[0], v[1], v[2]);
    hci.filtered = 1;
    return 0;
}
static ssize_t fake_write(int fd, const void *data, size_t size)
{
    if (fd != 77)
        return write(fd, data, size);
    CHECK(hci.bound && hci.filtered && size <= sizeof hci.bytes, "sent before it listens");
    CHECK(hci.dropped, "sent with the rights of root");
    memcpy(hci.bytes, data, hci.size = size);
    hci.sent++;
    return (ssize_t)size;
}
static ssize_t fake_read(int fd, void *data, size_t size)
{
    if (fd != 77)
        return read(fd, data, size);
    uint8_t *d = data;
    const uint8_t status[] = {4, 0x0F, 4, hci.behaves == CONTROLLER_REFUSES ? 0x11 : 0, 1, 0x13, 0x20};
    uint8_t done[] = {4, 0x3E, 10, 3, hci.behaves == LIGHT_REFUSES ? 0x3B : 0, hci.bytes[4], hci.bytes[5], hci.bytes[6], hci.bytes[7], 0, 0, 0xF4, 1};
    const uint8_t advert[] = {4, 0x3E, 12, 2, 1, 0, 0, 1, 2, 3, 4, 5, 6, 0, 0xC0};
    CHECK(size >= 260, "room for %zu bytes only", size);
    if (hci.behaves == NOISY)
        return memcpy(d, advert, sizeof advert), sizeof advert;
    if (++hci.reads == 1)
        return memcpy(d, status, sizeof status), sizeof status;
    if (hci.behaves == ANOTHER_FIRST && hci.reads == 2)
        done[5] ^= 1, done[7] = 40;
    return memcpy(d, done, sizeof done), sizeof done;
}
static int fake_poll(struct pollfd *p, nfds_t n, int timeout)
{
    CHECK(n == 1 && p->fd == 77 && p->events == POLLIN && timeout >= 0 && timeout <= 2000, "a wait of %d ms", timeout);
    CHECK(hci.waited < 5000, "it waits on and on");
    const int quiet = hci.behaves == SILENT || (hci.behaves == CONTROLLER_REFUSES && hci.reads);
    const int takes = quiet ? timeout : 2;
    hci.mono += takes, hci.boot += takes, hci.waited += takes;
    p->revents = quiet ? 0 : POLLIN;
    return !quiet;
}
static int fake_clock(clockid_t clock, struct timespec *t)
{
    CHECK(clock == CLOCK_BOOTTIME || clock == CLOCK_MONOTONIC, "clock %d", (int)clock);
    const int64_t ms = clock == CLOCK_BOOTTIME ? hci.boot : hci.mono;
    *t = (struct timespec){ms / 1000, ms % 1000 * 1000000};
    return 0;
}
static ssize_t fake_pwrite(int fd, const void *data, size_t size, off_t at) { return hci.disk_full ? (errno = ENOSPC, -1) : pwrite(fd, data, size, at); }
static int fake_openat(int folder, const char *path, int flags, ...)
{
    const int fd = openat(folder, path, flags);
    CHECK(flags & O_NOFOLLOW && flags & O_CLOEXEC && !(flags & (O_CREAT | O_WRONLY | O_RDWR)), "openat with %x", flags);
    CHECK(!hci.dropped, "%s is opened without the rights for it", path);
    hci.info_read |= !strcmp(path, "info");
    return fd;
}

/* The rights are only noted down here. That they are really gone is checked as root in a container: see "rights" below. */
static int real;
static int step(int which)
{
    hci.step++;
    CHECK(which == hci.step, "rights: step %d came as number %d", which, hci.step);
    return hci.rights_fail == which ? (errno = EPERM, -1) : 0;
}
static int fake_prctl(int option, unsigned long value, long a, long b, long c)
{
    CHECK(value == 1 && !a && !b && !c && (option == PR_SET_KEEPCAPS || option == PR_SET_NO_NEW_PRIVS), "prctl %d", option);
    return real ? prctl(option, value, a, b, c) : step(option == PR_SET_KEEPCAPS ? 1 : 2);
}
static int fake_setgroups(size_t n, const gid_t *list) { CHECK(!n, "groups"); return real ? setgroups(n, list) : step(3); }
static int fake_setresgid(gid_t a, gid_t b, gid_t c) { CHECK(a == 65534 && b == a && c == a, "group"); return real ? setresgid(a, b, c) : step(4); }
static int fake_setresuid(uid_t a, uid_t b, uid_t c) { CHECK(a == 65534 && b == a && c == a, "user"); return real ? setresuid(a, b, c) : step(5); }
static long fake_syscall(long number, struct __user_cap_header_struct *h, struct __user_cap_data_struct *d)
{
    CHECK(number == SYS_capset && h->version == _LINUX_CAPABILITY_VERSION_3 && !h->pid, "syscall %ld", number);
    CHECK(d[0].effective == 1 << 13 && d[0].permitted == 1 << 13 && !d[0].inheritable && !d[1].effective && !d[1].permitted && !d[1].inheritable, "capabilities %x", d[0].permitted);
    if (real)
        return syscall(number, h, d);
    const int failed = step(6);
    hci.dropped = !failed;
    return failed;
}

#define main program
#define STORAGE "bluetooth"
#define LEDGER "ledger"
#define socket(f, t, p) fake_socket(f, t, p)
#define ioctl(fd, request, data) fake_ioctl(fd, request, data)
#define bind(fd, a, s) fake_bind(fd, a, s)
#define setsockopt(fd, l, o, v, s) fake_setsockopt(fd, l, o, v, s)
#define write(fd, d, s) fake_write(fd, d, s)
#define read(fd, d, s) fake_read(fd, d, s)
#define poll(p, n, t) fake_poll(p, n, t)
#define clock_gettime(c, t) fake_clock(c, t)
#define pwrite(fd, d, s, at) fake_pwrite(fd, d, s, at)
#define openat(...) fake_openat(__VA_ARGS__)
#define prctl(...) fake_prctl(__VA_ARGS__)
#define setgroups(n, l) fake_setgroups(n, l)
#define setresgid(a, b, c) fake_setresgid(a, b, c)
#define setresuid(a, b, c) fake_setresuid(a, b, c)
#define syscall(...) fake_syscall(__VA_ARGS__)
#ifndef PROGRAM
#define PROGRAM "../../v4/native/light_link.c"
#endif
#include PROGRAM
#undef main
#undef socket
#undef ioctl
#undef bind
#undef setsockopt
#undef write
#undef read
#undef poll
#undef clock_gettime
#undef pwrite
#undef openat
#undef prctl
#undef setgroups
#undef setresgid
#undef setresuid
#undef syscall

/* One run as a program of its own would be: only the files and the clocks go on. */
static int go_with(const char *text, size_t size, char *argument)
{
    char *arguments[] = {"light-link", argument, NULL};
    runs++;
    hci.socket = hci.bound = hci.filtered = hci.sent = hci.step = hci.dropped = hci.info_read = hci.waited = hci.reads = 0;
    CHECK(!pipe(input) && write(input[1], text, size) == (ssize_t)size && !close(input[1]) && dup2(input[0], 0) == 0 && !close(input[0]), "no pipe");
    fflush(stderr);
    report = dup(2);
    CHECK(freopen("out", "w+", stdout) && dup2(1, 2) == 2, "no file");
    const int result = program(argument ? 2 : 1, arguments);
    alarm(0);
    fflush(stdout), fflush(stderr);
    dup2(report, 2), report = 2;
    for (int fd = 3; fd < 20; fd++)
        close(fd);  /* as when a program ends */
    const int file = open("out", O_RDONLY | O_CLOEXEC);
    const ssize_t n = read(file, said, sizeof said - 1);
    close(file);
    said[n > 0 ? n : 0] = 0;
    CHECK(n > 0 && strchr(said, '\n') == said + n - 1, "not one line"); /* S8 */
    CHECK(!strcasestr(said, "a1:") && !strcasestr(said, "b2") && !strcasestr(said, "e5") && !strcasestr(said, "a0a0") && !strstr(said, "A0:"), "an address");
    CHECK(hci.sent <= 1, "sent %d times", hci.sent);
    CHECK(!hci.sent || (!result || result == 1 || result == 6), "sent, and %d", result);
    return result;
}
static int go(void) { return go_with(LAMP, strlen(LAMP), NULL); }
static void put(const char *path, const char *text)
{
    FILE *f = fopen(path, "w");
    CHECK(f && (fputs(text, f), !fclose(f)), "%s", path);
}
#define INFO "bluetooth/A0:A0:A0:A0:A0:A0/" LAMP "/info"
#define INFO2 "bluetooth/A1:A1:A1:A1:A1:A1/" LAMP "/info"
static const char *const LIGHT = "[General]\nName=SP548E\nAddressType=public\nSupportedTechnologies=LE;\nTrusted=false\nBlocked=false\nServices=0000ffe0-0000-1000-8000-00805f9b34fb;\n";
static void fresh(void)
{
    CHECK(!system("rm -rf bluetooth ledger; mkdir -p bluetooth/A0:A0:A0:A0:A0:A0/" LAMP " bluetooth/A1:A1:A1:A1:A1:A1/" LAMP), "no folder");
    memset(&hci, 0, sizeof hci);
    hci.adapters = 1, hci.boot = 100000, hci.mono = 5000;
    hci.links[0] = (struct link){0, OTHER_, 3, 0x80, 1, 1, 1};
    hci.links[1] = (struct link){0, LAMP_, 0x0E41, 0x80, 1, 1, 1};
    hci.count = 2;
    put(INFO, LIGHT), put(INFO2, LIGHT);
}
#define REFUSED(code, what) do { const int is = go(); CHECK(is == (code) && !hci.sent, "%s: %d, sent %d", what, is, hci.sent); } while (0)

static void bytes(void)
{
    static const uint8_t WANTED[] = {0x01, 0x13, 0x20, 0x0E, 0x41, 0x0E, 0x0C, 0x00, 0x0C, 0x00, 0x00, 0x00, 0xF4, 0x01, 0x01, 0x00, 0x01, 0x00};
    fresh();
    CHECK(!go() && hci.sent == 1 && hci.bound == 1, "no command");
    CHECK(hci.size == sizeof WANTED && !memcmp(hci.bytes, WANTED, sizeof WANTED), "other bytes");
    CHECK(!strcmp(said, "{\"interval\": 15.00}\n"), "other words");
    fresh();
    hci.adapters = 2, hci.links[1].adapter = 1;
    CHECK(!go() && hci.bound == 2 && !memcmp(hci.bytes, WANTED, sizeof WANTED), "the second adapter");
    CHECK(go_with(LAMP "\n", 18, NULL) == 0 && hci.sent == 1, "with the end of the line");
}
static void which(void)
{
    fresh(), hci.count = 1; REFUSED(4, "not connected");
    fresh(), hci.adapters = 0; REFUSED(4, "no adapter");
    fresh(), hci.links[1].type = 0x01; REFUSED(4, "not LE");
    fresh(), hci.links[1].out = 0; REFUSED(4, "made by the other side");
    fresh(), hci.links[1].mode = 0; REFUSED(4, "we are the peripheral");
    fresh(), hci.links[1].state = 5; REFUSED(4, "still being made");
    fresh(), hci.down = 1; REFUSED(4, "the adapter is down");
    fresh(), hci.adapters = 2, hci.count = 3, hci.links[2] = hci.links[1], hci.links[2].adapter = 1; REFUSED(4, "on two adapters");
    fresh(), hci.count = 3, hci.links[2] = hci.links[1], hci.links[2].handle = 9; REFUSED(4, "twice on one");
    fresh();
    for (int i = 2; i < 80; i++)
        hci.links[i] = hci.links[0], hci.links[i].handle = (uint16_t)(100 + i);
    hci.count = 80; REFUSED(1, "a list that may be cut off");
    for (int bit = 1; bit < 7; bit++)
        if (bit != 3 && bit != 4)
            { fresh(), hci.links[1].mode |= 1u << bit; REFUSED(5, "secured"); }
    fresh(), hci.adapters = 2, hci.down = 2, hci.count = 3, hci.links[2] = hci.links[1], hci.links[2].adapter = 1;
    CHECK(!go() && hci.bound == 1, "beside an adapter that is down");
}
static void keys(void)
{
    static const char *const KEYS[] = {"LinkKey", "LongTermKey", "PeripheralLongTermKey", "SlaveLongTermKey", "IdentityResolvingKey", "LocalSignatureKey", "RemoteSignatureKey"};
    char text[70000];
    for (size_t i = 0; i < sizeof KEYS / sizeof *KEYS; i++)
        for (int form = 0; form < 4; form++) {
            fresh();
            snprintf(text, sizeof text, form == 0 ? "%s\n[%s]\nKey=00\n" : form == 1 ? "%s\n \t[%s]\nKey=00\n" : form == 2 ? "%s\r\n[%s] \r\nKey=00\r\n" : "%s\n[%s]", LIGHT, KEYS[i]);
            put(INFO, text);
            REFUSED(5, KEYS[i]);
        }
    fresh(), snprintf(text, sizeof text, "%sAlias=[LinkKey]\nIcon=Key]\n", LIGHT), put(INFO, text);
    CHECK(!go(), "a name is not a key");
    fresh(), remove(INFO); CHECK(!symlink("../../../light", INFO), "link"); put("light", LIGHT); REFUSED(5, "a link");
    fresh(), remove(INFO), mkdir(INFO, 0700); REFUSED(5, "a folder");
    fresh(), remove(INFO), mkfifo(INFO, 0600); REFUSED(5, "a pipe");
    fresh(), memset(text, '#', sizeof text), text[sizeof text - 1] = 0, put(INFO, text); REFUSED(5, "too long");
    fresh(), chmod(INFO, 0); if (geteuid()) REFUSED(5, "unreadable");
    fresh(); CHECK(!system("mv bluetooth/A0:A0:A0:A0:A0:A0/" LAMP " bluetooth/x; ln -s ../x bluetooth/A0:A0:A0:A0:A0:A0/" LAMP), "mv"); REFUSED(5, "a folder that is a link");
    fresh(); CHECK(!system("rm -r bluetooth/A0*"), "rm"); REFUSED(5, "no folder of the adapter");
    fresh(); CHECK(!system("rm -r bluetooth"), "rm"); REFUSED(5, "no folder at all");
    fresh(), put(INFO, "[LinkKey]\n"), hci.adapters = 2, hci.links[1].adapter = 1;
    CHECK(!go() && hci.info_read, "paired with the other adapter only");
    fresh(), remove(INFO); CHECK(!go(), "without the file");
    fresh(); CHECK(!system("rm -r bluetooth/A0*/*"), "rm"); CHECK(!go(), "without the folder");
}
static void hostile(void)
{
    static const struct { const char *text; size_t size; } BAD[] = {
        {"", 0}, {"\n", 1}, {"A1:B2:C3:D4:E5:F", 16}, {LAMP "0", 18}, {LAMP "\n\n", 19}, {LAMP "\n" LAMP, 35}, {"a1:b2:c3:d4:e5:f6", 17},
        {"../../../../etc/x", 17}, {"A1:B2:C3:D4:E5/F6", 17}, {"A1:B2:C3:D4:E5:\0" "6", 17}, {LAMP "\0", 18}, {"A1-B2-C3-D4-E5-F6", 17}, {" " LAMP, 18},
        {"G1:B2:C3:D4:E5:F6", 17}, {"A1:B2:C3:D4:E5:F6\r", 18}, {"%n:%s:%n:%s:%n:%s", 17}, {"\xff\xfe:B2:C3:D4:E5:F6", 17}};
    char big[5000];
    memset(big, 'A', sizeof big);
    fresh();
    for (size_t i = 0; i < sizeof BAD / sizeof *BAD; i++)
        CHECK(go_with(BAD[i].text, BAD[i].size, NULL) == 2 && !hci.socket && access("ledger", F_OK), "input %zu", i);
    CHECK(go_with(big, sizeof big, NULL) == 2 && !hci.socket, "5000 bytes");
    for (int i = 0; i < 3; i++)
        CHECK(go_with(LAMP, 17, (char *[]){"", LAMP, "--help"}[i]) == 2 && !hci.socket && access("ledger", F_OK), "argument %d", i);
    CHECK(!pipe(input), "pipe");
    const pid_t child = fork();
    if (!child) {
        dup2(input[0], 0);
        _exit(program(1, (char *[]){"light-link", NULL}));
    }
    int state;
    struct timespec from, to;
    clock_gettime(CLOCK_MONOTONIC, &from);
    CHECK(waitpid(child, &state, 0) == child, "wait");
    clock_gettime(CLOCK_MONOTONIC, &to);
    CHECK(WIFSIGNALED(state) && WTERMSIG(state) == SIGALRM && to.tv_sec - from.tv_sec <= 20, "no end: %x", state);
    close(input[0]), close(input[1]);
}
static void limit(void)
{
    static int64_t sent[5500];
    int n = 0, most = 0;
    fresh();
    for (; hci.boot < 3700000; hci.boot += 700) {
        const int result = go();
        CHECK(result == (hci.sent ? 0 : 3), "%d with %d", result, hci.sent);
        if (hci.sent)
            sent[n++] = hci.boot;
    }
    CHECK(n < 5000, "never refused");
    for (int i = 0; i < n; i++) {
        int near = 0;
        for (int k = i; k < n && sent[k] - sent[i] < 60000; k++)
            near++;
        most = near > most ? near : most;
    }
    CHECK(most == 6, "%d in a minute", most);
    CHECK(n >= 330 && n <= 366, "%d in an hour", n);
    hci.boot = 9000;
    CHECK(!go(), "after a restart");
    fresh(), put("ledger", "x"); REFUSED(1, "a damaged count");
    fresh(), put("other", ""); CHECK(!symlink("other", "ledger"), "link"); REFUSED(1, "a count that is a link");
    fresh(), hci.disk_full = 1; REFUSED(1, "a count that can't be saved");
    fresh(); CHECK(!mkfifo("ledger", 0600), "pipe"); REFUSED(1, "a count that is a pipe");
    fresh(), umask(0); CHECK(!go(), "first"); umask(022);
    struct stat s;
    CHECK(!stat("ledger", &s) && (s.st_mode & 0777) == 0600, "others can open the count");
}
static void answers(void)
{
    fresh(), hci.behaves = SILENT;
    CHECK(go() == 1 && hci.sent == 1 && hci.waited >= 1990 && hci.waited <= 2000, "silent: %d ms", hci.waited);
    fresh(), hci.behaves = NOISY;
    CHECK(go() == 1 && hci.sent == 1 && hci.waited >= 1990 && hci.waited <= 2004, "noisy: %d ms", hci.waited);
    fresh(), hci.behaves = CONTROLLER_REFUSES;
    CHECK(go() == 6 && !strcmp(said, "{\"refused\": 17}\n") && hci.waited < 10, "the controller refuses");
    fresh(), hci.behaves = LIGHT_REFUSES;
    CHECK(go() == 6 && !strcmp(said, "{\"refused\": 59}\n"), "the light refuses");
    fresh(), hci.behaves = ANOTHER_FIRST;
    CHECK(!go() && !strcmp(said, "{\"interval\": 15.00}\n") && hci.reads == 3, "another connection");
}
static void rights(void)
{
    fresh();
    CHECK(!go() && hci.step == 6 && hci.dropped, "%d steps", hci.step);
    for (int i = 1; i <= 6; i++) {
        fresh(), hci.rights_fail = i;
        REFUSED(1, "a step that fails");
    }
}
/* As root in a container: the real calls, and what the kernel says about this process after them. */
static int really(void)
{
    char line[200], *words[] = {"Uid:\t65534\t65534\t65534\t65534\n", "Gid:\t65534\t65534\t65534\t65534\n", "Groups:\t", "CapInh:\t0000000000000000\n", "CapPrm:\t0000000000002000\n",
        "CapEff:\t0000000000002000\n", "CapAmb:\t0000000000000000\n", "NoNewPrivs:\t1\n"};
    int found = 0;
    part = "S7, as root";
    real = 1;
    CHECK(!geteuid(), "not root");
    CHECK(open("/etc/shadow", O_RDONLY) >= 0, "root can't open it, so the last line here would prove nothing");
    CHECK(!drop(), "%s", strerror(errno));
    FILE *f = fopen("/proc/self/status", "r");
    CHECK(f, "no /proc");
    while (fgets(line, sizeof line, f))
        for (int i = 0; i < 8; i++)
            found += !strcmp(line, words[i]) || (i == 2 && !strncmp(line, "Groups:", 7) && strspn(line + 7, " \t\n") == strlen(line + 7));
    CHECK(found == 8, "%d of 8 lines", found);
    CHECK(open("/etc/shadow", O_RDONLY) < 0 && errno == EACCES && setresuid(0, 0, 0), "it is still root");
    fprintf(stderr, "PASS  %s: user and group 65534, no other group, CAP_NET_RAW alone, no way back\n", part);
    return 0;
}

int main(int argc, char **argv)
{
    static const struct { const char *name; void (*run)(void); } PARTS[] = {{"S1 bytes", bytes}, {"S2 which connection", which}, {"S3 paired", keys}, {"S4 hostile", hostile},
        {"S5 limit", limit}, {"S6 answers", answers}, {"S7 rights", rights}};
    (void)argv;
    if (argc > 1)
        return really();
    for (size_t i = 0; i < sizeof PARTS / sizeof *PARTS; i++) {
        const long before = runs;
        part = PARTS[i].name;
        PARTS[i].run();
        fprintf(stderr, "PASS  %s, %ld runs\n", part, runs - before);
    }
    return 0;
}
