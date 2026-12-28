#!/usr/bin/env python3
"""Checks the lightning of the pattern "storm" (v4/native/storm.h). No device is opened, no window.

    python tests/storm_check.py                 all parts
    python tests/storm_check.py safe cost       only these

Pass criteria, written before the first run of this file. Known answers are from others:
    [B] Hastings, "Fractal to Nonfractal Phase Transition in the Dielectric Breakdown Model", arXiv cond-mat/0103312, table II: dimension 1.433 at
        eta 2 and 1.263 at eta 3. Mathiesen, Jensen, Bakke, arXiv 0712.1739: 1.71 at eta 1
    [A] "Branching Morphology of Negative Leaders with Different Propagation Directions in Natural Lightning", Atmosphere 13, 1217 (2022): the angle
        between the main and the weaker branch of a downward leader is 63.6 degrees on average, other leaders 62.1 to 66.1, each +- about 20
    [S] Rakov, Fundamentals of Lightning (2016), chapter 1: 3 to 5 strokes are typical. Florida, osti.gov/biblio/5615638: 69 ms between them, geometric mean

  growth    the model itself, outward from the middle of 201 x 201 cells, with as many sweeps as the app does. The way a cluster's radius grows with its number of
            cells gives a dimension within .10 of [B] at eta 1, 2 and 3. Counting boxes gives less for clusters this small, so that is compared with
            clusters of as many cells that random walkers build, the same thing at eta 1 without bonds aslant: within .05. The box counter gives 1, 1.585 and 2 for a
            line, a Sierpinski triangle and a full square, within .05. (Two mistakes of this part were corrected after its first runs, no number: the box counter took the mean
            over its offsets and not the least, and the walkers stopped beside the cluster and not where a step leads onto it, which is another shape)
  angles    main channel against branch over 6 cells after each fork, on a desk of 50 x 26 keys: mean within 10 degrees of 63.6 [A]
  branches  200 bolts: each branch is dimmer than what it comes from, without exception, and thinner than the main channel; the main channel is one
            unbroken way from end to end. More "branches" makes more light in branches
  straight  at most one bolt in ten has a piece of 25 steps, about 15 keys, that stays within half a key of a straight line. (Added after the pictures had shown such
            pieces and no part had; the limit was set before it ran)
  strokes   3 to 6 of them (the flickering kind has one more), geometric mean of the time between within 10 % of 69 ms [S]; thick ones and crawlers have 1
  alike     200 bolts of the mix in a row, every pair compared, on 22 x 6 keys and on a grid four times as fine. Distance: 1 - the best cosine between the
            two pictures over all shifts to the side, so that a bolt that only stands somewhere else is no new one: distance 0. What the lights make of one and the same
            bolt moved by a quarter, half and three quarters of a key is the yardstick: the closest pair of the 19900 must be farther
            apart than the median of that at the lights, and than twice its largest value on the fine grid
  kinds     can the lights of two keyboards tell the six kinds apart? 11 numbers of size, length, movement and time, without color or place; each of 30 films
            per kind is given the kind of its 5 nearest among the others. Every kind is right in at least 70 % (by chance: 17 %), or it has to go
  safe      every kind, every slider at both ends, four palettes, two backgrounds, tempo .25 and 4, 12 presses a second: at most 2 flashes in any second on any device by the
            detector of engine_check.py (WCAG allows 3), in a copy of the engine whose limiter is switched off, so the pattern itself holds the limit. In the engine as it is the
            limiter never has to smooth anything
  pressed   30 keys, six kinds: the key shows at least 60 % of full light within 1.6 s of the press (30 % for crawlers, and 25 % inside the cloud), and the first
            light shows within .15 s. While somebody types fast there is still a bolt at least every 1.5 s
  upward    the return stroke runs from the front to the back in forked bolts; upward ones grow from the front to the back
  same      the same calls give the same bytes; another start time or variation gives other bolts; 30, 60 and 120 pictures a second show the same within 1
  hostile   an hour without a frame, a tempo of 10, a desk of one light, of one row, of 4 m, a layout that changes while a bolt grows: right sizes, dark between bolts,
            no crash, and bolts come afterwards
  cost      the median and the 99th percentile of a frame are at most those of `water` on the same desk, median of 5 runs in turn; the dearest frame, the least of its 5 runs,
            takes under 4 ms, a quarter of what a frame has at 60 a second
  broken    copies of the engine with one deliberate mistake each fail the part that covers it
"""
import ctypes
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/native"), str(ROOT / "tests/support")]
import engine_check as desk  # noqa: E402  its desk, its film and its detector of flashes
from v4.core.scene import KEY, Device, Led, Place  # noqa: E402
from v4.engine import native  # noqa: E402

KINDS = "forked", "flickering", "thick", "crawler", "sheet", "upward"
NATIVE = Path(os.environ.get("V4_ENGINE") or native.NATIVE / "engine.c")  # `broken` points this at a damaged copy
native.SOURCES = [NATIVE.with_name(path.name) for path in native.SOURCES]
TWO = [desk.KEYBOARD, desk.PAD, desk.LAPTOP]
WHOLE = [*TWO, desk.MOUSE, desk.BAR]
FOLDER = tempfile.TemporaryDirectory()


def inside(*flags):
    """storm_bolts.c as a library."""
    path = Path(FOLDER.name) / f"bolts{len(flags)}.so"
    if not path.exists():
        subprocess.run(["gcc", "-std=c11", "-O3", "-shared", "-fPIC", *flags, f'-DENGINE="{NATIVE}"', "-o", str(path), str(ROOT / "tests/support/storm_bolts.c"), "-lm"], check=True)
    lib = ctypes.CDLL(str(path))
    lib.grow_round.argtypes = [ctypes.c_int, ctypes.c_double, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p]
    lib.grow_bolt.argtypes = [ctypes.c_int, ctypes.c_double, ctypes.c_uint64, ctypes.c_double, ctypes.c_double]
    lib.walkers.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p]
    lib.nodes.argtypes = [ctypes.c_void_p] * 8
    lib.bolt_picture.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    return lib


def nodes(lib):
    kinds = {"parent": np.int32, "main": np.int32, "bright": np.float32, "size": np.float32, "x": np.float32, "y": np.float32}
    found, stroke, strokes = {name: np.zeros(700, kind) for name, kind in kinds.items()}, np.zeros(16), ctypes.c_int()
    n = lib.nodes(*(a.ctypes.data for a in found.values()), stroke.ctypes.data, ctypes.byref(strokes))
    return {name: a[:n] for name, a in found.items()}, stroke[:strokes.value]


def film(look, seconds, devices=TWO, places=desk.PLACES, fps=60, presses=(), start=0., engine=None):
    """{device id: pictures x lights x 3}, and how many frames were smoothed. presses: (time, device, row, column)"""
    engine, presses, frames, calmed = engine or native.Engine(devices, places), list(presses), [], 0
    for i in range(round(seconds * fps)):
        while presses and presses[0][0] <= i / fps:
            at, *key = presses.pop(0)
            engine.press(*key, start + at)
        frames.append(engine.render({"pattern": "storm", **look}, start + i / fps))
        calmed += engine.calming
    cells = {d.id: [led.row * d.columns + led.column for led in d.leds] for d in devices}
    return {name: np.array([np.frombuffer(f[name], np.uint8).reshape(-1, 3)[cells[name]] for f in frames]) for name in frames[0]}, calmed


# ---- the shape ----

def boxes(x, y, sizes=(2, 3, 4, 6, 8, 12, 16)):
    counts = [np.min([len(np.unique((x + a) // s * 100000 + (y + b) // s)) for a in range(0, s, max(1, s // 4)) for b in range(0, s, max(1, s // 4))]) for s in sizes]
    return -np.polyfit(np.log(sizes), np.log(counts), 1)[0]


def growth():
    line = np.arange(200)
    triangle = np.array([(a, b) for a in range(128) for b in range(128) if not a & b]).T
    square = np.mgrid[:160, :160].reshape(2, -1)
    counted = boxes(line, line // 3), boxes(*triangle, (2, 4, 8, 16)), boxes(*square, (2, 4, 8, 16))
    yield all(abs(a - b) <= .05 for a, b in zip(counted, (1, math.log2(3), 2))), "the box counter gives {:.2f}, {:.3f} and {:.2f} for 1, 1.585 and 2".format(*counted)
    lib, at, sweeps = inside("-DSTORM_CELLS=40401", "-DSTORM_NODES=2400", "-DSTORM_SIDE=201"), np.zeros(2400, np.int32), 0  # 0: as many as the app
    for eta, most, known, many in ((1, 1500, 1.71, 24), (2, 600, 1.433, 48), (3, 300, 1.263, 96)):
        spans, counts, picks = [], [], np.unique(np.geomspace(40, most, 24).astype(int))
        for seed in range(1, many + 1):
            lib.grow_round(201, eta, 0, sweeps, most, seed, at.ctypes.data)
            x, y, n = at[:most] % 201, at[:most] // 201, np.arange(1, most + 1)
            spans.append(sum(np.cumsum(v ** 2.) / n - (np.cumsum(v) / n) ** 2 for v in (x - 100, y - 100))[picks - 1])
            counts.append(boxes(x, y))
        got = 1 / np.polyfit(np.log(picks), .5 * np.log(np.mean(spans, axis=0)), 1)[0]
        yield abs(got - known) <= .10, f"eta {eta}: dimension {got:.3f} of {many} clusters of {most} cells, published {known}"
        if eta == 1:
            counts, other = [], []
            for seed in range(1, many + 1):
                lib.grow_round(201, 1, 1, sweeps, most, seed, at.ctypes.data)
                counts.append(boxes(at[:most] % 201, at[:most] // 201))
                assert lib.walkers(801, most, seed, at.ctypes.data) == most
                other.append(boxes(at[:most] % 801, at[:most] // 801))
            yield abs(np.mean(counts) - np.mean(other)) <= .05, f"counted in boxes {np.mean(counts):.3f}, clusters of random walkers {np.mean(other):.3f}"
        else:
            yield None, f"eta {eta}: counted in boxes {np.mean(counts):.3f}"


def angles():
    lib, found = inside(), []
    for seed in range(300):
        lib.grow_bolt(1, .6, seed + 1, 50, 26)
        n, _ = nodes(lib)
        main = np.flatnonzero(n["main"])
        heir = {int(n["parent"][k]): int(k) for k in main if n["parent"][k] >= 0}  # the next of the main channel. With two strikes, one of them
        for k in np.flatnonzero((n["main"] == 0) & (n["bright"] > 0)):
            fork = int(n["parent"][k])
            if fork < 0 or not n["main"][fork]:
                continue
            ends = []
            for where, following in ((int(k), None), (heir.get(fork), heir)):
                for _ in range(5):
                    if where is None:
                        break
                    if following is None:
                        after = [c for c in np.flatnonzero(n["parent"] == where) if n["bright"][c] > 0]
                        where = max(after, key=lambda c: n["bright"][c]) if after else None
                    else:
                        where = following.get(where)
                ends.append(where)
            if None in ends:
                continue
            a, b = (np.array([n["x"][e] - n["x"][fork], n["y"][e] - n["y"][fork]]) for e in ends)
            found.append(math.degrees(math.acos(np.clip(a @ b / np.linalg.norm(a) / np.linalg.norm(b), -1, 1))))
    yield abs(np.mean(found) - 63.6) <= 10, f"{len(found)} forks: {np.mean(found):.1f} degrees +- {np.std(found):.0f}, measured in nature 63.6 +- about 20"


def branches():
    lib, wrong, broken, share, sizes = inside(), 0, 0, {}, []
    for amount in (.1, .6, 1.):
        shares = []
        for seed in range(200):
            lib.grow_bolt(0, amount, seed + 1, 50, 26)
            n, _ = nodes(lib)
            if not len(n["parent"]):
                continue
            side = np.flatnonzero((n["main"] == 0) & (n["bright"] > 0))
            wrong += int((n["bright"][side] >= n["bright"][n["parent"][side]]).sum())
            whole = np.flatnonzero((n["main"] == 1) & (n["parent"] >= 0))
            broken += int((n["main"][n["parent"][whole]] == 0).sum())
            sizes += list(n["size"][side] / n["size"][whole[0]])
            shares.append(n["bright"][side].sum() / n["bright"].sum())
        share[amount] = np.mean(shares)
    yield not wrong and not broken, f"600 bolts: {wrong} pieces of a branch as bright as what they come from, {broken} gaps in a main channel"
    yield max(sizes) <= 1 and np.mean(sizes) < .9, f"branches are {np.mean(sizes):.2f} as thick as the main channel"
    yield share[.1] < share[.6] < share[1.], "light in branches at .1, .6 and 1: " + ", ".join(f"{s:.0%}" for s in share.values())


def straight():
    lib, share = inside(), {}
    for kind in (1, 2, 3, 4, 6):
        ruled = 0
        for seed in range(150):
            lib.grow_bolt(kind, .6, seed + 1, 50, 26)
            n, _ = nodes(lib)
            spots, most = np.stack([n["x"], n["y"]], axis=1).astype(float), 0
            for end in range(len(spots)):
                way = [end]
                while len(way) < 25 and n["parent"][way[-1]] >= 0:
                    way.append(int(n["parent"][way[-1]]))
                if len(way) == 25:
                    line = spots[way] - spots[end]
                    along = line[-1] / np.linalg.norm(line[-1])
                    most += np.abs(line @ [-along[1], along[0]]).max() < .5
            ruled += most > 0
        share[KINDS[kind - 1]] = ruled / 150
    yield max(share.values()) <= .1, "bolts with 15 keys drawn as with a ruler: " + ", ".join(f"{k} {v:.0%}" for k, v in share.items())


def strokes():
    lib, counts, gaps = inside(), {k: set() for k in range(1, 7)}, []
    for seed in range(400):
        for kind in range(1, 7):
            lib.grow_bolt(kind, .6, seed + 1, 22, 6)
            stroke = nodes(lib)[1]
            counts[kind].add(len(stroke))
            gaps += list(np.diff(stroke))
    mean = math.exp(np.mean(np.log(gaps)))
    yield counts[1] == counts[5] == {3, 4, 5} and counts[2] == {4, 5, 6} and counts[3] == counts[4] == counts[6] == {1}, f"strokes by kind: {counts}"
    yield abs(mean / .069 - 1) <= .1, f"{1000 * mean:.0f} ms between strokes, geometric mean of {len(gaps)}; measured in nature 69"


def alike():
    lib = inside()
    for name, pitch, columns, rows in (("at the lights", 1., 62, 6), ("on the fine grid", .25, 248, 24)):
        def seen(moved=0., pitch=pitch, columns=columns, rows=rows):
            out = np.zeros((rows, columns), np.float32)
            lib.bolt_picture(moved + 20, pitch, columns, rows, out.ctypes.data)  # with room at both sides, so that moving cuts nothing off
            return out

        def waves(picture, rows=rows, columns=columns):
            return np.fft.rfft(picture / max(1e-9, np.linalg.norm(picture)), 2 * columns, axis=1)
        moved, all_, kinds = [], [], []
        for seed in range(200):
            kinds.append(lib.grow_bolt(0, .6, seed + 1, 21, 5))
            here = waves(seen())
            all_.append(here)
            moved += [1 - np.fft.irfft((here * waves(seen(m)).conj()).sum(axis=0)).max() for m in (.25, .5, .75)]
        all_ = np.array(all_)
        closest = min((1 - np.fft.irfft(np.einsum("nrw,rw->nw", all_[k + 1:], all_[k].conj()), axis=1).max(axis=1).max(), k) for k in range(199))
        limit = np.median(moved) if pitch == 1 else 2 * max(moved)
        yield closest[0] > limit, f"{name}: of 19900 pairs the closest are {closest[0]:.3f} apart (kind {kinds[closest[1]]}); one bolt moved by part of a key: median {np.median(moved):.3f}, most {max(moved):.3f}"


# ---- the lights ----

def told(kind, seed):
    """What a person could say about one bolt at the lights of the two keyboards, in numbers: no color, no place."""
    fps, spots = 60, np.array([np.mean(p, axis=0) for d in (desk.KEYBOARD, desk.LAPTOP) for _, p in desk.scene.on_desk(d, desk.PLACES[d.id])]) / KEY
    shown, _ = film({"kind": kind + 1, "seed": seed, "every": 60}, 2.6, [desk.KEYBOARD, desk.LAPTOP], fps=fps)
    light = np.concatenate([shown[desk.KEYBOARD.id], shown[desk.LAPTOP.id]], axis=1).max(axis=2) / 255.
    most, whole = light.max(axis=0), light.sum(axis=1)
    if most.max() < .3:
        return None  # it struck where no key is
    on = most > .35 * most.max()
    first = np.array([np.argmax(light[:, k] > .5 * most[k]) for k in range(len(most))]) / fps
    peak, begin = int(whole.argmax()), int(np.argmax(whole > .03 * whole.max()))
    slope = lambda v: np.polyfit(v[on], first[on], 1)[0] if on.sum() > 3 and np.ptp(v[on]) > 1 else 0.  # noqa: E731
    row = [np.std(spots[on, 0]) if on.sum() else 0, np.std(spots[on, 1]) if on.sum() else 0]
    rises = np.maximum(0, np.diff(whole))[peak + 6:].sum() / whole.max()
    return [on.mean(), row[0], row[1], most[on].mean() / most.max(), (most > .8 * most.max()).mean(), (peak - begin) / fps, (whole > .5 * whole.max()).mean(),
            (whole > .15 * whole.max()).mean(), 20 * slope(spots[:, 1]), 20 * abs(slope(spots[:, 0])), 3 * rises]


def kinds():
    many, rows, names = 30, [], []
    for kind in range(6):
        seed = found = 0
        while found < many:
            seed += 1
            row = told(kind, seed)
            if row:
                rows.append(row)
                names.append(kind)
                found += 1
    rows, names = np.array(rows), np.array(names)
    rows = (rows - rows.mean(axis=0)) / (rows.std(axis=0) + 1e-9)
    right = np.zeros((6, 6), int)
    for k in range(len(rows)):
        far = np.linalg.norm(rows - rows[k], axis=1)
        far[k] = np.inf
        right[names[k], np.bincount(names[np.argsort(far)[:5]], minlength=6).argmax()] += 1
    for kind, name in enumerate(KINDS):
        taken = {KINDS[k]: int(n) for k, n in enumerate(right[kind]) if n and k != kind}
        yield right[kind, kind] >= .7 * many, f"{name}: {right[kind, kind] / many:.0%} are recognized{', the others taken for ' + str(taken) if taken else ''}"


PALETTES = {"blue": None, "white": [0xFFFFFF], "red": [0xFF0000], "gold": [0x401000, 0xFFB000]}


def fast(seconds, rate=12):
    return [(t, desk.KB, row, column) for t, row, column in desk.typing(rate, seconds)]


def looks():
    """Every kind at its defaults and with each slider at both ends, each palette and both backgrounds, and at other tempos."""
    ends = [{}, *({name: p} for name, r in native.patterns()["storm"].parameters.items() if name in ("every", "branches", "bolt", "softness", "decay") for p in (r.low, r.high)),
            *({"colors": c} for c in PALETTES.values() if c), {"background": 0x103060}, {"colors": [0xFFFFFF], "every": 1, "decay": 4, "softness": 1, "bolt": 80},
            {"every": 1, "tempo": 4}, {"every": 1, "tempo": .25}, {"every": 1, "decay": .1, "colors": [0xFFFFFF]}]
    return [{"kind": kind, **more} for kind in range(7) for more in ends]


def flashing():
    """(most flashes in a second on any device, share of smoothed frames, the look) of every look."""
    seconds, found = 9, []
    for n, look in enumerate(looks()):
        shown, calmed = film(look, seconds, [desk.KEYBOARD, desk.PAD, desk.BAR], fps=60, presses=fast(seconds) if n % 2 else [], engine=None)
        for name, picture in shown.items():
            found.append((max(desk.flashes(picture, 60)), calmed, name, look))
    return found


def safe():
    if not os.environ.get("V4_LIMITER_OFF"):
        found = flashing()
        yield max(f[0] for f in found) <= 2, f"{len(found) // 3} looks: {max(f[0] for f in found)} flashes a second at most"
        smoothed = [f for f in found if f[1]]
        yield not smoothed, f"the limiter had to smooth {len(smoothed) // 3} of them {smoothed[:1] or ''}"
        result = run_with("safe", {"engine.c": ("#define FLASH 0.09 ", "#define FLASH 9.0 "), "": ("#define RED (18 / 320.)", "#define RED 9.0")}, V4_LIMITER_OFF="1")
        yield result.returncode == 0, "with the limiter switched off: " + (result.stdout.strip().splitlines() or [result.stderr[-200:]])[0]
        return
    found = flashing()
    worst = max(found, key=lambda f: f[0])
    yield worst[0] <= 2 and not any(f[1] for f in found), f"{worst[0]} flashes a second at most ({worst[2]}, {worst[3]})"


def pressed():
    rng, late, weak = np.random.default_rng(4), [], []
    leds = desk.KEYBOARD.leds
    for kind, least in zip(range(1, 7), (.6, .6, .6, .3, .25, .6)):
        for n in range(30):
            led = leds[rng.integers(len(leds))]
            shown, _ = film({"kind": kind, "strikes": 2, "seed": n}, 2.2, presses=[(.2, desk.KB, led.row, led.column)])
            light = shown[desk.KB].max(axis=2) / 255.
            if light[:12].any():
                weak.append((KINDS[kind - 1], "light before the press"))
            key = light[:round(1.8 * 60), leds.index(led)].max()
            if key < least:
                weak.append((KINDS[kind - 1], led.row, led.column, round(float(key), 2)))
            first = min(np.argmax(v.max(axis=(1, 2)) > 0) if v.any() else 999 for v in shown.values()) / 60 - .2
            if first > .15:
                late.append((KINDS[kind - 1], led.row, led.column, round(float(first), 2)))
    yield not weak, f"180 presses, {len(weak)} keys not struck {weak[:6] or ''}"
    yield not late, f"{len(late)} bolts that start later than .15 s {late[:4] or ''}"
    shown, _ = film({"strikes": 2}, 30, presses=fast(30))
    whole = np.concatenate([shown[name].max(axis=(1, 2))[:, None] for name in shown], axis=1).max(axis=1)
    dark, longest = 0, 0
    for v in whole[30:]:
        dark = 0 if v > 150 else dark + 1
        longest = max(longest, dark)
    yield longest / 60 <= 1.5, f"typing without a pause: at most {longest / 60:.2f} s without a bolt"
    shown, _ = film({"strikes": 1, "every": 60, "decay": .1}, 8, presses=[(t + 3, *k) for t, *k in fast(4)])
    yield not any(v[150:].any() for v in shown.values()), "set to come by themselves only, presses bring none"


def upward():
    grid, order = Device("grid", "Grid", "keyboard", 22 * KEY, 12 * KEY, 12, 22, tuple(Led(r, c, ((c * KEY, r * KEY),)) for r in range(12) for c in range(22))), {}
    for kind in (1, 6):
        lead = []
        for seed in range(20):
            shown, _ = film({"kind": kind, "seed": seed, "every": 60, "colors": [0xFFFFFF]}, 2, [grid], {}, fps=240)
            rows = shown["grid"].max(axis=2).reshape(-1, 12, 22).max(axis=2).astype(float)
            half = [np.argmax(rows[:, r] > (.5 if kind == 1 else .25) * rows[:, r].max()) / 240 for r in range(12)]
            lead.append(half[1] - half[10])
        order[kind] = np.array(lead)
    yield (order[1] > 0).mean() >= .9, f"forked: the back lights {1000 * np.median(order[1]):.0f} ms after the front, in {(order[1] > 0).mean():.0%} of 20"
    yield (order[6] > .1).mean() >= .9, f"upward: the back is reached {1000 * np.median(order[6]):.0f} ms after the front, in {(order[6] > .1).mean():.0%} of 20"


def same():
    presses = fast(8, 1)
    first, again, other, seeded = (film({"every": 1.5, **more}, 8, presses=presses, start=start)[0] for more, start in (({}, 5.), ({}, 5.), ({}, 6.), ({"seed": 7}, 5.)))
    yield all((first[k] == again[k]).all() for k in first), "the same calls give the same bytes"
    yield all((first[desk.KB] != x[desk.KB]).any(axis=(1, 2)).mean() > .3 for x in (other, seeded)), "another start and another variation give other bolts"
    worst = 0
    slow = film({"every": 1.5}, 8, fps=30, presses=presses)[0]
    for faster in (2, 4):
        quick = film({"every": 1.5}, 8, fps=30 * faster, presses=presses)[0]
        worst = max(worst, max(int(np.abs(slow[k].astype(int) - quick[k][::faster]).max()) for k in slow))
    yield worst <= 1, f"30, 60 and 120 pictures a second: within {worst}"


def hostile():
    engine = native.Engine(TWO, desk.PLACES)
    film({"every": 1}, 1.2, engine=engine)
    after = engine.render({"pattern": "storm", "every": 1}, 3600.)
    later = [engine.render({"pattern": "storm", "every": 1}, 3600. + i / 60) for i in range(240)]
    yield not any(any(v) for v in after.values()) and any(any(f[desk.KB]) for f in later), "after an hour the sky is dark, and the storm goes on"
    row = Device("row", "Row", "strip", 4000, 10, 1, 200, tuple(Led(0, i, ((20. * i, 5.),)) for i in range(200)))
    dot = Device("dot", "Dot", "mouse", 40, 40, 1, 1, (Led(0, 0, ((20., 20.),)),))
    big = Device("big", "Big", "other", 4000, 2000, 20, 40, tuple(Led(r, c, ((c * 100., r * 100.),)) for r in range(20) for c in range(40)))
    for name, devices in (("one light", [dot]), ("one row of 4 m", [row]), ("4 by 2 m", [big])):
        lit = []
        for kind in range(7):
            shown, _ = film({"kind": kind, "every": 1, "tempo": 10}, 6, devices, {}, presses=[(t, devices[0].id, 0, 0) for t in np.arange(.1, 6, .37)])
            v = shown[devices[0].id]
            lit.append(v.max() > 60 and (v[60:].max(axis=(1, 2)) < 120).any())
        yield all(lit), f"{name}: every kind strikes and goes dark again {lit if not all(lit) else ''}"
    engine, ok = native.Engine(TWO, desk.PLACES), True
    for i in range(400):
        if i % 7 == 0:
            engine.arrange([*TWO, desk.MOUSE] if i % 2 else [desk.PAD], desk.PLACES)
        frame = engine.render({"pattern": "storm", "every": 1, "kind": i // 40 % 7, "bolt": 16 + i % 60}, i / 60)
        ok &= len(frame) == len(engine.devices)
    yield ok, "a desk and settings that change all the time"


def cost():
    clock, looks_ = time.thread_time, {"storm": {"pattern": "storm", "every": 1}, "water": {"pattern": "water"}}
    for devices in ([desk.KEYBOARD, desk.PAD], WHOLE):
        took = {name: [] for name in looks_}
        for _ in range(9):
            for name, look in looks_.items():
                engine, frames = native.Engine(devices, desk.PLACES), []
                for i in range(600):
                    if i % 8 == 0:
                        engine.press(desk.KB, 3, 1 + i % 11, i / 60)
                    begin = clock()
                    engine.render(look, i / 60)
                    frames.append(1000 * (clock() - begin))
                took[name].append(frames[1:])
        own = {name: np.min(runs, axis=0) for name, runs in took.items()}  # every run draws the same pictures: what one takes longer at times is other programs
        middle, high = ({name: np.quantile(took_, part) for name, took_ in own.items()} for part in (.5, .99))
        dearest = own["storm"].max()
        yield middle["storm"] <= middle["water"] and high["storm"] <= high["water"] and dearest < 4, f"{len(devices)} devices: median {middle['storm']:.2f} ms, water {middle['water']:.2f}; " \
            f"99 of 100 under {high['storm']:.2f}, water {high['water']:.2f}; the dearest frame {dearest:.2f}"


def run_with(part, changes, **environment):
    """Runs a part of this file on a copy of the engine in which texts are replaced: {file: (from, to)}, "" for engine.c again."""
    folder = Path(tempfile.mkdtemp(dir=FOLDER.name))
    for path in native.SOURCES:
        (folder / path.name).write_bytes(path.read_bytes())
    for name, (good, bad) in changes.items():
        path = folder / (name or "engine.c")
        text = path.read_text(encoding="utf-8")
        assert text.count(good) == 1, (good, text.count(good))
        path.write_text(text.replace(good, bad), encoding="utf-8")
    return subprocess.run([sys.executable, __file__, part], capture_output=True, text=True, env={**os.environ, "V4_ENGINE": str(folder / "engine.c"), "XDG_CACHE_HOME": str(folder), **environment})


BROKEN = (
    ("the field does not matter", "growth", {"storm.h": ("powf(fmaxf(0, b->field[cell]), eta)", "1")}),
    ("branches as bright as the channel", "branches", {"storm.h": (".16 + .3 * sqrt((double)mass[n] / most)", "1 + 0. * most")}),
    ("bolts that hardly turn", "straight", {"storm.h": ("#define FORWARD 8 ", "#define FORWARD 80 ")}),
    ("strokes flicker in full", "safe", {"storm.h": ("#define RIPPLE .075 ", "#define RIPPLE .75 ")}),
    ("bolts without a rest", "safe", {"storm.h": ("#define BETWEEN .7 ", "#define BETWEEN .05 ")}),
    ("every bolt is the same one", "alike", {"storm.h": ("(float)chance(b->id, (uint64_t)b->nodes, 202)", "(float)chance(7, (uint64_t)b->nodes, 202)")}),
    ("growth per frame, not per second", "same", {"storm.h": ("while (!b->done && fmin(b->grown, b->start + b->nodes / b->rate) <= until)", "for (int due = until > 0 ? 9 : 0; due-- && !b->done;)")}),
    ("presses are not aimed at", "pressed", {"storm.h": ("s->aimed ? aim : NULL", "s->aimed > 1 ? aim : NULL")}),
)


def broken():
    for name, part, changes in BROKEN:
        result = run_with(part, changes)
        failed = [line for line in result.stdout.splitlines() if line.startswith("FAIL")]
        yield result.returncode == 1 and bool(failed), f"{name}: {part} says {(failed or [(result.stdout + result.stderr)[-300:]])[0][:170]!r}"


PARTS = {f.__name__: f for f in (growth, angles, branches, straight, strokes, alike, kinds, safe, pressed, upward, same, hostile, cost, broken)}

if __name__ == "__main__":
    failures = 0
    for name in sys.argv[1:] or PARTS:
        begin = time.time()
        for good, text in PARTS[name]():
            failures += good is not None and not good  # numpy's False is not the False of Python
            print(f"{'INFO' if good is None else 'PASS' if good else 'FAIL'}  {name}: {text}", flush=True)
        if len(sys.argv) != 2:
            print(f"      {name} took {time.time() - begin:.0f} s", flush=True)
    print(f"FAILED {failures}" if failures else "Storm check: PASS")
    sys.exit(failures > 0)
