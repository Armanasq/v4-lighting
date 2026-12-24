/* Asks the allow-list of a driver on native/hid_light.h, built with sanitizers. DRIVER is its .c file. Its
 * arguments are the node of a simulated device (support/fake_hid.c is built in), its release and how many lights hang on each output, if the user says so.
 * After it has opened that, it reads lines "way hex" and prints 1 for a report that may go out and 0 for one that may not; "k hex"
 * asks whether a descriptor has keys. */
#include <stdio.h>
#include DRIVER

int main(int argc, char **argv)
{
    static char line[2 * HL_REPORT + 16];
    int outputs[HL_OUTPUTS] = {0}, count = 0, error = 0;
    for (; count < HL_OUTPUTS && count + 3 < argc; count++)
        outputs[count] = atoi(argv[count + 3]);
    struct hl *h = hl_open(argc > 2 ? argv[1] : "", argc > 2 ? (int)strtol(argv[2], NULL, 16) : 0, &error, outputs, count);
    if (!h || h->lights != LIGHTS)
        return fprintf(stderr, "error %d, %d lights\n", error, h ? h->lights : 0), 2;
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
    hl_close(h);
}
