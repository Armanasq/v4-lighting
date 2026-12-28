"""The drivers on native/hid_light.h on Windows. All of them are in one library with native/hid_windows.c, which stands for Linux's hidraw:
each driver's functions have its name in front. Users have no compiler, so the library is shipped in native/prebuilt, see
tests/prebuilt_check.py. It also says what is connected. Nothing is sent to any device here.

With V4_HIDRAW set, as for checks, no real device is listed or driven.
"""
import ctypes
import functools
import hashlib
import importlib.util
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

NATIVE = Path(__file__).resolve().parents[1] / "native"
PREBUILT = NATIVE / "prebuilt"
HEADERS = "hid_windows.c", "hid_windows.h", "hid_light.h", "hid_table.h", "qmk.h"
# Drivers that ask for what Windows can't tell or can't do, so their families are for Linux only:
# msi_board takes only a descriptor of exactly the known length, and Windows gives none. gigabyte_fusion2 checks a report that is declared
# without a usage, which Windows tells nothing of. alienware_elc sends feature reports to a device that declares none, which Windows refuses.
# In the same way the family roccat-horde of peripherals.c is for Linux only, as its reports have no usage.
# hyperx_alone and razer_keys are in native/key_light.c, a program for Linux.
LINUX_ONLY = "alienware_elc", "gigabyte_fusion2", "msi_board", "hyperx_alone", "razer_keys"
# No driver here gets these, see NEVER in native/hid_windows.c, which is what keeps them from it
NEVER = "1038:113a", "1038:1146", "1038:2054", "04d9:a31c"
FUNCTIONS = "open", "lights", "place", "version", "frame", "release", "close"
FLAGS = ["-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", "-fstack-protector-strong"]
LINK = ["-shared", "-lhid", "-lsetupapi", "-lcfgmgr32", "-ladvapi32"]
SHIPPED = "-target", "x86_64-windows-gnu", "-mcpu=x86_64_v2"  # as engine/native.py ships the engine


def drivers():
    """The names of the C files that are drivers on hid_light.h and run on Windows."""
    return sorted(path.stem for path in NATIVE.glob("*.c") if path.stem not in LINUX_ONLY
                  and re.search(rb'^#include "(hid_light|hid_table|qmk)\.h"', path.read_bytes(), re.M))


def prebuilt():
    """Where the library for 64-bit Windows lies that is shipped for these very sources."""
    files = [*HEADERS, *(f"{name}.c" for name in drivers())]
    source = b"".join((NATIVE / file).read_bytes().replace(b"\r\n", b"\n") for file in files)  # however Git wrote the line ends
    digest = hashlib.sha256(source + " ".join([*FLAGS, *LINK, *files]).encode()).hexdigest()[:12]
    return PREBUILT / f"drivers-windows-x86_64-{digest}.dll"


def compile(compiler, path, flags=(), shim=()):
    """Build all drivers into one library at `path`. `flags` for every step, `shim` only for hid_windows.c."""
    zig = "ziglang" in compiler
    # Another compiler may warn of what zig doesn't, which must not stop the build. And Python finds no library of that compiler's own.
    strict, whole = (FLAGS, []) if zig else ([flag for flag in FLAGS if flag != "-Werror"], ["-static", "-fstack-protector-strong"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent, ignore_cleanup_errors=True) as folder:
        def one(name):
            made = Path(folder) / f"{name}.o"
            renamed = shim if name == "hid_windows" else [f"-Dhl_{function}={name}_hl_{function}" for function in FUNCTIONS]
            step([*strict, *flags, *renamed, "-c", "-o", str(made), str(NATIVE / f"{name}.c")])
            return str(made)

        def step(arguments):
            done = subprocess.run([*compiler, *arguments], capture_output=True, text=True, errors="replace",
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if done.returncode:
                errors = [line.strip() for line in done.stderr.splitlines() if "error" in line]
                raise OSError("The USB light drivers could not be built: " + (errors or ["no details given"])[0])

        with ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
            objects = list(pool.map(one, ["hid_windows", *drivers()]))
        made = Path(folder) / path.name
        step([*whole, *flags, "-o", str(made), *objects, *LINK])
        try:
            made.replace(path)
        except OSError:  # another process may have just put it there, and hold it open
            if not path.exists():
                raise


def _compiler():
    found = next(([one] for one in map(shutil.which, ("gcc", "clang")) if one), None)
    if found:
        return found
    if not importlib.util.find_spec("ziglang"):
        raise OSError("The file with the USB light drivers is missing or does not load, and there is no C compiler to build it. Get a fresh copy "
                      "of V4 Lighting and use 64-bit Python, or run: py -m pip install ziglang")
    return [sys.executable, "-m", "ziglang", "cc"]


def build():
    """The shipped library if it is of these sources, else one that is compiled on first use."""
    shipped = prebuilt()
    if sysconfig.get_platform() == "win-amd64" and shipped.exists():
        return shipped
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "v4-lighting"
    path = cache / f"{shipped.stem}-{platform.machine()}.dll"
    if not path.exists():
        compile(_compiler(), path)
    return path


def ship():
    """Make the library in native/prebuilt anew, with zig, and remove those of earlier sources."""
    path = prebuilt()
    compile([sys.executable, "-m", "ziglang", "cc"], path, [*SHIPPED, "-s"])
    for old in PREBUILT.glob("drivers-*.dll"):
        if old != path:
            old.unlink()
    for extra in (path.with_suffix(".lib"), path.with_suffix(".pdb")):
        extra.unlink(missing_ok=True)
    return path


@functools.lru_cache(maxsize=1)
def library():
    """The loaded library. OSError if there is none for these sources."""
    if "V4_HIDRAW" in os.environ:  # no check may ever reach a real device
        raise OSError("No real device while V4_HIDRAW is set")
    made = ctypes.CDLL(str(build()))
    made.hw_serial.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    return made


def load(name):
    """One driver, with the functions of native/hid_light.h as a library of its own would have them."""
    made = library()
    return types.SimpleNamespace(**{f"hl_{function}": getattr(made, f"{name}_hl_{function}") for function in FUNCTIONS})


def interfaces():
    """[(vendor:product, number of the interface, release like "0003", node, name, report descriptor), ...] of the USB HID interfaces that
    a driver may open. Nothing with keys, and none of NEVER. The descriptor is written from what Windows kept, see native/hid_windows.h."""
    try:
        made = library()
    except OSError as error:
        _told(str(error))
        return []
    size = 1 << 16
    while True:
        text = ctypes.create_string_buffer(size)
        need = made.hw_list(text, size)
        if need < size:
            break
        size = need + 4096
    found = []
    for line in text.value.decode("utf-8", "replace").splitlines():
        number, interface, release, node, descriptor, name = line.split("\t", 5)
        if number not in NEVER:
            found.append((number, int(interface), release, node, name, bytes.fromhex(descriptor)))
    return found


@functools.lru_cache(maxsize=None)
def _told(problem):
    logging.warning("%s", problem)


def has_serial(node, text):
    """Whether the serial text of this device has `text` in it."""
    try:
        return bool(library().hw_serial(node.encode(), text.encode()))
    except OSError:
        return False
