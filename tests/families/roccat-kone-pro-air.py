"""What a Roccat Kone Pro Air on its cable should get, written from OpenRGB (commit a4d6ce27),
RoccatController/RoccatKoneProAirController/RoccatKoneProAirController.cpp lines 51-119, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1e7d:2c92", "0100", 1, 2
OTHERS = [("1e7d:2c92", "0100", 0), ("1e7d:2c92", "0100", 3), ("1e7d:2c93", "0100", 1), ("1532:2c92", "0100", 1)]
DESCRIPTOR = descriptor(0xFF13, 1, ("i", 64, 0), ("o", 24, 0))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
COLORS = [("o", pad(16, [0, 0x10, 0x10, 0x0B, 0, 9, 100, 100, 100, 0x0B]), rgb_at(10, 3, range(2)))]
frame, part, valid = family(COLORS)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), ("o", pad(16, [0, 0x10, 0x50, 0x0B, 1, 9, 100, 100, 100, 0x0B])), ("o", pad(16, [0, 0x10, 0x50, 0x0B, 0, 9, 100, 100, 100, 0x0B])),
         ("o", pad(16, [0, 0x10, 0x10, 0x0B, 1, 9, 100, 100, 100, 0x0B])), ("o", pad(25, [0, 0x10, 0x50, 0x14])), ("o", bytes([0, 0x90, 0, 4, 0, 0x18, 0x25, 0x51, 0x32])),
         ("o", pad(16, [0, 0x10, 0x10, 0x0B, 0, 9, 50, 100, 100, 0x0B])), ("o", pad(16, [0, 0x10, 0x10, 0x0B, 0, 1, 100, 100, 100, 0x0B]))]
# stored lighting (whole and by either of its two marks), stored settings, a question, another brightness and effect
