/* Asks the allow-list of a driver on native/hid_light.h, built with sanitizers. DRIVER is its .c file. Reads lines
 * "way hex" and prints 1 for a report that may go out and 0 for one that may not; "k hex" asks whether a descriptor has keys. */
#include <stdio.h>
#include DRIVER

/* What may go out can depend on what the device said, so the driver first opens a simulated one: node, release. */
int main(int count, char **words)
{
    static char line[2 * HL_REPORT + 16];
    int error = 0;
    struct hl *h = count == 3 ? hl_open(words[1], (int)strtol(words[2], NULL, 16), &error) : NULL;
    if (!h || h->lights != LIGHTS)
        return fprintf(stderr, "not opened (%d), or not %d lights\n", error, LIGHTS), 1;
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
