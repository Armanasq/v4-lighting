"""Whether this computer has a battery, and runs on it now, as Linux tells. Without a battery, and on Windows, both are False."""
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


def there():
    return any(kind == "Battery" for kind, _ in _supplies())


def running():
    found = _supplies()
    return any(kind == "Battery" for kind, _ in found) and not any(on for kind, on in found if kind != "Battery")
