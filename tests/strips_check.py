#!/usr/bin/env python3
"""The patterns for light strips (native/strips.h) and the way along a device (core/paths.py), drawn by the real engine. No device is touched. About 60 seconds.

    python3 tests/strips_check.py            everything
    python3 tests/strips_check.py plane ...  only these parts

Written before the first run. The two strips are those of tests/support/strips.py, with places and ways worked out there by hand: A around a desk in 87 pieces
of 50 mm, with a second round of 950 mm, and B with 112 lights around the back of a monitor. A keyboard lies on the desk. One frame is 1/25 s, what the
controller of such a strip manages; here 100 pictures a second are drawn, so that the clock of the check is not what is measured.

Pass criteria:
  way     mm along A and B as worked out, within .5: clockwise from the middle of the front edge, seen from above, and of the lower side, seen from the front. The
          same places in the opposite order, from another light on, or with three times as many lights give the same way for the same place, within half a light. A straight
          strip of 2000 in 60 or 288 lights, and one of the same length with a corner in the middle, begin at the left end. 3000 of cable between two parts count as
          at most 150. A strip with a gap of 600 between its ends is no ring. Keys go along their rows: every step within a row is the distance of the two keys
  plane   a line 150 wide at 500 mm/s in seven directions, five of them turned, two also upward: the moment at which a light is brightest is
          (its distance along the direction - the smallest of all lights + 75) / 500, within one frame, for all lights of A, B and the keyboard. Lights at the same
          distance, also of different devices, within one frame. A level line gets to both upright sides of B at the same height together: there the times are apart as the
          heights / 500, within .01 s. There and back, two that meet: the times by hand as well. A turning line is at a light after its angle / 360 of a turn
  path    a light at 500 mm/s gets to mm s of the way after s / 500 on A, B, the three straight strips above and with "reversed" at (length - s) / 500, within one frame
  join    on B, whose first and last light lie next to each other, and on A, which overlaps: a light that runs over the join is as much light as anywhere else, within 1/3 light, is
          one piece, and never goes back. The two rounds of A show the same at the same place
  stack   B holds 5 blocks on each arm, 4 on A and 9 or 6 without halves, of sizes that this check works out itself from the seed. After n blocks the lights that are lit
          are exactly those of the first n sizes. The same seed gives the same bytes, another one others. In 12 rounds it never stops, every round gets full, none is like the one before
  typing  Built by Typing with 60 keys for a full strip, so 12 for each of the 5 blocks of an arm of B: after 12 n presses exactly the first n blocks lie at the bottom, by the sizes of
          "stack", and .35 of the next one looks out at the top end. (All of it at first: but the last block of a strip then had no way to go, as it fits exactly.) After 6 presses the
          lower edge of the first is half way from there to the bottom, within one light. A press that moves a block by a light or more shows within .1 s. Without presses no byte changes for 30 s. After 60 all is lit, 4 s later only the first block of the next round. Somebody who types 20 keys a second makes no
          light flash, and no more than 13 runs
  laid    A and B laid by the app itself, along the edge of the desk with the rear side upright (desk.along, set_faces) and behind a monitor (desk.behind_screen), get the places of
          tests/support/strips.py, within .02 mm. With the second strip on its own, a profile with "whole_desk" shows on both, and the upright line is on lights of A's rear side and of B's upper
          side that are at the same x, within half a light, in the same picture of the player
  runs    at most 13 pieces of one color on A and on B in every picture: as the patterns come, in every ready-made profile for strips, and with every setting at its lowest and highest.
          So what the driver sends (banlanx.fitted) is the picture itself
  flash   on A, B and the keyboard nothing flashes more than 3 times in a second, by the detector of native/engine_check.py, at the fastest settings too, and the
          engine never has to calm it. From the last picture of a cycle to the first of the next the light of a strip changes no more than elsewhere in the cycle
  rest    the timer is over after its minutes, breathes for 30 s, and then the picture stays the same. Nothing else stands still everywhere for 10 s, the time after which the
          service looks only 5 times a second (loop.CALM), as it comes and at its slowest. (Rising Level at its slowest does, on its way from the desk to the monitor: it goes on
          up to .2 s late there. Judged for each device alone at first: that a line is long gone from the keyboard while it crosses the desk is no rest)
  speed   a picture of A, B and the keyboard takes at most as long as the slowest pattern that was there before, and under 1 ms
  broken  copies of the engine and of the way with one mistake each fail the part that covers it
"""
import importlib.util
import math
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/support"), str(ROOT / "tests/native")]
if os.environ.get("V4_PATHS"):  # a broken copy, see broken()
    from v4 import core
    spec = importlib.util.spec_from_file_location("v4.core.paths", os.environ["V4_PATHS"])
    core.paths = sys.modules["v4.core.paths"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core.paths)
import strips  # noqa: E402
from engine_check import flashes  # noqa: E402
from strips import KEYS, PLACE_A, PLACE_B, PLACE_KEYS, WAY_A, WAY_B, A, B, engine, film, runs, strip  # noqa: E402
from v4.core import convert, desk, looks, paths, room, scene, settings  # noqa: E402
from v4.devices.network import banlanx  # noqa: E402
from v4.engine import native, player, samples  # noqa: E402

if os.environ.get("V4_ENGINE"):  # a broken copy, with all its headers
    native.SOURCES = [Path(os.environ["V4_ENGINE"]).with_name(source.name) for source in native.SOURCES]

FRAME, FPS, bad = 1 / 25, 100, []
FLAT_A = scene.Device(A.id, "Strip", "strip", 4350, 10, 1, 87, tuple(scene.Led(0, i, ((25. + 50 * i, 5.),)) for i in range(87)))  # as its controller tells it
NEW = ("line", "turning", "level", "runners", "meet", "fill", "stack", "grower", "parts", "crossing", "timer")
SOUNDLESS = {"seed": 1, "background": 0}
WHITE = {"colors": [0xFFFFFF], **SOUNDLESS}


def check(name, wrong, said=""):
    """`wrong` is empty if all is well."""
    print(f"{'FAIL' if wrong else 'PASS'}  {name:7} {str(wrong)[:700] if wrong else said}", flush=True)
    bad.extend([name] if wrong else [])


def light(pictures):
    return pictures.max(axis=-1) / 255.


def apart(a, b, round_):
    return abs((a - b + round_ / 2) % round_ - round_ / 2)


def bent(count, corner=1000., length=2000.):
    """A strip from the left to the right that turns to the user after `corner` mm. Its lights are at the hand-made way (i + .5) * pitch."""
    way = [(i + .5) * length / count for i in range(count)]
    return strip(f"t:{count}-{corner}", [(min(s, corner) - 500, max(0., s - corner) - 200, 0.) for s in way]), way


def way():
    wrong, said = [], []
    for name, places, hand, round_ in (("A", PLACE_A, WAY_A, 3400), ("B", PLACE_B, WAY_B, 1866)):
        for order, these, true in (("", places, hand), (" from the other end", places[::-1], hand[::-1])) + ((
                (" from light 40 on", places[40:] + places[:40], hand[40:] + hand[:40]),) if name == "B" else ()):
            found = paths.path(*strip("t:x", these))
            most = max(apart(a, b, round_) for a, b in zip(found.ways, true))
            said.append(f"{name}{order} {most:.2f}")
            if most > .5 or abs(found.length - round_) > .5 or not found.closed or abs(found.again - 950 * (name == "A")) > .5:
                wrong.append((name + order, most, found.length, found.again, found.closed))
    dense = paths.path(*strip("t:x", [strips.corners((i + .5) * 1866 / 336, strips.ROUND_B) for i in range(336)]))
    most = max(apart(a, 1567.5 - (i + .5) * 1866 / 336, 1866) for i, a in enumerate(dense.ways))
    said.append(f"B with 336 lights {most:.2f}")
    wrong += ["dense", most] if most > 1866 / 112 / 2 else []
    for count, corner in ((60, 2000.), (288, 2000.), (60, 1000.)):
        (device, at), true = bent(count, corner)
        for order in (1, -1):
            found = paths.path(device, at[::order])
            most = max(abs(a - b) for a, b in zip(found.ways, true[::order]))
            if most > .5 or found.closed or abs(found.length - 2000) > .5:
                wrong.append((count, corner, order, most, found.length))
    cable = paths.path(*strip("t:x", [(x, 0, 0) for x in [*range(0, 500, 50), *range(3500, 4000, 50)]]))
    wrong += [("cable", cable.ways)] if cable.closed or not 50 <= cable.ways[10] - cable.ways[9] <= 150 else []
    gap = [strips.corners(s, strips.ROUND_B) for s in range(10, 1266, 17)]
    wrong += ["a gap of 600 is a ring"] if paths.path(*strip("t:x", gap)).closed else []
    found, rows = paths.path(KEYS, [[p] for p in PLACE_KEYS]), {}
    for led, s in zip(KEYS.leds, found.ways):
        rows.setdefault(round(led.points[0][1] / 3), []).append((led.points[0][0], s))
    steps = [abs(abs(b[1] - a[1]) - (b[0] - a[0])) for row in rows.values() for a, b in zip(sorted(row), sorted(row)[1:])]
    wrong += [("keys", max(steps))] if max(steps) > .1 or not 0 <= min(found.ways) <= max(found.ways) <= found.length else []
    check("way", wrong, f"mm off: {', '.join(said)}")


# ---- the plane ----

def middles(pictures, since, until):
    """When each light was brightest within this time: the middle of its light. NaN if it was not lit."""
    shown = light(pictures)[round(since * FPS):round(until * FPS)]
    at = since + np.arange(len(shown)) / FPS
    with np.errstate(invalid="ignore"):
        return (shown * at[:, None]).sum(axis=0) / shown.sum(axis=0)


EVERY = {A.id: np.array(PLACE_A), B.id: np.array(PLACE_B), KEYS.id: np.array(PLACE_KEYS)}


def normal(direction, tilt):
    a, b = math.radians(direction), math.radians(tilt)
    return np.array([math.cos(b) * math.cos(a), math.cos(b) * math.sin(a), math.sin(b)])


def plane():
    wrong, said, worst, among = [], [], 0, 0
    v, w = 500, 150
    cases = [("left to right", {"heading": 0}, (0, 0)), ("bottom to top", {"heading": 1}, (0, 90)), ("back to front", {"heading": 2}, (90, 0))]
    cases += [(f"{a} degrees, {b} upward", {"heading": 3, "direction": a, "tilt": b}, (a, b)) for a, b in ((30, 0), (200, 0), (0, 35), (225, 50))]
    for name, more, angles in cases:
        n = normal(*angles)
        far = {id: places @ n for id, places in EVERY.items()}
        low, high = min(d.min() for d in far.values()), max(d.max() for d in far.values())
        end = (high - low + w) / v
        seen = film({"pattern": "line", **WHITE, "speed": v, "scale": w, **more}, end, FPS)
        off = {id: middles(seen[id], 0, end) - (far[id] - low + w / 2) / v for id in far}
        most = max(np.nanmax(np.abs(o)) if not np.isnan(o).any() else 9. for o in off.values())
        worst = max(worst, most)
        when, at = np.concatenate([middles(seen[id], 0, end) for id in far]), np.concatenate([*far.values()])
        near = np.abs(at[:, None] - at) < 1
        apart_ = float(np.abs(when[:, None] - when)[near].max())
        among = max(among, apart_)
        if most > FRAME or apart_ > FRAME or np.isnan(when).any():
            wrong.append((name, round(most, 3), round(apart_, 3)))
        if name == "bottom to top":  # the known case: right side going up, left side going down
            sides, times = [i for i in range(112) if abs(PLACE_B[i][0]) == 298.5], middles(seen[B.id], 0, end)
            right, left = ([i for i in sides if PLACE_B[i][0] * s > 0] for s in (1, -1))
            pairs = [(i, min(left, key=lambda j: abs(PLACE_B[i][2] - PLACE_B[j][2]))) for i in right]
            gap = max(abs(times[i] - times[j] - (PLACE_B[i][2] - PLACE_B[j][2]) / v) for i, j in pairs)
            said.append(f"both sides of B together within {gap * 1000:.1f} ms at {len(pairs)} heights")
            wrong += [("sides of B", gap)] if gap > .01 or len(pairs) != 20 else []
    said.insert(0, f"times by hand within {worst * 1000:.0f} ms in {len(cases)} directions, same distance within {among * 1000:.0f} ms")
    # There and back over 1170: 598 mm left of the middle is at .. by hand from the lowest place -565
    x = EVERY[B.id][:, 0]
    turn = 1130 / v
    seen = film({"pattern": "line", **WHITE, "speed": v, "scale": w, "travel": 1}, 2 * turn, FPS)[B.id]
    off = max(np.abs(middles(seen, 0, turn) - (x + 565) / v).max(), np.abs(middles(seen, turn, 2 * turn) - (turn + (565 - x) / v)).max())
    seen = film({"pattern": "line", **WHITE, "colors": [0xFF0000, 0x0000FF], "speed": v, "scale": w, "travel": 2}, turn, FPS)[B.id]
    off = max(off, np.abs(middles(seen[..., :1], 0, turn) - (x + 565) / v).max(), np.abs(middles(seen[..., 2:], 0, turn) - (565 - x) / v).max())
    said.append(f"there and back, and two that meet, within {off * 1000:.0f} ms")
    wrong += [("there and back", off)] if off > FRAME else []
    worst = 0
    for axis in (0, 1):  # over the desk about the middle of all lights, (0, -20), and upright about that of B, (0, 278)
        seen = film({"pattern": "turning", **WHITE, "axis": axis, "seconds": 8, "scale": 60}, 8, FPS)
        for id, places in EVERY.items():
            right, up = places[:, 0], (-20 - places[:, 1] if axis == 0 else places[:, 2] - 278)
            angle = np.degrees(np.arctan2(right, up)) % 180  # clockwise from upright. Both ends of the line pass
            shown = light(seen[id])
            for i in np.flatnonzero(np.hypot(right, up) > 250):
                window = (np.arange(400) + round(angle[i] / 360 * 800) + 600) % 800  # a half turn around the moment
                worst = max(worst, abs((shown[window, i] * (np.arange(400) - 200)).sum() / shown[window, i].sum()) / FPS if shown[window, i].any() else 9)
    said.append(f"the turning line within {worst * 1000:.0f} ms")
    wrong += [("turning", worst)] if worst > FRAME else []
    check("plane", wrong, "; ".join(said))


# ---- the way ----

def first(pictures):
    """When each light first got to half its brightness, between two pictures."""
    shown = light(pictures)
    n = (shown >= .5).argmax(axis=0)
    before, now = shown[np.maximum(n - 1, 0), range(shown.shape[1])], shown[n, range(shown.shape[1])]
    return np.where(n > 0, n - (now - .5) / np.maximum(now - before, 1e-9), 0) / FPS


def path():
    wrong, said, v = [], [], 500
    others = [bent(60, 2000.), bent(288, 2000.), bent(60, 1000.)]
    made = [A, B, *(device for (device, _), _ in others)]
    extra = {device.id: at for (device, at), _ in others}
    hand = {A.id: (WAY_A, 3400), B.id: (WAY_B, 1866), **{device.id: (way, 2000) for (device, _), way in others}}
    for reverse in (0, 1):
        for tail in (0, 1):
            seen = film({"pattern": "runners", **WHITE, "speed": v, "scale": 200, "trail": tail, "reverse": reverse}, 7, FPS, engine(made, extra))
            for id, (true, length) in hand.items():
                true = [(length - s) % length for s in true] if reverse else true
                late = first(seen[id]) - np.array(true) / v
                late = late[(np.array(true) > 60) & (light(seen[id][0]) == 0)]  # what the first picture covers has no beginning
                said.append(np.abs(late).max())
                if said[-1] > FRAME:
                    wrong.append((id, reverse, tail, said[-1]))
    check("path", wrong, f"a light is at s after s / {v} within {max(said) * 1000:.0f} ms on 5 strips, both ways, with and without a tail")


def join():
    wrong, said = [], []
    for name, true, length, pitch in (("B", WAY_B, 1866, 1866 / 112), ("A", WAY_A, 3400, 50)):
        seen = film({"pattern": "runners", **WHITE, "speed": 500, "scale": 200, "trail": 0}, 2 * length / 500, FPS)[A.id if name == "A" else B.id]
        order = np.argsort(true, kind="stable")
        if name == "A":
            twice = [(i, i + 68) for i in range(19)]
            wrong += ["the rounds of A differ"] if any((seen[:, i] != seen[:, j]).any() for i, j in twice) else []
            order = [i for i in order if i < 68]
        shown = light(seen)[:, order]
        amount, lit = shown.sum(axis=1), shown > 0
        pieces = (lit != np.roll(lit, 1, axis=1)).sum(axis=1)
        turn = np.exp(2j * np.pi * np.array(true)[order] / length)
        middle = np.unwrap(np.angle((shown * turn).sum(axis=1)))
        back = np.diff(middle).min() * length / 2 / np.pi
        said.append(f"{name}: {amount.min():.2f} to {amount.max():.2f} lights, by hand {200 / pitch:.2f}")
        if max(abs(amount - 200 / pitch)) > .34 or (pieces != 2).any() or back < -.5:
            wrong.append((name, amount.min(), amount.max(), sorted(set(pieces)), back))
    check("join", wrong, "; ".join(said) + "; one piece, never back")


# ---- blocks ----

def mixed(a, b, c):
    """hash() of engine.c, written again here: the mixing step of splitmix64, twice."""
    v, whole = a * 0x9E3779B97F4A7C15 + b, 2 ** 64 - 1
    for i in range(2):
        v &= whole
        v = (v ^ v >> 30) * 0xBF58476D1CE4E5B9 & whole
        v = (v ^ v >> 27) * 0x94D049BB133111EB & whole
        v = (v ^ v >> 31) + (0 if i else c * 0x9E3779B97F4A7C15)
    return v & whole


def chance(seed, b, c):
    """0 to 1, as a pattern with this seed gets it."""
    return (mixed(mixed(seed, 5, 5), b, c) >> 11) * 2. ** -53


def stack():
    wrong, filled, seconds = [], 0, 12
    colors = [0xFF0000, 0x00FF00, 0x0000FF]
    for mirror, blocks in ((1, {A.id: 4, B.id: 5}), (0, {A.id: 6, B.id: 9})):
        look = {"pattern": "stack", "colors": colors, "background": 0, "seed": 7, "seconds": seconds, "mirror": mirror}
        seen = film(look, 3 * seconds, FPS)
        for id, count in blocks.items():
            length, true = (3400, WAY_A) if id == A.id else (1866, WAY_B)
            along = np.array([min(s, length - s) if mirror else s for s in true])
            for round_ in range(3):
                sizes = [1 + 1.4 * chance(7, round_, 201 + i) for i in range(count)]
                for n in range(1, count + 1):  # block n lies when .85 of its time is over, and the next one is out of sight until 1
                    up_to = sum(sizes[:n]) / sum(sizes) * length / (1 + mirror)
                    at = round((round_ + (n - .04) / (count + 2)) * seconds * FPS)
                    lit = light(seen[id][at]) > 0
                    filled += 1
                    if (lit != (along < up_to)).any():
                        wrong.append((id, mirror, round_, n, int(lit.sum()), int((along < up_to).sum())))
    look = {"pattern": "stack", "seconds": 6, "seed": 7}
    one, two, three = (film({**look, "seed": seed}, 72)[B.id] for seed in (7, 7, 8))
    wrong += ["the same seed gives another game"] if (one != two).any() else []
    wrong += ["another seed gives the same game"] if (one == three).all() else []
    lit = (light(one) > 0).sum(axis=1).reshape(12, -1)
    full, still = lit.max(axis=1), max(np.diff(np.flatnonzero(np.r_[True, (one[1:] != one[:-1]).any(axis=(1, 2)), True]))) / 25
    alike = [i for i in range(11) if (one[150 * i:150 * i + 150] == one[150 * i + 150:150 * i + 300]).all()]
    wrong += [("not full", full)] if (full != 112).any() or (lit[:, 0] != 0).any() else []
    wrong += [("stands still", still, alike)] if still > 1.5 * 6 / 7 or alike else []
    check("stack", wrong, f"{filled} piles exactly as worked out, 12 rounds of B get full, all different, longest pause {still:.2f} s; same seed, same bytes")


def typing():
    wrong, arm, true = [], 933, np.array([min(s, 1866 - s) for s in WAY_B])
    sizes = [1 + 1.4 * chance(7, 0, 201 + i) for i in range(5)]
    sizes = [arm * size / sum(sizes) for size in sizes]
    look, made, moment = {"pattern": "typed", "presses": 60, "seed": 7, "background": 0}, engine((B, KEYS)), [0.]

    def show(seconds, presses=0):
        """The pictures of B while so many keys are pressed, evenly, in this time."""
        seen = []
        for i in range(round(seconds * 50)):
            if presses and int((i + 1) * presses / round(seconds * 50)) > int(i * presses / round(seconds * 50)):
                made.press(KEYS.id, 3, 1 + i % 11, moment[0])
            seen.append(np.frombuffer(made.render(look, moment[0])[B.id], np.uint8).reshape(-1, 3))
            moment[0] += .02
        return np.array(seen)
    low = lambda lit: np.sort(true[lit])  # noqa: E731
    waiting = show(1)[-1].max(axis=1) > 0
    if (waiting != (true >= arm - .35 * sizes[0])).any():
        wrong.append(("the first one waits", low(waiting)))
    show(3, 6)
    middle = low(show(1)[-1].max(axis=1) > 0)
    if abs(middle[0] - (arm - .35 * sizes[0]) / 2) > 1866 / 112 or abs(middle[-1] - middle[0] - sizes[0]) > 2 * 1866 / 112:
        wrong.append(("half way", middle[0], middle[-1] - middle[0]))
    show(3, 6)
    for n in range(1, 5):
        lit = show(1)[-1].max(axis=1) > 0
        if (lit != ((true < sum(sizes[:n])) | (true >= arm - .35 * sizes[n]))).any():
            wrong.append((n, int(lit.sum())))
        still = show(30)
        wrong += [(n, "moves by itself")] if (still != still[0]).any() else []
        made.press(KEYS.id, 3, 3, moment[0])
        wrong += [(n, "a press does not show")] if (show(.1)[-1] == still[0]).all() and (arm - .35 * sizes[n] - sum(sizes[:n])) / 12 > 17 else []
        show(4, 11)
    full = show(2)
    wrong += [("not full for two seconds", int((full[10:].max(axis=2) > 0).sum(axis=1).min()))] if (full[10:].max(axis=2) == 0).any() else []
    after = show(3)[-1].max(axis=1) > 0
    new = [1 + 1.4 * chance(7, 1, 201 + i) for i in range(5)]
    wrong += [("the next round", int(after.sum()))] if (after != (true >= arm - .35 * arm * new[0] / sum(new))).any() else []
    made, moment[0], calmed, seen = engine(), 0., 0, {A.id: [], B.id: []}
    for i in range(60 * 60):
        if i % 3 == 0:
            made.press(KEYS.id, 3, 1 + i % 11, i / 60)
        frame = made.render({"pattern": "typed", "presses": 20}, i / 60)
        calmed += made.calming
        for id in seen:
            seen[id].append(np.frombuffer(frame[id], np.uint8).reshape(-1, 3))
    most = max(max(flashes(np.array(one), 60)) for one in seen.values())
    several = max(runs(one) for id in seen for one in seen[id])
    wrong += [("fast", most, calmed, several)] if most > 3 or calmed or several > 13 else []
    check("typing", wrong, f"every 12 keys a block, exactly; still for 30 s without a key; at 20 keys a second and 20 for a full strip {most} flashes a second at most, {several} runs")


def laid():
    now, wrong = {"width": 1200, "depth": 600, "devices": []}, []
    first = {"id": A.id, "on": True, "length": 4350, **desk.along(now, FLAT_A, 4350, "under")}
    desk.set_faces(now, FLAT_A, first, ("back",))
    desk.set_start(now, FLAT_A, first, ["back left", 0])
    second = {"id": B.id, "on": True, **desk.behind_screen(now, B, size=(597, 336), y=-200, inset=0)}
    data = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    data["desk"] = {"unit": "cm", "snap": True, "current": "A", "arrangements": {"A": {"width": 1200, "depth": 600, "devices": [first, second]}}}
    data["looks"] = [{"name": "Line", "whole_desk": True, "layers": [{"pattern": "line", "colors": [0xFFFFFF], "scale": 200, "speed": 500, "background": 0}]}, {"name": "Red", "layers": [{"pattern": "sync", "colors": [0xFF0000]}]}]
    data["showing"], data["devices"] = {"look": "Line"}, {B.id: {"mode": "own", "look": "Red"}}
    data, problems = looks.clean(data)
    found = room.lifted(data, [FLAT_A, B])
    off = max(math.dist(light[0][:3], place) for id, places in ((A.id, PLACE_A), (B.id, PLACE_B)) for light, place in zip(found[id], places))
    wrong += [("places", off, problems)] if off > .02 or problems else []
    play, pairs, apart_, lit = player.Player(), [(i, min(range(20, 56), key=lambda j: abs(PLACE_B[j][0] - PLACE_A[i][0]))) for i in range(6, 17)], 0, 0
    play.listen = lambda wanted: None
    play.arrange(data, [FLAT_A, B], {})
    for n in range(100):
        frame = play.frames(n / 25)
        a, b = (np.frombuffer(frame[id], np.uint8).reshape(-1, 3).max(axis=1) / 255. for id in (A.id, B.id))
        lit += (b > 0).any()
        for i, j in pairs:
            inside = abs(PLACE_A[i][0] - PLACE_B[j][0]) < 9
            apart_ += inside and (a[i] == 1 and b[j] == 0 or b[j] == 1 and a[i] == 0)
    wrong += [("together", apart_, lit)] if apart_ or lit < 30 else []
    check("laid", wrong, f"the app's own places are those worked out, within {off:.3f} mm; {len(pairs)} pairs of lights at the same x, never one full and the other dark in one picture")


# ---- what a controller shows ----

def cycle(name, values):
    """Seconds after which the pattern begins anew on B, by hand. The timer: until it is over."""
    v = values.get("speed", 1)
    return {"line": lambda: (1130 + values["scale"]) / v, "turning": lambda: values["seconds"], "runners": lambda: 1866 / v, "meet": lambda: 2 * (933 - values["scale"]) / v,
            "crossing": lambda: 1866 / v, "grower": lambda: 6 * 1866 / v, "timer": lambda: 60 * values["minutes"]}.get(name, lambda: values.get("seconds"))()


def usual(name):
    return {key: p.default for key, p in native.patterns()[name].parameters.items()}


def extremes(name):
    """Looks with one setting after the other at its lowest and highest, and some with all of them thrown."""
    ranges, dice = native.patterns()[name].parameters, random.Random(3)
    keys = [key for key in ranges if key not in ("background", "seed", "room")]
    for key in keys:
        whole = ranges[key].kind != "number"
        for value in {ranges[key].low, ranges[key].high, *(range(int(ranges[key].low), int(ranges[key].high) + 1) if whole and ranges[key].high < 12 else ())}:
            yield {key: value}
    for _ in range(12):
        yield {key: dice.choice((ranges[key].low, ranges[key].high, ranges[key].default)) for key in keys}


def ready():
    return [(s["name"], s["look"]) for s in samples.SAMPLES if s["category"] == "Strips"]


def runs_():
    wrong, table, count = [], {}, 0
    borders = {A.id: banlanx.most(87), B.id: banlanx.most(112)}
    for name in NEW:
        most = {A.id: 0, B.id: 0}
        for i, more in enumerate(({}, *extremes(name))):
            values = {**usual(name), **more}
            length = max(1., min(cycle(name, values), 20)) if name != "timer" else 5
            seen = film({"pattern": name, **more}, length, 25 if length < 8 else 12)
            for id in most:
                found = max(map(runs, seen[id]))
                count += len(seen[id])
                most[id] = found if i == 0 else most[id]
                if found > borders[id]:
                    wrong.append((name, more, id, found))
        table[name] = most
    for name, look in ready():
        seen = film(look, 20, 12)
        for id in borders:
            if max(map(runs, seen[id])) > borders[id]:
                wrong.append((name, id, max(map(runs, seen[id]))))
            for picture in seen[id][::20]:
                colors = [tuple(map(int, c)) for c in picture]
                if banlanx.fitted(colors, borders[id]) != colors:
                    wrong.append((name, "the driver changes it"))
    wrong += [] if set(borders.values()) == {13} else [borders]
    check("runs", wrong, f"{count} pictures and {len(ready())} profiles. As they come, A and B: " + ", ".join(f"{name} {m[A.id]}/{m[B.id]}" for name, m in table.items()))


def flash():
    wrong, said, most = [], [], 0
    for name in NEW:
        ranges = native.patterns()[name].parameters
        fast = {key: ranges[key].high for key in ("speed", "count") if key in ranges} | {"seconds": ranges["seconds"].low} if "seconds" in ranges else \
            {key: ranges[key].high for key in ("speed", "count") if key in ranges}
        for more in ({}, fast, {**fast, "scale": ranges["scale"].low} if "scale" in ranges else {}, *({**fast, "travel": n} for n in (1, 2, 3) if "travel" in ranges), {**fast, "trail": 0} if "trail" in ranges else {}, *({**fast, "mirror": n} for n in (0, 1) if "mirror" in ranges)):
            made, calmed = engine(), 0
            seen = []
            for i in range(60 * 8):
                frame = made.render({"pattern": name, **more}, i / 60)
                calmed += made.calming
                seen.append(np.concatenate([np.frombuffer(frame[id], np.uint8).reshape(-1, 3) for id in (A.id, B.id)]))
            seen = np.array(seen)
            for part in (seen[:, :87], seen[:, 87:]):
                found = max(flashes(part, 60))
                most = max(most, found)
                if found > 3:
                    wrong.append((name, more, found))
            if calmed:
                wrong.append((name, more, f"calmed {calmed} times"))
        values = usual(name) | ({"minutes": 1} if name == "timer" else {})
        turn = cycle(name, values)
        seen = film({"pattern": name, **({"minutes": 1} if name == "timer" else {})}, 2.2 * turn if name != "timer" else 62, FPS)[B.id]
        step = np.abs(np.diff(light(seen).mean(axis=1)))
        near = [n for k in (1, 2) for n in range(round(k * turn * FPS) - 12, round(k * turn * FPS) + 12) if n < len(step)]
        jump, else_ = step[near].max(), np.delete(step, near).max()
        said.append(f"{name} {jump:.3f}")
        if jump > else_ + .001:  # .004 at 25 pictures a second, which caught the bounce of Meeting Lights at another moment in each half of a cycle
            wrong.append((name, "jumps where it begins anew", round(jump, 3), round(else_, 3)))
    check("flash", wrong, f"at most {most} flashes a second, never calmed. Change of light from one cycle to the next (1 is all): {', '.join(said)}")


def rest():
    wrong = []
    seen = film({"pattern": "timer", "minutes": 1}, 45, 10, start=58)
    shown = {id: light(seen[id]) for id in seen}
    for id in (A.id, B.id):
        breathing = shown[id][25:320].max(axis=1)
        if (shown[id][330:] != shown[id][330]).any() or breathing.max() < .9 or shown[id][330:].max() > 0:
            wrong.append((id, breathing.max(), shown[id][330:].max()))
    slow = {}
    for name in NEW[:-1]:
        ranges = native.patterns()[name].parameters
        values = {"speed": ranges["speed"].low} if "speed" in ranges else {"seconds": ranges["seconds"].high}
        for more in ({}, values):
            one = np.concatenate([*film({"pattern": name, **more}, 125, 5).values()], axis=1)
            slow[name] = float(np.diff(np.flatnonzero(np.r_[True, (one[1:] != one[:-1]).any(axis=(1, 2)), True])).max() / 5)
            if slow[name] >= 10 and (not more or name != "level"):
                wrong.append((name, more, "still for", slow[name]))
    check("rest", wrong, f"the timer rests 30 s after its end. Longest pause of the others at their slowest: {max(slow.values()):.1f} s ({max(slow, key=slow.get)})")


def speed():
    clock, cost = time.thread_time if sys.platform != "win32" else time.perf_counter, {}
    for name in native.patterns():
        for _ in range(3 if name in NEW else 1):
            made, took = engine(), []
            for i in range(120):
                begin = clock()
                made.render({"pattern": name}, i / 25)
                took.append(clock() - begin)
            cost[name] = min(cost.get(name, 9e9), 1000 * float(np.median(took[30:])))
    new, old = max(NEW, key=cost.get), max(set(cost) - set(NEW), key=cost.get)
    judged = (os.cpu_count() or 1) >= 8
    check("speed", [(new, cost[new], old, cost[old])] if judged and (cost[new] > cost[old] or cost[new] >= 1) else [],
          f"{cost[new]:.2f} ms at most ({new}); before {np.median([cost[n] for n in cost if n not in NEW]):.2f} on average and {cost[old]:.2f} at most ({old})")


BROKEN = (  # name, part that must notice, text in strips.h or paths.py, its replacement
    ("height does not count", "plane", "at.y * p->y + at.z * p->z;", "at.y * p->y;"),
    ("a plane begins at the desk's edge instead of the first light", "plane", "p.low = fmin(p.low, at);", "p.low = fmin(p.low, at) - 60;"),
    ("a plane goes by the number of a light", "plane", "along_plane(&f->plane, at), ", "along_plane(&f->plane, at) + 4 * k->led->column, "),
    ("the way starts anew at the corner", "way", "around a corner the straight", None),
    ("a strip's own direction counts", "way", "ring, grain, again if again > 1.5 * grain else 0., True)", None),
    ("the front end is sharp at the join", "join", "if (gap - behind < a.grain / 2 && edge) {", "if (0) {"),
    ("a ring has a pause at its join", "join", "turn = a.ring ? a.length :", "turn = a.ring ? a.length + 40 :"),
    ("reversed is not another way", "path", "a->s = way->closed ? around(-s, way->length) : way->length - s;", "a->s = s;"),
    ("blocks go by the number of a light", "stack", "if (a.s >= at && a.s < at + size", "if (floor(a.s / 100) * 100 >= at && a.s < at + size"),
    ("a full strip stays full", "stack", "pile(f, k, floor(f->t), wrap(f->t), 0, 0)", "pile(f, k, floor(fmin(f->t, 2.7)), wrap(fmin(f->t, 2.7)), 0, 0)"),
    ("a key counts for less than a notch", "typing", "(double)(e->touch_total - b->counted) / e", ".9 * (double)(e->touch_total - b->counted) / e"),
    ("the next round begins at once", "typing", "(b->feast += step) >= FEAST", "(b->feast += step) >= 0"),
    ("a tail has as many steps as it likes", "runs", "steps_ = free_ < 6 ? free_ : 6;", "steps_ = 12 * (free_ > 0);"),
    ("fast ones may flash", "flash", "#define OFTEN 2.0 ", "#define OFTEN 99. "),
    ("the timer breathes on", "rest", "over_ < 30 ? wave01(over_ / 3) : 0", "wave01(over_ / 3)"),
)


def broken():
    wrong, running = [], []
    with tempfile.TemporaryDirectory() as folder:
        for i, (name, part, good, worse) in enumerate(BROKEN):
            place = Path(folder) / str(i)
            place.mkdir()
            for source in native.SOURCES:
                (place / source.name).write_bytes(source.read_bytes())
            env = {**os.environ, "XDG_CACHE_HOME": folder, "TMPDIR": folder}
            header, python = place / "strips.h", (ROOT / "v4/core/paths.py").read_text()
            if worse is None:
                good, worse = {"the way starts anew at the corner": ("    for step in steps:\n        ways.append(ways[-1] + step)", "    for step in steps:\n        ways.append((ways[-1] + step) % 1100)"),
                               "a strip's own direction counts": ("(way - start if clockwise else start - way)", "(way - start)")}[name]
                text, target = python, place / "paths.py"
                env["V4_PATHS"] = str(target)
            else:
                text, target = header.read_text(), header
                env["V4_ENGINE"] = str(place / "engine.c")
            if text.count(good) != 1:
                wrong.append(f"{name}: the text to break occurs {text.count(good)} times")
                continue
            target.write_text(text.replace(good, worse))
            running.append((name, part, subprocess.Popen([sys.executable, __file__, part], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)))
        for name, part, process in running:
            output = process.communicate()[0]
            if process.returncode != 1 or f"FAIL  {part}" not in output:
                wrong.append((name, part, output[-300:]))
    check("broken", wrong, f"{len(BROKEN)} mistakes are all noticed")


PARTS = {"way": way, "plane": plane, "path": path, "join": join, "stack": stack, "typing": typing, "laid": laid, "runs": runs_, "flash": flash, "rest": rest, "speed": speed, "broken": broken}

if __name__ == "__main__":
    for name in sys.argv[1:] or PARTS:
        PARTS[name]()
    sys.exit(bool(bad))
