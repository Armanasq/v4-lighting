"""What a SteelSeries Rival 100 should get, written from OpenRGB's SteelSeriesController (commit a4d6ce27):
SteelSeriesRivalController.cpp lines 97-330, and not from the driver.
rivalcfg (commit 189ff05f) devices/rival100.py has the same bytes, but without the zeros behind them."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1702", "0100", 0, 1
OTHERS = [("1038:1146", "0100", 0), ("1038:1702", "0100", 1), ("1038:1702", "0100", 2), ("1038:1703", "0100", 0), ("1532:1702", "0100", 0)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("o", 9, 0))  # made up
ANSWERS, OPENING, VERSION = [], [], 0
GAP, FPS = 2, 25  # chosen by this project
MARK = 3  # bytes in front of the first color
COLORS = [("o", pad(10, [0, 5, 0]), rgb_at(3, 3, range(1)))]
frame, part, valid = family(COLORS, [("o", pad(10, [0, 7, 0, 1]))])  # the steady effect
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), *(("o", pad(10, start)) for start in (
    [0, 9], [0, 3, 1, 1], [0, 3, 2, 1], [0, 4, 0, 1], [0, 0x0B], [0, 7, 0, 3], [0, 7, 1, 1], [0, 5, 1], [0, 8, 1, 9, 9, 9]))]
# save, sensitivity (two), polling rate, a button, pulsating, the Rival 300's effect and color
