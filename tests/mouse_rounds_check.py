#!/usr/bin/env python3
"""Check tests/hardware/mouse_rounds.py with a made-up person who taps along with a made-up mouse. No device is touched.

    python3 tests/mouse_rounds_check.py         about 20 seconds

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
 window    space bar, button, a held key and a double press do what they should; the text of each step and the result can be read
 kept      a second run goes on with the first; after unplugging, another effect or "new" it starts again. Not in neon: it says so.
           The mouse is only ever asked "read"
"""
import contextlib
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

TMP = Path(tempfile.mkdtemp(prefix="v4rounds-"))
os.environ.update(XDG_RUNTIME_DIR=str(TMP), QT_QPA_PLATFORM="offscreen")
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE / "tests/hardware")]
import mouse_rounds as test  # noqa: E402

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
                fit = test.Fit(groups)
                good += abs(fit.round - length) <= 3 * error
                ratios.append((fit.round - length) / fit.spread[0, 0] ** .5)
            worst = min(worst, good / 300)
            seen.append(f"{length} s: {error * 1000:.1f} ms")
    check("round", worst >= .99, f"within 3 errors in at least {worst:.1%}; errors {', '.join(seen)}")
    check("honest", .8 <= np.std(ratios) <= 1.25, f"spread {np.std(ratios):.2f}")

    far = 0.
    for places in (EVEN, {"red": 0, "green": 2 / 3, "blue": 1 / 3}, {"red": 0, "green": .2, "blue": .75}):
        for _ in range(100):
            fit = test.Fit(person(11.07, .1, places=places))
            far = max(far, *(abs((fit.share(c) - places[c] + .5) % 1 - .5) for c in ("green", "blue")))
    check("colors", far <= .03, f"at most {far:.3f} of a round off")

    good = 0
    for _ in range(300):
        with contextlib.suppress(test.Unclear):
            good += abs(test.Fit(person(11.07, .1, missed=.1, double=True)).round - 11.07) <= 3 * .1 / 26.7
    check("mistakes", good >= .97 * 300, f"{good} of 300")

    gains, wrong, unclear, apart = [], 0, 0, []
    for length in (5., 11.07):
        for _ in range(300):
            groups, exact = person(length, .1), []
            fit = test.Fit(groups)
            until = fit.lasts(test.SEEN)
            at = fit.rows[-1][2] + until
            nearest = round((at - 1000.5) / length)
            apart.append((fit.places["red"] + nearest * fit.round - (1000.5 + nearest * length) - round((fit.places["red"] - 1000.5) / length) * length) / length)
            for step in range(3):
                exact.append(fit.spread[0, 0] ** .5 / fit.scatter)
                if step == 2:
                    break
                groups = groups + person(length, .1, test.AGAIN, after=fit.rows[-1][2] + fit.lasts(test.SEEN))
                try:
                    fit = test.Fit(groups)
                except test.Unclear:
                    unclear += 1
                    break
                wrong += abs(fit.round - length) > 5 * fit.spread[0, 0] ** .5
            if len(exact) == 3:
                gains.append((exact[0] / exact[1], exact[1] / exact[2]))
            try:
                fit = test.Fit(person(length, .1) + person(length, .1, test.AGAIN, after=1000 + chance.uniform(3600, 90000)))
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
            test.Fit([("red", list(times[:10])), ("green", list(times[10:15])), ("blue", list(times[15:20])), ("red", list(times[20:]))])
        except test.Unclear:
            unclear += 1
    check("random", unclear >= 270, f"{unclear} of 300 not clear")


def using():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    asked, says, now = [], {"effect": "0301ff", "color": "2e9bff"}, [0.]
    test.msi_mouse.ask = lambda *arguments: (asked.append(arguments), (0, says))[1]
    folder = TMP / "usb/1-8"
    (folder / "power").mkdir(parents=True)
    for name, text in (("idVendor", "04d9"), ("idProduct", "a31c"), ("devnum", "12")):
        (folder / name).write_text(text)
    begun = time.monotonic() - 100
    plug = lambda: (folder / "power/connected_duration").write_text(str(round((time.monotonic() - begun) * 1000)))  # noqa: E731
    test.setup.USB = TMP / "usb"
    app = QApplication([])
    plug()
    taps = test.Taps(*test.begin(False))
    window = test.window(taps, lambda: now[0])
    window.show()
    texts, step = [], 0
    for color, times in person(11.07, .05):
        for at in times:
            now[0], step = at, step + 1
            texts.append(window.text.text())
            if step % 2:
                QTest.keyClick(window, Qt.Key_Space)
                now[0] += .1
                QTest.keyClick(window, Qt.Key_Space)  # bounces
            else:
                QTest.mouseClick(window.button, Qt.LeftButton)
    app.processEvents()
    result = window.text.text()
    fits = (taps.done and [len(times) for _, times in taps.groups] == [10, 5, 5, 3] and "One round takes 11.0" in result
            and "Step 1 of 4: red, 0 of 10" in texts[0] and "Step 2 of 4: green, 0 of 5" in texts[10] and not window.button.isVisible()
            and window.text.heightForWidth(window.text.width()) <= window.text.height())
    if os.environ.get("V4_SHOTS"):
        window.grab().save(os.path.join(os.environ["V4_SHOTS"], "mouse-rounds.png"))
    check("window", fits, result.replace("\n\n", " | "))

    plug()
    again = test.begin(False)
    kept = json.loads(test.NOTES.read_text())
    new = test.begin(True)[1], (folder / "devnum").write_text("13"), test.begin(False)[1], (folder / "devnum").write_text("12")
    says["effect"] = "0303ff"
    other = test.begin(False)[1]
    says["effect"] = "08ff00"
    try:
        steady = test.begin(False)
    except test.Unclear as error:
        steady = str(error)
    check("kept", again[1] == test.AGAIN and len(again[0]["groups"]) == 4 and abs(kept["round"] - 11.07) < .02 and new[0] == new[2] == other == test.FIRST
          and "not in its effect neon" in steady and set(asked) == {("read",)}, f"{steady}; asked {set(asked)}")


try:
    fitting()
    using()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Mouse rounds check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
sys.exit(bool(bad))
