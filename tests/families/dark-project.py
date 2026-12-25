"""What a Dark Project KD3B V2 (ANSI) should get, written from OpenRGB (commit a4d6ce27), DarkProject:
DarkProjectKeyboardController.cpp lines 16-46 and 83-105, the order of the keys from RGBController_DarkProjectKeyboard.cpp lines 25-119,
and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, family, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "195d:2061", "", 2, GRID
DESCRIPTOR = bytes.fromhex("06c2ff0904a1018508150026ff00750895ff0902b10209029102c0")  # of a real one, from the plan
OTHERS = [("195d:2061", "", 0), ("195d:2061", "", 1), ("195d:2061", "", 3), ("195d:2060", "", 2), ("1532:2061", "", 2),
          (ID, "", 2, {"descriptor": DESCRIPTOR.replace(b"\x95\xff", b"\x95\x40")}), (ID, "", 2, {"descriptor": DESCRIPTOR.replace(b"\xc2\xff", b"\x01\xff")})]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 1, 20  # chosen by this project: the source has no pause
ONCE = True  # the source repeats nothing
CHANGED = 4 * 22 + 1  # left Shift: the grid has cells without a key, where nothing would change
# The places 0 to 101 by columns of the keyboard, six in each. The source has no key at "--".
KEYS = r"""` Tab Caps LShift LCtrl Esc  1 Q A -- Win F1  2 W S Z LAlt F2  3 E D X -- F3  4 R F C -- F4  5 T G V Space F5  6 Y H B -- F6  7 U J N -- F7
8 I K M RAlt F8  9 O L , Fn F9  0 P ; . Menu F10  - [ ' / -- F11  = ] -- -- RCtrl F12  Bksp \ Enter RShift -- Prt  Ins Del -- -- ← Scr
Hm End -- ↑ ↓ Pau  PgU PgD -- -- → --""".split()
PLACES = [(at, light * 3) for at, light in enumerate(cells(KEYS)) if light is not None]
COLORS = [("o", pad(256, [8, 7, 0, 0]), {at + first: i + c for at, i in PLACES for first, c in ((5, 0), (107, 1))}),  # red and green
          ("o", pad(256, [8, 7, 0, 1]), {at + 5: i + 2 for at, i in PLACES})]  # blue
frame, part, valid = family(COLORS, whole=True)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), *spoiled(COLORS[1][:2]), *(("o", pad(256, [8, 7, 0, n])) for n in range(2, 256)), *(("o", pad(256, [8, n])) for n in range(256) if n != 7),
         *(("f", pad(256, [8, n])) for n in range(256)), ("o", pad(65, [8, 7])), ("o", pad(257, [0, 8, 7])), ("o", b"\x08\x07"),
         # every byte that is no color, with another value: headers, places without a key, blue's second half, the end
         *(r for way, b, places in COLORS for at in range(256) if at not in places for r in [(way, b[:at] + bytes([b[at] ^ 1]) + b[at + 1:])] if not valid(*r))]
