"""What a Gigabyte AORUS C300 GLASS case should get, written from OpenRGB (commit a4d6ce27) GigabyteAorusPCCaseController.cpp SendColor, SendMode, SendOk and
SetMode (Custom), its header (speed 9 is normal, brightness goes to 9), GigabyteAorusPCCaseControllerDetect.cpp, and not from the driver.

By hand, three feature reports of 9 bytes: 0 01 C8 color 08 01 00; 0 01 C9 01 brightness speed 01 08 00; 0 01 B6 and zeros, which the source calls "Ok"."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1044:7a30", "0100", 0, 1
OTHERS = [*(("1044:7a30", "0100", i) for i in (1, 2, 3)), ("1044:7a31", "0100", 0), ("1044:7a42", "0100", 0), ("1532:7a30", "0100", 0)]


def described(way="f", size=8, page=0xFF01, usage=1):
    return descriptor(page, usage, (way, size, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o"), described(size=7), described(size=64), described(page=0xFF00), described(usage=2)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS, MARK = 5, 10, 3  # chosen by this project; the first color is at byte 3
KEEPS = True  # the source marks all its modes with "automatic save"
COLORS = [("f", bytes([0, 1, 0xC8, 0, 0, 0, 8, 1, 0]), rgb_at(3, 3, [0]))]
SHOW, READY = ("f", bytes([0, 1, 0xC9, 1, 9, 9, 1, 8, 0])), ("f", bytes([0, 1, 0xB6, 0, 0, 0, 0, 0, 0]))
frame, part, valid = family(COLORS, commit=[SHOW, READY], whole=True)
CLOSING = frame(soft(LIGHTS))  # no way back in the source
GOOD = [COLORS[0][:2], SHOW, READY]
NEVER = [*(wrong for one in GOOD for wrong in spoiled(one)), *(("f", bytes([0, 1, command, 0, 0, 0, 8, 1, 0])) for command in range(256) if command != 0xC8),
         *(("f", SHOW[1][:at] + bytes([byte]) + SHOW[1][at + 1:]) for at in range(9) for byte in (2, 3, 10, 255)), *(("f", READY[1][:at] + b"\1" + READY[1][at + 1:]) for at in range(3, 9)),
         *(("f", GOOD[0][1][:at] + b"\2" + GOOD[0][1][at + 1:]) for at in (1, 6, 7, 8))]
