"""What a Roccat Burst Core should get, written from OpenRGB (commit a4d6ce27),
RoccatController/RoccatBurstController/RoccatBurstController.cpp lines 53-152, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1e7d:2de6", "0100", 3, 1
OTHERS = [("1e7d:2de6", "0100", 0), ("1e7d:2de6", "0100", 1), ("1e7d:2de7", "0100", 3), ("1532:2de6", "0100", 3)]
DESCRIPTOR = descriptor(0xFF01, 1, ("f", 62, 6), ("f", 10, 0x0D), ("f", 5, 0x0E))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
MARK = 2  # bytes in front of the first color
FIRST = [("f", bytes([0x0E, 6, 1, 1, 0, 255]))]  # direct lighting on
CLOSING = [("f", bytes([0x0E, 6, 1, 0, 0, 255]))]  # and off
COLORS = [("f", pad(11, [0x0D, 0x0B]), rgb_at(2, 3, range(1)))]
frame, part, valid = family(COLORS, FIRST, also=CLOSING)
NEVER = [*spoiled(COLORS[0][:2]), ("f", pad(0x3f, [6, 0x3f, 0, 6, 6, 0x1F])), ("f", COLORS[0][1][:5] + b"\1" + bytes(5)), ("f", pad(11, [0x0D, 0x0A])),
         ("f", bytes([0x0E, 6, 1, 2, 0, 255])), ("f", bytes([0x0E, 6, 2, 1, 0, 255])), ("f", bytes([0x0E, 6, 1, 1, 0])), ("f", bytes([0, 0x0E, 6, 1, 1, 0, 255]))]
# stored settings, a light too many, a wrong length byte, other switches and report numbers
