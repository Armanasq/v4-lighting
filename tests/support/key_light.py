"""Builds native/key_light.c for the checks: as setup-root.sh does it, but for simulated devices, and so that the app starts it without pkexec."""
import subprocess
from pathlib import Path

NATIVE = Path(__file__).resolve().parents[2] / "v4/native"
CALLS = "open", "lights", "place", "version", "frame", "release", "close"


def endpoints(vendor, product, interface, reports, size, more=()):
    """The descriptors of a USB device with one HID interface. `reports`: the address of its endpoint, or None. `more` are other bytes for some places."""
    ends = b"" if reports is None else bytes([7, 5, reports, 3, 8, 0, 1])
    parts = bytes([9, 4, interface, 0, bool(ends), 3, 0, 0, 0]) + bytes([9, 0x21, 0x11, 1, 0, 1, 0x22, *size.to_bytes(2, "little")]) + ends
    found = bytearray(bytes([18, 1, 0, 2, 0, 0, 0, 64, *vendor.to_bytes(2, "little"), *product.to_bytes(2, "little"), 0, 1, 0, 0, 0, 1])
                      + bytes([9, 2, *(9 + len(parts)).to_bytes(2, "little"), 1, 1, 0, 0x80, 50]) + parts)
    for place, value in dict(more).items():
        found[place] = value
    return bytes(found)


def build(folder, hid, *flags, native=NATIVE, files=64, seen=None):
    """The program for the devices in `hid`, a folder as families_check.device() fills it. Returns its path. The simulated devices are
    files, so it may open some; with files=1 it is as root has it. `seen`: what that folder is called where the program runs."""
    from v4.system import setup
    common = ["cc", "-std=gnu11", "-O1", "-Wall", "-Wextra", "-Werror", *flags]
    objects = [folder / f"{driver}.o" for driver in setup.HELPED]
    for driver, path in zip(setup.HELPED, objects):
        subprocess.run([*common, "-DHL_KEYS", *(f"-Dhl_{call}={driver}_hl_{call}" for call in CALLS), "-c", "-o", path, native / f"{driver}.c"], check=True)
    seen = seen or hid
    places = {"HIDRAWS": seen, "DEVICES": f"{seen}/usb", "HID_FILE": f"{seen}/%s/node", "USB_FILE": f"{seen}/bus%d/hidraw%d/node"}
    subprocess.run([*common, f"-DFILES={files}", *(f'-D{name}="{place}"' for name, place in places.items()), "-o", folder / "key-light", native / "key_light.c", *objects, "-pthread"], check=True)
    return folder / "key-light"
