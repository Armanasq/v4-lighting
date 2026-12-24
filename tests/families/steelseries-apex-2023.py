"""What a SteelSeries Apex Pro TKL 2023 (generation 2 in the source) should get,
written from OpenRGB's SteelSeriesController (commit a4d6ce27): SteelSeriesApexController/SteelSeriesApexController.cpp lines 20-275 and
SteelSeriesApexBaseController.h lines 20-65, and not from the driver.
The source gives the lights back with 0x3B here, although the list of its numbers calls 0x41 the new one: followed."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1628", "0100", 1, GRID
OTHERS = [("1038:1146", "0100", 0), ("1038:1628", "0100", 0), ("1038:1628", "0100", 3), ("1038:1629", "0100", 1), ("1532:1628", "0100", 1)]
# The real one of an Apex 7 TKL: 642 bytes feature, 64 in and out.
DESCRIPTOR = bytes.fromhex("06c0ff0901a10106c1ff09f0150026ff0075089540810209f1150026ff0075089540910209f2150026ff007508968202b102c0")
ANSWERS, OPENING, VERSION = [], [], 0
CLOSING = [("o", pad(65, [0, 0x3B]))]  # back to the effect in the keyboard
GAP, FPS = 1, 25  # chosen by this project
CHANGED = 4 * 22 + 1  # left Shift: the grid has cells without a key, where nothing would change
KEYS = [*range(0x04, 0x31), *range(0x32, 0x53), 0x64, *range(0xE0, 0xE8), 0xF0, 0x31, *range(0x87, 0x8C), *range(0x53, 0x64), 0xFB]


def colors(number, length=643, count=112):
    base = bytearray(pad(length, [0, number, count]))
    base[3:3 + 4 * 112:4] = bytes(KEYS)
    return "f", bytes(base), rgb_at(4, 4, cells(KEYS))


FIRST = []
frame, part, valid = family([colors(0x40)], FIRST, also=CLOSING)
NEVER = [*spoiled(colors(0x40)[:2]), colors(0x3A)[:2], colors(0x61)[:2], colors(0x40, 513)[:2], colors(0x40, count=113)[:2],
         ("o", pad(65, [0, 0x41])), ("o", pad(65, [0, 0x23, 10])), ("o", pad(65, [0, 0xA3])), ("o", pad(65, [0, 0xFF])),
         ("f", pad(65, [0, 0x89, 1])), ("o", pad(65, [0, 0xF5]))]  # others' ways back, brightness, serial number, profile, region
