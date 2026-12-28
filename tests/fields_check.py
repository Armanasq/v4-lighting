#!/usr/bin/env python3
"""The simulated effects of the engine against answers that are not its own: Swell, Chemical Waves and Marbles. No device is opened.

    python3 tests/fields_check.py [part ...]

Written before the first run. tests/native/engine_check.py holds the same for the water that Swell is made of.
  swell     straight waves that enter shallow water with half the speed at 30 degrees go on at asin(sin(30) / 2) = 14.5 degrees to the normal (Snell),
            within 1.5, and are half as long, within 6 % (seven cells for a wave make it 3 % shorter, from the scheme). Straight on, they are
            2 c1 / (c1 + c2) as high in there (Lamb, Hydrodynamics, 176), within 3 %. (The first run measured at one line of places only and got 1.255
            instead of 1.333: what bends in at the two ends of the swell makes a wave of 10 % along it, also without any device)
            behind two openings the darkest and brightest places lie where the ways from both differ by 1/2 and 3/2, and by 0 and 1 waves (Young),
            within .08 of a wave. Without a wall the swell has the height that it is asked for, within 4 %
  medium    a front with nothing tired behind it, on a fine grid, runs at (1 - 2 b / a) / sqrt(2 eps) = 3.756 (Nagumo's equation), within 2 %
            in the effect, rings grow with the speed that was set, within 5 %, as fast on the diagonal as sideways within 3 %, and are as thick as set, within 8 %
            two rings that meet put each other out: a place behind one of the keys sees one wave, where water shows two
            left to itself it never stops: over five minutes, in every second something glows. With Amount 0 and no press it stays dark
  marbles   a marble of mass 1 hits a resting one of mass 4 without loss: -60 % and 40 % of its speed. Of two equal ones that meet aslant, one at rest,
            the ways afterwards are at a right angle. Momentum stays, to 1e-9. With loss the energy falls by (1 - e^2) / 2 mu w^2
            left alone, the energy of all together never rises by more than 1 % of what a press gave, on springs and with weight
            none gets through the outline of a device, thrown as hard as the slider allows, for a minute
  steady    the same picture at the same moment, with presses, at 30, 60 and 144 pictures a second, within 1 of 255. After a gap of an hour, and at
            random settings with the ends of every slider among them, every number is finite and within its bounds
  cost      on the made-up desk of the engine check, 60 pictures a second: no effect costs more than Water does. A picture after an hour's gap under 60 ms
"""
import ctypes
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
sys.path[:0] = [str(ROOT), str(ROOT / "tests/native")]
from v4.core.scene import Device, Led, Place  # noqa: E402
from v4.engine import native  # noqa: E402

NEW = "swell", "chemical", "marbles"
INSIDE = r"""
#include "%s"
#define OUT __attribute__((visibility("default")))
OUT int in_step(int nx, int ny, const float *u, float *v, float *next, float h, float dt) { return medium_step(nx, ny, u, v, next, h, dt); }
OUT double in_height(struct v4e *e, double x, double y) { return sample(&e->water, e->water.height, x, y); }
OUT double in_medium(struct v4e *e, double x, double y) { return sample(&e->water, e->water.flip ? e->water.push : e->water.height, x, y); }
OUT double in_clock(struct v4e *e) { return e->water.clock; }
OUT int in_alight(struct v4e *e) { int n = 0; const float *u = e->water.flip ? e->water.push : e->water.height; for (int i = 0; i < e->water.nx * e->water.ny; i++) n += u[i] > .5f; return n; }
OUT int in_marbles(struct v4e *e, double *to) { for (int i = 0; i < e->marbles.count; i++) { const struct marble *b = &e->marbles.ball[i];
    memcpy(to + 8 * i, (double[8]){b->x, b->y, b->right, b->down, b->r, b->home_x, b->home_y, (double)(b->id >> 12)}, 64); } return e->marbles.count; }
OUT void in_collide(double *a, double *b, double bounce) { struct marble p = {a[0], a[1], a[2], a[3], a[4], 0, 0, 0}, q = {b[0], b[1], b[2], b[3], b[4], 0, 0, 0};
    collide(&p, &q, bounce); memcpy(a, &p, 32); memcpy(b, &q, 32); }
OUT double in_worst(struct v4e *e) { double most = 0; const float *f[] = {e->water.height, e->water.rate, e->water.push};
    for (int n = 0; n < 3; n++) for (int i = 0; i < e->water.nx * e->water.ny; i++) if (!isfinite(f[n][i])) return INFINITY; else if (n == 0) most = fmax(most, fabs(f[n][i]));
    return most; }
"""


def desk(width=1000, depth=1000, **more):
    """An engine with two lights in the middle, on a desk as large as this, and `more` of arrange()."""
    lights = Device("two", "Two", "other", 20, 10, 1, 2, (Led(0, 0, ((5, 5),)), Led(0, 1, ((15, 5),))))
    return native.Engine([lights, *more.pop("devices", ())], more.pop("places", {}), (-width / 2, -depth / 2, width / 2, depth / 2), **more)


def waves(engine, look, spots, settle):
    """The height of the swell at `spots` as complex numbers: how high, and how late in its round."""
    rate, begin = 120, settle
    turns = look["speed"] / look["thickness"]
    for i in range(int(settle * 20)):
        engine.render(look, i / 20)
    count = round(4 / turns * rate)  # four rounds
    found = np.zeros(len(spots), complex)
    for i in range(count):
        engine.render(look, begin + i / rate)
        found += np.exp(-2j * math.pi * turns * LIB.in_clock(engine._engine)) * np.array([LIB.in_height(engine._engine, *spot) for spot in spots])
    return 2 * found / count


def swell():
    look = {"pattern": "swell", "gaps": 0, "speed": 400., "thickness": 200., "decay": 20., "damping": 0., "swell": 1.}
    angle = math.radians(30)
    deep = Device("deep", "Deep", "other", 6000, 6000, 1, 2, (Led(0, 0, ((3000, 3000),)), Led(0, 1, ((3010, 3000),))))

    def shallow(turn):  # its left side goes through the middle of the desk and is turned by this angle
        return {"devices": [deep], "places": {"deep": Place(3000 * math.cos(turn), 3000 * math.sin(turn), math.degrees(turn))}}
    spots = [(150 + 10 * a, 10 * b) for a in range(3) for b in range(3)]
    seen = waves(desk(**shallow(angle)), {**look, "slow": 1.}, spots, 10).reshape(3, 3)
    along = [-np.angle((seen[1:] * seen[:-1].conj()).sum()) / 10, -np.angle((seen[:, 1:] * seen[:, :-1].conj()).sum()) / 10]
    bent, length = math.degrees(angle - math.atan2(along[1], along[0])), 2 * math.pi / math.hypot(*along)
    due = math.degrees(math.asin(math.sin(angle) / 2))
    yield abs(bent - due) < 1.5 and abs(length / 100 - 1) < .06, f"bends to {bent:.1f} degrees from the normal (Snell {due:.1f}), {length:.1f} mm long (100)"

    # The mean over a line along the border leaves out what bends in at the ends of the swell
    spots = [(x, y) for x in range(60, 260, 20) for y in range(-700, 701, 50)]
    for slow in (.5, 1.):
        rest = 1 - slow / 2
        inside, free = (np.abs(waves(desk(500, 2600, **more), {**look, "slow": s}, spots, 10).reshape(10, -1).mean(axis=1)).mean() for more, s in ((shallow(0), slow), ({}, 0.)))
        ratio = inside / free * math.exp(150 / 400 / 20 * (1 / rest - 1))  # the same way takes longer in there, so it fades more: exp(-way / speed / decay)
        due = 2 / (1 + rest)
        yield abs(ratio / due - 1) < .03, f"{ratio:.3f} as high in water of {rest:g} of the speed (Lamb {due:.3f})"
    height = free * math.exp((150 + 250 + 150) / 400 / 20)
    yield abs(height / 1.1 - 1) < .04, f"{height:.3f} high at the edge without a wall (1.1)"

    apart, wave, far = 300, 100, 500
    line = np.arange(-330, 331, 6.)
    seen = np.abs(waves(desk(), {**look, "gaps": 2, "scale": 1. * apart, "speed": 300., "thickness": 1. * wave}, [(far - 500, y) for y in line], 9))
    ways = np.array([(math.hypot(far + 12, y + apart / 2) - math.hypot(far + 12, y - apart / 2)) / wave for y in line])
    places = {}
    for name, kind, due in (("dark", -1, (-1.5, -.5, .5, 1.5)), ("bright", 1, (-1, 0, 1))):
        places[name] = [(d, float(ways[i])) for d in due for i in [min((i for i in range(1, len(line) - 1) if abs(ways[i] - d) < .4), key=lambda i: -kind * seen[i])]]
    off = max(abs(d - w) for found in places.values() for d, w in found)
    bright, dark = seen[np.abs(ways) < .1].mean(), seen[np.abs(np.abs(ways) - .5) < .06].mean()
    yield off < .08 and dark < .4 * bright, f"two openings: dark and bright where the ways differ by whole and half waves, within {off:.3f} of one; {dark / bright:.2f} as high in the dark"


def medium():
    h, dt, n = .1, .001, 260
    u = np.zeros((5, n), np.float32)
    u[:, :40] = 1
    v, following, at, t, passed = np.zeros_like(u), np.zeros_like(u), [100, 200], 0., {}
    pointer = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_float))  # noqa: E731
    while len(passed) < 2 and t < 30:
        LIB.in_step(n, 5, pointer(u), pointer(v), pointer(following), h, dt)
        v[:] = 0  # nothing gets tired
        t += dt
        passed.update({x: t - dt * (following[2, x] - .5) / (following[2, x] - u[2, x]) for x in at if u[2, x] < .5 <= following[2, x]})
        u, following = following, u
    speed, due = 100 * h / (passed[200] - passed[100]), (1 - 2 * .03 / .75) / math.sqrt(2 * .03)
    yield abs(speed / due - 1) < .02, f"a front runs at {speed:.3f} (Nagumo {due:.3f})"

    def ring(presses, spots, look, seconds, fps=200):
        engine, waiting = desk(1200, 1200), sorted(presses, key=lambda p: p[2])
        found = []
        for i in range(int(seconds * fps)):
            while waiting and waiting[0][2] <= i / fps:
                x, y, now = waiting.pop(0)
                engine.touch(x, y, now)
            engine.render(look, i / fps)
            found.append([LIB.in_medium(engine._engine, *spot) for spot in spots])
        return np.array(found) > .5
    worst, wide, round_ = 0, 0, 0
    d = math.sqrt(.5)
    for speed, thick in ((60., 62.), (120., 62.), (500., 62.), (200., 40.), (200., 150.)):
        reach = [(r, 0) for r in (250, 500)] + [(r * d, r * d) for r in (250, 500)]
        on = ring([(0, 0, 0.)], reach, {"pattern": "chemical", "density": 0., "speed": speed, "thickness": thick}, 560 / speed + thick / speed + .5)
        rise, stay = np.argmax(on, axis=0) / 200, on.sum(axis=0) / 200
        got = [250 / (rise[1] - rise[0]), 250 / (rise[3] - rise[2])]
        worst, round_ = max(worst, *(abs(g / speed - 1) for g in got)), max(round_, abs(got[1] / got[0] - 1))
        wide = max(wide, abs(stay[1] * speed / thick - 1))
    yield worst < .05 and round_ < .03 and wide < .08, f"rings: speed within {100 * worst:.1f} %, diagonal within {100 * round_:.1f} %, thickness within {100 * wide:.1f} %"
    on = ring([(-200, 0, 0.), (200, 0, 0.)], [(-450, 0), (0, 0), (450, 0)], {"pattern": "chemical", "density": 0., "speed": 300.}, 5)
    alone = ring([(-200, 0, 0.)], [(-450, 0), (0, 0), (450, 0)], {"pattern": "chemical", "density": 0., "speed": 300.}, 5)
    times = lambda film: (np.diff(film.astype(int), axis=0) > 0).sum(axis=0).tolist()  # noqa: E731
    yield times(on) == [1, 1, 1] and times(alone) == [1, 1, 1], f"two rings that meet: waves seen {times(on)}, of one alone {times(alone)}"
    engine, lit = desk(1200, 900), []
    for i in range(300 * 10):
        engine.render({"pattern": "chemical"}, i / 10)
        lit.append(LIB.in_alight(engine._engine))
    dark = [i for i in range(2, 300) if not max(lit[10 * i:10 * i + 10])]
    still = desk(1200, 900)
    quiet = {tuple(still.render({"pattern": "chemical", "density": 0., "background": 0}, i / 10)["two"]) for i in range(50)} == {(0,) * 6}
    yield not dark and quiet, f"by itself over 5 minutes: seconds without a glow {dark}, on average {np.mean(lit):.0f} cells glow; dark with Amount 0: {quiet}"


def rolling(engine):
    raw = np.zeros((400, 8))
    return raw[:LIB.in_marbles(engine._engine, raw.ctypes.data_as(ctypes.POINTER(ctypes.c_double)))]


def marbles():
    def hit(a, b, bounce):
        a, b = np.array(a, float), np.array(b, float)
        LIB.in_collide(*(x.ctypes.data_as(ctypes.POINTER(ctypes.c_double)) for x in (a, b)), bounce)
        return a, b
    a, b = hit([0, 0, 100, 0, 10], [29, 0, 0, 0, 20], 1.)
    yield np.allclose([a[2], a[3], b[2], b[3]], [-60, 0, 40, 0]), f"mass 1 at 100 on mass 4: {a[2]:.6g} and {b[2]:.6g} (-60 and 40)"
    a, b = hit([0, 0, 100, 0, 10], [15, 12, 0, 0, 10], 1.)
    yield abs(a[2:4] @ b[2:4]) < 1e-9 and np.allclose(a[2:4] + b[2:4], [100, 0], atol=1e-9), f"two equal ones aslant: {a[2:4].round(2)} and {b[2:4].round(2)}, at a right angle"
    rng, off, lost = np.random.default_rng(3), 0, 0
    for _ in range(500):
        p, q = np.array([0, 0, *rng.normal(0, 200, 2), rng.uniform(8, 40)]), np.array([*rng.uniform(4, 12, 2), *rng.normal(0, 200, 2), rng.uniform(8, 40)])
        a, b = hit(p, q, .85)
        m, n = p[4] ** 2, q[4] ** 2
        way = (q[:2] - p[:2]) / math.hypot(*(q[:2] - p[:2]))
        meet, energy = max(0, (p[2:4] - q[2:4]) @ way), lambda x, y: (m * x[2:4] @ x[2:4] + n * y[2:4] @ y[2:4]) / 2
        off = max(off, np.abs(m * (a[2:4] - p[2:4]) + n * (b[2:4] - q[2:4])).max() / (m + n))
        lost = max(lost, abs(energy(p, q) - energy(a, b) - (1 - .85 ** 2) / 2 * m * n / (m + n) * meet ** 2) / energy(p, q))
    yield off < 1e-9 and lost < 1e-9, f"500 random collisions: momentum off by {off:.1e}, energy lost off by {lost:.1e}"

    for name, more in (("on springs", {}), ("with weight", {"weight": .5})):
        engine, look, energies = desk(700, 400), {"pattern": "marbles", "decay": 20., **more}, []
        for i in range(60 * 30):
            if i == (300 if more else 10):  # after the first fall
                engine.touch(0, 150 if more else 0, i / 60)
            engine.render(look, i / 60)
            x, y, right, down, r, home_x, home_y, _ = rolling(engine).T
            still = -1000 * more["weight"] * y if more else 7.5 * ((x - home_x) ** 2 + (y - home_y) ** 2)
            energies.append((r ** 2 * ((right ** 2 + down ** 2) / 2 + still)).sum())
        energies = np.array(energies)[(303 if more else 13):]
        given = energies.max() - energies.min()
        rise = (energies - np.minimum.accumulate(energies)).max() / given
        yield rise < .01 and given > 0, f"left alone, {name}: energy rises by {100 * rise:.2f} % of what there was"

    two = [Device(name, name, "keyboard", 460, 150, 1, 2, (Led(0, 0, ((200, 60),)), Led(0, 1, ((240, 60),)))) for name in "ab"]
    engine = native.Engine(two, {"a": Place(-100, 100, 12), "b": Place(50, -150, -7)}, (-500, -350, 500, 350))
    look, rng, first, wrong = {"pattern": "marbles", "edges": 2, "strength": 3., "scale": 24., "weight": .3, "decay": 20.}, random.Random(2), None, 0

    def inside():
        found = {}
        for x, y, *_, name in rolling(engine):
            found[name] = tuple(abs((x - px) * math.cos(t) + (y - py) * math.sin(t)) < 230 and abs((y - py) * math.cos(t) - (x - px) * math.sin(t)) < 75
                                for px, py, t in ((-100, 100, math.radians(12)), (50, -150, math.radians(-7))))
        return found
    for i in range(60 * 60):
        if i % 10 == 0:
            engine.touch(rng.uniform(-400, 400), rng.uniform(-300, 300), i / 60)
        engine.render(look, i / 60)
        now = inside()
        if i == 5:
            first = now
        wrong += i > 5 and now != first
    yield not wrong and 5 < sum(map(any, first.values())) < len(first), f"outlines of two devices: {sum(map(any, first.values()))} of {len(first)} marbles in them, pictures in which one got through: {wrong}"


def steady():
    for name in NEW:
        films = []
        for fps in (30, 60, 144):
            engine, film, press = desk(900, 600), {}, [(.31, -100, 20), (.9, 150, -60), (1.7, -100, 60), (2.6, 90, 30)]
            for i in range(5 * fps + 1):
                while press and press[0][0] <= i / fps:
                    at, x, y = press.pop(0)
                    engine.touch(x, y, at)
                frame = engine.render({"pattern": name, "background": 0}, i / fps)
                if i * 6 % fps == 0:
                    film[i * 6 // fps] = [*frame["two"]]
            films.append(np.array([film[k] for k in sorted(film)], int))
        apart = max(np.abs(films[0] - other).max() for other in films[1:])
        yield apart <= 1 and films[0].max() > 100, f"{name}: 30, 60 and 144 pictures a second within {apart}, brightest {films[0].max()}"
    told = {name: (native.patterns()[name].reacts, native.patterns()[name].hears) for name in NEW}
    yield set(told.values()) == {("", ("keys",))}, f"they show by themselves, and the app listens to keys for them: {told}"
    rng, worst, high = random.Random(7), 0, 0
    for n in range(150):
        name = NEW[n % 3]
        look = {"pattern": name}
        for p in native.patterns()[name].parameters.values():
            look[p.name] = rng.choice((p.low, p.high, rng.uniform(p.low, p.high)))
        engine, now = desk(rng.choice((300, 1200, 2400)), rng.choice((200, 800, 1200))), 0.
        for i in range(60):
            now += rng.choice((1 / 60, 1 / 60, 1 / 60, .2, .9, 3600 if i % 20 == 7 else 1 / 30))
            if rng.random() < .3:
                engine.touch(rng.uniform(-600, 600), rng.uniform(-400, 400), now, rng.uniform(.1, 3))
            engine.render(look, now, 1.)
        worst = max(worst, LIB.in_worst(engine._engine)) if name == "swell" else worst
        high = max(high, LIB.in_worst(engine._engine)) if name == "chemical" else high
        if name == "marbles":
            found = rolling(engine)
            half = [side / 2 + 200 for side in (2400, 1200)]
            high = high if np.isfinite(found).all() and (np.abs(found[:, :2]) < half).all() else math.inf
    yield worst < 60 and high < 1.3, f"150 random settings with gaps of an hour: all finite; swell at most {worst:.1f} high, the medium at most {high:.2f}"


def cost():
    from engine_check import DEVICES, HOME, KB, PLACES
    clock, took = time.perf_counter if sys.platform == "win32" else time.thread_time, {}
    judged = (os.cpu_count() or 1) >= 8

    def measure(name):
        engine, each = native.Engine(DEVICES, PLACES, HOME), []
        for i in range(200):
            if i % 12 == 0:
                engine.press(KB, 3, 1 + i % 11, i / 60)
            begin = clock()
            engine.render({"pattern": name}, i / 60)
            each.append(clock() - begin)
        begin = clock()
        engine.render({"pattern": name}, 3700)
        return 1000 * float(np.median(each[60:])), 1000 * (clock() - begin)
    for _ in range(5):  # one after the other, so that whatever else runs slows all of them
        for name in ("water", *NEW):
            took.setdefault(name, []).append(measure(name))
    usual = {name: float(np.median([a for a, _ in found])) for name, found in took.items()}
    gap = max(min(b for _, b in found) for found in took.values())
    yield not judged or max(usual[name] for name in NEW) <= usual["water"] and gap < 60, \
        ", ".join(f"{name} {ms:.2f}" for name, ms in usual.items()) + f" ms a picture; after an hour at most {gap:.1f} ms" + ("" if judged else ", too few cores to judge")


PARTS = {"swell": swell, "medium": medium, "marbles": marbles, "steady": steady, "cost": cost}
if __name__ == "__main__":
    if unknown := set(sys.argv[1:]) - set(PARTS):
        sys.exit(f"There is no part named {', '.join(unknown)}. Parts: {' '.join(PARTS)}")
    with tempfile.TemporaryDirectory() as folder:
        source, library = Path(folder) / "inside.c", Path(folder) / "inside.so"
        source.write_text(INSIDE % native.SOURCES[0], encoding="utf-8")
        subprocess.run(["cc", *native.FLAGS, "-fPIC", "-I", native.NATIVE, "-o", library, source, "-lm"], check=True)
        native.build = lambda *_: library  # the engine itself, with a view into it
        LIB = native.library()
        numbers = ctypes.POINTER(ctypes.c_float)
        for name, result, arguments in (("step", ctypes.c_int, [ctypes.c_int] * 2 + [numbers] * 3 + [ctypes.c_float] * 2), ("height", ctypes.c_double, [ctypes.c_void_p] + [ctypes.c_double] * 2),
                                        ("medium", ctypes.c_double, [ctypes.c_void_p] + [ctypes.c_double] * 2), ("clock", ctypes.c_double, [ctypes.c_void_p]),
                                        ("alight", ctypes.c_int, [ctypes.c_void_p]), ("marbles", ctypes.c_int, [ctypes.c_void_p, ctypes.POINTER(ctypes.c_double)]),
                                        ("collide", None, [ctypes.POINTER(ctypes.c_double)] * 2 + [ctypes.c_double]), ("worst", ctypes.c_double, [ctypes.c_void_p])):
            function = getattr(LIB, "in_" + name)
            function.restype, function.argtypes = result, arguments
        bad = 0
        for part in sys.argv[1:] or PARTS:
            for ok, text in PARTS[part]():
                bad += not ok
                print("PASS " if ok else "FAIL ", f"{part}: {text}", flush=True)
    print(f"FAILED {bad}" if bad else "All passed")
    sys.exit(bad > 0)
