#!/bin/sh
# Checks the LampArray driver without touching a real device. Usage: tests/native/lamparray_check.sh [seed]
# Passes only if: the driver builds as the app builds it and exports six functions, gcc -fanalyzer (and
# cppcheck, if installed) say nothing, lamparray_check.c passes, and lamparray_check.c fails, for the
# expected reason, on every deliberately broken copy of the driver. See lamparray_check.c for its criteria.
set -u
here=$(cd "$(dirname "$0")" && pwd) || exit 1
driver=$here/../../v4/native/lamparray.c
work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT
cc=${CC:-gcc}
export ASAN_OPTIONS=detect_leaks=1:abort_on_error=0 UBSAN_OPTIONS=halt_on_error=1
bad=0
fail() { echo "FAIL  $*"; bad=1; }
check() { # driver, program, more flags
    "$cc" -std=gnu11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -pthread \
        ${3:-} -DDRIVER="\"$1\"" -o "$2" "$here/lamparray_check.c"
}

# As build_driver() in v4/system/setup.py.
if "$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fvisibility=default \
    -shared -fPIC -o "$work/driver.so" "$driver"; then
    names=$(nm -D --defined-only "$work/driver.so" | awk '{print $3}' | sort | tr '\n' ' ')
    [ "$names" = "la_close la_frame la_info la_lamp la_open la_release " ] && echo "PASS  build, exports $names" || fail "exports $names"
else
    fail "build"
fi
if "$cc" --version | grep -qi 'free software'; then
    "$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -fanalyzer -c -o "$work/analyzed.o" "$driver" && echo "PASS  gcc -fanalyzer" || fail "gcc -fanalyzer"
fi
if command -v cppcheck >/dev/null; then
    cppcheck --quiet --std=c11 --enable=warning,portability,performance --inconclusive --error-exitcode=1 "$driver" && echo "PASS  cppcheck" || fail "cppcheck"
fi

check "$driver" "$work/check" && "$work/check" 3000000 "${1:-1}" || fail "lamparray_check.c"

# Break one thing at a time: name, what the check must say, sed command.
broken() {
    sed "$3" "$driver" > "$work/$1.c"
    if cmp -s "$driver" "$work/$1.c"; then
        echo "FAIL  broken driver '$1': nothing was changed, update lamparray_check.sh" > "$work/$1.result"
    elif ! check "$work/$1.c" "$work/$1" -w 2> "$work/$1.log"; then
        echo "FAIL  broken driver '$1' does not compile: $(head -3 "$work/$1.log")" > "$work/$1.result"
    elif "$work/$1" 100000 > "$work/$1.log" 2>&1; then
        echo "FAIL  broken driver '$1' was not noticed" > "$work/$1.result"
    elif ! grep -q "$2" "$work/$1.log"; then
        echo "FAIL  broken driver '$1' failed for another reason: $(grep -m1 -E 'FAIL|ERROR|error' "$work/$1.log")" > "$work/$1.result"
    else
        echo "PASS  caught '$1': $(grep -m1 "$2" "$work/$1.log" | cut -c1-150)" > "$work/$1.result"
    fi
}
broken no-gate        'L9 the gate passes'      's/^static int allowed(.*/&\n{ (void)d; (void)report; (void)size; return 1; }\n__attribute__((unused)) static int unused(const struct la_device *d, const uint8_t *report, size_t size)/' &
broken gate-lamp      'L9 the gate passes'      's/if (lamp >= d->count || told\[lamp\]++)/if (lamp >= d->count)/' &
broken gate-level     'L9 the gate passes'      's/> d->lamp\[lamp\].level\[c\])/> 255)/' &
broken gate-rest      'L9 the gate passes'      's/        if (rest\[i\])/        if (0)/' &
broken gate-flags     'L9 the gate passes'      's/> COMPLETE)/> 255)/' &
broken gate-asked     'L9 the gate passes'      's/take(rest, request->field\[LAMP_ID\]) >= d->count/take(rest, request->field[LAMP_ID]) > d->count/' &
broken gate-count     'L9 the gate passes'      's/!count || count > l->slots/!count || count > l->slots + 1/' &
wait
broken fixed-color    'L1 \|L4 '                's/level = c == GAIN - RED || lamp->value\[PROGRAMMABLE\] ? /level = 1 ? /' &
broken no-levels      'L1 \|E*PERM\|L7 \|L4 '   's/(wanted\[c\] \* (uint32_t)lamp->level\[c\] + 127) \/ 255/wanted[c]/' &
broken swapped        'L4 '                     's/wanted\[CHANNELS\] = {color\[0\], color\[1\]/wanted[CHANNELS] = {color[1], color[0]/' &
broken never-complete 'L4 '                     's/done == left ? COMPLETE : 0/0/' &
broken early-complete 'L3 \|L4 '                's/done == left ? COMPLETE : 0/COMPLETE/' &
broken no-interval    'L3 '                     's/^    keep_gap(&d->last_update.*//' &
broken no-pause       'L3 '                     '/^static int take_over/,/^}/s/clock_gettime(CLOCK_MONOTONIC, &d->last_update);//; s/^    d->last_refresh = d->last_update;/    clock_gettime(CLOCK_MONOTONIC, \&d->last_refresh);/' &
broken signal         'L3 '                     's/while (nanosleep(&left, &left) \&\& errno == EINTR) {}/nanosleep(\&left, \&left);/' &
wait
broken not-taken      'known answers\|L4 '      's/int error = autonomous(d, 0);/int error = 0;/' &
broken not-released   'L8 '                     's/autonomous(d, 1) : frame/0 : frame/' &
broken not-dark       'L8 \|L7 '                's/: frame(d, dark, (size_t)d->count \* 3)/: 0/' &
broken error-forgotten 'L4 '                    's/    d->taken = !error;/    d->taken = 1;/' &
broken short-write    'L4 \|L8 '                's/(size_t)sent == size ? 0 : -EIO/0/' &
broken short-read     'L5 '                     's/got == r->size \&\& in\[0\] == r->id/1/' &
broken wrong-lamp     'L5 '                     's/get(in, f\[LAMP_ID\]) != i/0/' &
broken no-refresh     'reports after a second'  's/since(&d->last_refresh) >= REFRESH_NS/0/' &
wait
broken two-uses       'L11 \|L10 '              's/if (depth || applications++ || /if (/; s/depth || applications != 1/depth/' &
broken any-page       'L11 '                    's/ || usages\[used - 1\] != (LIGHTING << 16 | 1))/)/; s/default: \/\* input/case 0x80: break; default: \/* input/' &
broken input          'L11 accepted with an input' 's/default: \/\* input/case 0x80: break; default: \/* input/' &
broken cut-item       'AddressSanitizer'        's/if (at + bytes > length)/if (0)/' &
broken huge-report    'AddressSanitizer\|runtime error\|L10 ' 's/ || bits\[id\] + size \* count > 8 \* (MAX_REPORT - 1)//; s/count > 8 \* MAX_REPORT/count > 65535/' &
broken all-places     'L1 \|known answers'      's/max < MAX_SLOTS ? (uint32_t)max/max < MAX_SLOTS ? (uint32_t)max + 1/' &
broken frame-length   'L7 \|AddressSanitizer'   's/!rgb || length != (size_t)d->count \* 3/!rgb || !length/' &
broken leaked-file    'L6 '                     '/^struct la_device \*la_open/,/^}/s/^    close(fd);/    ;/' &
broken use-after-close 'AddressSanitizer'       '/^void la_close/,/^}/s/^        d->fd = -1;/        free(d); if (0)/' &
broken no-lock        'L12 '                    's/pthread_mutex_lock(&(d)->lock);//; s/pthread_mutex_unlock(&(d)->lock);//' &
wait
broken other-keys     'L13 keys'                's/if (of == 7 || of == 0x0D || (of == 1 \&\& risky))/if (0)/' &
broken others-kept    'L13 '                    's/const int keep = ours \&\& /const int keep = /' &
broken same-number    'L13 the same report'     's/others\[id\] = 1;/;/' &
broken cut-other      'AddressSanitizer'        's/if (at + bytes > length || kind == 0xA4/if (kind == 0xA4/' &
wait
cat "$work"/*.result
grep -q '^FAIL' "$work"/*.result && bad=1
[ $bad = 0 ] && echo "LampArray driver check: PASS" || echo "LampArray driver check: FAIL"
exit $bad
