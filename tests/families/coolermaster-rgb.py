"""What Cooler Master's RGB controller for four 12 V outputs should get, written from OpenRGB (commit a4d6ce27) CMRGBController.cpp ReadCurrentMode, ReadModeConfig, SetMode,
SendSetConfig, SendSetMode, SendApply and SendFlowControl, its header, RGBController_CMRGBController.cpp (Static, and its description of the maker's programs), CoolerMasterControllerDetect.cpp
line 471, and not from the driver.

Output reports of 64 bytes without a number, a 0 in front. 41 01 begins and 41 00 ends; 52 28 asks which effect is shown, at byte 4 of the answer; 52 2C 00 00 and
an effect asks for its settings: speed at byte 5, brightness at 9, two colors from 10 on. 51 2C 00 00, effect 0 for steady, speed, 00 FF FF, brightness, two colors
and FF to the end; 51 28 00 00 and the effect; 50 55 applies, and stores.
tests/original_check.py compares frame() with what that code sends when it is compiled.
Chosen by this project: one color for all four outputs, as "steady" has and needs no command that the source does not explain; an answer must begin with what was asked;
at the end the settings of "steady" go back as they were read, and the effect."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, pad, spoiled

ID, RELEASE, INTERFACE, LIGHTS, VERSION = "2516:004f", "0100", 1, 1, 0
OTHERS = [*(("2516:004f", "0100", i) for i in (0, 2, 3)), ("2516:1000", "0100", 1), ("2516:0050", "0100", 1), ("1532:004f", "0100", 1)]


def described(way="o", size=64, page=0xFF00):
    return descriptor(page, 1, ("i", 64, 0), (way, size, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("f"), described(size=63), described(size=65), described(page=0xFF01)]
GAP, FPS, MARK = 5, 5, 3  # chosen by this project; the source waits for an answer to each, 250 ms at most
KEEPS = True  # the source marks it as saving, and the maker's program "sets changes permanently"
SPEED = 5  # CM_RGBC_SPEED_NONE


def report(*start):
    return "o", pad(65, [0, *start])


BEGIN, END, APPLY, WHICH, HOW = report(0x41, 1), report(0x41, 0), report(0x50, 0x55), report(0x52, 0x28), report(0x52, 0x2C)
OPENING = [BEGIN, WHICH, END, HOW]
EFFECTS = (0, 1, 2, 3, 4, 0xE0, 0xFE)


def config(speed, bright, first, second):
    return "o", bytes([0, 0x51, 0x2C, 0, 0, 0, speed, 0, 0xFF, 0xFF, bright, *first, *second]).ljust(65, b"\xff")


def effect(number):
    return report(0x51, 0x28, 0, 0, number)


def says(number, speed, bright, first, second, begin=((0x52, 0x28), (0x52, 0x2C))):
    which, how = pad(64, [*begin[0], 0, 0, number]), pad(64, [*begin[1], 0, 0, 0, speed, 0, 0xFF, 0xFF, bright, *first, *second])
    return [*(f"o {start} {bytes.fromhex(start[2:]).ljust(64, bytes(1)).hex()}" for start in ("004101", "004100", "005055", "00512c", "005128")), f"o 005228 {which.hex()}", f"o 00522c {how.hex()}"]


def frame(rgb):
    return [BEGIN, config(SPEED, 0xFF, rgb[:3], (0, 0, 0)), effect(0), APPLY, END]


def part(_, rgb):
    return frame(rgb)


def closing(number, *settings):
    return [BEGIN, config(*settings), effect(number), APPLY, END]


def valid(way, r):
    r = bytes(r)
    return (way, r) in (*OPENING, APPLY, *(effect(number) for number in EFFECTS)) or way == "o" and len(r) == 65 and (way, r) == config(r[6], r[10], r[11:14], r[14:17])


BEFORE = (2, 0x20, 0x80, (9, 8, 7), (6, 5, 4))
ANSWERS, CLOSING = says(*BEFORE), closing(*BEFORE)
CRASHED = says(0, SPEED, 0xFF, (1, 2, 3), (0, 0, 0))
AFTER = (0, 1, 2, (3, 4, 5), (6, 7, 8))
OTHERWISE = {"answers": says(*AFTER), "frame": frame, "closing": closing(*AFTER)}
CASES = [{"name": f"effect {number}", "answers": says(number, *BEFORE[1:]), "outputs": [], "lights": 1, "opening": OPENING, "frame": frame, "closing": closing(number, *BEFORE[1:])} for number in EFFECTS]
STRANGERS = [*((says(number, *BEFORE[1:]), OPENING[:2]) for number in (5, 0x80, 0xFF)), (says(*BEFORE, begin=((0x51, 0x28), (0x52, 0x2C))), OPENING[:2]), (says(*BEFORE, begin=((0x52, 0x28), (0x52, 0x28))), OPENING),
             ([], OPENING[:1])]
GOOD = config(*BEFORE[1:])
NEVER = [*(wrong for one in (*OPENING, APPLY, effect(0), GOOD) for wrong in spoiled(one)), *(report(0x41, flow) for flow in range(2, 256)), *(report(0x50, what) for what in range(256) if what != 0x55),
         *(effect(number) for number in range(256) if number not in EFFECTS), *(report(0x51, what) for what in range(256) if what != 0x28), *(report(0x52, what) for what in range(256) if what not in (0x28, 0x2C)),
         *(("o", GOOD[1][:at] + bytes([GOOD[1][at] ^ 1]) + GOOD[1][at + 1:]) for at in (0, 1, 2, 3, 4, 5, 7, 8, 9, *range(17, 65))), report(0x52, 0x2C, 0, 0, 1), report(0x52, 0x28, 0, 0, 1), report(0x51, 0x30)]
