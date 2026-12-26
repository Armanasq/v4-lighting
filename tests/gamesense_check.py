"""The laptop's lights through SteelSeries GG: only a computer that says it is the Titan gets the Titan's keyboard, the rear
light is told as not controllable, and the keys are bound again when GG has only just come or the computer slept.
Nothing is opened or sent.

    python tests/gamesense_check.py
"""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.modules["hid"] = types.SimpleNamespace(enumerate=lambda vendor, product: [{}])  # both controllers are there

from v4.core import vendor_profiles  # noqa: E402
from v4.core.layout import USAGES  # noqa: E402
from v4.core.scene import TITAN_KEYBOARD, TITAN_REAR  # noqa: E402
from v4.devices.backends import gamesense  # noqa: E402

# What the computer says about itself
says = {}
vendor_profiles.sys = types.SimpleNamespace(platform="win32")
registry = types.SimpleNamespace(HKEY_LOCAL_MACHINE=0, QueryValueEx=lambda key, name: (says[name], 1))
registry.OpenKey = lambda *_: types.SimpleNamespace(__enter__=None)


class Key:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


def missing(key, name):
    if name not in says:
        raise OSError("no such value")
    return says[name], 1


registry.OpenKey, registry.QueryValueEx = lambda *_: Key(), missing
sys.modules["winreg"] = registry
for product, board, titan in (("Titan GT77HX 13VI", "MS-17Q2", True), ("Titan GT77HX 13VH", "MS-XXXX", True),
                              ("Raider GE78HX 13VG", "MS-17S1", False), ("Titan GT77 12UHS", "MS-17Q1", False), ("", "", False)):
    says.update(SystemProductName=product, BaseBoardProduct=board)
    assert vendor_profiles.is_titan() is titan, (product, board)
says.clear()
assert vendor_profiles.is_titan() is False

# Its keyboard
gamesense.is_titan = lambda: True
assert gamesense.keyboard() is TITAN_KEYBOARD
gamesense.is_titan = lambda: False
board = gamesense.keyboard()
assert board.name == "MSI laptop keyboard" and board.id == TITAN_KEYBOARD.id and board.assumed and board.inside
codes = [led.column for led in board.leds]
assert len(set(codes)) == len(codes) > 90 and set(codes) <= set(USAGES), codes
assert {0x04, 0x1D, 0x2C, 0x28, 0x52, 0x62, 0xE1} <= set(codes)  # A, Z, Space, Enter, up, number pad 0, left Shift
places = [led.points[0] for led in board.leds]
assert len(set(places)) == len(places) and all(0 < x < board.width and 0 < y < board.height for x, y in places)

# The rear light
now, gg = [1000.0], [True]
gamesense.revive = lambda there: None
gamesense.running = lambda: gg[0]


def find(known=(), **options):
    why = {}
    try:
        found = gamesense.find(set(known), {**options, "why": why})
    except gamesense.NotReady:
        found = []
    return [light.device for light in found], {id: str(problem) for id, problem in why.items()}


assert find() == ([board], {TITAN_REAR.id: gamesense.REAR})
assert find(known=[TITAN_KEYBOARD.id]) == ([], {TITAN_REAR.id: gamesense.REAR})  # said at every look
assert find(known=[TITAN_KEYBOARD.id], rear=False) == ([], {})
assert find(native_profile=True)[1][TITAN_REAR.id] == "Playing the active SteelSeries GG profile"  # GG lights it with its own

# Binding the keys again
gamesense.time = types.SimpleNamespace(monotonic=lambda: now[0])
where = [("127.0.0.1", 1)]
gamesense.address = lambda: where[0]
BIND, frame = "load_golisp_handlers", bytes(3 * 256)


def light():
    one = gamesense.GameSenseLight(TITAN_KEYBOARD, "keyboard", "PERKEY")
    one.sent_to_gg = []
    one.post = lambda endpoint, **data: one.sent_to_gg.append(endpoint)
    return one


def bound(one, *after):
    """When after its start it was bound, of these seconds."""
    start, at = now[0], []
    for second in after:
        now[0], before = start + second, one.sent_to_gg.count(BIND)
        one.draw(frame)
        at += [second] * (one.sent_to_gg.count(BIND) - before)
    return at


STEPS = (0, 10, 40, 75, 100, 120, 160, 210, 260, 300, 340)
gamesense._gg.update(at=None, away=False)
assert bound(light(), *STEPS) == [0, 10, 40]
now[0] = 5000.0
assert bound(light(), *STEPS) == [0, 10, 40], "GG was there all along"
gg[0] = False
assert find()[0] == []
gg[0], now[0] = True, 8000.0
assert bound(light(), *STEPS) == [0, 10, 40, 120, 300], "GG has only just come"
where[0], now[0] = ("127.0.0.1", 2), 9000.0
assert bound(light(), *STEPS) == [0, 10, 40, 120, 300], "it listens elsewhere: it was started again"
now[0] = 12000.0
one = light()
assert bound(one, 0, 10, 40) == [0, 10, 40]
now[0] += 3600  # asleep
assert bound(one, 0, 10, 40, 75) == [0, 10, 40]

print("PASS gamesense")
