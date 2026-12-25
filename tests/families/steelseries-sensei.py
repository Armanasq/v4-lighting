"""What a SteelSeries Sensei Ten should get, written from rivalcfg (commit 189ff05f):
devices/sensei_ten.py and handlers/rgbgradient.py (process_value) for one plain color, and not from the driver.
OpenRGB's SteelSeriesSenseiController has the same places for the light, the count and the two colors, and no duration."""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "support"))
from families_common import descriptor, family, pad, rgb_at, soft, spoiled

ID, RELEASE, INTERFACE, LIGHTS = "1038:1832", "0100", 0, 2
OTHERS = [("1038:1146", "0100", 0), ("1038:1832", "0100", 1), ("1038:1832", "0100", 2), ("1038:1833", "0100", 0), ("1532:1832", "0100", 0)]
DESCRIPTOR = descriptor(0xFFC0, 1, ("i", 64, 0), ("o", 64, 0), ("f", 64, 0))  # made up
ANSWERS, OPENING, VERSION = ["o 009000 2101"], [("o", bytes([0, 0x90, 0]))], 0  # its version, asked before anything else: rivalcfg firmware_version, libratbag protocol 2
GAP, FPS = 2, 25  # chosen by this project


def steady(led):
    """5B 00, then a header of 26: the led, 1000 ms, repeat 1, no trigger, one color; the color, and again at position 0."""
    head = bytearray(26)
    head[0], head[1:3], head[17], head[25] = led, (1000).to_bytes(2, "little"), 1, 1
    return "f", bytes([0, 0x5B, 0]) + head + bytes(7), {**rgb_at(29, 3, [led]), **rgb_at(32, 3, [led])}


COLORS = [steady(0), steady(1)]  # logo, wheel
frame, part, valid = family(COLORS, also=OPENING)
CLOSING = frame(soft(LIGHTS))  # no way back in the source: soft white
NEVER = [*spoiled(COLORS[0][:2]), steady(2)[:2], ("f", COLORS[0][1][:-1] + b"\1"), ("f", COLORS[0][1][:32] + b"\1" + COLORS[0][1][33:]),
         *((way, bytes([0, start, 0])) for way in "of" for start in (0x59, 0x55, 0x54, 0x31)), ("f", pad(65, [0, 0x5B]))]
# a third light, a color at another position, two different colors; save, sensitivity, polling rate, buttons
