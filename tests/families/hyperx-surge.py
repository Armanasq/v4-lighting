"""What a HyperX Pulsefire Surge should get, written from OpenRGB (commit a4d6ce27),
HyperXMouseController/HyperXPulsefireSurgeController/HyperXPulsefireSurgeController.cpp lines 55-152, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0951:16d3", "0100", 1, 33
OTHERS = [("0951:16d3", "0100", 0), ("0951:16d3", "0100", 2), ("0951:16d4", "0100", 1), ("1532:16d3", "0100", 1)]
DESCRIPTOR = descriptor(0xFF01, 1, ("i", 8, 7), ("f", 263, 7))  # made up
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 10, 20  # chosen by this project
KEEPS = "unknown"  # no source shows that it is not stored
PLACES = {first + i: i * 3 + c for c, first in enumerate((0x08, 0x28, 0x48)) for i in range(32)}  # 32 x red, green, blue around it, then the logo
COLORS = [("f", pad(264, [7, 0x14, 0, 0xA0]), {**PLACES, **rgb_at(0x6C, 3, [32])})]
frame, part, valid = family(COLORS, whole=True)
CLOSING = frame(soft(LIGHTS))
NEVER = [*spoiled(COLORS[0][:2]), *(("f", pad(264, start)) for start in (
    [7, 1, 1, 0, 0, 0, 0, 0, 3, 1], [7, 7, 1], [7, 3, 1, 100], [7, 0x16, 1, 0xA0], [7, 6, 1, 1, 0xA0], [7, 0x14, 1, 0xA0], [7, 0x14], [7, 0x14, 0, 0xA0, 1]))]
# profile, brightness, a keyboard's colors, another profile, no mark, a byte that is always 0
