#!/bin/sh
# Checks the root helper for lights on graphics cards and memory modules on a bus in memory. No bus of this computer is touched.
# Usage: tests/native/bus_light_check.sh
# Passes only if bus_light_check.c passes, and if it fails for the expected reason on every deliberately broken copy.
set -u
here=$(cd "$(dirname "$0")" && pwd) || exit 1
work=$(mktemp -d -p "$([ -w /dev/shm ] && echo /dev/shm || echo /tmp)") || exit 1
trap 'rm -rf "$work"' EXIT
cc=${CC:-gcc}
source=$here/../../v4/native
bad=0
fail() { echo "FAIL  $*"; bad=1; }

"$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -fanalyzer -o "$work/real" "$source/bus_light.c" && echo "PASS  builds, gcc -fanalyzer" || fail "build"
# What isn't in the program can't be sent: no way around a driver, no transfer without a check, no "quick write", no blocks
grep -v '^ \*\|^/\*' "$source/bus_light.c" | grep -E 'I2C_SLAVE_FORCE|I2C_RDWR|I2C_SMBUS_QUICK|BLOCK|_WORD_|I2C_TENBIT|0x0E|0xE5' && fail "a forbidden transfer is in the program"
[ "$(grep -c 'ioctl(' "$source/bus_light.c")" = 2 ] || fail "more than the two calls that this check knows"
check() { # folder with bus_light.c and bus_cards.h, warnings
    mkdir -p "$1/run"
    "$cc" -std=gnu11 -O1 -g $2 -Wno-unused-result -fsanitize=address,undefined -fno-sanitize-recover=all -DPROGRAM="\"$1/bus_light.c\"" \
        -o "$1/check" "$here/bus_light_check.c" && (cd "$1/run" && ../check >/dev/null 2>../err)
}
mkdir "$work/ok" && cp "$source/bus_light.c" "$source/bus_cards.h" "$work/ok/"
check "$work/ok" "-Wall -Wextra -Werror" && cat "$work/ok/err" || { fail bus_light_check.c; tail -n 5 "$work/ok/err"; }

# Break one thing at a time: name, what the check must say, sed command.
broken() {
    mkdir "$work/$1" && sed "$3" "$source/bus_light.c" >"$work/$1/bus_light.c" && cp "$source/bus_cards.h" "$work/$1/"
    if cmp -s "$source/bus_light.c" "$work/$1/bus_light.c"; then
        echo "FAIL  broken '$1': nothing was changed, update bus_light_check.sh"
    elif check "$work/$1" -w; then
        echo "FAIL  broken '$1' was not noticed"
    elif ! grep -q "FAIL  $2" "$work/$1/err"; then
        echo "FAIL  broken '$1' failed for another reason: $(tail -n 2 "$work/$1/err" | tr '\n' ' ')"
    else
        echo "PASS  caught '$1': $(grep -m1 "FAIL  $2" "$work/$1/err" | cut -c1-120)"
    fi >"$work/$1.result"
}
broken register      B1 's/\[ASUS\] = {0x04/[ASUS] = {0x05/' &
broken mode-last     B1 's/\[ASUS\] = {0x04, 0x07, 1, 1}/[ASUS] = {0x04, 0x07, 1, 0}/' &
broken slot          B1 's/0x58 | (at\[i\]\[1\] & 7)/0x58/' &
broken three-numbers 'B[12]' 's/!memcmp(numbers, CARDS\[i\].numbers, sizeof numbers)/!memcmp(numbers, CARDS[i].numbers, 6)/' &
wait
broken two-cards     B2 's/found == 1 ? least(\*bus, 0) : found ? -ENOTUNIQ/found ? least(*bus, 0) : found ? -ENOTUNIQ/' &
broken busy          B3 's/^    if (ioctl(chip.fd, I2C_SLAVE, \(.*\)))  *\/\*.*/    ioctl(chip.fd, I2C_SLAVE, \1); if (0)/' &
broken half-sign     'B[13]' 's/same(0x20, "\\x15\\x89")/same(0x20, "\\x15")/' &
broken sign-unread   B3 's/^    chip.known = !error;/    chip.known = 1; error = 0;/' &
wait
broken palit-name    'B[23]' 's/same(0x07, "PALIT")/same(0x07, "PALI")/' &
broken any-bus       'B[13]' 's/"NVIDIA i2c adapter 1 at "/"NVIDIA i2c adapter 1"/' &
broken two-buses     B3 's/return found > 1 ? -ENOTUNIQ : number;/return number;/' &
broken other-file    B3 's/ || (int)minor(about.st_rdev) != number//' &
wait
broken lost-write    B4 's/^                if (!equal(&now, &wanted))/                if (0)/' &
broken goes-on       B4 's/^        return -errno;\n    return value/        return 0;/; s/^    if (ioctl(chip.fd, I2C_SMBUS, &message) < 0)/    if (ioctl(chip.fd, I2C_SMBUS, \&message) < 0 \&\& !value)/' &
broken always-writes B5 's/^        if (!equal(&now, &wanted)) {/        if (1) {/' &
broken all-registers B5 's/^        if (now->color\[i\] != wanted->color\[i\])/        if (1)/' &
wait
broken minute        'B[16]' 's/PER_MINUTE = 6/PER_MINUTE = 7/' &
broken day           B6 's/PER_DAY = 50/PER_DAY = 51/' &
broken year          B6 's/PER_YEAR = 1000/PER_YEAR = 1001/' &
broken not-counted   'B[1-6]' 's/^    ledger.writes\[oldest\] = now;//' &
wait
broken memory-free   B6 's/if (round \&\& !spend())/if (0)/' &
broken trusts-date   B6 's/const int64_t off = .*/const int64_t off = date - up - ledger.date;/' &
broken not-saved     B7 's/^                if (!spend())/                if (spend() \&\& 0)/' &
broken damaged       B7 's/if (file.st_size != sizeof ledger || pread(\(.*\)) != sizeof ledger || .*/if (pread(\1) < 0)/' &
wait
broken links         B7 's/O_CLOEXEC | O_NOFOLLOW, 0600)/O_CLOEXEC, 0600)/' &
broken open-to-all   B7 's/O_NOFOLLOW, 0600)/O_NOFOLLOW, 0666)/' &
broken capitals      B8 's/"0123456789abcdef"/"0123456789abcdefABCDEF"/' &
broken flashing      B8 's/(!MODES\[i\].given || .*$/1)/' &
wait
broken first         B9 's/ledger.state == NEW || (ledger.state == SURE \&\& !equal(&ledger.last, &now))/1/' &
broken other-card    B9 's/ledger.state = NEW;$/(void)0;/' &
broken any-maker     B10 's/ \&\& (uint8_t)chip_data\[321\] == 0x9E//' &
broken any-part      B10 's/^            !memcmp(chip_data + 329, "CMR", 3) \&\&/            /' &
wait
broken any-driver    B10 's/ || strcmp(driver, "ee1004\\n")//' &
broken unnoted       'B[1-9]' 's/^    ledger.asking = 1;$//' &
broken asks-again    B12 's/^    if (ledger.asking)$/    if (0)/' &
broken no-end        'B[1-9]' 's/^        ledger.asking = 0;$//' &
broken one-by-one    'B[14]' 's/for (int round = 0; round/for (int round = 1; round/; s/ ? 2 : 1); round++/ ? 2 : 2); round++/' &
broken more-modes    B8 's/ \&\& (!memory || MODES\[i\].family == CORSAIR)//' &
wait
cat "$work"/*.result
grep -q '^FAIL' "$work"/*.result && bad=1
[ $bad = 0 ] && echo "Bus light check: PASS" || echo "Bus light check: FAIL"
exit $bad
