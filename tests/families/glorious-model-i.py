"""What a Glorious Model I mouse should get, written from OpenRGB (commit a4d6ce27) LaviewTechnologyController.cpp SetMode, its header (mode 1 "normally on",
brightness 0 to 100, but cut to 64 before it is sent), LaviewTechnologyDetector.cpp, and not from the driver.

By hand: feature A1 0C 00 00 00, 01 for the first profile, at byte 16 01 for steady and the color, at 56 brightness 64, at 58 the speed, 0 as it sets none."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "22d4:1503", "0100", 1, 1
OTHERS = [*(("22d4:1503", "0100", i) for i in (0, 2, 3)), ("22d4:1504", "0100", 1), ("258a:1503", "0100", 1), ("1532:1503", "0100", 1)]


def described(way="f", size=63, number=0xA1, page=0xFF01, usage=2):
    return descriptor(page, usage, (way, size, number))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o"), described(size=64), described(size=62), described(number=0xA0), described(page=0xFF00), described(usage=1)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 10  # chosen by this project
KEEPS = True  # the source marks the mouse as saving by itself ("@save :robot:")
BASE = bytearray(64)
BASE[0], BASE[1], BASE[5], BASE[16], BASE[56] = 0xA1, 0x0C, 1, 1, 64
COLORS = [("f", bytes(BASE), rgb_at(17, 3, [0]))]
frame, part, valid = family(COLORS)
CLOSING = frame(soft(LIGHTS))  # no way back in the source


def changed(at, byte):
    return "f", bytes(BASE[:at] + bytes([byte]) + BASE[at + 1:])


NEVER = [*spoiled(COLORS[0][:2]), *(changed(1, command) for command in range(256) if command != 0x0C), *(changed(5, profile) for profile in range(256) if profile != 1),
         *(changed(16, mode) for mode in range(256) if mode != 1), *(changed(56, bright) for bright in range(256) if bright != 64), *(changed(at, 1) for at in (2, 3, 4, *range(6, 16), *range(20, 56), *range(57, 64)))]
