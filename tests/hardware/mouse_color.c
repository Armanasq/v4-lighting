/* Show one steady green on an MSI M99 Pro (04d9:a31c) for 12 seconds, then give back the lighting it had. Run it once, with
 * the owner watching:
 *
 *     gcc -std=gnu11 -O2 -Wall -Wextra -o mouse_color tests/hardware/mouse_color.c
 *     pkexec "$PWD/mouse_color" /dev/bus/usb/001/010          effect 8: one color on a sibling with the same release 3.06
 *     pkexec "$PWD/mouse_color" /dev/bus/usb/001/010 1        only if that was no steady green: effect 1, as on the MSI M99
 *     pkexec "$PWD/mouse_color" /dev/bus/usb/001/010 back ff00ff 0401ff       after a power cut or kill -9 only
 *
 * It needs no terminal. Ctrl+C and the like only end the waiting: the old lighting is given back all the same. Every change
 * may be stored in the mouse for good, so one run writes at most 6 times, usually 4.
 *
 * On a sibling the wheel flashes once after every change, in another color. That is normal.
 * Ask the owner afterwards: was it green, was it steady, and which lights were it: rear, shield, wheel?
 *
 * Pass criteria, written before the first run:
 *  before   the mouse is the known one, answers 80 with 03 06, and gives the same color and effect twice. The effect is one
 *           that may be written again. Otherwise nothing is written
 *  picture  the mouse says it has color 00 ff 00 and the effect asked for
 *  owner    sees one steady green, not magenta and no movement
 *  back     the mouse says it has the color and effect from the start; the owner sees the old lighting
 * Exit code: 0 all of it that a program can see; 1 stopped, nothing written; 2 something was wrong, but the old lighting is
 * back; 3 THE OLD LIGHTING IS NOT BACK, and the output says how to do it. */
#include <signal.h>
#include <stdio.h>
#include <time.h>

#include "../../v4/native/holtek_mouse.h"

enum { MOST_WRITES = 6, SECONDS = 12 };
static int writes;

static int spend(void) { return writes < MOST_WRITES && ++writes; }

static int wrong(const char *what, int error)
{
    printf("FAIL  %s: %s\n", what, strerror(-error));
    return error;
}

static int read_both(int fd, uint8_t *color, uint8_t *effect)
{
    int error = ask(fd, GET_COLOR, color);
    return error ? error : ask(fd, GET_EFFECT, effect);
}

static void show(const char *when, const uint8_t *color, const uint8_t *effect)
{
    printf("%s color %02x%02x%02x effect %02x%02x%02x\n", when, color[0], color[1], color[2], effect[0], effect[1], effect[2]);
}

/* Whether Ctrl+C or the like came within this time. These signals are blocked, so nothing else is ever cut short. */
static int stopped(const sigset_t *signals, int seconds)
{
    struct timespec time = {seconds, 0};
    return sigtimedwait(signals, NULL, &time) > 0;
}

/* Write what the mouse does not have, look again, and try once more. Two rounds are at most 4 writes. */
static int give_back(int fd, const uint8_t *color, const uint8_t *effect)
{
    uint8_t now[2][3];
    for (int round = 0; round < 3; round++) {
        int c = ask(fd, GET_COLOR, now[0]), e = ask(fd, GET_EFFECT, now[1]);
        if (!c && !e && !memcmp(now[0], color, 3) && !memcmp(now[1], effect, 3))
            return 0;
        if (round == 2)
            break;
        if (c || memcmp(now[0], color, 3))
            send_command(fd, SET_COLOR, color);
        if (e || memcmp(now[1], effect, 3))
            send_command(fd, SET_EFFECT, effect);
    }
    return -EIO;
}

static int three_bytes(const char *text, uint8_t *bytes)
{
    return strlen(text) == 6 && strspn(text, "0123456789abcdef") == 6 && sscanf(text, "%2hhx%2hhx%2hhx", bytes, bytes + 1, bytes + 2) == 3;
}

static int run(int count, char **arguments, const sigset_t *signals)
{
    uint8_t color[3], effect[3], picture[3] = {0x00, 0xFF, 0x00}, steady[3] = {8, 0xFF, 0}, now[2][3];
    const int back = count == 5 && !strcmp(arguments[2], "back");
    int error;
    if (count == 3 && !strcmp(arguments[2], "1"))
        steady[0] = 1;
    else if (back && (!three_bytes(arguments[3], color) || !three_bytes(arguments[4], effect) || !effect_allowed(effect[0], effect[1], effect[2])))
        return wrong("the color or the effect to give back", -EINVAL), 1;
    else if (count != 2 && !back)
        return wrong("arguments: /dev/bus/usb/BUS/DEVICE, then nothing, 1, or back COLOR EFFECT", -EINVAL), 1;
    if (strncmp(arguments[1], "/dev/bus/usb/", 13) || strstr(arguments[1], ".."))
        return wrong("this is not a USB device", -EINVAL), 1;

    int fd = open_mouse(arguments[1]);
    if (fd < 0)
        return wrong("this is not the known mouse, or it is in use", fd), 1;
    int result = 0;
    if (!back) {
        if ((error = read_both(fd, color, effect)))
            result = wrong("color and effect at the start", error);
        else if (show("start  ", color, effect), !effect_allowed(effect[0], effect[1], effect[2]))
            result = wrong("this effect could not be given back", -ERANGE);
        else if (stopped(signals, 0))
            result = wrong("stopped", -EINTR);
        if (result) {
            printf("STOP  nothing was written\n");
            close(fd);
            return 1;
        }
        printf("If this program is killed, give the lighting back with: back %02x%02x%02x %02x%02x%02x\n", color[0], color[1],
               color[2], effect[0], effect[1], effect[2]);
        fflush(stdout);
        if ((error = send_command(fd, SET_COLOR, picture)) || (error = send_command(fd, SET_EFFECT, steady)) ||
            (error = read_both(fd, now[0], now[1])))
            result = wrong("showing green", error);
        else if (show("picture", now[0], now[1]), memcmp(now[0], picture, 3) || memcmp(now[1], steady, 3))
            result = wrong("the mouse did not take green", -EBADMSG);
        else {
            printf("LOOK  steady green for %d seconds?\n", SECONDS);
            fflush(stdout);
            if (stopped(signals, SECONDS))
                result = wrong("stopped", -EINTR);
        }
    }
    error = give_back(fd, color, effect);
    close(fd);
    if (error) {
        printf("FAIL  THE OLD LIGHTING IS NOT BACK. Plug the mouse in again and run this with: back %02x%02x%02x %02x%02x%02x\n",
               color[0], color[1], color[2], effect[0], effect[1], effect[2]);
        return 3;
    }
    show("back   ", color, effect);
    printf("%s  %d writes\n", result ? "FAIL" : "PASS", writes);
    return result ? 2 : 0;
}

int main(int count, char **arguments)
{
    sigset_t signals;
    sigemptyset(&signals);
    for (const int *s = (const int[]){SIGINT, SIGTERM, SIGHUP, SIGQUIT, SIGTSTP, 0}; *s; s++)
        sigaddset(&signals, *s);
    signal(SIGPIPE, SIG_IGN); /* the reader of the output may go away */
    sigprocmask(SIG_BLOCK, &signals, NULL);
    int result = run(count, arguments, &signals);
    fflush(stdout);
    return result;
}
