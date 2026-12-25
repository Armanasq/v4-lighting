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
 *      same as before. Also if that broke off after the file was made longer. If it can't be saved, nothing is sent and the old times are still there */
#include "../support/fake_mouse.h"
#define main program
#define DEVICES "devices"
#define LEDGER "ledger"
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
        for (int64_t at; fread(&at, sizeof at, 1, g) == 1;) there += at != 0;
        fclose(g);
        CHECK(there == 51, "L11 %d times in the file", there);
    }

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
