"""What an MSI Vigor GK30 keyboard should get, written from OpenRGB (commit a4d6ce27) MSIVigorGK30Controller.cpp SetMode and GetColourIndex, .h, its
RGBController (Custom, brightness 1 to 3), MSIVigorControllerDetect.cpp line 44, and not from the driver.

Feature 07 FF 70, the numbers of six colors, two in a byte and the first one in its upper half, 03 for the brightness. It knows red 0, yellow 1, green 2,
cyan 3, blue 4, magenta 5 and white 6, but not black: a dark picture is 07 FF 00.

Chosen by this project: red, green and blue count from half of the strongest one on (the source takes only those that are just as strong, so FF FE FE is
red there), a dark zone beside a lit one is blue (red there), and the strongest color of the picture gives the brightness, 1, 2 or 3 (there the user does)."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0db0:0b30", "0100", 1, 6
OTHERS = [*(("0db0:0b30", "0100", i) for i in (0, 2, 3)), ("0db0:0b31", "0100", 1), ("0db0:0d11", "0100", 1), ("1532:0b30", "0100", 1)]


def described(way="f", size=7, number=7, page=0xFF01):
    return descriptor(page, 1, (way, size, number))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described(size=8), described(size=6), described("o"), described(number=6), described(page=0xFF00)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 10, 10  # the source's 10 ms
MARK = 3
KEEPS = True  # the source marks this mode with "automatic save"
INDEX = {(1, 0, 0): 0, (1, 1, 0): 1, (0, 1, 0): 2, (0, 1, 1): 3, (0, 0, 1): 4, (1, 0, 1): 5, (1, 1, 1): 6, (0, 0, 0): 4}
OFF = ("f", bytes([7, 0xFF, 0, 0, 0, 0, 0, 0]))


def frame(rgb):
    most = max(rgb)
    if not most:
        return [OFF]
    numbers = []
    for zone in range(6):
        color = rgb[zone * 3:zone * 3 + 3]
        numbers.append(INDEX[tuple(int(2 * value >= max(color) > 0) for value in color)])
    return [("f", bytes([7, 0xFF, 0x70, *(numbers[i] << 4 | numbers[i + 1] for i in (0, 2, 4)), 1 + (most > 85) + (most > 170), 0]))]


def part(_, rgb):
    return frame(rgb)


def valid(way, r):
    r = bytes(r)
    return (way, r) == OFF or way == "f" and len(r) == 8 and r[:3] == b"\x07\xff\x70" and r[6] in (1, 2, 3) and not r[7] and all(byte >> 4 < 7 and byte & 15 < 7 for byte in r[3:6])


CLOSING = frame(soft(LIGHTS))  # no way back in the source
PURE = bytes.fromhex("ff0000 ffff00 00ff00 00ffff 0000ff ff00ff")
PICTURES = [(PURE, [("f", bytes.fromhex("07ff700123450300"))]), (bytes(18), [OFF]), (b"\x50\x4f\x4f" * 6, [("f", bytes.fromhex("07ff706666660100"))]),
            (bytes(3) + b"\x80\0\0" * 5, [("f", bytes.fromhex("07ff704000000200"))])]
GOOD = frame(PURE)[0][1]
NEVER = [*spoiled(OFF), *spoiled(("f", GOOD)), *(("f", GOOD[:2] + bytes([mode]) + GOOD[3:]) for mode in range(256) if mode != 0x70), *(("f", GOOD[:6] + bytes([bright, 0])) for bright in range(256) if bright not in (1, 2, 3)),
         *(("f", GOOD[:at] + bytes([value]) + GOOD[at + 1:]) for at in (3, 4, 5) for value in range(256) if value >> 4 > 6 or value & 15 > 6), ("f", GOOD[:7] + b"\1"), ("f", b"\x07\xfe" + GOOD[2:]),
         *(("f", OFF[1][:at] + b"\1" + OFF[1][at + 1:]) for at in range(3, 8))]
