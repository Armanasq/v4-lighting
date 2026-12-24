#!/bin/sh
# Checks tests/hardware/mouse_changing.c on a simulated mouse; no real device is opened. Usage: sh tests/native/mouse_changing_check.sh
# Passes only if mouse_changing_check.c passes and fails on every deliberately broken copy.
set -u
here=$(cd "$(dirname "$0")/../.." && pwd) || exit 1
work=$(mktemp -d -p "$([ -w /dev/shm ] && echo /dev/shm || echo /tmp)") || exit 1
trap 'rm -rf "$work"' EXIT
check() { # folder
    mkdir -p "$1/run" && gcc -std=gnu11 -O1 -g -Wall -Wextra -Wno-unused-result -fsanitize=address,undefined -fno-sanitize-recover=all -o "$1/check" \
        "$1/tests/native/mouse_changing_check.c" 2>"$1/err" && (cd "$1/run" && ../check 2>>../err)
}
mkdir -p "$work/ok/tests/native" "$work/ok/v4"
cp -r "$here/tests/hardware" "$here/tests/support" "$work/ok/tests/" && cp "$here/tests/native/mouse_changing_check.c" "$work/ok/tests/native/" && cp -r "$here/v4/native" "$work/ok/v4/"
bad=0
gcc -std=gnu11 -O2 -Wall -Wextra -Werror -fanalyzer -o "$work/real" "$here/tests/hardware/mouse_changing.c" && echo "PASS  builds, gcc -fanalyzer" || bad=1
cp -r "$work/ok" "$work/first"
check "$work/first" || bad=1
cat "$work/first/err"
broken() { # name, what the check must say, sed command
    cp -r "$work/ok" "$work/$1"
    sed -i "$3" "$work/$1/tests/hardware/mouse_changing.c"
    if cmp -s "$work/ok/tests/hardware/mouse_changing.c" "$work/$1/tests/hardware/mouse_changing.c"; then echo "FAIL  '$1': nothing was changed"
    elif check "$work/$1"; then echo "FAIL  '$1' was not noticed"
    elif ! grep -q "FAIL.*$2" "$work/$1/err"; then echo "FAIL  '$1' failed for another reason: $(tail -n 2 "$work/$1/err" | tr '\n' ' ')"
    else echo "PASS  caught '$1': $(grep -m1 "FAIL  " "$work/$1/err")"; fi > "$work/$1.result"
}
broken more-colors   W5 's/tried >= MOST/0/; s/COLORS = 25,/COLORS = 27,/' &
broken times         W5 's/^            ledger.writes\[i\] = times\[i\];/            ;/' &
broken no-reserve    W6 's/RESERVE = 4/RESERVE = 0/' &
broken short-stay    W5 's/STAY_S = 30/STAY_S = 5/' &
broken no-return     W4 's/^    int color = write_one(fd, SET_COLOR, before), effect = .*/    int color = 0, effect = 0; (void)fd; (void)before;/' &
wait
broken short-gone    W4 's/if (gone < GONE_MS)/if (0)/' &
broken early         W4 's/sent < ENOUGH/0/' &
broken late          W4 's/if (late || /if (/' &
broken effect-lost   W4 's/if (memcmp(now + 3, STILL, 3))$/if (0)/' &
broken never-each    W1 's/i >= sent - 3/0/' &
broken slow          'W[15]' 's/STEP_MS = 200/STEP_MS = 400/' &
wait
cat "$work"/*.result
grep -q '^FAIL' "$work"/*.result && bad=1
[ $bad = 0 ] && echo "Mouse changing check: PASS" || echo "Mouse changing check: FAIL"
exit $bad
