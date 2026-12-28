"""What sits inside this computer and may have lights that no USB device stands for: graphics cards and memory modules, on Linux.

    python3 -m v4.devices.inside    # the memory modules, in words

Only files in /sys are read, which need no rights. A graphics card's four PCI numbers are kept by Linux. What a memory module says of itself is in its
settings chip: Linux' own drivers ee1004 (DDR4) and spd5118 (DDR5) read that, and show it as a file. Nothing here opens the bus. The chip also holds a
serial number, which is never kept or shown: see modules().
Sources: Linux v7.4, drivers/nvmem/ee1004.c and drivers/hwmon/spd5118.c; the places in the chip from JEDEC 21-C, annex L (DDR4), and JESD400-5 (DDR5),
as liquidctl 292dc561 (driver/ddr4.py:75-118) and OpenRGB a4d6ce2 (SPDAccessor/) read them.
"""
import os
import re
from functools import lru_cache
from pathlib import Path

PCI = Path(os.environ.get("V4_PCI") or "/sys/bus/pci/devices")  # the variables are for tests
MODULES = Path(os.environ.get("V4_MODULES") or "/sys/bus/i2c/devices")
# Driver in Linux: what byte 2 has to be, the name of that memory, where its maker and its part number are
CHIPS = {"ee1004": (0x0C, "DDR4", 320, (329, 349)), "spd5118": (0x12, "DDR5", 512, (521, 551))}
# JEDEC JEP106: how many times 7F comes before the number, and the number. Those that liquidctl and OpenRGB name
MAKERS = {(0, 0x2C): "Micron", (0, 0xAD): "SK Hynix", (0, 0xCE): "Samsung", (1, 0x98): "Kingston", (2, 0x9E): "Corsair", (4, 0xCD): "G.Skill",
          (4, 0xEF): "Team Group", (5, 0x02): "Patriot", (5, 0x9B): "Crucial"}


def _text(path):
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


@lru_cache(maxsize=None)  # ponytail: a card that is plugged in while the app runs is seen at its next start
def cards():
    """[(maker:model of the card, vendor:device of its chip), ...] of what is on the PCI bus: "1043:85d8", "10de:1c81"."""
    found = []
    for folder in sorted(PCI.glob("*")):
        numbers = [_text(folder / name).removeprefix("0x") for name in ("subsystem_vendor", "subsystem_device", "vendor", "device")]
        if all(re.fullmatch("[0-9a-f]{4}", number) for number in numbers):
            found.append((":".join(numbers[:2]), ":".join(numbers[2:])))
    return found


def _read(file, first, end):
    """These bytes, or b"" if Linux can't read them: some boards don't let it read the upper part of a DDR5 module."""
    try:
        with open(file, "rb", buffering=0) as chip:
            chip.seek(first)
            data = chip.read(end - first)
    except OSError:
        return b""
    return data if len(data) == end - first else b""


@lru_cache(maxsize=None)  # modules stay where they are while the computer runs, and each look makes Linux ask the chips
def modules():
    """[{"slot", "type", "maker", "part"}, ...] of the memory modules whose settings chip Linux shows. "slot" is the number on the bus, 0 to 7, and not what
    is printed on the board. "maker" and "part" are "" if they can't be read. Only the bytes named above are read, so never the serial number between them."""
    found = []
    for folder in sorted(MODULES.glob("*-005[0-7]")):
        chip = CHIPS.get(_text(folder / "name"))
        if not chip:
            continue
        type_, name, maker, part = chip
        if _read(folder / "eeprom", 2, 3) != bytes((type_,)):
            continue
        code = _read(folder / "eeprom", maker, maker + 2)
        text = _read(folder / "eeprom", *part).decode("ascii", "replace")
        found.append({"slot": int(folder.name[-1]), "type": name, "maker": MAKERS.get((code[0] & 0x7F, code[1]), "") if code else "",
                      "part": " ".join("".join(c if c.isascii() and c.isprintable() else " " for c in text).split())})
    return found


def told():
    """The memory modules in words, one line each."""
    return [f"Memory module {one['slot'] + 1}: {' '.join(filter(None, (one['maker'] or 'maker not known,', one['part'] or 'part number not readable')))}, {one['type']}"
            for one in modules()]


if __name__ == "__main__":
    print("\n".join(told()) or "Linux shows no memory modules here. That needs its driver ee1004 (DDR4) or spd5118 (DDR5), and some boards don't allow it.")
