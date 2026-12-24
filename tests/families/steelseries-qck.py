"""What a SteelSeries QcK Prism Cloth should get, written from OpenRGB's SteelSeriesController (commit a4d6ce27):
SteelSeriesQCKMatController.cpp lines 51-100, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1516", "0100", 0, 2
OTHERS = [("1038:1146", "0100", 0), ("1038:1516", "0100", 1), ("1038:1516", "0100", 2), ("1038:1517", "0100", 0), ("1532:1516", "0100", 0)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 64, 0), ("o", 64, 0), ("f", 524, 0))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
KEEPS = True  # OpenRGB offers no saving, which does not show that nothing is stored
BASE = {1: 0x0E, 3: 2, 8: 0xFF, 9: 0x32, 0x0A: 0xC8, 0x0E: 1, 0x14: 0xFF, 0x15: 0x32, 0x16: 0xC8, 0x19: 1, 0x1A: 1, 0x1C: 1}
COLORS = [("f", bytes(BASE.get(i, 0) for i in range(525)), rgb_at(5, 12, range(2)))]  # at 5 and 0x11
frame, part, valid = family(COLORS, commit=[("o", pad(65, [0, 0x0D]))])
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white


def changed(at, byte):
    base = bytearray(COLORS[0][1])
    base[at] = byte
    return "f", bytes(base)


NEVER = [*spoiled(COLORS[0][:2]), changed(3, 3), changed(0x0E, 0), changed(0x1C, 2), changed(0x1D, 1), changed(1, 0x0C), ("o", pad(65, [0, 0x0D, 1])), ("o", pad(65, [0, 9])),
         ("o", pad(64, [0, 0x0D])), ("f", pad(65, [0, 0x0D]))]
