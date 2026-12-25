"""What the keyboard of a Gigabyte Aorus 17X, 15BKF or 16X laptop should get, written from OpenRGB (commit a4d6ce27) GigabyteAorusLaptopController:
GigabyteAorusLaptopController.cpp lines 70-103 (SetDirect), its header and GigabyteAorusLaptopControllerDetect.cpp lines 61-66, and not from the driver."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0414:7a3f", "0100", 3, 1
# 7a42, 7a44 and 8012 are the light bars, for which the source has no direct mode.
OTHERS = [*(("0414:7a3f", "0100", i) for i in range(3)), *((f"0414:{n}", "0100", 3) for n in ("7a42", "7a44", "8012", "7a40")), ("1532:7a3f", "0100", 3)]


def described(way="f", size=8):
    return descriptor(0xFF01, 1, (way, size, 0), ("o", 64, 0))  # made up. The 64 bytes are for the key colors, which are not sent


DESCRIPTOR = described()
WRONG_SIZES = [described("f", 9), described("f", 7), described("o", 8)]
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
MARK = 3  # bytes in front of the first color


def report(*data, wrong=0):
    """7 bytes, and then 255 less all of them. The source's own example: 08 01 00 00 FF 32 00 C5."""
    return "f", bytes([0, *data, 255 - sum(data) + wrong & 255])


def frame(rgb):
    return [report(8, 1, *rgb, 50, 0)]  # 50 is the full brightness


def part(light, rgb):
    return frame(rgb)


def valid(way, r):
    return len(r) == 9 and [(way, r)] == frame(r[3:6])


CLOSING = frame(soft(LIGHTS))
MORE = [SimpleNamespace(ID="0414:" + number, RELEASE="0100", INTERFACE=3, LIGHTS=1, DESCRIPTOR=DESCRIPTOR, VERSION=0, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=frame)
        for number in ("7a43", "8005")]
NEVER = [
    *spoiled(report(8, 1, 9, 8, 7, 50, 0)), report(8, 1, 9, 8, 7, 50, 0, wrong=1), report(8, 1, 9, 8, 7, 51, 0), report(8, 1, 9, 8, 7, 25, 0), report(8, 1, 9, 8, 7, 0, 0),
    report(8, 1, 9, 8, 7, 50, 1), report(8, 2, 9, 8, 7, 50, 0), report(9, 1, 9, 8, 7, 50, 0),
    *(report(8, 0, mode, 5, 25, 1, 1) for mode in (1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 0x40, 0x41, 0x43)),  # effects, which it stores by itself
    report(8, 0, 0x33, 1, 50, 5, 1), report(0x92, 0, 0, 0, 0, 0, 0), report(0x12, 0, 0, 8, 0, 0, 0), ("o", bytes(65)), ("a", bytes([0, 8]) + bytes(7))]  # the key colors
