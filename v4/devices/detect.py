"""Finds the connected keyboards, mice, mousepads and light controllers.

It only reads what the system already knows about them and never sends anything to a device,
so it is safe with hardware the app does not support. What a device says about itself is kept
apart from what lists say about its model: see `facts` and published().
"""
import functools
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from ..system import setup
from .products import products

# USB id: kind, model number, lights. From the product list: the devices report neither the model number nor, in a way
# read so far, their lights.
MODELS = {number: (found[0]["kind"].capitalize(), found[0]["model"], found[0]["lights"]) for number, found in products().items()
          if len(found) == 1 and "model" in found[0]}
KINDS = (("Mousepad", r"mouse ?(pad|mat)|goliathus|firefly|strider"), ("Headset", r"headset|headphone|kraken|blackshark"),
         ("Keyboard", r"keyboard|blackwidow|huntsman"), ("Mouse", r"mouse"))
USB_IDS = Path("/usr/share/hwdata/usb.ids"), Path("/usr/share/misc/usb.ids"), Path("/var/lib/usbutils/usb.ids")
# What a device can declare in its HID report descriptor: (usage page, usage), from the HID Usage Tables.
FUNCTIONS = {(1, 2): "mouse", (1, 6): "keyboard", (1, 0x80): "power keys", (12, 1): "media keys",
             (0x59, 1): "map of its lights (HID LampArray)"}
LAYOUTS = {1: "US", 2: "Greek", 3: "German", 4: "French", 5: "Russian", 6: "UK", 7: "Nordic", 0x0A: "Turkish", 0x0C: "Japanese",
           0x0F: "Swiss", 0x10: "Spanish", 0x11: "Italian", 0x12: "Portuguese", 0x81: "US for Mac"}  # OpenRazer's layout_ids
BOOT = {"1": "Keyboard", "2": "Mouse"}  # USB's own code for what a device types or points with
NAMELESS = "Unnamed device"


@dataclass(frozen=True)
class Found:
    id: str    # vendor:product
    port: str  # tells two devices of the same model apart
    name: str
    kind: str
    link: str  # USB or Bluetooth
    serial: str = ""
    facts: tuple = ()  # ((name, value), ...) from the device's USB and HID descriptors


def functions(descriptor):
    """What a HID report descriptor declares: ([function, ...], number of mouse buttons)."""
    found, buttons, page, usages, depth, last, place, count, top = [], 0, 0, [], 0, 0, 0, 0, None
    while place < len(descriptor):
        head = descriptor[place]
        if head == 0xFE:  # a long item; none are defined
            place += 3 + (descriptor[place + 1] if place + 1 < len(descriptor) else 0)
            continue
        size = (0, 1, 2, 4)[head & 3]
        value, kind = int.from_bytes(descriptor[place + 1:place + 1 + size], "little"), head & 0xFC
        place += 1 + size
        if kind == 0x04:
            page = value
        elif kind == 0x94:
            count = value
        elif kind == 0x08:
            usages.append((value >> 16, value & 0xFFFF) if size == 4 else (page, value))
        elif kind == 0x28:
            last = value
        elif kind == 0xA0:
            if depth == 0 and usages:
                top = usages[-1]
                name = FUNCTIONS.get(top, "the maker's own channel" if top[0] >= 0xFF00 else None)
                found += [name] if name and name not in found else []
            depth += 1
        elif kind == 0xC0:
            depth -= 1
        elif kind == 0x80 and page == 9 and top == (1, 2) and not value & 1:
            buttons += min(count, last or count)
        if kind in (0x80, 0x90, 0xA0, 0xB0, 0xC0):  # these use up what was said about usages
            usages, last = [], 0
    return found, buttons


@functools.lru_cache(64)  # the list has 25,000 lines, and the page of a device asks at every change
def _owner(vendor):
    """Whose USB number this is by the public list, or None."""
    for path in USB_IDS:
        try:
            with open(path, encoding="utf-8", errors="replace") as file:
                return next((line[4:].strip() for line in file if line.lower().startswith(vendor + " ")), None)
        except OSError:
            continue
    return None


def published(number):
    """((name, value, source), ...) about a model, from lists. Nothing of this was read from the device."""
    if number in MODELS:
        yield "Model number", MODELS[number][1], "a list in this app"
        yield "Lights", MODELS[number][2], "OpenRazer and OpenRGB"
    name = _owner(number[:4])
    if name:
        yield "USB number belongs to", name, "the public USB id list"


def shown(name):
    """Names come from the device, so they are cut to something that can be shown."""
    name = re.sub(r"\s+", " ", "".join(c if c.isprintable() else " " for c in name)).strip()[:60]
    return re.sub(r"^(\S+) (?=\1 )", "", name) or NAMELESS  # "Razer Razer BlackWidow V4"


def _describe(number, port, name, link, boot, serial="", facts=()):
    name = shown(name)
    kind = MODELS[number][0] if number in MODELS else next(
        (kind for kind, words in KINDS if re.search(words, name, re.I)), BOOT.get(boot, "Other"))
    return Found(number, port, name, kind, link, serial if re.fullmatch(r"(?=.*[1-9A-Za-z])[\w.-]{4,64}", serial) else "", tuple(facts))


def _usb_facts(interface, descriptors):
    """What the USB device that has this interface folder tells about itself. Lines it does not give are left out."""
    def text(name):
        try:
            return "".join(c for c in (interface.parent / name).read_text(errors="replace").strip() if c.isprintable())[:60]
        except OSError:
            return ""
    release, speed = text("bcdDevice"), text("speed")
    found, buttons = [], 0
    for descriptor in descriptors:
        more, count = functions(descriptor)
        found += [name for name in more if name not in found]
        buttons = max(buttons, count)
    names = [f"{name} with {buttons} buttons" if name == "mouse" and buttons else name for name in found]
    facts = (("Maker", text("manufacturer")), ("Product", text("product")),
             ("Device release", f"{int(release[:2])}.{release[2:]}" if re.fullmatch(r"\d{4}", release) else ""),
             ("Works as", ", ".join(names)), ("Connection", speed and f"{speed} Mbit/s"),
             ("Power it may draw", re.sub(r"(?=mA)", " ", text("bMaxPower"))), ("USB interfaces", text("bNumInterfaces")))
    return tuple((name, value) for name, value in facts if value)


def _linux():
    groups = {}
    for entry in setup.HIDRAW.glob("hidraw*"):
        try:
            facts = dict(line.split("=", 1) for line in (entry / "device/uevent").read_text(errors="replace").splitlines()
                         if "=" in line)
            bus, vendor, product = (int(part, 16) for part in facts["HID_ID"].split(":"))
        except (OSError, KeyError, ValueError):
            continue  # unplugged just now
        if bus not in (3, 5):
            continue  # parts of the computer itself, such as its touchpad
        port, _, interface = facts.get("HID_PHYS", entry.name).partition("/input")
        try:
            boot = str(int(((entry / "device").resolve().parent / "bInterfaceProtocol").read_text(), 16))
        except (OSError, ValueError):
            boot = ""
        try:
            descriptor = (entry / "device/report_descriptor").read_bytes()
        except OSError:
            descriptor = b""
        serial = facts.get("HID_UNIQ", "") if bus == 3 else ""  # over Bluetooth this is its address
        groups.setdefault((f"{vendor:04x}:{product:04x}", port, "USB" if bus == 3 else "Bluetooth"), []).append(
            (interface, facts.get("HID_NAME", ""), boot, serial, (entry / "device").resolve().parent, descriptor))
    for (number, port, link), parts in groups.items():
        parts.sort()
        _, name, boot, serial, folder, _ = parts[0]  # the first interface says what the device mainly is
        yield _describe(number, port, name, link, boot, serial, _usb_facts(folder, [part[-1] for part in parts]))


POWERSHELL = r"""[Console]::OutputEncoding = [Text.Encoding]::UTF8
$found = Get-PnpDevice -PresentOnly | Where-Object InstanceId -match '^(USB|HID)\\VID_' | ForEach-Object {
  @{ id = $_.InstanceId; class = $_.Class
     name = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_BusReportedDeviceDesc).Data } }
ConvertTo-Json @($found)"""


def _windows(text):
    """From the JSON that POWERSHELL prints. ponytail: two of one model show as one, as HID entries don't name their port."""
    names, boots, serials = {}, {}, {}
    for item in json.loads(text or "[]"):
        match = re.match(r"(USB|HID)\\VID_(\w{4})&PID_(\w{4})([^\\]*)\\(.*)", item["id"], re.I)
        if not match:
            continue
        number = f"{match[2]}:{match[3]}".lower()
        if match[1].upper() == "HID":
            boots.setdefault(number, set()).add({"Keyboard": "1", "Mouse": "2"}.get(item["class"], ""))
        elif not match[4]:  # the device itself, not one of its interfaces
            names[number] = item["name"] or ""
            serials[number] = "" if "&" in match[5] else match[5]  # Windows makes up one with "&" when there is none
    for number, boot in boots.items():  # a mouse with macro keys counts as a mouse
        yield _describe(number, "", names.get(number, ""), "USB", "2" if "2" in boot else max(boot), serials.get(number, ""))


def _windows_hid():
    import hid

    known = {}
    for entry in hid.enumerate():
        bus = entry.get("bus_type")
        if bus in (0, 3, 4) and entry.get("usage_page") != 0x59:
            continue  # Filter virtual HID and built-in input collections unless they declare lighting.
        number = f"{entry['vendor_id']:04x}:{entry['product_id']:04x}"
        name, boot, link = known.get(number, ("", "", "USB"))
        if entry.get("usage_page") == 1:
            boot = max(boot, {2: "2", 6: "1"}.get(entry.get("usage"), ""))
        if entry.get("bus_type") == 2:
            link = "Bluetooth"
        known[number] = name or str(entry.get("product_string") or ""), boot, link
    if "1038:113a" in known:
        known.pop("1038:2054", None)  # SteelSeries' virtual input device accompanying the laptop KLC.
    return [_describe(number, "", name, link, boot) for number, (name, boot, link) in known.items()]


def search():
    """Every connected device, those V4 Lighting can light first."""
    if sys.platform == "win32":
        try:
            found = _windows_hid()
        except (ImportError, OSError):
            output = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", POWERSHELL], timeout=30, check=True,
                                    capture_output=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW).stdout
            found = _windows(output)
    else:
        found = _linux()
    return sorted(found, key=lambda d: (d.id not in MODELS, d.kind == "Other", d.name.lower(), d.port))
