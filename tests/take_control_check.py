"""The laptop's lights are drawn through SteelSeries GG: what they say without it, and that a GG that stays closed is
offered to be started, never started. Nothing is opened or started.

    python tests/take_control_check.py
"""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.modules["hid"] = types.SimpleNamespace(enumerate=lambda vendor, product: [{}])  # the laptop's lights are there

from v4.devices.backends import gamesense  # noqa: E402
from v4.system import steelseries_gg  # noqa: E402

asked = []
gamesense.revive = asked.append


def said(native, running, known=()):
    """(how many lights are taken, what is said about the others)"""
    gamesense.running = lambda: running
    why = {}
    try:
        found = gamesense.find(set(known), {"native_profile": native, "why": why})
    except gamesense.NotReady:
        found = []
    return len(found), {str(problem) for problem in why.values()}


assert said(native=True, running=True) == (0, {"Playing the active SteelSeries GG profile"})
assert said(native=True, running=False) == (0, {"SteelSeries GG is not running"})
assert said(native=False, running=False) == (0, {"SteelSeries GG is not running", gamesense.REAR})
assert said(native=False, running=True) == (1, {gamesense.REAR})  # the keyboard: the rear light can't be controlled
assert asked == [True, False, False, True], asked
asked.clear()
assert said(native=False, running=False, known=("1038:113a", "1038:1146")) == (0, set()) and not asked  # lit already

# A GG that stays closed is offered to the user and never started by itself: it runs with administrator rights.
now, started = [1000.0], []
steelseries_gg.time = types.SimpleNamespace(monotonic=lambda: now[0])
steelseries_gg.start = lambda: started.append(now[0]) or True


def looks(running, *times):
    for now[0] in times:
        steelseries_gg.revive(running)
    return steelseries_gg.stopped()


assert not looks(False, 1000, 1003, 1014)  # it may still be starting with Windows
assert looks(False, 1015, 1018, 5000)
assert not looks(True, 5100)
assert not looks(False, 5200, 5210)  # closed anew: it waits again
assert looks(False, 5215)
assert started == [], started

print("PASS take control")
