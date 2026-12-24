"""What a SteelSeries Apex 9 TKL should get,
written from OpenRGB's SteelSeriesController (commit a4d6ce27): SteelSeriesApexController/SteelSeriesApexController.cpp lines 20-275 and
SteelSeriesApexBaseController.h lines 20-65, and not from the driver.
Its question is in SteelSeriesApexBaseController.cpp lines 100-145."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1634", "0119", 1, GRID
OTHERS = [("1038:1146", "0119", 0), ("1038:1634", "0119", 0), ("1038:1634", "0119", 3), ("1038:1635", "0119", 1), ("1532:1634", "0119", 1)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 64, 0), ("o", 64, 0), ("f", 512, 0))  # made up
VERSION = 0x0113  # 1.19: from 1.19.7 on it speaks the protocol of generation 3
ANSWERS = ["o 0090 " + pad(64, b"\x90" + b"1.19.7").hex()]
OPENING = [("o", pad(65, [0, 0x90]))]
CLOSING = [("o", pad(65, [0, 0x41]))]
OLDER = [("o", pad(65, [0, 0x3B]))]  # the way back before 1.19.7, where nothing comes before the colors
GAP, FPS = 1, 25  # chosen by this project
CHANGED = 4 * 22 + 1  # left Shift: the grid has cells without a key, where nothing would change
KEYS = [*range(0x04, 0x31), *range(0x32, 0x53), 0x64, *range(0xE0, 0xE8), 0xF0, 0x31, *range(0x87, 0x8C), *range(0x53, 0x64), 0xFB]


def colors(number, length=513, count=112):
    base = bytearray(pad(length, [0, number, count]))
    base[3:3 + 4 * 112:4] = bytes(KEYS)
    return "f", bytes(base), rgb_at(4, 4, cells(KEYS))


frame, part, valid = family([colors(0x40)], [("f", pad(65, [0, 0x4B]))], also=OPENING + CLOSING + OLDER)
NEVER = [*spoiled(colors(0x40)[:2]), colors(0x3A)[:2], colors(0x61)[:2], colors(0x40, 643)[:2], colors(0x40, count=113)[:2], ("o", pad(65, [0, 0x90, 1])),
         ("o", pad(65, [0, 0x23, 10])), ("o", pad(65, [0, 0xA3])), ("o", pad(65, [0, 0xFF])), ("f", pad(65, [0, 0x89, 1])), ("o", pad(65, [0, 0xF5]))]
