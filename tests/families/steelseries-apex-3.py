"""What a SteelSeries Apex 3 should get, written from OpenRGB's SteelSeriesController (commit a4d6ce27):
SteelSeriesApexTZoneController.cpp lines 45-80 and its header, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:161a", "0100", 3, 10
OTHERS = [("1038:1146", "0100", 0), ("1038:161a", "0100", 0), ("1038:161a", "0100", 1), ("1038:161b", "0100", 3), ("1532:161a", "0100", 3)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 32, 0), ("o", 32, 0))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
BLIND = True  # OpenRGB reads nothing from it and tells no page
GAP, FPS = 2, 10  # chosen by this project: with OpenRGB it stops for some after minutes (issues 3494 and 2346)
MARK = 3  # bytes in front of the first color
COLORS = [("o", pad(33, [0, 0x0B, 0]), rgb_at(3, 3, range(10)))]
frame, part, valid = family(COLORS, [("o", pad(33, [0, 0x0A, 0, 100]))])  # brightness at its maximum
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), ("o", pad(33, [0, 6, 0, 8])), ("o", pad(33, [0, 9])), ("o", pad(33, [0, 0x0A, 0, 101])), ("o", pad(33, [0, 0x0A, 0, 50])),
         ("o", pad(33, [0, 0x0B, 1])), ("o", pad(65, [0, 0x21, 0xFF])), ("o", pad(65, [0, 0x0A, 0, 100]))]
# save (two reports), other brightness, another zone byte, its sister's colors, too long
