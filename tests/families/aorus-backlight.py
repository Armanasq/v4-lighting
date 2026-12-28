"""What the second light of a Gigabyte Aorus 17X, 15BKF or 16X laptop should get, written from OpenRGB (commit a4d6ce27) GigabyteAorusLaptopController:
GigabyteAorusLaptopController.cpp lines 16-34 (the numbers of the colors), SetMode and GetColourIndex, RGBController_GigabyteAorusLaptop.cpp (Static,
DeviceUpdateMode: a direction of 1, no speed), its header (brightness up to 32) and GigabyteAorusLaptopControllerDetect.cpp lines 61-66, and not from the driver.

Feature 00 08 00 01 00, the brightness, the number of the color, 01, and 255 less all of them. Red 1, green 2, yellow 3, blue 4, orange 5, purple 6, white 7:
the list at the top of the source, which its table follows but for yellow, where it says orange. The list above GetColourIndex says orange 2, green 4, blue 5.

Chosen by this project: yellow is 3, as both lists say. Red, green and blue count from half of the strongest one on. Cyan is blue, as there. The strongest
color gives the brightness (there the user does)."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0414:7a42", "0100", 3, 1
# 7a3f, 7a43 and 8005 are the keyboards, which have a direct mode and a driver of their own
OTHERS = [*(("0414:7a42", "0100", i) for i in range(3)), *((f"0414:{n}", "0100", 3) for n in ("7a3f", "7a43", "8005", "7a40")), ("1532:7a42", "0100", 3)]


def described(way="f", size=8, page=0xFF01):
    return descriptor(page, 1, (way, size, 0), ("o", 64, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described(size=9), described(size=7), described("o"), described(page=0xFF00)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 10  # chosen by this project
MARK = 5  # bytes in front of the brightness
KEEPS = True  # the source marks this mode with "automatic save"
INDEX = {(1, 0, 0): 1, (0, 1, 0): 2, (1, 1, 0): 3, (0, 0, 1): 4, (0, 1, 1): 4, (1, 0, 1): 6, (1, 1, 1): 7}


def report(*data, wrong=0):
    return "f", bytes([0, *data, 255 - sum(data) + wrong & 255])


def frame(rgb):
    most = max(rgb)
    return [report(8, 0, 1, 0, most * 50 // 255, INDEX[tuple(int(2 * value >= most) for value in rgb)] if most else 1, 1)]


def part(_, rgb):
    return frame(rgb)


def valid(way, r):
    r = bytes(r)
    return len(r) == 9 and r[5] <= 50 and 1 <= r[6] <= 7 and (way, r) == report(8, 0, 1, 0, r[5], r[6], 1)


CLOSING = frame(soft(LIGHTS))  # no way back in the source
PICTURES = [(b"\xff\0\0", [("f", bytes.fromhex("0008000100320101c2"))]), (b"\xff\xff\xff", [("f", bytes.fromhex("0008000100320701bc"))]),
            (bytes(3), [("f", bytes.fromhex("0008000100000101f4"))]), (b"\x80\x50\0", [("f", bytes.fromhex("0008000100190301d9"))])]
MORE = [SimpleNamespace(ID="0414:" + number, RELEASE="0100", INTERFACE=3, LIGHTS=1, DESCRIPTOR=DESCRIPTOR, VERSION=0, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=frame)
        for number in ("7a44", "8012")]
NEVER = [*spoiled(report(8, 0, 1, 0, 50, 1, 1)), report(8, 0, 1, 0, 50, 1, 1, wrong=1), *(report(8, 0, 1, 0, bright, 1, 1) for bright in range(51, 256)),
         *(report(8, 0, 1, 0, 50, color, 1) for color in (0, *range(8, 256))), *(report(8, 0, mode, 0, 50, 1, 1) for mode in range(256) if mode != 1),
         report(8, 0, 1, 1, 50, 1, 1), report(8, 0, 1, 0, 50, 1, 0), report(8, 0, 1, 0, 50, 1, 2), report(8, 1, 9, 8, 7, 50, 0),  # a direct color, for the keyboards
         report(8, 0, 0x33, 1, 50, 5, 1), report(0x92, 0, 0, 0, 0, 0, 0), report(0x12, 0, 0, 8, 0, 0, 0), ("o", bytes(65)), ("a", bytes([0, 8]) + bytes(7))]
