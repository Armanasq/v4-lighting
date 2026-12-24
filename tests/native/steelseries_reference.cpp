// Lets OpenRGB's own MSILaptopController::SetLEDs() write the fixed picture of steelseries_check.c to a
// stand-in for the keyboard. Built and run in a sandbox by steelseries_reference.sh, never by the app.
// Arguments: the key codes in the order of the driver. Prints the digest, or with DUMP set the reports.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include "MSILaptopController.h"

static uint64_t digest = 14695981039346656037ull;
static int put(const unsigned char *data, size_t size)
{
    for (size_t i = 0; i < size; i++) {
        digest = (digest ^ data[i]) * 1099511628211ull;
        if (getenv("DUMP"))
            printf("%02x%s", data[i], i + 1 == size ? "\n" : "");
    }
    return (int)size;
}
extern "C" {
int hid_send_feature_report(hid_device *, const unsigned char *data, size_t size) { return put(data, size); }
int hid_write(hid_device *, const unsigned char *data, size_t size) { return put(data, size); }
int hid_get_serial_number_string(hid_device *, wchar_t *, size_t) { return -1; }
void hid_close(hid_device *) {}
}

int main(int count, char **arguments)
{
    std::vector<led> leds;
    std::vector<RGBColor> colors;
    for (int i = 1; i < count; i++) {
        led key;
        key.value = (unsigned)strtoul(arguments[i], nullptr, 16);
        const unsigned at = key.value * 3;
        leds.push_back(key);
        colors.push_back(ToRGBColor((at * 7 + 3) & 255, ((at + 1) * 7 + 3) & 255, ((at + 2) * 7 + 3) & 255));
    }
    MSILaptopController(nullptr, "stand-in", "keyboard", MSI_LAPTOP_KLC).SetLEDs(leds, colors);
    printf("%016llx\n", (unsigned long long)digest);
}
