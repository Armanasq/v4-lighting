#!/bin/bash
# Setup check: the real setup.py and setup-root.sh with real package managers, sudo and polkit, in containers.
#
#     tests/setup_check.sh            everything
#     tests/setup_check.sh -v lock    only these cases, with everything they print
#
# Needs Docker without sudo, and the internet. It never runs setup on this computer: the app is mounted
# read-only, no container is privileged or sees /dev or /etc of the host, at most three run at once, and
# images that were not here before are removed at the end.
# DURATION_AND_SIZE
#
# Pass criteria, written before the first run. An exit code of 0 is never enough on its own.
# install-*   Each distribution, from its own image: no compiler, no parec and empty package lists before.
#   driver    build_driver() compiles v4hid.c with its own flags, and the result loads and has v4_open
#   sound     parec --version answers
#   python    numpy adds 0..9 to 45 and Tcl, through tkinter, says that 6*7 is 42
#   repeat    the same jobs again succeed and change no package
# offline-*   Each distribution without a network: setup fails, and the message is about the connection.
# busy-*      Another real installer is at work: setup waits, and both finish.
# killed-*    The package manager is killed with NumPy half unpacked: running setup again repairs it, or
#             (Arch) says exactly which leftover is in the way, and works once that is removed.
# arch-old    Package list from two months ago: nothing is changed, and the message asks for a full update.
# password    Each with its own message and no rule written: cancelled in the dialog, wrong password in the
#             dialog, wrong password three times, account without rights, no dialog program, polkit not
#             running, no pkexec. The right password, in the dialog and in the terminal, installs the rule.
# rule        The rule opens exactly the devices in setup.LIGHTS. A missing rules.d is made; repeating is safe;
#             removing works; without a running udev it says that a restart is needed. udev's own checker
#             accepts it. Of the devices connected to this computer, real udev opens the light interfaces and
#             no other interface of the same devices (their keys and movement).
# outdated    A rule of an older version: offered again if a connected device is not covered, else not.
#             (The device files are simulated in this case.)
# full        Full disk: said so, and an older rule stays whole. The same for the app's own cache.
# readonly    Read-only system: said so.
# lock        Package or list lock held for 20 s: setup waits and works. Held forever: said so after 2 minutes.
# repository  A broken extra repository does not stop the installation.
# unknown     Alpine: refused with the names of the packages, before a password and with exit code 3.
# images      NixOS, Silverblue, MicroOS and SteamOS: refused before a password, each with its own way.
#             Only the marks these systems are recognized by are present here, not the systems themselves.
# messages    Failures seen while this was developed, word for word, are explained by their cause.
# python      Started with a Python that can't see system packages: said so before a password.
# hostile     Other arguments are refused before any change; PATH, shell functions and startup files of the
#             user don't reach root; a folder name with spaces, quotes and $() is only a name; the script
#             being replaced while root runs it changes nothing.
set -u
APP=$(cd "$(dirname "$0")/.." && pwd)
WORK=$(mktemp -d)
VERBOSE=
[ "${1-}" != -v ] || { VERBOSE=1; shift; }
declare -A IMAGE=([ubuntu22]=ubuntu:22.04 [ubuntu24]=ubuntu:24.04 [debian12]=debian:12 [fedora]=fedora:latest
                  [arch]=archlinux:latest [suse]=opensuse/tumbleweed:latest)
SYSTEMS="ubuntu22 ubuntu24 debian12 fedora arch suse"

clean() {
    docker ps -aq --filter "name=v4setup-$$-" | xargs -r docker rm -f >/dev/null 2>&1
    docker rmi "v4setup-outcomes-$$" >/dev/null 2>&1
    for image in "${IMAGE[@]}" alpine:latest; do
        grep -qxF "$image" "$WORK/before" || docker rmi "$image" >/dev/null 2>&1
    done
    rm -rf "$WORK"
}
docker images --format '{{.Repository}}:{{.Tag}}' > "$WORK/before" || exit 1
trap clean EXIT
trap 'exit 130' INT TERM

mkdir "$WORK/t"
cat > "$WORK/t/lib.sh" <<'LIB'
# Used inside the containers. A result line is "PASS name detail" or "FAIL name detail".
exec 2>&1
export PYTHONDONTWRITEBYTECODE=1 V4_HIDRAW=/nolights  # no devices: "access" is done when the rule exists
RULE=/etc/udev/rules.d/70-v4-lighting.rules
ROOT="sh /app/v4/system/setup-root.sh"

that() {  # that <name> <detail> <command...>: PASS if the command succeeds
    name=$1 detail=$2; shift 2
    if "$@"; then echo "PASS $name $detail"; else echo "FAIL $name $detail"; fi
}
says() {  # says <name> <pattern>: the message in $out fits. The message is what follows RESULT, or else everything
    message=$(echo "$out" | sed -n '/^RESULT/,$s/^RESULT //;/^\(True\|False\)|/,$p')
    line=$(echo "${message:-$out}" | tr '\n' ' ' | sed 's/ $//')
    if echo "$line" | grep -Eq "$2"; then echo "PASS $1 $(echo "$line" | tail -c 330)"; else echo "FAIL $1 $line"; fi
}
user() { runuser -u "${WHO:-u}" -- env HOME="/home/${WHO:-u}" "$@"; }
ask() { out=$(user "$@"); echo "$out"; }
half_unpack_numpy() {
    $ROOT numpy > /tmp/killed.log &
    until find /usr/lib*/python3* -maxdepth 2 -name numpy 2>/dev/null | grep -q .; do
        kill -0 $! 2>/dev/null || return 1
        sleep .02
    done
    kill -9 $!
    for p in /proc/[0-9]*; do
        case $(readlink "$p/exe") in */apt-get|*/dpkg|*/dpkg-deb|*/dnf5|*/dnf|*/pacman|*/zypper|*/rpm) kill -9 "${p#/proc/}" ;; esac
    done
    sleep 1
}
numpy_works() { [ "$(python3 -c 'import numpy; print(numpy.arange(10).sum())')" = 45 ]; }
packages() { if command -v pacman >/dev/null; then pacman -Q; elif command -v dpkg >/dev/null; then dpkg -l; else rpm -qa | sort; fi; }
LIB
cat > "$WORK/t/http.sh" <<'HTTP'
# Some networks block HTTPS from containers. Then the same signed packages come over HTTP.
for site in https://geo.mirror.pkgbuild.com/ https://mirrors.fedoraproject.org/; do
    curl -m 15 -so /dev/null $site || blocked=1
done
if [ -n "${blocked-}" ]; then
    echo "NOTE network HTTPS does not work from containers here, so a plain HTTP mirror of the distribution was used"
    if [ -d /etc/dnf/repos.override.d ]; then
        printf '%s\n' '[fedora]' metalink= 'baseurl=http://ftp.fau.de/fedora/linux/releases/$releasever/Everything/$basearch/os/' \
            '[updates]' metalink= 'baseurl=http://ftp.fau.de/fedora/linux/updates/$releasever/Everything/$basearch/' \
            '[fedora-cisco-openh264]' enabled=0 > /etc/dnf/repos.override.d/http.repo
    fi
    [ ! -e /etc/pacman.d/mirrorlist ] || echo 'Server = http://geo.mirror.pkgbuild.com/$repo/os/$arch' > /etc/pacman.d/mirrorlist
fi
HTTP
cat > "$WORK/t/ask.py" <<'ASK'
"""Calls the app's own setup.run(jobs) and prints "RESULT worked|message".

TYPED=a,b   it runs on a terminal, where the next answer is typed at every password prompt
DIALOG=a    the session has a password dialog (polkit's own pkttyagent), where a is typed
DIALOG=     the session has a password dialog, on polkit's D-Bus interface, and the user cancels it"""
import os, pty, subprocess, sys, threading, time
sys.path.insert(0, os.environ.get("APP", "/app"))


def type_into(terminal, answers):
    seen = b""
    while True:
        try:
            data = os.read(terminal, 4096)
        except OSError:
            return
        if not data:
            return
        os.write(1, data.replace(b"\r", b""))
        seen += data
        if b"assword" in seen.splitlines()[-1] and seen.rstrip().endswith(b":"):
            os.write(terminal, answers.pop(0).encode() + b"\n" if answers else b"\x03")
            seen = b"\n"


def cancelling_dialog():
    from gi.repository import Gio, GLib
    bus = cancelling_dialog.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
    node = Gio.DBusNodeInfo.new_for_xml(
        '<node><interface name="org.freedesktop.PolicyKit1.AuthenticationAgent"><method name="BeginAuthentication">'
        '<arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>'
        '<arg type="a{ss}" direction="in"/><arg type="s" direction="in"/><arg type="a(sa{sv})" direction="in"/></method>'
        '<method name="CancelAuthentication"><arg type="s" direction="in"/></method></interface></node>')

    def called(*about):
        print("dialog:", about[5][1], flush=True)
        about[-1].return_dbus_error("org.freedesktop.PolicyKit1.Error.Cancelled", "cancelled by the user")
    bus.register_object("/agent", node.interfaces[0], called, None, None)
    start = int(open("/proc/self/stat").read().rsplit(")", 1)[1].split()[19])
    subject = ("unix-process", {"pid": GLib.Variant("u", os.getpid()), "start-time": GLib.Variant("t", start),
                                "uid": GLib.Variant("i", os.getuid())})
    bus.call_sync("org.freedesktop.PolicyKit1", "/org/freedesktop/PolicyKit1/Authority", "org.freedesktop.PolicyKit1.Authority",
                  "RegisterAuthenticationAgent", GLib.Variant("((sa{sv})ss)", (subject, "C", "/agent")), None, 0, -1, None)
    threading.Thread(target=GLib.MainLoop().run, daemon=True).start()


def ask():
    from v4.system import setup
    dialog = os.environ.pop("DIALOG", None)
    if dialog == "":
        cancelling_dialog()
    elif dialog:
        ours, theirs = pty.openpty()
        subprocess.Popen(["setsid", "--ctty", "pkttyagent", "--process", str(os.getpid())], stdin=theirs, stdout=theirs, stderr=theirs)
        threading.Thread(target=type_into, args=(ours, [dialog]), daemon=True).start()
        time.sleep(1)
    worked, message = setup.run(sys.argv[1:])
    print(f"\nRESULT {worked}|{message}", flush=True)


if "TYPED" in os.environ:
    answers = os.environ.pop("TYPED").split(",")
    pid, terminal = pty.fork()
    if not pid:
        ask()
        sys.exit()
    type_into(terminal, answers)
    os.waitpid(pid, 0)
else:
    ask()
ASK

# run <case> <image> [docker options]: run the script on stdin in a new container
run() {
    local name=$1 image=$2; shift 2
    cat > "$WORK/t/$name.sh"
    timeout 1800 docker run --rm --name "v4setup-$$-$name" -v "$APP:/app:ro" -v "$WORK/t:/t:ro" "$@" "$image" \
        sh -c ". /t/lib.sh; . /t/$name.sh"
}

install_case() {
    run "install-$1" "${IMAGE[$1]}" <<'SH'
that before "no compiler, no parec, no package list" sh -c '
    ! command -v gcc && ! command -v parec && ! ls /var/lib/apt/lists/*Packages* /var/lib/pacman/sync/*.db /var/cache/libdnf5/*/repodata /var/cache/zypp/solv/*oss*' 2>/dev/null
command -v apt-get >/dev/null || command -v zypper >/dev/null || . /t/http.sh
$ROOT compiler sound numpy tk > /tmp/log; echo "exit code $?"; tail -5 /tmp/log
out=$(python3 -c '
import ctypes, sys; sys.path.insert(0, "/app")
from v4.system import setup
path = setup.build_driver(); ctypes.CDLL(str(path)).v4_open; print("built", path.name, "missing", [j for j in setup.missing() if j != "access"])')
says driver "built v4hid-.* missing \[\]$"
out=$(gcc --version | head -1; parec --version | head -1)
says sound "pacat [0-9]+"
out=$(python3 -c 'import numpy, tkinter; print(numpy.__version__, numpy.arange(10).sum(), tkinter.TkVersion, tkinter.Tcl().eval("expr 6*7"))')
says python "^[0-9.]+ 45 [89]\.[0-9]+ 42$"
packages > /tmp/before
$ROOT compiler sound numpy tk > /tmp/log; code=$?; packages > /tmp/after
that repeat "exit code $code, $(wc -l < /tmp/after) lines of packages unchanged" [ "$code $(cat /tmp/after)" = "0 $(cat /tmp/before)" ]
SH
}

explain() {  # what setup.py would say about this output
    PYTHONDONTWRITEBYTECODE=1 python3 -c '
import sys; sys.path.insert(0, sys.argv[1])
from v4.system import setup
text = sys.stdin.read(); print(setup._explain(setup.PROBLEMS, text) or "Setup failed: " + setup._last_line(text))' "$APP"
}

offline_case() {
    local output message
    output=$(run "offline-$1" "${IMAGE[$1]}" --network none <<'SH'
$ROOT compiler; echo "exit code $?"
SH
)
    echo "$output"
    message=$(explain <<< "$output")
    [[ $output == *"exit code 1"* && $message == "The download servers can't be reached"* ]] &&
        echo "PASS message $message" || echo "FAIL message $message"
}

busy_case() {
    run "busy-$1" "${IMAGE[$1]}" <<'SH'
if command -v apt-get; then apt-get update -q >/dev/null; other="apt-get install -y tcl" sign=/var/lib/dpkg/info/libtcl8.6:amd64.list
elif command -v pacman; then . /t/http.sh; pacman -Syu --noconfirm >/dev/null; other="pacman -S --noconfirm tcl" sign=/var/lib/pacman/db.lck
elif command -v dnf; then . /t/http.sh; dnf makecache >/dev/null; other="dnf install -y apt" sign=/run/dnf/rpmtransaction.lock  # after that apt must not be used
else zypper --non-interactive refresh >/dev/null; other="zypper --non-interactive install tcl" sign=/run/zypp.pid; fi
$other > /tmp/other.log &
for _ in $(seq 600); do [ -e $sign ] && break; sleep .1; done
running=$(kill -0 $! 2>/dev/null && echo "was still working")
$ROOT sound > /tmp/log; code=$?
wait $!; other_code=$?
tail -3 /tmp/log /tmp/other.log
that both "exit codes $code and $other_code; the other $running" [ "$code$other_code$running" = "00was still working" ]
out=$(parec --version | head -1); says sound "pacat [0-9]+"
if command -v apt-get && command -v dnf; then
    $ROOT numpy > /tmp/log; code=$?
    that own "Fedora with apt-get installed still uses dnf, exit code $code" numpy_works
fi
SH
}

killed_case() {
    run "killed-$1" "${IMAGE[$1]}" <<'SH'
command -v apt-get >/dev/null || command -v zypper >/dev/null || . /t/http.sh
that killed "in the middle of unpacking NumPy" half_unpack_numpy
if [ -e /var/lib/pacman/db.lck ]; then
    out=$($ROOT numpy 2>&1; echo "exit code $?"); echo "$out" | tee /tmp/locked
    says lock "unable to lock database.*exit code 1"
    rm /var/lib/pacman/db.lck  # what the message says
fi
$ROOT numpy > /tmp/log; code=$?; tail -5 /tmp/log
that again "exit code $code, NumPy adds up" numpy_works
that again-code "$code" [ $code = 0 ]
SH
}

arch_old_case() {
    local output
    output=$(run arch-old "${IMAGE[arch]}" <<'SH'
. /t/http.sh
cp /etc/pacman.d/mirrorlist /tmp/now
echo 'Server = http://archive.archlinux.org/repos/2026/10/20/$repo/os/$arch' > /etc/pacman.d/mirrorlist
that list "from 2026-10-20" pacman -Sy
cp /tmp/now /etc/pacman.d/mirrorlist
packages > /tmp/before
echo ======
$ROOT numpy; echo "exit code $?"
echo ======
packages > /tmp/after
that unchanged "$(wc -l < /tmp/after) packages" [ "$(cat /tmp/after)" = "$(cat /tmp/before)" ]
SH
)
    echo "$output"
    message=$(awk '/^======/ {on = !on} on' <<< "$output" | explain)
    [[ $output == *"exit code 1"* && $message == *"out of date"*"pacman -Syu"* ]] && echo "PASS message $message" || echo "FAIL message $message"
}

password_case() {
    run password "v4setup-outcomes-$$" --network none <<'SH'
no_rule() { that "$1" "no rule was written" [ ! -e $RULE ]; }
dbus-daemon --system --fork; /usr/lib/polkit-1/polkitd >/dev/null & sleep 2
ask DIALOG= setsid python3 /t/ask.py access;           says cancelled "^False\|Cancelled. Nothing was changed.$"
ask DIALOG=wrong setsid python3 /t/ask.py access;      says wrong "^False\|The password was not accepted"
ask setsid python3 /t/ask.py access < /dev/null;       says no-dialog "^False\|The password dialog of this system is not working.*sudo sh /app/v4/system/setup-root.sh access$"
ask TYPED=wrong,wrong,wrong python3 /t/ask.py access;  says three-times "^False\|The password was not accepted"
WHO=v; ask TYPED=right python3 /t/ask.py access;       says no-rights "^False\|This account may not administer"; WHO=u
no_rule after-refusals
/usr/lib/systemd/systemd-udevd --daemon
ask DIALOG=right setsid python3 /t/ask.py access;      says right-dialog "^True\|Done$"
that rule-dialog "written" [ -s $RULE ]; rm $RULE
ask TYPED=right python3 /t/ask.py access;              says right-terminal "^True\|Done$"
that rule-terminal "written" [ -s $RULE ]
ask TYPED= python3 /t/ask.py access;                   says nothing-to-do "^True\|Everything is already set up$"; rm $RULE
pkill dbus-daemon; sleep 1
ask setsid python3 /t/ask.py access < /dev/null;       says no-polkit "^False\|The password dialog of this system is not working"
rm /usr/bin/pkexec
ask setsid python3 /t/ask.py access < /dev/null;       says no-pkexec "^False\|This system has no password dialog.*sudo sh"
rm /usr/bin/sudo
ask setsid python3 /t/ask.py access < /dev/null;       says no-sudo "^False\|.*su -c 'sh /app/v4/system/setup-root.sh access'$"
no_rule after-all
SH
}

rule_case() {
    run rule "v4setup-outcomes-$$" --network none <<'SH'
rm -r /etc/udev/rules.d
out=$(python3 /t/ask.py access); says no-udevd "^False\|The rule is installed. Restart the computer to finish"
that folder "made again, mode $(stat -c %a /etc/udev/rules.d) and $(stat -c %a:%U $RULE)" [ "$(stat -c %a /etc/udev/rules.d)$(stat -c %a:%U $RULE)" = 755644:root ]
out=$(python3 -c '
import re, sys; sys.path.insert(0, "/app")
from v4.system import setup
text = open(sys.argv[1]).read()
rule = set(re.findall(r"idVendor}==\"(\w+)\", ATTRS{idProduct}==\"(\w+)\", ENV{V4_LIGHTS}=\"0(\w)\"", text))
steps = set(re.findall(r"ENV{V4_LIGHTS}==\"0(\w)\", ATTRS{bInterfaceNumber}==\"0\1\", TAG", text))
print(len(rule), "models", "same" if rule == set(setup.LIGHTS) and steps == {i for *_, i in rule} else "DIFFERENT")' $RULE)
says same-as-app "^[1-9][0-9]* models same$"
/usr/lib/systemd/systemd-udevd --daemon
cp $RULE /tmp/first
$ROOT access; code=$?
that repeat "exit code $code, same rule, nothing left over" [ "$code $(ls /etc/udev/rules.d | wc -l) $(cat $RULE)" = "0 1 $(cat /tmp/first)" ]

# The devices of this computer, as the container sees them in /sys. Nothing is sent to them or opened.
out=$(for entry in /sys/class/hidraw/hidraw*; do
    id=$(sed -n 's/^HID_ID=.*:0000\(....\):0000\(....\)$/\1:\2/p' $entry/device/uevent | tr A-F a-f)
    grep -qi "idVendor}==\"${id%:*}\", ATTRS{idProduct}==\"${id#*:}\"" $RULE || continue
    part=$(sed -n 's/^HID_PHYS=.*input//p' $entry/device/uevent)
    udevadm test $entry 2>&1 | grep -q ':uaccess:' && echo "$id/$part open" || echo "$id/$part closed"
done | sort); echo "$out"
if [ -n "$out" ]; then
    wanted=$(python3 -c 'import sys; sys.path.insert(0, "/app"); from v4.system import setup; print(*sorted(f"{v}:{p}/{i} open" for v, p, i in setup.LIGHTS), sep="\n")')
    opened=$(echo "$out" | grep open)
    models=$(echo "$out" | cut -d/ -f1 | sort -u)
    that connected "$(echo $out)" [ "$opened" = "$(echo "$wanted" | grep -F "$models")" ]
else
    echo "NOTE connected no supported device is connected, so the rule was not tried on one"
fi

$ROOT remove-access; $ROOT remove-access; code=$?
that remove "twice, exit code $code" [ $code = 0 -a ! -e $RULE ]
rm $(command -v udevadm)
out=$(python3 /t/ask.py access); says no-udev "^False\|This system has no udev"
that no-udev-rule "not written" [ ! -e $RULE ]
SH
    # Arch has the newest udev, with a checker for rules.
    run rule-syntax "${IMAGE[arch]}" --network none <<'SH'
$ROOT access >/dev/null
out=$(udevadm verify --no-summary $RULE; echo "exit code $?"); echo "$out"
says syntax "^exit code 0$"
SH
}

outdated_case() {
    run outdated "v4setup-outcomes-$$" --network none <<'SH'
device() {  # device <name> <vendor> <product> <mode>
    mkdir -p /lights/$1/device; printf 'HID_ID=0003:0000%s:0000%s\nHID_PHYS=usb-1/input0\n' $2 $3 > /lights/$1/device/uevent
    touch /lights/$1/node; chown u /lights/$1/node; chmod $4 /lights/$1/node
}
printf 'ATTRS{idVendor}=="1532", ATTRS{idProduct}=="0c02", TAG+="uaccess"\n' > $RULE
device hidraw0 1532 0C02 600
ask V4_HIDRAW=/lights TYPED= python3 /t/ask.py access; says covered "^True\|Everything is already set up$"
device hidraw1 1038 113A 000
/usr/lib/systemd/systemd-udevd --daemon
ask V4_HIDRAW=/lights TYPED=right python3 /t/ask.py access; says renewed "^False\|The rule is installed. Unplug"
that new-rule "covers the added device" grep -q '"1038", ATTRS{idProduct}=="113a"' $RULE
SH
}

full_case() {
    run full "v4setup-outcomes-$$" --tmpfs /var/cache/apt/archives:size=1m --tmpfs /etc/udev/rules.d:size=8k --tmpfs /small:size=8k <<'SH'
echo "# older rule" > $RULE; cat /dev/zero > /etc/udev/rules.d/filler
out=$($ROOT access 2>&1; echo "exit code $?"); says rule "No space left.*exit code [12]$"
that old-rule "still whole, nothing left over" [ "$(cat $RULE; ls /etc/udev/rules.d | wc -l)" = "# older rule
2" ]
out=$(python3 /t/ask.py sound); says packages "^False\|The disk is full"
apt-get install -yq gcc libc6-dev -o Dir::Cache::archives=/tmp/ >/dev/null
cat /dev/zero > /small/filler
out=$(XDG_CACHE_HOME=/small python3 /t/ask.py compiler); says driver "^False\|The light driver.*No space left"
SH
}

readonly_case() {
    run readonly "v4setup-outcomes-$$" --read-only --tmpfs /tmp <<'SH'
out=$(python3 /t/ask.py access); says rule "^False\|The system files are read-only"
out=$(python3 /t/ask.py sound); says packages "^False\|The system files are read-only"
SH
}

lock_case() {
    run lock "v4setup-outcomes-$$" <<'SH'
hold() {  # the way apt holds it
    python3 -c "import fcntl, sys, time; f = open(sys.argv[1], 'w'); fcntl.lockf(f, fcntl.LOCK_EX); print('held', flush=True); time.sleep(int(sys.argv[2]))" "$@" > /tmp/held &
    until grep -q held /tmp/held; do sleep .1; done
}
hold /var/lib/apt/lists/lock 20; start=$(date +%s)
out=$(python3 /t/ask.py sound); says lists "^True\|Done$"
that lists-waited "$(($(date +%s) - start)) s" [ $(($(date +%s) - start)) -ge 19 ]
hold /var/lib/dpkg/lock-frontend 20; start=$(date +%s)
out=$(python3 /t/ask.py numpy); says packages "^True\|Done$"
that packages-waited "$(($(date +%s) - start)) s" [ $(($(date +%s) - start)) -ge 19 ]
hold /var/lib/dpkg/lock-frontend 900; start=$(date +%s)
out=$(python3 /t/ask.py tk); says forever "^False\|Another program is installing software. Try again when it is finished.$"
that forever-waited "$(($(date +%s) - start)) s" [ $(($(date +%s) - start)) -ge 119 ]
SH
}

repository_case() {
    run repository "v4setup-outcomes-$$" <<'SH'
echo "deb http://deb.debian.org/debian no-such-release main" > /etc/apt/sources.list.d/broken.list
apt-get update >/dev/null; code=$?; that broken "apt-get update ends with exit code $code" [ $code != 0 ]
rm -rf /var/lib/apt/lists/*
out=$(python3 /t/ask.py sound); says installs "^True\|Done$"
SH
}

unknown_case() {
    run unknown alpine:latest --network none <<'SH'
out=$($ROOT --check numpy tk 2>&1; echo "exit code $?"); says packages "Debian packages: python3-numpy python3-tk exit code 3$"
out=$($ROOT --check access 2>&1; echo "exit code $?"); says access "no udev.* exit code 4$"
SH
    run unknown-message "v4setup-outcomes-$$" --network none <<'SH'
rm /usr/bin/apt-get; ask setsid python3 /t/ask.py numpy tk; says message "^False\|This Linux distribution is not known to V4 Lighting. .*python3-numpy python3-tk$"
SH
}

images_case() {
    run images "v4setup-outcomes-$$" --network none <<'SH'
program() { printf '#!/bin/sh\necho "must not run" >&2; exit 1\n' > /usr/bin/$1; chmod +x /usr/bin/$1; }
touch /etc/NIXOS
ask setsid python3 /t/ask.py compiler; says nixos "^False\|NixOS only changes through configuration.nix.*equivalent of these Debian packages: gcc"
ask setsid python3 /t/ask.py access;   says nixos-rule "^False\|NixOS .*services.udev.packages"
rm /etc/NIXOS; touch /run/ostree-booted; program rpm-ostree
ask setsid python3 /t/ask.py compiler; says silverblue "^False\|.*rpm-ostree install gcc glibc-devel"
rm /usr/bin/rpm-ostree
ask setsid python3 /t/ask.py sound;    says other-ostree "^False\|.*in its image: pulseaudio-utils"
rm /run/ostree-booted; program transactional-update
ask setsid python3 /t/ask.py tk;       says microos "^False\|.*transactional-update pkg install python3-tk"
rm /usr/bin/transactional-update; rm /etc/os-release; program pacman; printf 'ID=steamos\nID_LIKE=arch\n' > /etc/os-release
ask setsid python3 /t/ask.py sound;    says steamos "^False\|.*steamos-readonly.*libpulse"
/usr/lib/systemd/systemd-udevd --daemon
out=$(python3 /t/ask.py access);       says steamos-rule "^True\|Done$"
SH
}

messages_case() {
    local name pattern text message
    while IFS='|' read -r name pattern text; do
        message=$(explain <<< "$text")
        [[ $message == $pattern ]] && echo "PASS $name $message" || echo "FAIL $name $message"
    done <<'TEXT'
slow-mirror|The download servers can't be reached*|error: failed retrieving file 'python-3.14.10-1-x86_64.pkg.tar.zst' from geo.mirror.pkgbuild.com : Operation too slow. Less than 1 bytes/sec transferred the last 10 seconds
dnf-timeout|The download servers can't be reached*|>>> Curl error (28): Timeout was reached for https://mirrors.fedoraproject.org/metalink?repo=fedora-45&arch=x86_64 [Connection timed out after 30000 milliseconds]
other-cause|Setup failed: E: Unable to locate package x|E: Unable to locate package x
TEXT
}

python_case() {
    run python "v4setup-outcomes-$$" --network none <<'SH'
cp "$(readlink -f /usr/bin/python3)" /opt/python3
ask setsid /opt/python3 /t/ask.py numpy; says other-python "^False\|The app was started with /opt/python3.*/usr/bin/python3 /app/v4lighting.py$"
SH
}

hostile_case() {
    run hostile "v4setup-outcomes-$$" <<'SH'
/usr/lib/systemd/systemd-udevd --daemon
wrong=
for bad in "access; touch /pwned" "-access" "" "access compiler" '$(touch /pwned)' "../access" "--check" "ACCESS" "access
remove-access"; do
    $ROOT access "$bad" >/dev/null 2>&1; [ $? = 2 ] || wrong="$wrong [$bad]"
done
$ROOT >/dev/null 2>&1; [ $? = 2 ] || wrong="$wrong [none]"
that arguments "refused: ${wrong:-all}" [ -z "$wrong" -a ! -e /pwned -a ! -e $RULE ]
out=$(user $ROOT access 2>&1; echo "exit code $?"); says not-root "administrator rights exit code 2$"

mkdir /evil; for tool in id udevadm mv cat apt-get sh; do printf '#!/bin/sh\ntouch /pwned\n' > /evil/$tool; chmod 755 /evil/$tool; done
echo "touch /pwned" > /evil/start; chmod -R a+rX /evil
echo 'Defaults !authenticate' > /etc/sudoers.d/test
user env PATH=/evil:/usr/bin:/bin ENV=/evil/start BASH_ENV=/evil/start 'BASH_FUNC_udevadm%%=() { touch /pwned; }' /usr/bin/sudo /bin/sh /app/v4/system/setup-root.sh access; code=$?
that environment "exit code $code, nothing of the user ran as root" [ $code = 0 -a -s $RULE -a ! -e /pwned ]; rm $RULE

folder="/opt/it's a \"test\" \$(touch pwned) \`id\` ; app"; mkdir -p "$folder"; cp -r /app/v4 /app/v4lighting.py "$folder"
rm /etc/sudoers.d/test
ask APP="$folder" TYPED=right python3 /t/ask.py access; says folder "^True\|Done$"
rm -f $RULE
ask APP="$folder" setsid python3 /t/ask.py access < /dev/null
line=$(echo "$out" | tail -1); echo "by hand: $line"
echo 'Defaults !authenticate' > /etc/sudoers.d/test
user sh -c "cd /tmp && $line"; that folder-by-hand "the line shown to the user works" [ -s $RULE -a ! -e /tmp/pwned -a ! -e pwned ]

for shell in dash bash; do
    cp /app/v4/system/setup-root.sh /tmp/mine.sh; apt-get remove -yq pulseaudio-utils >/dev/null 2>&1
    $shell /tmp/mine.sh sound > /tmp/log & sleep 1
    yes 'touch /pwned' | head -c 60000 > /tmp/mine.sh; wait $!; code=$?
    that "replaced-$shell" "exit code $code, $(parec --version | head -1)" [ $code = 0 -a ! -e /pwned ]
done
SH
}

CASES=()
for name in $SYSTEMS; do CASES+=("install-$name"); done
CASES+=(lock busy-fedora busy-arch busy-suse busy-debian12 killed-fedora killed-arch killed-suse killed-debian12 arch-old
        password rule outdated full readonly repository unknown images messages python hostile)
for name in $SYSTEMS; do CASES+=("offline-$name"); done
[ $# = 0 ] || CASES=("$@")

one() {
    local start=$SECONDS
    case $1 in
        install-*|offline-*|busy-*|killed-*) "${1%%-*}_case" "${1#*-}" ;;
        *) "${1//-/_}_case" ;;
    esac > "$WORK/$1.log" 2>&1
    grep -qa '^PASS\|^FAIL' "$WORK/$1.log" || echo "FAIL case nothing was checked" >> "$WORK/$1.log"
    {
        flock 9
        [ -z "$VERBOSE" ] || sed 's/^/    | /' "$WORK/$1.log"
        grep -a '^PASS\|^FAIL\|^NOTE' "$WORK/$1.log" | while read -r verdict what detail; do
            printf '%s  %-15s %-16s %s\n' "$verdict" "$1" "$what" "$detail"
        done
        ! grep -qa '^FAIL' "$WORK/$1.log" || [ -n "$VERBOSE" ] || tail -25 "$WORK/$1.log" | sed 's/^/    | /'
        echo "      $1 took $((SECONDS - start)) s"
    } 9> "$WORK/print"
    ! grep -qa '^FAIL' "$WORK/$1.log"
}

# A Debian with everything a desktop has for asking a password. The other images are used as they come.
if [[ " ${CASES[*]} " =~ \ (lock|password|rule|outdated|full|readonly|repository|unknown|images|python|hostile)\  ]]; then
    docker build -q -t "v4setup-outcomes-$$" - > "$WORK/build" 2>&1 <<'DOCKER' || { cat "$WORK/build"; echo "FAIL  the test image could not be built"; exit 1; }
FROM debian:12
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends \
        udev python3 python3-gi sudo pkexec polkitd dbus procps && rm -rf /var/lib/apt/lists/* \
 && useradd -m u && usermod -aG sudo u && useradd -m v && echo 'u:right' | chpasswd && echo 'v:right' | chpasswd && install -d /run/dbus
DOCKER
fi

failed=0 active=0
for name in "${CASES[@]}"; do
    if [ $active = 3 ]; then wait -n || failed=$((failed + 1)); active=$((active - 1)); fi
    one "$name" &
    active=$((active + 1))
done
while [ $active -gt 0 ]; do wait -n || failed=$((failed + 1)); active=$((active - 1)); done
echo "${#CASES[@]} cases, $failed failed, $((SECONDS / 60)) min"
[ $failed = 0 ]
