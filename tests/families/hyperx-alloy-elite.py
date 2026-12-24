"""What a HyperX Alloy Elite RGB should get, written from OpenRGB (commit a4d6ce27),
HyperXKeyboardController/HyperXAlloyEliteController: both .cpp files (SetLEDsDirect), and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0951:16be", "0100", 2, GRID
OTHERS = [("0951:16be", "0100", 0), ("0951:16be", "0100", 1), ("0951:16bf", "0100", 2), ("1532:16be", "0100", 2)]
DESCRIPTOR = descriptor(0xFF01, 1, ("i", 8, 7), ("f", 263, 7))  # made up
# The source repeats the colors all the time, as the device goes back by itself without them: nothing to close.
ANSWERS, OPENING, CLOSING, VERSION = [], [], [], 0
GAP, FPS = 10, 20  # chosen by this project
KEYS = r"""Esc ` Tab Caps LShift LCtrl F12 = F9 9 O L , Menu Enter ← F1 1 Q A LShift Win Prt F10 0 P ; . Enter ↓ F2 2 W S Z LAlt Scr Bksp F11
- [ ' / → F3 3 E D X Pau Del KP7 KPNum KP6 F4 4 R F C Space Ins End KP8 KP/ KP1 F5 5 T G V Hm PgD KP9 KP* KP2 F6 6 Y H B PgU
RShift KP- KP3 F7 7 U J N RAlt ] RCtrl KP4 KP+ KP0 F8 8 I K M Fn \ ↑ KP5 KPEnt KP.""".split()
AT = [*range(0x08, 0x1F), *range(0x20, 0x25), *range(0x26, 0x35), *range(0x37, 0x3D), 0x3E, 0x3F, 0x41, 0x44, 0x45, *range(0x48, 0x50), 0x51, 0x54, 0x55,
      *range(0x58, 0x5D), 0x5E, 0x5F, 0x61, 0x64, 0x65, *range(0x68, 0x6D), 0x6E, 0x6F, 0x74, 0x75, *range(0x78, 0x80), 0x81, 0x84, 0x85, *range(0x88, 0x90), 0x91, 0x94, 0x95]
EXTRA = r"""Strip1 Strip2 Strip3 Strip4 Strip5 Strip6 Strip7 Strip8 Strip9 Strip10 Strip11 Strip12 Strip13 Strip14 Strip15 Strip16 Strip17
Strip18 Prev Play Next Mute""".split()
MORE_AT = [  # their red, green and blue in the fourth report
    "08 48 88 09 89 0A 8A 0B 8B 0C 8C 0D 8D 0E 8F 8E 0F 4F 92 13 93 12", "29 28 78 19 79 1A 7A 1B 7B 1C 7C 1D 7D 1E 6E 7E 1F 6F 82 23 83 22",
    "39 38 68 3A 69 2A 6A 2B 6B 2C 6C 2D 6D 2E 5E 5D 2F 5F 72 33 73 32"]
COLORS = [("f", pad(264, [7, 0x16, 1 + c, 0xA0]), {at: light * 3 + c for at, light in zip(AT, cells(KEYS), strict=True)}) for c in range(3)]  # red, green, blue
COLORS.append(("f", pad(264, [7, 0x16, 4, 0xA0]), {at: light * 3 + c for c in range(3) for at, light in zip(bytes.fromhex(MORE_AT[c]), cells(EXTRA), strict=True)}))
frame, part, valid = family(COLORS, whole=True)
NEVER = [*spoiled(COLORS[0][:2]), *(("f", pad(264, start)) for start in (
    [7, 0x16, 5, 0xA0], [7, 0x16, 0, 0xA0], [7, 0x16, 1, 0xA1], [7, 6, 1, 1, 0xA0], [7, 2, 1, 0, 0xA0], [7, 1, 1, 0, 0, 0, 0, 0, 3, 1], [7, 3, 1, 100], [7, 0x16, 1, 0xA0, 1])),
         ("f", pad(65, [0, 4, 0xF2]))]
# a channel too many, channel 0, a wrong mark; stored colors, an effect, the profile, brightness; a byte that is always 0; a newer keyboard's
