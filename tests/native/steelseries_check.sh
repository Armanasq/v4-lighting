#!/bin/sh
# Checks the laptop keyboard's driver without touching a real device. Usage: tests/native/steelseries_check.sh [seed]
# Passes only if: the driver builds as the app builds it and exports five functions, gcc -fanalyzer (and
# cppcheck, if installed) say nothing, steelseries_check.c passes, and steelseries_check.c fails, for the
# expected reason, on every deliberately broken copy of the driver. See steelseries_check.c for its criteria.
set -u
here=$(cd "$(dirname "$0")" && pwd) || exit 1
driver=$here/../../v4/native/steelseries.c
work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT
cc=${CC:-gcc}
digest=0x631c2db4b7725a3aull # printed by steelseries_reference.sh for OpenRGB a4d6ce27
export ASAN_OPTIONS=detect_leaks=1:abort_on_error=0 UBSAN_OPTIONS=halt_on_error=1
bad=0
fail() { echo "FAIL  $*"; bad=1; }
check() { # driver, program, more flags
    "$cc" -std=gnu11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -pthread \
        ${3:-} -DOPENRGB_DIGEST=$digest -DDRIVER="\"$1\"" -o "$2" "$here/steelseries_check.c"
}

# As build_driver() in v4/system/setup.py.
if "$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fvisibility=default \
    -shared -fPIC -o "$work/driver.so" "$driver"; then
    names=$(nm -D --defined-only "$work/driver.so" | awk '{print $3}' | sort | tr '\n' ' ')
    [ "$names" = "klc_close klc_frame klc_open klc_release klc_version " ] && echo "PASS  build, exports $names" || fail "exports $names"
else
    fail "build"
fi
if "$cc" --version | grep -qi 'free software'; then
    "$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -fanalyzer -c -o "$work/analyzed.o" "$driver" && echo "PASS  gcc -fanalyzer" || fail "gcc -fanalyzer"
fi
if command -v cppcheck >/dev/null; then
    cppcheck --quiet --std=c11 --enable=warning,portability,performance --inconclusive --error-exitcode=1 "$driver" && echo "PASS  cppcheck" || fail "cppcheck"
fi

check "$driver" "$work/check" && "$work/check" 1000000 "${1:-1}" || fail "steelseries_check.c"

# Break one thing at a time: name, what the check must say, sed command.
broken() {
    sed "$3" "$driver" > "$work/$1.c"
    if cmp -s "$driver" "$work/$1.c"; then
        echo "FAIL  broken driver '$1': nothing was changed, update steelseries_check.sh" > "$work/$1.result"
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
broken flash          'STORES IN FLASH'         's/GET_VERSION = 0x10/GET_VERSION = 0x09/' &
broken effect         'DEFINES AN EFFECT'       's/SET_COLORS = 0x0C/SET_COLORS = 0x0B/' &
broken gate-gone      'K1 '                     's/if (out\[0\] || !allowed(out + 1, size - 1))/if (out[0])/; s/i < HALF \&\& key < KEY_COUNT/key < KEY_COUNT/' &
broken gate-header    'K1 the gate passes'      's/ || report\[3\])/)/' &
broken gate-query     'K1 the gate passes'      's/while (i < size \&\& !report\[i\])/while (i < size)/' &
broken gate-key       'K1 the gate passes'      's/i < HALF \&\& is_key(entry\[0\])/i < HALF \&\& entry[0] != NO_KEY/' &
broken gate-rest      'K1 the gate passes'      's/entry\[0\] != NO_KEY || entry\[1\] || entry\[2\]/entry[0] != NO_KEY || entry[1]/' &
broken gate-size      'K1 the gate passes'      's/size != FEATURE || report/report/' &
wait
broken wrong-key      'K1 the digest'           's/0x04, 0x05, 0x06,/0x05, 0x04, 0x06,/' &
broken missing-key    'K1 the digest\|K7 '      's/0x66, 0xE0, 0xE1, 0xE2/0xE0, 0xE1, 0xE2/' &
broken all-in-one     'more than 64 keys'       's/HALF = 64/HALF = 98/' &
broken swapped-colors 'K7 frame'                's/rgb + entry\[0\] \* 3, 3/rgb + entry[0] * 3 + 1, 2/' &
broken interface      'K2 '                     's/end \&\& !strcmp(end, "\/input0")/end/' &
broken product        'K2 '                     's/(uint16_t)info.product == 0x113A/info.product/' &
broken bus            'K2 '                     's/info.bustype == BUS_USB \&\& //' &
broken descriptor     'K2 '                     's/!memcmp(declared.value, DESCRIPTOR, sizeof DESCRIPTOR)/1/' &
broken version-any    'K8 '                     's/(in\[0\] || in\[1\]) \&\& !in\[2\] \&\& !in\[3\]/1/' &
broken version-skip   'K3 \|K8 '                's/version = ask_version(fd);/version = 1;/' &
wait
broken frame-length   'K9 \|heap-buffer'        's/!rgb || length != USAGES \* 3/!rgb || !length/' &
broken no-pause       'K4 '                     's/^    keep_gap(&keyboard.last_report, REPORT_GAP_NS);//' &
broken no-frame-gap   'K4 '                     's/^    keep_gap(&keyboard.last_frame, FRAME_GAP_NS);//' &
broken signal         'K4 '                     's/while (nanosleep(&left, &left) \&\& errno == EINTR) {}/nanosleep(\&left, \&left);/' &
broken short-write    'K7 '                     's/(size_t)sent == size ? 0 : -EIO/0/' &
broken error-forgotten 'K7 '                    's/keyboard.drawn = !error;/keyboard.drawn = 1;/' &
broken stale-open     'after opening again'     '/^struct klc_device \*klc_open/,/^}/s/keyboard.drawn = 0;//' &
broken stale-release  'a second release'        '/^static int release/,/^}/s/keyboard.drawn = 0;//' &
broken endless-wait   'K5 '                     's/attempt < 8/attempt >= 0/' &
broken leaked-file    'K6 '                     's/^        close(fd);/        ;/' &
broken use-after-close 'AddressSanitizer'       's/^        d->fd = -1;/        free(d); if (d)/' &
broken no-lock        'K10 \|K4 \|K5 \|K7 '     's/pthread_mutex_lock(&lock);//; s/pthread_mutex_unlock(&lock);//' &
wait
cat "$work"/*.result
grep -q '^FAIL' "$work"/*.result && bad=1
[ $bad = 0 ] && echo "SteelSeries driver check: PASS" || echo "SteelSeries driver check: FAIL"
exit $bad
