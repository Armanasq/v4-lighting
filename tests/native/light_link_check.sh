#!/bin/sh
# Checks the root helper that makes the Bluetooth connection of a light faster, on a simulated radio. No Bluetooth is touched, and
# nothing here is root but in a container without a network. Usage: tests/native/light_link_check.sh
# Passes only if light_link_check.c passes, and if it fails for the expected reason on every deliberately broken copy.
set -u
here=$(cd "$(dirname "$0")" && pwd) || exit 1
work=$(mktemp -d -p "$([ -w /dev/shm ] && echo /dev/shm || echo /tmp)") || exit 1
trap 'rm -rf "$work"' EXIT
cc=${CC:-gcc}
source=$here/../../v4/native/light_link.c
bad=0
fail() { echo "FAIL  $*"; bad=1; }

"$cc" -std=gnu11 -O2 -Wall -Wextra -Werror -fanalyzer -o "$work/real" "$source" && echo "PASS  builds, gcc -fanalyzer" || fail "build"
check() { # folder with light_link.c, warnings
    mkdir -p "$1/run"
    "$cc" -std=gnu11 -O1 -g $2 -Wno-unused-result -fsanitize=address,undefined -fno-sanitize-recover=all -DPROGRAM="\"$1/light_link.c\"" \
        -o "$1/check" "$here/light_link_check.c" && (cd "$1/run" && ../check >../out 2>../err)
}
mkdir "$work/ok" && cp "$source" "$work/ok/"
check "$work/ok" "-Wall -Wextra -Werror" && cat "$work/ok/err" || { fail light_link_check.c; tail -n 5 "$work/ok/err"; }

# Break one thing at a time: name, what the check must say, sed command.
broken() {
    mkdir "$work/$1" && sed "$3" "$source" >"$work/$1/light_link.c"
    if cmp -s "$source" "$work/$1/light_link.c"; then
        echo "FAIL  broken '$1': nothing was changed, update light_link_check.sh"
    elif check "$work/$1" -w; then
        echo "FAIL  broken '$1' was not noticed"
    elif ! grep -q "FAIL  $2" "$work/$1/err"; then
        echo "FAIL  broken '$1' failed for another reason: $(tail -n 2 "$work/$1/err" | tr '\n' ' ')"
    else
        echo "PASS  caught '$1': $(grep -m1 "FAIL  $2" "$work/$1/err" | cut -c1-120)"
    fi >"$work/$1.result"
}
broken interval      S1 's/INTERVAL 12 /INTERVAL 6 /' &
broken timeout       S1 's/TIMEOUT 500 /TIMEOUT 50 /' &
broken handle        S1 's/(uint8_t)handle, (uint8_t)(handle >> 8)/(uint8_t)(handle >> 8), (uint8_t)handle/' &
broken first-radio   S1 's/adapter = all.at\[i\].number, handle/adapter = 0, handle/' &
broken any-side      S2 's/ && list.at\[k\].out//' &
broken any-role      S2 's/ && list.at\[k\].mode & CENTRAL//' &
wait
broken any-kind      S2 's/ && list.at\[k\].type == LE//' &
broken not-open-yet  S2 's/ && list.at\[k\].state == CONNECTED//' &
broken radio-off     S2 's/if (!(all.at\[i\].flags & UP))/if (0)/' &
broken two           S2 's/if (found != 1)/if (!found)/' &
broken cut-off       S2 's/ || list.count >= CONNECTIONS//' &
broken encrypted     S2 's/if (list.at\[k\].mode & SECURED)/if (0)/' &
wait
broken keys          S3 's/"Key", 3))/"LinkKey", 7))/' &
broken indented      S3 's/while (line < next \&\& (.*$/while (0)/' &
broken any-text      S3 "s/ && \*line == '\[' &&/ \&\&/" &
broken unseen        S3 's/^        return errno != ENOENT;/        return 0;/' &
broken no-folder     S3 '/if (folder < 0)/{n;s/return 1/return 0/}' &
wait
broken too-long      S3 '/if (size == sizeof text)/{n;s/return 1/return 0/}' &
broken links         S1 's/O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);/O_NONBLOCK | O_CLOEXEC);/' &
broken more-input    S4 's/if (size != 17 \&\& .*/if (size < 17)/' &
broken separators    S4 "s/ || (i < 5 \&\& text\[3 \* i + 2\] != ':')//" &
broken argument      S4 's/argc != 1 || //' &
broken endless       S4 's/alarm(10);/alarm(30);/' &
wait
broken minute        S5 's/PER_MINUTE 6/PER_MINUTE 7/' &
broken not-counted   S5 's/^    sent\[oldest\] = now;//' &
broken not-saved     S5 's/if (pwrite(.*$/if (pwrite(ledger, sent, sizeof sent, 0) < -1)/' &
broken restart       S5 's/if (sent\[i\] > now)/if (0)/' &
broken damaged       S5 's/if (size \&\& size != sizeof sent)/if (0)/' &
broken open-to-all   S5 's/O_CLOEXEC, 0600)/O_CLOEXEC, 0666)/' &
wait
broken waits-long    S1 's/ANSWER_MS 2000/ANSWER_MS 3000/' &
broken noisy         S6 's/for (int64_t left; .*/for (int64_t left = ANSWER_MS;;) {/' &
broken anothers      S6 's/ \&\& got\[5\] == command\[4\] \&\& got\[6\] == command\[5\]//' &
broken refusal       S6 's/status = got\[3\];/status = 0;/' &
broken still-root    S7 's/if (drop())/drop(); if (0)/' &
broken never-drops   'S[1-7]' 's/if (drop())/if (0)/' &
wait
broken drops-early   'S[1-7]' 's/^    if (paired(about.address, address))/    if (drop() || paired(about.address, address))/' &
broken all-rights    'S[1-7]' 's/{1 << CAP_NET_RAW, 1 << CAP_NET_RAW, 0}/{~0u, ~0u, 0}/' &
broken says-it       'S[1-7]' 's/"this device is paired, or that can.t be seen"/STORAGE "\/A1:B2"/; s/\\"interval\\": %.2f/\\"A1:B2\\": %.2f/' &
wait
cat "$work"/*.result
grep -q '^FAIL' "$work"/*.result && bad=1

# The rights are really gone: as root, in a container, with the calls to the kernel.
if docker image inspect ubuntu:22.04 >/dev/null 2>&1; then
    "$cc" -std=gnu11 -O1 -static -w -DPROGRAM="\"$source\"" -o "$work/rights" "$here/light_link_check.c" &&
        docker run --rm --pull never --network none -v "$work/rights:/rights:ro" ubuntu:22.04 /rights rights || fail "S7, as root"
else
    echo "NOT RUN  S7 as root: there is no Docker with ubuntu:22.04 here"
fi
[ $bad = 0 ] && echo "Light link check: PASS" || echo "Light link check: FAIL"
exit $bad
