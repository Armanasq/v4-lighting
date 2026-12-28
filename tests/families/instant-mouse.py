"""What a mouse with the chip of Instant Microelectronics should get, written from OpenRGB (commit a4d6ce27) InstantMouseController: InstantMouseController.cpp
SendColor and SetMode, its header, RGBController_InstantMouse.cpp ("should work with all mouse with this chip") and its detector, and not from the driver.

Feature reports 07, 8 bytes. 07 13 FF A0 0B 08 00 00 shows a color of the computer at full brightness: mode A and speed 0, direction 0 and B lights, F less 7.
07 14 XG RB 00 00 00 00 is the color for the pointer speed X, which is 0, 2, 4, 6, 8 and A. Each part has 4 bits and is the other way round: F is dark.

Chosen by this project: the mode goes out once, before the first color."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS, VERSION = "30fa:1030", "0100", 1, 1, 0
OTHERS = [*(("30fa:1030", "0100", i) for i in (0, 2)), ("30fa:1031", "0100", 1), ("30fa:1140", "0100", 1), ("1532:1030", "0100", 1)]


def described(way="f", size=7, number=7, page=0xFF01):
    return descriptor(page, 1, (way, size, number))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described(size=8), described(size=6), described("o"), described(number=6), described(page=0xFF00)]
ANSWERS, OPENING = [], []
GAP, FPS, MARK, SAME = 5, 10, 2, 6  # chosen by this project
KEEPS = "unknown"  # "@save: no", and nobody has shown it
MODE = ("f", bytes.fromhex("0713ffa00b080000"))


def colors(rgb):
    red, green, blue = (15 - value // 16 for value in rgb)
    return [("f", bytes([7, 0x14, speed << 4 | green, red << 4 | blue, 0, 0, 0, 0])) for speed in range(0, 11, 2)]


def frame(rgb):
    return [MODE, *colors(rgb)]


def part(_, rgb):
    return colors(rgb)


def valid(way, r):
    r = bytes(r)
    return (way, r) == MODE or way == "f" and len(r) == 8 and r[:2] == b"\x07\x14" and r[2] >> 4 in range(0, 11, 2) and not any(r[4:])


CLOSING = colors(soft(LIGHTS))  # nothing in the source reads the mode before
PICTURES = [(b"\xff\0\0", [*(("f", bytes([7, 0x14, speed << 4 | 15, 0x0F, 0, 0, 0, 0])) for speed in (0, 2, 4, 6, 8, 10))])]
MORE = [SimpleNamespace(ID="30fa:" + number, RELEASE="0100", INTERFACE=1, LIGHTS=1, DESCRIPTOR=DESCRIPTOR, VERSION=0, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=frame)
        for number in ("1040", "1440", "1540")]
NEVER = [*spoiled(MODE), *spoiled(colors(b"\1\2\3")[0]), *(("f", MODE[1][:at] + bytes([value]) + MODE[1][at + 1:]) for at in range(8) for value in range(256) if value != MODE[1][at]),
         *(("f", bytes([7, 0x14, speed << 4, 0, 0, 0, 0, 0])) for speed in range(16) if speed not in range(0, 11, 2)), *(("f", bytes([7, 0x14, 0, 0, *(int(i == at) for i in range(4))])) for at in range(4)),
         *(("f", bytes([7, command, 0, 0, 0, 0, 0, 0])) for command in range(256) if command != 0x14)]
