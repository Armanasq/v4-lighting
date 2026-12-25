/* Runs v4/native/mouse_light.c, the root helper, on a simulated mouse. Run it with tests/native/mouse_check.sh, in an empty
 * folder: DEVICES is ./devices and LEDGER is ./ledger there.
 *
 * Pass criteria, written before the first run:
 *  L1  `read` writes nothing. `set` sends just what differs, 0 to 2 writes; the same `set` again sends none
 *  L2  over 20 simulated days with a caller that never stops asking, the mouse itself counts at most 6 writes in any 60 s and
 *      50 in any 86400 s, though every call is a new program that knows only the file. The limits are also reached
 *  L3  a change that needs 2 writes when 1 is left: exit code 3, the mouse is untouched
 *  L4  the "wait" that is printed is right: a second before, the same change is refused, and then it is taken
 *  L5  setting the clock back gives no write more; writes from the year 2099 count from the first look after it
 *  L6  a count that is damaged, too short, a link, or can't be written or synced: exit code 1, nothing sent
 *  L7  no mouse, or two: 4. Other arguments: 2, and no file and no mouse is opened
 *  L8  if any transfer fails, the exit code is not 0 and the mouse never got more writes than the file has counted
 *  L9  "first" stays what the mouse had before the very first change, also when a change breaks off in the middle. If another
 *      program changed the mouse since, it is what that one left, and is not printed before we change it again
 * Written on 25 December 2026, before the limit for a year was built:
 *  L10 over 800 simulated days with a caller that never stops asking the mouse counts at most 1000 writes in any 365 days, and that limit is
 *      reached. The "wait" is right there too: a second before, the change is refused, and then it is taken
 *  L11 a count of the first version (50 times, "V4mouse1", 424 bytes) is taken over with every time in it: "first", "left" and "wait" are the
 *      same as before. Also if that broke off after the file was made longer. If it can't be saved, nothing is sent and the old times are still there
 * Written later that day, before the count got a clock of its own. "Real" is the time that a clock of this check counts, which nothing sets:
 *  L12 a computer that starts each day in the year 2020 until the network sets its clock, with changes before and after, or never set, or only
 *      in every other start; one that starts in 2099 and is set back; and one whose clock jumps by minutes to years either way while it runs, 300 days
 *      each: in real time never more than 6 writes in 60 s, 50 in 86400 s, 1000 in 365 days. A wrong clock costs one more allowance of a day
 *      once in all (a computer that was off can't know for how long), so at most 100 in one day of those 300, and else 50
 *  L13 and it is not locked: on each of these computers, after 25 hours in which it ran, a change is taken; with a right clock also when it
 *      was off for those 25 hours
 *  L14 without the number of the start (boot_id) nothing is sent: exit code 1 */
#include "../support/fake_mouse.h"
#define main program
#define DEVICES "devices"
#define LEDGER "ledger"
#define BOOT_ID "boot"
#ifndef PROGRAM
#define PROGRAM "../../v4/native/mouse_light.c"
#endif
#include PROGRAM
#undef main

static const char *part = "";
static long runs;
static char said[400];
#define CHECK(ok, ...) do { if (!(ok)) { fprintf(stderr, "FAIL  %s, run %ld: ", part, runs); fprintf(stderr, __VA_ARGS__); fprintf(stderr, "; it said %s\n", said); _exit(1); } } while (0)

static int go(const char *what, const char *color, const char *effect)
{
    char *arguments[] = {"mouse-light", (char *)what, (char *)color, (char *)effect, NULL};
    runs++;
    freopen("out", "w+", stdout);
    int result = program(1 + !!what + !!color + !!effect, arguments);
    fflush(stdout);
    rewind(stdout);
    said[fread(said, 1, sizeof said - 1, stdout)] = 0;
    CHECK(!mouse.open && ledger_file < 0, "something is still open");
    return result;
}
static long says(const char *name)
{
    char key[32];
    snprintf(key, sizeof key, "\"%s\": ", name);
    const char *at = strstr(said, key);
    return at ? strtol(at + strlen(key), NULL, 10) : -999;
}
static int written(void) { return mouse.writes[0] + mouse.writes[1]; }
static void device(const char *name, const char *vendor, const char *product)
{
    static const char *NAMES[] = {"idVendor", "idProduct", "busnum", "devnum"};
    const char *values[] = {vendor, product, "1", "10"};
    char path[200];
    snprintf(path, sizeof path, "devices/%s", name);
    mkdir(path, 0700);
    for (int i = 0; i < 4; i++) {
        snprintf(path, sizeof path, "devices/%s/%s", name, NAMES[i]);
        FILE *f = fopen(path, "w");
        fprintf(f, "%s\n", values[i]);
        fclose(f);
    }
}
static void fresh(void)
{
    static const uint8_t OLD[] = {0xff, 0, 0xff, 4, 1, 0xff};
    unlink("ledger");
    memset(&mouse, 0, sizeof mouse);
    memcpy(mouse.color, OLD, 3), memcpy(mouse.effect, OLD + 3, 3);
    mouse.gone_from = -1, mouse.slept_us = 1000000, mouse.now = 1766570000;
}

static void boot(void)
{
    static int number;
    FILE *f = fopen("boot", "w");
    fprintf(f, "%08x-1234-4321-abcd-0123456789ab\n", ++number);
    fclose(f);
    mouse_lag = mouse.now; /* since now */
}

static int64_t times[20000];
static int count;
static char color[16];
/* Ask for a color the mouse does not have, and note when the mouse got something. */
static int change(int two)
{
    static unsigned turn;
    const int before = written();
    snprintf(color, sizeof color, "%06x", ++turn & 0xffffff);
    const int result = go("set", color, two ? mouse.effect[0] == 8 ? "0401ff" : "08ff00" : mouse.effect[0] == 8 ? "08ff00" : "0401ff");
    for (int i = before; i < written() && count < 20000; i++)
        times[count++] = mouse.now;
    CHECK(result == 0 ? written() - before == 1 + two : result == 3 && written() == before, "L1 exit %d, %d writes", result, written() - before);
    return result;
}

int main(void)
{
    mkdir("devices", 0700);
    device("1-8", "04d9", "a31c"), device("1-2", "1038", "113a"), device("usb1", "1d6b", "0002");
    mkdir("devices/1-8:1.2", 0700);

    boot(), mouse_lag = 1700000000;

    part = "read and set";
    fresh();
    CHECK(go("read", NULL, NULL) == 0 && !written() && strstr(said, "\"color\": \"ff00ff\", \"effect\": \"0401ff\", \"release\": \"3.06\"")
          && says("left") == 6 && says("wait") == 0 && !strstr(said, "first"), "L1 read");
    CHECK(go("set", "ff00ff", "0401ff") == 0 && !written(), "L1 nothing to change");
    CHECK(go("set", "00ff00", "0401ff") == 0 && written() == 1 && mouse.color[1] == 0xff && says("left") == 5, "L1 a color");
    CHECK(go("set", "00ff00", "08ff00") == 0 && written() == 2 && mouse.effect[0] == 8, "L1 an effect");
    CHECK(go("set", "0000ff", "0303ff") == 0 && written() == 4 && go("set", "0000ff", "0303ff") == 0 && written() == 4 && says("left") == 2, "L1 both, then the same");
    CHECK(strstr(said, "\"first\": \"ff00ff 0401ff\""), "L9");
    memcpy(mouse.color, "\x01\x02\x03", 3); /* another program */
    CHECK(go("read", NULL, NULL) == 0 && !strstr(said, "first"), "L9 not ours");
    CHECK(go("set", "00ff00", "0303ff") == 0 && strstr(said, "\"first\": \"010203 0303ff\""), "L9 another program");

    part = "limit";
    for (int kind = 0; kind < 3; kind++) {
        fresh();
        count = 0;
        srand((unsigned)kind + 1);
        const int64_t end = mouse.now + 20ll * DAY;
        int minute = 0, day = 0;
        while (mouse.now < end && count < 19000) {
            change(kind == 1 || rand() % 2);
            mouse.now += kind == 2 ? rand() % 20000 : rand() % 5 ? rand() % 15 : 600 + rand() % 1500; /* in bursts, or seldom */
        }
        for (int i = 0, m = 0, d = 0; i < count; i++) {
            while (times[i] - times[m] >= MINUTE) m++;
            minute = i - m + 1 > minute ? i - m + 1 : minute;
            while (times[i] - times[d] >= DAY) d++;
            day = i - d + 1 > day ? i - d + 1 : day;
        }
        CHECK(minute <= 6 && day <= 50, "L2 %d writes in a minute, %d in a day", minute, day);
        CHECK(kind == 2 || (minute == 6 && day == 50), "L2 the limit is not reached: %d and %d", minute, day);
        CHECK(go("read", NULL, NULL) == 0 && strstr(said, "\"first\": \"ff00ff 0401ff\""), "L9 after %d writes", count);
        fprintf(stderr, "      %d writes in 20 days, at most %d in a minute and %d in a day\n", count, minute, day);
    }

    part = "wait";
    fresh();
    for (int round = 0; round < 200; round++) {
        while (change(0) == 0) mouse.now += rand() % (round % 2 ? 200 : 5);
        const long wait = says("wait");
        CHECK(wait > 0 && wait <= DAY && says("left") == 0, "L4 wait %ld", wait);
        mouse.now += wait - 1;
        CHECK(change(0) == 3 && says("wait") == 1, "L4 a second before");
        mouse.now++;
        CHECK(change(0) == 0, "L4 now it is time");
    }
    part = "year";
    fresh();
    count = 0;
    for (const int64_t end = mouse.now + 800ll * DAY; mouse.now < end && count < 19000;) {
        if (change(0) == 0) { mouse.now += 700 + rand() % 3000; continue; }
        const long wait = says("wait");
        if (wait > DAY) {
            mouse.now += wait - 1;
            CHECK(change(0) == 3 && says("wait") == 1, "L10 a second before");
            mouse.now++;
        } else
            mouse.now += wait;
    }
    int most = 0;
    for (int i = 0, y = 0; i < count; i++) {
        while (times[i] - times[y] >= 365ll * DAY) y++;
        most = i - y + 1 > most ? i - y + 1 : most;
    }
    CHECK(most == 1000 && count <= 3000, "L10 %d writes in a year, %d in all", most, count);
    fprintf(stderr, "      %d writes in 800 days, at most %d in 365 days\n", count, most);

    part = "first version";
    for (int kind = 0; kind < 4; kind++) { /* taken over; made longer and broken off; can't be written; can't be synced */
        fresh();
        struct { char magic[8]; uint8_t state, first[6], last[6], spare[3]; int64_t writes[50]; } old = {"V4mouse1", 2, {1, 2, 3, 8, 255, 0}, {255, 0, 255, 4, 1, 255}, {0}, {0}};
        memcpy(old.magic, "V4mouse1", 8);
        for (int i = 0; i < 50; i++) old.writes[(i + 7) % 50] = mouse.now - 1000 * (50 - i); /* all of the last day, not in order */
        CHECK(sizeof old == 424, "L11 the first version has %zu bytes", sizeof old);
        FILE *f = fopen("ledger", "w");
        fwrite(&old, sizeof old, 1, f);
        fclose(f);
        if (kind == 1) truncate("ledger", sizeof ledger);
        if (kind > 1) {
            mouse.full = kind - 1;
            CHECK(go("set", "123456", "08ff00") == 1 && !written(), "L11 not saved");
            mouse.full = 0;
        }
        CHECK(go("set", "123456", "0401ff") == 3 && !written() && strstr(said, "\"first\": \"010203 08ff00\"") && says("left") == 0 && says("wait") == DAY - 50000, "L11 taken over, case %d", kind);
        mouse.now += DAY - 50000;
        CHECK(change(0) == 0 && change(0) == 3 && says("wait") == 1000, "L11 the times that were counted, case %d", kind);
        int there = 0;
        FILE *g = fopen("ledger", "r");
        fseek(g, 24, SEEK_SET);
        for (int64_t at, n = 0; n++ < PER_YEAR && fread(&at, sizeof at, 1, g) == 1;) there += at != 0;
        fclose(g);
        CHECK(there == 51, "L11 %d times in the file", there);
    }

    part = "wrong clock";
    for (int kind = 0; kind < 7; kind++) {
        static const char *KINDS[] = {"2020, then set", "2020, never set", "2020 in every other start", "2099, then set", "jumps", "right", "right, one glitch"};
        fresh();
        count = 0;
        srand((unsigned)kind + 1);
        const int64_t begin = mouse.now, right = begin;
        int64_t real = 0;
        int taken = 0, longest = 0; /* days without one, though each was asked for */
        for (int day = 0; day < 300; day++) {
            const int64_t begins = real, wrong = kind < 2 || (kind == 2 && day % 2) ? 1577800000 : kind == 3 || (kind == 6 && day == 5) ? 4070900000 : right + real;
            mouse.now = wrong;
            boot();
            int set = 0;
            while (real - begins < 6 * 3600 && count < 19000) { /* on for six hours */
                const int before = written();
                change(0);
                if (written() > before) times[count - 1] = real, longest = day - taken > longest ? day - taken : longest, taken = day;
                const int step = rand() % 6 ? rand() % 15 : rand() % 1500;
                real += step, mouse.now += step;
                if (!set && real - begins > 1800 && kind != 1) { /* the network */
                    const int64_t jump = right + real - mouse.now;
                    set = 1, mouse.now += jump, mouse_lag += jump;
                }
                if (kind == 4 && rand() % 40 == 0) {
                    static const int64_t JUMPS[] = {90, 3600, 86400, 40ll * 86400, 400ll * 86400, 3000ll * 86400};
                    const int64_t jump = (rand() % 2 ? 1 : -1) * JUMPS[rand() % 6];
                    if (mouse.now + jump > 0) mouse.now += jump, mouse_lag += jump;
                }
            }
            real = begins + DAY;
        }
        int minute = 0, day = 0, year = 0, over = 0;
        for (int i = 0, m = 0, d = 0; i < count; i++) {
            while (times[i] - times[m] >= MINUTE) m++;
            minute = i - m + 1 > minute ? i - m + 1 : minute;
            while (times[i] - times[d] >= DAY) d++;
            over += i - d + 1 == 51;
            day = i - d + 1 > day ? i - d + 1 : day;
            year = i + 1; /* all are within 300 days */
        }
        fprintf(stderr, "      %s: %d writes, at most %d in a minute and %d in a day\n", KINDS[kind], year, minute, day);
        CHECK(minute <= 6 && over <= (kind != 5) && day <= (kind == 5 ? 50 : 100) && year <= 1000, "L12 %s: %d in a minute, %d in a day, %d times over it, %d in 300 days", KINDS[kind], minute, day, over, year);
        longest = 299 - taken > longest && year < 1000 ? 299 - taken : longest;
        CHECK(longest <= 5, "L13 %s: %d days without a change, 6 hours each", KINDS[kind], longest); /* 25 hours are 5 of them */
        CHECK(year > 40 && (kind != 5 || year == 1000), "L13 %s: only %d writes, the last on day %d", KINDS[kind], year, taken);
    }
    for (int off = 0; off < 3; off++) { /* on for 25 hours, with a clock that fell back to 2020; off for as long, with a right one; without a new start */
        fresh(), boot();
        for (int i = 0; i < 50; i++) { CHECK(change(0) == 0, "L13 %d", i); mouse.now += 15; }
        CHECK(change(0) == 3, "L13 used up");
        if (off == 0) { mouse.now = 1577800000, boot(); CHECK(change(0) == 3, "L12 after a start in 2020"); }
        mouse.now += 25 * 3600;
        if (off == 1) boot();
        CHECK(change(0) == 0, "L13 locked, case %d", off);
    }
    fresh(), mouse.now = 1000, boot();
    CHECK(change(0) == 0 && says("left") == 5, "L13 locked in a new count of 1970");
    fresh();
    rename("boot", "away");
    CHECK(go("set", "123456", "08ff00") == 1 && !written(), "L14");
    rename("away", "boot");
    boot(), mouse_lag = 1700000000;

    part = "two for one";
    fresh();
    for (int i = 0; i < 49; i++) change(0), mouse.now += 15;
    mouse.now += MINUTE;
    CHECK(change(1) == 3 && says("left") == 1 && says("wait") > 0, "L3");
    CHECK(change(0) == 0 && change(0) == 3, "L3 one is still possible");

    part = "clock";
    fresh();
    for (int i = 0; i < 50; i++) change(0), mouse.now += 15;
    mouse.now -= 300 * DAY;
    CHECK(change(0) == 3, "L5 set back");
    fresh();
    mouse.now += 73ll * 365 * DAY;
    for (int i = 0; i < 20; i++) change(0), mouse.now += 15;
    mouse.now -= 73ll * 365 * DAY;
    CHECK(change(0) == 3 && says("wait") == MINUTE, "L5 back from 2099");
    mouse.now += MINUTE - 1;
    CHECK(change(0) == 3, "L5 not yet a minute");
    mouse.now++;
    CHECK(change(0) == 0, "L5 blocked for longer than a minute");

    part = "bad count";
    for (int what = 0; what < 6; what++) {
        fresh();
        change(0);
        const int before = written();
        if (what == 0) truncate("ledger", 100);
        if (what == 1) { FILE *f = fopen("ledger", "r+"); fputc('X', f); fclose(f); }
        if (what == 2) rename("ledger", "elsewhere"), symlink("elsewhere", "ledger");
        if (what == 3) mouse.full = 1;
        if (what == 4) mouse.full = 2;
        if (what == 5) { FILE *f = fopen("ledger", "a"); fputc('X', f); fclose(f); }
        CHECK(go("set", "123456", "08ff00") == 1 && written() == before, "L6 case %d, %d writes", what, written() - before);
    }
    part = "arguments";
    static const char *BAD[][3] = {{0}, {"write"}, {"read", "ff00ff"}, {"set"}, {"set", "ff00ff"}, {"set", "ff00f", "08ff00"}, {"set", "FF00FF", "08ff00"},
        {"set", "ff00ff", "0cff00"}, {"set", "ff00ff", "0405ff"}, {"set", "ff00ff", "08ff03"}, {"set", "0xff00", "08ff00"}, {"set", "ff00ff ", "08ff00"}, {"", "ff00ff", "08ff00"}};
    for (size_t i = 0; i < sizeof BAD / sizeof *BAD; i++) {
        fresh();
        CHECK(go(BAD[i][0], BAD[i][1], BAD[i][2]) == 2 && !mouse.transfers && access("ledger", F_OK), "L7 arguments %zu", i);
    }
    part = "faults";
    fresh();
    go("set", "00ff00", "08ff00");
    const int whole = mouse.transfers;
    for (int applied = 0; applied < 3; applied++)
        for (int at = 1; at <= whole; at++) {
            fresh();
            mouse.fail_from = at, mouse.fail_to = at + 1, mouse.applied = applied == 1;
            if (applied == 2) mouse.fail_to = 0, mouse.gone_from = at;
            int result = go("set", "00ff00", "08ff00");
            mouse.fail_to = 0, mouse.gone_from = -1;
            const int sent = written(), after = go("read", NULL, NULL);
            CHECK(result == (applied == 2 ? 4 : 1) && !after && sent <= 6 - says("left"), "L8 transfer %d, exit %d, %d writes, %ld counted", at, result, sent, 6 - says("left"));
            mouse.now += MINUTE;
            CHECK(go("set", "123456", "0401ff") == 0 && strstr(said, "\"first\": \"ff00ff 0401ff\""), "L9 after transfer %d failed", at);
        }
    fresh();
    mouse.deaf = 1;
    CHECK(go("set", "00ff00", "08ff00") == 1 && says("left") == -999, "L8 a mouse that ignores writes");
    part = "mice";
    fresh();
    device("2-1", "04d9", "a31c");
    CHECK(go("read", NULL, NULL) == 4 && !mouse.transfers, "L7 two");
    device("2-1", "04d9", "a09f"), device("1-8", "04d9", "a09f");
    CHECK(go("read", NULL, NULL) == 4 && !mouse.transfers, "L7 none");
    fprintf(stderr, "PASS  mouse_light.c: %ld runs\n", runs);
    return 0;
}
