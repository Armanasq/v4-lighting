"""What a HyperX Alloy Origins 2 65 should get, written from OpenRGB (commit a4d6ce27),
HyperXKeyboardController/HyperXOrigins2_65Controller: both .cpp files, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import GRID, cells, descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "03f0:0cc2", "0100", 3, GRID
OTHERS = [("03f0:0cc2", "0100", 1), ("03f0:0cc2", "0100", 2), ("03f0:0cc3", "0100", 3), ("1532:0cc2", "0100", 3)]
DESCRIPTOR = descriptor(0xFF90, 0xFF00, ("i", 64, 0x44), ("o", 64, 0x44))  # made up
# The source does not say how the device gets its own effect back: a soft white stays.
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 1, 25  # chosen by this project
KEEPS = "unknown"  # no source shows that it is not stored
KEYS = r"""Esc 1 2 3 4 5 6 7 8 9 0 - = Bksp Del Tab Q W E R T Y U I O P [ ] -- Hm Caps A S D F G H J K L ; ' Enter Enter PgU LShift Z X C V B
N M , . / RShift ↑ -- PgD LCtrl LShift Win LAlt -- Space Space Space -- RAlt Fn ← ↓ →""".split()
COLORS = [("o", pad(65, [0x44, 2, number]), rgb_at(4, 3, cells(KEYS)[number * 20:][:20])) for number in range(4)]
frame, part, valid = family(COLORS, [("o", pad(65, [0x44, 1, 4]))], whole=True)
CLOSING = frame(soft(LIGHTS))
NEVER = [*spoiled(COLORS[0][:2]), ("o", pad(65, [0x44, 2, 4])), ("o", COLORS[3][1][:46] + b"\1" + bytes(18)),
         ("o", pad(65, [0x44, 2, 0, 1])), ("o", pad(65, [0x44, 1, 5])), ("o", pad(65, [0x44, 1])), ("o", pad(65, [0x44, 3])), ("o", pad(65, [0, 1, 4])), ("f", pad(65, [0x44, 1, 4]))]
# a fifth report, a 75th light, a byte that is always 0, other modes and report numbers
