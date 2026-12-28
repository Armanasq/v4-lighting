"""What the lights of a Cooler Master GM27-FQS or GM34-CWQ monitor should get, written from OpenRGB (commit a4d6ce27) CMMonitorController.cpp SetSoftwareModeEnabled
and SendDirect, RGBController_CMMonitorController.cpp SetupZones, CoolerMasterControllerDetect.cpp lines 487 and 488, and not from the driver.

By hand: 0 80 07 02 02 00 01 is the computer's control, with 00 at the end the monitor's own. Then 7 reports, numbered 0 to 5 and 86. The first has 07 02 02
01 80 and 58 bytes of color, the others 63 each: 47 lights are 141 bytes, so the third ends after 20 and four have none.
tests/original_check.py compares frame() with what that code sends when it is compiled."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "2516:01bb", "0100", 0, 47
OTHERS = [*(("2516:01bb", "0100", i) for i in (1, 2, 3)), ("2516:01a9", "0100", 0), ("2516:01bc", "0100", 0), ("1532:01bb", "0100", 0)]


def described(way="o", size=64, page=0xFF00):
    return descriptor(page, 1, ("i", 64, 0), (way, size, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 63), described("o", 65), described("f", 64), described(page=0xFF01)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 20  # chosen by this project
MARK, BLIND = 7, True  # no source reads anything, and FF00 with 64 bytes is the commonest page there is
KEEPS = "unknown"  # another mode, Custom, is marked "automatic save", this one is not


def control(computer):
    return "o", pad(65, [0, 0x80, 7, 2, 2, 0, computer])


HOST, CLOSING = [control(1)], [control(0)]
STARTS = [[0, 0, 7, 2, 2, 1, 0x80], *([0, number] for number in (1, 2, 3, 4, 5, 0x86))]
COLORS, at = [], 0
for start in STARTS:
    COLORS.append(("o", pad(65, start), {i: at + i - len(start) for i in range(len(start), 65) if at + i - len(start) < LIGHTS * 3}))
    at += 65 - len(start)
frame, part, valid = family(COLORS, HOST, also=CLOSING)


def part(light, rgb):
    """Always all seven: the last one says that it is complete."""
    return frame(rgb)[1:]


MORE = [SimpleNamespace(ID="2516:01bf", RELEASE=RELEASE, INTERFACE=0, LIGHTS=LIGHTS, DESCRIPTOR=DESCRIPTOR, ANSWERS=[], OPENING=[], CLOSING=CLOSING, frame=frame)]
NEVER = [*spoiled(HOST[0]), *(wrong for report in COLORS for wrong in spoiled(report[:2])), *(("o", pad(65, start)) for start in (
    [0, 0x80, 7, 2, 2, 0, 2], [0, 0x80, 7, 2, 1, 0, 1], [0, 0x80, 7, 2, 2, 1, 1],  # the other side, which only the desk has
    [0, 0x80, 0x0B, 2, 2, 0, 8, 2, 0xFF], [0, 0x80, 0x0F, 2, 2, 0x0F], [0, 0x80, 0x0B, 2, 2, 1, 8],  # effects, which it stores
    [0, 0, 0x10, 2, 2, 0x80, 0xFF], [0, 0, 0x10, 2, 2, 0x80, 0x80], [0, 0, 7, 2, 2, 1, 0x7F], [0, 0, 7, 2, 2, 2, 0x80], [0, 0, 7, 1, 2, 1, 0x80],  # the picture that it stores
    [0, 0x80, 0x11], [0, 0x80, 0x0B, 1, 2], [0, 0x80, 0x18, 1, 2], [0, 6], [0, 0x80], [0, 0x81], [0, 0x87])),
    ("o", COLORS[2][1][:22] + b"\1" + bytes(42)), ("o", COLORS[3][1][:-1] + b"\1")]  # a color behind the last light
