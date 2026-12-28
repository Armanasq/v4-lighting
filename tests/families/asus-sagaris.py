"""What an ASUS Sagaris GK1100 keyboard should get, written from OpenRGB (commit a4d6ce27) AsusSagarisKeyboardController.cpp GetMode, GetColors, SetColor and
SetMode, its header, RGBController_AsusSagarisKeyboard.cpp DeviceUpdateMode, AsusSagarisKeyboardControllerDetect.cpp line 46, and not from the driver.

Output reports of 65 bytes with the number 6. 06 0B 03 asks for the effect, brightness, speed and number of the color, which are bytes 3 to 6 of the answer;
06 0B 05 for the seven colors that the keyboard keeps, one in each of seven answers, 4 bits each at bytes 4 to 6. 06 0B 04 00 sets one of them, 06 0B 01
the effect. Steady is 1, brightness goes to 3, the speed is 0 for it.
Chosen by this project: only the first of the seven colors is changed, and that one and the effect go back at the end. OpenRGB overwrites all seven."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, spoiled

ID, RELEASE, INTERFACE, LIGHTS, VERSION = "0b05:1835", "0100", 1, 1, 0
OTHERS = [*(("0b05:1835", "0100", i) for i in (0, 2, 3)), ("0b05:1836", "0100", 1), ("195d:2047", "0100", 1), ("1532:1835", "0100", 1)]


def described(way="o", size=64, number=6, page=0xFF02):
    return descriptor(page, 2, ("i", 64, 6), (way, size, number))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("f"), described(size=63), described(size=65), described(number=5), described(page=0xFF00)]
GAP, FPS, MARK = 5, 10, 5  # chosen by this project; the source waits for an answer to the effect, 20 ms at most, and doesn't look at it
KEEPS = True  # the source marks all its effects with "automatic save"


def report(*start):
    return "o", bytes([6, 0x0B, *start]).ljust(65, b"\0")


OPENING = [report(3), report(5)]


def color(r, g, b):
    return report(4, 0, 0, r, g, b)


def shows(effect, bright, speed, number):
    return report(1, effect, bright, speed, number)


def says(effect, bright, speed, number, first):
    """Seven answers to the question for the colors. The simulated keyboard gives them as one line each."""
    colors = [first] + [(i, i + 1, i + 2) for i in range(6)]
    return [f"o 060b03 {bytes([6, 11, 3, effect, bright, speed, number]).ljust(65, bytes(1)).hex()}", *(f"o 060b05 {bytes([6, 11, 5, i, *rgb]).ljust(65, bytes(1)).hex()}" for i, rgb in enumerate(colors[:1]))]


def frame(rgb):
    return [color(*(v // 16 for v in rgb)), shows(1, 3, 0, 0)]


def part(_, rgb):
    return frame(rgb)[:1]


def closing(effect, bright, speed, number, first):
    return [color(*first), shows(effect, bright, speed, number)]


def valid(way, r):
    r = bytes(r)
    return (way, r) in OPENING or way == "o" and len(r) == 65 and (
        r[2] == 4 and max(r[5:8]) < 16 and (way, r) == color(*r[5:8]) or r[2] == 1 and r[3] < 8 and r[4] < 4 and r[5] < 4 and r[6] < 8 and (way, r) == shows(*r[3:7]))


BEFORE = (4, 2, 3, 5, (9, 8, 7))
ANSWERS, CLOSING = says(*BEFORE), closing(*BEFORE)
CRASHED = says(1, 3, 0, 0, (1, 2, 3))
OTHERWISE = {"answers": says(6, 1, 1, 7, (15, 0, 1)), "frame": frame, "closing": closing(6, 1, 1, 7, (15, 0, 1))}
CASES = [{"name": f"effect {one[0]}", "answers": says(*one), "outputs": [], "lights": 1, "opening": OPENING, "frame": frame, "closing": closing(*one)}
         for one in ((0, 0, 0, 0, (0, 0, 0)), (1, 1, 2, 3, (15, 15, 15)), (7, 3, 3, 7, (1, 0, 0)))]
STRANGERS = [(says(*wrong), OPENING[:1]) for wrong in ((8, 1, 1, 1, (0, 0, 0)), (1, 4, 1, 1, (0, 0, 0)), (1, 1, 4, 1, (0, 0, 0)), (1, 1, 1, 8, (0, 0, 0)))] + [
    (says(1, 1, 1, 1, (16, 0, 0)), OPENING), (says(*BEFORE)[:1], OPENING), (says(*BEFORE)[1:], OPENING[:1])]
NEVER = [*(wrong for one in (*OPENING, color(1, 2, 3), shows(1, 3, 0, 0)) for wrong in spoiled(one)), *(report(command) for command in range(256) if command not in (1, 3, 4, 5)),
         *(report(4, 0, number, 1, 2, 3) for number in range(1, 256)), *(report(4, number, 0, 1, 2, 3) for number in range(1, 256)), color(16, 0, 0), color(0, 16, 0), color(0, 0, 255), report(4, 0, 0, 1, 2, 3, 4),
         *(shows(effect, 3, 0, 0) for effect in range(8, 256)), shows(1, 4, 0, 0), shows(1, 0, 4, 0), shows(1, 0, 0, 8), report(1, 1, 3, 0, 0, 1), report(3, 1), report(5, 1), ("o", b"\6\x0c" + bytes(63))]
