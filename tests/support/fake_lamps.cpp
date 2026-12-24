/* Test only: loaded with LD_PRELOAD, it puts Microsoft's own example of a LampArray (ArduinoHidForWindows, MIT) in
 * place of a USB device. Their LampArray.ino and Microsoft_HidLampArray.cpp are compiled unchanged; this file is the
 * Arduino around them: one class for USB, one for the strip of lights, and the hidraw calls.
 *
 * The "device" is a folder with node (opened by the driver). The strip is written to strip, 4 bytes (0, R, G, B) a
 * light, each time it is shown, and every report to sent: 8 bytes monotonic time in ns, 8 bytes size, the report.
 * A file named gone makes every call fail, and mute the ones that read. */
#ifndef FAKE_ARDUINO
#define FAKE_ARDUINO
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#define PROGMEM
#define USBCON
#define NEO_GRBW 0
#define NEO_KHZ800 0

struct Microsoft_HidDevice {
    static inline Microsoft_HidDevice *it;
    const uint8_t *descriptor, *reply = nullptr;
    size_t size, length = 0;
    uint8_t answer[256];
    Microsoft_HidDevice(const uint8_t *d, size_t n) : descriptor(d), size(n) { it = this; }
    void SendFeatureReport(const void *report, size_t n) { memcpy(answer, report, length = n); }
    virtual void ProcessReceivedGetFeatureReport(uint8_t) {}
    virtual void ProcessReceivedSetFeatureReport(uint8_t, uint8_t *, uint16_t) {}
};

struct Adafruit_NeoPixel {
    uint32_t light[256] = {}, count;
    Adafruit_NeoPixel(int n, int, int) : count((uint32_t)n) {}
    static uint32_t Color(uint8_t r, uint8_t g, uint8_t b) { return (uint32_t)(r << 16 | g << 8 | b); }
    void begin() {}
    void clear() {}
    void fill(uint32_t color, int first, int n) { while (n-- > 0) light[first++] = color; }
    uint32_t getPixelColor(int i) { return light[i]; }
    void setPixelColor(int i, uint32_t color) { light[i] = color; }
    void show();
};
#else /* the second time, after Microsoft's files */
#include <cerrno>
#include <cstdarg>
#include <cstdio>
#include <dlfcn.h>
#include <linux/hidraw.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>

static char folder[4096];

/* The path of a file in the folder of this device, or NULL if fd is something else. */
static const char *file(int fd, const char *name)
{
    static thread_local char path[4200];
    char link[64];
    snprintf(link, sizeof link, "/proc/self/fd/%d", fd);
    ssize_t n = readlink(link, path, 4096);
    if (n < 5 || memcmp(path + n - 5, "/node", 5))
        return nullptr;
    path[n - 4] = 0;
    strcpy(folder, path);
    strcpy(path + n - 4, name);
    return path;
}

void Adafruit_NeoPixel::show()
{
    char path[4200];
    snprintf(path, sizeof path, "%sstrip", folder);
    FILE *f = *folder ? fopen(path, "wb") : nullptr;
    for (uint32_t i = 0; f && i < count; i++) {
        uint8_t color[4] = {0, (uint8_t)(light[i] >> 16), (uint8_t)(light[i] >> 8), (uint8_t)light[i]};
        fwrite(color, 1, 4, f);
    }
    if (f)
        fclose(f);
}

extern "C" int ioctl(int fd, unsigned long request, ...)
{
    va_list list;
    va_start(list, request);
    void *data = va_arg(list, void *);
    va_end(list);
    Microsoft_HidDevice *device = Microsoft_HidDevice::it;
    const size_t size = _IOC_SIZE(request);
    if (_IOC_TYPE(request) != 'H' || !file(fd, ""))
        return ((int (*)(int, unsigned long, ...))dlsym(RTLD_NEXT, "ioctl"))(fd, request, data);
    if (!access(file(fd, "gone"), F_OK))
        return errno = ENODEV, -1;
    static bool started = false;
    if (!started)
        setup();
    started = true;
    uint8_t *report = (uint8_t *)data;
    switch (_IOC_NR(request)) {
    case 1:
        *(int *)data = (int)device->size;
        return 0;
    case 2:
        memcpy(((hidraw_report_descriptor *)data)->value, device->descriptor, device->size);
        return 0;
    case 6: {
        timespec t;
        clock_gettime(CLOCK_MONOTONIC, &t);
        int64_t head[2] = {t.tv_sec * 1000000000ll + t.tv_nsec, (int64_t)size};
        FILE *f = fopen(file(fd, "sent"), "ab");
        fwrite(head, 1, sizeof head, f);
        fwrite(report, 1, size, f);
        fclose(f);
        uint8_t copy[256] = {};
        memcpy(copy, report, size);
        device->ProcessReceivedSetFeatureReport(report[0], copy, (uint16_t)size);
        loop();
        return (int)size;
    }
    case 7:
        if (!access(file(fd, "mute"), F_OK))
            return errno = ETIMEDOUT, -1;
        device->length = 0;
        device->ProcessReceivedGetFeatureReport(report[0]);
        if (device->length > size) /* as the kernel: no more than was asked for */
            device->length = size;
        memcpy(data, device->answer, device->length);
        return (int)device->length;
    }
    return errno = ENOTTY, -1;
}
#endif
