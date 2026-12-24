"""What a HyperX Pulsefire Dart should get, written from OpenRGB (commit a4d6ce27),
HyperXMouseController/HyperXPulsefireDartController: HyperXPulsefireDartController.cpp lines 55-115 and its RGBController, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0951:16e2", "0100", 1, 2
OTHERS = [("0951:16e2", "0100", 0), ("0951:16e2", "0100", 2), ("0951:16e3", "0100", 1), ("1532:16e2", "0100", 1)]
DESCRIPTOR = descriptor(0xFF13, 1, ("i", 64, 0), ("o", 64, 0))  # made up
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 1, 25  # chosen by this project
ONCE = True  # the source repeats nothing for this mouse
COLORS = [("o", pad(65, [0, 0xD2, led, 0, 8, 0, 0, 0, 0, 0, 0, 100]), {**rgb_at(5, 3, [i]), **rgb_at(8, 3, [i])}) for i, led in enumerate((0x10, 0x00))]  # wheel, logo
frame, part, valid = family(COLORS, whole=True)
CLOSING = frame(soft(LIGHTS))
NEVER = [*spoiled(COLORS[0][:2]), *(("o", pad(65, start)) for start in (
    [0, 0xDE, 0xFF], [0, 0xD2, 0x20, 0, 8, 0, 0, 0, 0, 0, 0, 100], [0, 0xD2, 0x10, 0x12, 8, 0, 0, 0, 0, 0, 0, 100], [0, 0xD2, 0, 0x20, 8, 0, 0, 0, 0, 0, 0, 100],
    [0, 0xD2, 0, 0x30, 8, 0, 0, 0, 0, 0, 0, 100], [0, 0xD2, 0x10, 0, 8, 9, 9, 9, 9, 9, 8, 100], [0, 0xD2, 0x10, 0, 8, 0, 0, 0, 0, 0, 0, 50], [0, 0xD2, 0x10, 0, 8, 0, 0, 0, 0, 0, 0, 100, 40]))]
# save, both lights in one, three effects, two different colors, half the brightness, a speed
