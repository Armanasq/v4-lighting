"""What a Cooler Master MM712 mouse should get, written from OpenRGB (commit a4d6ce27) CMMM712Controller.cpp SendInitPacket, SetDirectMode and SetLedsDirect,
RGBController_CMMM712Controller.cpp DeviceUpdateLEDs, CoolerMasterControllerDetect.cpp line 466, and not from the driver.

By hand: 0 44 81 02, which the source calls its init packet and sends when it opens the mouse and when it leaves the direct mode; 0 5A 81 02 for the
direct mode, 0 5A 81 01 out of it; 0 5A 81 03 and the color. The source reads an answer to 44 only and does not look at it."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "2516:0169", "0100", 3, 1
OTHERS = [*(("2516:0169", "0100", i) for i in (0, 1, 2)), ("2516:0101", "0100", 3), ("2516:016a", "0100", 3), ("1532:0169", "0100", 3)]


def described(way="o", size=64, page=0xFF0A):
    return descriptor(page, 2, ("i", 64, 0), (way, size, 0))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("o", 63), described("o", 20), described("f", 64), described(page=0xFF00)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # chosen by this project
ONCE = True  # it has a battery
KEEPS = "unknown"  # storing is another report, 54 81 01, but no source says that this one doesn't
INIT, ON, OFF = (("o", pad(65, [0, *start])) for start in ([0x44, 0x81, 2], [0x5A, 0x81, 2], [0x5A, 0x81, 1]))
CLOSING = [OFF, INIT]
COLORS = [("o", pad(65, [0, 0x5A, 0x81, 3]), rgb_at(4, 3, [0]))]
frame, part, valid = family(COLORS, [INIT, ON], also=CLOSING)
HAND = ("o", pad(65, bytes.fromhex("005a8103112233")))
assert frame(b"\x11\x22\x33") == [INIT, ON, HAND]
PICTURES = [(b"\x11\x22\x33", [HAND])]
NEVER = [*spoiled(COLORS[0][:2]), *spoiled(INIT), *spoiled(ON), *spoiled(OFF), ("o", pad(65, [0x54, 0x81, 1])), *(("o", pad(65, [0, *start])) for start in (
    [0x54, 0x81, 1], [0x44, 0x81, 1], [0x44, 0x81, 1, 1], [0x44, 0x81, 2, 1], [0x44, 0x81, 3], [0x44, 0x81], [0x5A, 0x81], [0x5A, 0x81, 2, 1], [0x5A, 0x81, 1, 1], [0x5A, 0x81, 4],
    [0x4C, 0x81, 8, 0], [0x4C, 0x81, 8, 3], [0x4C, 0x81, 4, 0, 0xFF, 0xFF, 2, 9, 8, 7, 0xFF], [0x4C, 0x81, 7], [0x4C, 0x81, 3], [0x5A, 0x80, 3], [0x5B, 0x81, 3], [0x5A, 0x81, 3, 1, 2, 3, 4]))]
# saving, both as the source sends it and as it means it; another profile; effects of the mouse; questions; a fourth color
