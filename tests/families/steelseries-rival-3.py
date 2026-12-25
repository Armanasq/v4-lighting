"""What a SteelSeries Rival 3 should get, written from OpenRGB's SteelSeriesController (commit a4d6ce27):
SteelSeriesRival3Controller.cpp lines 25-77, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:184c", "0100", 3, 4
OTHERS = [("1038:1146", "0100", 0), ("1038:184c", "0100", 0), ("1038:184c", "0100", 1), ("1038:184b", "0100", 3), ("1532:184c", "0100", 3)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 64, 0), ("o", 64, 0))  # made up
ANSWERS, OPENING, VERSION = ["o 001000 2101"], [("o", bytes([0, 0x10, 0]))], 0  # its version, asked before anything else: OpenRGB GetFirmwareVersion, rivalcfg firmware_version
GAP, FPS = 2, 25  # chosen by this project
COLORS = [("o", bytes([0, 5, 0, zone, 0, 0, 0, 100]), rgb_at(4, 3, [zone - 1])) for zone in (1, 2, 3, 4)]  # front, middle, rear, logo; full brightness
frame, part, valid = family(COLORS, [("o", bytes([0, 6, 0, 4]))], also=OPENING)  # its Direct effect
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), ("o", pad(10, [0, 9])), ("o", bytes([0, 9, 0])), ("o", bytes([0, 6, 0, 0])), ("o", bytes([0, 6, 0, 3])), ("o", pad(8, [0, 0x0B, 0, 1, 1, 8])),
         ("o", bytes([0, 4, 0, 1])), ("o", pad(8, [0, 7])), ("o", bytes([0, 5, 0, 5, 9, 9, 9, 100])), ("o", bytes([0, 5, 0, 0, 9, 9, 9, 100])), ("o", bytes([0, 5, 0, 1, 9, 9, 9, 50]))]
# save, two other effects, sensitivity, polling rate, buttons, a zone 5 and 0, half the brightness
