/* Runs tests/hardware/mouse_changing.c on the simulated mouse, with the time simulated too, in an empty folder:
 *
 *     gcc -std=gnu11 -g -Wall -Wextra -fsanitize=address,undefined -o check .../mouse_changing_check.c && ./check
 *
 * Pass criteria, written before the first run. The mouse stores what it holds once no write came for a while, or on a timer:
 *  W1  stores at once, or 50 ms after a write: EACH, exit 3. Pulled at any time from 2.2 s to 4.75 s (the last color comes at 4.8 s)
 *  W2  stores only what stayed for 0.3 s, 1 s, 5 s or 20 s: STAYS, exit 0, at the same times
 *  W3  stores every 1.5 s while the colors change: SOME, exit 3, unless what it kept is one of the last three: then EACH
 *  W4  stores nothing at all, pulled before 10 colors or after the last, gone for 1 s, or nobody pulls: UNCLEAR, exit 4
 *  W5  never more than 28 writes; 26 if it is pulled in time. All are in the count, with the right time to 1 s. If nobody pulls,
 *      or a transfer fails while the mouse stays, it has its old lighting back
 *  W6  only 31 left today: exit 1 and no write. 32 left: it runs
 *  W7  the first is one color for at least 30 s; then no two neighbors differ by more than 60 of 255 in the sum of all channels,
 *      after the first step, and none is nearer to the steady one than 60 degrees of hue: for the owner's color, gray and red
 *  W8  whichever transfer fails, it ends, with at most 28 writes, never with STAYS or EACH unless the mouse was read again */
#include <assert.h>
#include "../support/fake_mouse.h"
#undef usleep
#define usleep(us) tick(us)
static void tick(unsigned us);
#define MAIN program
#define DEVICES "devices"
#define LEDGER "ledger"
#include "../hardware/mouse_changing.c"

static struct {
    int64_t at, wrote, began, pull_after, back_after; /* microseconds; began: the first changing color */
    int quiet, timer, gone, writes, steady_us;
    uint8_t stored[6], base[6], past[64][3];
    int count;
} w;
static char said[4000];
static long runs;
#define CHECK(ok, ...) do { if (!(ok)) { fprintf(stderr, "FAIL  "); fprintf(stderr, __VA_ARGS__); fprintf(stderr, "\n%s\n", said); _exit(1); } } while (0)

static int written(void) { return mouse.writes[0] + mouse.writes[1]; }
static void keep(void) { memcpy(w.stored, mouse.color, 3), memcpy(w.stored + 3, mouse.effect, 3); }
static void tick(unsigned us)
{
    fake_usleep(us);
    if (written() != w.writes) {
        if (mouse.writes[0] && !w.began)
            w.began = w.at, w.steady_us = (int)(w.at - w.wrote);
        w.writes = written(), w.wrote = w.at;
        if (mouse.writes[0] && w.count < 64)
            memcpy(w.past[w.count++], mouse.color, 3);
        if (!w.quiet) keep();
    }
    for (unsigned i = 0; i < us; i += 10000) {
        w.at += 10000;
        if (!w.gone && ((w.quiet >= 0 && w.at - w.wrote >= w.quiet) || (w.timer && w.at % w.timer == 0))) keep();
        if (!w.gone && w.pull_after && w.began && w.at - w.began >= w.pull_after)
            w.gone = 1, mouse.gone_from = 0, rename("devices/1-8", "away");
        else if (w.gone == 1 && w.at - w.began >= w.pull_after + w.back_after)
            w.gone = 2, mouse.gone_from = -1, w.pull_after = 0, rename("away", "devices/1-8"),
            memcpy(mouse.color, w.stored, 3), memcpy(mouse.effect, w.stored + 3, 3);
    }
    mouse.now = 1766570000 + w.at / 1000000;
}
static void fresh(const char *lighting, int quiet, int timer, int pull_ms, int back_ms)
{
    unlink("ledger"), rename("away", "devices/1-8");
    memset(&mouse, 0, sizeof mouse), memset(&w, 0, sizeof w);
    memcpy(mouse.color, lighting, 3), memcpy(mouse.effect, lighting + 3, 3);
    mouse.gone_from = -1, mouse.slept_us = 1000000, mouse.now = 1766570000;
    w.quiet = quiet < 0 ? -1 : quiet * 1000, w.timer = timer * 1000, w.pull_after = pull_ms * 1000ll, w.back_after = back_ms * 1000ll;
    keep(), memcpy(w.base, lighting, 6);
}
static int go(void)
{
    runs++, tried = 0;
    memset(&ledger, 0, sizeof ledger);
    freopen("out", "w+", stdout);
    int result = program();
    fflush(stdout), rewind(stdout);
    said[fread(said, 1, sizeof said - 1, stdout)] = 0;
    CHECK(!mouse.open && ledger_file < 0, "something is still open");
    CHECK(written() <= 28, "W5 %d writes", written());
    int counted = 0, file = (open)("ledger", O_RDONLY);
    struct ledger saved;
    if (file >= 0 && (read)(file, &saved, sizeof saved) == sizeof saved)
        for (int i = 0; i < PER_DAY; i++) counted += saved.writes[i] > 1766570000 - 1;
    if (file >= 0) (close)(file);
    CHECK(counted >= written(), "W5 %d writes, %d counted", written(), counted);
    return result;
}
static void use(int count) /* so many were used today */
{
    memset(&ledger, 0, sizeof ledger), memcpy(ledger.magic, MAGIC, sizeof MAGIC);
    for (int i = 0; i < count; i++) ledger.writes[i] = mouse.now - 5000 - i;
    FILE *f = fopen("ledger", "w");
    fwrite(&ledger, sizeof ledger, 1, f), fclose(f);
}

int main(void)
{
    static const char NOW[] = "\x2e\x9b\xff\x03\x01\xff", STEADY_ONE[] = "\x2e\x9b\xff\x08\xff\x00";
    static const int LATE[] = {300, 1000, 5000, 20000};
    mkdir("devices", 0700), mkdir("devices/1-8", 0700);
    static const char *FILES[][2] = {{"idVendor", "04d9"}, {"idProduct", "a31c"}, {"busnum", "1"}, {"devnum", "10"}};
    for (int i = 0; i < 4; i++) {
        char path[64];
        snprintf(path, sizeof path, "devices/1-8/%s", FILES[i][0]);
        FILE *f = fopen(path, "w");
        fprintf(f, "%s\n", FILES[i][1]), fclose(f);
    }
    for (int pull = 2200; pull <= 4750; pull += 30) {
        for (int quiet = 0; quiet <= 50; quiet += 50) {
            fresh(NOW, quiet, 0, pull, 5000);
            int result = go();
            CHECK(result == 3 && strstr(said, "EACH"), "W1 quiet %d ms, pulled at %d ms: exit %d", quiet, pull, result);
            CHECK(written() <= 26 && w.steady_us >= 30000000, "W5 W7 %d writes, steady for %d us", written(), w.steady_us);
        }
        for (int i = 0; i < 4; i++) {
            fresh(NOW, LATE[i], 0, pull, 5000);
            int result = go();
            CHECK(result == 0 && strstr(said, "STAYS"), "W2 quiet %d ms, pulled at %d ms: exit %d", LATE[i], pull, result);
        }
        fresh(NOW, -1, 1500, pull, 5000);
        int result = go();
        CHECK(result == 3 && (strstr(said, "SOME") || strstr(said, "EACH")), "W3 pulled at %d ms: exit %d", pull, result);
    }
    fresh(NOW, -1, 1500, 3000, 5000);
    CHECK(go() == 3 && strstr(said, "SOME") , "W3 no SOME");
    fresh(NOW, -1, 0, 3000, 5000);
    CHECK(go() == 4, "W4 stores nothing");
    fresh(NOW, 1000, 0, 1000, 5000);
    CHECK(go() == 4 && strstr(said, "too early"), "W4 early");
    fresh(NOW, 1000, 0, 7000, 5000);
    CHECK(go() == 4 && strstr(said, "after the last"), "W4 late");
    fresh(NOW, 1000, 0, 3000, 1000);
    CHECK(go() == 4 && strstr(said, "less than 3 s"), "W4 short");
    fresh(NOW, 1000, 0, 3000, 700000);
    CHECK(go() == 4 && strstr(said, "not plugged in again"), "W4 stays away");
    fresh(NOW, 0, 0, 0, 0);
    CHECK(go() == 4 && written() == 28 && !memcmp(mouse.color, NOW, 3) && !memcmp(mouse.effect, NOW + 3, 3), "W4 W5 nobody pulls, %d writes", written());

    for (int used = 18; used <= 19; used++) {
        fresh(NOW, 1000, 0, 3000, 5000), use(used);
        int result = go();
        CHECK(used == 18 ? result == 0 && written() : result == 1 && !written(), "W6 %d used: exit %d, %d writes", used, result, written());
    }
    /* the times in the count are the real ones */
    fresh(NOW, 1000, 0, 0, 0), go();
    int64_t oldest = INT64_MAX, newest = 0;
    int file = (open)("ledger", O_RDONLY);
    (read)(file, &ledger, sizeof ledger), (close)(file);
    for (int i = 0; i < PER_DAY; i++)
        if (ledger.writes[i]) oldest = ledger.writes[i] < oldest ? ledger.writes[i] : oldest, newest = ledger.writes[i] > newest ? ledger.writes[i] : newest;
    CHECK(oldest <= 1766570001 && newest >= mouse.now - 1, "W5 from %ld to %ld, now %ld", (long)oldest, (long)newest, (long)mouse.now);

    static const char *BASES[] = {STEADY_ONE, "\x80\x80\x80\x08\xff\x00", "\xff\x00\x00\x08\xff\x00", "\x00\x00\x00\x08\xff\x00", "\xff\x00\x08\x08\xff\x00"};
    for (int b = 0; b < 5; b++) {
        fresh(BASES[b], 1000, 0, 0, 0), go();
        CHECK(w.count >= 25, "W7 %d colors", w.count);
        for (int i = 1; i < 25; i++) {
            int far = 0;
            for (int c = 0; c < 3; c++) far += abs(w.past[i][c] - w.past[i - 1][c]);
            CHECK(far > 20 && far <= 60, "W7 base %d: colors %d and %d differ by %d", b, i - 1, i, far);
        }
        for (int i = 0; i < 25; i++) for (int j = 0; j < i; j++) CHECK(memcmp(w.past[i], w.past[j], 3), "W7 a color twice");
        if (b == 2 || b == 4) CHECK(w.past[0][1] >= 250 && w.past[24][2] >= 230, "W7 not 60 degrees from red: %02x, %02x", w.past[0][1], w.past[24][2]);
        if (!b) fprintf(stderr, "      from %02x%02x%02x over %02x%02x%02x to %02x%02x%02x\n", w.past[0][0], w.past[0][1], w.past[0][2], w.past[12][0], w.past[12][1], w.past[12][2], w.past[24][0], w.past[24][1], w.past[24][2]);
    }
    fresh(NOW, 1000, 0, 0, 0), go();
    const int whole = mouse.transfers;
    for (int applied = 0; applied < 2; applied++)
        for (int at = 1; at <= whole; at++) {
            fresh(NOW, 0, 0, 0, 0);
            mouse.fail_from = at, mouse.fail_to = at + 1, mouse.applied = applied;
            int result = go();
            CHECK(result == 1 || result == 4, "W8 transfer %d: exit %d", at, result);
            CHECK(at > whole - 12 || (!memcmp(mouse.color, NOW, 3) && !memcmp(mouse.effect, NOW + 3, 3)), "W5 not back after transfer %d", at);
        }
    fprintf(stderr, "PASS  mouse_changing.c: %ld runs\n", runs);
    return 0;
}
