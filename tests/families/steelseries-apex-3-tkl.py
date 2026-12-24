"""What a SteelSeries Apex 3 TKL should get, written from OpenRGB's SteelSeriesController (commit a4d6ce27):
SteelSeriesApex8ZoneController.cpp lines 54-99 and its header, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1622", "0100", 1, 8
OTHERS = [("1038:1146", "0100", 0), ("1038:1622", "0100", 0), ("1038:1622", "0100", 2), ("1038:1623", "0100", 1), ("1532:1622", "0100", 1)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 64, 0), ("o", 64, 0))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
MARK = 3  # bytes in front of the first color
CLOSING = [("o", pad(65, [0, 0x22, 0xFF]))]  # Rainbow Wave, which it shows after power-on
COLORS = [("o", pad(65, [0, 0x21, 0xFF]), rgb_at(3, 3, range(8)))]
frame, part, valid = family(COLORS, also=CLOSING)
NEVER = [*spoiled(COLORS[0][:2]), ("o", pad(65, [0, 0x23, 16])), ("o", pad(65, [0, 0xA3])), ("o", pad(65, [0, 0x90])), ("o", pad(65, [0, 0x6C, 0, 1, 1])),
         ("o", pad(65, [0, 0x21, 0x7F])), ("o", pad(65, [0, 0x22, 0x07])), ("o", pad(65, bytes([0, 0x21, 0xFF]) + bytes(24) + b"\1"))]  # brightness, questions, a ninth light
