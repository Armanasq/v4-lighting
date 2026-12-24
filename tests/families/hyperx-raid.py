"""What a HyperX Pulsefire Raid should get, written from OpenRGB (commit a4d6ce27),
HyperXMouseController/HyperXPulsefireRaidController/HyperXPulsefireRaidController.cpp lines 53-78, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0951:16e4", "0100", 1, 2
OTHERS = [("0951:16e4", "0100", 0), ("0951:16e4", "0100", 2), ("0951:16e9", "0100", 1), ("1532:16e4", "0100", 1)]
DESCRIPTOR = descriptor(0xFF01, 1, ("i", 8, 7), ("f", 263, 7))  # made up
# The source repeats the colors all the time, as the device goes back by itself without them: nothing to close.
ANSWERS, OPENING, CLOSING, VERSION = [], [], [], 0
GAP, FPS = 10, 20  # chosen by this project
MARK = 2  # bytes in front of the first color
COLORS = [("f", pad(264, [7, 0x0A, 0, 0, 0, 0, 0, 0, 0xA0]), rgb_at(2, 3, range(2)))]  # wheel, logo
frame, part, valid = family(COLORS, whole=True)
NEVER = [*spoiled(COLORS[0][:2]), *(("f", pad(264, start)) for start in (
    [7, 1, 1, 0, 0, 0, 0, 0, 3, 1], [7, 7, 1], [7, 3, 1, 100], [7, 0x16, 1, 0xA0], [7, 6, 1, 1, 0xA0], [7, 0x0A], [7, 0x0A, 9, 9, 9, 9, 9, 9, 0xA0, 1]))]
# profile, brightness, a keyboard's colors, no mark, a third color
