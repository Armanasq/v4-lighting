"""What a Roccat Kone Aimo should get, written from OpenRGB (commit a4d6ce27),
RoccatController/RoccatKoneAimoController/RoccatKoneAimoController.cpp lines 16-112, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1e7d:2e27", "0100", 0, 11
OTHERS = [("1e7d:2e27", "0100", 1), ("1e7d:2e27", "0100", 2), ("1e7d:2e28", "0100", 0), ("1532:2e27", "0100", 0)]
DESCRIPTOR = descriptor(0x0B, 0, ("f", 2, 4), ("f", 45, 0x0D), ("f", 5, 0x0E))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
KEEPS = "unknown"  # no source shows that it is not stored
MARK = 2  # bytes in front of the first color
FIRST = [("f", bytes([0x0E, 6, 1, 1, 0, 255]))]  # direct lighting on
COLORS = [("f", pad(46, [0x0D, 0x2E]), rgb_at(2, 4, range(11)))]  # wheel, left strip 4, right strip 4, lower left, lower right
frame, part, valid = family(COLORS, FIRST)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), ("f", pad(46, [0x0D, 0x2E, 9, 9, 9, 1])), ("f", pad(46, [0x0D, 0x2D])), ("f", bytes([4, 0, 0x80])), ("f", bytes([0x0E, 6, 1, 0, 0, 255])),
         ("f", bytes([0x0E, 6, 1, 2, 0, 255])), ("f", bytes([0x0E, 6, 2, 1, 0, 255])), ("f", bytes([0x0E, 6, 1, 1, 0])), ("f", bytes([0, 0x0E, 6, 1, 1, 0, 255]))]
# a byte that is always 0, a wrong length byte, the profile to read, other switches and report numbers
