"""Every key of the laptop gets its own color through SteelSeries GG: keys are addressed by their USB codes, not by places in a grid.

    python tests/key_color_check.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from v4.core.scene import TITAN_KEYBOARD  # noqa: E402
from v4.devices.backends import gamesense  # noqa: E402

gamesense.address = lambda: ("127.0.0.1", 1)  # never connected to: post() is replaced
sent = []
light = gamesense.GameSenseLight(TITAN_KEYBOARD, "keyboard", "PERKEY")
light.post = lambda endpoint, **data: sent.append((endpoint, data))

codes = [led.column for led in TITAN_KEYBOARD.leds]
frame = bytearray(3 * 256)
for code in codes:
    frame[3 * code:3 * code + 3] = code, 255 - code, 7
light.draw(bytes(frame))
light.draw(bytes(3 * 256))

(_, loaded), (_, first), (_, second) = [one for one in sent if one[0] in ("load_golisp_handlers", "game_event")]
listed = [int(code) for code in re.search(r"show-on-keys: '\(([\d ]+)\)", loaded["golisp"]).group(1).split()]
assert listed == codes and len(set(codes)) == len(codes) == 99, listed
assert first["data"]["frame"]["colors"] == [[code, 255 - code, 7] for code in listed], "a key does not get its own color"
assert first["data"]["value"] != second["data"]["value"], "GG ignores an event with the value of the one before"

sent.clear()
light.connection = type("Closed", (), {"close": lambda self: None, "sock": None, "timeout": 0})()
gamesense._active.add("PERKEY")
light.release()
assert [endpoint for endpoint, _ in sent] == ["stop_game"], sent  # a script registered no event to remove

print("PASS key colors")
