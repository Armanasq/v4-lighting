"""What a Roccat Kone Pro should get, written from OpenRGB (commit a4d6ce27),
RoccatController/RoccatKoneProController/RoccatKoneProController.cpp lines 53-155, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1e7d:2c88", "0100", 3, 2
OTHERS = [("1e7d:2c88", "0100", 0), ("1e7d:2c88", "0100", 1), ("1e7d:2c89", "0100", 3), ("1532:2c88", "0100", 3)]
DESCRIPTOR = descriptor(0xFF01, 1, ("f", 68, 6), ("f", 10, 0x0D), ("f", 5, 0x0E))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
MARK = 2  # bytes in front of the first color
FIRST = [("f", bytes([0x0E, 6, 1, 1, 0, 255]))]  # direct lighting on
CLOSING = [("f", bytes([0x0E, 6, 1, 0, 0, 255]))]  # and off
COLORS = [("f", pad(11, [0x0D, 0x0B]), rgb_at(2, 3, range(2)))]
frame, part, valid = family(COLORS, FIRST, also=CLOSING)
NEVER = [*spoiled(COLORS[0][:2]), ("f", pad(0x45, [6, 0x45, 0, 6, 6, 0x1F])), ("f", COLORS[0][1][:8] + b"\1" + bytes(2)), ("f", pad(11, [0x0D, 0x0A])),
         ("f", bytes([0x0E, 6, 1, 2, 0, 255])), ("f", bytes([0x0E, 6, 2, 1, 0, 255])), ("f", bytes([0x0E, 6, 1, 1, 0])), ("f", bytes([0, 0x0E, 6, 1, 1, 0, 255]))]
# stored settings, a light too many, a wrong length byte, other switches and report numbers
