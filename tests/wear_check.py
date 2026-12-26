#!/usr/bin/env python3
"""Checks that a light whose memory wears out never gets more than wear.MOST changes in 24 real hours, whatever the clock on the wall does and however
many of us count. Real v4/devices/wear.py with a simulated computer, in folders of its own. No device is touched.

    python3 tests/wear_check.py            V4_APP=<another copy of the app> checks that one

Expected, written before the first run: a light that asks for a change every minute gets 40, and the next one only after 24 hours in which time
really passed, also asleep or off. A clock that is set ahead, back, to and fro, or that starts in 2020 at every start gives none on top. A file of
the version before is understood. Two programs that ask at once get 40 together (41 if both ask before
either counts: see the locks in service/loop.py and native/hid_light.h), and all that they got is in the file."""
import json
import os
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

if len(sys.argv) < 2:
    with tempfile.TemporaryDirectory(prefix="v4wear-") as folder:
        env = {**os.environ, "HOME": folder, "XDG_CONFIG_HOME": folder + "/config", "XDG_RUNTIME_DIR": folder + "/rt", "LOCALAPPDATA": folder + "/config"}  # LOCALAPPDATA: the user's own files on Windows
        os.mkdir(folder + "/rt", 0o700)
        sys.exit(subprocess.run([sys.executable, __file__, "check"], env=env).returncode)
sys.path.insert(0, os.environ.get("V4_APP") or str(Path(__file__).resolve().parents[1]))
from v4.core import secrets  # noqa: E402
from v4.devices import wear  # noqa: E402

HOUR, FILE, results = 3600, "changes-t.json", []


def ask(file=FILE):
    """As the drivers do: a change only if fewer than MOST were made in the last day."""
    if len(wear.changes(file)) >= wear.MOST:
        return 0
    wear.changes(file, 1)
    return 1


if sys.argv[1] == "race":
    print("ready", flush=True)
    sys.stdin.readline()
    print(sum(ask("changes-race.json") for _ in range(30)), flush=True)
    sys.exit()


def check(name, passed, detail=""):
    results.append(bool(passed))
    print(f"{'ok  ' if passed else 'FAIL'}  {name}  {detail}", flush=True)


class Computer:
    """`real` seconds pass; its clock is `off` by some; `boots` counts its starts, the last one at `on`."""
    def __init__(self):
        self.real, self.off, self.boots, self.on, self.given = 0., 1.77e9, 1, 0., []
        wear.time = types.SimpleNamespace(time=lambda: self.real + self.off)
        wear._boot = lambda: (f"start {self.boots}", self.real - self.on)
        (secrets.folder() / FILE).unlink(missing_ok=True)

    def lit(self, hours, every=60):
        """A light asks all the time. How many changes it got."""
        end, before = self.real + hours * HOUR, len(self.given)
        while self.real < end:
            self.given += [self.real] * ask()
            self.real += every
        return len(self.given) - before

    def start(self, off=0., clock=None):
        """It is off for some hours. With `clock` its clock then starts there."""
        self.real += off * HOUR
        self.boots, self.on = self.boots + 1, self.real
        if clock is not None:
            self.off = clock - self.real

    def most(self):
        return max(sum(at <= other < at + 24 * HOUR for other in self.given) for at in self.given)


if hasattr(wear, "_boot"):
    first, second = wear._boot(), wear._boot()
    check("this computer tells its start", sys.platform == "win32" or first[0] and first[0] == second[0] and 0 < first[1] <= second[1])

c = Computer()
got = c.lit(23.9), c.lit(1), c.lit(50)
check("clock that is right", got[0] == 40 and got[1] > 20 and c.most() == 40, f"{got}, at most {c.most()} in 24 h")

for name, by in (("ahead a day", 24 * HOUR + 1), ("back a year", -365 * 24 * HOUR), ("ahead ten years", 3650 * 24 * HOUR)):
    c = Computer()
    one = c.lit(1)
    c.off += by
    two = c.lit(20)
    c.real += 4 * HOUR
    three = c.lit(1)
    check(f"clock set {name}", (one, two, three) == (40, 0, 40), f"{one}, then {two}, a day later {three}")

c = Computer()
one = c.lit(1)
for _ in range(20):
    c.off += 25 * HOUR
    c.lit(.1)
    c.off -= 25 * HOUR
    c.lit(.1)
check("clock set to and fro 20 times", c.most() == 40, f"at most {c.most()} in 24 h")

c = Computer()
one, right = c.lit(1), c.off
for _ in range(5):  # a computer whose clock has no power: it starts in 2020, and the network sets it a minute later
    c.start(clock=1.5778e9)
    c.lit(.05)
    c.off = right
    c.lit(.5)
check("5 starts in 2020, set right later", (one, c.most()) == (40, 40), f"at most {c.most()} in 24 h")

c = Computer()
one = c.lit(1)
c.start(off=10)
two = c.lit(1)
c.start(off=13)
three = c.lit(1)
check("off for 10 and for 13 hours", (one, two, three) == (40, 0, 40), f"{one}, {two}, {three}")

c = Computer()
one = c.lit(1)
c.real += 23.5 * HOUR  # asleep
check("asleep for a day", (one, two := c.lit(1)) == (40, 40), f"{one}, {two}")

c = Computer()
for name, text, want in (("a file of the version before", {"changes": [-10] * 30 + [-25 * HOUR] * 5}, 30),
                         ("one with odd values", {"changes": [-10], "wall": "x", "boot": 5, "up": None}, 1),
                         ("one that is damaged", None, 40)):
    if text:
        text["changes"] = [wear.time.time() + at for at in text["changes"]]
    (secrets.folder() / FILE).write_text(json.dumps(text) if text else '{"chan')
    now = len(wear.changes(FILE))
    c.off += 25 * HOUR
    jumped = len(wear.changes(FILE))
    c.real += 24 * HOUR + 1
    check(name, (now, jumped, len(wear.changes(FILE))) == (want, want, 0), f"{now}, after a jump of the clock {jumped}")
    c.off -= 25 * HOUR

sums = []
for _ in range(3):
    (secrets.folder() / "changes-race.json").unlink(missing_ok=True)
    programs = [subprocess.Popen([sys.executable, __file__, "race"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) for _ in range(2)]
    for program in programs:
        program.stdout.readline()
    for program in programs:
        program.stdin.write("\n")
        program.stdin.flush()
    wear.time = time
    sums.append((sum(int(program.communicate()[0]) for program in programs), len(json.loads((secrets.folder() / "changes-race.json").read_text())["changes"])))
check("two programs at once", all(given == kept <= wear.MOST + 1 for given, kept in sums), f"(given, in the file): {sums}")
print("Wear check:", "PASS" if all(results) else "FAIL")
sys.exit(not all(results))
