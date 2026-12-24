"""Names every device that is plugged in and says honestly how its lights can be controlled.

    connected()                     # what is plugged in now
    python3 -m v4.devices.catalog   # prints it

What is known comes from OWN below, and from catalog.json: the devices that OpenRGB and OpenRazer list, written by
tests/support/make_catalog.py. Devices that report their own lights (HID LampArray) are recognized by what they declare.
Like detect.py this only reads what the system already knows: it opens no device, sends nothing, and never reads a
serial number. Nothing is guessed: what no source tells is "unknown".
"""
import json
import re
import sys
from collections import namedtuple
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import detect
from .backends import steelseries

OWN_DRIVER, OPENRAZER, OPENRGB, LAMPARRAY = "own driver", "OpenRazer", "OpenRGB", "HID LampArray"
CHROMA = "Razer Chroma"  # Windows only, through Razer Synapse
NO_WAY, NOT_LIGHTING = "known, no way to control it yet", "not a known lighting device"
UNKNOWN = "unknown"

# What this app knows by itself; docs/HARDWARE.md says from where. `board`: only in this computer, as the same chip is in others.
Own = namedtuple("Own", "name maker kind driver board note", defaults=("", ""))
TITAN = "MS-17Q2"
OWN = {
    "1532:0287": Own("Razer BlackWidow V4", "Razer", "keyboard", True),
    "1532:0c02": Own("Razer Goliathus Extended Chroma", "Razer", "mousepad", True),
    "1038:113a": Own("MSI Titan GT77HX keyboard", "SteelSeries", "keyboard", True, TITAN, "off until you switch it on"),
    "1038:1146": Own("MSI Titan GT77HX rear lights", "SteelSeries", "strip", True, TITAN, "off until you switch it on; never tried on a real one"),
    "04d9:a31c": Own("MSI M99 Pro", "MSI", "mouse", True, "", "one color for the whole mouse, or an effect of its own"),
}
USB, HID, MODEL = Path("/sys/bus/usb/devices"), Path("/sys/bus/hid/devices"), Path("/sys/class/dmi/id/product_name")
CLASSES = {"01": "audio", "07": "printer", "08": "storage", "09": "hub", "0e": "camera"}  # USB's own codes


@dataclass(frozen=True)
class Connected:
    id: str      # vendor:product
    port: str    # tells two of the same model apart; "" if not known
    name: str
    maker: str
    kind: str
    way: str     # the best way to control its lights, or why there is none
    ways: tuple  # all ways, best first
    note: str = ""


@lru_cache(maxsize=None)
def _listed():
    """{id: [(name, maker, kind, {project: how it is reached}), ...]}. An id can stand for several products."""
    found = {}
    for number, *entry in json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))["devices"]:
        found.setdefault(number, []).append(tuple(entry))
    return found


@lru_cache(maxsize=None)
def _usb_ids():
    """{vendor or vendor:product: name} from the system's public list."""
    names, vendor = {}, ""
    path = next((path for path in detect.USB_IDS if path.exists()), None)
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path else ():
        match = re.match(r"(\t?)([0-9a-f]{4})  (.+)", line)
        if match and match[1]:
            names[f"{vendor}:{match[2]}"] = match[3]
        elif match:
            vendor = match[2]
            names[vendor] = match[3]
        elif line.startswith("C "):
            break  # classes, not makers
    return names


def _text(path):
    """A short text from /sys. What a device says is cut to something that can be shown."""
    try:
        return " ".join("".join(c if c.isprintable() else " " for c in path.read_text(errors="replace")).split())[:60]
    except OSError:
        return ""


def describe(number, port="", name="", maker="", kind="", lamparray=False):
    """What is known about a USB id. The other arguments are what the device says about itself."""
    own, entries, notes = OWN.get(number), _listed().get(number, []), []
    if own and own.board and own.board != _text(steelseries.BOARD):
        own = None
    by = {project for *_, projects in entries for project in projects}
    shared = next((projects["shared"] for *_, projects in entries if "shared" in projects), None)
    here = [entry for entry in entries if _text(MODEL) in entry[3].get("models", [_text(MODEL)])]  # OpenRGB asks for the laptop's model
    title = " or ".join(dict.fromkeys(entry[0] for entry in here))
    ways = []
    if shared:
        notes.append(f"could also be: {title}. Its USB number is that of {shared}")
        here, title, by = [], "", set()
    elif sys.platform == "win32":
        if number.startswith("1532:") and kind in ("keyboard", "mouse", "mousepad", "headset", "keypad"):
            ways.append(CHROMA)
    else:
        ways += [OWN_DRIVER] * bool(own and own.driver) + [OPENRAZER] * ("openrazer" in by)
    ways += [OPENRGB] * any("openrgb" in entry[3] for entry in here) + [LAMPARRAY] * lamparray
    if own and own.note:
        notes.append(own.note)
    if not ways and by & {"openrgb effects", "openrazer effects"}:
        notes.append(f"{OPENRGB if 'openrgb effects' in by else OPENRAZER} has only its built-in effects")
    if not ways and by == {"openrazer dark"}:
        notes.append("OpenRazer has no light functions for it")
    every = _listed().get(number[:5] + "*")
    if every and not entries:
        notes.append(f"OpenRGB asks every {every[0][1]} device whether it has lights; no list names this one")
    known = own or by - {"openrazer dark"} or ways
    kinds, makers = {entry[2] for entry in here or entries if not shared}, {entry[1] for entry in here}
    return Connected(
        number, port, (own and own.name) or title or name or _usb_ids().get(number) or UNKNOWN,
        (own and own.maker) or (makers.pop() if len(makers) == 1 else "") or _usb_ids().get(number[:4]) or maker or UNKNOWN,
        (own and own.kind) or (kinds.pop() if len(kinds) == 1 else "") or kind or UNKNOWN,
        ways[0] if ways else NO_WAY if known else NOT_LIGHTING, tuple(ways), "; ".join(notes))


def _lamparray(descriptors):
    return any(detect.FUNCTIONS[0x59, 1] in detect.functions(path.read_bytes())[0] for path in descriptors)


def _kind(folder):
    """What USB's class codes say the device is, or ""."""
    if [_text(folder / f"bDevice{part}") for part in ("Class", "SubClass", "Protocol")] == ["e0", "01", "01"]:
        return "Bluetooth"
    first = next(iter(sorted(folder.glob("*:*"))), folder)
    code = _text(first / "bInterfaceClass")
    return detect.BOOT.get(_text(first / "bInterfaceProtocol")[1:], "").lower() if code == "03" else CLASSES.get(code, "")


def _linux():
    for folder in sorted(USB.glob("*-*")):
        if ":" in folder.name:
            continue  # one interface of a device
        number = _text(folder / "idVendor") + ":" + _text(folder / "idProduct")
        if number != ":":  # unplugged just now
            yield describe(number, folder.name, _text(folder / "product"), _text(folder / "manufacturer"), _kind(folder),
                           _lamparray(folder.glob("*:*/*:*:*/report_descriptor")))
    for folder in sorted(HID.glob("0005:*")):  # Bluetooth
        name = next(iter(sorted(folder.glob("input/input*/name"))), folder / "none")
        yield describe(folder.name[5:14].lower(), "Bluetooth", _text(name), lamparray=_lamparray(folder.glob("report_descriptor")))


def connected():
    """Every USB device but the computer's own root hubs, and every Bluetooth one that is a keyboard, mouse or the like.
    ponytail: on Windows only keyboards, mice and the like (detect.search), and without HID LampArray."""
    found = _linux() if sys.platform != "win32" else (
        describe(device.id, device.port, device.name, kind=device.kind.lower().replace("other", "")) for device in detect.search())
    return sorted(found, key=lambda device: (device.way == NOT_LIGHTING, device.way == NO_WAY, device.name.lower(), device.port))


if __name__ == "__main__":
    for device in connected():
        print(f"{device.id}  {device.name}\n           {device.maker}, {device.kind}: {', '.join(device.ways) or device.way}"
              + (f" ({device.note})" if device.note else ""))
