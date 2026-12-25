/* Test only: a keyboard with the original firmware functions that light it, for qmk_check.c. tests/qmk_check.py compiles this with files of
 * vial-qmk, Keychron's qmk_firmware or qmk_firmware (GPL-2.0-or-later), which are not part of this repository. What is here instead of the rest of
 * the firmware is only what they call for the light. Everything else, as for keys, macros and the bootloader, is missing, so calling it crashes.
 */
#include <inttypes.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
#define PACKED __attribute__((packed))
#define PROGMEM
#define pgm_read_word(p) (*(p))
#define RAW_ENABLE
#define DYNAMIC_KEYMAP_ENABLE
#define QMK_BUILDDATE "2026-01-01-00:00:00"
#define QMK_KEYCODES_VERSION_BCD 0
#define BUILD_ID 0
#define VIA_EEPROM_MAGIC_ADDR 0
#define VIA_EEPROM_LAYOUT_OPTIONS_ADDR 0
#define QK_MACRO 0x7700
#define QK_MACRO_MAX 0x777F
#define KC_NO 0
typedef struct { struct { bool pressed; } event; } keyrecord_t;
typedef uint32_t matrix_row_t;
enum { MATRIX_ROWS = 6, MATRIX_COLS = 16 };
#include "color.c"

#define RGB_MATRIX_ENABLE
#ifdef KEYCHRON
#    define RGB_MATRIX_LED_COUNT 87
#else
#    define RGB_MATRIX_LED_COUNT 104
#endif
#define RGB_MATRIX_MAXIMUM_BRIGHTNESS 200
typedef struct { uint8_t enable, mode; hsv_t hsv; uint8_t speed, flags; } rgb_config_t;
int stored; /* how often something was stored */
#ifndef SHOWN /* the effect that is there before */
#    define SHOWN 7
#endif
#ifndef BRIGHT /* and its brightness */
#    define BRIGHT 150
#endif
#ifdef OFF
#    define ON 0
#else
#    define ON 1
#endif
rgb_config_t rgb_matrix_config = {ON, SHOWN, {33, 210, BRIGHT}, 90, 0};
static const rgb_config_t kept = {ON, SHOWN, {33, 210, BRIGHT}, 90, 0}; /* what it would show after it was unplugged */
struct { uint8_t matrix_co[MATRIX_ROWS][MATRIX_COLS]; struct { uint8_t x, y; } point[RGB_MATRIX_LED_COUNT]; uint8_t flags[RGB_MATRIX_LED_COUNT]; } g_led_config;

/* As in quantum/rgb_matrix/rgb_matrix.c: the values change only while it is on, and _noeeprom stores nothing. */
enum { EFFECTS = 25 };
static uint8_t scale8(uint8_t i, uint8_t scale) { return (uint8_t)((i * (1 + scale)) >> 8); }
static uint8_t rgb_matrix_get_hue(void) { return rgb_matrix_config.hsv.h; }
static uint8_t rgb_matrix_get_sat(void) { return rgb_matrix_config.hsv.s; }
static uint8_t rgb_matrix_get_val(void) { return rgb_matrix_config.hsv.v; }
static uint8_t rgb_matrix_get_speed(void) { return rgb_matrix_config.speed; }
static uint8_t rgb_matrix_get_mode(void) { return rgb_matrix_config.mode; }
static bool rgb_matrix_is_enabled(void) { return rgb_matrix_config.enable; }
static void rgb_matrix_mode_noeeprom(uint8_t mode) { if (rgb_matrix_config.enable) rgb_matrix_config.mode = mode < 1 ? 1 : mode >= EFFECTS ? EFFECTS - 1 : mode; }
static void rgb_matrix_set_speed_noeeprom(uint8_t speed) { rgb_matrix_config.speed = speed; }
static void rgb_matrix_sethsv_noeeprom(uint8_t h, uint8_t s, uint8_t v)
{
    if (rgb_matrix_config.enable)
        rgb_matrix_config.hsv = (hsv_t){h, s, v > RGB_MATRIX_MAXIMUM_BRIGHTNESS ? RGB_MATRIX_MAXIMUM_BRIGHTNESS : v};
}
/* Keychron's own file (57e682ca, rgb_matrix.c lines 576 to 616 and 761 to 769) lets nothing that is switched on be darker than 48, the number in its
 * keychron_common.mk line 29. So "effect", which switches on first, makes a dark keyboard bright. */
static void at_least(void)
{
#ifdef KEYCHRON
    while (rgb_matrix_config.enable && rgb_matrix_config.hsv.v < 48)
        rgb_matrix_sethsv_noeeprom(rgb_matrix_config.hsv.h, rgb_matrix_config.hsv.s, (uint8_t)(rgb_matrix_config.hsv.v + 16)); /* RGB_MATRIX_VAL_STEP */
#endif
}
static void rgb_matrix_enable_noeeprom(void) { rgb_matrix_config.enable = 1, at_least(); }
static void rgb_matrix_disable_noeeprom(void) { rgb_matrix_config.enable = 0; }
static void rgb_matrix_toggle_noeeprom(void) { rgb_matrix_config.enable ^= 1, at_least(); }
static void eeconfig_force_flush_rgb_matrix(void) { stored++; }
static uint8_t rgb_matrix_map_row_column_to_led(uint8_t row, uint8_t column, uint8_t *led)
{
    if (row >= MATRIX_ROWS) /* the firmware reads behind its table here, in its own constants */
        return *led = 3, 1;
    if (g_led_config.matrix_co[row][column] == 255)
        return 0;
    return *led = g_led_config.matrix_co[row][column], 1;
}
/* A full keyboard: columns 0 to 9 of rows 2 to 4 are the letters. */
uint16_t dynamic_keymap_get_keycode(uint8_t layer, uint8_t row, uint8_t column)
{
    static const char LETTERS[3][11] = {"QWERTYUIOP", "ASDFGHJKL;", "ZXCVBNM,./"};
    if (layer || row >= MATRIX_ROWS || column >= MATRIX_COLS)
        return KC_NO;
    char letter = row >= 2 && row <= 4 && column < 10 ? LETTERS[row - 2][column] : 0;
    return letter >= 'A' && letter <= 'Z' ? (uint16_t)(letter - 'A' + 4) : 0x5220;
}

static uint8_t answer[32];
static int answered;
static void raw_hid_send(uint8_t *data, uint8_t length) { memcpy(answer, data, length); answered = length; }

#if defined(VIAL)
enum { RGB_MATRIX_VIALRGB_DIRECT = 2, RGB_MATRIX_SOLID_COLOR = 1, RGB_MATRIX_CYCLE_ALL = 7 };
#    define VIAL_RAW_EPSIZE 32
#    define VIAL_ENABLE
#    define VIALRGB_ENABLE
#    define RGB_MATRIX_EFFECT_VIALRGB_DIRECT
#    define RGB_MATRIX_EFFECT_SOLID_COLOR
#    define RGB_MATRIX_EFFECT_CYCLE_ALL
int vial_unlocked, vial_unlock_in_progress;
enum { vial_get_keyboard_id, vial_get_size, vial_get_def, vial_get_unlock_status = 5, vial_unlock_start, vial_unlock_poll };
#    include "vialrgb.c"
#    include "via.c"
#elif defined(KEYCHRON)
#    define QMK_KEYBOARD_H "color.h"
#    define KEYCHRON_RGB_ENABLE
#    define EECONFIG_SIZE_CUSTOM_RGB 1024
#    define EECONFIG_BASE_CUSTOM_RGB 0
#    define EECONFIG_RGB_MATRIX 0
#    define EECONFIG_KEYBOARD 0
#    define EECONFIG_KB_DATA_VERSION 0
#    define EFFECT_LAYERS 2
#    define EFFECTS_PER_LAYER 5
enum { RGB_MATRIX_CUSTOM_PER_KEY_RGB = 23, RGB_MATRIX_CUSTOM_MIXED_RGB = 24, UG_HUEU = 1, UG_SATD, UG_SPDU, UG_SPDD, UG_VALU, UG_VALD };
#    define RGB_MATRIX_SPD_STEP 16
#    define RGB_MATRIX_VAL_STEP 16
static uint8_t memory[4096]; /* its EEPROM */
#    define eeprom_update_block(from, to, size) (stored++, (void)(from))
#    define eeprom_write_byte(to, value) (stored++, (void)(value))
#    define eeprom_update_dword(to, value) (stored++)
#    define eeprom_read_block(to, from, size) memcpy(to, memory + (size_t)(from), size)
#    include "keychron_rgb.c"
uint8_t retail_demo_enable, per_key_rgb_type = 3, regions[RGB_MATRIX_LED_COUNT], rgb_regions[RGB_MATRIX_LED_COUNT], default_region[RGB_MATRIX_LED_COUNT];
HSV per_key_led[RGB_MATRIX_LED_COUNT], default_per_key_led[RGB_MATRIX_LED_COUNT];
effect_config_t effect_list[EFFECT_LAYERS][EFFECTS_PER_LAYER];
void update_mixed_rgb_effect_count(void) {}
#    include "via.c"
/* In place of kc_raw_hid_rx() in keychron_raw_hid.c, which sees each message before VIA does. */
static bool own(uint8_t *data, uint8_t length)
{
    if (data[0] == 0xA2)
        data[1] = 0, data[2] = 0x81, data[3] = 3;
    else if (data[0] == 0xA8)
        kc_rgb_matrix_rx(true, data, length);
    else
        return false;
    return raw_hid_send(data, length), true;
}
#else
#    include "via.c"
#endif

void firmware_start(void)
{
    for (int i = 0; i < MATRIX_ROWS * MATRIX_COLS; i++)
        g_led_config.matrix_co[i / MATRIX_COLS][i % MATRIX_COLS] = i < RGB_MATRIX_LED_COUNT ? (uint8_t)i : 255;
    for (int i = 0; i < RGB_MATRIX_LED_COUNT; i++) {
        g_led_config.point[i].x = (uint8_t)(i % MATRIX_COLS * 14);
        g_led_config.point[i].y = (uint8_t)(i / MATRIX_COLS * 12);
    }
#ifdef KEYCHRON
    for (int i = 0; i < RGB_MATRIX_LED_COUNT; i++)
        per_key_led[i] = (HSV){(uint8_t)(i * 3), (uint8_t)(255 - i), 77};
#endif
}

/* One message. Returns the size of the answer. */
int firmware(const uint8_t message[32], uint8_t reply[32])
{
    uint8_t *data = __builtin_malloc(32); /* of its own, so that a write behind it is found */
    memcpy(data, message, 32);
    answered = 0;
#ifdef KEYCHRON
    if (!own(data, 32))
        raw_hid_receive(0, data, 32);
#else
    raw_hid_receive(data, 32);
#endif
    __builtin_free(data);
    memcpy(reply, answer, 32);
    return answered;
}

/* A new effect starts with its first picture. Keychron then takes the stored values again: rgb_matrix.c, rgb_task_render(). */
void firmware_render(void)
{
    static uint8_t last = SHOWN;
#ifdef KEYCHRON
    if (last != rgb_matrix_config.mode)
        rgb_matrix_config.hsv = kept.hsv, rgb_matrix_config.speed = kept.speed;
#endif
    last = rgb_matrix_config.mode;
}

/* What a light shows, or 0 if it isn't what the driver sends to it. Then what else is there, to be compared before and after. */
int firmware_light(int i, uint8_t rgb[3])
{
    hsv_t hsv = rgb_matrix_config.hsv;
#if defined(VIAL)
    hsv = g_direct_mode_colors[i];
    int own = rgb_matrix_config.mode == RGB_MATRIX_VIALRGB_DIRECT;
#elif defined(KEYCHRON)
    hsv = (hsv_t){per_key_led[i].h, per_key_led[i].s, hsv.v}; /* per_key_rgb.c, per_key_rgb_solid(): the brightness of all */
    int own = rgb_matrix_config.mode == RGB_MATRIX_CUSTOM_PER_KEY_RGB && per_key_rgb_type == PER_KEY_RGB_SOLID;
#else
    int own = rgb_matrix_config.mode == 1;
#endif
    rgb_t color = hsv_to_rgb(hsv);
    memcpy(rgb, &color, 3);
    return own && rgb_matrix_config.enable;
}
void firmware_switch(int on) { on ? rgb_matrix_enable_noeeprom() : rgb_matrix_disable_noeeprom(); }
#ifdef KEYCHRON
void firmware_set(const uint8_t *was)
{
    memcpy(&rgb_matrix_config, was, sizeof rgb_matrix_config);
    per_key_rgb_type = was[sizeof rgb_matrix_config];
    memcpy(per_key_led, was + sizeof rgb_matrix_config + 1, sizeof per_key_led);
}
#else
void firmware_set(const uint8_t *was) { memcpy(&rgb_matrix_config, was, sizeof rgb_matrix_config); }
#endif
int firmware_state(uint8_t *out)
{
    memcpy(out, &rgb_matrix_config, sizeof rgb_matrix_config);
    int size = sizeof rgb_matrix_config;
#ifdef KEYCHRON
    out[size++] = per_key_rgb_type;
    memcpy(out + size, per_key_led, sizeof per_key_led);
    size += sizeof per_key_led;
#endif
    return size;
}
