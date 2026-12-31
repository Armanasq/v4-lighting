"""Whether a screen saver may come now: whether a program asked the system to keep the screen on, something fills a screen, or somebody talks into the microphone. And
what the system itself does with the screen, which always goes first: a saver here never locks, never keeps the screen on and never puts it off.

    begin()     start one
    why()       a sentence for the user why not now, or "". It takes up to a second or two, so it is for a thread
    sleeps()    seconds without use after which the system puts the screen off by itself, 0 if it never does, None if it can't be known
    dark()      whether the screen is off now

Where each comes from. "Keep the screen on": films, calls and presentations say it on Linux to org.freedesktop.ScreenSaver, which GNOME turns into an inhibitor of its session (flag 8: idle),
KDE and Xfce into one of org.freedesktop.PowerManagement.Inhibit, or to logind ("idle" in BlockInhibited, https://systemd.io/INHIBITOR_LOCKS); on Windows with SetThreadExecutionState, and
CallNtPowerInformation(SystemExecutionState) says whether any program asked for the display. What fills a screen: focus.py. The microphone: a call in a window need not say anything, but it records.
"""
import contextlib
import ctypes
import ctypes.util
import os
import re
import subprocess
import sys

from ..core import ipc
from . import focus

WINDOWS = sys.platform == "win32"
OWN = "V4 Lighting"         # what our own reader of the music calls itself, see engine/inputs.py
ON, FULL, TALKS = "a program keeps the screen on", "a window fills the screen", "a program uses the microphone"
SESSION = "org.gnome.SessionManager", "/org/gnome/SessionManager", "org.gnome.SessionManager.IsInhibited", "8"
POWER = "org.freedesktop.PowerManagement", "/org/freedesktop/PowerManagement/Inhibit", "org.freedesktop.PowerManagement.Inhibit.HasInhibit"
LOGIND = "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.DBus.Properties.Get", "org.freedesktop.login1.Manager", "BlockInhibited"


def _said(*command):
    try:
        done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=3, env={**os.environ, "LC_ALL": "C"}, creationflags=0x08000000 if WINDOWS else 0)
        return done.stdout if done.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _asked(bus, service, path, method, *arguments):
    return _said("gdbus", "call", bus, "--timeout", "2", "--dest", service, "--object-path", path, "--method", method, *arguments)


def begin(*arguments, hand=None):
    """Start the process that plays a saver, see window/saver.py. `hand`: the place of the last key, in mm. In the environment, as every user of the computer can read the words of a command."""
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if ipc.WINDOWS else {"start_new_session": True}
    return subprocess.Popen(ipc.command("--saver", *arguments), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            env={**os.environ, **({"V4_HAND": f"{hand[0]:.0f},{hand[1]:.0f}"} if hand else {})}, **options)


def why():
    if WINDOWS:
        return ON if _wanted() else FULL if _filled() else TALKS if _records() else ""
    if "true" in _asked("--session", *SESSION) or "true" in _asked("--session", *POWER) or re.search(r"\bidle\b", _asked("--system", *LOGIND)):
        return ON
    return FULL if _filled() else TALKS if recording(_said("pactl", "list", "source-outputs"), _said("pactl", "list", "short", "sources")) else ""


def _filled():
    global _FILLED
    try:
        _FILLED = _FILLED or focus.watch()[2]
        return _FILLED()
    except RuntimeError:  # Wayland
        return False


_FILLED = None


def recording(outputs, sources):
    """Whether a program records from a microphone, by what pactl says. What a sound card plays is a source too, a "monitor", which many programs read to show it."""
    plays = {line.split("\t")[0] for line in sources.splitlines() if line.count("\t") and line.split("\t")[1].endswith(".monitor")}
    for one in re.split(r"^Source Output #", outputs, flags=re.M)[1:]:
        source, corked = re.search(r"^\s*Source: (\d+)", one, re.M), re.search(r"^\s*Corked: yes", one, re.M)
        if source and source[1] not in plays and not corked and f'application.name = "{OWN}"' not in one:
            return True
    return False


def _wanted():
    flags = ctypes.c_ulong()
    return ctypes.windll.powrprof.CallNtPowerInformation(16, None, 0, ctypes.byref(flags), ctypes.sizeof(flags)) == 0 and bool(flags.value & 2)  # ES_DISPLAY_REQUIRED


def _records():
    """Windows notes for each program when it last let the microphone go: 0 while it has it."""
    import winreg
    path = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"

    def below(path):
        with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            for n in range(winreg.QueryInfoKey(key)[0]):
                yield f"{path}\\{winreg.EnumKey(key, n)}"
    for one in [*below(path), *below(path + r"\NonPackaged")]:
        with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, one) as key:
            if winreg.QueryValueEx(key, "LastUsedTimeStart")[0] and not winreg.QueryValueEx(key, "LastUsedTimeStop")[0]:
                return True
    return False


def _x(library):
    """(that library, a connection of its own to the X server), or None."""
    global _DISPLAY
    names = [ctypes.util.find_library(name) for name in ("X11", library)]
    if None in names or not os.environ.get("DISPLAY"):
        return None
    if not _DISPLAY:
        x = ctypes.CDLL(names[0])
        x.XOpenDisplay.argtypes, x.XOpenDisplay.restype = [ctypes.c_char_p], ctypes.c_void_p
        _DISPLAY = x.XOpenDisplay(None)
    return (ctypes.CDLL(names[1]), ctypes.c_void_p(_DISPLAY)) if _DISPLAY else None


_DISPLAY = None


def dark():
    """On Windows this is not known here: there the window on the monitor is told, see window/saver.py."""
    found = None if WINDOWS or os.environ.get("XDG_SESSION_TYPE") == "wayland" else _x("Xext")
    if not found:
        return False
    x, display = found
    level, on = ctypes.c_ushort(), ctypes.c_ubyte()
    a, b = ctypes.c_int(), ctypes.c_int()
    return bool(x.DPMSQueryExtension(display, ctypes.byref(a), ctypes.byref(b)) and x.DPMSInfo(display, ctypes.byref(level), ctypes.byref(on)) and on.value and level.value)


def sleeps():
    if WINDOWS:
        found = re.findall(r"0x([0-9a-fA-F]{8})\s*$", _said("powercfg", "/query", "SCHEME_CURRENT", "SUB_VIDEO", "VIDEOIDLE"), re.M)  # the last two: plugged in, and on the battery
        return int(found[-2], 16) if len(found) > 1 else None
    said = re.search(r"uint32 (\d+)", _said("gsettings", "get", "org.gnome.desktop.session", "idle-delay")) if "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", "") else None
    if said:
        return int(said[1])
    found = re.search(r"Standby: (\d+)\s+Suspend: (\d+)\s+Off: (\d+)\s+DPMS is (Enabled|Disabled)", _said("xset", "q"))
    if not found:
        return None
    return min((int(v) for v in found.groups()[:3] if int(v)), default=0) if found[4] == "Enabled" else 0
