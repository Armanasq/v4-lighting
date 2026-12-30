"""A light that is switched off or out of reach is no notice on every page, and keeps its name.

    python tests/notice_check.py
"""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from v4.window.bridge import Bridge  # noqa: E402

lights = {"away:1": {"state": "Off or unreachable", "name": "SP548E"}, "there:2": {"state": "Lit", "name": "Lamp"},
          "weak:3": {"state": "Lit", "name": "Strip", "power": "Dimmed: tell V4 what feeds it"}}
window = types.SimpleNamespace(_lit=lambda: lights, _left=dict, _shown=dict, _feeds=lambda id: id == "weak:3", off=False,
                               name=lambda id: lights[id]["name"], strips={}, found=[], devices={}, _listed=lambda id: None, lamps=types.SimpleNamespace(known={}))
window._reported = lambda id: Bridge._reported(window, id)

told = Bridge.apart.fget(window)
assert [(one["id"], one.get("asks")) for one in told] == [("weak:3", True)], told  # only what the user can answer
assert Bridge.reported(window, "away:1") == "SP548E", "an away light must not be called by its id"
assert Bridge.reported(window, "unknown:9") == "unknown:9"

print("PASS notice")
