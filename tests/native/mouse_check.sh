#!/bin/sh
# Checks the code for the M99 Pro mouse on a simulated one; no real device is opened. Usage: tests/native/mouse_check.sh
# Passes only if mouse_color_check.c and mouse_light_check.c pass, and one of them fails for the expected reason on every
# deliberately broken copy.
set -u
here=$(cd "$(dirname "$0")" && pwd) || exit 1
work=$(mktemp -d -p "$([ -w /dev/shm ] && echo /dev/shm || echo /tmp)") || exit 1
trap 'rm -rf "$work"' EXIT
cc=${CC:-gcc}
bad=0
fail() { echo "FAIL  $*"; bad=1; }

for source in hardware/mouse_color.c ../v4/native/mouse_light.c; do
    "$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -fanalyzer -o "$work/real" "$here/../$source" && echo "PASS  builds, gcc -fanalyzer: $source" || fail "build $source"
done
mkdir -p "$work/ok/v4/native" "$work/ok/tests"
cp "$here/../../v4/native/holtek_mouse.h" "$here/../../v4/native/mouse_light.c" "$work/ok/v4/native/"
cp -r "$here" "$here/../support" "$here/../hardware" "$work/ok/tests/"
check() { # folder, warnings, color or light
    rm -rf "$1"/run_* "$1/check"
    "$cc" -std=gnu11 -O1 -g $2 -Wno-unused-result -fsanitize=address,undefined -fno-sanitize-recover=all -o "$1/check" "$1/tests/native/mouse_$3_check.c" &&
        mkdir "$1/run_$3" && (cd "$1/run_$3" && ../check >../out 2>../err)
}
for which in color light; do
    check "$work/ok" "-Wall -Wextra -Werror" $which && grep -E '^(PASS|     )' "$work/ok/err" ||
        { fail mouse_${which}_check.c; cat "$work/ok/out" "$work/ok/err" | tail -n 5; }
done

# Break one thing at a time: name, what the check must say, file, sed command.
broken() {
    cp -r "$work/ok" "$work/$1"
    sed -i "$4" "$work/$1/$3"
    if cmp -s "$work/ok/$3" "$work/$1/$3"; then
        echo "FAIL  broken '$1': nothing was changed, update mouse_check.sh"
    elif check "$work/$1" -w "$(case $3 in *light*) echo light ;; *) echo color ;; esac)"; then
        echo "FAIL  broken '$1' was not noticed"
    elif ! cat "$work/$1/err" "$work/$1/out" "$work/$1/run_light/out" 2>/dev/null | grep -q "FAIL.*\($2\)"; then
        echo "FAIL  broken '$1' failed for another reason: $(cat "$work/$1/out" "$work/$1/err" | tail -n 2 | tr '\n' ' ')"
    else
        echo "PASS  caught '$1': $(cat "$work/$1/err" "$work/$1/out" "$work/$1/run_light/out" 2>/dev/null | grep -m1 "FAIL.*\($2\)" | cut -c1-120)"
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
l=v4/native/mouse_light.c
broken minute        'L[12] '    $l 's/PER_MINUTE = 6/PER_MINUTE = 7/' &
broken day           'L2 '        $l 's/PER_DAY = 50/PER_DAY = 51/' &
broken not-counted   'L[128] '    $l 's/^    ledger.writes\[oldest\] = now;//' &
broken newest        'L[124] '     $l 's/ledger.writes\[i\] < ledger.writes\[oldest\]/ledger.writes[i] > ledger.writes[oldest]/' &
broken not-saved     'L[126] '    $l 's/^    return save();/    return 1;/' &
broken no-sync       'L6 '        $l 's/ \&\& !fsync(ledger_file)//' &
broken half          'L[13] '     $l 's/if (needed > left_at(time_now()))/if (needed \&\& !left_at(time_now()))/' &
broken always        'L1 '        $l 's/const int color = memcmp(now, wanted, 3) != 0/const int color = 1/' &
broken wait          'L4 '        $l 's/{MINUTE, DAY, YEAR};/{MINUTE, MINUTE, YEAR};/' &
broken year          'L10 '       $l 's/PER_YEAR = 1000/PER_YEAR = 1001/' &
broken wait-a-year   'L10 '       $l 's/{MINUTE, DAY, YEAR};/{MINUTE, DAY, DAY};/' &
broken start-again   'L11 '       $l 's/^        memcpy(ledger.magic, MAGIC, sizeof MAGIC);$/        memset(ledger.writes, 0, sizeof ledger.writes), memcpy(ledger.magic, MAGIC, sizeof MAGIC);/' &
broken not-taken     'L11 '       $l 's/file.st_size == FIRST_SIZE/0/' &
broken 2099          'L5 '        $l 's/^        recent = DAY;/        ;/' &
broken future        'L5 '        $l 's/if (ledger.writes\[i\] > ledger.now - recent)$/if (0)/' &
wait
broken by-date       'L12 '       $l 's/^    return ledger.now + since_start() - ledger.up;/    return time(NULL);/' &
broken every-off     'L12 '       $l 's/ledger.now == ledger.seen ? date - up - ledger.date : 0/MOST_OFF/' &
broken not-the-last  'L12 '       $l 's/ledger.now == ledger.seen ? //; s/date - up - ledger.date : 0/date - up - ledger.date/; s/^    if (date >= ledger.date)/    if (1)/' &
broken no-off        'L13 '       $l 's/ledger.now == ledger.seen ? date - up - ledger.date : 0/0/' &
broken time-lost     'L13 '       $l 's/^    if (later)/    if (0)/' &
broken no-boot       'L14'        $l 's/^    if (size < 36)/    if (0)/' &
broken from-1970     'L13 '       $l 's/date > 2 \* YEAR ? date : 2 \* YEAR/date/' &
wait
broken new-start     'L6 '        $l 's/^        return -EUCLEAN;/        memset(ledger.writes, 0, sizeof ledger.writes);/' &
broken link          'L6 '        $l 's/O_CLOEXEC | O_NOFOLLOW, 0600/O_CLOEXEC, 0600/' &
broken two-mice      'L7 '        $l 's/found == 1 ? 0/found ? 0/' &
broken arguments     'L7 '        $l 's/ || !effect_allowed(wanted\[3\], wanted\[4\], wanted\[5\])//' &
broken first         'L9'         $l 's/^            if (ledger.state == NEW || .*/            if (1)/' &
broken stranger      'L9'         $l 's/ || (ledger.state == SURE \&\& memcmp(ledger.last, now, 6))) .*/)/' &
broken half-first    'L9'         $l 's/^            ledger.state = HALF;/            ledger.state = SURE;/' &
broken old-first     'L9'         $l 's/if (ledger.state == HALF || .*/if (ledger.state)/' &
broken not-looked    'L8 '        $l 's/^            if (memcmp(now, wanted, 6))/            if (0)/' &
wait
cat "$work"/*.result
grep -q '^FAIL' "$work"/*.result && bad=1
[ $bad = 0 ] && echo "Mouse check: PASS" || echo "Mouse check: FAIL"
exit $bad
