"""SteelSeries GG color shifts run as long on our side as on the laptop's lights.

The expected step counts (10 ms each) are what SteelSeries GG sent to a Titan GT77HX 13V for these presets.

    python tests/vendor_timing_check.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from v4.core.legacy_lighting import palette, steel_layers, timing  # noqa: E402

RAINBOW = [0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF]
SIXTHS = [0, 17, 34, 51, 68, 85]
CASES = (
    ("keyboard Aurora", SIXTHS, RAINBOW, 100, [33] * 6),
    ("rear Aurora", [0, 18, 40, 59, 77], [0x0300C9, 0xFF00FF, 0x0300C9, 0x00FFFF, 0x00C43E], 894,
     [160, 196, 169, 160, 205]),
    ("rear Rainbow", SIXTHS, RAINBOW, 250, [42] * 5 + [37]),
    ("Rainbow Split, long dark", [0, 12, 100], [0xFF0000, 0, 0], 282, [33, 248, 33]),
    ("Rainbow Split, longer dark", [0, 5, 100], [0xFF0000, 0, 0], 282, [33, 267, 33]),
)

for name, places, colors, speed, steps in CASES:
    stops, seconds = timing([list(pair) for pair in zip(places, colors)], speed / 100)
    total = sum(steps)
    assert seconds == total / 100, (name, seconds)
    assert [color for _, color in stops] == colors, (name, stops)
    assert [round(at * total / 100) for at, _ in stops] == [sum(steps[:i]) for i in range(len(steps))], (name, stops)

# Equally spaced colors fall exactly on a sample of the palette.
stops, _ = timing([list(pair) for pair in zip(SIXTHS, RAINBOW)], 1.0)
assert palette(stops, 60)[::10] == RAINBOW, palette(stops, 60)[::10]

# One still color has nothing to change: it keeps its time.
assert timing([[0, 0xFF0000]], 2.5) == ([[0.0, 0xFF0000]], 2.5)
# The center and the direction GG sends come through too.
def part(colors, places, speed, inward, axis, x, y):
    effect = {"stops": [list(pair) for pair in zip(places, colors)], "seconds": speed / 100, "scale": 30,
              "axis": axis, "inward": inward, "moving": True, "x": x, "y": y}
    return {"effects": {"0": effect}, "lights": {str(i): 0 for i in range(256)}}


keys, rear = steel_layers({"keyboard": part(RAINBOW, SIXTHS, 100, False, 2, 1500, 650),
                           "rear": part(RAINBOW, SIXTHS, 250, True, 0, 1198, 367)})
assert (keys["pattern"], keys["spread"], keys["reverse"]) == ("radial", 1.0, 0.0), keys
assert (round(keys["origin_x"], 3), round(keys["origin_y"], 3)) == (0.358, 0.627), keys
# Inward: the engine runs time backward, so the palette is stored backward and each light takes the colors in order.
assert (rear["pattern"], rear["spread"], rear["reverse"]) == ("radial", 1.0, 1.0), rear
forward = palette(timing([list(pair) for pair in zip(SIXTHS, RAINBOW)], 2.5)[0], 60)
assert rear["colors"] == forward[:1] + forward[:0:-1], rear["colors"][::10]
print("PASS vendor timing")
