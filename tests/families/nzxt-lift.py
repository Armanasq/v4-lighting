"""What an NZXT Lift should get, written from OpenRGB (commit a4d6ce27) and not from the driver: NZXTMouseController/NZXTMouseController.cpp SetLEDs lines
61-112; NZXTMouseControllerDetect.cpp 20-41: interface 0, page FFCA usage 1; RGBController_NZXTMouse.cpp SetupZones 54-93: lights 0-2 are "Left LED 0" to 2 and
3-5 "Right LED 0" to 2, which does not say what end is the front. In the report they stand as left 2, left 1, left 0, right 0, right 1, right 2.

By hand, left 0 11 22 33: 43 AE 00 10 02 3F, 18 zeros, 06 at 24, 8 zeros, 11 22 33 at 33, zeros up to 64.
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1e71:2100", "0100", 0, 6
SIZES = ("i", 63, 0x43), ("o", 63, 0x43)
DESCRIPTOR = descriptor(0xFFCA, 1, *SIZES)
OTHERS = [*((ID, RELEASE, n) for n in (1, 2, 3)), *((number, RELEASE, 0) for number in ("1e71:20ff", "1e71:2101", "1e71:2001", "1e71:2106", "1532:2100")),
          *((ID, RELEASE, 0, {"descriptor": wrong}) for wrong in (
              descriptor(0xFFCB, 1, *SIZES), descriptor(0xFFCA, 2, *SIZES), descriptor(0xFFCA, 1, ("o", 64, 0x43)), descriptor(0xFFCA, 1, ("o", 31, 0x43)),
              descriptor(0xFFCA, 1, ("f", 63, 0x43)), descriptor(0xFFCA, 1, ("o", 63, 0x44))))]
ANSWERS, OPENING, VERSION = [], [], 0  # the source asks for the version and waits for it without an end; this project does not
GAP, FPS = 2, 20  # chosen by this project
MARK = 6
ONCE = True  # never repeated
BASE = pad(24, [0x43, 0xAE, 0, 0x10, 2, 0x3F]) + b"\6" + bytes(39)
COLORS = [("o", BASE, {at + c: light * 3 + c for light, at in enumerate((33, 29, 25, 37, 41, 45)) for c in range(3)})]
frame, part, valid = family(COLORS)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: a soft white stays
HAND = [("o", bytes.fromhex("43ae0010023f") + bytes(18) + b"\6" + bytes(8) + b"\x11\x22\x33" + bytes(28))]
FIRST = pad(18, [0x11, 0x22, 0x33])
assert frame(FIRST) == HAND and len(HAND[0][1]) == 64
PICTURES = [(FIRST, HAND)] + [(bytes(light * 3) + b"\7\7\7" + bytes(15 - light * 3), [("o", BASE[:at] + b"\7\7\7" + BASE[at + 3:])]) for light, at in ((2, 25), (3, 37), (5, 45))]


def changed(at, byte):
    return "o", BASE[:at] + bytes([byte]) + BASE[at + 1:]


NEVER = [*spoiled(COLORS[0][:2]), ("o", pad(64, [0x43, 0x81, 0, 1])), changed(1, 0x81), changed(1, 0xAF), changed(2, 1), changed(3, 1), changed(4, 1), changed(4, 3), changed(5, 0x7F),
         changed(5, 0x1F), changed(6, 1), changed(24, 5), changed(24, 7), changed(28, 1), changed(32, 1), changed(48, 1), changed(49, 9), changed(63, 1), ("o", pad(64, [0x2A, 4, 1, 1]))]
# the question for the version, other commands, masks and numbers of lights, bytes between and behind the colors, a color of NZXT's hubs
KEEPS = "unknown"  # no source shows that it is not stored
