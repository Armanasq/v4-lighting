"""What an Intel Arc A770 Limited Edition should get, written from OpenRGB (commit a4d6ce27) IntelArcA770LEController: IntelArcA770LEController.cpp lines
48-205, RGBController_IntelArcA770LE.cpp lines 25-191 and IntelArcA770LEControllerDetect.cpp line 38, and not from the driver.

Sent once at the start, before any color: 41 03 ("enable"), then 51 28 ("apply"), the rest 0. A picture is 7 reports C0 01, how many lights, 0, and for
each light its number and R, G, B; nothing follows them. The logo (96) is white and burns with its red byte, so it gets the strongest of the three.
Read: the source waits for 64 bytes after each report, also after colors, and looks at none of them. Before all this it asks 12 20 for the version, whose
text stands at bytes 8, 10, 12 ... of the answer. It only shows that text, so the question is not expected here, but it is valid.
Left open: what 41 03 and 51 28 mean; whether the card forgets the colors (nothing here is called saving; relatives save with 50 55); what the answers
hold; how the card gets its own light back. The source just closes the device, so nothing is expected at the end and the last picture stays. (Its relative
AMD Wraith Prism, with the same messages, leaves this mode with 41 80 and 51 28 00 00 E0. No source says so for this card.)
The source sends all 7 reports for each change, so that is expected here too."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "2516:01b5", "", 1, 91  # the release is unknown
NUMBERS = [*range(0x01, 0x2F, 3), *range(0x31, 0x5F, 3), *range(0x02, 0x18, 3), *range(0x00, 0x94, 3), 0x96]  # fan 1, fan 2, back, ring, logo


def described(way="o", size=64, page=0xFF00):
    return descriptor(page, 1, ("i", 64, 0), (way, size, 0))  # made up but for the page


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 65), described("o", 63), described("f", 64)]
OTHERS = [("2516:01b5", "", 0), ("2516:01b5", "", 2), ("2516:01b4", "", 1), ("2516:0051", "", 1), ("1532:01b5", "", 1),  # 0051: AMD Wraith Prism
          ("2516:01b5", "", 1, {"descriptor": described(page=0xFF01)})]
GAP, FPS = 1, 20  # chosen by this project: the source only waits for the answers
MARK = 6  # up to the number of the first light, which tells the reports of a picture apart
VERSION = 0


def report(*start):
    return "o", pad(65, [0, *start])


ANSWERS = [f"o 00{start} {start}{'00' * (64 - len(start) // 2)}" for start in ("4103", "5128", "c001", "1220")]  # made up: the beginning again
OPENING, CLOSING = [report(0x41, 3), report(0x51, 0x28)], []
COLORS = []
for first in range(0, LIGHTS, 15):
    some = range(first, min(first + 15, LIGHTS))
    COLORS.append((*report(0xC0, 1, len(some), 0, *(byte for i in some for byte in (NUMBERS[i], 0, 0, 0))), rgb_at(6, 4, some)))
COLORS[-1] = (*COLORS[-1][:2], {6: 270})  # the logo's green and blue stay 0
_frame, _, _valid = family(COLORS, also=[*OPENING, report(0x12, 0x20)])


def logo(rgb):
    return bytes(rgb[:270]) + bytes([max(rgb[270:273]), 0, 0])


def frame(rgb):
    return _frame(logo(rgb))


def part(light, rgb):
    return frame(rgb)


def valid(way, r):
    return _valid(way, r)


good = frame(bytes(range(1, 256)) + bytes(18))[0]
NEVER = [
    *spoiled(good), *spoiled(OPENING[0]), report(0x41), report(0x41, 0x80), report(0x41, 2), report(0x41, 3, 1), report(0x50, 0x55),  # other modes, save
    report(0x51, 0x28, 0, 0, 0xE0), report(0x51), report(0x51, 0x2C, 1, 0, 5, 0xFF, 0, 1, 0xFF, 0xFF, 0, 0xFF), report(0x51, 0xA0, 1, 0, 0, 3, 0, 0, 5, 6),  # effects
    report(0xC0, 1), report(0xC0, 1, 16, *good[1][4:]), report(0xC0, 1, 14, *good[1][4:]), report(0xC0, 0, 15, *good[1][4:]), report(0xC0, 1, 15, 1, *good[1][5:]),
    report(0xC0, 1, 1, 0, 0x96, 9, 9, 0), report(0xC0, 1, 1, 0, 0x96, 9, 0, 9), report(0xC0, 1, 1, 0, 0x97, 9), report(0xC0, 1, 1, 0, 0x96, 9, 0, 0, 1),
    report(0x12), report(0x01, 2), report(0)]
