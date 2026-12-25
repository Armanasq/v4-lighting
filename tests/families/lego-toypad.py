"""What a LEGO Dimensions toy pad should get, written from OpenRGB (commit a4d6ce27) LegoDimensionsToypadBaseController.cpp lines 53-102 and its
RGBController lines 80-120, compared with tp.py (_init_usb, switch_pad) and RPCS3 Dimensions.cpp lines 553-690, and not from the driver.

How long a report is: OpenRGB writes 32 bytes with the report number 0 in front, so 31. But tp.py sends 32 to the endpoint, which has no report number, and
RPCS3, which emulates the pad for the game, takes only 32 (0x20, also the size of both endpoints). So it is 32, and 33 with the number 0."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0e6f:0241", "0200", 0, 3  # center, left, right. The release is that of RPCS3's copy
OTHERS = [("0e6f:0241", "0200", 1), ("0e6f:0242", "0200", 0), ("0e6f:0129", "0200", 0), ("24c6:0241", "0200", 0), ("1532:0241", "0200", 0)]


def described(way="o", size=32):
    return descriptor(0xFF00, 1, ("i", 32, 0), (way, size, 0))  # made up: no source names the usage


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 33), described("o", 31), described("f", 32)]
# It answers each report with one of its own, which OpenRGB does not read. No source names a way back to its own light: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
MARK = 6  # which pad, before its color


def message(*data, wrong=0):
    """0x55, how many bytes follow, a command, a running number, data; then the sum of all of them."""
    data = [0x55, len(data), *data]
    return "o", pad(33, [0, *data, sum(data) + wrong & 255])


WAKE = message(0xB0, 1, *b"(c) LEGO 2014")


def color(place, rgb):
    return message(0xC0, 2, place + 1, *rgb)


def part(light, rgb):
    return [color(light, rgb[light * 3:][:3])]


def frame(rgb):
    return [WAKE, *(color(light, rgb[light * 3:][:3]) for light in range(3))]


def valid(way, r):
    return (way, r) == WAKE or len(r) == 33 and 1 <= r[5] <= 3 and (way, r) == color(r[5] - 1, r[6:9])


CLOSING = frame(soft(LIGHTS))
good = color(0, (9, 8, 7))
NEVER = [
    *spoiled(good), *spoiled(WAKE), message(0xC0, 2, 1, 9, 8, 7, wrong=1), message(0xB0, 1, *b"(c) LEGO 2014", wrong=1),
    message(0xD3, 2, 0, 0x24, 1, 2, 3, 4), message(0xD2, 2, 0, 0x24), message(0xD4, 2, *range(8)), message(0xD0, 2), message(0xE1, 2, 0, 0), message(0xE5, 2, 1),  # tags
    message(0xB1, 2, *range(8)), message(0xB3, 2, *range(8)), message(0xFF, 2), message(0xC1, 2, 0),  # seed, challenge, questions
    message(0xC3, 0x1F, 1, 10, 10, 10, 9, 8, 7), message(0xC2, 0x0F, 1, 10, 10, 9, 8, 7), message(0xC4, 2, 1, 10, 10), message(0xC8, 6, *[1, 9, 8, 7] * 3),  # flash, fade
    message(0xC6, 0x26, *[1, 10, 10, 9, 8, 7] * 3), message(0xC7, 0x3E, *[1, 10, 10, 10, 9, 8, 7] * 3),
    message(0xC0, 2, 0, 9, 8, 7), message(0xC0, 2, 4, 9, 8, 7), message(0xC0, 2, 1, 9, 8, 7, 6), message(0xB0, 1, *b"(c) LEGO 2015"), ("o", bytes(33))]
