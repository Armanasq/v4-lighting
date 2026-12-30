"""What must not happen to the user's presets or to the lights: a damaged file takes them, a save that failed comes back later,
a newer version's file is written over, or one error or crash leaves the lights off.

    python tests/reliability_check.py
"""
import json
import os
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("V4_INSTANCE", f"reliability-{os.getpid()}")
folder = Path(tempfile.mkdtemp())
os.environ["V4_DATA"] = str(folder)

from v4.core import looks, settings, store  # noqa: E402
from v4.service import keeper, power_windows  # noqa: E402


def speed(data, value):
    data["app"]["brightness"] = value


# A damaged file: the newest copy takes its place, and the damaged one is put aside.
first = store.Store()
with first.edit("Brightness") as data:
    speed(data, 40)
first.back_up(0)
with first.edit("Brightness") as data:
    speed(data, 41)
assert first.backups()
(folder / "looks.json").write_text("{ cut off", encoding="utf-8")
second = store.Store()
assert second.data["app"]["brightness"] == 40, second.data["app"]
assert (folder / "looks.broken.json").read_text(encoding="utf-8") == "{ cut off"

# A copy can be brought back, as one step that can be undone.
with second.edit("Brightness") as data:
    speed(data, 90)
second.restore(second.backups()[-1][1])
assert second.data["app"]["brightness"] == 40
second.undo()
assert second.data["app"]["brightness"] == 90

# A save that failed must not turn up later.
kept = settings.replace


def full(temp, path):
    if Path(path).name == "looks.json":
        temp.unlink()
        raise OSError(28, "No space left on device")
    kept(temp, path)


settings.replace = full
try:
    with second.edit("Brightness") as data:
        speed(data, 7)
    raise AssertionError("the save should have failed")
except OSError:
    pass
settings.replace = kept
third = store.Store()
with third.edit("Brightness") as data:
    assert data["app"]["brightness"] == 90, data["app"]
assert third.data["app"]["brightness"] == 90

# A file of a newer version is shown and never written.
raw = json.loads((folder / "looks.json").read_text(encoding="utf-8"))
raw["version"] = looks.VERSION + 1
(folder / "looks.json").write_text(json.dumps(raw), encoding="utf-8")
fourth = store.Store()
before = (folder / "looks.json").read_bytes()
try:
    with fourth.edit("Brightness") as data:
        speed(data, 12)
    raise AssertionError("a newer file was written over")
except ValueError as error:
    assert "newer" in str(error)
assert (folder / "looks.json").read_bytes() == before

# A crashed service is started again, but not for ever.
ran, waited = [], []


def run(command, **options):
    ran.append(command)
    return types.SimpleNamespace(returncode=next(codes))


codes = iter([1, -1073741819, 0])
assert keeper.keep(["service"], run, waited.append, lambda: 0.) == 0 and len(ran) == 3 and waited == [1, 5]
ran.clear(), waited.clear()
codes = iter([1] * 10)
assert keeper.keep(["service"], run, waited.append, lambda: 0.) == 1 and len(ran) == keeper.CRASHES
ran.clear()
codes = iter([1] * 10 + [0])
at = iter(range(0, 100000, keeper.WITHIN))  # seldom enough: it is always started again
assert keeper.keep(["service"], run, waited.append, lambda: next(at)) == 0

# What Windows says about sleep, sign-out and users.
said = []
actions = (lambda: said.append("leave"), lambda: said.append("back"), lambda away: said.append(("switched", away)), lambda: said.append("ended"))
for message, wparam in ((0x218, 4), (0x218, 18), (0x2B1, 2), (0x2B1, 1), (0x2B1, 7), (0x16, 0), (0x16, 1)):
    power_windows.handle(message, wparam, *actions)
assert said == ["leave", "back", ("switched", True), ("switched", False), "leave", "ended"], said
assert power_windows.handle(0x11, 0, *actions) == 1 and power_windows.handle(0x0F, 0, *actions) is None

# One step of the lights that fails, or many, does not end the service.
from v4.service import loop  # noqa: E402

service = loop.Service.__new__(loop.Service)
steps, recovered = [], []


def step():
    steps.append(1)
    if len(steps) <= loop.FAILING + 1:
        raise OSError("a device that says nothing")
    loop.ENDED.append(True)
    return 0


service.step, service.ready, service.recover, service.changed_at = step, False, recovered.append, 0.
waited = []
loop.time = types.SimpleNamespace(monotonic=lambda: 0., sleep=waited.append)
service.loop()
assert len(steps) == loop.FAILING + 2 and len(recovered) == 1, (len(steps), recovered)
assert waited[:3] == [.2, .4, .8], waited  # longer each time, and no news cuts it short

print("PASS reliability")
