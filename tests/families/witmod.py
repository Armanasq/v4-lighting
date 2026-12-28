"""What a Witmod GK8110 or GK8120 keyboard should get, written from OpenRGB (commit a4d6ce27) WitmodKeyboardController.cpp ReadDeviceInfo, SetMode and SetLEDsData,
its header, RGBController_WitmodKeyboard.cpp (the numbers of the keys, Direct), WitmodKeyboardControllerDetect.cpp line 43, and not from the driver.

Output reports of 64 bytes with the number 1. 01 0D asks for a text like "2M252,01,KB,JC,GK8120SKRGB,V1.04.04", the only thing that tells the two boards and
others with this USB number apart. 01 07, mode 0A at byte 6 and brightness 4 at byte 7. Then 01 0F, part 0 to 7 at byte 4, how many bytes of color
at byte 5 (36, the last one 12), and from byte 6 on the colors.
Chosen by this project: a keyboard whose text has neither name is left alone. OpenRGB takes it for the small one."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, soft, spoiled

X = 0
# The numbers of the source, in the app's grid of 6 x 22. The colors of a key with number n stand at n - 1 to n + 1 of a row of 8 x 64 bytes.
FULL = [
    [X, 7, X, 13, 16, 19, 22, 28, 31, 34, 37, 40, 43, 46, 49, 52, 55, 58, X, X, X, X],
    [X, 83, 86, 89, 92, 95, 98, 101, 104, 107, 110, 113, 116, 119, 135, 138, 141, 144, 147, 150, 153, 156],
    [X, 159, 162, 165, 168, 171, 174, 177, 180, 183, 186, 199, 202, 205, 211, 214, 217, 220, 223, 226, 229, 232],
    [X, 235, 241, 244, 247, 250, 263, 266, 269, 272, 275, 278, 281, 284, 287, X, X, X, 299, 302, 305, X],
    [X, 311, 314, 327, 330, 333, 336, 339, 342, 345, 348, 351, 354, X, 363, X, 369, X, 375, 378, 391, 394],
    [X, 397, 400, 403, X, X, X, 415, X, X, X, 427, 430, 433, 436, 442, 455, 458, X, 461, 467, X]]
SMALL = [row[:18] + [X] * 4 for row in FULL]
FORMS = {"": (FULL, "2M252,01,KB,JC,GK8120SKRGB,V1.04.04"), "tkl": (SMALL, "2M252,01,KB,JC,GK8110SKRGB,V1.04.04")}
VARIANTS = ("tkl",)
ID, RELEASE, INTERFACE, LIGHTS, VERSION = "0416:c345", "0100", 2, 132, 0
OTHERS = [*(("0416:c345", "0100", i) for i in (0, 1, 3)), ("0416:c346", "0100", 2), ("0416:b23c", "0100", 2), ("1532:c345", "0100", 2)]
KEEPS = True  # the source marks the keyboard as saving by itself (RGBController_WitmodKeyboard.cpp, "@save :robot:")
GAP, FPS, MARK = 10, 5, 5  # 10 ms as the source leaves after the mode and after the colors, there marked as necessary


def described(way="o", size=63, number=1):
    return descriptor(0xFF00, 1, ("i", 63, 1), (way, size, number))  # made up: the source names no page


DESCRIPTOR = described()
WRONG_SIZES = [described("f"), described(size=62), described(size=64), described(number=2)]


def report(*start):
    return "o", bytes([1, *start]).ljust(64, b"\0")


QUESTION, MODE = report(0x0D), report(7, 0, 0, 0, 0, 0x0A, 4)
OPENING = [QUESTION]


def says(text, begin=(1, 0x0D, 0, 0)):
    return [f"o 010d {(bytes(begin) + text.encode()).ljust(64, bytes(1)).hex()}"]


STRANGERS = [(says(text), OPENING) for text in ("", "2M252,01,KB,JC,GK8130SKRGB,V1.04.04", "GK811", "V1.04.04")] + [(says(FORMS[""][1], (1, 7, 0, 0)), OPENING), ([], OPENING)]


def part(_, rgb):
    row = bytearray(8 * 64)
    for place, number in enumerate(number for keys in KEYS for number in keys):
        if number:
            row[number - 1:number + 2] = rgb[place * 3:][:3]
    return [report(0x0F, 0, 0, i, 0x12 if i == 7 else 0x36, *row[i * 64 + 6:][:58]) for i in range(8)]


def frame(rgb):
    return [MODE, *part(0, rgb)]


def valid(way, r):
    r = bytes(r)
    if (way, r) in (QUESTION, MODE):
        return True
    if way != "o" or len(r) != 64 or r[:4] != b"\1\x0f\0\0" or r[4] > 7 or r[5] != (0x12 if r[4] == 7 else 0x36):
        return False
    known = {number + i for keys in KEYS for number in keys if number for i in (-1, 0, 1)}
    return all(not byte or r[4] * 64 + i in known for i, byte in enumerate(r) if i > 5)


def choose(variant=""):
    global KEYS, ANSWERS, CLOSING, NEVER
    KEYS, text = FORMS[variant]
    ANSWERS, CLOSING = says(text), part(0, soft(LIGHTS))  # no way back in the source
    colors = part(0, bytes(range(1, 200)) * 3)
    NEVER = [*(wrong for one in (QUESTION, MODE, *colors) for wrong in spoiled(one)), *(report(7, 0, 0, 0, 0, mode, 4) for mode in range(256) if mode != 0x0A),
             *(report(7, 0, 0, 0, 0, 0x0A, bright) for bright in range(256) if bright != 4), *(report(7, 0, 0, 0, 0, 0x0A, 4, *bytes(i), 1) for i in range(56)),
             *(report(command) for command in range(256) if command != 0x0D), *(report(0x0F, 0, 0, i, 0x36) for i in range(7, 256)), *(report(0x0F, 0, 0, i, 0x12) for i in range(7)),
             *(("o", one[1][:60] + bytes([1]) + one[1][61:]) for one in colors), ("o", colors[1][1][:6] + b"\1\1\1" + colors[1][1][9:])]


choose()
