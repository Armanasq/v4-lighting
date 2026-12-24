/* Runs tests/hardware/mouse_color.c, unchanged, on a simulated mouse. Run it with tests/native/mouse_check.sh.
 *
 * Pass criteria, written before the first run:
 *  C1  scrambling: the 4 colors that MSI's own tool sent to an M99 (OpenRGB issue 1393, key 64A3E2) come out as recorded, and
 *      8 zeros with the key FB1464 are the bytes read from the owner's mouse. Unscrambling undoes it
 *  C2  the gate: of all 2^24 values of 0D and all 256 commands it passes only 80, 8C, 8D, 0C and the effects 0 to 11, with a
 *      right checksum and nothing in bytes 4 to 6. All 03, 06 to 12 except 0C and 0D are refused, whatever follows
 *  C3  a normal run: green and effect 8 (or 1) are held during the 12 s; 4 writes; then the old values; exit code 0
 *  C4  another mouse, other reports, another version or an effect that is not allowed: nothing written, exit code 1
 *  C5  Ctrl+C before the first write: nothing written, 1. During the 12 s: given back, 2
 *  C6  any one or two transfers in a row fail, whether or not the mouse got them: given back or nothing written, never 3
 *  C7  unplugged at any transfer: 1 before the first write, which is transfer 14 (1 descriptor, then 3 questions, each asked
 *      twice in 2 transfers); from that one on 3, as nobody can know whether it arrived
 *  C8  a mouse that ignores writes: exit code 2, as it still has its old values
 *  C9  never more than 6 writes, whatever happens
 *  C10 `back` writes both values to a mouse that shows green, none to one that has them; bad arguments never open the mouse */
#include "../support/fake_mouse.h"
#define main program
#ifndef PROGRAM
#define PROGRAM "../hardware/mouse_color.c"
#endif
#include PROGRAM
#undef main

static const uint8_t OLD_COLOR[] = {0xff, 0, 0xff}, OLD_EFFECT[] = {4, 1, 0xff}; /* as read from the owner's mouse */
static const char *part = "";
static long runs;
#define CHECK(ok, ...) do { if (!(ok)) { fprintf(stderr, "FAIL  %s, run %ld: ", part, runs); fprintf(stderr, __VA_ARGS__); fputs("\n", stderr); _exit(1); } } while (0)

static void fresh(void)
{
    memset(&mouse, 0, sizeof mouse);
    memcpy(mouse.color, OLD_COLOR, 3);
    memcpy(mouse.effect, OLD_EFFECT, 3);
    mouse.gone_from = -1;
    mouse.slept_us = 1000000;
}
static int go(int count, const char *a, const char *b, const char *c)
{
    char *arguments[] = {"mouse_color", "/dev/bus/usb/001/010", (char *)a, (char *)b, (char *)c, NULL};
    runs++, writes = 0;
    int result = program(count, arguments);
    CHECK(mouse.writes[0] + mouse.writes[1] <= 6 && !mouse.open, "C9 %d writes, open %d", mouse.writes[0] + mouse.writes[1], mouse.open);
    return result;
}
static int is_old(void) { return !memcmp(mouse.color, OLD_COLOR, 3) && !memcmp(mouse.effect, OLD_EFFECT, 3); }
static int written(void) { return mouse.writes[0] + mouse.writes[1]; }

int main(void)
{
    static const uint8_t RECORDED[][2][8] = {
        {{0x0c, 0, 0, 0, 0, 0, 0, 0xf3}, {0x26, 0xac, 0x1e, 0x7f, 0xe1, 0x9d, 0x76, 0x76}},
        {{0x0c, 0, 0, 0xff, 0, 0, 0, 0xf4}, {0x26, 0xac, 0xe6, 0x7f, 0xe1, 0xa2, 0x4e, 0x76}},
        {{0x0c, 0, 0xff, 0, 0, 0, 0, 0xf4}, {0x26, 0xac, 0xe6, 0x7f, 0xe1, 0x9d, 0x7d, 0x6e}},
        {{0x0c, 0xff, 0, 0, 0, 0, 0, 0xf4}, {0x26, 0xac, 0xe6, 0x84, 0xa9, 0x9d, 0x76, 0x76}}};
    static const uint8_t PLUGGED_IN[] = {0x27, 0x28, 0xf5, 0xff, 0xe8, 0x05, 0x86, 0x76};
    uint8_t w[8], p[8] = {0};
    part = "scrambling";
    for (int i = 0; i < 4; i++) {
        scramble(RECORDED[i][0], "64A3E2", w);
        CHECK(!memcmp(w, RECORDED[i][1], 8), "C1 color %d of the recording", i);
    }
    scramble(p, KEY, w);
    CHECK(!memcmp(w, PLUGGED_IN, 8), "C1 the owner's mouse after plugging in");
    srand(1);
    for (int i = 0; i < 100000; i++) {
        for (int k = 0; k < 8; k++)
            p[k] = (uint8_t)(rand() >> 7);
        uint8_t other[8], again[8];
        scramble(p, KEY, w), mouse_encrypt(p, KEY, other), unscramble(w, KEY, again);
        CHECK(!memcmp(w, other, 8) && !memcmp(p, again, 8), "C1 random bytes");
    }

    part = "gate";
    long passed = 0;
    for (uint32_t v = 0; v < 1u << 24; v++) {
        uint8_t e[8] = {0x0d, (uint8_t)(v >> 16), (uint8_t)(v >> 8), (uint8_t)v};
        e[7] = (uint8_t)(255 - e[0] - e[1] - e[2] - e[3]);
        passed += allowed(e);
        CHECK(!allowed(e) || e[1] <= 11, "C2 effect %d passes", e[1]);
    }
    /* By hand: off 1; 1, 5, 8, 11: 4 x 256 x 3; 2, 6, 7: 3 x 5 x 3; 3, 4: 2 x 5 x 256; 9: 256 x 5 x 3; 10: 256 x 5 */
    CHECK(passed == 1 + 3072 + 45 + 2560 + 3840 + 1280, "C2 %ld effects pass", passed);
    for (int i = 0; i < 20000000; i++) {
        uint8_t e[8] = {(uint8_t)i, (uint8_t)(rand() >> 7), (uint8_t)(rand() >> 7), (uint8_t)(rand() >> 7)};
        if (i >> 8 & 1)
            memset(e + 1, 0, 3);
        if (!(i >> 9 & 3))
            e[4 + rand() % 3] = (uint8_t)(rand() >> 7);
        e[7] = (uint8_t)(255 - e[0] - e[1] - e[2] - e[3] - e[4] - e[5] - e[6]);
        if (!(i >> 11 & 7))
            e[7] = (uint8_t)(rand() >> 7);
        CHECK(!allowed(e) || mouse_knows(e), "C2 %02x %02x %02x %02x passes", e[0], e[1], e[2], e[3]);
        CHECK(e[0] == 0x0d || allowed(e) == mouse_knows(e), "C2 %02x is refused", e[0]);
    }

    part = "normal";
    for (int one = 0; one < 2; one++) {
        fresh();
        int result = go(2 + one, "1", NULL, NULL);
        CHECK(result == 0 && is_old() && mouse.writes[0] == 2 && mouse.writes[1] == 2, "C3 exit %d, %d writes", result, written());
        CHECK(mouse.waits == 2 && mouse.seen[1][0] == 0xff && mouse.seen[1][1] == (one ? 1 : 8), "C3 shown: green %02x, effect %d", mouse.seen[1][0], mouse.seen[1][1]);
    }
    const int whole = mouse.transfers;

    part = "refused";
    for (int what = 0; what < 5; what++) {
        fresh();
        mouse.other_mouse = what == 0, mouse.other_reports = what == 1, mouse.other_version = what == 2;
        if (what == 3) mouse.effect[0] = 12;
        if (what == 4) mouse.effect[1] = 9;
        CHECK(go(2, NULL, NULL, NULL) == 1 && !written(), "C4 case %d", what);
    }
    part = "Ctrl+C";
    for (int at = 1; at <= 2; at++) {
        fresh();
        mouse.signal_at = at;
        int result = go(2, NULL, NULL, NULL);
        CHECK(result == at && is_old() && written() == (at == 1 ? 0 : 4), "C5 at wait %d: exit %d, %d writes", at, result, written());
    }
    part = "faults";
    int seen[4] = {0};
    for (int length = 1; length <= 2; length++)
        for (int applied = 0; applied < 2; applied++)
            for (int at = 1; at <= whole; at++) {
                fresh();
                mouse.fail_from = at, mouse.fail_to = at + length, mouse.applied = applied;
                int result = go(2, NULL, NULL, NULL);
                seen[result]++;
                CHECK(result <= 2 && is_old() && (result != 1 || !written()), "C6 %d failing from transfer %d, applied %d: exit %d", length, at, applied, result);
            }
    CHECK(seen[1] && seen[2], "C6 too little was tried");
    part = "unplugged";
    for (int at = 0; at <= whole; at++) {
        fresh();
        mouse.gone_from = at;
        int result = go(2, NULL, NULL, NULL);
        CHECK(result == (at < 14 ? 1 : 3), "C7 at transfer %d: exit %d", at, result);
        CHECK(is_old() || result == 3, "C7 at transfer %d the old lighting is lost and nobody is told", at);
    }
    part = "deaf";
    fresh();
    mouse.deaf = 1;
    CHECK(go(2, NULL, NULL, NULL) == 2 && is_old(), "C8 a mouse that ignores writes counts as fine");
    part = "random faults";
    for (int i = 0; i < 20000; i++) {
        fresh();
        mouse.fail_from = rand() % whole, mouse.fail_to = mouse.fail_from + rand() % (2 * whole), mouse.applied = rand() % 2;
        mouse.signal_at = rand() % 4, mouse.deaf = !(rand() % 8);
        int result = go(2 + rand() % 2, "1", NULL, NULL);
        CHECK(result == 3 || is_old(), "C9 exit %d, but the old lighting is lost", result);
        CHECK(result != 1 || !written(), "C9 exit 1 after a write");
    }
    part = "back";
    fresh();
    mouse.color[0] = mouse.color[2] = 0, mouse.color[1] = 0xff, mouse.effect[0] = 8;
    CHECK(go(5, "back", "ff00ff", "0401ff") == 0 && is_old() && written() == 2, "C10");
    CHECK(go(5, "back", "ff00ff", "0401ff") == 0 && is_old() && written() == 2, "C10 written again");
    static const char *BAD[][3] = {{"8"}, {"back"}, {"back", "ff00ff"}, {"back", "ff00f", "0401ff"}, {"back", "ff00ff", "0c01ff"},
                                   {"back", "ff00ff", "0409ff"}, {"back", "ff00ff0", "0401ff"}, {"back", "+f00ff", "0401ff"}, {""}};
    for (size_t i = 0; i < sizeof BAD / sizeof *BAD; i++) {
        fresh();
        CHECK(go(2 + !!BAD[i][0] + !!BAD[i][1] + !!BAD[i][2], BAD[i][0], BAD[i][1], BAD[i][2]) == 1 && !mouse.transfers, "C10 bad arguments %zu", i);
    }
    fprintf(stderr, "PASS  mouse_color.c: %ld runs, %d transfers in a normal one\n", runs, whole);
    return 0;
}
