#!/bin/bash
# Setup check: the real setup.py and setup-root.sh with real package managers, sudo and polkit, in containers.
#
#     tests/setup_check.sh               what can be checked without downloading anything (about a minute)
#     tests/setup_check.sh --download    everything. Do not use it on mobile data, see below
#     tests/setup_check.sh -v lock       only these cases, with everything they print
#
# Without --download it never uses the network: containers have none and images are neither pulled nor built.
# A case that would need it is listed as NOT RUN, which is neither a pass nor a failure.
# With --download each thing is loaded once and kept in $V4_CACHE, a folder that is made if it isn't there: the two files of Qt, checked by
# their hashes, and each package and package list. So the next run loads only what is new to it. Without V4_CACHE all of it is
# deleted at the end. $V4_CACHE/fetched has the bytes of each file, and the last line of the check their sum. The packages come through a
# small server beside each container; they are signed, and HTTP mirrors have them for Fedora and Arch.
#
# Measured on 25 December 2026, in MB: Qt 85, Ubuntu 22.04 and 24.04 180 each, Debian 12 150, Debian 13 150 and its image 50, Fedora 530,
# Arch 280, openSUSE 490, the desktop image 195, the other cases 90. Together 2.4 GB, and about an hour on a phone's connection.
#
# Needs Docker without sudo. It never runs setup on this computer: the app is mounted read-only, no container
# is privileged or sees /dev or /etc of the host, and at most three run at once. Images that were not here before
# are removed at the end.
#
# For the case qt-trouble without --download: V4_WHEELS is a folder with the two files named in v4/system/qt.py ($V4_CACHE/wheels is one), and
# V4_DESKTOP is an image of Ubuntu 22.04 with Python and the usual X11 libraries.
#
# Pass criteria, written before the first run. An exit code of 0 is never enough on its own.
# install-*   Each distribution, from its own image: no compiler, no parec and empty package lists before.
#   driver    build_driver() compiles v4hid.c with its own flags, and the result loads and has v4_open
#   sound     parec --version answers
#   python    numpy adds 0..9 to 45
#   repeat    the same jobs again succeed and change no package
#   link      light_link.c is built here, belongs to root, its .source is the file's hash, it refuses nonsense with 2, and removing leaves nothing
#   keys      the same of key_light.c, whose .source is the hash of all files that it is made of
# offline-*   Each distribution without a network: setup fails, and the message is about the connection.
#   tools     A distribution with a name that nobody knows but the same tools gets the same packages.
# qt-*        Each distribution, and Debian 13: Qt from the system's own package (fedora, arch, suse) or as the
#             app's own copy from PyPI (ubuntu22, ubuntu24, debian12, and debian13, whose 6.8 is too old). Then a window filled with 006CB3 reads
#             back as 0, 108, 179, the X11 part loads, and the system's Python has no new package in the second way.
#             What is asked before says which of the two it is, and how large.
#             Without --download, debian13 is a Debian 12 that says it is 13 and offers PySide6 6.8.2: the own copy is chosen, and of the
#             system's packages only what has the libraries in qt.LIBRARIES, and certificates, is asked for.
# qt-trouble  Own copy, each with its own message and nothing half installed: no network, too little space,
#             another window downloading, damaged download, unknown processor. A killed download goes on where it
#             stopped, and a server that closes the connection twice does not matter. The real files come from a server
#             inside the container. Installing needs no password, and removing leaves nothing.
# qt-window   Without a terminal, in a real dialog: "Install" leads to a Qt window on the screen with the right
#             color; a failure is shown in a dialog too.
# real-*      The real window on a new system with the Qt that a new user gets there. The compiler, NumPy and Qt come from setup, the rest that the
#             test needs from the system: a screen without a monitor, OpenGL in software, a font.
#   version   Qt is the app's own copy of the version in v4/system/qt.py (ubuntu22, ubuntu24, debian12, debian13), or the system's, 6.9 or newer
#   window    window_check.py passes its sections "program", "strip", "start" and "keys": the window is clicked, and what simulated devices get is read back
#   picture   the window's picture is neither empty nor of one color: more than 200 different ones
# busy-*      Another real installer is at work: setup waits, and both finish.
# killed-*    The package manager is killed with NumPy half unpacked: running setup again repairs it, or
#             (Arch) says exactly which leftover is in the way, and works once that is removed.
# arch-old    Package list from two months ago: nothing is changed, and the message asks for a full update.
# password    Each with its own message and no rule written: cancelled in the dialog, wrong password in the
#             dialog, wrong password three times, account without rights, no dialog program, polkit not
#             running, no pkexec. The right password, in the dialog and in the terminal, installs the rule.
# rule        The rule opens exactly the interfaces in setup.LIGHTS. A missing rules.d is made; repeating is safe;
#             removing works; without a running udev it says that a restart is needed. udev's own checker
#             accepts it. Of the devices connected to this computer, real udev opens the light interfaces and
#             no other interface of the same devices, and no opened one has keys: neither usage page 7 nor usage
#             1:6 in its report descriptor. As a control, the same reading finds keys in the keyboard of the HID specification, not in its mouse.
#             The rule that earlier versions added for OpenRGB goes with the next job, and with removing, but not one of others.
# outdated    A rule of an older version: offered again if a connected device is not covered, else not.
#             (The device files are simulated in this case.) "renew" puts this version's in its place, with the password, and once.
# full        Full disk: said so, and an older rule stays whole. full-packages: the same for packages and the driver.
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
CACHE=${V4_CACHE:-$WORK/cache} WHEELS=${V4_WHEELS:-${V4_CACHE:-$WORK/cache}/wheels}
VERBOSE=
DOWNLOAD=
while :; do
    case ${1-} in -v) VERBOSE=1 ;; --download) DOWNLOAD=1 ;; *) break ;; esac
    shift
done
OUTCOMES=v4setup-outcomes:latest DESKTOP=${V4_DESKTOP:-v4setup-desktop:latest}
declare -A IMAGE=([ubuntu22]=ubuntu:22.04 [ubuntu24]=ubuntu:24.04 [debian12]=debian:12 [fedora]=fedora:latest
                  [debian13]=debian:13 [arch]=archlinux:latest [suse]=opensuse/tumbleweed:latest)
SYSTEMS="ubuntu22 ubuntu24 debian12 fedora arch suse"

clean() {
    docker ps -aq --filter "name=v4setup-$$-" | xargs -r docker rm -f >/dev/null 2>&1
    for image in "${IMAGE[@]}" alpine:latest "$OUTCOMES" "$DESKTOP"; do
        [ -z "${V4_CACHE-}" ] || continue  # kept, like the rest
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
    until ls -d /usr/lib*/python3*/*-packages/numpy >/dev/null 2>&1; do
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
    [ -z "${http_proxy-}" ] && curl -m 15 -so /dev/null $site || blocked=1
done
if [ -n "${blocked-}" ]; then
    echo "NOTE network the packages come from a plain HTTP mirror of the distribution"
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

cat > "$WORK/t/keys.py" <<'KEYS'
"""Does this HID report descriptor have keys: usage page 7, or usage 1:6 (a keyboard)? By the HID 1.11 item format."""
import sys
data, at, page, keys = open(sys.argv[1], "rb").read(), 0, 0, False
while at < len(data):
    head = data[at]
    size = (0, 1, 2, 4)[head & 3]
    value = int.from_bytes(data[at + 1:at + 1 + size], "little")
    if head & 0xFC == 0x04:
        page = value
        keys |= page == 7
    elif head & 0xFC in (0x08, 0x18, 0x28):  # a usage, or the ends of a range; four bytes include the page
        keys |= (value if size == 4 else page << 16 | value) == 0x10006 or (size == 4 and value >> 16 == 7)
    at += 1 + size if head != 0xFE else 3 + data[at + 1]
print("keys" if keys else "no-keys")
KEYS
cat > "$WORK/t/paint.py" <<'PAINT'
"""Shows a window in the color of Ice Blue and prints the color read back, and where Qt comes from."""
import sys
sys.path.insert(0, "/app")
from v4.system import qt
qt.load()
import PySide6
from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QWidget
app = QApplication([])
window = QWidget()
window.setStyleSheet("background: #006cb3")
window.setGeometry(0, 0, 300, 200)
window.show()


def read():
    picture = window.grab() if app.platformName() == "offscreen" else QGuiApplication.primaryScreen().grabWindow(0)
    color = picture.toImage().pixelColor(150, 100)
    own = PySide6.__file__.startswith(str(qt.DATA))
    print(app.platformName(), PySide6.__version__, "own copy" if own else "system package", color.red(), color.green(), color.blue())
    app.quit()


QTimer.singleShot(1000, read)
app.exec()
PAINT
cat > "$WORK/t/local.py" <<'LOCAL'
"""setup.run(["qt"]) with the real files from /wheels, served inside the container the way PyPI serves them. With "offer": setup.offer("qt").
SLOW=1 sends slowly, CLOSE=n closes the first n connections early, SERVER=none has no server."""
import http.server, os, re, sys, threading, time
sys.path.insert(0, "/app")
from v4.system import qt, setup
asked = []


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = "/wheels/" + os.path.basename(self.path)
        start = int(re.sub(r"\D", "", self.headers.get("Range", "0")))
        asked.append(start)
        size = os.path.getsize(path)
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(size - start))
        self.end_headers()
        with open(path, "rb") as file:
            file.seek(start)
            left = 5_000_000 if len(asked) <= int(os.environ.get("CLOSE", 0)) else size
            while left > 0 and (data := file.read(1 << 18)):
                self.wfile.write(data)
                left -= len(data)
                time.sleep(.05 if "SLOW" in os.environ else 0)

    def log_message(self, *_):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
port = 9 if os.environ.get("SERVER") == "none" else server.server_port
qt.SOURCE = f"http://127.0.0.1:{port}/"
worked, message = setup.offer("qt") if "offer" in sys.argv else setup.run(["qt"])
print(f"\nRESULT {worked}|{message}\nfirst byte asked for: {asked[0] if asked else 'nothing'}, connections: {len(asked)}")
LOCAL
cat > "$WORK/proxy.py" <<'PROXY'
"""The containers get their packages through this. It loads each file once, keeps it, and says how many bytes that were. Files that
are still being loaded are passed on as they grow, as some package managers don't wait long."""
import fcntl, functools, hashlib, http.server, pathlib, re, socket, sys, threading, time, urllib.error, urllib.request
FOLDER = pathlib.Path(sys.argv[1])
open_ = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
lock, running = threading.Lock(), {}
socket.getaddrinfo = functools.lru_cache(None)(socket.getaddrinfo)


class File:
    def __init__(self, address):
        name = re.sub("^http://.*?/(?=tumbleweed/)", "", address)  # zypper takes the same file from several mirrors
        self.address, self.path = address, FOLDER / hashlib.sha256(name.encode()).hexdigest()
        self.part, self.size, self.status, self.ready, self.done = self.path.with_suffix(".part"), None, 200, threading.Event(), False
        if self.path.exists():
            self.size, self.done = self.path.stat().st_size, True
            self.ready.set()
        else:
            threading.Thread(target=self.load, daemon=True).start()

    def load(self):
        have = 0
        one = open(self.path.with_suffix(".lock"), "w")
        try:
            while True:
                try:
                    fcntl.flock(one, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:  # the server of another case is loading it: read along, as nobody waits long without a byte
                    if not self.ready.is_set() and self.part.exists() and self.part.stat().st_size:
                        size = self.path.with_suffix(".size").read_text()
                        self.size = int(size) if size.isdigit() else None
                        self.ready.set()
                    time.sleep(.05)
            if self.path.exists():
                self.size, self.done = self.path.stat().st_size, True
                return
            if self.ready.is_set():
                return  # it failed there, so the reader gets too little and asks again
            self.part.write_bytes(b"")
            for _ in range(4):
                request = urllib.request.Request(self.address, headers={"User-Agent": "Mozilla/5.0", **({"Range": f"bytes={have}-"} if have else {})})
                try:
                    with open_(request, timeout=60) as answer, open(self.part, "ab" if answer.status == 206 else "wb") as file:
                        have = have if answer.status == 206 else 0
                        length = answer.headers.get("Content-Length")
                        self.size = self.size or (have + int(length) if length else None)
                        self.path.with_suffix(".size").write_text(str(self.size))
                        self.ready.set()
                        while data := answer.read(1 << 16):
                            file.write(data)
                            file.flush()
                            have += len(data)
                    if self.size in (None, have):
                        self.part.rename(self.path)
                        self.size, self.done = have, True
                        with lock, open(FOLDER.parent / "fetched", "a") as log:
                            print(have, self.address, file=log)
                        return
                except urllib.error.HTTPError as error:
                    self.status = error.code
                    return
                except OSError:
                    time.sleep(2)
            self.status = 502
        finally:
            if not self.done:
                self.status = self.status if self.status != 200 else 502
                with lock:
                    running.pop(self.address, None)
            self.ready.set()
            one.close()


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if not re.match("http://[a-z0-9.-]+/", self.path):
            return self.send_error(403)
        with lock:
            file = running[self.path] = running.get(self.path) or File(self.path)
        file.ready.wait()
        if file.status != 200 and not file.done:
            return self.send_error(file.status)
        begin = int(found[1]) if (found := re.fullmatch(r"bytes=(\d+)-", self.headers.get("Range", ""))) and file.size and int(found[1]) < file.size else 0
        self.send_response(206 if begin else 200)
        if file.size is not None:
            self.send_header("Content-Length", str(file.size - begin))
        if begin:
            self.send_header("Content-Range", f"bytes {begin}-{file.size - 1}/{file.size}")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        if self.command == "HEAD":
            return
        with next(open(name, "rb") for name in (file.path, file.part, file.path) if name.exists()) as source:  # it is renamed when it is whole
            source.seek(begin)
            while True:
                done = file.done
                if data := source.read(1 << 16):
                    self.wfile.write(data)
                elif done or file.status != 200:
                    return
                else:
                    time.sleep(.05)
    do_HEAD = do_GET

    def log_message(self, *_):
        pass


FOLDER.mkdir(parents=True, exist_ok=True)
server = http.server.ThreadingHTTPServer(("127.0.0.1", 8000), Server)
print("ready", flush=True)
server.serve_forever()
PROXY

# run <case> <image> [docker options]: run the script on stdin in a new container
run() {
    local name=$1 image=$2; shift 2
    cat > "$WORK/t/$name.sh"
    if [ -z "$DOWNLOAD" ]; then
        set -- "$@" --pull never
        [[ " $* " == *" --network none "* ]] || set -- "$@" --network none
    elif [[ " $* " != *" --network none "* ]]; then
        # Both share one network, as a firewall may keep containers away from this computer and from each other.
        # A name server that answers only this computer costs 5 s for each question, and pacman gives up after 10 s without a byte.
        docker run -d --rm --name "v4setup-$$-net-$name" --dns-opt timeout:1 -u "$(id -u):$(id -g)" -v "$WORK/proxy.py:/proxy.py:ro" -v "$CACHE:/cache" "$OUTCOMES" \
            python3 -I /proxy.py /cache/packages >/dev/null || return 1
        until docker logs "v4setup-$$-net-$name" 2>&1 | grep -q ready; do docker inspect "v4setup-$$-net-$name" >/dev/null || return 1; sleep .2; done
        set -- "$@" --network "container:v4setup-$$-net-$name" -e http_proxy=http://127.0.0.1:8000 -e no_proxy=127.0.0.1
    fi
    timeout 1800 docker run --rm --name "v4setup-$$-$name" -v "$APP:/app:ro" -v "$WORK/t:/t:ro" ${V4_SHOTS:+-v "$V4_SHOTS:/shots"} "$@" "$image" \
        sh -c ". /t/lib.sh; . /t/$name.sh"
    set -- $?
    docker rm -f "v4setup-$$-net-$name" >/dev/null 2>&1
    return "$1"
}

qt_case() {
    if [ "$1" = trouble ] || [ "$1" = window ]; then "qt_$1"; return; fi
    if [ "$1" = debian13 ] && [ -z "$DOWNLOAD" ]; then
        run "qt-$1" "$OUTCOMES" --network none <<'SH'
printf 'ID=debian\nVERSION_ID="13"\n' > /etc/os-release
printf '#!/bin/sh\ncase "$*" in *python3-pyside6*) printf "Package: python3-pyside6.qtquick\\nVersion: 6.8.2.1-4\\n" ;; *) exit 100 ;; esac\n' > /usr/bin/apt-cache
asked=$($ROOT --check qt)
that system "asked for: $asked" sh -c '! echo "$1" | grep -qi "pyside\|qml6"' - "$asked"
out=$(python3 -c '
import re, sys; sys.path.insert(0, "/app")
from v4.system import qt, setup
wanted = {"ca-certificates"}
for library in qt.LIBRARIES:
    name, number = re.fullmatch(r"(.+)\.so\.(\d+)", library.lower().replace("_", "-").replace("gthread", "glib").replace("glib-2", "glib2")).groups()
    wanted.add(name + "-" * name[-1].isdigit() + number)
asked = set(setup._check(["qt"]).stdout.split())
print("own copy", qt.refusal() or "possible", "lacking", sorted(wanted - asked), "without need", sorted(asked - wanted))')
says own-copy "^own copy possible lacking \[\] without need \[\]$"
SH
        return
    fi
    run "qt-$1" "${IMAGE[$1]}" -v "$WHEELS:/wheels:ro" <<'SH'
command -v apt-get >/dev/null || command -v zypper >/dev/null || . /t/http.sh
$ROOT numpy >/tmp/log || tail -n5 /tmp/log  # it brings Python, which the images don't have
out=$(python3 -c 'import sys; sys.path.insert(0, "/app"); from v4.system import qt; print(qt.problem())'); says before "PySide6"
case $(. /etc/os-release; echo $ID) in ubuntu|debian) get="python3 /t/local.py" ;; *) get="python3 /t/ask.py qt" ;; esac
out=$($get | grep -v "^first byte"); says install "^True\|Done$"
out=$(QT_QPA_PLATFORM=offscreen python3 /t/paint.py)
case $(. /etc/os-release; echo $ID$VERSION_ID) in
    ubuntu22.04|ubuntu24.04|debian12|debian13) asks="^Install \(85 MB\) .*about 85 MB: a copy"; says paint "^offscreen 6[.0-9]+ own copy 0 108 179$"
        out=$(python3 -c 'import importlib.util as u; print(u.find_spec("PySide6"))'); says python-untouched "^None$" ;;
    *) asks="^Install This .*own package.* 350 MB"; says paint "^offscreen 6[.0-9]+ system package 0 108 179$" ;;
esac
out=$(python3 -c 'import sys; sys.path.insert(0, "/app"); from v4.system import setup; print(*setup.about("qt"))'); says asks "$asks"
out=$(python3 /t/ask.py qt); says repeat "already set up"
SH
}

qt_trouble() {
    local cursor=/usr/lib/x86_64-linux-gnu/libxcb-cursor.so.0
    run qt-trouble "$DESKTOP" --network none --tmpfs /small:size=60m,mode=777 -v "$WHEELS:/wheels:ro" \
        $([ ! -e $cursor ] || echo "-v $(readlink -f $cursor):$cursor:ro") <<'SH'
DATA=/home/u/.local/share/v4-lighting
id u >/dev/null 2>&1 || useradd -m u
none() { that "$1" "nothing half installed" sh -c "! ls -d $DATA/qt-*"; }
rm -f /usr/bin/pkexec /usr/bin/sudo  # so a question for a password would fail
get() { ask env "$@" python3 /t/local.py; }
out=$(user python3 -c 'import sys; sys.path.insert(0, "/app"); from v4.system import setup; print("RESULT %s|%s" % ("qt" in setup.missing(), setup.JOBS["qt"][0] + ": " + setup.JOBS["qt"][1]))')
says asks-first "^False\|Install \(85 MB\): .*about 85 MB"  # not part of --setup, and the button says the size
get SERVER=none;                   says no-network "^False\|Qt could not be downloaded. Check the internet"
get XDG_DATA_HOME=/small;          says no-space "^False\|The disk is too full: Qt needs [0-9]+ MB in /small/v4-lighting, and [0-9]+ MB are free"
out=$(user setarch i686 python3 /t/ask.py qt); says processor "^False\|There is no ready-made Qt for this kind of processor .i686"
none none-yet
part() { stat -c %s $DATA/pyside6*.part 2>/dev/null || echo 0; }
user env SLOW=1 python3 /t/local.py > /tmp/first.log 2>&1 &
for _ in $(seq 600); do [ $(part) -gt 10000000 ] && break; sleep .1; done
get X=1;  says second-window "^False\|Another window of V4 Lighting is downloading Qt"
kill $(pgrep -f local.py); sleep 1; stopped=$(part); none none-after-kill
get CLOSE=2;  says goes-on "^True\|Done.*first byte asked for: [1-9][0-9]*,"; echo "stopped at $stopped bytes"
that exactly "asked for byte $stopped first" sh -c 'echo "$1" | grep -q "first byte asked for: $2,"' - "$out" "$stopped"
out=$(user env QT_QPA_PLATFORM=offscreen python3 /t/paint.py); says paint "own copy 0 108 179$"
out=$(user python3 -c 'import importlib.util as u; print(u.find_spec("PySide6"))'); says python-untouched "^None$"
get X=1; says again "^True\|Everything is already set up.*first byte asked for: nothing"
that tidy "$(echo $(ls $DATA))" [ "$(echo $(ls $DATA))" = "qt-6.12.1 qt.lock" ]
# A PySide6 that Python already has comes first, and then nothing is offered.
user sh -c "mkdir -p /tmp/site && cp -r $DATA/qt-6.12.1/* /tmp/site"
user python3 -c 'import sys; sys.path.insert(0, "/app"); from v4.system import setup; print(setup.uninstall())'
that removed "no folder of the app is left" [ ! -e $DATA -a ! -e /home/u/.cache/v4-lighting ]
get PYTHONPATH=/tmp/site; says present-one "^True\|Everything is already set up.*first byte asked for: nothing"
user mkdir -p $DATA; head -c 84588205 /dev/zero > $DATA/pyside6_essentials-6.12.1-cp310-abi3-manylinux_2_34_x86_64.whl.part; chown u $DATA/*
get X=1;  says damaged "^False\|The download of Qt was damaged and is deleted"
that damaged-gone "the damaged file" [ $(part) = 0 ]; none none-damaged
SH
}

qt_window() {
    run qt-window "$DESKTOP" -v "$WHEELS:/wheels:ro" <<'SH'
Xvfb :5 -screen 0 1200x800x24 >/dev/null 2>&1 & sleep 2; export DISPLAY=:5
offer() { user "$@" DISPLAY=:5 setsid python3 /t/local.py offer < /dev/null > /tmp/offer.log 2>&1 & }
press() {  # wait for a dialog of this kind, and press Return in it
    for _ in $(seq 600); do pgrep -f "zenity --$1" >/dev/null && xdotool search --onlyvisible --name "V4 Lighting" >/dev/null 2>&1 && break; sleep .1; done
    sleep 1; [ ! -d /shots ] || import -window root /shots/$1$2.png; pgrep -f "zenity --$1" >/dev/null && xdotool key Return
}
offer SERVER=none
press question 1; that asked "in a dialog" [ $? = 0 ]
press error; that failure "shown in a dialog" [ $? = 0 ]; wait $!
out=$(cat /tmp/offer.log); says failure-text "^False\|Qt could not be downloaded"
offer X=1; press question 2; sleep 8; [ ! -d /shots ] || import -window root /shots/progress.png; wait $!
out=$(grep -v "^first byte" /tmp/offer.log); says installed "^True\|Done$"
out=$(user DISPLAY=:5 python3 /t/paint.py 2>&1 | tail -n1); says on-screen "^xcb 6[.0-9]+ own copy 0 108 179$"
SH
}

real_case() {
    run "real-$1" "${IMAGE[$1]}" -v "$WHEELS:/wheels:ro" <<'SH'
command -v apt-get >/dev/null || command -v zypper >/dev/null || . /t/http.sh
$ROOT compiler numpy qt >/tmp/log || tail -n5 /tmp/log  # for a system with the app's own copy, "qt" brings the libraries that it takes
id u >/dev/null 2>&1 || useradd -m u
if command -v apt-get; then apt-get install -yq --no-install-recommends xvfb xdotool libglib2.0-bin fonts-dejavu-core dbus libgl1-mesa-dri
elif command -v dnf; then dnf -y --setopt=install_weak_deps=False install xorg-x11-server-Xvfb xdotool glib2 dejavu-sans-fonts dbus-daemon mesa-dri-drivers util-linux
elif command -v pacman; then pacman -S --noconfirm --needed xorg-server-xvfb xdotool glib2 ttf-dejavu dbus mesa
else zypper --non-interactive install --no-recommends xorg-x11-server-Xvfb xdotool glib2-tools dejavu-fonts dbus-1 dbus-1-daemon Mesa-dri util-linux; fi >/tmp/log 2>&1 || tail -n5 /tmp/log
case $(. /etc/os-release; echo $ID) in ubuntu|debian) ask python3 /t/local.py; want="own copy" ;; *) want="system package" ;; esac
out=$(user env QT_QPA_PLATFORM=offscreen python3 /t/paint.py)
version=$(python3 -c 'import sys; sys.path.insert(0, "/app"); from v4.system import qt; print(qt.VERSION.replace(".", "[.]"))'); [ "$want" = "own copy" ] || version="(6[.](9|[1-9][0-9])|[7-9])[.0-9]*"
says version "^offscreen $version $want 0 108 179$"
mkdir -p /tmp/shots; chown u /tmp/shots; cd /tmp
cp -r /app /tmp/app; rm -rf /tmp/app/.ruff_cache; chown -R u /tmp/app  # what tools of a programmer left there is not readable for u
out=$(user env V4_SHOTS=/tmp/shots timeout 1500 python3 /tmp/app/tests/window_check.py program strip start keys; echo "exit code $?"); echo "$out" >/tmp/window; tail -n 60 /tmp/window
that window "$(grep -c '^ *PASS' /tmp/window) passed, failed: $(grep '^ *FAIL' /tmp/window | cut -c1-200 | tr '\n' ' ')$(tail -n1 /tmp/window)" sh -c '! grep -q "^ *FAIL" /tmp/window && tail -n1 /tmp/window | grep -qx "exit code 0"'
out=$(user env QT_QPA_PLATFORM=offscreen python3 -c '
import sys, pathlib; sys.path.insert(0, "/app")
from v4.system import qt; qt.load()
from PySide6.QtGui import QImage
found = {}
for path in pathlib.Path("/tmp/shots").glob("*.png"):
    image = QImage(str(path)); found[path.name] = len({image.pixel(x, y) for x in range(0, image.width(), 3) for y in range(0, image.height(), 3)})
print("colors in", len(found), "pictures: the fewest", min(found.values(), default=0), "ok" if found and min(found.values()) > 200 else "too few")'); says picture " ok$"
[ ! -d /shots ] || cp /tmp/shots/*.png /shots/
SH
}

install_case() {
    run "install-$1" "${IMAGE[$1]}" <<'SH'
that before "no compiler, no parec, no package list" sh -c '
    ! command -v gcc && ! command -v parec && ! ls /var/lib/apt/lists/*Packages* /var/lib/pacman/sync/*.db /var/cache/libdnf5/*/repodata /var/cache/zypp/solv/*oss*' 2>/dev/null
command -v apt-get >/dev/null || command -v zypper >/dev/null || . /t/http.sh
$ROOT compiler sound numpy > /tmp/log; echo "exit code $?"; tail -n5 /tmp/log
out=$(python3 -c '
import ctypes, sys; sys.path.insert(0, "/app")
from v4.system import setup
path = setup.build_driver(); ctypes.CDLL(str(path)).v4_open; print("built", path.name, "missing", [j for j in setup.missing() if j != "access"])')
says driver "built v4hid-.* missing \[\]$"
out=$(gcc --version | head -1; parec --version | head -1)
says sound "pacat [0-9]+"
out=$(python3 -c 'import numpy; print(numpy.__version__, numpy.arange(10).sum())')
says python "^[0-9.]+ 45$"
packages > /tmp/before
$ROOT compiler sound numpy > /tmp/log; code=$?; packages > /tmp/after
that repeat "exit code $code, $(wc -l < /tmp/after) lines of packages unchanged" [ "$code $(cat /tmp/after)" = "0 $(cat /tmp/before)" ]
[ -x /usr/bin/pkexec ] || install -m 755 /bin/true /usr/bin/pkexec  # only looked for: root needs no password
$ROOT link >/tmp/log; code=$?; tail -n5 /tmp/log; helper=$(sed -n 's/^LINK=\([^ ]*\).*/\1/p' /app/v4/system/setup-root.sh)
out="exit code $code, $(stat -c '%u %a' $helper) $(cut -d' ' -f1 $helper.source) $(echo nonsense | $helper 2>&1; echo $?)"
$ROOT remove-link >/dev/null; out="$out, left: $(ls $helper* /usr/share/polkit-1/actions/v4lighting.link* 2>/dev/null)"
says link "^exit code 0, 0 755 $(sha256sum < /app/v4/native/light_link.c | cut -d' ' -f1) .* 2, left: *$"
$ROOT keys >/tmp/log; code=$?; tail -n5 /tmp/log; helper=$(sed -n 's/^KEY_LIGHT=\([^ ]*\).*/\1/p' /app/v4/system/setup-root.sh)
sources=$(python3 -c 'import sys; sys.path.insert(0, "/app"); from v4.system import setup; print(*(f"/app/v4/{name}" for name in setup.KEY_SOURCES))')
out="exit code $code, $(stat -c '%u %a' $helper) $(cut -d' ' -f1 $helper.source) $($helper nonsense 2>&1; echo $?)"
$ROOT remove-keys >/dev/null; out="$out, left: $(ls -d $helper* /usr/share/polkit-1/actions/v4lighting.keys* 2>/dev/null)"
says keys "^exit code 0, 0 755 $(cat $sources | sha256sum | cut -d' ' -f1) .* 2, left: *$"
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
names=$($ROOT --check compiler sound numpy tk qt)
printf 'ID=nobodyknows\nVERSION_ID=1\n' > /etc/os-release.new; mv -f /etc/os-release.new /etc/os-release
that tools "without its name: $names" [ "$names" = "$($ROOT --check compiler sound numpy tk qt)" ]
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
tail -n3 /tmp/log; tail -n3 /tmp/other.log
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
$ROOT numpy > /tmp/log 2>&1; code=$?; tail -n5 /tmp/log
if [ -e /var/lib/pacman/local ] && [ $code != 0 ]; then  # killed before its entry in pacman's list was written
    repair=$(python3 -c 'import sys; sys.path.insert(0, "/app"); from v4.system import setup; print(setup._explain(setup.PROBLEMS, open("/tmp/log").read()))')
    echo "NOTE told $repair"; sh -c "$(echo "${repair#*:  }" | sed "s/sudo //g; s/pacman -S/& --noconfirm/")" > /tmp/log 2>&1  # what the message says
    $ROOT numpy > /tmp/log 2>&1; code=$?; tail -n5 /tmp/log
fi
that again "exit code $code, NumPy adds up" numpy_works
that again-code "$code" [ $code = 0 ]
SH
}

arch_old_case() {
    local output name address file
    mkdir -p "$CACHE/packages"
    for name in core extra; do  # the archive only has HTTPS, see http.sh, so this computer puts them where the server looks
        address=http://archive.archlinux.org/repos/2026/10/20/$name/os/x86_64/$name.db file=$CACHE/packages/$(printf %s "$address" | sha256sum | cut -d' ' -f1)
        [ -e "$file" ] || { curl -sfLm 300 -o "$file.new" "$address" && mv "$file.new" "$file" && echo "$(stat -c %s "$file") $address" >> "$CACHE/fetched"; }
    done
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
    run password "$OUTCOMES" --network none <<'SH'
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
    run rule "$OUTCOMES" --network none <<'SH'
rm -r /etc/udev/rules.d
out=$(python3 /t/ask.py access); says no-udevd "^False\|The rule is installed. Restart the computer to finish"
that folder "made again, mode $(stat -c %a /etc/udev/rules.d) and $(stat -c %a:%U $RULE)" [ "$(stat -c %a /etc/udev/rules.d)$(stat -c %a:%U $RULE)" = 755644:root ]
out=$(python3 -c '
import re, sys; sys.path.insert(0, "/app")
from v4.system import setup
text = open(sys.argv[1]).read()
rule = set(re.findall(r"idVendor}==\"(\w+)\", ATTRS{idProduct}==\"(\w+)\", ENV{V4_LIGHTS_0(\w)}=\"1\"", text))
steps = set(re.findall(r"ENV{V4_LIGHTS_0(\w)}==\"1\", ATTRS{bInterfaceNumber}==\"0\1\", TAG", text))
print(len(rule), "interfaces", "same" if rule == set(setup.LIGHTS) and steps == {i for *_, i in rule} else "DIFFERENT")' $RULE)
says same-as-app "^[1-9][0-9]* interfaces same$"
/usr/lib/systemd/systemd-udevd --daemon
cp $RULE /tmp/first
$ROOT access; code=$?
that repeat "exit code $code, same rule, nothing left over" [ "$code $(ls /etc/udev/rules.d | wc -l) $(cat $RULE)" = "0 1 $(cat /tmp/first)" ]

# The keyboard and the mouse of the HID specification (1.11, appendix B.1 and B.2)
printf '\005\001\011\006\241\001\005\007\031\340\051\347\025\000\045\001\165\001\225\010\201\002\225\001\165\010\201\001\225\005\165\001\005\010\031\001\051\005\221\002\225\001\165\003\221\001\225\006\165\010\025\000\045\145\005\007\031\000\051\145\201\000\300' > /tmp/keyboard
printf '\005\001\011\002\241\001\011\001\241\000\005\011\031\001\051\003\025\000\045\001\225\003\165\001\201\002\225\001\165\005\201\001\005\001\011\060\011\061\025\201\045\177\165\010\225\002\201\006\300\300' > /tmp/pointer
found="$(python3 /t/keys.py /tmp/keyboard) $(python3 /t/keys.py /tmp/pointer)"
that control "$found" [ "$found" = "keys no-keys" ]
# The devices of this computer, as the container sees them in /sys. Nothing is sent to them or opened.
out=$(for entry in /sys/class/hidraw/hidraw*; do
    id=$(sed -n 's/^HID_ID=.*:0000\(....\):0000\(....\)$/\1:\2/p' $entry/device/uevent | tr A-F a-f)
    grep -qi "idVendor}==\"${id%:*}\", ATTRS{idProduct}==\"${id#*:}\"" $RULE || continue
    part=$(sed -n 's/^HID_PHYS=.*input//p' $entry/device/uevent)
    udevadm test $entry 2>&1 | grep -q ':uaccess:' && state=open || state=closed
    echo "$id/$part $state $(python3 /t/keys.py $entry/device/report_descriptor)"
done | sort); echo "$out"
if [ -n "$out" ]; then
    wanted=$(python3 -c 'import sys; sys.path.insert(0, "/app"); from v4.system import setup; print(*sorted(f"{v}:{p}/{i} open no-keys" for v, p, i in setup.LIGHTS), sep="\n")')
    opened=$(echo "$out" | grep open)
    models=$(echo "$out" | cut -d/ -f1 | sort -u)
    that connected "$(echo $opened)" [ "$opened" = "$(echo "$wanted" | grep -F "$models")" ]
else
    echo "NOTE connected no supported device is connected, so the rule was not tried on one"
fi

OTHER=/etc/udev/rules.d/70-v4-openrgb.rules
echo "# rules of OpenRGB itself" > $OTHER; $ROOT access remove-openrgb >/dev/null; $ROOT remove-access
that openrgb-others "a rule of others stays, also without ours" [ -e $OTHER -a ! -e $RULE ]
echo "# Installed by V4 Lighting for OpenRGB, a program that lights devices of many brands." > $OTHER
out=$(python3 /t/ask.py access); says openrgb-former "^True\|Done"
that openrgb-gone "the next job takes it away" [ ! -e $OTHER -a -e $RULE ]
echo "# Installed by V4 Lighting for OpenRGB, a program that lights devices of many brands." > $OTHER
$ROOT remove-access; $ROOT remove-access; code=$?
that remove "twice, exit code $code" [ $code = 0 -a ! -e $RULE -a ! -e $OTHER ]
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
    run outdated "$OUTCOMES" --network none <<'SH'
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
sed -i 1a#old $RULE
ask TYPED=right python3 /t/ask.py renew; says renew "^True\|Done$"
that renewed-rule "is this version's" sh -c "$ROOT --rule access | cmp - $RULE"
ask TYPED= python3 /t/ask.py renew; says renew-once "^True\|Everything is already set up$"
SH
}

full_case() {
    run full "$OUTCOMES" --tmpfs /etc/udev/rules.d:size=8k <<'SH'
echo "# older rule" > $RULE; cat /dev/zero > /etc/udev/rules.d/filler
out=$($ROOT access 2>&1; echo "exit code $?"); says rule "No space left.*exit code [12]$"
that old-rule "still whole, nothing left over" [ "$(cat $RULE; ls /etc/udev/rules.d | wc -l)" = "# older rule
2" ]
SH
}

full_packages_case() {
    run full-packages "$OUTCOMES" --tmpfs /var/cache/apt/archives:size=1m --tmpfs /small:size=8k <<'SH'
out=$(python3 /t/ask.py sound); says packages "^False\|The disk is full"
apt-get install -yq gcc libc6-dev -o Dir::Cache::archives=/tmp/ >/dev/null
cat /dev/zero > /small/filler
out=$(XDG_CACHE_HOME=/small python3 /t/ask.py compiler); says driver "^False\|The light driver.*No space left"
SH
}

readonly_case() {
    run readonly "$OUTCOMES" --read-only --tmpfs /tmp <<'SH'
out=$(python3 /t/ask.py access); says rule "^False\|The system files are read-only"
out=$(python3 /t/ask.py sound); says packages "^False\|The system files are read-only"
SH
}

lock_case() {
    run lock "$OUTCOMES" <<'SH'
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
out=$(python3 /t/ask.py compiler); says forever "^False\|Another program is installing software. Try again when it is finished.$"
that forever-waited "$(($(date +%s) - start)) s" [ $(($(date +%s) - start)) -ge 119 ]
SH
}

repository_case() {
    run repository "$OUTCOMES" <<'SH'
echo "deb http://deb.debian.org/debian no-such-release main" > /etc/apt/sources.list.d/broken.list
apt-get update >/dev/null; code=$?; that broken "apt-get update ends with exit code $code" [ $code != 0 ]
rm -rf /var/lib/apt/lists/*
out=$(python3 /t/ask.py sound); says installs "^True\|Done$"
SH
}

unknown_case() {
    run unknown alpine:latest --network none <<'SH'
out=$($ROOT --check numpy sound 2>&1; echo "exit code $?"); says packages "Debian packages: python3-numpy pulseaudio-utils exit code 3$"
out=$($ROOT --check access 2>&1; echo "exit code $?"); says access "no udev.* exit code 4$"
printf '#!/bin/sh\n' > /usr/bin/apt-get; chmod 755 /usr/bin/apt-get  # as in ALT Linux, where its packages are RPM
out=$($ROOT --check numpy 2>&1; echo "exit code $?"); says other-apt "Debian packages: python3-numpy exit code 3$"
SH
    run unknown-message "$OUTCOMES" --network none <<'SH'
rm /usr/bin/apt-get; ask setsid python3 /t/ask.py numpy sound; says message "^False\|This Linux distribution is not known to V4 Lighting. .*python3-numpy pulseaudio-utils$"
SH
}

images_case() {
    run images "$OUTCOMES" --network none <<'SH'
program() { printf '#!/bin/sh\necho "must not run" >&2; exit 1\n' > /usr/bin/$1; chmod +x /usr/bin/$1; }
touch /etc/NIXOS
ask setsid python3 /t/ask.py compiler; says nixos "^False\|NixOS only changes through configuration.nix.*equivalent of these Debian packages: gcc"
ask setsid python3 /t/ask.py access;   says nixos-rule "^False\|NixOS .*services.udev.packages"
rm /etc/NIXOS; touch /run/ostree-booted; program rpm-ostree
ask setsid python3 /t/ask.py compiler; says silverblue "^False\|.*rpm-ostree install gcc glibc-devel"
rm /usr/bin/rpm-ostree
ask setsid python3 /t/ask.py sound;    says other-ostree "^False\|.*in its image: pulseaudio-utils"
rm /run/ostree-booted; program transactional-update
ask setsid python3 /t/ask.py numpy;    says microos "^False\|.*transactional-update pkg install python3-numpy"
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
half-unpacked|*sudo rm -r /var/lib/pacman/local/python-numpy-2.5.5-1 && sudo pacman -S --overwrite 'usr/?' python-numpy|error: could not open file /var/lib/pacman/local/python-numpy-2.5.5-1/desc: No such file or directory
old-list|The package list of this system is out of date*|error: failed to prepare transaction (invalid or corrupted package)
TEXT
}

python_case() {
    run python "$OUTCOMES" --network none <<'SH'
cp "$(readlink -f /usr/bin/python3)" /opt/python3
ask setsid /opt/python3 /t/ask.py numpy; says other-python "^False\|The app was started with /opt/python3.*/usr/bin/python3 /app/v4lighting.py$"
SH
}

hostile_case() {
    run hostile "$OUTCOMES" <<'SH'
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

# It waits for the lock while its own file is replaced. Without a network the installation then fails, which is fine here.
for shell in dash bash; do
    cp /app/v4/system/setup-root.sh /tmp/mine.sh
    python3 -c "import fcntl, time; f = open('/var/lib/dpkg/lock-frontend', 'w'); fcntl.lockf(f, fcntl.LOCK_EX); time.sleep(6)" & sleep 1
    $shell /tmp/mine.sh sound > /tmp/log 2>&1 & sleep 2
    yes 'touch /pwned' | head -c 60000 > /tmp/mine.sh; wait $!; code=$?
    that "replaced-$shell" "exit code $code, $(tail -n1 /tmp/log)" [ ! -e /pwned -a $code -le 1 -a "$(head -c 5 /tmp/mine.sh)" = touch ]
done
SH
}

CASES=()
for name in $SYSTEMS; do CASES+=("install-$name"); done
for name in $SYSTEMS debian13 trouble window; do CASES+=("qt-$name"); done
for name in $SYSTEMS debian13; do CASES+=("real-$name"); done
CASES+=(lock busy-fedora busy-arch busy-suse busy-debian12 killed-fedora killed-arch killed-suse killed-debian12 arch-old
        password rule outdated full full-packages readonly repository unknown images messages python hostile)
for name in $SYSTEMS; do CASES+=("offline-$name"); done
[ $# = 0 ] || CASES=("$@")

network() {  # does this case need one?
    case $1 in
        install-*|real-*|busy-*|killed-*|arch-old|lock|repository|full-packages) ;;
        qt-trouble) [ ! -d "$WHEELS" ] ;;
        qt-debian13) false ;;
        qt-*) ;;
        *) false ;;
    esac
}

one() {
    local start=$SECONDS image
    if [ -z "$DOWNLOAD" ]; then
        case $1 in offline-*) image=${IMAGE[${1#*-}]} ;; qt-debian13) image=$OUTCOMES ;; qt-*) image=$DESKTOP ;; messages) image= ;; *) image=$OUTCOMES ;; esac
        if network "$1" || { [ -n "$image" ] && ! grep -qxF "$image" "$WORK/before"; }; then
            echo "NOT RUN  $1, it needs --download"
            echo "$1" >> "$WORK/not-run"
            return
        fi
    fi
    case $1 in
        install-*|real-*|offline-*|busy-*|killed-*|qt-*) "${1%%-*}_case" "${1#*-}" ;;
        *) "${1//-/_}_case" ;;
    esac > "$WORK/$1.log" 2>&1
    grep -qa '^PASS\|^FAIL' "$WORK/$1.log" || echo "FAIL case nothing was checked" >> "$WORK/$1.log"
    {
        flock 9
        [ -z "$VERBOSE" ] || sed 's/^/    | /' "$WORK/$1.log"
        grep -a '^PASS\|^FAIL\|^NOTE' "$WORK/$1.log" | while read -r verdict what detail; do
            printf '%s  %-15s %-16s %s\n' "$verdict" "$1" "$what" "$detail"
        done
        ! grep -qa '^FAIL' "$WORK/$1.log" || [ -n "$VERBOSE" ] || tail -n25 "$WORK/$1.log" | sed 's/^/    | /'
        echo "      $1 took $((SECONDS - start)) s"
    } 9> "$WORK/print"
    ! grep -qa '^FAIL' "$WORK/$1.log"
}

# A Debian with everything a desktop has for asking a password. The other images are used as they come.
if [ -n "$DOWNLOAD" ] && ! grep -qxF "$OUTCOMES" "$WORK/before"; then
    docker build -q -t "$OUTCOMES" - > "$WORK/build" 2>&1 <<'DOCKER' || { cat "$WORK/build"; echo "FAIL  the test image could not be built"; exit 1; }
FROM debian:12
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends \
        udev python3 python3-gi sudo pkexec polkitd dbus procps && rm -rf /var/lib/apt/lists/* \
 && useradd -m u && usermod -aG sudo u && useradd -m v && echo 'u:right' | chpasswd && echo 'v:right' | chpasswd && install -d /run/dbus
DOCKER
fi

if [ -n "$DOWNLOAD" ]; then
    mkdir -p "$CACHE"; touch "$CACHE/fetched"; before=$(awk '{s += $1} END {printf "%d", s}' "$CACHE/fetched")
    if [[ " ${CASES[*]} " =~ " qt-"|" real-" ]] && [ ! -d "$WHEELS" ]; then
        mkdir -p "$CACHE/wheels.new"  # with the app's own code, which checks the hashes and goes on where an earlier try stopped
        python3 -B -c '
import pathlib, sys; sys.path.insert(0, sys.argv[1])
from v4.system import qt
for address, digest, size in qt.PACKAGES["x86_64"][1]:
    path = pathlib.Path(sys.argv[2], pathlib.Path(address).name); there = path.stat().st_size if path.exists() else 0
    qt.fetch("Qt", qt.SOURCE + address, digest, size, path, lambda have: None)
    print(size - there, qt.SOURCE + address)' "$APP" "$CACHE/wheels.new" >> "$CACHE/fetched" && mv "$CACHE/wheels.new" "$WHEELS" || { echo "FAIL  Qt could not be downloaded"; exit 1; }
    fi
fi

if [ -n "$DOWNLOAD" ] && [[ " ${CASES[*]} " =~ " qt-trouble "|" qt-window " ]] && ! grep -qxF "$DESKTOP" "$WORK/before"; then
    # Like the desktop of the owner, but with nothing of Qt except the libraries it takes from the system.
    docker build -t "$DESKTOP" - > "$WORK/build" 2>&1 <<'DOCKER' || { cat "$WORK/build"; echo "FAIL  the desktop image could not be built"; exit 1; }
FROM ubuntu:22.04
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends python3 procps zenity xvfb xdotool \
        imagemagick fonts-dejavu-core ca-certificates libegl1 libgl1 libx11-xcb1 libdbus-1-3 libfontconfig1 libfreetype6 libglib2.0-0 \
        libwayland-client0 libwayland-cursor0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 \
        libxcb-render-util0 libxcb-shape0 libxcb-shm0 libxcb-sync1 libxcb-xfixes0 libxcb-xkb1 libxkbcommon0 libxkbcommon-x11-0 libgssapi-krb5-2 \
 && rm -rf /var/lib/apt/lists/* && useradd -m u
DOCKER
    sed -nE 's/,//g; s/.*Fetched ([0-9.]+) ([kM])B .*/\1 \2/p' "$WORK/build" | awk '{print int($1 * ($2 == "M" ? 1e6 : 1e3)), "packages of the desktop image"}' >> "$CACHE/fetched"
fi
failed=0 active=0
for name in "${CASES[@]}"; do
    if [ $active = 3 ]; then wait -n || failed=$((failed + 1)); active=$((active - 1)); fi
    one "$name" &
    active=$((active + 1))
done
while [ $active -gt 0 ]; do wait -n || failed=$((failed + 1)); active=$((active - 1)); done
skipped=$(cat "$WORK/not-run" 2>/dev/null | wc -l)
echo "$((${#CASES[@]} - skipped)) cases run, $failed failed, $skipped not run, $((SECONDS / 60)) min"
[ -z "$DOWNLOAD" ] || awk -v before="$before" '{s += $1} END {printf "%d MB loaded in this run, %d MB with the earlier ones, without images\n", (s - before) / 1e6, s / 1e6}' "$CACHE/fetched"
[ $failed = 0 ]
