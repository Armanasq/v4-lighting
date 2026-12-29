#!/usr/bin/env python3
"""Checks the scenes, the small worlds of v4/native/scenes.h: a car on its way and the others. No device is opened.

    python3 tests/scenes_check.py [part ...]

Criteria, written before the first run, for every scene from every point of view:
    again     the same calls give the same bytes. Another "seed", or the same one begun at another moment, is another course: over 20 s
              the pictures lie at least 6 of 255 apart on average
    rate      30, 60 and 120 pictures a second show the same at the same moments for 60 s, within 1 of 255
    gap       after an hour without a frame the next one is there within 20 ms, is not dark, and is like the one before: at most as far from it as two
              pictures 2 s apart ever are
    loop      no stretch of 8 s comes back within ten minutes: with the hour and the weather held still, what moves in one, 5 pictures a second, is nowhere much nearer to
              a later one than the nearest stretches of two courses with different seeds are, which can't be a loop: at least 3/4 of that, the median of three pairs. (The first
              version compared the pictures themselves, and two rides along a beach in the same light counted as a loop. The second asked for half of what two
              stretches lie apart on average: that turned out not to be so between two seeds either, 0.32 to 0.47. A copy that does loop must fail, see broken)
    flash     over three minutes no second with more than 3 flashes on a quarter of the keyboard (WCAG 2.3.1, the detector of
              tests/native/engine_check.py), and the engine has to smooth the picture in less than 2 % of the frames
    cost      a frame costs at most what "water" costs on the same desk and 10%, median of 5 rounds, taken in turn. The city costs the same as
             water to within 1%, and water itself came out between 100 and 111 µs in three runs, so without the 10% chance would decide
    fits      a number pad, a panel of 8 x 32 lights, a strip alone, a single lamp, a keyboard on its side, a desk of ten devices: a valid frame that is not dark, and moves
Known answers, by hand from the rules of the scene:
    side      the car stays where it is: its color is the strongest on the key over its middle in at least 95 % of ten minutes at noon. What stands beside the road moves to the
              left: along the top row, where the lamps are at night, the picture 0.2 s later fits best when moved left by 0.5 to 2.5 keys (4.6 to 9 units a second). It stands still for 2 s or
              more at least twice in ten minutes, each time with a red light in the picture, and goes on after it
    behind    at noon the road narrows from row to row: the lower the row, the more of its keys are road
    above     the car never jumps: where its color is brightest moves by at most 2 keys in 1/15 s
    town      from above a city has a plan of its own at every start: over 8 seeds at least 6 different sets of columns are street. Its lights go by the rule, once
              round in 11.5 to 14.5 s: on a road without cars the keys that are ever red or green say so in turn, and go through it 4.1 to 5.3 times a minute. The traffic never locks up:
              over 30 minutes at the highest density no minute passes in which fewer than a third of the street keys change
    skyline   from the side the windows light up by night: in the third and fourth row at least 8 keys on average show the color of one at night and less than 1 by day,
              and they change one by one: of those lit half are still lit 10 s later, 3 units further left, as the near houses pass by 0.3 units a second. A train's light runs along a strip at 5 to 9 units a second,
              at least 8 times in ten minutes, in both directions
    jungle    from the side the water falls: what a key of the waterfall shows, the key below it shows later, at 5.2 rows a second (2.6 / 0.5 in the source), so after
              0.18 s: that fits better than the other way round. By night eyes look out of the dark at least 5 times in ten minutes: two keys of one row, 1.5 to 3 apart,
              yellow for 3 s or more. From above the river is never cut: on a panel of 6 x 22 lights, of every 2 columns next to each other one at least has a blue light, in 8 of 8 starts
    pavement  people go by in both directions at the pace of one: with red the only color of coats, by day, what is red on the row of the coats moves from key to key at
              0.8 to 2 units a second, at least 10 times each way in ten minutes. In the rain there are umbrellas over them: at least twice as much of the row above the
              heads has a strong color as on a dry day
Damaged copies of scenes.h must fail: the world stands still, the scene goes on by frames and not by time, a red light is ignored, the course comes back after 100 s, cars that wait for each other wait for ever.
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
VIEWS = {"car": ("above", "side", "behind"), "city": ("above", "side"), "jungle": ("above", "side"), "street": ("the pavement",)}
EVERY = [(name, n) for name, views in VIEWS.items() for n in range(len(views))]
LISTED = [led.row * KEYS.columns + led.column for led in KEYS.leds if led.row < 6]
PLACE = {led.row * KEYS.columns + led.column: led.points[0] for led in KEYS.leds}
STILL = {"hour": 2, "weather": 1}
failed = []


def check(name, good, text):
    print(f"{'PASS' if good else 'FAIL'}  {name}: {text}", flush=True)
    if not good:
        failed.append(name)
        if "V4_SCENES" in os.environ:  # a damaged copy has shown what it had to
            sys.exit(1)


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
    def pieces(look):
        found = np.diff(film({**look, **STILL}, 600, 15, every=3).astype(np.float32), axis=0)
        found = found.reshape(len(found), -1)
        size = np.convolve((found ** 2).sum(axis=1), np.ones(40), "valid")[::2]
        return np.lib.stride_tricks.sliding_window_view(found, 40, axis=0)[::2], size  # begins every 0.4 s, x lights x moments

    def nearest(one, two):
        (a, size), (b, other), best = one, two, (1e9, 0, 0)
        for i in range(0, len(a) - 20, 20):
            first = i + 20 if a is b else 0
            far = np.sqrt(np.maximum(0, other[first:] + size[i] - 2 * np.einsum("nij,ij->n", b[first:], a[i])) / a[0].size)
            if size[i] > .1 * size.mean():  # not while it stands at a red light
                best = min(best, (float(far.min()), .4 * i, .4 * (first + int(far.argmin()))))
        return best
    for name, view in EVERY:
        course = [pieces({"pattern": name, "view": view, "seed": seed}) for seed in range(3)]
        within, between = nearest(course[0], course[0]), float(np.median([nearest(course[i], course[j])[0] for i, j in ((0, 1), (0, 2), (1, 2))]))
        check("loop", within[0] >= .75 * between, f"{title(name, view)}: the nearest two stretches lie {within[0]:.1f} apart, at {within[1]:.0f} s and {within[2]:.0f} s, those of two seeds {between:.1f}")


def flash():
    from engine_check import flashes
    for name, view in EVERY:
        calm = []
        shown = film({"pattern": name, "view": view, "density": 1, "hour": 4, "weather": 2} if name == "jungle" and view else  # a storm by night, with lightning
                     {"pattern": name, "view": view, "density": 1}, 180, 60, watch=calm)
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
    check("cost", max(middle.values()) <= 1.1 * middle["water"], ", ".join(f"{name} {value:.2f} ms" for name, value in middle.items()))


def grid(name, rows, columns, apart=19.05):
    return Device(name, name, "other", columns * apart, rows * apart, rows, columns, tuple(Led(r, c, (((c + .5) * apart, (r + .5) * apart),)) for r in range(rows) for c in range(columns)))


def fits():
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
    shown = film({"pattern": "car", "view": 0, "hour": 2, "weather": 1, "density": 0, "car_color": 0x00FF00}, 60, 15)
    where = np.array([PLACE[c] for c in LISTED])
    green = np.maximum(0, shown[..., 1] - shown[..., [0, 2]].max(axis=2) - 40)
    there = green.sum(axis=1) > 150
    middle = (green @ where) / np.maximum(green.sum(axis=1), 1)[:, None]
    steps = np.hypot(*np.diff(middle, axis=0).T)[there[1:] & there[:-1]] / scene.KEY
    check("above", steps.max() <= 2 and there.mean() > .5, f"moves by at most {steps.max():.2f} keys from frame to frame, on the keys {there.mean():.0%} of the time")


def town():
    look = {"pattern": "city", "view": 0, "hour": 2, "weather": 1}
    x, y = (np.array([PLACE[c][n] for c in LISTED]) for n in (0, 1))
    third = [i for i in np.argsort(x) if y[i].round(1) == sorted(set(y.round(1)))[2]]  # a row between two streets
    plans = set()
    for seed in range(8):
        shown = film({**look, "seed": seed, "density": 0}, .1, 30)[0][third]
        plans.add(tuple(np.ptp(shown, axis=1) < 24))  # a road is gray, a roof or a park is not
    check("town", len(plans) >= 6, f"{len(plans)} street plans over 8 starts")
    shown = film({**look, "density": 0}, 300, 15, every=3)
    told = shown[..., 1] - shown[..., 0]  # over 0 is green, under 0 is red
    lights = [i for i in range(len(LISTED)) if np.quantile(told[:, i], .2) < -15 and np.quantile(told[:, i], .7) > 15]
    turns = [float(((told[1:, i] > 0) & (told[:-1, i] <= 0)).sum() / 5) for i in lights]
    check("town", len(lights) >= 4 and 4.1 <= np.median(turns) <= 5.3, f"{len(lights)} keys show a light, which turns green {np.median(turns):.1f} times a minute (by hand 60 / 14.5 to 60 / 11.5: 4.1 to 5.2)")
    street = np.isin(y.round(1), [sorted(set(y.round(1)))[n] for n in (1, 4)])
    for seed in (8, 15):  # starts at which cars do lock up without the rule against it
        shown = film({**look, "density": 1, "seed": seed}, 1800, 4)
        moved = [float((np.ptp(shown[i:i + 240, street], axis=0).max(axis=1) > 60).mean()) for i in range(0, 7200, 240)]
        check("town", min(moved) > 1 / 3, f"variation {seed}: in every minute of 30 at least {min(moved):.0%} of the keys on a street change")


def skyline():
    look = {"pattern": "city", "view": 1, "weather": 1}
    rows = sorted({round(PLACE[c][1], 1) for c in LISTED})
    middle = [i for i, c in enumerate(LISTED) if round(PLACE[c][1], 1) in rows[2:4]]

    def windows(hour):
        shown = film({**look, "hour": hour}, 300, 10, every=20)[:, middle]
        return (shown[..., 0] > 195) & (shown[..., 0] > 1.25 * shown[..., 2]) & (shown[..., 1] > .45 * shown[..., 0])
    night, noon = windows(4), windows(2)
    x, y = (np.array([PLACE[LISTED[i]][n] for i in middle]) for n in (0, 1))
    unit = 5.25 / 5 * scene.KEY
    beside = (np.abs(x[:, None] - 3 * unit - x) < .75 * unit) & (np.abs(y[:, None] - y) < 1)  # from which key to which
    seen = night[:-5] & beside.any(axis=1)
    stay = float((seen & (night[5:] @ beside.T)).sum() / seen.sum())
    check("skyline", night.sum(axis=1).mean() >= 8 and noon.sum(axis=1).mean() < 1 and stay > .5,
          f"{night.sum(axis=1).mean():.1f} windows on two rows at night, {noon.sum(axis=1).mean():.1f} at noon, {stay:.0%} of them still lit 10 s later")
    n = 60
    strip = Device("strip", "Strip", "strip", 1200, 10, 1, n, tuple(Led(0, i, (((i + .5) * 1200 / n, 5.),)) for i in range(n)))
    devices, places = [KEYS, strip], {**AT, "strip": Place(0, 205)}
    engine = native.Engine(devices, places, DESK)
    lit = np.array([np.frombuffer(engine.render({**look, "hour": 4}, 100 + i / 20)["strip"], np.uint8).reshape(-1, 3)[:, 0] for i in range(12000)], float)
    lit -= np.median(lit, axis=0)
    there, speeds, begin = lit.max(axis=1) > 60, [], None
    for i, on in enumerate([*there, False]):
        if on and begin is None:
            begin = i
        if not on and begin is not None:
            part = lit[begin:i].clip(0)
            whole = (part[:, 0] < 20) & (part[:, -1] < 20)  # all of the train is above the strip
            if whole.sum() > 10:
                middle_of = part[whole] @ np.arange(n) / part[whole].sum(axis=1)
                speeds.append(float(np.polyfit(np.flatnonzero(whole) / 20, middle_of, 1)[0]) * 1200 / n / unit)
            begin = None
    check("skyline", len(speeds) >= 8 and all(4.9 <= abs(v) <= 9.1 for v in speeds) and min(speeds) < 0 < max(speeds),
          f"{len(speeds)} trains, units a second along the strip: " + ", ".join(f"{v:.1f}" for v in speeds))


def jungle():
    x, y = (np.array([PLACE[c][n] for c in LISTED]) for n in (0, 1))
    unit, rows = 5.25 / 5 * scene.KEY, sorted(set(y.round(1)))
    shown = film({"pattern": "jungle", "hour": 2, "weather": 1}, 40, 50)
    middle = (y > rows[1]) & (y < rows[5])
    falls = max(x[middle & (x < 300)], key=lambda a: shown[:, middle & (np.abs(x - a) < .6 * unit), 2].mean())
    column = [int(np.argmin(np.hypot(x - falls, y - row))) for row in rows[1:5]]
    light = shown[:, column].sum(axis=2)
    light = (light - light.mean(axis=0)) / light.std(axis=0)

    def alike(late):  # how well the row above, `late` pictures ago, tells what a row shows
        return float(np.mean([np.mean(light[60:-60, i] * light[60 + late:len(light) - 60 + late, i + 1]) for i in range(3)]))
    fits_best = max(range(-25, 26), key=alike)
    check("jungle", 6 <= fits_best <= 13, f"the water reaches the next row after {fits_best / 50:.2f} s (by hand 0.18 to 0.19), alike {alike(fits_best):.2f}, the other way round {alike(-fits_best):.2f}")
    shown = film({"pattern": "jungle", "hour": 4, "weather": 1}, 600, 10, every=5)
    yellow = (shown[..., 0] > 150) & (shown[..., 1] > .6 * shown[..., 0]) & (shown[..., 1] < .92 * shown[..., 0]) & (shown[..., 2] < 60)
    pair = (np.abs(y[:, None] - y) < 1) & (np.abs(x[:, None] - x) > 1.5 * unit) & (np.abs(x[:, None] - x) < 3 * unit)
    open_ = np.array([bool(pair[np.ix_(k, k)].any()) for k in yellow])
    looks = [len(part) for part in "".join(".x"[int(o)] for o in open_).replace("x.x", "xxx").split(".") if len(part) >= 6]
    check("jungle", len(looks) >= 5, f"eyes look out of the dark {len(looks)} times in ten minutes, for {', '.join(f'{n / 2:.0f}' for n in looks)} s")
    whole, panel = 0, grid("panel", 6, 22)  # without the gaps of a keyboard: the river of one start runs through the one above the arrow keys
    for seed in range(8):
        frame = film({"pattern": "jungle", "view": 0, "hour": 2, "weather": 1, "density": 0, "seed": seed}, 3, 30, devices=(panel,), places={}).mean(axis=0)
        blue = (frame[:, 2] > 1.05 * frame[:, 1]).reshape(6, 22).any(axis=0)
        whole += (blue[:-1] | blue[1:]).all()
    check("jungle", whole == 8, f"the river runs from edge to edge in {whole} of 8 starts")


def pavement():
    unit, width = 5.25 / 5 * scene.KEY, 44
    panel = grid("panel", 6, width, unit)
    # The device's own unit is a fifth of its height, so a column is one unit wide. The row of coats is at 1.9 units, that is row 3 from the top; umbrellas are on row 1
    look = {"pattern": "street", "hour": 2, "colors": [0xFF0000], "density": .4}
    shown = film({**look, "weather": 1}, 600, 10, devices=(panel,), places={}).reshape(-1, 6, width, 3)
    red = (shown[:, 3, :, 0] > 170) & (shown[:, 3, :, 1:].max(axis=2) < 110)
    paths, done = [], []
    for i, now in enumerate(red):
        spots = [float(np.mean(k)) for k in np.split(np.flatnonzero(now), np.flatnonzero(np.diff(np.flatnonzero(now)) > 1) + 1) if len(k) in (1, 2)]
        for path in paths[:]:
            near = [a for a in spots if abs(a - path[-1][1]) <= 1]
            if near:
                path.append((i, near[0]))
                spots.remove(near[0])
            elif i - path[-1][0] > 10:
                paths.remove(path)
                done.append(path)
        paths += [[(i, a)] for a in spots]
    speeds = [(p[-1][1] - p[0][1]) / (p[-1][0] - p[0][0]) * 10 for p in done if abs(p[-1][1] - p[0][1]) >= 10]
    walk = [v for v in speeds if .8 <= abs(v) <= 2]
    check("pavement", sum(v > 0 for v in walk) >= 10 and sum(v < 0 for v in walk) >= 10 and len(walk) > .8 * len(speeds),
          f"{sum(v > 0 for v in walk)} walk to the right and {sum(v < 0 for v in walk)} to the left at {min(map(abs, walk), default=0):.2f} to {max(map(abs, walk), default=0):.2f} units a second, {len(speeds) - len(walk)} at another pace")
    # Umbrellas have colors of their own; rain itself is pale blue and as frequent on row 2 (faces) as on row 1, so only strong colors count
    def colored(weather):
        row = film({**look, "weather": weather, "density": 1}, 120, 10, start=100., devices=(panel,), places={}).reshape(-1, 6, width, 3)[300:, 1]
        return float((np.ptp(row, axis=2) > 110).mean())
    dry, wet = colored(1), colored(2)
    check("pavement", wet >= 2 * dry and wet > .02, f"umbrellas and balloons cover {dry:.1%} of the row above the heads on a dry day, {wet:.1%} in the rain")


BROKEN = (("the world stands still", "side", "d->s += d->v * dt;", ""),
          ("the scene goes on by frames", "rate", "s->time += least(SKIP, passed * e->look.value[V4E_PACE]);", "s->time += (passed > 0) / 60.;"),
          ("a red light is ignored", "side", "if (d->red && far > -1.5) {", "if (0) {"),
          ("the course comes back", "loop", "    s->time += least(SKIP,", "    if (s->time > 100) { const uint64_t seed = s->seed; begin_scene(e, world, view); s->seed = seed; VIEWS[world][view].begin(s); }\n    s->time += least(SKIP,"),
          ("cars that wait for each other wait for ever", "town", "if (c->stood > 26 ||", "if ("))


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


PARTS = {f.__name__: f for f in (again, rate, gap, loop, flash, cost, fits, side, behind, above, town, skyline, jungle, pavement, broken)}
if __name__ == "__main__":
    for part in sys.argv[1:] or PARTS:
        if part == "broken" and sys.platform == "win32":
            print("SKIP  broken: compiles with GCC")
            continue
        PARTS[part]()
    print("Scenes check:", "FAIL in " + ", ".join(dict.fromkeys(failed)) if failed else "PASS")
    sys.exit(bool(failed))
