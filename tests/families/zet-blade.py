"""What a ZET Blade Optical keyboard should get, written from OpenRGB (commit a4d6ce27) ZETBladeOpticalController.cpp SetLEDDirect, PrepareHeader and
SKIP_INDICES, its header, RGBController_ZETBladeOptical.cpp (the names of the keys, brightness 4 of 4), ZETKeyboardControllerDetect.cpp line 44, and not from the driver.

Output reports of 65 bytes: 04 AE 01 00 00, 1C for the user's own picture, 02, 04 for the brightness, FF, and then 80 + the number of a key and its color, 12 times.
Behind the 104th comes an FF. The keyboard numbers 21 places in a row, and those without a key are left out."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import cells, descriptor, family, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "2ea8:2125", "0100", 1, 132
OTHERS = [*(("2ea8:2125", "0100", i) for i in (0, 2, 3)), ("2ea8:2124", "0100", 1), ("2ea8:2126", "0100", 1), ("1532:2125", "0100", 1)]


def described(way="o", size=64, number=4, page=0xFF00):
    return descriptor(page, 1, (way, size, number))  # made up


DESCRIPTOR = described()
WRONG_SIZES = [described("f"), described(size=63), described(size=65), described(number=5), described(page=0xFF01)]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS, MARK = 12, 5, 10  # the source's 12 ms
KEEPS = True  # the source marks this mode with "automatic save"
NUMBERS = {
    0: "Esc", 2: "F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Scr Pau", 21: "` 1 2 3 4 5 6 7 8 9 0 - = Bksp Ins Hm PgU KPNum KP/ KP* KP-",
    42: "Tab Q W E R T Y U I O P [ ] \\ Del End PgD KP7 KP8 KP9 KP+", 63: "Caps A S D F G H J K L ; '", 76: "Enter", 80: "KP4 KP5 KP6", 84: "LShift", 86: "Z X C V B N M , . /",
    97: "RShift", 99: "↑", 101: "KP1 KP2 KP3 KPEnt LCtrl Win LAlt", 110: "Space", 114: "RAlt Fn", 117: "Menu RCtrl ← ↓ → KP0", 124: "KP."}
KEYS = [(first + i, name) for first, names in NUMBERS.items() for i, name in enumerate(names.split())]
PLACES = cells([name for _, name in KEYS])
assert len(KEYS) == len(set(PLACES)) == 104 and None not in PLACES
COLORS = []
for at in range(0, 104, 12):
    some = KEYS[at:at + 12]
    body = bytes([4, 0xAE, 1, 0, 0, 0x1C, 2, 4, 0xFF, *(byte for number, _ in some for byte in (0x80 + number, 0, 0, 0)), *([0xFF] if len(some) < 12 else [])])
    COLORS.append(("o", body.ljust(65, b"\0"), rgb_at(10, 4, PLACES[at:at + 12])))
frame, part, valid = family(COLORS, whole=True)
CLOSING = frame(soft(LIGHTS))  # no way back in the source


def changed(at, byte, report=0):
    base = COLORS[report][1]
    return "o", base[:at] + bytes([byte]) + base[at + 1:]


NEVER = [*(wrong for one in COLORS for wrong in spoiled(one[:2])), *(changed(5, mode) for mode in range(256) if mode != 0x1C), *(changed(7, bright) for bright in range(256) if bright != 4),
         *(changed(at, 0x55) for at in (0, 1, 2, 3, 4, 6, 8, 9, 13, 53, 57, 60, 64)), changed(41, 0, 8), changed(45, 0xFF, 8), ("o", bytes([4, 0xAE, 1, 0, 0, 2, 2, 4, 1]) + bytes(56))]
