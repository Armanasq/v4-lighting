#!/bin/sh
# Checks the light driver without touching a real device. Usage: tests/native/driver_check.sh [seed]
# Passes only if: the driver builds as the app builds it and exports seven functions, gcc -fanalyzer
# (and cppcheck, if installed) say nothing, driver_check.c passes, and driver_check.c fails, for the
# expected reason, on every deliberately broken copy of the driver. See driver_check.c for its criteria.
set -u
here=$(cd "$(dirname "$0")" && pwd) || exit 1
driver=$here/../../v4/native/v4hid.c
work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT
cc=${CC:-gcc}
export ASAN_OPTIONS=detect_leaks=1:abort_on_error=0 UBSAN_OPTIONS=halt_on_error=1
bad=0
fail() { echo "FAIL  $*"; bad=1; }
check() { # driver, program, more flags
    "$cc" -std=gnu11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -pthread \
        ${3:-} -DDRIVER="\"$1\"" -o "$2" "$here/driver_check.c"
}

# As build_driver() in v4/system/setup.py.
if "$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fvisibility=default \
    -shared -fPIC -o "$work/driver.so" "$driver"; then
    names=$(nm -D --defined-only "$work/driver.so" | awk '{print $3}' | sort | tr '\n' ' ')
    [ "$names" = "v4_close v4_frame v4_open v4_release v4_serial v4_status v4_version " ] && echo "PASS  build, exports $names" || fail "exports $names"
else
    fail "build"
fi
if "$cc" --version | grep -qi 'free software'; then
    "$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -fanalyzer -c -o "$work/analyzed.o" "$driver" && echo "PASS  gcc -fanalyzer" || fail "gcc -fanalyzer"
fi
if command -v cppcheck >/dev/null; then
    cppcheck --quiet --std=c11 --enable=warning,portability,performance --inconclusive --error-exitcode=1 "$driver" && echo "PASS  cppcheck" || fail "cppcheck"
fi

check "$driver" "$work/check" && "$work/check" 1000000 "${1:-1}" || fail "driver_check.c"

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
broken flash-storage    'STORAGE BYTE'            's/STORE_NONE = 0x00/STORE_NONE = 0x01/; s/MAX_COLUMNS \* 3\] = {0}/MAX_COLUMNS * 3] = {1}/' &
broken gate-storage     'STORAGE BYTE'            's/ || a\[0\] != STORE_NONE//' &
broken gate-gone        'P1 illegal'              's/if (!allowed(d->model, report))/if (!allowed(d->model, report) \&\& !d)/' &
broken gate-padding     'P1 illegal'              's/if (report\[used++\])/if (report[used++] \&\& !model)/' &
broken gate-size        'P1 illegal'              's/report\[5\] != FRAME_SIZE || //' &
broken argument-bounds  'overflow'                's/count > CHECKSUM - ARGUMENTS/count > 1000/' &
broken frame-length     'heap-buffer-overflow'    's/!rgb || length != m->rows \* width/!rgb || !length/' &
wait
broken interface        'P2 wrote'                's/end \&\& !strcmp(end, expected)/end/' &
broken bus              'P2 wrote'                's/info.bustype == BUS_USB \&\& //' &
broken version-ignored  'P8\|P3'                  's/if (status != REPLY_OK || .*/if (!status)/' &
broken version-part     'P8 \|S1 '                     's/ || reply\[2\] || reply\[3\]//' &
broken serial-bytes     'S1 '                     "s/c\[n\] <= 'Z'/c[n] <= 255/" &
broken serial-command   'P8 \|S1 '                's/ || reply\[7\] != command//' &
broken short-reply      'P8 '                     's/if (result != REPORT + 1)/if (result > REPORT + 1)/' &
broken short-write      'P7 '                     's/result == sizeof out ? 0 : -EIO/0/' &
broken endless-busy     'P5 more than'            's/attempt < 20/attempt >= 0/' &
wait
broken no-pause         'P4 '                     's/^    pause_ns(REPORT_GAP_NS);//' &
broken no-frame-gap     'P4 '                     's/if (early > 0/if (d->drawn \&\& early > 0/' &
broken error-forgotten  'P7 '                     's/d->drawn = !error;/d->drawn = 1;/' &
broken leaked-file      'P6 '                     's/^        close(found.fd);//; s/^    if (found.fd >= 0)//' &
broken use-after-close  'AddressSanitizer'        's/^        d->fd = -1;/        free(d); if (d)/' &
broken no-lock          'P10 \|P5 \|P7 \|P1 '     's/pthread_mutex_lock(&lock);//; s/pthread_mutex_unlock(&lock);//' &
wait
cat "$work"/*.result
grep -q '^FAIL' "$work"/*.result && bad=1
[ $bad = 0 ] && echo "Driver check: PASS" || echo "Driver check: FAIL"
exit $bad
