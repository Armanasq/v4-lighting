/* Runs a driver against the original firmware functions of qmk_firmware.c, in one program and with sanitizers. DRIVER is its .c file, see
 * tests/qmk_check.py for what must come out. Prints what it measured. */
#include <errno.h>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <poll.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

void firmware_start(void), firmware_render(void), firmware_switch(int on), firmware_set(const uint8_t *was);
int firmware(const uint8_t message[32], uint8_t reply[32]), firmware_light(int i, uint8_t rgb[3]), firmware_state(uint8_t *out);
extern int stored;

static const uint8_t DESCRIBED[] = {0x06, 0x60, 0xFF, 0x09, 0x61, 0xA1, 0x01, 0x09, 0x62, 0x15, 0x00, 0x26, 0xFF, 0x00, 0x95, 0x20, 0x75, 0x08, 0x81, 0x02,
                                    0x09, 0x63, 0x15, 0x00, 0x26, 0xFF, 0x00, 0x95, 0x20, 0x75, 0x08, 0x91, 0x02, 0xC0};
static uint8_t reply[32];
static int waiting, messages, rendering = 1, glare; /* glare: the brightest that a light was after any message since it was set to 0 */

static int line = -1, hurry; /* line: of a driver in a process of its own, the way to the keyboard, which goes on living in this one. hurry: no gaps */

static int is_file(int fd) { struct stat about; return !fstat(fd, &about) && S_ISREG(about.st_mode); } /* the memory of hl_recall() */
static int sim_nanosleep(const struct timespec *wait, struct timespec *left) { return hurry ? 0 : nanosleep(wait, left); }
static int sim_ioctl(int fd, unsigned long request, void *out)
{
    (void)fd;
    switch (_IOC_NR(request)) {
    case 1: *(int *)out = sizeof DESCRIBED; return 0;
    case 2: memcpy(((struct hidraw_report_descriptor *)out)->value, DESCRIBED, sizeof DESCRIBED); return 0;
    case 3: *(struct hidraw_devinfo *)out = (struct hidraw_devinfo){BUS_USB, 0x3434, 0x0E20}; return 0;
    case 5: strcpy(out, "usb-1/input1"); return 13;
    case 8: strcpy(out, "vial:f64c2b3c"); return 14;
    }
    return errno = EINVAL, -1;
}
static ssize_t sim_write(int fd, const uint8_t *report, size_t size)
{
    if (is_file(fd))
        return write(fd, report, size);
    if (size != 33 || *report)
        return errno = EINVAL, -1;
    if (line >= 0)
        return waiting = write(line, report + 1, 32) == 32 && read(line, reply, 32) == 32, waiting ? 33 : (errno = EIO, -1);
    messages++;
#ifdef SLOW
    usleep(5000);
#endif
    waiting = firmware(report + 1, reply);
    if (rendering)
        firmware_render();
    uint8_t is[3];
    firmware_light(0, is);
    for (int c = 0; c < 3; c++)
        glare = is[c] > glare ? is[c] : glare;
    return 33;
}
static ssize_t sim_read(int fd, void *out, size_t size) { if (is_file(fd)) return read(fd, out, size); memcpy(out, reply, 32); waiting = 0; return 32; }
static int sim_poll(struct pollfd *one, int count, int wait) { (void)count; (void)wait; one->revents = POLLIN; return waiting ? 1 : 0; }
#define ioctl(fd, request, out) sim_ioctl(fd, request, (void *)(uintptr_t)(out))
#define write sim_write
#define read sim_read
#define poll sim_poll
#define nanosleep sim_nanosleep
#include DRIVER

/* The largest difference of a channel. `level` in 255 is the brightest that the keyboard lets a light be. */
static int off(const uint8_t *rgb, int lights, int level, int *shows)
{
    int worst = 0, most = 0;
    for (int i = 0; i < lights * 3; i++)
        most = rgb[i] > most ? rgb[i] : most;
    for (int i = 0; i < lights; i++, rgb += 3) {
        uint8_t is[3];
        int value = rgb[0] > rgb[1] ? rgb[0] : rgb[1];
        value = rgb[2] > value ? rgb[2] : value;
        *shows += firmware_light(i, is);
#ifdef ONE_BRIGHTNESS /* each light is as bright as the brightest, so only its hue and saturation are compared; dark ones hardly have any */
        if (value < 128)
            continue;
#else
        most = value ? value : 1;
#endif
        for (int c = 0; c < 3; c++) {
            int wanted = rgb[c] * most / (value ? value : 1) * level / 255;
            worst = abs(is[c] - wanted) > worst ? abs(is[c] - wanted) : worst;
        }
    }
    return worst;
}

/* A driver in a process of its own is killed after its message number `last`: the keyboard has got it if it `arrives`, the driver never hears that. Returns how many
 * messages came, fewer if it ended before. It opens the keyboard, sends two frames and, if it `closes`, gives the light back. */
#undef read
#undef write
static int killed(int last, int closes, int arrives)
{
    int pair[2], count = 0;
    uint8_t message[32], back[32];
    if (socketpair(AF_UNIX, SOCK_SEQPACKET, 0, pair))
        return -1;
    pid_t driver = fork();
    if (!driver) {
        uint8_t rgb[256 * 3];
        int error = 0;
        close(pair[0]);
        line = pair[1];
        struct hl *h = hl_open("/dev/null", 0, &error, NULL, 0);
        for (int f = 0; h && f < 2; f++) {
            for (size_t i = 0; i < sizeof rgb; i++)
                rgb[i] = (uint8_t)(60 + (i * 37 + (size_t)f * 91) % 150);
            hl_frame(h, rgb, (size_t)hl_lights(h) * 3);
        }
        if (h && closes)
            hl_release(h);
        _exit(0);
    }
    close(pair[1]);
    while (count < last && read(pair[0], message, 32) == 32) {
        if (++count < last || arrives) {
            firmware(message, back);
            firmware_render();
        }
        if (count < last && write(pair[0], back, 32) != 32)
            break;
    }
    kill(driver, SIGKILL);
    waitpid(driver, NULL, 0);
    close(pair[0]);
    return count;
}

/* The keyboard is opened anew. Returns the error, or whether the light is as it was `before`; frame: with a frame of its own in between. */
static int anew(const uint8_t *before, size_t size, int frame)
{
    static uint8_t after[4096], rgb[256 * 3];
    int error = 0;
    struct hl *h = hl_open("/dev/null", 0, &error, NULL, 0);
    if (!h)
        return error;
    memset(rgb, 99, sizeof rgb);
    if (frame)
        error = hl_frame(h, rgb, (size_t)hl_lights(h) * 3);
    error = error ? error : hl_release(h);
    hl_close(h);
    firmware_state(after);
    return error ? error : !memcmp(before, after, size);
}

static int memory(int what) /* its first byte, the effect, becomes `what`; returns what it was */
{
    char path[300];
    uint8_t was = 0, now = (uint8_t)what;
    snprintf(path, sizeof path, "%s/v4-lighting/lights-3434-0e20-usb-1_input1", getenv("XDG_RUNTIME_DIR"));
    int file = open(path, O_RDWR);
    if (file < 0 || pread(file, &was, 1, 0) != 1 || pwrite(file, &now, 1, 0) != 1)
        return -1;
    return close(file), was;
}

int main(void)
{
    static uint8_t before[4096], after[4096], rgb[256 * 3];
    int error = 0, worst = 0, frames = 40, shows = 0;
    firmware_start();
    int size = firmware_state(before);
    struct timespec begin;
    clock_gettime(CLOCK_MONOTONIC, &begin);
    struct hl *h = hl_open("/dev/null", 0, &error, NULL, 0);
    if (!h) {
        firmware_state(after);
        return printf("{\"error\": %d, \"ms\": %d, \"untouched\": %d, \"stored\": %d}\n", error, (int)(hl_since(&begin) / HL_MS), !memcmp(before, after, (size_t)size), stored), 0;
    }
    int lights = hl_lights(h), opening = messages, keys = 0;
    for (int i = 0; i < lights; i++) {
        int32_t place[3];
        keys += !hl_place(h, i, place) && place[2];
    }
    firmware_state(after);
    int untouched = !memcmp(before, after, (size_t)size);
    srand(5);
    messages = 0;
    error |= hl_release(h);
    int idle = messages; /* what it sends to give back a light that it never set */
    messages = 0;
    for (int f = 0; f < frames; f++) {
        for (int i = 0; i < lights * 3; i++)
            rgb[i] = (uint8_t)rand();
        error |= hl_frame(h, rgb, (size_t)lights * 3);
        int here = off(rgb, lights, 200, &shows);
        worst = here > worst ? here : worst;
    }
    int each = messages / frames;
    memset(rgb, 0, sizeof rgb);
    error |= hl_frame(h, rgb, (size_t)lights * 3);
    int dark = 0;
    for (int i = 0; i < lights; i++) {
        uint8_t is[3];
        firmware_light(i, is);
        dark = is[0] > dark ? is[0] : is[1] > dark ? is[1] : is[2] > dark ? is[2] : dark;
    }
    usleep(1050000); /* now the driver sends all of it again */
    messages = glare = 0;
    error |= hl_frame(h, rgb, (size_t)lights * 3);
    int again = messages, flash = glare;
    error |= hl_release(h);
    firmware_state(after);
    int back = !memcmp(before, after, (size_t)size);
    /* The keyboard draws nothing until the first frame is through; then the driver has a second to put it right. */
    int late = 0, ignored = 0;
    rendering = 0;
    for (int i = 0; i < lights * 3; i++)
        rgb[i] = (uint8_t)(255 - i % 90);
    error |= hl_frame(h, rgb, (size_t)lights * 3);
    firmware_render();
    usleep(1050000);
    error |= hl_frame(h, rgb, (size_t)lights * 3);
    late = off(rgb, lights, 200, &ignored);
    error |= hl_release(h);
    hl_close(h);
    /* Killed after each message from the first of a frame on, opened anew. Then the same, but the light was switched off meanwhile. */
    firmware_state(before);
    hurry = rendering = 1;
    int all = killed(1 << 20, 1, 1), kills = 0, lost = 0, lost_closing = 0, refused = 1;
    firmware_state(after);
    lost += !!memcmp(before, after, (size_t)size);
    int frames_end = killed(1 << 20, 0, 1);
    lost += anew(before, (size_t)size, 0) != 1;
    for (int last = opening + 1; last <= all; last++)
        for (int way = 0; way < 4; way++, kills++) {
            int came = killed(last, 1, way & 1), good = anew(before, (size_t)size, way >> 1) == 1;
            *(last > frames_end ? &lost_closing : &lost) += came != last || !good;
            firmware_set(before);
                }
    killed(frames_end, 0, 1);
    firmware_switch(0);
    int dark_state = firmware_state(after);
    refused &= anew(before, (size_t)size, 0) == -ESHUTDOWN && firmware_state(rgb) == dark_state && !memcmp(rgb, after, (size_t)size);
    firmware_switch(1);
    int effect = memory(0);
    firmware_state(after);
    refused &= effect > 0 && anew(before, (size_t)size, 0) == -ESHUTDOWN && firmware_state(rgb) == dark_state && !memcmp(rgb, after, (size_t)size);
    refused &= memory(effect) == 0 && anew(before, (size_t)size, 0) == 1;
    printf("{\"kills\": %d, \"lost\": %d, \"lost_closing\": %d, \"refused\": %d, \"error\": %d, \"lights\": %d, \"keys\": %d, \"opening\": %d, \"untouched\": %d, \"worst\": %d, \"shows\": %d, \"each\": %d, \"dark\": %d, \"back\": %d, "
           "\"late\": %d, \"stored\": %d, \"again\": %d, \"flash\": %d, \"idle\": %d}\n", kills, lost, lost_closing, refused, error, lights, keys, opening, untouched, worst, shows == frames * lights, each, dark, back, late, stored, again, flash, idle);
    return 0;
}
