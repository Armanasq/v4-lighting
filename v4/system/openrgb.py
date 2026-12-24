"""OpenRGB, a program that lights devices of most other brands: finds it, gets it, and runs its server for this app.

Nothing here happens by itself: the download needs a click on a button that names its size, and the server is
started only after the user switched it on (devices/backends/openrgb.py). Only a server that this app started is
ever stopped. A server that is running already is simply used, and this file has no part in it.
"""
import atexit
import ctypes.util
import glob
import json
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path

from ..core import ipc
from .fetch import FetchError, fetch

# What the window shows next to the switch, before anyone turns it on.
RISK = ("OpenRGB controls lights with commands that its authors worked out themselves. They write that in the past some "
        "hardware was damaged by it, and that they can't rule it out for the future. Devices that V4 Lighting "
        "drives itself are left out.")
# Next to a second switch, "Also search the memory and the motherboard". Off, OpenRGB can't open them: native/no_smbus.c.
MEMORY = ("Lights on memory modules and some motherboards hang on the same wires as chips that the computer needs to start "
          "(SMBus). OpenRGB searches there by trying addresses, and a wrong one can harm hardware. Allow this only if your "
          "memory or motherboard has lights.")

# The official program of openrgb.org for Linux: (oldest glibc, version, address, SHA-256, bytes). To update, take a new
# one from codeberg.org/OpenRGB/OpenRGB/releases and run tests/openrgb_check.py with it.
SOURCE = "https://codeberg.org/OpenRGB/OpenRGB/releases/download/"
COPIES = (
    ((2, 39), "1.0", "release_1.0/OpenRGB_1.0_x86_64_81bbe18.AppImage",
     "a77d9fea9ab1e59e5ec2b5cec4ab22d50f0433594c4e83eb13de4e5c3cfadebf", 37442752),
    ((2, 35), "1.0rc2", "release_candidate_1.0rc2/OpenRGB_1.0rc2_x86_64_0fca93e.AppImage",
     "7b6164327ce975f31d60c38e5e317518af7eda0d946e08a3964df22e77722ed0", 32957632),
)
UNPACKED = 110_000_000  # bytes, a little more than the real size
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "v4-lighting"
FOLDER = DATA / "openrgb"  # it gets this name only when it is complete
FLATPAK = "org.openrgb.OpenRGB"
RULES = [Path(folder, name) for folder in ("/etc/udev/rules.d", "/usr/lib/udev/rules.d", "/lib/udev/rules.d")
         for name in ("70-v4-openrgb.rules", "60-openrgb.rules")]
PORT, PROC = 6742, Path("/proc")
# OpenRGB's names for the devices that this app drives itself (docs/HARDWARE.md). The third is 1038:113a, in versions after 1.0. The last
# is, since 1.0, for whatever has the HID LampArray standard and no other detector that is on: so also for the BlackWidow V4 without its own.
OURS = "Razer Blackwidow V4", "Razer Goliathus Extended", "MSI GE68HX Keyboard", "HID LampArray Device"
NOTE = ipc.RUNTIME / "openrgb.json"  # which process this app started
AGAIN = 60  # seconds until a server that ended by itself is started again
_failed = 0.
_starting = threading.Lock()  # so that nobody asks in_the_way() while it starts


# Finding and getting it

def copy():
    """The ready-made OpenRGB that works on this computer, or None."""
    kind, version = platform.libc_ver()
    if platform.machine() != "x86_64" or kind != "glibc":
        return None
    return next((copy for copy in COPIES if tuple(map(int, version.split(".")[:2])) >= copy[0]), None)


def megabytes():
    found = copy()
    return round(found[4] / 1e6) if found else 0


def _fits(path):
    """Whether this AppImage is a 64 bit program that may be run. no_smbus.c can't watch a 32 bit one."""
    try:
        with open(path, "rb") as file:
            return os.access(path, os.X_OK) and file.read(5) == b"\x7fELF\2"
    except OSError:
        return False


def program():
    """(how it was installed, the command that starts it), or None. An own installation of the user comes first."""
    installed = shutil.which("openrgb") or shutil.which("OpenRGB")
    if installed:
        return "installed", [installed]
    home = Path.home()
    images = [path for folder in ("Applications", ".local/bin", "Downloads", "Desktop", "")
              for path in sorted((home / folder).glob("OpenRGB*.AppImage"), reverse=True) if _fits(path)]
    if images:
        return "AppImage", [str(images[0])]
    if shutil.which("flatpak") and any((folder / "app" / FLATPAK).exists() for folder in
                                       (Path("/var/lib/flatpak"), home / ".local/share/flatpak")):
        return "Flatpak", ["flatpak", "run", FLATPAK]
    if (FOLDER / "AppRun").exists():
        return "own copy", [str(FOLDER / "AppRun")]
    return None


def download(report=lambda percent: None):
    """Get the app's own copy. report(percent) may raise FetchError to stop; the next call goes on from there."""
    try:
        with ipc.held("OpenRGB-download", 0):  # two at once would write into the same file
            _download(report)
    except TimeoutError:
        raise FetchError("Another window of V4 Lighting is downloading OpenRGB already. Try again when it is finished.") from None


def _download(report):
    found = copy()
    if not found:
        raise FetchError("There is no ready-made OpenRGB for this system. Install it as openrgb.org describes; "
                         "V4 Lighting then finds it.")
    _, version, address, digest, size = found
    part, new = DATA / f"openrgb-{version}.part", DATA / "openrgb.new"
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(DATA).free
        if free < size + UNPACKED:
            raise FetchError(f"The disk is too full: OpenRGB needs {(size + UNPACKED) // 10**6} MB in {DATA}, and {free // 10**6} MB are free.")
        fetch("OpenRGB", SOURCE + address, digest, size, part, lambda have: report(have * 95 // size))
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir()
        part.chmod(0o700)
        # Unpacked once, because running it packed needs FUSE 2, which newer systems lack.
        result = subprocess.run([str(part), "--appimage-extract"], cwd=new, capture_output=True, text=True, errors="replace")
        if result.returncode or not (new / "squashfs-root/AppRun").exists():
            raise FetchError(f"OpenRGB could not be unpacked: {(result.stderr.strip().splitlines() or ['no details given'])[-1]}")
        shutil.rmtree(FOLDER, ignore_errors=True)
        (new / "squashfs-root").rename(FOLDER)
        report(100)
    except OSError as error:
        raise FetchError(f"OpenRGB can't be saved in {DATA}: {error.strerror or error}") from error
    shutil.rmtree(new, ignore_errors=True)
    for old in DATA.glob("openrgb-*.part"):
        old.unlink(missing_ok=True)


def remove():
    """Stop our server and delete the app's own copy, its settings and anything left of a download."""
    stop()
    for path in (FOLDER, DATA / "openrgb.new", DATA / "openrgb-settings"):
        shutil.rmtree(path, ignore_errors=True)
    for path in DATA.glob("openrgb-*.part"):
        path.unlink(missing_ok=True)


def allowed():
    """Whether some rule lets programs of this user open the lights of other brands."""
    return any(path.exists() for path in RULES)


def reaches_memory():
    """Whether it could search the SMBus here. Linux decides that by who may open these files."""
    return any(os.access(path, os.R_OK | os.W_OK) for path in glob.glob("/dev/i2c-*"))


# Its server

def _settings(how, others):
    """A folder with the user's own OpenRGB settings, but with our devices switched off. The user's file stays as it is.
    `others` are names, and USB numbers that must not be in the user's own lists of QMK keyboards there."""
    off = dict.fromkeys((*OURS, *(name for name in others if not re.fullmatch(r"\w{4}:\w{4}", name))), False)
    if how == "Flatpak":  # the only folder that is the same inside
        base = Path.home() / ".var/app" / FLATPAK / "config"
        theirs, folder = base / "OpenRGB/OpenRGB.json", base / "v4-lighting"
    else:
        theirs = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "OpenRGB/OpenRGB.json"
        folder = DATA / "openrgb-settings"
    try:
        settings = json.loads(theirs.read_text(encoding="utf-8"))
        detectors = settings.setdefault("Detectors", {}).setdefault("detectors", {})
        detectors.update(off)
        for kind in "QMKVialRGBDevices", "QMKOpenRGBDevices":
            mine = settings.get(kind, {}).get("devices", [])
            mine[:] = [one for one in mine if ":".join(f"{int(one[key], 16):04x}" for key in ("usb_vid", "usb_pid")) not in others]
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        settings = {"Detectors": {"detectors": off}}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "OpenRGB.json").write_text(json.dumps(settings), encoding="utf-8")
    return folder


def _born(pid):
    """When a process started, in clock ticks since the computer did, or None if it ended. Tells it from a later one
    with the same number."""
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()
        return None if fields[0] == "Z" else int(fields[19])
    except (OSError, IndexError, ValueError):
        return None


def _note():
    """What start() wrote about the server that this app started, also in an earlier run, or {} if that is gone."""
    try:
        note = json.loads(NOTE.read_text())
        return note if _born(note["pid"]) == note["born"] else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def ours():
    """The process number of the server that this app started, also by an earlier run of it, or None."""
    return _note().get("pid")


def left_out():
    """The names besides OURS that this server was told to leave alone, or None if there is none of ours."""
    return _note().get("others", []) if ours() else None


def _of_others():
    """Whether an OpenRGB runs that this app did not start. Ours has a session of its own, see stop()."""
    pid = ours()
    for folder in PROC.glob("[0-9]*"):
        try:
            state, *_, session = (folder / "stat").read_text(errors="replace").rpartition(")")[2].split()[:4]
            if (folder / "comm").read_text(errors="replace").lower().startswith("openrgb") and state != "Z" and int(session) != pid:
                return True
        except (OSError, ValueError):
            pass  # it ended just now
    return False


def in_the_way(names):
    """Why the app's own driver can't have a device that OpenRGB knows by these names, or "" if no OpenRGB lights it.

    ponytail: any OpenRGB of the user counts, also one in which the user switched the device off. If someone needs that, ask it for its list."""
    with _starting:
        out = left_out()
        if out is not None and not set(names) <= set(out):
            return "the OpenRGB that V4 Lighting started has it, and starts again without it in a moment"
        if names and _of_others():
            return "an OpenRGB is running that V4 Lighting did not start, and two programs must not light one device. Close that OpenRGB first"
    return ""


def start(memory, guard, others=()):
    """Start the server, for this computer only. Returns what is wrong, or "" while it is starting.

    Unless `memory` is true, it can't open the memory bus: guard() gives the library that sees to that.
    `others` are more names like OURS, see devices/untried.py."""
    with _starting:
        return _start(memory, guard, others)


def _start(memory, guard, others):
    global _failed
    if ours():
        return ""
    log = ipc.RUNTIME / "openrgb.log"
    if NOTE.exists() and not _failed:  # it was started, and is gone without stop()
        _failed = time.monotonic()
    if _failed and time.monotonic() < _failed + AGAIN:
        try:
            lines = [line.strip() for line in log.read_text(errors="replace").splitlines() if line.strip() and "<" not in line]  # it prints web pages too
        except OSError:
            lines = []
        return f"OpenRGB ended by itself. {lines[-1][:200] if lines else ''}".strip()
    found = program()
    if not found:
        return "OpenRGB is not installed"
    how, command = found
    _failed = 0.
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", PORT))
        except OSError:  # nobody answers there, so it is what remains of a connection to a server that ended first
            return "OpenRGB starts when the system has freed its port, in a minute at most"
    env = dict(os.environ)
    if not memory and how != "Flatpak":
        library = str(guard())
        if any(c in library for c in " :\t\n"):  # it would not be loaded, and nothing would say so
            return f"OpenRGB was not started: it can't be kept away from the memory with a space or colon in {library}"
        env["LD_PRELOAD"] = library
    elif not memory and reaches_memory():
        return "OpenRGB from Flatpak can't be kept away from the memory and the motherboard. Allow that, or remove it"
    if not (ctypes.util.find_library("fuse") and os.access("/dev/fuse", os.W_OK)):
        env["APPIMAGE_EXTRACT_AND_RUN"] = "1"  # an AppImage of the user then unpacks itself at every start
    try:
        ipc.RUNTIME.mkdir(mode=0o700, exist_ok=True)
        with open(log, "wb") as output:
            process = subprocess.Popen(
                [*command, "--server", "--server-host", "127.0.0.1", "--server-port", str(PORT), "--noautoconnect", "--config", str(_settings(how, others))],
                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, start_new_session=True, env=env)
        NOTE.write_text(json.dumps({"pid": process.pid, "born": _born(process.pid), "others": list(others)}))
    except OSError as error:
        return f"OpenRGB could not be started: {error.strerror or error}"
    atexit.register(stop)
    return ""


def stop():
    """End the server if this app started it."""
    global _failed
    pid, _failed = ours(), 0.
    for kind, patience in ((signal.SIGTERM, 3), (signal.SIGKILL, 1)) if pid else ():
        try:
            os.killpg(pid, kind)  # it has a session of its own, so this is it and what it started
            until = time.monotonic() + patience
            while time.monotonic() < until:
                try:
                    os.waitpid(pid, os.WNOHANG)
                except OSError:
                    pass  # started by an earlier run, so not our child
                os.killpg(pid, 0)  # fails when the last of them is gone
                time.sleep(.02)
        except OSError:
            break
    NOTE.unlink(missing_ok=True)
