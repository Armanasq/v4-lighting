#!/bin/sh
# Runs razer_check.c on the driver, and on copies of it that are broken on purpose. Usage: razer_check.sh <reports>, a file that
# tests/razer_check.py writes. Passes only if the real one passes and each broken one fails, for the expected reason.
set -u
here=$(cd "$(dirname "$0")" && pwd) || exit 1
driver=$here/../../v4/native/v4hid.c
work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT
export UBSAN_OPTIONS=halt_on_error=1
check() { # driver, program, more flags
    # A copy that the gate must catch does without the sanitizers: the comparison finds it, and that many times slower with them
    [ -n "${3:-}" ] && [ -z "${SKIP_GATE:-}" ] && set -- "$1" "$2" "$3 -O2" || set -- "$1" "$2" "${3:-} -fsanitize=address,undefined -fno-sanitize-recover=all"
    "${CC:-gcc}" -std=gnu11 -O1 -g -Wall -Wextra -Werror -Wno-unused-function -pthread $3 \
        -DDRIVER="\"$1\"" -o "$2" "$here/razer_check.c"
}
bad=0
check "$driver" "$work/check" && "$work/check" "$1" 300000 || bad=1
broken() { # name, what the check must say, sed command
    sed "$3" "$driver" > "$work/$1.c"
    if cmp -s "$driver" "$work/$1.c"; then echo "FAIL  broken driver '$1': nothing was changed, update razer_check.sh"
    elif ! check "$work/$1.c" "$work/$1" -w 2> "$work/$1.log"; then echo "FAIL  broken driver '$1' does not compile: $(head -3 "$work/$1.log")"
    elif "$work/$1" "$1.none" 0 > /dev/null 2>&1; then echo "FAIL  '$1' passed without any input"
    elif "$work/$1" "$reports" 60000 > "$work/$1.log" 2>&1; then echo "FAIL  broken driver '$1' was not noticed"
    elif ! grep -q "$2" "$work/$1.log"; then echo "FAIL  broken driver '$1' failed for another reason: $(grep -m1 -E 'FAIL|ERROR|error' "$work/$1.log")"
    else echo "PASS  caught '$1': $(grep -m1 "$2" "$work/$1.log" | cut -c1-150)"; fi > "$work/$1.result"
}
reports=$1
broken stored-frame     'G[23] '  's/used = 5 + bytes;/&/; s/!a\[0\] \&\& !a\[1\] \&\& a\[2\] < model->rows/!a[1] \&\& a[2] < model->rows/' &
broken stored-show      'G[23] '  's/size == 2 \&\& a\[0\] == 5 \&\& !a\[1\]/size == 2 \&\& a[0] == 5/' &
broken stored-back      'G[23] '  's/size == 6 \&\& !a\[0\] \&\& a\[2\] == 3/size == 6 \&\& a[2] == 3/' &
broken any-row          'G[23] '  's/a\[1\] < model->rows \&\& !a\[2\]/!a[2]/' &
wait
broken any-light        'G[123] ' 's/memchr(model->lights, a\[1\], model->lights_count)/a[1] < 32/' &
broken padding          'G[23] '  's/for (int i = used; i < CHECKSUM - ARGUMENTS; i++)/for (int i = used; i < 40; i++)/' &
broken length-byte      'G[123] ' 's/size == (model->frames == EXTENDED ? 0x47 : 5 + bytes)/size/' &
broken no-gate          'G[123] ' 's/^        return !storing \&\& (only_colors(model, report) || .*/        return 1;/' &
wait
SKIP_GATE=1 broken short-pause   'D1 .* after'  's/{0x0085, 0, EXTENDED\(.*\) 600,/{0x0085, 0, EXTENDED\1 500,/; s/d->model->pause_us \* 1000L, allowed/600000L, allowed/' &
SKIP_GATE=1 broken wrong-place   'open gave 0\|D1 ' 's/ \&\& interface == MODELS\[i\].interface//' &
SKIP_GATE=1 broken wrong-row     'D[12] '       's/arguments\[ROWS\[f\].row\] = row;/arguments[ROWS[f].row] = 0;/' &
SKIP_GATE=1 broken wrong-back    'release gave -1' 's/m->lights\[i\], EFFECT_SPECTRUM}/m->lights[i], 4}/' &
wait
broken own-storage      'G[23] '  's/a\[0\] == STORE_KEEP \&\& usable/usable/' &
broken own-too-fine     'G[23] '  's/\(static int usable.*\)pair(a + 2) >= DPI_LEAST \&\& /\1/' &
broken own-too-coarse   'G[23] '  's/usable(a + 4 + 7 \* i, g->most)/usable(a + 4 + 7 * i, 65535)/' &
broken own-stage        'G[23] '  's/a\[1\] < 1 || a\[1\] > a\[2\])$/a[1] < 1)/' &
wait
broken own-sleep        'G[23] '  's/pair(a) <= SLEEP_MOST/pair(a) <= 1000/' &
broken own-rates        'G[23] '  's/a\[1\] \&\& !(a\[1\] \& (a\[1\] - 1)) \&\& (a\[1\] \& g->most)/a[1]/' &
broken own-transaction  'G[123] ' 's/{0x0045, RATE, 0x3F, 0xFF/{0x0045, RATE, 0xFF, 0xFF/' &
broken own-model        'G[123] ' 's/if (g->product != model->product || ASKS/if (ASKS/' &
wait
broken own-one-byte     'G[23] '  's/a\[0\] >= BYTE_LEAST \&\& //' &
broken own-no-lights    'G[123] ' 's/if (!model->rows \&\& /if (0 \&\& /' &
wait
SKIP_GATE=1 broken own-repeats   'D4 .*had that value'  's/if (got == count \&\& (!memcmp(now, values, .*$/if (0)/' &
SKIP_GATE=1 broken own-unproven  'D4 .* is .* not'      's/return got < 0 ? got : got == count .*/return 0;/; s/a\[n++\] = (uint8_t)(all \/ values\[0\]);/a[n++] = (uint8_t)(all \/ values[0] == 8 ? 1 : all \/ values[0]);/' &
SKIP_GATE=1 broken own-bounds    'overflow\|D4 \|bounds' 's/a\[2\] < 1 || a\[2\] > STAGES_MOST || //; s/count > GEAR_VALUES || //' &
SKIP_GATE=1 broken own-put-back  'D4 .*at the end'      's/^    int error = 0;$/&\n    for (int i = 0; i < GEAR_ROWS; i++)\n        if (GEAR[i].product == d->model->product \&\& GEAR[i].name == SLEEP) {\n            const uint8_t s[2] = {1, 44};\n            send_report(d, GEAR[i].write, 7, 3, 2, s, 2);\n        }/' &
wait
cat "$work"/*.result
! grep -q '^FAIL' "$work"/*.result || bad=1
[ $bad = 0 ] && echo "Razer driver check: PASS" || echo "Razer driver check: FAIL"
exit $bad
