"""What a GameSir Nova 2 Lite gamepad should get, written from OpenRGB (commit a4d6ce27) GameSirController: GameSirController.cpp lines 46-71,
GameSirControllerDetect.cpp lines 35 and 36, and not from the driver."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "3537:100f", "0100", 2, 1
OTHERS = [*(("3537:100f", "0100", i) for i in (0, 1, 3)), ("3537:1010", "0100", 2), ("3537:1099", "0100", 2), ("1532:100f", "0100", 2)]


def described(way="o", size=64):
    return descriptor(0xFF7A, 1, (way, size, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 65), described("o", 63), described("f", 64)]
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
ONCE = True  # it has a battery, and the source repeats nothing
KEEPS = True  # the source calls the mode "Static" and says nothing about storing, neither that it does nor that it does not


def report(*data, wrong=0):
    """9 bytes, and then their sum."""
    return "o", pad(65, [0, *data, sum(data) + wrong & 255])


def frame(rgb):
    return [report(5, 8, 0x0A, 1, 3, *rgb, 0)]


def part(light, rgb):
    return frame(rgb)


def valid(way, r):
    return len(r) == 65 and [(way, r)] == frame(r[6:9])


MARK = 6  # bytes in front of the first color
CLOSING = frame(soft(LIGHTS))
MORE = [SimpleNamespace(ID="3537:1098", RELEASE="0100", INTERFACE=2, LIGHTS=1, DESCRIPTOR=DESCRIPTOR, VERSION=0, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=frame)]
good = report(5, 8, 0x0A, 1, 3, 9, 8, 7, 0)
NEVER = [
    *spoiled(good), report(5, 8, 0x0A, 1, 3, 9, 8, 7, 0, wrong=1), report(5, 8, 0x0A, 1, 3, 9, 8, 7, 1), ("o", good[1][:64] + b"\1"), ("o", good[1][:11]), ("o", bytes(65)),
    *(report(*start, 9, 8, 7, 0) for start in ((4, 8, 0x0A, 1, 3), (6, 8, 0x0A, 1, 3), (5, 7, 0x0A, 1, 3), (5, 9, 0x0A, 1, 3), (5, 8, 0x0B, 1, 3), (5, 8, 0, 1, 3),
                                               (5, 8, 0x0A, 0, 3), (5, 8, 0x0A, 2, 3), (5, 8, 0x0A, 1, 0), (5, 8, 0x0A, 1, 4), (5, 8, 0x0A, 1, 6)))]
# The source has only this one report. What other commands, places and counts would do is known to nobody here.
