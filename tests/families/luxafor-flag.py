"""What a Luxafor Flag should get, written from OpenRGB (commit a4d6ce27) LuxaforController: LuxaforController.cpp lines 51-86 and 134,
RGBController_Luxafor.cpp lines 125-200, compared with Linux drivers/hid/hid-led.c lines 341-353 and the maker's luxafor-linux.py, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "04d8:f372", "0100", 0, 6  # 3 on the flag, 3 on its back
OTHERS = [("04d8:f372", "0100", 1), ("04d8:f373", "0100", 0), ("04d8:003f", "0100", 0), ("27b8:f372", "0100", 0), ("1532:f372", "0100", 0)]


def described(way="o", size=8):
    return descriptor(0xFF00, 1, ("i", 8, 0), (way, size, 0))  # made up: no source names the usage


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 9), described("o", 7), described("f", 8)]
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
MARK = 3  # which light, before its color
# OpenRGB puts 100 where fading has its time. The kernel and the maker put 0, but a direct color does not fade.
COLORS = [("o", pad(9, [0, 1, led, 0, 0, 0, 100]), rgb_at(3, 3, [led - 1])) for led in range(1, 7)]
frame, part, valid = family(COLORS)
CLOSING = frame(soft(LIGHTS))
NEVER = [*spoiled(COLORS[0][:2]), *(("o", pad(9, start)) for start in (
    [0, 2, 1, 9, 9, 9, 100], [0, 2, 255, 9, 9, 9, 20], [0, 3, 1, 9, 9, 9, 100, 0, 255], [0, 4, 1, 9, 9, 9, 0, 255, 100], [0, 6, 1, 255], [0, 6, 5, 255], [0, 6, 8, 1],
    [0, 1, 0, 9, 9, 9, 100], [0, 1, 7, 9, 9, 9, 100], [0, 1, 65, 9, 9, 9, 100], [0, 1, 66, 9, 9, 9, 100], [0, 1, 255, 9, 9, 9, 100],
    [0, 5, 1, 9, 9, 9, 100], [0, 0, 1, 9, 9, 9, 100], [0, 1, 1, 9, 9, 9, 100, 1], [0, 1, 1, 9, 9, 9, 100, 0, 1]))]
# fading, flashing, waves, patterns; no such light, one side, all at once; unknown kinds, bytes that are always 0
