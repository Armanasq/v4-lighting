"""What a HyperX Pulsefire Haste (HP) should get, written from OpenRGB (commit a4d6ce27),
HyperXMouseController/HyperXPulsefireHasteController/HyperXPulsefireHasteController.cpp lines 51-117, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "03f0:0f8f", "0100", 3, 1
OTHERS = [("03f0:0f8f", "0100", 0), ("03f0:0f8f", "0100", 1), ("03f0:0f8f", "0100", 2), ("03f0:0f90", "0100", 3), ("0951:1727", "0100", 3), ("1532:0f8f", "0100", 3)]
DESCRIPTOR = descriptor(0xFF90, 0xFF00, ("i", 64, 0), ("f", 64, 0))  # made up
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 1, 25  # chosen by this project
MARK = 2
COLORS = [("f", pad(65, [0, 0x81, 0, 0, 0, 0, 0, 0, 2]), rgb_at(2, 3, [0]))]
frame, part, valid = family(COLORS, [("f", pad(65, [0, 4, 0xF2, 0, 0, 0, 0, 0, 2]))], whole=True)
CLOSING = frame(soft(LIGHTS))
NEVER = [*spoiled(COLORS[0][:2]), *(("f", pad(65, start)) for start in (
    [0, 4, 0xF2], [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 2], [0, 4, 0xF3], [0, 4], [0, 0x80, 9, 9, 9], [0, 0x81, 9, 9, 9, 0x82, 9, 9, 9])),
         ("o", pad(65, [0, 0xDE, 0xFF])), ("f", pad(264, [7, 0x16, 1, 0xA0]))]
# no mark, the mark of a keyboard, wrong ways to direct lighting, a second color, the Dart's save, an older keyboard's color
