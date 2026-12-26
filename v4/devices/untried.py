"""Products that nobody has tried on a real device ("proof": "written" in the product list) stay dark until the user asks for each.

    "lights": {"untried": {"on": ["1532:0044", "048d:6006", "feed:0001 Corne"]}}     in looks.json, for the drivers of all makers

With the name behind the number only the one that is called so: makers of small series take any number, and share some.
The lights that Linux drives itself (backends/kernel.py) and keyboards that
say themselves how they talk ("match") are not in the product list, but wait in the same way. The hub gives each backend this list as "untried".

Two programs at one light do harm. So such a product also waits while the user runs another program that can light it (products/programs.json),
and is given back if that is started later. One that was tried stays lit, and the window only warns: see beside(). This app never talks to
these programs: it only looks whether they run.

On Windows the app lights Razer's and SteelSeries' devices through their makers' programs, so there those are the way to the light and not
something beside it.
"""
import ctypes
import os
import re
import sys
import time
from fnmatch import translate
from functools import lru_cache
from pathlib import Path

from .base import NotReady
from .products import others, products, programs

PROC = Path("/proc")
BESIDE = 10  # seconds that a look at all processes may count for a warning: it takes 25 ms
_seen = 0., ()
WINDOWS = sys.platform == "win32"
# {program: how the numbers begin of what it lights for this app}, see devices/backends/chroma.py and gamesense.py
THROUGH = {"Razer Synapse": ("1532:",), "SteelSeries GG": ("1038:113a", "1038:1146")} if WINDOWS else {}


class _Process(ctypes.Structure):  # PROCESSENTRY32W
    _fields_ = [("size", ctypes.c_uint32), ("usage", ctypes.c_uint32), ("pid", ctypes.c_uint32), ("heap", ctypes.c_size_t),
                ("module", ctypes.c_uint32), ("threads", ctypes.c_uint32), ("parent", ctypes.c_uint32), ("priority", ctypes.c_int32),
                ("flags", ctypes.c_uint32), ("name", ctypes.c_wchar * 260)]


def _programs():
    """The file names of the programs that run on Windows. A list that needs no rights, also of what runs as administrator or as the system."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    kernel.Process32FirstW.argtypes = kernel.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Process)]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)  # 2: of the processes
    if snapshot == ctypes.c_void_p(-1).value:
        return []
    try:
        entry, names = _Process(ctypes.sizeof(_Process)), []
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            names.append(entry.name.lower())
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
        return names
    finally:
        kernel.CloseHandle(snapshot)


def _told(folder, name):
    """The start of a file in /proc. Path.read_text() takes three times as long, and there are a thousand processes."""
    file = os.open(f"{folder}/{name}", os.O_RDONLY)
    try:
        return os.read(file, 4096).decode(errors="replace")
    finally:
        os.close(file)


@lru_cache(maxsize=None)
def _listed():
    """[(program, what its name is like, what the names of its devices are like), ...]"""
    return [(program, *(re.compile("|".join(map(translate, program[key]))) for key in ("processes", "devices"))) for program in programs()]


def _named(name):
    """Which of the programs has a program file of this name, or None."""
    return next((program for program, process, _ in _listed() if process.match(name)), None)


def _is_one(folder):
    """Which of the programs a process is, by its name or its program, or None. An AppImage that was unpacked runs as "AppRun.wrapped". What a
    process gets as arguments does not count, as an editor or a script can have the name there: only the script that a Python runs.

    ponytail: an OpenRGB of another user is missed if it runs as "AppRun.wrapped" from a folder without the name, as only root may see its program.
    A speech program is called Piper too, and counts as the one for mice."""
    name = _told(folder, "comm").lower().strip()
    names = {name}
    try:
        names.add(os.path.basename(os.readlink(f"{folder}/exe")).lower())
    except OSError:  # of another user
        if name.startswith("apprun") and "/.mount_openrg" in _told(folder, "cmdline").split("\0")[0].lower():  # where an AppImage of that name is while it runs
            names.add("openrgb")
    script = ""
    if name.startswith("python"):  # "env python3" in the first line of a script takes its name away
        script = os.path.basename(next((word for word in _told(folder, "cmdline").split("\0")[1:2]), "")).lower()
    return next((program for program, process, _ in _listed() if any(map(process.match, names)) or program.get("python") and process.match(script)), None)


def running(old=0):
    """The programs of products/programs.json that run now, or did at a look at most `old` seconds ago.

    ponytail: any counts, also one in which the user switched the device off. Which ones it has only its server could tell."""
    global _seen
    at, found = _seen
    if old and time.monotonic() - at < old:
        return found
    found = []
    for name in _programs() if WINDOWS else ():
        one = _named(name)
        if one and one not in found:
            found.append(one)
    for folder in () if WINDOWS else PROC.glob("[0-9]*"):
        try:
            one = _is_one(folder)
            if one and one not in found and _told(folder, "stat").rpartition(")")[2].split()[0] != "Z":
                found.append(one)
        except (OSError, IndexError):
            pass  # it ended just now
    _seen = time.monotonic(), found
    return found


def _rival(id, old=0):
    """One of the programs that run now and can light this USB device, or None."""
    now = running(old) if re.match(r"[0-9a-f]{4}:[0-9a-f]{4}", id) else ()
    return next((program for program, _, devices in _listed()
                 if program in now and devices.match(id[:9]) and not id.startswith(THROUGH.get(program["name"], ()))), None)


def _close(program):
    return f"Stop its service {program['service']} first" if "service" in program else f"Close {program['name']} first"


def beside(id):
    """What the window warns of at a product that was tried and so stays lit, or ""."""
    if not any(product["proof"] == "tested" for product in products().get(id[:9], ())):
        return ""
    program = _rival(id, BESIDE)
    return f"{program['name']} is running, and two programs must not light one device. {_close(program).removesuffix(' first')}" if program else ""


def openrgb_knows(id):
    """Whether OpenRGB lists exactly this USB number, see products/others.json."""
    return any(key.startswith("openrgb") for *_, by in others().get(id, ()) for key in by)


def refusal(product, options, shared=True):
    """Why the app's own driver must not even open this product now, or must give it back, as NotReady, or None. See Light.refused.
    `shared`: whether another program could light it too. That counts for one that OpenRGB's list doesn't have as well, as a newer OpenRGB may know it."""
    if product["proof"] == "tested":
        return None
    if not {product["id"], f"{product['id']} {product['name']}"} & {*options.get("untried", ())}:
        return NotReady(f"There is a driver for the {product['name']}, but nobody has tried it on a real one. Switch it on to try it")
    program = _rival(product["id"]) if shared else None
    if program:
        return NotReady(f"The {product['name']} waits: {program['name']} is running, and two programs must not light one device. {_close(program)}")
    return None
