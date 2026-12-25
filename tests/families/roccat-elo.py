"""What a Roccat Elo 7.1 USB should get, written from OpenRGB (commit a4d6ce27) and not from the driver: RoccatController/RoccatEloController/
RoccatEloController.cpp SendInit lines 54-82, SendDirect 84-97; its .h 18-20: report FF, 16 bytes; RoccatControllerDetect.cpp 71, 458: interface 3, page C usage 1.

Left out by this project: the black color and the first opening report once more, at the end of SendInit (74-81). The opening goes before each whole frame.
By hand, light 11 22 33: FF 01, FF 02, FF 03 00 01, then FF 04 00 00 11 22 33, each up to 16 bytes with zeros.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1e7d:3a34", "0100", 3, 1
SIZES = ("o", 15, 0xFF), ("i", 15, 0xFF)
DESCRIPTOR = descriptor(0x0C, 1, *SIZES)
OTHERS = [*((ID, RELEASE, n) for n in (0, 1, 2, 4)), *((number, RELEASE, 3) for number in ("1e7d:3a33", "1e7d:3a35", "1e7d:3a37", "10f5:3a34")),
          *((ID, RELEASE, 3, {"descriptor": wrong}) for wrong in (
              descriptor(0xFF01, 1, *SIZES), descriptor(0x0C, 2, *SIZES), descriptor(0x0C, 1, ("o", 14, 0xFF)), descriptor(0x0C, 1, ("o", 16, 0xFF)), descriptor(0x0C, 1, ("o", 63, 0xFF)),
              descriptor(0x0C, 1, ("f", 15, 0xFF)), descriptor(0x0C, 1, ("o", 15, 0xFE))))]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 20  # chosen by this project
MARK = 2
ONCE = True  # never repeated


def out(*start):
    return "o", pad(16, start)


FIRST = [out(0xFF, 1), out(0xFF, 2), out(0xFF, 3, 0, 1)]
COLORS = [(*out(0xFF, 4), rgb_at(4, 3, [0]))]
frame, part, valid = family(COLORS, FIRST)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: a soft white stays
HAND = [("o", bytes.fromhex(start) + bytes(16 - len(start) // 2)) for start in ("ff01", "ff02", "ff030001", "ff040000112233")]
assert frame(bytes([0x11, 0x22, 0x33])) == HAND
PICTURES = [(bytes([0x11, 0x22, 0x33]), HAND[3:])]
NEVER = [*spoiled(COLORS[0][:2]), *(report for first in FIRST for report in spoiled(first)), out(0xFF), out(0xFF, 3), out(0xFF, 3, 1), out(0xFF, 3, 0, 0, 1), out(0xFF, 3, 0, 2), out(0xFF, 5),
         out(0xFF, 6), out(0xFF, 1, 0, 1), out(0xFF, 2, 0, 1), out(0xFF, 4, 1, 0, 9, 9, 9), out(0xFF, 4, 0, 1, 9, 9, 9), out(0xFF, 4, 0, 0, 9, 9, 9, 9), out(0xFF, 4, *bytes(13), 1)]
# other switches, bytes around the color, a light too many
KEEPS = "unknown"  # no source shows that it is not stored
