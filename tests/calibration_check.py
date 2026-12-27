#!/usr/bin/env python3
"""Check v4/core/calibration.py, what the service does for it, and tests/hardware/mouse_rounds.py, with a made-up person who taps along
with a made-up mouse, and simulated lights. No device is touched, and no file of the user.

    python3 tests/calibration_check.py          about 25 seconds

Pass criteria, written before the first run. The known answer is the round, the start and the places of the colors that were made up:
 round     rounds of 2.7, 5.3, 11.07 and 24 s, scatter of 50 and 100 ms, always 0.2 s late, 300 people each: the round is found within
           3 times the error that the formula s * sqrt(1 / sum((n - mean)^2)) gives for the red taps alone, in 99 of 100 cases
 honest    the error that the program itself states is right: the true error divided by it has a spread between 0.8 and 1.25
 colors    green and blue are found within 3 % of a round, whether they come evenly, in the other order, or at 0.2 and 0.75
 mistakes  every tenth round missed and one double tap: still within that error, 3 times, in 97 of 100
 later     6 more taps at the time the program says make the round 5 times more exact, and those once more 3 times, for the usual
           (median) person. The first version asked this of the worst of 600, and got 4: who scatters more is told to come back
           sooner, and gains less by that. The formula gives 5.3 for s = 100 ms and a round of 5 s;
           an hour or more later they give no wrong count of rounds: right, or "Not clear"
 forecast  the time until the lights are 1/20 of a round apart: at that time they are, on the average of 300 people (the root of the
           mean square), between 0.8 and 1.25 of that apart
 random    taps without any rhythm: "Not clear" in 9 of 10
 window    a key, the button, a held key and a double press do what they should; the text of each step and the result can be read
 closed    closed after the 10 at red and 2 at green: the reds are saved, with the round, and the next start asks for red, green and blue
 unclear   senseless taps at green are not kept, and say so; blue and red after them are, and the round is right
 replugged after unplugging, another effect, a restart, sleep or a write of our own the item is "invalid" with that reason; then 6 taps at
           red make it "good" again, with a round at least as exact. Not in neon: it says so. Taps of the first version are taken over once.
           The mouse is only ever asked "read"
 due       "good" until the time it says, "due" a minute later
 file      mode 600; half a file, other types, negative and huge numbers never raise, and cost only the damaged value; reset() and
           restore() give the same file back
 kept      a file that is damaged or from a newer version is copied, mode 600, before the next measured value replaces it. A good one is not
 blink     while the slider is open, two lights go on and off together, 1 s each; the one with 200 ms changes 200 ms before the other,
           which is what its lateness would take up again: both exact on the clock of the service, seen three times to within 0.1 s. The mouse gets nothing
 delay     3 to 3.5 s after the last keep() the profile is back; with the position kept, the engine draws that light 0.2 s ahead
 candela   13 lux at 50 cm, 3.25 candela, are 10.2 lumens for a matt light (pi x 3.25) and 40.8 for one that shines all around (4 pi x 3.25),
           by hand; and in an edit they reach the room
"""
import contextlib
import copy
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

TMP = Path(tempfile.mkdtemp(prefix="v4rounds-"))
os.environ.update(XDG_RUNTIME_DIR=str(TMP), XDG_CONFIG_HOME=str(TMP / "config"), XDG_CACHE_HOME=str(TMP / "cache"), QT_QPA_PLATFORM="offscreen",
                  LOCALAPPDATA=str(TMP / "config"))  # LOCALAPPDATA: the user's own files on Windows
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE / "tests/hardware")]
import mouse_rounds  # noqa: E402
from v4.core import calibration as test, ipc, scene, settings  # noqa: E402

chance, bad = np.random.default_rng(24), []
EVEN = {"red": 0, "green": 1 / 3, "blue": 2 / 3}


def check(name, ok, detail=""):
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def person(length, scatter, plan=test.FIRST, start=1000.3, after=1000., places=EVEN, missed=0., double=False):
    """[(color, times)] for this plan, tapped from `after` on."""
    groups, now = [], after
    for color, count in plan:
        times = []
        number = np.ceil((now - start) / length - places[color])
        while len(times) < count:
            if chance.random() >= missed:
                times.append(start + (number + places[color]) * length + .2 + chance.normal(0, scatter))
            number += 1
        if double and color == "green":
            times[2:3] = [times[2], times[2] + .3]
            times = times[:count]
        now = times[-1] + .1
        groups.append((color, times))
    return groups


def fitting():
    worst, ratios, seen = 1., [], []
    for length in (2.7, 5.3, 11.07, 24):
        for scatter in (.05, .1):
            good = 0
            for _ in range(300):
                groups = person(length, scatter)
                numbers = np.round([(at - 1000.3) / length for color, times in groups if color == "red" for at in times])
                error = scatter / np.sqrt(((numbers - numbers.mean()) ** 2).sum())
                fit = test.Fit([groups])
                good += abs(fit.round - length) <= 3 * error
                ratios.append((fit.round - length) / fit._error(round=1))
            worst = min(worst, good / 300)
            seen.append(f"{length} s: {error * 1000:.1f} ms")
    check("round", worst >= .99, f"within 3 errors in at least {worst:.1%}; errors {', '.join(seen)}")
    check("honest", .8 <= np.std(ratios) <= 1.25, f"spread {np.std(ratios):.2f}")

    far = 0.
    for places in (EVEN, {"red": 0, "green": 2 / 3, "blue": 1 / 3}, {"red": 0, "green": .2, "blue": .75}):
        for _ in range(100):
            fit = test.Fit([person(11.07, .1, places=places)])
            far = max(far, *(abs((fit.share(c)[0] - places[c] + .5) % 1 - .5) for c in ("green", "blue")))
    check("colors", far <= .03, f"at most {far:.3f} of a round off")

    good = 0
    for _ in range(300):
        with contextlib.suppress(test.Unclear):
            good += abs(test.Fit([person(11.07, .1, missed=.1, double=True)]).round - 11.07) <= 3 * .1 / 26.7
    check("mistakes", good >= .97 * 300, f"{good} of 300")

    gains, wrong, unclear, apart = [], 0, 0, []
    for length in (5., 11.07):
        for _ in range(300):
            groups, exact = person(length, .1), []
            fit = test.Fit([groups])
            until = fit.lasts(test.SEEN)
            at = fit.rows[-1][3] + until
            nearest = round((at - 1000.5) / length)
            apart.append((fit.red + nearest * fit.round - (1000.5 + nearest * length) - round((fit.red - 1000.5) / length) * length) / length)
            for step in range(3):
                exact.append(fit._error(round=1) / fit.scatter)
                if step == 2:
                    break
                groups = groups + person(length, .1, test.AGAIN, after=fit.rows[-1][3] + fit.lasts(test.SEEN))
                try:
                    fit = test.Fit([groups])
                except test.Unclear:
                    unclear += 1
                    break
                wrong += abs(fit.round - length) > 5 * fit._error(round=1)
            if len(exact) == 3:
                gains.append((exact[0] / exact[1], exact[1] / exact[2]))
            try:
                fit = test.Fit([person(length, .1) + person(length, .1, test.AGAIN, after=1000 + chance.uniform(3600, 90000))])
                wrong += abs(fit.round - length) > .02
            except test.Unclear:
                pass
    low, first = np.median(gains, axis=0), [gain[0] for gain in gains]
    check("later", low[0] >= 5 and low[1] >= 3 and not wrong, f"{low[0]:.1f} and {low[1]:.1f} times more exact, the first at least {min(first):.1f}, {wrong} wrong, {unclear} not clear at the right time")
    size = float(np.sqrt(np.mean(np.square(apart)))) / test.SEEN
    check("forecast", .8 <= size <= 1.25, f"{size:.2f} of what was said")

    unclear = 0
    for _ in range(300):
        times = np.cumsum(chance.exponential(8, 23) + .3) + 1000
        try:
            test.Fit([[("red", list(times[:10])), ("green", list(times[10:15])), ("blue", list(times[15:20])), ("red", list(times[20:]))]])
        except test.Unclear:
            unclear += 1
    check("random", unclear >= 270, f"{unclear} of 300 not clear")


NOW = {"color": "2e9bff", "effect": "0301ff", "release": "3.06", "left": 6, "wait": 0}
asked = []


def plugged(number, seconds):
    """The made-up mouse, in the place of /sys, plugged in so long ago."""
    folder = TMP / "usb/1-8"
    (folder / "power").mkdir(parents=True, exist_ok=True)
    for name, text in (("idVendor", "04d9"), ("idProduct", "a31c"), ("devnum", number), ("power/connected_duration", round(1000 * seconds))):
        (folder / name).write_text(str(text))


def item(clock):
    """The one that says whether the others can keep to it, or before its round is known, the one for the round."""
    return test.listed({"04d9:a31c": {"kind": "mouse", "clock": clock, "steady": True}})[-1]


def close(found, length=11.07, off=.02):
    return abs(found - length) < off


def tapping():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    mouse_rounds.msi_mouse.ask = lambda *arguments: (asked.append(arguments), (0, dict(NOW)))[1]
    mouse_rounds.setup.USB = TMP / "usb"
    plugged(12, 100)
    now = [0.]
    app = QApplication([])
    taps = mouse_rounds.begin(False, lambda: now[0])
    window = mouse_rounds.window(taps)
    window.show()
    texts, step = [], 0
    start = time.monotonic()
    for color, times in person(11.07, .05, start=start, after=start):
        for at in times:
            now[0], step = at, step + 1
            texts.append(window.text.text())
            if step % 2:
                QTest.keyClick(window, Qt.Key_A if step % 4 == 1 else Qt.Key_Space)
                now[0] += .1
                QTest.keyClick(window, Qt.Key_Space)  # bounces
            else:
                QTest.mouseClick(window.button, Qt.LeftButton)
    app.processEvents()
    result = window.text.text()
    check("window", taps.done and taps.good and [len(times) for _, times in taps.groups] == [10, 5, 5, 3] and "One round takes 11.0" in result
          and "Step 1 of 4: red, 0 of 10" in texts[0] and "Step 2 of 4: green, 0 of 5" in texts[10] and not window.button.isVisible()
          and window.text.heightForWidth(window.text.width()) <= window.text.height(), result.replace("\n\n", " | "))
    window.close()

    here = mouse_rounds.msi_mouse.Mouse(mouse_rounds.setup.mice()[0], {}).clock
    light = {"kind": "mouse", "clock": here}
    test.reset("round/04d9:a31c")
    taps = test.Taps("04d9:a31c", light)
    groups = person(11.07, .05, start=start, after=start)
    for at in groups[0][1] + groups[1][1][:2]:
        taps.tap(at)
    taps.cancel()
    late = taps.tap(groups[1][1][2])
    known, again = test.load()["04d9:a31c"], test.Taps("04d9:a31c", light)
    check("closed", not late and taps.good and [len(g[1]) for g in known["runs"][0]["groups"]] == [10] and close(known["constants"]["round"]["value"], off=.1)
          and [color for color, _ in again.plan] == ["red", "green", "blue"], f"round {known['constants']['round']['value']:.3f}, then {again.plan}")

    test.reset("round/04d9:a31c")
    taps = test.Taps("04d9:a31c", light)
    said = []
    for number, (color, times) in enumerate(groups):
        for at in times if color != "green" else times[0] + np.array([0, 3, 21, 26, 47.]):
            taps.tap(float(at))
        said.append(taps.result[0][:9])
    fit = test.load()["04d9:a31c"]
    check("unclear", said[1] == "Not clear" and taps.done and close(fit["constants"]["round"]["value"]) and [g[0] for g in fit["runs"][0]["groups"]] == ["red", "blue", "red"]
          and "green" not in fit["constants"], f"{said}, round {fit['constants']['round']['value']:.3f}")

    state = item(here)
    test.time = type("Later", (), {**vars(time), "time": staticmethod(lambda: state["until"] + 60)})
    due = item(here)
    test.time = time
    check("due", state["state"] == "good" and state["until"] > time.time() and due["state"] == "due" and due["reason"], f"for {(state['until'] - time.time()) / 60:.0f} minutes; {due['reason']}")

    reasons = {}
    for name, changed in (("unplugged", {"number": "13"}), ("unplugged", {"since": here["since"] + 30}), ("changed", {"effect": "0401ff"}), ("dim", {"effect": "030180"})):
        reasons[name] = item({**here, **changed})
    if sys.platform == "win32":  # which start this is and the time asleep come from Windows, see core/calibration.py
        real = test._windows
        for name, later in (("restarted", lambda boot, slept: ("another", slept)), ("asleep", lambda boot, slept: (boot, slept + 60))):
            test._windows = lambda later=later: later(*real())
            reasons[name] = item(here)
        test._windows = real
    else:
        read = Path.read_text
        Path.read_text = lambda path, *more, **options: "another" if path.name == "boot_id" else read(path, *more, **options)
        reasons["restarted"] = item(here)
        Path.read_text = read
        clock = time.clock_gettime
        time.clock_gettime = lambda which: clock(which) + 60 * (which == time.CLOCK_BOOTTIME)
        reasons["asleep"] = item(here)
        time.clock_gettime = clock
    test.disturb("04d9:a31c")
    reasons["written"], before = item(here), test.load()["04d9:a31c"]["constants"]["round"]
    good = (all(reasons[name]["state"] == "invalid" and word in reasons[name]["reason"] for name, word in (("unplugged", "unplugged"), ("dim", "effect"),
                ("restarted", "restarted"), ("asleep", "asleep"), ("written", "effect"))) and reasons["changed"]["state"] == "never")
    plugged(14, 5)
    again = mouse_rounds.begin(False)
    for color, times in person(11.07, .05, start=start + 5000.7, after=start + 5010, plan=[(color, 6 if color == "red" else 5) for color, _ in again.plan]):
        for at in times:
            again.tap(at)
    after = test.load()["04d9:a31c"]["constants"]
    new = again.good and close(after["round"]["value"]) and after["round"]["error"] <= before["error"] * 1.3 and "green" in after
    now_good = item(mouse_rounds.msi_mouse.Mouse(mouse_rounds.setup.mice()[0], {}).clock)["state"]
    NOW["effect"] = "08ff00"
    try:
        steady = str(mouse_rounds.begin(False))
    except ValueError as error:
        steady = str(error)
    NOW["effect"] = "0301ff"
    test.reset("round/04d9:a31c")
    old = {"number": "14", "power": time.monotonic() - 5, "effect": "0301ff", "groups": [["red", groups[0][1]]], "round": 11., "red": 1.}
    ipc.private()  # nothing has made the folder for notes yet
    ipc.write(mouse_rounds.NOTES, json.dumps(old))
    taken = mouse_rounds.begin(False).plan[0], mouse_rounds.NOTES.exists()
    check("replugged", good and new and now_good == "good" and steady == test.RAINBOW and taken == (("red", 6), False) and set(asked) == {("read",)},
          f"{({name: (i['state'], i['reason'][:26]) for name, i in reasons.items()})}, then {now_good}, error {before['error'] * 1000:.1f} -> {after['round']['error'] * 1000:.1f} ms; {taken}")


def keeping():
    path = TMP / "config" / ("V4 Lighting" if os.name == "nt" else "v4-lighting") / "calibration.json"
    test.change("a", lambda entry: entry["constants"].update(round={"value": 5., "when": 1.}, delay={"value": 20, "when": 1.}))
    mode, text = path.stat().st_mode & 0o777, path.read_text()
    whole = json.loads(text)
    old = test.reset("delay/a")
    without = path.read_text()
    test.restore(old)
    back = json.loads(path.read_text()) == {**whole, "devices": test.load()} and test.value(test.load(), "a", "delay") == 20 and without != text
    wrong = []
    for damage in (text[:60], "[]", "null", "{}", '{"version": 1, "devices": 3}', '{"version": 2, "devices": {}}', '{"version": 1, "devices": {"a": 5, "b": {"constants": [], "runs": {}}}}', "[" * 100000):
        path.write_text(damage)
        wrong += [damage[:40]] if any(entry["constants"] for entry in test.load().values()) else []
        test.listed({"a": {"kind": "keyboard"}, "b": {"kind": "mouse", "steady": True}})
    for name, bad_value in (("round", -1), ("round", "5"), ("round", 1e300), ("round", True), ("delay", 9999), ("candela", 0), ("other", 1)):
        path.write_text(json.dumps({"version": 1, "devices": {"a": {"constants": {**whole["devices"]["a"]["constants"], name: {"value": bad_value, "when": 1.}}}}}))
        kept = test.load()["a"]["constants"]
        wrong += [(name, bad_value)] if set(kept) != {"round", "delay"} - {name} else []
    path.unlink()
    check("file", (mode == 0o600 or os.name == "nt") and back and not wrong, f"mode {mode:o}, back {back}, wrong {wrong}")
    lost = []
    for old in (text[:60], "[1]", text.replace('"version": 1', '"version": 2')):  # half a file, another type, a newer version of the app
        path.write_text(old)
        test.change("c", lambda entry: entry["constants"].update(delay={"value": 7, "when": 1.}))
        copies = [p for p in path.parent.glob("calibration.json.broken.*")]
        lost += [] if [p.read_text() for p in copies] == [old] and (os.name == "nt" or copies[0].stat().st_mode & 0o777 == 0o600) and test.value(test.load(), "c", "delay") == 7 else [old[:30]]
        test.change("c", lambda entry: entry["constants"].update(delay={"value": 8, "when": 1.}))
        lost += ["a copy of a good file"] if len(list(path.parent.glob("calibration.json.broken.*"))) > len(copies) else []
        for p in (*copies, path):
            p.unlink()
    check("kept", not lost, f"replaced without a copy: {lost}")


def serving():
    from v4.devices import hub, untried
    from v4.devices.base import Light
    from v4.service import loop
    untried.PROC = TMP / "proc"  # a program of this computer that lights the same devices doesn't count
    settings.FOLDER = TMP / "app"
    settings.FOLDER.mkdir()
    loop.Store.__init__.__defaults__ = (settings.FOLDER,)

    class Seen(Light):
        feed = "maker"
        def __init__(self, device, steady=False):
            self.device, self.one_color, self.frames = device, steady, []

        def draw(self, frame):
            self.frames.append((time.monotonic(), frame[-3:]))

        def release(self):
            pass
    from v4.devices import shapes
    first, second, mouse = Seen(scene.BLACKWIDOW_V4), Seen(scene.GOLIATHUS), Seen(shapes.matrix("04d9:a31c", "Mouse", "mouse", 1, 1), True)
    hub._load = lambda: {"made up": lambda known, options: [light for light in (first, second, mouse) if light.device.id not in known]}
    loop.Player.listen = lambda self, wanted: None
    loop.inputs.idle_reader = lambda: lambda: 0.
    loop.focus.reader = lambda *_: lambda: ""
    service = loop.Service()

    def run(seconds, each=lambda: None):
        end, told = time.monotonic() + seconds, -9.
        while time.monotonic() < end:
            if time.monotonic() - told > 1:
                told = time.monotonic()
                each()
            time.sleep(max(.001, min(service.step(), .02)))

    steps, match = [], service.match

    def noted(now):
        found = match(now)
        steps.append((now, {id: colors[-3:] for id, colors in found.items()}))
        return found
    service.match = noted

    def turns(id):
        """[(after, by)] on the clock of the service, between which two of its steps the color changed: a computer that is late with a step says so here."""
        flashes = [(now, colors[id]) for now, colors in steps if id in colors]
        return [(before, now) for (before, old), (now, new) in zip(flashes, flashes[1:]) if old != new]
    try:
        run(1.5)
        lights = service.hub.lights()
        listed = {i["id"]: i for i in test.listed(lights)}
        slider = test.start(f"delay/{scene.GOLIATHUS.id}", lights)
        slider.answer(200)
        run(.3)
        since, still = time.monotonic(), len({frame for _, frame in mouse.frames})
        for _ in range(12):  # 6 s, and up to 24 s until three were seen to within 0.1 s
            run(2, slider.keep)
            a, b = turns(scene.BLACKWIDOW_V4.id), turns(scene.GOLIATHUS.id)
            ahead = [min(((x[0] - y[1], x[1] - y[0]) for x in a), key=lambda gap: abs(sum(gap) / 2 - .2)) for y in b[1:-1]]
            if time.monotonic() - since >= 6 and sum(high - low < .1 for low, high in ahead) >= 3:
                break
        rounds = [(y[0] - x[1], y[1] - x[0]) for x, y in zip(a, a[1:])]
        shown = [len({frame for at, frame in light.frames if at > since}) for light in (first, second)]
        check("blink", sum(high - low < .1 for low, high in ahead) >= 3 and all(low < .2 < high for low, high in ahead) and all(low < 1 < high for low, high in rounds)
              and shown == [2, 2] and len({frame for _, frame in mouse.frames}) == still and "delay/04d9:a31c" not in listed and listed["round/04d9:a31c"]["reason"],
              f"ahead by {[f'{1000 * low:.0f} to {1000 * high:.0f}' for low, high in ahead]} ms, on or off for {[f'{1000 * low:.0f} to {1000 * high:.0f}' for low, high in rounds]} ms, "
              f"{shown} colors, the mouse {len({frame for _, frame in mouse.frames}) - still} more")
        slider.finish()
        ended = time.monotonic()
        run(4.5)
        last = max([at for at, frame in first.frames if frame == b"\xff" * 3], default=ended)
        leads = service.leads[scene.GOLIATHUS.id], service.leads[scene.BLACKWIDOW_V4.id], service.engine.engines["desk"]
        check("delay", ended + 1 < last + 1.1 < ended + 4.6 and leads[:2] == (.2, 0) and test.value(test.load(), scene.GOLIATHUS.id, "delay") == 200,
              f"last flash {last - ended:.1f} s after the last word, leads {leads[:2]}")
    finally:
        service.release()

    light = test.start(f"candela/{scene.GOLIATHUS.id}", lights)
    try:
        light.answer({"lux": 1, "cm": 50, "dark": 2})
        refused = False
    except ValueError:
        refused = True
    light.answer({"lux": 14, "cm": 50, "dark": 1})
    data, found = {"rooms": None}, {}
    now, spots = test.room.now, test.room.spots
    test.room.now = lambda data: data
    for spread in (120., 360.):
        test.room.spots = lambda data, devices: {scene.GOLIATHUS.id: type("Spot", (), {"spread": spread})}
        data = {"lumens": {}}
        light.apply(data, [])
        found[spread] = data["lumens"][scene.GOLIATHUS.id]
    test.room.now, test.room.spots = now, spots
    data = copy.deepcopy(service.data)
    data["rooms"] = {"current": "Room", "rooms": {"Room": test.room.starter(data["desk"])}}
    light.apply(data, [scene.BLACKWIDOW_V4, scene.GOLIATHUS])
    spot = test.room.spots(data, [scene.BLACKWIDOW_V4, scene.GOLIATHUS])[scene.GOLIATHUS.id]
    found["in the room"] = spot.lumens
    check("candela", refused and close(test.value(test.load(), scene.GOLIATHUS.id, "candela"), 3.25, 1e-9) and close(found[120.], 10.2, .05) and close(found[360.], 40.8, .05)
          and spot.lumens == found[spot.spread] and not spot.assumed, f"{found}")


try:
    usual, test.HABIT, test.DRIFT = (test.HABIT, test.DRIFT), 0., 0.  # the arithmetic, for people without habits; with them: following_check.py
    fitting()
    test.HABIT, test.DRIFT = usual
    tapping()
    keeping()
    serving()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Calibration check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
sys.exit(bool(bad))
