/* Does the MSI M99 Pro (04d9:a31c) store colors that keep changing, or only one that stays? That it stores one that stayed is
 * known (mouse_storage.py, 24 December 2026). Run it once, with the owner at the mouse. It needs no terminal:
 *
 *     gcc -std=gnu11 -O2 -Wall -Wextra -o mouse_changing tests/hardware/mouse_changing.c
 *     pkexec "$PWD/mouse_changing"
 *
 * 1  The mouse is steady for 30 s in the color it holds already. Leave it plugged in
 * 2  Then its color runs through 25 others, 5 a second, without flashing. Count "one, two" and PULL THE PLUG, while they change
 * 3  Wait 5 s and plug it in again, within 10 minutes. It is read before anything is written
 *
 * It writes at most 28 times: 1 effect, 25 colors, and 2 to give the lighting back if nobody pulls the plug. Pulled in time it is
 * 11 to 26. Each is counted in the file of mouse-light before it is sent, so 50 a day hold for both together; only its 6 a minute
 * do not hold here. It starts only if 32 are left today, so that the app can set its own lighting afterwards. V4 Lighting may
 * stay open: it has to wait for the same file until this is done.
 *
 * Criteria, written before the first run. The color that the mouse has when it is plugged in again:
 *  the one of step 1       STAYS    changing colors are not stored
 *  one of the last three    EACH     every change is stored. Three: the last may not have arrived, the one before not be stored yet
 *  an earlier one of 2     SOME     colors are stored while they change, though not each
 *  anything else           UNCLEAR
 * UNCLEAR too if fewer than 10 colors came before the plug was pulled, if it was pulled after the last one, if the mouse was
 * gone for less than 3 s, or if the effect of step 1 was not kept, because then not even what stays was stored.
 * What it can't show: a memory that is written only after changing for longer than these 2 to 5 seconds.
 * Exit codes: 0 STAYS, 3 EACH or SOME, 4 UNCLEAR, 1 stopped with an error or not enough writes left. */
#define main mouse_light
#include "../../v4/native/mouse_light.c"
#undef main
#ifndef MAIN /* the check has its own */
#define MAIN main
#endif

enum { COLORS = 25, MOST = COLORS + 3, RESERVE = 4, ENOUGH = 10, STEADY = 8, STAY_S = 30, STEP_MS = 200, GONE_MS = 3000, PATIENCE_S = 600 };
static int tried;

static int unclear(const char *why)
{
    printf("UNCLEAR  %s\n", why);
    return 4;
}

/* A color `step` tenths of the way round, seen from the hue of `base`: 60 to 300 degrees away, so never like it. */
static void color_of(int step, const uint8_t *base, uint8_t *color)
{
    const int r = base[0], g = base[1], b = base[2], high = r > g ? r > b ? r : b : g > b ? g : b, low = r < g ? r < b ? r : b : g < b ? g : b;
    const int span = high - low, hue = !span ? 0 : high == r ? 60 * (g - b) / span : high == g ? 120 + 60 * (b - r) / span : 240 + 60 * (r - g) / span;
    const int at = (hue + 360 + 60 + 240 * step / (COLORS - 1)) % 360;
    for (int i = 0; i < 3; i++) {
        const int away = abs((at - 120 * i + 540) % 360 - 180); /* degrees from pure red, green, blue */
        color[i] = (uint8_t)(away <= 60 ? 255 : away >= 120 ? 0 : 255 * (120 - away) / 60);
    }
}

/* One write, counted for the day by spend() as always. For it to pass the limit a minute, the others look older meanwhile. */
static int write_one(int fd, uint8_t command, const uint8_t *values)
{
    int64_t times[PER_YEAR], now = time_now();
    if (tried >= MOST)
        return -EDQUOT;
    tried++;
    memcpy(times, ledger.writes, sizeof times);
    for (int i = 0; i < PER_YEAR; i++)
        if (times[i] > now - MINUTE)
            ledger.writes[i] = now - MINUTE;
    int error = send_command(fd, command, values);
    for (int i = 0; i < PER_YEAR; i++)
        if (ledger.writes[i] == now - MINUTE)
            ledger.writes[i] = times[i];
    return save() ? error : -EIO;
}

static int left_today(void)
{
    int left = PER_DAY;
    for (int i = 0; i < PER_YEAR; i++)
        left -= ledger.writes[i] > time_now() - DAY;
    return left;
}

/* The lighting from before, on a mouse that was not unplugged. */
static int give_back(int fd, const uint8_t *before)
{
    int color = write_one(fd, SET_COLOR, before), effect = write_one(fd, SET_EFFECT, before + 3);
    return color ? color : effect;
}

/* Wait until the mouse is there again. Returns the ms it took, or -1. */
static int wait_for_mouse(char *path, size_t size)
{
    for (int ms = 0; ms < PATIENCE_S * 1000; ms += 20) {
        if (!find_mouse(path, size))
            return ms;
        usleep(20000);
    }
    return -1;
}

static int run(int fd, char *path, size_t size)
{
    static const uint8_t STILL[] = {STEADY, 0xFF, 0};
    uint8_t before[6], now[6], colors[COLORS][3];
    int error = read_both(fd, before), sent = 0, pulled = 0;
    if (error || left_today() < MOST + RESERVE) {
        close(fd);
        if (!error)
            printf("STOP     only %d changes are left today, this needs %d. Nothing was written\n", left_today(), MOST + RESERVE);
        return error ? error : 1;
    }
    printf("start    color %02x%02x%02x effect %02x%02x%02x, %d changes left today\n", before[0], before[1], before[2], before[3], before[4], before[5], left_today());
    printf("STEP 1   steady for %d s. Leave it plugged in\n", STAY_S);
    fflush(stdout);
    if (ledger.state == NEW || (ledger.state == SURE && memcmp(ledger.last, before, 6)))
        memcpy(ledger.first, before, 6);
    ledger.state = HALF;
    if (memcmp(before + 3, STILL, 3))
        error = write_one(fd, SET_EFFECT, STILL);
    for (int s = 0; !error && s < STAY_S; s++) {
        usleep(1000000);
        if (!(error = read_both(fd, now)) && (memcmp(now, before, 3) || memcmp(now + 3, STILL, 3)))
            error = -EBADMSG;
    }
    if (error) {
        give_back(fd, before);
        close(fd);
        return error;
    }
    printf("STEP 2   the colors change. Count one, two, then PULL THE PLUG\n");
    fflush(stdout);
    for (int i = 0; i < COLORS; i++)
        color_of(i, before, colors[i]);
    while (!error && sent < COLORS) {
        error = write_one(fd, SET_COLOR, colors[sent++]); /* one that failed may have arrived */
        usleep(STEP_MS * 1000 - PAUSE_US);
    }
    const int late = !error;
    for (int i = 0; !error && i < 100; i++, usleep(100000)) /* 10 s more */
        error = read_both(fd, now);
    if (!error) { /* still there: nobody pulled */
        error = give_back(fd, before);
        close(fd);
        return error ? error : unclear("nobody pulled the plug. The old lighting is back");
    }
    for (int i = 0; i < 50 && !(pulled = find_mouse(path, size) == -ENODEV); i++)
        usleep(20000);
    if (!pulled) /* it is there and doesn't answer */
        give_back(fd, before);
    close(fd);
    if (!pulled)
        return error;
    printf("STEP 3   it is gone after %d colors. Wait 5 s, then plug it in again\n", sent);
    fflush(stdout);
    const int gone = wait_for_mouse(path, size);
    if (gone < 0)
        return unclear("it was not plugged in again");
    for (int i = 0; i < 100; i++, usleep(50000)) /* it needs a moment */
        if ((fd = open_mouse(path)) >= 0) {
            error = read_both(fd, now);
            close(fd);
            if (!error)
                break;
        } else
            error = fd;
    if (error)
        return error;
    printf("back     after %d.%d s: color %02x%02x%02x effect %02x%02x%02x, %d writes in all\n", gone / 1000, gone / 100 % 10, now[0], now[1], now[2],
           now[3], now[4], now[5], tried);
    if (gone < GONE_MS)
        return unclear("it was gone for less than 3 s");
    if (late || sent < ENOUGH)
        return unclear(late ? "the plug was pulled after the last color" : "the plug was pulled too early");
    if (memcmp(now + 3, STILL, 3))
        return unclear("it did not even keep the effect that stayed");
    if (!memcmp(now, before, 3))
        return puts("STAYS    it kept the color that stayed, and none of the changing ones"), 0;
    for (int i = 0; i < sent; i++)
        if (!memcmp(now, colors[i], 3))
            return printf("%s     it kept changing color %d of %d\n", i >= sent - 3 ? "EACH" : "SOME", i + 1, sent), 3;
    return unclear("it has a color that is none of these");
}

int MAIN(void)
{
    char path[64] = "";
    int error = find_mouse(path, sizeof path);
    if (!error && !(error = open_ledger())) {
        int fd = open_mouse(path);
        error = fd < 0 ? fd : run(fd, path, sizeof path);
    }
    if (ledger_file >= 0)
        close(ledger_file);
    ledger_file = -1;
    if (error < 0)
        printf("STOP     %s, after %d writes\n", strerror(-error), tried);
    return error < 0 ? 1 : error;
}
