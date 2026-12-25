"""What a Thermaltake Poseidon Z RGB should get, written from OpenRGB (commit a4d6ce27), ThermaltakePoseidonZRGBController:
ThermaltakePoseidonZRGBController.cpp lines 18-25 and 75-125 (SetLEDsDirect), the order of the keys from its RGBController lines 41-147,
and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "264a:3006", "", 1, GRID
DESCRIPTOR = descriptor(0xFF01, 1, ("f", 263, 7))  # made up, apart from the page and the size
OTHERS = [("264a:3006", "", 0), ("264a:3006", "", 2), ("264a:3007", "", 1), ("1532:3006", "", 1),
          (ID, "", 1, {"descriptor": descriptor(0xFF01, 1, ("f", 64, 7))}), (ID, "", 1, {"descriptor": descriptor(0xFF00, 1, ("f", 263, 7))})]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 5, 20  # the source waits 5 ms between the two
ONCE = True  # the source repeats nothing
CHANGED = 4 * 22 + 1  # left Shift: the grid has cells without a key, where nothing would change
KEYS = {  # the place of the first, and the keys from there on: columns of the keyboard with gaps
    0x08: "Esc ` Tab Caps LShift LCtrl ← Ins F1 1 Q A", 0x15: "Win ↓ Del F2 2 W S", 0x1D: "LAlt → Hm F3 3 E D Z", 0x26: "↑ End F4 4 R F X Space KP4 PgU F5 5 T G C",
    0x36: "KP1 PgD F6 6 Y H V", 0x3E: "KP2 KPNum F7 7 U J B", 0x46: "KP0 KP7 F8 8 I K N",
    0x4E: "KP6 KP/ F9 9 O L M RAlt KP3 KP8 F10 0 P ; , Fn KP. KP* F11 - [ ' .", 0x66: "KP+ KP9 F12 = ]", 0x6C: "/ Menu", 0x6F: "KP- Prt", 0x72: "\\ Enter",
    0x75: "RCtrl KPEnt KP5 Scr", 0x7C: "RShift", 0x80: "Pau Bksp"}
PLACES = [(first + n, light * 3) for first, keys in KEYS.items() for n, light in enumerate(cells(keys.split()))]
COLORS = [("f", pad(264, [7, 0x0E, 1, 1]), {at + half: i + c for at, i in PLACES for half, c in ((0, 0), (128, 1))}),  # red and green
          ("f", pad(264, [7, 0x0E, 1, 2]), {at: i + 2 for at, i in PLACES})]  # blue
frame, part, valid = family(COLORS, whole=True)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), *spoiled(COLORS[1][:2]),
         *(("f", pad(264, [7, 2, profile, 0, 0, 0, 0, 0, profile, 0, way, 0, mode, 4, 0, 0, 8, 0, 5, 0x50])) for profile in range(1, 6) for way in (0, 1) for mode in range(5)),  # effects
         *(("f", pad(264, [7, 9, profile, channel])) for profile in range(1, 6) for channel in range(1, 4)),  # the colors that a profile keeps
         *(("f", b"\x07\x09\x01" + bytes([channel]) + COLORS[1][1][4:9] + b"\xff" * 121 + bytes(134)) for channel in range(1, 4)),
         *(("f", pad(264, [7, 0x0E, profile, half])) for profile in range(256) for half in (1, 2) if profile != 1), *(("f", pad(264, [7, 0x0E, 1, half])) for half in range(256) if half not in (1, 2)),
         *(("f", pad(264, [7, n])) for n in range(256) if n != 0x0E), ("f", pad(65, [7, 0x0E, 1, 1])), ("f", b"\x07\x0e"),
         # every byte that is no color, with another value: headers, places without a key, blue's second half, the end
         *(r for way, b, places in COLORS for at in range(264) if at not in places for r in [(way, b[:at] + bytes([b[at] ^ 1]) + b[at + 1:])] if not valid(*r))]
