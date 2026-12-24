"""Finds the connected keyboards, mice, mousepads and light controllers.

It only reads what the system already knows about them and never sends anything to a device,
so it is safe with hardware the app does not support.
"""
import json
import re
import subprocess
import sys
from dataclasses import dataclass

from ..system import setup

# USB id: kind, Razer's model number, lights. The devices V4 Lighting can light.
MODELS = {
    "1532:0287": ("Keyboard", "RZ03-0469", "a light in every key, a light bar on each side"),
    "1532:0c02": ("Mousepad", "RZ02-0250", "one light zone around the edge"),
}
KINDS = (("Mousepad", r"mouse ?(pad|mat)|goliathus|firefly|strider"), ("Headset", r"headset|headphone|kraken|blackshark"),
         ("Keyboard", r"keyboard|blackwidow|huntsman"), ("Mouse", r"mouse"))
BOOT = {"1": "Keyboard", "2": "Mouse"}  # USB's own code for what a device types or points with


@dataclass(frozen=True)
class Found:
    id: str    # vendor:product
    port: str  # tells two devices of the same model apart
    name: str
    kind: str
    link: str  # USB or Bluetooth
    serial: str = ""


def _describe(number, port, name, link, boot, serial=""):
    """Names come from the device, so they are cut to something that can be shown."""
    name = re.sub(r"\s+", " ", "".join(c if c.isprintable() else " " for c in name)).strip()[:60]
    name = re.sub(r"^(\S+) (?=\1 )", "", name) or "Unnamed device"  # "Razer Razer BlackWidow V4"
    kind = MODELS[number][0] if number in MODELS else next(
        (kind for kind, words in KINDS if re.search(words, name, re.I)), BOOT.get(boot, "Other"))
    return Found(number, port, name, kind, link, serial if re.fullmatch(r"(?=.*[1-9A-Za-z])[\w.-]{4,64}", serial) else "")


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
        serial = facts.get("HID_UNIQ", "") if bus == 3 else ""  # over Bluetooth this is its address
        groups.setdefault((f"{vendor:04x}:{product:04x}", port, "USB" if bus == 3 else "Bluetooth"), []).append(
            (interface, facts.get("HID_NAME", ""), boot, serial))
    for (number, port, link), parts in groups.items():
        _, name, boot, serial = min(parts)  # the first interface says what the device mainly is
        yield _describe(number, port, name, link, boot, serial)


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


def search():
    """Every connected device, those V4 Lighting can light first."""
    if sys.platform == "win32":
        output = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", POWERSHELL], timeout=30, check=True,
                                capture_output=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW).stdout
        found = _windows(output)
    else:
        found = _linux()
    return sorted(found, key=lambda d: (d.id not in MODELS, d.kind == "Other", d.name.lower(), d.port))
