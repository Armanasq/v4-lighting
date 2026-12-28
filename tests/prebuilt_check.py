#!/usr/bin/env python3
"""Checks that the libraries which are shipped for Windows (v4/native/prebuilt) are of the C sources as they are now.

    python tests/prebuilt_check.py             fails if a source was changed without building its library anew
    python tests/prebuilt_check.py --build     builds them anew. Needs ziglang: python -m pip install ziglang

The name of each library holds a hash of its sources and flags, which needs no compiler and is the same on every system. On Windows the
libraries are loaded too, and have to have every function that the app calls.
"""
import ctypes
import re
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from v4.engine import music, native, room_light  # noqa: E402
from v4.system import windows_hid  # noqa: E402

SOURCES = {"v4e": native.SOURCES, "v4a": music.SOURCES, "v4r": room_light.SOURCES}  # by how the names of their functions begin


def functions(sources, start):
    """The names that the C sources give to the outside."""
    text = b"".join(p.read_bytes() for p in sources).decode()
    return re.findall(rf"^V4[ER]_API\s[^(]*?\b({start}_\w+)\(", text, re.M)


if sys.argv[1:] == ["--build"]:
    for sources in SOURCES.values():
        print(f"Built {native.ship(sources).relative_to(ROOT)}")
    print(f"Built {windows_hid.ship().relative_to(ROOT)}")

bad = []
for start, sources in SOURCES.items():
    path = native.prebuilt(sources)
    if not path.exists():
        bad.append(f"{path.relative_to(ROOT)} is missing: {' or '.join(p.name for p in sources)} changed")
    elif sys.platform == "win32" and sysconfig.get_platform() == "win-amd64":
        library, names = ctypes.CDLL(str(path)), functions(sources, start)
        lacking = [name for name in names if not hasattr(library, name)]
        if lacking or not names:
            bad.append(f"{path.name} lacks {lacking or 'every function'}")
        if native.build(sources=sources) != path:
            bad.append(f"build() does not use {path.name}")
drivers = windows_hid.prebuilt()  # the USB drivers, all in one library
if not drivers.exists():
    bad.append(f"{drivers.relative_to(ROOT)} is missing: a USB driver or its header changed")
elif sys.platform == "win32" and sysconfig.get_platform() == "win-amd64":
    library = ctypes.CDLL(str(drivers))  # loading it opens no device
    lacking = [name for name in ("hw_list", "hw_serial", *(f"{one}_hl_{function}" for one in windows_hid.drivers() for function in windows_hid.FUNCTIONS))
               if not hasattr(library, name)]
    if lacking:
        bad.append(f"{drivers.name} lacks {lacking}")
    if windows_hid.build() != drivers:
        bad.append(f"build() does not use {drivers.name}")
others = {p.name for p in native.PREBUILT.glob("*.dll")} - {native.prebuilt(sources).name for sources in SOURCES.values()} - {drivers.name}
bad += [f"{name} in {native.PREBUILT.relative_to(ROOT)} is of no source" for name in sorted(others)]
print("\n".join(bad) + "\nBuild them anew: python tests/prebuilt_check.py --build" if bad else "Prebuilt check: PASS")
sys.exit(bool(bad))
