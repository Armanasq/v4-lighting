"""What a HyperX Pulsefire FPS Pro should get, written from OpenRGB (commit a4d6ce27),
HyperXMouseController/HyperXPulsefireFPSProController/HyperXPulsefireFPSProController.cpp lines 55-83, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0951:16de", "0100", 1, 1
OTHERS = [("0951:16de", "0100", 0), ("0951:16de", "0100", 2), ("0951:16df", "0100", 1), ("1532:16de", "0100", 1)]
DESCRIPTOR = descriptor(0xFF01, 1, ("i", 8, 7), ("f", 263, 7))  # made up
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 10, 20  # chosen by this project
KEEPS = "unknown"  # no source shows that it is not stored
MARK = 2  # bytes in front of the first color
COLORS = [("f", pad(264, [7, 0x0A, 0, 0, 0, 0, 0, 0, 0xA0]), rgb_at(2, 3, [0]))]
frame, part, valid = family(COLORS, whole=True)
CLOSING = frame(soft(LIGHTS))
NEVER = [*spoiled(COLORS[0][:2]), *(("f", pad(264, start)) for start in (
    [7, 1, 1, 0, 0, 0, 0, 0, 3, 1], [7, 7, 1], [7, 3, 1, 100], [7, 0x16, 1, 0xA0], [7, 6, 1, 1, 0xA0], [7, 0x0A], [7, 0x0A, 9, 9, 9, 9, 9, 9, 0xA0]))]
# profile, brightness, a keyboard's colors, no mark, the Raid's two colors
