#!/bin/sh
# Checks the light driver without touching a real device. Usage:
#   OPENRAZER_SRC=/path/to/openrazer tests/native/driver_check.sh [seed]
# Passes only if: the driver builds as the app builds it and exports only what is listed here, gcc -fanalyzer
# (and cppcheck, if installed) say nothing, driver_check.c passes, and driver_check.c fails, for the
# expected reason, on every deliberately broken copy of the driver. Without OPENRAZER_SRC everything
# but the comparison with OpenRazer's own reports is checked, and the last line says so. See driver_check.c for its criteria.
set -u
here=$(cd "$(dirname "$0")" && pwd) || exit 1
driver=$here/../../v4/native/v4hid.c
work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT
cc=${CC:-gcc}
export ASAN_OPTIONS=detect_leaks=1:abort_on_error=0 UBSAN_OPTIONS=halt_on_error=1
bad=0
fail() { echo "FAIL  $*"; bad=1; }
extra=
check() { # driver, program, more flags
    "$cc" -std=gnu11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -pthread \
        ${3:-} -DDRIVER="\"$1\"" -o "$2" "$here/driver_check.c" $extra
}

# As build_driver() in v4/system/setup.py.
if "$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fvisibility=default \
    -shared -fPIC -o "$work/driver.so" "$driver"; then
    names=$(nm -D --defined-only "$work/driver.so" | awk '{print $3}' | sort | tr '\n' ' ')
    wanted="v4_abilities v4_brightness v4_close v4_effect v4_frame v4_game_mode v4_gear v4_has_gear v4_held v4_layout v4_macro_blink v4_macro_light v4_open \
v4_polling_rate v4_release v4_rest v4_serial v4_set_brightness v4_set_game_mode v4_set_gear v4_set_macro_blink v4_set_macro_light v4_set_polling_rate v4_status v4_store_effect v4_version "
    [ "$names" = "$wanted" ] && echo "PASS  build, exports $names" || fail "exports $names"
else
    fail "build"
fi
if "$cc" --version | grep -qi 'free software'; then
    "$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -fanalyzer -c -o "$work/analyzed.o" "$driver" && echo "PASS  gcc -fanalyzer" || fail "gcc -fanalyzer"
fi
if command -v cppcheck >/dev/null; then
    cppcheck --quiet --std=c11 --enable=warning,portability,performance --inconclusive --error-exitcode=1 "$driver" && echo "PASS  cppcheck" || fail "cppcheck"
fi

# OpenRazer's own report functions, compiled outside the kernel. Transaction numbers are the ones its
# razer_attr_* functions set for 0x0287 and 0x0C02.
up=${OPENRAZER_SRC:-}/driver
if [ -f "$up/razerchromacommon.c" ]; then
    {
        cat <<'END'
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16, __be16; typedef unsigned long ulong; typedef unsigned uint;
struct hid_device;
#define printk(...) 0
#define clamp(v, lo, hi) ((v) < (lo) ? (lo) : (v) > (hi) ? (hi) : (v))
END
        grep -v '^#include' "$up/razercommon.h"
        sed -n '/^unsigned char razer_calculate_crc/,/^}/p; /^struct razer_report get_razer_report/,/^}/p' "$up/razercommon.c"
        grep -hv '^#include' "$up/razerchromacommon.h" "$up/razerchromacommon.c"
        cat <<'END'
void openrazer(int product, int what, int option, int storage, uint8_t *out)
{
    const int keyboard = product == 0x0287, led = keyboard ? BACKLIGHT_LED : ZERO_LED;
    struct razer_rgb one = {0x12, 0x34, 0x56}, two = {0x78, 0x9A, 0xBC};
    struct razer_report r = {0};
    int id = keyboard ? 0x1F : 0x3F;
    unsigned char rgb[552];
    for (int i = 0; i < 552; i++) rgb[i] = (unsigned char)(i * 5 + 3);
    switch (what) {
    case 0: r = razer_chroma_extended_matrix_effect_none(storage, led); break;
    case 1: r = razer_chroma_extended_matrix_effect_static(storage, led, &one); break;
    case 2: r = razer_chroma_extended_matrix_effect_spectrum(storage, led); break;
    case 3: r = razer_chroma_extended_matrix_effect_breathing_random(storage, led); break;
    case 4: r = razer_chroma_extended_matrix_effect_breathing_single(storage, led, &one); break;
    case 5: r = razer_chroma_extended_matrix_effect_breathing_dual(storage, led, &one, &two); break;
    case 6: r = razer_chroma_extended_matrix_effect_wave(storage, led, option); break;
    case 7: r = razer_chroma_extended_matrix_effect_wheel(storage, led, option); break;
    case 8: r = razer_chroma_extended_matrix_effect_reactive(storage, led, option, &one); break;
    case 9: r = razer_chroma_extended_matrix_effect_starlight_random(storage, led, option); break;
    case 10: r = razer_chroma_extended_matrix_effect_starlight_single(storage, led, option, &one); break;
    case 11: r = razer_chroma_extended_matrix_effect_starlight_dual(storage, led, option, &one, &two); break;
    case 100: r = razer_chroma_extended_matrix_brightness(storage, led, option); break;
    case 101: r = razer_chroma_standard_set_led_state(storage, GAME_LED, option), id = 0xFF; break;
    case 102: r = razer_chroma_standard_set_led_state(storage, MACRO_LED, option), id = 0xFF; break;
    case 103: r = razer_chroma_standard_set_led_effect(storage, MACRO_LED, option); break;
    case 104: r = razer_chroma_misc_set_polling_rate2(option, 0x00); break;
    case 150: r = razer_chroma_extended_matrix_get_brightness(storage, led); break;
    case 151: r = razer_chroma_standard_get_led_state(storage, GAME_LED), id = 0xFF; break;
    case 152: r = razer_chroma_standard_get_led_state(storage, MACRO_LED), id = 0xFF; break;
    case 153: r = razer_chroma_standard_get_led_effect(storage, MACRO_LED), id = 0xFF; break;
    case 154: r = razer_chroma_misc_get_polling_rate2(); break;
    case 200: r = razer_chroma_standard_get_firmware_version(), id = keyboard ? 0xFF : 0x3F; break;
    case 201: r = razer_chroma_extended_matrix_effect_custom_frame(); break;
    case 202: r = razer_chroma_standard_get_serial(), id = 0xFF; break;
    case 203: r = get_razer_report(0x00, 0x86, 0x02), id = 0xFF; break; /* as razer_attr_read_kbd_layout does */
    default: r = razer_chroma_extended_matrix_set_custom_frame(what - 210, 0, keyboard ? 22 : 0, rgb + 69 * (what - 210));
    }
    r.transaction_id.id = id;
    r.crc = razer_calculate_crc(&r);
    memcpy(out, &r, 90);
}
END
    } > "$work/openrazer.c"
    if "$cc" -std=gnu11 -w -c -o "$work/openrazer.o" "$work/openrazer.c"; then
        extra="-DOPENRAZER $work/openrazer.o"
    else
        fail "OpenRazer's source does not compile outside the kernel"
    fi
fi

check "$driver" "$work/check" || { echo "FAIL  driver_check.c does not compile"; exit 1; }
"$work/check" 1000000 "${1:-1}" || fail "driver_check.c"

# Break one thing at a time: name, what the check must say, sed command.
broken() {
    sed "$3" "$driver" > "$work/$1.c"
    if cmp -s "$driver" "$work/$1.c"; then
        echo "FAIL  broken driver '$1': nothing was changed, update driver_check.sh" > "$work/$1.result"
    elif ! check "$work/$1.c" "$work/$1" -w 2> "$work/$1.log"; then
        echo "FAIL  broken driver '$1' does not compile: $(head -3 "$work/$1.log")" > "$work/$1.result"
    elif "$work/$1" 200000 > "$work/$1.log" 2>&1; then
        echo "FAIL  broken driver '$1' was not noticed" > "$work/$1.result"
    elif ! grep -q "$2" "$work/$1.log"; then
        echo "FAIL  broken driver '$1' failed for another reason: $(grep -m1 -E 'FAIL|ERROR|error' "$work/$1.log")" > "$work/$1.result"
    else
        echo "PASS  caught '$1': $(grep -m1 "$2" "$work/$1.log" | cut -c1-150)" > "$work/$1.result"
    fi
}
SKIP_GATE=1 broken flash-frame    'STORAGE BYTE'  's/ || report\[ARGUMENTS\] != (storing ? STORE_KEEP : STORE_NONE)//; s/COLUMNS \* 3\] = {STORE_NONE}/COLUMNS * 3] = {1}/' &
SKIP_GATE=1 broken flash-effect   'STORAGE BYTE'  's/ || report\[ARGUMENTS\] != (storing ? STORE_KEEP : STORE_NONE)//; s/a\[0\] = STORE_NONE, a/a[0] = 1, a/' &
SKIP_GATE=1 broken flash-setting  'STORAGE BYTE'  's/ || report\[ARGUMENTS\] != (storing ? STORE_KEEP : STORE_NONE)//; s/{STORE_NONE, s->light, 0}/{1, s->light, 0}/' &
broken gate-storage     'STORAGE BYTE'            's/ || report\[ARGUMENTS\] != (storing ? STORE_KEEP : STORE_NONE)//' &
broken gate-gone        'P14 \|P1 illegal'        's/if (used < 0 || .*/if (!d_unused(model, used)) return 1; if (used < 0)/; s/^static int allowed/static int d_unused(const struct model *m, int n) { return !m \&\& n; }\n&/' &
broken gate-padding     'P14 '                    's/^        if (report\[i\])/        if (report[i] \&\& !model)/' &
broken gate-any-stored  'P14 '                    's/ || report\[ARGUMENTS + 2\] == EFFECT_FRAME))/))/' &
SKIP_GATE=1 broken store-always 'STORAGE BYTE'    's/^    d->storing = store;/    d->storing = 1, arguments[0] = 1;/' &
SKIP_GATE=1 broken store-forever 'P7 \|STORAGE BYTE\|P11 \|P1 ' 's/^    d->storing = 0;//' &
SKIP_GATE=1 broken store-too-soon 'P16 '           's/too_soon(d, SETTINGS_COUNT + 1, POLLING_GAP_NS) :/too_soon(d, SETTINGS_COUNT + 1, CHANGE_GAP_NS) :/' &
SKIP_GATE=1 broken store-twice  'P16 '            's/^    d->storing = 0;/    if (store) query(d, d->model->transaction, CLASS_LIGHT, SET_EFFECT, (uint8_t)(EFFECT_SIZE + 3 * e->colors), arguments, count, in);\n&/' &
SKIP_GATE=1 broken rest-forgotten 'P7 \|P15 '      's/return error || !store ? error : rest(.*/return error;/' &
wait
broken gate-size        'P14 '                    's/return size == FRAME_SIZE \&\& /return /' &
broken gate-value       'P14 '                    's/ \&\& valid(s->name, a\[s->value\]))/)/' &
broken gate-light       'P14 '                    's/ || (s->value == 2 \&\& a\[1\] != s->light))/)/' &
wait
broken gate-model       'P14 '                    's/s->product != model->product || s->class/s->class/' &
broken gate-speed       'P14 '                    's/a\[4\] >= 1 \&\& a\[4\] <= e->options/a[4] <= 200/' &
broken argument-bounds  'overflow'                's/count > CHECKSUM - ARGUMENTS/count > 1000/' &
broken frame-length     'heap-buffer-overflow'    's/!rgb || length != m->rows \* width/!rgb || !length/' &
broken interface        'P2 wrote'                's/ \&\& interface == MODELS\[i\].interface//' &
broken bus              'P2 wrote'                's/info->bustype == BUS_USB \&\& //' &
broken version-ignored  'P8 \|P3 \|S1 \|P11 '     's/^    return status == REPLY_OK ? 0 : .*/    return 0;/' &
wait
broken answer-part      'P8 \|S1 \|P11 '          's/if (reply\[2\] || reply\[3\] || /if (/' &
broken answer-command   'P8 \|S1 \|P11 '          's/ || reply\[7\] != command)/)/' &
broken answer-light     'P8 \|P11 '               's/(s->value == 2 \&\& value\[1\] != s->light) || //' &
broken serial-bytes     'S1 '                     "s/c\[n\] <= 'Z'/c[n] <= 255/" &
broken layout-of-pad    'P14 .*on the other device'                     's/^    if (d->model->product != KEYBOARD)/    if (0)/; s/return model->product == KEYBOARD \&\& size/return size/' &
broken short-reply      'P8 '                     's/if ((size_t)result != size)/if ((size_t)result > size)/' &
broken short-write      'P7 \|P11 '               's/(size_t)result == size ? 0 : -EIO/0/' &
broken endless-busy     'P5 more than'            's/waited < ANSWER_NS/waited >= 0/' &
wait
broken no-pause         'P4 '                     's/^    pause_ns(gap_ns);//' &
broken no-frame-gap     'P4 '                     's/if (early > 0/if (d->drawn \&\& early > 0/' &
broken error-forgotten  'P7 '                     's/d->drawn = !error;/d->drawn = 1;/' &
broken leaked-file      'P6 '                     's/^    close(found.fd);//' &
broken use-after-close  'AddressSanitizer'        's/^        d->fd = -1;/        free(d); if (d)/' &
broken no-lock          'P10 \|P5 \|P7 \|P1 '     's/pthread_mutex_\(un\)*lock(&[^;]*);//' &
broken not-restored     'P12 '                    's/for (int row = 0;/for (int row = 1;/' &
wait
broken restored-anyway  'P12 '                    's/if (keep ? error != UNSUPPORTED .* : !error/if (!error/' &
broken refused-is-kept 'P12 '                   's/if (keep ? error != UNSUPPORTED .* : !error/if (keep || !error/' &
broken not-read-back    'P11 '                    's/after == value ? 0 : NO_EFFECT/0/' &
broken unknown-before   'P12 \|P11 '              's/^    if (now < 0)/    if (now < -9999)/' &
broken no-slider-pause  'P13 '                    's/if (since(&d->changed\[what\]) < gap)/if (since(\&d->changed[what]) < 0)/' &
broken pad-effects      'P11 \|P14 '              's/1, 1, PAD_EFFECTS}/1, 1, 4095}/' &
if [ -n "$extra" ]; then
    broken like-openrazer 'P15 \|P14 '            's/{0x0287, MACRO_BLINK, 0x03, 0x02, 0x82, 0x1F/{0x0287, MACRO_BLINK, 0x03, 0x02, 0x82, 0xFF/' &
fi
wait
python3 "$here/controls_check.py" || fail "controls_check.py"
cat "$work"/*.result
grep -q '^FAIL' "$work"/*.result && bad=1
if [ $bad = 1 ]; then echo "Driver check: FAIL"
elif [ -z "$extra" ]; then echo "Driver check: PASS, but not compared with OpenRazer: set OPENRAZER_SRC"
else echo "Driver check: PASS"; fi
exit $bad
