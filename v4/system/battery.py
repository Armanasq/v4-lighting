"""Whether this computer has a battery, and runs on it now, as Linux or Windows tells. Without a battery both are False."""
import ctypes
import sys
from pathlib import Path

SUPPLIES = Path("/sys/class/power_supply")
EVERY = 5  # seconds between two looks


def _said(folder, name):
    try:
        return (folder / name).read_text().strip()
    except OSError:  # not every supply has everything, and one may have been unplugged just now
        return ""


def _supplies():
    """[(its type, whether it gives power now)], without the batteries of mice and the like."""
    try:
        return [(_said(one, "type"), _said(one, "online") not in ("", "0")) for one in SUPPLIES.iterdir() if _said(one, "scope") != "Device"]
    except OSError:
        return []


def _windows():
    """(whether there is a battery, whether the computer runs on it, how full it is in percent)"""
    class Status(ctypes.Structure):
        _fields_ = [("line", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte), ("saver", ctypes.c_ubyte),
                    ("left", ctypes.c_ulong), ("full", ctypes.c_ulong)]
    status = Status()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)) or status.flag & 128:  # 128: no battery
        return False, False, 255
    return True, status.line == 0, status.percent


def level():
    """How full the battery is, in percent, or None. Of several the mean."""
    if sys.platform == "win32":
        there, _, percent = _windows()
        return percent if there and percent <= 100 else None  # 255: unknown
    try:
        found = [_said(one, "capacity") for one in SUPPLIES.iterdir() if _said(one, "type") == "Battery" and _said(one, "scope") != "Device"]
    except OSError:
        return None
    known = [int(one) for one in found if one.isdigit()]
    return sum(known) / len(known) if known else None


def there():
    if sys.platform == "win32":
        return _windows()[0]
    return any(kind == "Battery" for kind, _ in _supplies())


def running():
    if sys.platform == "win32":
        return _windows()[1]
    found = _supplies()
    return any(kind == "Battery" for kind, _ in found) and not any(on for kind, on in found if kind != "Battery")
