"""What a Cougar 700K EVO should get, written from OpenRGB (commit a4d6ce27), CougarController/CougarKeyboardController:
CougarKeyboardController.cpp lines 18-55 (numbers of the keys) and 158-202 (SetLedsDirect), the order of the keys from RGBController_CougarKeyboard.cpp
lines 31-152, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "060b:7010", "", 3, GRID
DESCRIPTOR = descriptor(0xFF00, 1, ("i", 64, 0), ("o", 64, 0))  # made up, apart from the page, the usage and the size
OTHERS = [("060b:7010", "", 0), ("060b:7010", "", 1), ("060b:7010", "", 2), ("060b:7011", "", 3), ("12cf:7010", "", 3), ("12cf:0412", "", 3), ("1532:7010", "", 3),
          (ID, "", 3, {"descriptor": descriptor(0xFF00, 1, ("i", 64, 0), ("o", 32, 0))}), (ID, "", 3, {"descriptor": descriptor(0xFF01, 1, ("i", 64, 0), ("o", 64, 0))})]
ANSWERS, OPENING, VERSION = [], [], 0
BLIND = True  # OpenRGB reads nothing from it, and its page and size, FF00 usage 1 with 64 bytes, are just those of the stranger
GAP, FPS = 1, 20  # the source waits 1 ms after each
MARK = 9  # bytes in front of the first key
ONCE = True  # the source repeats nothing
CHANGED = 4 * 22 + 1  # left Shift: the grid has cells without a key, where nothing would change
EXTRA = {"Play": 18, "VolDown": 19, "VolUp": 20, "Mute": 21, "G1": 22, "G2": 44, "G3": 66, "G4": 88, "G5": 110}  # cells
KEYS = {  # in the order of the source, with its number for each key
    "Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Scr Pau Play VolDown VolUp Mute": [0, 9, 18, 27, 36, 45, 54, 63, 72, 81, 90, 99, 108, 117, 126, 15, 135, 140, 141, 142],
    "` 1 2 3 4 5 6 7 8 9 0 - = Bksp Ins Hm PgU KPNum KP/ KP* KP-": [1, 10, 19, 28, 37, 46, 55, 64, 73, 82, 91, 100, 109, 127, 128, 24, 33, 42, 51, 60, 69],
    "Tab Q W E R T Y U I O P [ ] \\ Del End PgD KP7 KP8 KP9 KP+": [2, 11, 20, 29, 38, 47, 56, 65, 74, 83, 92, 101, 110, 119, 129, 78, 87, 96, 105, 16, 25],
    "Caps A S D F G H J K L ; ' Enter KP4 KP5 KP6": [3, 12, 21, 30, 39, 48, 57, 66, 75, 84, 93, 102, 120, 34, 43, 52],
    "LShift Z X C V B N M , . / RShift ↑ KP1 KP2 KP3 KPEnt": [4, 22, 31, 40, 49, 58, 67, 76, 85, 94, 103, 121, 130, 70, 79, 88, 106],
    "LCtrl Win LAlt Space RAlt Menu Fn RCtrl ← ↓ → KP0 KP. G1 G2 G3 G4 G5": [5, 14, 23, 50, 86, 95, 104, 113, 122, 131, 132, 133, 97, 147, 148, 149, 150, 151]}
LEDS = [(value, EXTRA[key] if key in EXTRA else cells([key])[0]) for keys, values in KEYS.items() for key, value in zip(keys.split(), values, strict=True)]


def report(flag, leds):
    """14 2C 0B, speed 255, brightness 100, which report (1 first, 2 more, 3 last), then 14 x (number, red, green, blue)."""
    return "o", pad(65, [0, 0x14, 0x2C, 0x0B, 0, 0xFF, 0x64, 0, flag, *(byte for value, _ in leds for byte in (value, 0, 0, 0))]), {
        10 + i * 4 + c: light * 3 + c for i, (_, light) in enumerate(leds) for c in range(3)}


# 113 lights: 8 reports of 14 and one with the last light. The source does not clear its buffer, so after G5 it has the 13 lights again that stood there in the
# report before, with their same colors. Zeros there would not be "nothing" but 13 times: Esc (number 0) black.
COLORS = [report(1 if n == 0 else 2, LEDS[n * 14:][:14]) for n in range(8)] + [report(3, LEDS[112:] + LEDS[99:112])]
frame, part, valid = family(COLORS, whole=True)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
SAVE = [("o", pad(65, [0, 0x12, 2])), ("o", pad(65, [0, 0x14, 0, 0, 0, 1, 0])), ("o", pad(65, [0, 0x12, 3]))]
NEVER = [*SAVE, *(("o", pad(65, [0, 0x12, n])) for n in range(256)), *(("o", pad(65, [0, 0x14, 0, 0, 0, profile, light])) for profile in range(4) for light in range(3)),
         *(("o", pad(65, [0, 0x14, 0x2C, mode, 0, 5, 100, chance, way, 0, 255, 255, 255])) for mode in range(13) for chance in range(3) for way in (0, 4)),  # effects, off
         ("o", pad(65, [0, 0x14, 0x2C, 4, 0, 5, 100, 0, 0, 2, 5, 20, 255, 0, 0, 40, 127, 0, 0, 60, 15, 0, 0, 80, 127, 0, 0, 100, 255, 0, 0])),  # the wave
         *(("o", pad(65, [0, n, 0x2C, 0x0B, 0, 0xFF, 0x64, 0, 1])) for n in range(256)), *(("o", pad(65, [0, 0x14, n, 0x0B, 0, 0xFF, 0x64, 0, 1])) for n in range(256)),
         *((way, b[:8] + bytes([flag]) + b[9:]) for way, b, _ in COLORS for flag in range(256) if flag != b[8]),
         *(("o", COLORS[8][1][:9] + bytes([number, 1, 1, 1]) + COLORS[8][1][13:]) for number in range(256) if number != 151),  # another last light, or one that the source doesn't have
         ("o", pad(65, [0, 0x14, 0x2C, 0x0B, 0, 0xFF, 0x64, 0, 3, 151, 1, 1, 1])),  # Esc 13 times
         *(r for one in COLORS for r in spoiled(one[:2])),
         # every byte that is no color, with another value
         *(r for way, b, places in COLORS for at in range(65) if at not in places for r in [(way, b[:at] + bytes([b[at] ^ 1]) + b[at + 1:])] if not valid(*r))]
