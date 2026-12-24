/* Asks the allow-list of a driver on native/hid_light.h, built with sanitizers. DRIVER is its .c file. Reads lines
 * "way hex" and prints 1 for a report that may go out and 0 for one that may not; "k hex" asks whether a descriptor has keys.
 * With a node and a release it asks as the driver is after it opened that simulated device (support/fake_hid.c, loaded before). */
#include <stdio.h>
#include DRIVER

int main(int argc, char **argv)
{
    static char line[2 * HL_REPORT + 16];
    static struct hl plain = {.lights = LIGHTS, .facts = {.vendor = VENDOR, .product = PRODUCT}, .outputs = {OUTPUTS}};
    int error = 0;
    struct hl *h = argc > 2 ? hl_open(argv[1], (int)strtol(argv[2], NULL, 16), &error, NULL, 0) : &plain;
    if (!h)
        return 1;
    while (fgets(line, sizeof line, stdin)) {
        size_t size = (strcspn(line, "\n") - 2) / 2;
        uint8_t *report = malloc(size ? size : 1); /* its exact size, so that a read behind it is found */
        for (size_t i = 0; i < size; i++) {
            unsigned value = 0;
            sscanf(line + 2 + 2 * i, "%2x", &value);
            report[i] = (uint8_t)value;
        }
        enum hl_way way = *line == 'o' ? HL_OUTPUT : *line == 'f' ? HL_FEATURE : HL_ASK;
        puts((*line == 'k' ? hl_has_keys(report, size) : FAMILY.allowed(h, way, report, size)) ? "1" : "0");
        free(report);
    }
}
