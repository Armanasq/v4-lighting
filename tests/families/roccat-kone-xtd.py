"""What a Roccat Kone XTD should get, written from OpenRGB (commit a4d6ce27),
RoccatController/RoccatKoneXTDController/RoccatKoneXTDController.cpp lines 158-255 and its header, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1e7d:2e22", "0100", 0, 4
OTHERS = [("1e7d:2e22", "0100", 1), ("1e7d:2e22", "0100", 2), ("1e7d:2e23", "0100", 0), ("1532:2e22", "0100", 0)]
DESCRIPTOR = descriptor(0x0B, 0, ("f", 2, 4), ("f", 42, 6), ("f", 15, 0x10))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
CLOSING = [("f", pad(16, [0x10, 0x10, 0, 255]))]  # back to the lighting of its profile
COLORS = [("f", pad(16, [0x10, 0x10, 2, 1]), rgb_at(4, 3, range(4)))]
frame, part, valid = family(COLORS, also=CLOSING)
NEVER = [*spoiled(COLORS[0][:2]), ("f", pad(43, [6, 0x2B])), ("f", bytes([4, 0, 0x80])), ("f", bytes([4, 0, 0x90])), ("f", pad(16, [0x10, 0x10, 1, 1])),
         ("f", pad(16, [0x10, 0x10, 2, 0])), ("f", pad(16, [0x10, 0x0F, 2, 1])), ("f", pad(16, [0x10, 0x10, 0, 255, 9]))]
# stored settings, the profile to read (two), other modes, a wrong length byte, a color while giving back
