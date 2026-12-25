"""What an XPG Summoner should get, written from OpenRGB (commit a4d6ce27), XPGSummonerKeyboardController:
XPGSummonerController.cpp lines 31-40 and 70-108, RGBController_XPGSummoner.cpp lines 35-43 (places), 66-172 (keys) and 267-289 (four bytes for each),
and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "125f:9418", "", 2, GRID
DESCRIPTOR = descriptor(0xFF01, 1, ("o", 264, 7))  # made up, apart from the page, the usage and the size
OTHERS = [("125f:9418", "", 0), ("125f:9418", "", 1), ("125f:9418", "", 3), ("125f:9419", "", 2), ("1532:9418", "", 2),
          (ID, "", 2, {"descriptor": descriptor(0xFF01, 1, ("o", 64, 7))}), (ID, "", 2, {"descriptor": descriptor(0xFF00, 1, ("o", 264, 7))})]
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 20  # the source waits 2 ms after each
MARK = 6  # bytes in front of the first color
ONCE = True  # the source repeats nothing
CHANGED = 4 * 22 + 1  # left Shift: the grid has cells without a key, where nothing would change
KEYS = {
    "Esc F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Scr Pau": [11, 22, 30, 25, 27, 7, 51, 57, 62, 86, 87, 83, 85, 79, 72, 0],
    "` 1 2 3 4 5 6 7 8 9 0 - = Bksp Ins Hm PgU KPNum KP/ KP* KP-": [14, 15, 23, 31, 39, 38, 46, 47, 55, 63, 71, 70, 54, 81, 102, 118, 110, 92, 100, 108, 109],
    "Tab Q W E R T Y U I O P [ ] \\ Del End PgD KP7 KP8 KP9 KP+": [9, 8, 16, 24, 32, 33, 41, 40, 48, 56, 64, 65, 49, 82, 94, 119, 111, 88, 96, 104, 112],
    "Caps A S D F G H J K L ; ' Enter KP4 KP5 KP6": [17, 10, 18, 26, 34, 35, 43, 42, 50, 58, 66, 67, 84, 89, 97, 105],
    "LShift Z X C V B N M , . / RShift ↑ KP1 KP2 KP3 KPEnt": [121, 12, 20, 28, 36, 37, 45, 44, 52, 60, 69, 122, 115, 90, 98, 106, 114],
    "LCtrl Win LAlt Space RAlt Fn Menu RCtrl ← ↓ → KP0 KP.": [6, 124, 75, 91, 77, 125, 61, 4, 117, 93, 101, 99, 107],
}


def zone(number):
    """Up to 64 x (brightness 100, R, G, B), here with 126 places in two reports. A place without a key stays 0, its brightness too."""
    report, places = bytearray(pad(265, [7, 0xA3, 8, 0, number])), {}
    for keys, values in KEYS.items():
        for light, value in zip(cells(keys.split()), values, strict=True):
            if value // 64 == number:
                at = 6 + value % 64 * 4
                report[at] = 0x64
                places.update({at + 1 + c: light * 3 + c for c in range(3)})
    return "o", bytes(report), places


INIT, COLORS = ("o", pad(265, [7, 0xEA])), [zone(0), zone(1)]
frame, part, valid = family(COLORS, [INIT])  # the first report goes out before the first frame only, and then only the zone that changed
# No way back in the source: soft white. With 07 EA in front, as in each start of OpenRGB: this also runs in a new process after a crash, where nothing was sent yet.
CLOSING = frame(soft(LIGHTS))
NEVER = [*spoiled(INIT), *spoiled(COLORS[0][:2]), *spoiled(COLORS[1][:2]), *(("o", pad(265, [7, 0xA3, 8, 0, n])) for n in range(256)),  # without the brightness, and more zones
         *(("o", pad(265, [7, 0xA3, n])) for n in range(256) if n != 8), *(("o", pad(265, [7, n])) for n in range(256) if n != 0xEA), *(("o", pad(265, [7, 0xEA, n])) for n in range(1, 256)),
         *(("o", bytes(b if b != 0x64 or i < 6 else other for i, b in enumerate(r))) for _, r, _ in COLORS for other in (0, 1, 0x63, 0x65, 0xFF)),
         ("o", pad(65, [7, 0xEA])), ("o", b"\x07\xea"), ("o", INIT[1][:264] + b"\1"),
         # every byte that is no color, with another value: headers, brightness, places without a key, the end
         *(r for way, b, places in COLORS for at in range(265) if at not in places for r in [(way, b[:at] + bytes([b[at] ^ 1]) + b[at + 1:])] if not valid(*r))]
