"""What the lights of AMD's own Radeon RX 6000 cards, made by Cooler Master, should get, written from OpenRGB (commit a4d6ce27) CMR6000Controller.cpp SendUpdate,
SendEnableCommand, SendSecondColour, SendColourConfig and SendApplyCommand, RGBController_CMR6000Controller.cpp (Direct: speed and brightness FF, "random" 0),
CoolerMasterControllerDetect.cpp lines 481 and 482, and not from the driver.

By hand, output reports of 64 bytes without a number, a 0 in front: 41 80; for 015b also 51 9C 01 00, two colors, of which only the first is used here;
51 2C 01 00, mode 00, FF, 00, FF, FF, brightness FF, color, 00 00 00, then FF to the end; 51 A0 01 00 00 03 00 00 05 06 and the mode 15 times, which is 0;
51 28 00 00 E0. The source sends all of them for each color.
tests/original_check.py compares frame() with what that code sends when it is compiled.
Chosen by this project: the answers are not waited for, as the source does not look at them either."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

RELEASE, INTERFACE, LIGHTS = "0100", 1, 1
VARIANTS = ("6900",)


def described(way="o", size=64):
    return descriptor(0xFF00, 1, ("i", 64, 0), (way, size, 0))  # made up: the source names no page


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 63), described("o", 65), described("f")]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS, MARK, BLIND = 20, 5, 3, True
KEEPS = "unknown"  # the source marks it as not saving, and nobody has shown it


def report(*start):
    return "o", pad(65, [0, *start])


ON, SECOND, EFFECTS, SHOW = report(0x41, 0x80), report(0x51, 0x9C, 1), report(0x51, 0xA0, 1, 0, 0, 3, 0, 0, 5, 6), report(0x51, 0x28, 0, 0, 0xE0)
STEADY = "o", bytes([0, 0x51, 0x2C, 1, 0, 0, 0xFF, 0, 0xFF, 0xFF, 0xFF, 0, 0, 0, 0, 0, 0]).ljust(65, b"\xff")


def choose(variant=""):
    global ID, OTHERS, CLOSING, NEVER, frame, part, valid
    ID = "2516:015b" if variant else "2516:014d"
    OTHERS = [*((ID, RELEASE, i) for i in (0, 2, 3)), ("2516:014e", RELEASE, 1), ("2516:0051", RELEASE, 1), ("1002" + ID[4:], RELEASE, 1)]
    colors = [(*SECOND, rgb_at(5, 3, [0]))] * bool(variant) + [(*STEADY, rgb_at(11, 3, [0]))]
    some, _, valid = family(colors, [ON], [EFFECTS, SHOW], whole=True)
    frame, part = some, lambda light, rgb: some(rgb)
    CLOSING = frame(soft(LIGHTS))  # no way back in the source
    NEVER = [*(wrong for one in (ON, STEADY, EFFECTS, SHOW) for wrong in spoiled(one)), *(report(0x41, flow) for flow in range(256) if flow != 0x80), report(0x50, 0x55), report(0x50), report(0x12, 0x20),
             *(("o", STEADY[1][:at] + bytes([STEADY[1][at] ^ 1]) + STEADY[1][at + 1:]) for at in range(65) if at not in (11, 12, 13)), *(report(0x51, what) for what in range(256)),
             *(("o", EFFECTS[1][:at] + bytes([EFFECTS[1][at] ^ 1]) + EFFECTS[1][at + 1:]) for at in range(65)), *(("o", SHOW[1][:at] + bytes([SHOW[1][at] ^ 1]) + SHOW[1][at + 1:]) for at in range(65)),
             ("o", SECOND[1][:8] + b"\1" + SECOND[1][9:]), *([] if variant else [SECOND])]


choose()
