"""What a Lenovo Legion K510 Mini Pro keyboard should get, written from OpenRGB (commit a4d6ce27) LenovoLegionK510Controller: LenovoK510Controller.cpp lines
40-75, RGBController_LenovoK510.cpp lines 104-113 (Normal, brightness 2) and 343-348, RGBControllerInterface.h lines 84-89 and 325-343, and not from the driver.

That mode sets no speed and no direction, so both are 0. Speed 0 is sent as 0, but direction 0 is "left", and for that the source sends a 1."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "17ef:619a", "0100", 1, 1
OTHERS = [*(("17ef:619a", "0100", i) for i in (0, 2)), ("17ef:619b", "0100", 1), ("17ef:60d5", "0100", 1), ("1532:619a", "0100", 1)]


def described(way="o", size=63):
    return descriptor(0xFF1C, 0x92, ("i", 63, 4), (way, size, 4))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 64), described("o", 62), described("f", 63)]
# The source can ask what is shown, but it never gives that back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
KEEPS = True  # the source marks this mode with "automatic save" (RGBController_LenovoK510.cpp line 107)
COLORS = [("o", pad(64, [4, 0, 0, 6, 0x38, 0, 0, 0, 0, 6, 2, 0, 1, 0]), rgb_at(0x0E, 3, [0]))]
frame, part, valid = family(COLORS, whole=True)
CLOSING = frame(soft(LIGHTS))


def changed(at, byte):
    base = bytearray(COLORS[0][1])
    base[at] = byte
    return "o", bytes(base)


NEVER = [*spoiled(COLORS[0][:2]), *(changed(9, mode) for mode in range(20) if mode != 6), changed(10, 0), changed(10, 1), changed(10, 3), changed(11, 2), changed(11, 4),
         changed(12, 0), changed(12, 2), changed(13, 1), changed(17, 1), changed(3, 0), changed(3, 4), changed(3, 7), changed(4, 0x39), changed(1, 1), changed(5, 1)]
# other modes, brightnesses, speeds, directions, a color by chance; other commands
