"""What a HYTE Keeb TKL should get, written from the sources and not from the driver.

 OpenRGB a4d6ce27  HYTEKeyboardController.cpp lines 55-201; RGBController_HYTEKeyboard.cpp lines 18-58 (keys and their places) and 140-165.
 HYTE's service    KeebProtocol.cs (commands), KeebHub.cs 497-525 (the same stream), KeebLayout.cs 77-118 (where the underglow sits, 51 lights) and 213-274 (keys
                   of both models), KeebLightingFrameWriter.cs (30 a second), LinuxHidParseTests.cs (how the descriptor of a real one begins, "hidraw2").
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, family, pad, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "3402:0300", "", 2, GRID


def described(page, usage, feature=8, out=64):
    """Its beginning is that of a real one. The rest is made up from the sizes: 64 bytes in and out, a feature of 8."""
    return bytes([0x06, *page.to_bytes(2, "little"), 0x09, usage, 0xA1, 1, 0x15, 0, 0x26, 255, 0, 0x75, 8, 0x95, 64, 9, 1, 0x81, 2, 0x95, out, 9, 1, 0x91, 2, 0x95, feature, 9, 1, 0xB1, 2, 0xC0])


DESCRIPTOR = described(0xFF11, 0xF0)
OTHERS = [("3402:0300", "", 0), ("3402:0300", "", 1), ("3402:0300", "", 3), ("3402:0301", "", 2), ("3402:0400", "", 2), ("1532:0300", "", 2),
          *((ID, "", 2, {"descriptor": other}) for other in (described(0xFF10, 1), described(0xFF11, 1), described(0xFF11, 0xF0, feature=7), described(0xFF11, 0xF0, out=32)))]
# It shows its own effect again when no frames come: nothing to close.
ANSWERS, OPENING, CLOSING, VERSION = [], [], [], 0
GAP, FPS = 1, 30  # the source has no pause between reports
CHANGED = 4 * 22 + 1  # left Shift: the grid has cells without a key, where nothing would change
# The 128 places of the stream. ISO has 75 and 85, ANSI has 55. The space bar has five lights; 77, 78, 79, 98 and 100 are the media keys.
KEYS = r"""Esc -- F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 Prt Scr Pau -- -- -- --  ` 1 2 3 4 5 6 7 8 9 0 - = Bksp Ins Hm PgU -- -- -- --
Tab Q W E R T Y U I O P [ ] \ Del End PgD -- -- -- --  Caps A S D F G H J K L ; ' Enter Enter Esc Esc F1 -- -- -- --
LShift LShift Z X C V B N M , . / -- RShift F2 ↑ F3 -- -- -- --  LCtrl Win LAlt -- Space Space Space Space Space -- RAlt Fn Menu RCtrl ← ↓ → -- -- -- -- -- --""".split()
TOP = "Esc Esc F1 F2 F3 F4 F4 F5 F6 F7 F8 F8 F9 F10 F11 F12 Prt Scr Pau".split()  # the edges of the board, from left to right and from top to bottom
BOTTOM = "LCtrl Win LAlt LAlt Space Space Space Space Space Space RAlt RAlt Fn Menu RCtrl RCtrl ← ↓ →".split()
LEFT, RIGHT = "Esc ` Tab Caps LShift LCtrl".split(), "Pau PgU PgD PgD ↑ →".split()
# The strip begins at the middle of the top edge and runs to the left, down, along the bottom, up and back. Then the scroll wheel, and 13 places without a light.
UNDERGLOW = [*TOP[9::-1], *LEFT, *BOTTOM, *RIGHT[::-1], *TOP[:9:-1], "Esc"] + ["--"] * 13


def stream(command, lights, pages):
    """A feature report, then the colors, three bytes each and one after the other, cut into pages of 64."""
    places = {i * 3 + c: light * 3 + c for i, light in enumerate(lights) if light is not None for c in range(3)}
    return [("f", pad(9, [0, 4, command]), {})] + [("o", bytes(65), {1 + at % 64: i for at, i in places.items() if at // 64 == page}) for page in range(pages)]


COLORS = stream(0xF0, cells(KEYS), 6) + stream(0xF1, cells(UNDERGLOW), 3)
frame, part, valid = family(COLORS, whole=True)
PAGES = [report for report in COLORS if report[0] == "o"]
NEVER = [
    *(("f", pad(9, [0, way, what])) for way in range(256) for what in (2, 5, 6, 0xF0, 0xF1, 0xF2, 0xF3) if (way, what) not in ((4, 0xF0), (4, 0xF1))),  # 84 reads
    *(("f", pad(9, [0, 4, what])) for what in range(256) if what not in (0xF0, 0xF1)),  # settings 06, profile 02, layers F2, macros F3
    *(("f", pad(9, [0, 4, 0xF2, profile, layer])) for profile in (0, 1) for layer in range(4)), *(("f", pad(9, [0, 4, 0xF3, 0, macro])) for macro in range(32)), *(("f", pad(9, [0, 4, 2, profile])) for profile in range(2)),
    *(("f", pad(9, [0, 4, command, *bytes(place), 1])) for command in (0xF0, 0xF1) for place in range(6)), ("f", pad(65, [0, 4, 0xF0])), ("o", pad(9, [0, 4, 0xF0])), ("o", bytes(64)), ("o", bytes(66)),
    *(r for report in COLORS for r in spoiled(report[:2])),
    # A page says nothing about itself. These have a color for one light too many, with all lights of the page lit, each in another color.
    *(r for _, b, places in PAGES for at in range(1, 65) if at not in places for r in [("o", bytes(1 if i == at else 7 + places[i] % 239 if i in places else 0 for i in range(65)))] if not valid(*r))]
