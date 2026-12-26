"""Single keys and zones can have their own color, on top of the effect of a profile.

    python tests/paint_check.py
"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from v4.core import looks, scene, vendor_profiles  # noqa: E402
from v4.engine.native import Engine  # noqa: E402

KEYBOARD = scene.TITAN_KEYBOARD.id
LEDS = scene.TITAN_KEYBOARD.leds[:4]
CELLS = [(led.row, led.column) for led in LEDS]
GREEN, RED, BLUE = 0x00FF00, 0xFF0000, 0x0000FF

look = {"name": "A", "layers": [{"id": 1, "pattern": "sync", "colors": [GREEN]}]}
untouched = copy.deepcopy(look)
assert vendor_profiles.unchanged(look)

looks.paint(look, KEYBOARD, CELLS[:2], RED)
looks.paint(look, KEYBOARD, CELLS[2:3], BLUE)
assert looks.painted(look, KEYBOARD) == {CELLS[0]: RED, CELLS[1]: RED, CELLS[2]: BLUE}
assert sum("paint" in layer for layer in look["layers"]) == 1, look["layers"]
assert all(looks.layer_problem(layer) is None for layer in look["layers"]), look["layers"]
assert not vendor_profiles.unchanged(look), "a painted profile must no longer count as the imported one"
assert looks.painted(look, "another device") == {}

frame = Engine([scene.TITAN_KEYBOARD], layers=16).render(look, 100.0)[KEYBOARD]
shown = [int(frame[3 * led.column: 3 * led.column + 3].hex(), 16) for led in LEDS]
assert shown == [RED, RED, BLUE, GREEN], [f"{color:06X}" for color in shown]

# The same key painted again takes the new color.
looks.paint(look, KEYBOARD, CELLS[:1], BLUE)
assert looks.painted(look, KEYBOARD)[CELLS[0]] == BLUE

# Taking every color away leaves the profile as it was.
looks.paint(look, KEYBOARD, CELLS, None)
assert look == untouched, look

for bad in ({"device": KEYBOARD, "cells": [[0, 0]]}, {"device": KEYBOARD, "cells": [[0, 0]], "color": "red"}, {"color": RED},
            {"device": KEYBOARD, "color": RED}):
    assert looks.layer_problem({"pattern": "map", "paint": [bad]}) == "paint", bad

print("PASS paint")
