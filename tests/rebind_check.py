"""V4 Lighting registers with SteelSeries GG again shortly after connecting, as one registration made while GG still loads
reaches no light, and then stops: each registration makes GG write its own profile over the picture for a moment.

    python tests/rebind_check.py
"""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from v4.core.scene import TITAN_KEYBOARD  # noqa: E402
from v4.devices.backends import gamesense  # noqa: E402

now, sent = [100.0], []
gamesense.time = types.SimpleNamespace(monotonic=lambda: now[0])
gamesense.address = lambda: ("127.0.0.1", 1)  # never connected to: post() is replaced

light = gamesense.GameSenseLight(TITAN_KEYBOARD, "keyboard", "KEYS")
light.post = lambda endpoint, **data: sent.append(endpoint)
BIND = "load_golisp_handlers"
frame = bytes(3 * 256)

first, second = gamesense.REBINDS
for now[0] in (100.0, 105.0, 100.0 + first - 1):
    light.draw(frame)
assert sent.count(BIND) == 1, sent
for after in (first, second):
    sent.clear()
    now[0] = 100.0 + after
    light.draw(frame)
    assert sent == [BIND, "game_event"], sent  # bound anew, and even an unchanged picture goes out again
sent.clear()
for now[0] in range(100 + second + 1, 100 + second + 600, 7):
    light.draw(frame)
assert BIND not in sent, sent  # never again

print("PASS rebind")
