#!/bin/sh
# Checks the code for the M99 Pro mouse on a simulated one; no real device is opened. Usage: tests/native/mouse_check.sh
# Passes only if mouse_color_check.c passes, and fails for the expected reason on every deliberately broken copy.
set -u
here=$(cd "$(dirname "$0")" && pwd) || exit 1
work=$(mktemp -d) || exit 1
trap 'rm -rf "$work"' EXIT
cc=${CC:-gcc}
bad=0
fail() { echo "FAIL  $*"; bad=1; }

"$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -fanalyzer -o "$work/real" "$here/../hardware/mouse_color.c" && echo "PASS  builds, gcc -fanalyzer" || fail "build"
mkdir -p "$work/ok/v4/native" "$work/ok/tests"
cp "$here/../../v4/native/holtek_mouse.h" "$work/ok/v4/native/"
cp -r "$here" "$here/../support" "$here/../hardware" "$work/ok/tests/"
check() { # folder
    "$cc" -std=gnu11 -O1 -g $2 -fsanitize=address,undefined -fno-sanitize-recover=all -o "$1/check" "$1/tests/native/mouse_color_check.c" &&
        "$1/check" >"$1/out" 2>"$1/err"
}
check "$work/ok" "-Wall -Wextra -Werror" && cat "$work/ok/err" || { fail mouse_color_check.c; cat "$work/ok/out" "$work/ok/err" | tail -n 5; }

# Break one thing at a time: name, what the check must say, file, sed command.
broken() {
    cp -r "$work/ok" "$work/$1"
    sed -i "$4" "$work/$1/$3"
    if cmp -s "$work/ok/$3" "$work/$1/$3"; then
        echo "FAIL  broken '$1': nothing was changed, update mouse_check.sh"
    elif check "$work/$1" -w; then
        echo "FAIL  broken '$1' was not noticed"
    elif ! cat "$work/$1/err" "$work/$1/out" | grep -q "FAIL.*\($2\)"; then
        echo "FAIL  broken '$1' failed for another reason: $(cat "$work/$1/out" "$work/$1/err" | tail -n 2 | tr '\n' ' ')"
    else
        echo "PASS  caught '$1': $(cat "$work/$1/err" "$work/$1/out" | grep -m1 "FAIL.*\($2\)" | cut -c1-120)"
    fi > "$work/$1.result"
}
h=v4/native/holtek_mouse.h
c=tests/hardware/mouse_color.c
broken key          'C1 '         $h 's/KEY\[\] = "FB1464"/KEY[] = "FB1255"/' &
broken add          'C1 '         $h 's/ADD\[PACKET\] = {0x25/ADD[PACKET] = {0x26/' &
broken gate-reset   'C2 .* passes' $h 's/    case SET_COLOR: return 1;/    case SET_COLOR: case 0x03: return 1;/' &
broken gate-save    'C2 .* passes' $h 's/    case SET_COLOR: return 1;/    case SET_COLOR: case 0x08: return 1;/' &
broken gate-hang    'C2 .* passes' $h 's/case VERSION: case/case VERSION: case 0x89: case/' &
broken gate-sum     'C2 .* passes' $h 's/sum != 0xFF || //' &
broken gate-rest    'C2 .* passes' $h 's/ || p\[5\] || p\[6\])/)/' &
broken gate-effects 'C2 '         $h 's/case 10: return second <= 4;/case 10: case 12: return second <= 4;/' &
broken no-pause     'the mouse got' $h 's/^    usleep(PAUSE_US);//' &
broken not-dropped  'the mouse got' $h 's/ioctl(fd, USBDEVFS_DROP_PRIVILEGES, &only) || //' &
broken any-mouse    'C4 '         $h 's/ || memcmp(found, KNOWN, sizeof KNOWN))/)/' &
broken any-reports  'C4 '         $h 's/ \&\& memcmp(found, REPORTS, sizeof REPORTS))/ \&\& 0)/' &
broken any-version  'C4 '         $h 's/version\[1\] != KNOWN\[12\]/0/' &
wait
broken any-effect   'C4 '         $c 's/^        else if (show("start  ", color, effect), .*/        else if (show("start  ", color, effect), 0)/' &
broken not-back     'C3 '         $c 's/^    error = give_back(fd, color, effect);/    error = 0;/' &
broken back-once    'C6 '         $c 's/round < 3/round < 2/; s/round == 2/round == 1/' &
broken half-back    'C3 \|C5 \|C6 ' $c 's/^            send_command(fd, SET_EFFECT, effect);/            ;/' &
broken no-look      'C[3-9] '     $c 's/^        if (!c \&\& !e \&\& .*/        if (1)/' &
broken no-limit     'C9 '         $c 's/writes < MOST_WRITES \&\& ++writes/++writes/; s/round < 3/round < 9/; s/round == 2/round == 8/' &
broken ctrl-c       'the mouse got' $c 's/SIGINT, SIGTERM, //' &
broken no-stop      'C[35] '         $c 's/else if (stopped(signals, 0))/else if (0)/' &
broken wrong-color  'C3 '         $c 's/picture\[3\] = {0x00, 0xFF, 0x00}/picture[3] = {0x00, 0x00, 0xFF}/' &
broken deaf         'C8 '         $c 's/memcmp(now\[0\], picture, 3) || memcmp(now\[1\], steady, 3)/0/' &
broken silent-loss  'C[79] '      $c 's/^        return 3;/        return 2;/' &
wait
cat "$work"/*.result
grep -q '^FAIL' "$work"/*.result && bad=1
[ $bad = 0 ] && echo "Mouse check: PASS" || echo "Mouse check: FAIL"
exit $bad
