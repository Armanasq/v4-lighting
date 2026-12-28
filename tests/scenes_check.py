#!/usr/bin/env python3
"""Checks the scenes, the small worlds of v4/native/scenes.h: a car on its way and the others. No device is opened.

    python3 tests/scenes_check.py [part ...]

Criteria, written before the first run, for every scene from every point of view:
    again     the same calls give the same bytes. Another "seed", or the same one begun at another moment, is another course: over 20 s
              the pictures lie at least 6 of 255 apart on average
    rate      30, 60 and 120 pictures a second show the same at the same moments for 60 s, within 1 of 255
    gap       after an hour without a frame the next one is there within 20 ms, is not dark, and is like the one before: at most as far from it as two
              pictures 2 s apart ever are
    loop      no stretch of 8 s comes back within ten minutes: with the hour and the weather held still, what moves in one, 5 pictures a second, is nowhere nearer to
              a later one than half of what two stretches lie apart on average. (The first version compared the pictures themselves: two rides along a beach
              in the same light, with other curves and other traffic, counted as a loop)
    flash     over three minutes no second with more than 3 flashes on a quarter of the keyboard (WCAG 2.3.1, the detector of
              tests/native/engine_check.py), and the engine has to smooth the picture in less than 2 % of the frames
    cost      a frame costs at most what "water" costs on the same desk, median of 5 rounds, taken in turn
    fits      a number pad, a panel of 8 x 32 lights, a strip alone, a single lamp, a keyboard on its side, a desk of ten devices: a valid frame that is not dark, and moves
Known answers, by hand from the rules of the scene:
    side      the car stays where it is: its color is the strongest on the key over its middle in at least 95 % of ten minutes at noon. What stands beside the road moves to the
              left: along the top row, where the lamps are at night, the picture 0.2 s later fits best when moved left by 0.5 to 2.5 keys (4.6 to 9 units a second). It stands still for 2 s or
              more at least twice in ten minutes, each time with a red light in the picture, and goes on after it
    behind    at noon the road narrows from row to row: the lower the row, the more of its keys are road
    above     the car never jumps: where its color is brightest moves by at most 2 keys in 1/15 s
Damaged copies of scenes.h must fail: the world stands still, the scene goes on by frames and not by time, a red light is ignored.
"""
import dataclasses
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/native")]
from v4.core import scene  # noqa: E402
from v4.core.scene import Device, Led, Place  # noqa: E402
from v4.engine import native  # noqa: E402

if "V4_SCENES" in os.environ:  # a damaged copy, see broken()
    native.SOURCES = [Path(os.environ["V4_SCENES"]) / p.name for p in native.SOURCES]
KEYS, DESK, AT = scene.BLACKWIDOW_V4, (-600, -300, 600, 300), {scene.BLACKWIDOW_V4.id: Place(-148, 95), scene.TITAN_KEYBOARD.id: Place(290, -120)}
VIEWS = {"car": ("side", "above", "behind")}
EVERY = [(name, n) for name, views in VIEWS.items() for n in range(len(views))]
LISTED = [led.row * KEYS.columns + led.column for led in KEYS.leds if led.row < 6]
PLACE = {led.row * KEYS.columns + led.column: led.points[0] for led in KEYS.leds}
STILL = {"hour": 2, "weather": 1}
failed = []


def check(name, good, text):
    print(f"{'PASS' if good else 'FAIL'}  {name}: {text}", flush=True)
    if not good:
        failed.append(name)


def title(name, view):
    return f"{name} from {VIEWS[name][view]}"


def film(look, seconds, fps=60, start=100., every=1, devices=(KEYS,), places=AT, watch=None):
    """moments x lights x 3 of the first device"""
    engine, frames = native.Engine(list(devices), places, DESK), []
    first = devices[0]
    cells = LISTED if first is KEYS else [led.row * first.columns + led.column for led in first.leds]
    for i in range(round(seconds * fps)):
        shown = engine.render(look, start + i / fps)
        if watch is not None:
            watch.append(engine.calming)
        if i % every == 0:
            frames.append(np.frombuffer(shown[first.id], np.uint8).reshape(-1, 3)[cells])
    return np.array(frames, float)


def again():
    for name, view in EVERY:
        look = {"pattern": name, "view": view, **STILL}
        one, two = (film(look, 20, 30) for _ in "ab")
        other, later = film({**look, "seed": 7}, 20, 30), film(look, 20, 30, start=250.)
        far = [float(np.abs(one - b).mean()) for b in (other, later)]
        check("again", (one == two).all() and min(far) >= 6, f"{title(name, view)}: the same twice; {far[0]:.1f} from another seed, {far[1]:.1f} from another start")


def rate():
    for name, view in EVERY:
        look = {"pattern": name, "view": view}
        slow, usual, fast = film(look, 60, 30), film(look, 60, 60, every=2), film(look, 60, 120, every=4)
        most = max(float(np.abs(slow - usual).max()), float(np.abs(slow - fast).max()))
        check("rate", most <= 1, f"{title(name, view)}: {most:.0f} of 255 apart at most")


def gap():
    for name, view in EVERY:
        look, engine = {"pattern": name, "view": view, **STILL}, native.Engine([KEYS], AT, DESK)
        array = lambda now: np.frombuffer(engine.render(look, now)[KEYS.id], np.uint8).reshape(-1, 3)[LISTED].astype(float)  # noqa: E731, B023
        before = [array(i / 30) for i in range(600)]
        usual = max(float(np.abs(a - b).mean()) for a, b in zip(before, before[60:]))
        began = time.perf_counter()
        after = array(3620.)
        took = 1000 * (time.perf_counter() - began)
        far = float(np.abs(after - before[-1]).mean())
        check("gap", took < 20 and after.max() > 60 and far <= usual, f"{title(name, view)}: {took:.1f} ms, {far:.1f} from the frame before the gap, 2 s are up to {usual:.1f}")


def loop():
    for name, view in EVERY:
        found = np.diff(film({"pattern": name, "view": view, **STILL}, 600, 15, every=3).astype(np.float32), axis=0)
        flat = found.reshape(len(found), -1)
        pieces = np.lib.stride_tricks.sliding_window_view(flat, 40, axis=0)[::2]  # begins every 0.4 s, x lights x moments
        apart, near = [], (1e9, 0, 0)
        size = (flat ** 2).sum(axis=1)
        size = np.convolve(size, np.ones(40), "valid")[::2]
        for i in range(0, len(pieces) - 20, 20):
            far = np.sqrt(np.maximum(0, size[i + 20:] + size[i] - 2 * np.einsum("nij,ij->n", pieces[i + 20:], pieces[i])) / pieces[0].size)
            if size[i] > .1 * size.mean():  # not while it stands at a red light
                apart.append(far.mean())
                near = min(near, (float(far.min()), .4 * i, .4 * (i + 20 + int(far.argmin()))))
        check("loop", near[0] >= .5 * np.mean(apart), f"{title(name, view)}: stretches lie {np.mean(apart):.1f} apart, the nearest two {near[0]:.1f}, at {near[1]:.0f} s and {near[2]:.0f} s")


def flash():
    from engine_check import flashes
    for name, view in EVERY:
        calm = []
        shown = film({"pattern": name, "view": view, "density": 1}, 180, 60, watch=calm)
        general, red = np.max([flashes(shown[i:i + 660], 60) for i in range(0, len(shown), 600)], axis=0)
        check("flash", max(general, red) <= 3 and np.mean(calm) < .02, f"{title(name, view)}: {general} flashes in a second, {red} red ones, smoothed in {np.mean(calm):.1%}")


def cost():
    clock = time.perf_counter if sys.platform == "win32" else time.thread_time
    devices = [KEYS, scene.TITAN_KEYBOARD]
    looks = {"water": {"pattern": "water"}, **{title(n, v): {"pattern": n, "view": v} for n, v in EVERY}}
    took = {name: [] for name in looks}
    for _ in range(5):
        for name, look in looks.items():
            engine, times = native.Engine(devices, AT, DESK), []
            for i in range(300):
                if i % 8 == 0:
                    engine.press(KEYS.id, 3, 1 + i % 11, i / 60)
                began = clock()
                engine.render(look, i / 60)
                times.append(clock() - began)
            took[name].append(1000 * float(np.median(times[60:])))
    middle = {name: float(np.median(values)) for name, values in took.items()}
    check("cost", max(middle.values()) <= middle["water"], ", ".join(f"{name} {value:.2f} ms" for name, value in middle.items()))


def fits():
    def grid(name, rows, columns, apart=19.05):
        return Device(name, name, "other", columns * apart, rows * apart, rows, columns, tuple(Led(r, c, (((c + .5) * apart, (r + .5) * apart),)) for r in range(rows) for c in range(columns)))
    many = [KEYS, scene.TITAN_KEYBOARD, *(dataclasses.replace(grid(f"n{i}", 1 + i % 3, 5 + i), id=f"n{i}") for i in range(8))]
    desks = {"a number pad": [grid("pad", 5, 4)], "a panel": [grid("panel", 8, 32, 10)], "a strip": [grid("strip", 1, 60)], "a lamp": [grid("lamp", 1, 1)], "a keyboard on its side": [KEYS], "ten devices": many}
    for name, view in EVERY:
        wrong = []
        for what, devices in desks.items():
            places = {KEYS.id: Place(0, 0, 90)} if "side" in what else {d.id: Place(-400 + 90 * i, -200 + 40 * i) for i, d in enumerate(devices)} if len(devices) > 1 else {}
            for spread in (0, 1):
                shown = film({"pattern": name, "view": view, "hour": 2, "spread": spread}, 30, 15, devices=devices, places=places)
                if not shown.max() > 30 or not np.ptp(shown, axis=0).max() > 3:
                    wrong.append((what, spread, shown.max(), np.ptp(shown, axis=0).max()))
        check("fits", not wrong, f"{title(name, view)}: on {len(desks)} desks {wrong or ''}")


def side():
    shown = film({"pattern": "car", "hour": 2, "weather": 1, "car_color": 0xFF0000}, 600, 30, every=6)
    unit, middle = 5.25 / 5 * scene.KEY, 466 / 2  # by hand: the rows of this keyboard lie 0, 1.25, 2.25 ... 5.25 keys below the first
    x = np.array([PLACE[c][0] for c in LISTED])
    y = np.array([PLACE[c][1] for c in LISTED])
    rows = sorted(set(y.round(1)))
    body = np.argmin(np.hypot(x - (middle - 3 * unit), y - rows[3]))
    red = shown[:, body, 0] > 1.5 * shown[:, body, 1:].max(axis=1)
    top = [i for i in np.argsort(x) if y[i].round(1) == rows[0]]
    even = np.arange(x[top].min(), x[top].max(), 4.)
    night = film({"pattern": "car", "hour": 4, "weather": 1}, 180, 30, every=6)
    strip = np.array([[np.interp(even, x[top], frame[top, c]) for c in range(3)] for frame in night]).transpose(0, 2, 1)
    strip -= strip.mean(axis=0)
    shifts, still = np.arange(-20, 21), []
    fit = [np.mean([np.mean(strip[:-1, 20:-20] * strip[1:, 20 + s:len(even) - 20 + s])]) for s in shifts]
    best = -shifts[int(np.argmax(fit))] * 4 / unit
    # Standing: the lowest rows, where only the road moves, do not change
    low = [i for i in range(len(LISTED)) if y[i].round(1) == rows[5]]
    quiet = np.abs(np.diff(shown[:, low], axis=0)).max(axis=(1, 2)) < 1.5
    begins = None
    for i, q in enumerate([*quiet, False]):
        if q and begins is None:
            begins = i
        if not q and begins is not None:
            if i - begins >= 10:
                frame = shown[(begins + i) // 2]
                still.append((begins / 5, (i - begins) / 5, bool(((frame[:, 0] > 200) & (frame[:, 1:].max(axis=1) < 60) & (y < rows[2])).any())))
            begins = None
    check("side", red.mean() >= .95, f"the car is on its key in {red.mean():.1%} of the frames")
    check("side", .5 <= best <= 2.5, f"the top row moves left by {best:.2f} units in 0.2 s")
    check("side", len(still) >= 2 and all(s[2] for s in still) and all(s[1] < 12 for s in still), f"it stands {len(still)} times in ten minutes, (since, for how long, red light seen): {still[:6]}")


def behind():
    shown = film({"pattern": "car", "view": 2, "hour": 2, "weather": 1, "density": 0}, 400, 15, every=15)
    x, y = (np.array([round(PLACE[c][n], 1) for c in LISTED]) for n in (0, 1))
    green = shown[..., 1] > 1.2 * shown[..., [0, 2]].max(axis=2)
    # Only between fields and woods, as a pavement in town is as gray as the road (the first version counted those too, and failed by it)
    country = green[:, (x < 60) & (y > sorted(set(y))[2])].mean(axis=1) > .8
    share = [float((~green[:, (y == row) & (x < 330)]).mean(axis=1)[country].mean()) for row in sorted(set(y))[2:]]
    check("behind", country.sum() > 20 and all(a < b for a, b in zip(share, share[1:])), f"{country.sum()} moments in the country, share of road from the horizon down: " + ", ".join(f"{s:.0%}" for s in share))


def above():
    shown = film({"pattern": "car", "view": 1, "hour": 2, "weather": 1, "density": 0, "car_color": 0x00FF00}, 60, 15)
    where = np.array([PLACE[c] for c in LISTED])
    green = np.maximum(0, shown[..., 1] - shown[..., [0, 2]].max(axis=2) - 40)
    there = green.sum(axis=1) > 150
    middle = (green @ where) / np.maximum(green.sum(axis=1), 1)[:, None]
    steps = np.hypot(*np.diff(middle, axis=0).T)[there[1:] & there[:-1]] / scene.KEY
    check("above", steps.max() <= 2 and there.mean() > .5, f"moves by at most {steps.max():.2f} keys from frame to frame, on the keys {there.mean():.0%} of the time")


BROKEN = (("the world stands still", "side", "d->s += d->v * dt;", ""),
          ("the scene goes on by frames", "rate", "s->time += least(SKIP, passed * e->look.value[V4E_PACE]);", "s->time += (passed > 0) / 60.;"),
          ("a red light is ignored", "side", "if (d->red && far > -1.5) {", "if (0) {"))


def broken():
    folder = native.SOURCES[0].parent
    for name, part, good, bad in BROKEN:
        text = (folder / "scenes.h").read_text()
        if text.count(good) != 1:
            check("broken", False, f"{name}: the text to break occurs {text.count(good)} times")
            continue
        with tempfile.TemporaryDirectory() as temp:
            for path in native.SOURCES:
                (Path(temp) / path.name).write_text(text.replace(good, bad) if path.name == "scenes.h" else path.read_text())
            run = subprocess.run([sys.executable, __file__, part], capture_output=True, text=True, env={**os.environ, "V4_SCENES": temp, "XDG_CACHE_HOME": temp})
        lines = [line for line in run.stdout.splitlines() if line.startswith("FAIL")]
        check("broken", run.returncode == 1 and bool(lines), f"{name}: {part} says {(lines or [run.stderr[-200:]])[0][:120]!r}")


PARTS = {f.__name__: f for f in (again, rate, gap, loop, flash, cost, fits, side, behind, above, broken)}
if __name__ == "__main__":
    for part in sys.argv[1:] or PARTS:
        PARTS[part]()
    print("Scenes check:", "FAIL in " + ", ".join(dict.fromkeys(failed)) if failed else "PASS")
    sys.exit(bool(failed))
