"""Products that nobody has tried on a real device ("proof": "written" in the product list) stay dark until the user asks for each.

    "lights": {"untried": {"on": ["1532:0044", "048d:6006", "feed:0001 Corne"]}}     in looks.json, for the drivers of all makers

With the name behind the number only the one that is called so: makers of small series take any number, and share some.
The lights that Linux drives itself (backends/kernel.py) and keyboards that
say themselves how they talk ("match") are not in the product list, but wait in the same way. The hub gives each backend this list as "untried".

Two programs at one light do harm. So such a product also waits while the user runs OpenRGB, a program that lights devices of many makers, and
is given back if that is started later. This app never talks to it: it only looks whether it runs.
"""
import os
from pathlib import Path

from .base import NotReady
from .products import others

PROC = Path("/proc")


def _told(folder, name):
    """The start of a file in /proc. Path.read_text() takes three times as long, and there are a thousand processes."""
    file = os.open(f"{folder}/{name}", os.O_RDONLY)
    try:
        return os.read(file, 4096).decode(errors="replace")
    finally:
        os.close(file)


def _is_one(folder):
    """Whether a process is an OpenRGB, by its name or its program. An AppImage that was unpacked runs as "AppRun.wrapped". What a process gets
    as arguments does not count, as an editor or a script can have the name there.

    ponytail: that of another user is missed if it runs as "AppRun.wrapped" from a folder without the name, as only root may see its program."""
    name = _told(folder, "comm").lower()
    if name.startswith("openrgb"):
        return True
    try:
        return os.path.basename(os.readlink(f"{folder}/exe")).lower().startswith("openrgb")
    except OSError:  # of another user
        return name.startswith("apprun") and "/.mount_openrg" in _told(folder, "cmdline").split("\0")[0].lower()  # where an AppImage of that name is while it runs


def openrgb_runs():
    """ponytail: any OpenRGB counts, also one in which the user switched the device off. Which ones it has only its server could tell."""
    for folder in PROC.glob("[0-9]*"):
        try:
            if _is_one(folder) and _told(folder, "stat").rpartition(")")[2].split()[0] != "Z":
                return True
        except (OSError, IndexError):
            pass  # it ended just now
    return False


def openrgb_knows(id):
    """Whether OpenRGB lists exactly this USB number, see products/others.json."""
    return any(key.startswith("openrgb") for *_, by in others().get(id, ()) for key in by)


def refusal(product, options, shared=True):
    """Why the app's own driver must not even open this product now, or must give it back, as NotReady, or None. See Light.refused.
    `shared`: whether OpenRGB could light it too. That counts for one that its list doesn't have as well, as a newer OpenRGB may know it."""
    if product["proof"] == "tested":
        return None
    if not {product["id"], f"{product['id']} {product['name']}"} & {*options.get("untried", ())}:
        return NotReady(f"There is a driver for the {product['name']}, but nobody has tried it on a real one. Switch it on to try it")
    if shared and openrgb_runs():
        return NotReady(f"The {product['name']} waits: OpenRGB is running, and two programs must not light one device. Close OpenRGB first")
    return None
