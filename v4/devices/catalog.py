"""Names every device that is plugged in and says honestly how its lights can be controlled.

    connected()                     # what is plugged in now
    python3 -m v4.devices.catalog   # prints it; with --report 1234:5678 what a developer needs to support that device

What is known comes from the lists in products/, see the README there. A device is matched in this order, and the first
that fits is its way: a product of ours, with everything that its entry asks for; an open standard that the device
itself declares; OpenRazer, if that lists it. One that only OpenRGB knows is named, but there is no way to it.

Like detect.py this only reads what the system already knows: it opens no device and sends nothing. The serial number is read only of a device that declares the usage of a family which is known by
a part of it (products/, "match"), only to look for that part, and it is never shown or kept. Nothing is guessed: what no source tells is "unknown".
"""
import json
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from ..system import setup
from . import detect, inside
from .products import PROOFS, dangers, families, fits, matching, others, products

OWN_DRIVER, OPENRAZER, LAMPARRAY = "own driver", "OpenRazer", "HID LampArray"
CHROMA = "Razer Chroma"  # Windows only, through Razer Synapse
NO_WAY, NOT_LIGHTING = "known, no way to control it yet", "not a known lighting device"
UNKNOWN = "unknown"
USB, HID, DMI, TTY = Path("/sys/bus/usb/devices"), Path("/sys/bus/hid/devices"), Path("/sys/class/dmi/id"), Path("/sys/class/tty")
BUILT_IN = "Built in"
CARD, MEMORY = "Graphics card", "Memory slots"
APART = "Bluetooth", BUILT_IN, CARD, MEMORY  # what the port of a device says if it isn't on USB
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
    family: str = ""  # of products/families, if a driver of ours fits
    outputs: tuple = ()     # (how many, most lights on one) of a hub or mainboard whose user has to say what hangs on them
    after: str = "unknown"  # what it shows when our driver lets it go: "white" or "last" until it is unplugged, or not known
    danger: str = ""  # why nothing is ever sent to it, from products/shared.json, unless it describes its lights itself
    unlit: bool = False  # our driver sets no lights of it, only what it keeps itself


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


def computer():
    """What this computer says that it is."""
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS") as key:
                return {name: str(winreg.QueryValueEx(key, value)[0]).strip()
                        for name, value in (("board", "BaseBoardProduct"), ("model", "SystemProductName"))}
        except OSError:
            return {"board": "", "model": ""}
    return {"board": _text(DMI / "board_name"), "model": _text(DMI / "product_name")}


def describe(number, port="", name="", maker="", kind="", **facts):
    """What is known about a USB id. The other arguments are what the device says about itself: `release`, `functions`
    from its HID descriptors, `recognized`, the families that know it by itself, and `board` and `model`, which are those of this computer."""
    board, model = (facts.get(key) or text for key, text in computer().items())
    facts.update(board=board, model=model)
    ours, entries, notes = products().get(number, []), others().get(number, []), []
    fitting = [product for product in ours if fits(product, facts)]
    own = fitting[0] if len(fitting) == 1 else None  # two that fit: the list can't tell them apart, so neither is taken
    danger = dangers().get(number)
    if facts.get("recognized") and not ours and not danger:
        own = {"name": "", "maker": "", "kind": "keyboard", "family": facts["recognized"][0], "proof": "written"}
    family = own and families()[own["family"]]
    if own and sys.platform == "win32" and family["driver"] == "backends.hid":
        own = {**own, "proof": "written"}  # nobody has tried one of these drivers under Windows, see backends/hid.py
    by = {project for *_, projects in entries for project in projects}
    shared = next((projects["shared"] for *_, projects in entries if "shared" in projects), None)
    here = [entry for entry in entries if model in entry[3].get("models", [model])]  # OpenRGB asks for the laptop's model
    title = " or ".join(dict.fromkeys(entry[0] for entry in here))
    ways = [OWN_DRIVER] * bool(own and sys.platform in family["systems"])
    if danger or shared:
        notes.append(danger or f"could also be: {title}. Its USB number is that of {shared}")
        here, title, by = [], "", set()
    elif sys.platform == "win32":
        if number.startswith("1532:") and kind in ("keyboard", "mouse", "mousepad", "headset", "keypad"):
            ways.insert(0, CHROMA)  # tried, unlike a driver of ours
        if number == "1038:113a":
            ways.append("SteelSeries GameSense")
        if number == "04d9:a31c" and not ways:
            ways.append("MSI lighting HID")
    else:
        ways += [OPENRAZER] * ("openrazer" in by)
    lamps = families()["lamparray"]
    described = lamps["function"] in facts.get("functions", ()) and sys.platform in lamps["systems"]
    ways += [LAMPARRAY] * (described and number not in lamps["apart"])
    if described and number in lamps["apart"]:
        notes.append(lamps["apart"][number])
    if own:
        notes += [note for note in (own.get("lights", ""), family["note"], PROOFS[own["proof"]]) if note]
    if not ways and by & {"openrgb", "openrgb effects"}:
        notes.append("V4 Lighting has no driver for it yet")
    elif not ways and "openrazer effects" in by:
        notes.append("OpenRazer has only its built-in effects")
    if not ways and by == {"openrazer dark"}:
        notes.append("OpenRazer has no light functions for it")
    every = others().get(number[:5] + "*")
    if every and not entries:
        notes.append(f"OpenRGB asks every {every[0][1]} device whether it has lights; no list names this one")
    if ours and not own:
        notes.append(f"has the USB number of {' and '.join(product['name'] for product in ours)}, but is not known to be one")
    known = ours or danger or by - {"openrazer dark"} or ways
    kinds, makers = {entry[2] for entry in here or entries if not (danger or shared)}, {entry[1] for entry in here}
    return Connected(
        number, port, (own and own["name"]) or title or name or _usb_ids().get(number) or UNKNOWN,
        (own and own["maker"]) or (makers.pop() if len(makers) == 1 else "") or _usb_ids().get(number[:4]) or maker or UNKNOWN,
        (own and own["kind"]) or (kinds.pop() if len(kinds) == 1 else "") or kind or UNKNOWN,
        ways[0] if ways else NO_WAY if known else NOT_LIGHTING, tuple(ways), "; ".join(notes), own["family"] if own else "",
        tuple(own.get("outputs") or family.get("outputs", ())) if own else (), family.get("after", "unknown") if own else "unknown", danger if danger and not ways else "",
        bool(own and own.get("unlit")))


def tried(found):
    """Whether our driver has lit a real one."""
    return getattr(found, "tried", bool(found.family) and PROOFS["written"] not in found.note)


def untried(found):
    """Whether our driver waits until the user switches this one on, see untried.py. The open standard was tried over USB only."""
    return (OWN_DRIVER in found.ways and not tried(found)
            or found.ways[:1] == (LAMPARRAY,) and (found.port in APART[:2] or sys.platform == "win32"))


def agreed(found):
    """How "untried" in looks.json names a device: its number. One that a family recognizes by itself also has its name there, as makers of small
    series share numbers. The name is the one that the driver compares, and it ends in the one that USB says; "" if the driver doesn't see the device now."""
    if "match" not in families().get(found.family, {}):
        return found.id
    from .backends import hid
    names = {one["name"] for _, fitting, *_ in hid.connected() for one in fitting if one["id"] == found.id}
    own = names if len(names) == 1 else [name for name in names if name.endswith(found.name)]  # of several, never one that may be another
    return f"{found.id} {[*own][0]}" if len(own) == 1 else ""


def risk(family):
    """(what the user has to know before a device of this family is switched on, or "", whether each color may stay in it). "danger" is for developers."""
    family = families().get(family, {})
    return family.get("warn", ""), family.get("keeps", False)


def serial():
    """What a strip on a serial port can be, and the ports of this computer with a name that has no serial number in it. Opens none.
    "light" is the id of the light there for entries without an id of their own. None where the driver doesn't work."""
    try:
        from .backends import serial as driver
    except ImportError:
        return None

    def name(port):
        tty = Path(port).resolve().name
        folder = (TTY / tty / "device").resolve()
        product = next((_text(up / "product") for up in (folder, *folder.parents[:3]) if (up / "product").exists()), "")
        return f"{product} ({tty})" if product else tty
    return {"ports": [{"id": id, "name": name(port), "light": driver.ident(port)} for id, port in driver.ports().items()], "speeds": sorted(driver.SPEEDS),
            "protocols": {protocol: most for protocol, (most, _) in driver.PROTOCOLS.items()}}


def serial_choose(strip, port, others, known):
    """See choose() of the driver."""
    from .backends import serial as driver
    return driver.choose(strip, port, others, known)


def serial_unchosen(strips):
    """The strips whose port has to be chosen again, by their place in the list, and which it could be. See unchosen() of the driver."""
    try:
        from .backends import serial as driver
    except ImportError:
        return [], []
    return driver.unchosen(strips) if strips else ([], [])


def serial_problem(strip):
    """What is wrong with the settings of a strip on a serial port, in words for the user, or ""."""
    from .backends import serial as driver
    try:
        driver.checked(strip)
    except ValueError as error:
        return str(error)
    return ""


def _functions(descriptors):
    return tuple(dict.fromkeys(name for path in descriptors for name in detect.functions(path.read_bytes())[0]))


def _recognized(number, folder):
    """The families that know this device by what it declares, the most particular first."""
    for name, match in matching():
        if number.startswith(match.get("vendor", "")) and any(setup.only(path.read_bytes(), match["usage"]) for path in folder.glob("*:*/*:*:*/report_descriptor")):
            if "serial" not in match or any(match["serial"] in path.read_text(errors="replace") for path in folder.glob("serial")):
                yield name


def report(number):
    """What a developer needs to support a device, as text that can be published: no serial number and no name of a user."""
    found = []
    for folder in sorted(USB.glob("*-*")):
        if ":" in folder.name or _text(folder / "idVendor") + ":" + _text(folder / "idProduct") != number:
            continue
        found.append({"id": number, "maker": _text(folder / "manufacturer"), "product": _text(folder / "product"), "release": _text(folder / "bcdDevice"),
                      "interfaces": [{"number": _text(part / "bInterfaceNumber"), "class": _text(part / "bInterfaceClass"),
                                      "protocol": _text(part / "bInterfaceProtocol"),
                                      "descriptors": [path.read_bytes().hex() for path in sorted(part.glob("*:*:*/report_descriptor"))]}
                                     for part in sorted(folder.glob("*:*"))]})
    return json.dumps({"board": _text(DMI / "board_name"), "system": sys.platform, "devices": found}, indent=1)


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
                           release=_text(folder / "bcdDevice"), functions=_functions(folder.glob("*:*/*:*:*/report_descriptor")),
                           recognized=tuple(_recognized(number, folder)))
    for folder in sorted(HID.glob("0005:*")):  # Bluetooth
        name = next(iter(sorted(folder.glob("input/input*/name"))), folder / "none")
        yield describe(folder.name[5:14].lower(), "Bluetooth", _text(name), functions=_functions(folder.glob("report_descriptor")))
    for folder in sorted(HID.glob("0018:*")):  # inside a laptop, on its I2C bus: only one with lights, as its touchpad is there too
        found = _functions(folder.glob("report_descriptor"))
        if families()["lamparray"]["function"] in found:
            name = re.search(r"^HID_NAME=(.*)$", (folder / "uevent").read_text(errors="replace"), re.M) if (folder / "uevent").exists() else None
            yield describe(folder.name[5:14].lower(), BUILT_IN, detect.shown(name[1]) if name else "", functions=found)
    from .backends import bus
    for product in bus.there():  # only what is on the list: no other card or module is named
        yield describe(product["id"], MEMORY if product["id"] == bus.MEMORY else CARD, **product["when"])


def places():
    """A snapshot for spotting connection changes."""
    if sys.platform == "win32":
        try:
            return frozenset((d.id, d.name, d.link) for d in detect._windows_hid())
        except (ImportError, OSError):
            return None
    return [path.name for folder in (USB, HID) for path in sorted(folder.glob("*"))]


def _windows_lamps():
    """The ids of the connected devices that Windows lists as HID LampArray."""
    try:
        import hid
        return {f"{entry['vendor_id']:04x}:{entry['product_id']:04x}" for entry in hid.enumerate()
                if entry.get("usage_page") == 0x59 and entry.get("usage") == 1}
    except (ImportError, OSError):
        return set()


def connected():
    """Every USB device but the computer's own root hubs, and every Bluetooth one that is a keyboard, mouse or the like.
    ponytail: on Windows only keyboards, mice and the like (detect.search)."""
    if sys.platform != "win32":
        found = _linux()
    else:
        lamps, function = _windows_lamps(), families()["lamparray"]["function"]
        releases = {number: release for number, _, release, _ in setup.interfaces()}
        knows = {}  # {number: the families that know it by what it declares}
        for name, match in matching():
            for number, *_ in setup.declared(**match):
                knows.setdefault(number, []).append(name)
        found = (describe(device.id, device.port, device.name, kind=device.kind.lower().replace("other", ""), release=releases.get(device.id, ""),
                          recognized=tuple(knows.get(device.id, ())), functions=(function,) if device.id in lamps else ()) for device in detect.search())
    return sorted(found, key=lambda device: (device.way == NOT_LIGHTING, device.way == NO_WAY, device.name.lower(), device.port))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--report"]:
        print(report(sys.argv[2].lower()))
        sys.exit()
    for device in connected():
        print(f"{device.id}  {device.name}\n           {device.maker}, {device.kind}: {', '.join(device.ways) or device.way}"
              + (f" ({device.note})" if device.note else ""))
