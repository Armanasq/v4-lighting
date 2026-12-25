"""What a HyperX Alloy Origins Core with the ANSI layout should get, written from OpenRGB (commit a4d6ce27),
HyperXKeyboardController/HyperXAlloyOriginsCoreController: HyperXAlloyOriginsCoreController.cpp lines 103-191 and
hyperx_core_default_values in its RGBController; the order of the keys from KeyboardLayoutManager.cpp (tenkeyless), and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "0951:16e6", "0100", 2, GRID
OTHERS = [("0951:16e6", "0100", 0), ("0951:16e6", "0100", 1), ("0951:16e8", "0100", 2), ("1532:16e6", "0100", 2)]
DESCRIPTOR = descriptor(0xFF90, 0xFF00, ("i", 64, 0), ("o", 64, 0))  # made up
# The source repeats the colors all the time, as the device goes back by itself without them: nothing to close.
# Asked before anything else: GetVariant() there. The answer has the version, the name and the layout; its first bytes are made up.
ANSWERS, OPENING, CLOSING, VERSION = [f"o 0010 {pad(64, [0x10, 0, 0, 60]).hex()}"], [("o", pad(65, [0, 0x10]))], [], 0
GAP, FPS = 1, 25  # chosen by this project
KEYS = {  # a key's place among 94 colors
    'Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Scr Pau': [*range(0, 8), *range(48, 56)],
    '` 1 2 3 4 5 6 7 8 9 0 - = Bksp Ins Hm PgU': [*range(8, 17), *range(56, 64)],
    'Tab Q W E R T Y U I O P [ ] \\ Del End PgD': [*range(17, 25), *range(64, 73)],
    "Caps A S D F G H J K L ; ' Enter": [*range(25, 33), 73, 74, 75, 76, 78],
    'LShift Z X C V B N M , . / RShift ↑': [33, *range(35, 41), 79, 80, 81, 82, 84, 85],
    'LCtrl Win LAlt Space RAlt Fn Menu RCtrl ← ↓ →': [41, 42, 43, 45, *range(86, 93)],
}


def reports():
    """380 bytes: in every 48 bytes 2 x (6 + 2 empty) green, the same of red, the same of blue. Sent in pieces of 60."""
    places = {}
    for names, values in KEYS.items():
        for light, value in zip(cells(names.split()), values, strict=True):
            at = value // 12 * 48 + value // 6 % 2 * 8 + value % 6
            places.update({at: light * 3 + 1, at + 16: light * 3, at + 32: light * 3 + 2})
    found = []
    for number, first in enumerate(range(0, 380, 60)):
        size = min(60, 380 - first)
        found.append(("o", pad(size + 5, [0, 0xA2, number, 0, size]), {at - first + 5: i for at, i in places.items() if first <= at < first + size}))
    return found


COLORS = reports()
frame, part, valid = family(COLORS, whole=True, also=OPENING)
NEVER = [*spoiled(COLORS[0][:2]), ("o", pad(65, [0, 0xA2, 7, 0, 60])), ("o", pad(65, [0, 0xA2, 6, 0, 60])), ("o", pad(65, [0, 0xA2, 0, 0, 20])), ("o", pad(65, [0, 0xA7, 0, 0, 1, 0xFF])),
         ("o", pad(65, [0, 0x10, 1])), ("o", bytes([0, 0xA2, 0, 0, 60]) + bytes(6) + b"\1" + bytes(53)), ("f", pad(65, [0, 4, 0xF2, 0, 0, 0, 0, 0, 0, 9]))]
# a piece too many, wrong sizes, brightness, the question with one byte more, a color in an empty place, a sister's way to direct lighting
