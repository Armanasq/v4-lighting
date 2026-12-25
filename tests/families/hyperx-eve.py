"""What a HyperX Eve 1800 should get, written from OpenRGB (commit a4d6ce27),
HyperXKeyboardController/HyperXEve1800Controller/HyperXEve1800Controller.cpp lines 49-115, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "03f0:08c2", "0100", 2, 10
OTHERS = [("03f0:08c2", "0100", 0), ("03f0:08c2", "0100", 1), ("03f0:08c3", "0100", 2), ("1532:08c2", "0100", 2)]
DESCRIPTOR = descriptor(0xFF90, 0xFF00, ("i", 64, 0x44), ("o", 64, 0x44), ("o", 64, 0x40))  # made up
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 1, 25  # chosen by this project
KEEPS = "unknown"  # no source shows that it is not stored
COLORS = [("o", pad(65, [0x44, 2]), rgb_at(4, 3, range(10)))]
frame, part, valid = family(COLORS, [("o", pad(65, [0x44, 1, 4]))], whole=True)
CLOSING = frame(soft(LIGHTS))
NEVER = [*spoiled(COLORS[0][:2]), ("o", pad(65, [0x44, 2, 1])), ("o", COLORS[0][1][:34] + b"\1" + bytes(30)), ("o", pad(65, [0x40, 1, 0, 0, 255])),
         ("o", pad(65, [0x44, 1, 5])), ("o", pad(65, [0x44, 1])), ("o", pad(65, [0x44, 3])), ("o", pad(65, [0, 1, 4])), ("f", pad(65, [0x44, 1, 4]))]
# a second report, an eleventh light, brightness, other modes and report numbers
