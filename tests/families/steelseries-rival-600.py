"""What a SteelSeries Rival 600 should get, written from rivalcfg (commit 189ff05f):
devices/rival600.py and handlers/rgbgradient.py (process_value) for one plain color, and not from the driver."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1724", "0100", 0, 8
OTHERS = [("1038:1146", "0100", 0), ("1038:1724", "0100", 1), ("1038:1724", "0100", 2), ("1038:1725", "0100", 0), ("1532:1724", "0100", 0)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 64, 0), ("o", 64, 0), ("f", 64, 0))  # made up
ANSWERS, OPENING, VERSION = ["o 001000 2101"], [("o", bytes([0, 0x10, 0]))], 0  # its version, asked before anything else: libratbag protocol 3. rivalcfg has no question for it
GAP, FPS = 2, 25  # chosen by this project


def steady(led):
    """05 00, then a header of 28: the led twice, 1000 ms, repeat 1, no trigger, one color; the color, and again at position 0."""
    head = bytearray(28)
    head[0], head[5], head[6:8], head[22], head[27] = led, led, (1000).to_bytes(2, "little"), 1, 1
    return "f", bytes([0, 5, 0]) + head + bytes(7), {**rgb_at(31, 3, [led]), **rgb_at(34, 3, [led])}


COLORS = [steady(led) for led in range(8)]
frame, part, valid = family(COLORS, also=OPENING)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), steady(8)[:2], ("f", COLORS[0][1][:-1] + b"\1"), ("f", COLORS[0][1][:34] + b"\1" + COLORS[0][1][35:]),
         *((way, bytes([0, start, 0])) for way in "of" for start in (9, 3, 4, 0x31)), ("o", bytes([0x1C, 0x27, 0, 1, 9, 9, 9])), ("o", bytes([0, 0x1C, 0x27, 0, 1, 9, 9, 9]))]
# a ninth light, a color at another position, two different colors; save, sensitivity, polling rate, buttons; OpenRGB's color for it
