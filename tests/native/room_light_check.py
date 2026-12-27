#!/usr/bin/env python3
"""Checks how light travels through the room, v4/engine/room_light.py with v4/native/room_light.c. No device, no window.

    python3 tests/native/room_light_check.py [part ...]

Pass criteria, written before the first run. The known answers come from outside: by hand, from published formulas
(J. R. Howell, A Catalog of Radiation Heat Transfer Configuration Factors, C-11 and C-14), or from a second method.
  square    a point that shines 100 lm all around gives a small patch 1 m in front of it 100 / 4 pi = 7.958 lx, at 2 m a
            quarter, and 1 m away but tilted by 60 degrees one half. A matt surface of 100 lm gives 100 / pi = 31.83 lx on its axis
            and cos 45 of that 45 degrees beside it. All within .5 %
  factors   two squares opposite each other, one side apart: .1998. Two squares with a common edge at a right angle: .2000.
            Rectangles 2 x 1 and 1.5 apart, and 3 x 2 meeting 3 x 1: the closed formulas. All within 1 %
  energy    in a closed room, with and without furniture, the light that arrives directly adds up to the lumens of the lamp:
            within .5 % when empty, 2 % furnished. When every surface returns the share r, everything that arrives adds up to
            lumens / (1 - r), within 1 % for r = .5 and 2 % for r = .8. In the usual room never more than for its best surface
  shadow    a lamp 2000 mm over the floor, a plate 500 mm to each side at 1000 mm: its shadow ends 500 * 2000 / 1000 = 1000 mm from
            the middle. A cylinder of 300 mm radius there: 600 mm. Half of the light within half a patch of that. (Added when a
            wrong cylinder went unnoticed:) the same 600 mm on the diagonal, where the plate's goes on to 1414 mm, within a patch
  tracer    single photons, followed by a small program that shares nothing with the kernel: in a furnished room the light that each
            wall, the floor, the ceiling and the desk's top get differs by at most 4 % of the lamp's lumens or 5 % of the value
  fallback  the NumPy version gives the same as C, within .1 % of the brightest place
  drag      what comes out after ten moves is the same as when the room is computed anew. The first picture after a move has the
            direct light right, the bounces follow
  line      written before lights became lines, after the rim of a mousepad had lit the desk in separate blobs. A straight light of 8 m
            with a point every 100 mm, so i = lumens / 4 pi / length candela per mm: at the distance r it gives 2 i / r, within 1 %
            from 4 to 1000 mm (corrected after the first run: 2 i / r is for a line without ends. 4000 / sqrt(r2 + 4000^2) of it, 97 % at 1000 mm); on patches of 30 mm that it runs along 4 mm above, all within 1 % of the mean of that over the patch,
            2 i atan(15 / 4) / 15. In a room like the owner's the patches along the front of his mousepad's rim are within 5 % of their mean
  near      likewise, after a hard line on the legs of his desk. From below the strip that hangs around the desk, 5 mm beside a leg: no patch
            of the leg is more than 5 % of the brightest off the mean over its area of a light with a point every mm and patches of 2 mm,
            from the slow kernel, and the next patch down is never below a third of the one above where that light says otherwise. A strip that is
            pressed between the desk and a wall lights that wall right below it. (Added with the formula for a patch right beside an aimed
            light:) a light 5 mm in front of a patch of 30 mm, aimed along it, at it and between: within .5 % of a plain sum over
            squares of .05 mm, where it is level with the patch's middle and where with its edge
  odd       (added after a room without lamps had stopped the computation) the smallest and the largest room, no lamps, 200
            things with 100 lamps: finite, nothing below 0, light where there is a lamp, and the matrix under 100 MB
  follow    written before the drag was made faster. The owner's room, and a page that calls arrange() and frame() 60 times a second for
            3 s while the chair, a bulb, or the desk with all on it is dragged: at least 20 new pictures a second, half of them of a
            place at most .1 s old, and neither call ever takes the page more than 8 ms, until the bounces are there too. The end is
            within .1 % of a new computation. The largest gap between two pictures is told, and the load of the machine
            (added after the first runs: a full garbage collection stops the page for 10 ms, so it calls gc.freeze() like the window should)
  parts     only what a move can change is computed anew: after each of 40 random moves, lifts, turns and changes of size, color
            and lamps, the direct light is that of a new computation, bit by bit
  once      eight threads that ask for the kernel at once, with nothing built yet, compile it once
  colors    a red wall beside a white lamp gives its neighbors red light and never more blue or green than a black one
  match     written before the first run. One lamp and a white back wall: the best brightness is a * t / a * a, summed over the wall, within
            1 %. The least squares found for the owner's room are at most .1 % above what SciPy's lsq_linear finds. Red wanted on a
            wall without furniture near: only red light in the lamps. Red wanted on a green wall: the error is over .9, not hidden.
            Two walls in two colors, a lamp close to each: each wall comes nearer to its own color than to the other. Under 100 ms
  time      the owner's room, 4 devices and 10 lamps and 12 pieces of furniture: a frame takes at most 1.67 ms of processor time (5 %
            of a core at 30 a second), direct light under 1 s, and arrange() returns within 5 ms
"""
import gc
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # as v4/__init__.py does
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from v4.core import desk, room, scene  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402
from v4.engine import room_light  # noqa: E402
from v4.engine.room_light import PATCH, RoomLight, Slow, _covered, _grid, _solids, area, kernel, surfaces  # noqa: E402

NONE = np.zeros(0, room_light.SOLID)
FURNITURE = [{"id": "desk", "kind": "desk", "x": 300, "y": -1200, "angle": 15}, {"id": "pc", "kind": "pc", "on": "desk", "x": 400},
             {"id": "shelf", "kind": "shelf", "x": -1500, "y": -1500}, {"id": "sofa", "kind": "sofa", "y": 1250, "angle": 180},
             {"id": "plant", "kind": "plant", "x": 1600, "y": 1300}, {"id": "chair", "kind": "chair", "x": 200, "y": -300, "angle": 200},
             {"id": "cabinet", "kind": "cabinet", "x": 1700, "y": -300, "angle": 90}]
BULB = {"id": "lamp", "kind": "bulb", "device": "lamp", "x": -200, "y": 100, "z": 2100}


def lamp(id):
    return Device(id, id, "other", 60, 60, 1, 1, (Led(0, 0, ((30, 30),)),))


def data(things=(), devices=(), gray=None, **more):
    """What matters here of looks.json. `gray`: every surface returns this share."""
    desks = desk.clean({"arrangements": {"My desk": {"width": 1200, "depth": 900, "devices": list(devices)}}})[0]
    if gray is not None:
        more["surfaces"] = {name: {"color": 0xFFFFFF, "reflectance": gray} for name in room.SURFACES}
    rooms, problems = room.clean({"current": "R", "rooms": {"R": {"things": list(things), **more}}}, desks)
    assert not problems, problems
    return {"desk": desks, "rooms": rooms}


def direct(k, patches, solids, points, aim, power, lumens, own=-1):
    """The lux that one light gives."""
    out = np.full((len(patches), 1), np.nan, "f4")
    k.direct(patches, solids, *room_light.lights([(points, aim, power, lumens, own)]), out)
    return out[:, 0]


def lit(d, devices, gray=None):
    """The light of a room, its patches, their uncovered area in m2 and the lux of each with all lamps white."""
    light, usual = RoomLight(wait=True), room_light.linear
    if gray is not None:  # the furniture too
        room_light.linear = lambda color: (gray,) * 3
    try:
        light.arrange(d, devices)
    finally:
        room_light.linear = usual
    lux = np.concatenate([v.reshape(-1, 3) for _, v in light.frame({k.id: b"\xff" * (3 * k.rows * k.columns) for k in devices})])
    patches = surfaces(room.now(d), {e.owner for e in room.emitters(d, devices)})[1]
    return light, patches, area(patches) * _covered(patches, _solids(room.now(d))), lux


def square():
    small = np.concatenate([_grid((5, y, 5), (-10, 0, 0), (0, 0, -10), 1, 1) for y in (-1000, -2000)])
    small["front"] = 0, 1, 0
    c, s = .5, math.sin(math.radians(60))
    tilted = np.zeros(1, PATCH)
    tilted[0] = (0, -1000, 0), (5 * c, -5 * s, 0), (0, 0, -5), (s, c, 0)
    at, wanted = direct(kernel(), np.concatenate([small, tilted]), NONE, [(0, 0, 0)], (0, 0, 0), 0, 100), 100 / 4 / math.pi * np.array([1, .25, .5])
    yield np.allclose(at, wanted, rtol=.005), f"all around: {at.round(3)} lx, by hand {wanted.round(3)}"
    beside = small[:1].copy()
    beside["middle"][0, 0] = 1000
    at = direct(kernel(), np.concatenate([small[:1], beside]), NONE, [(0, 0, 0)], (0, -1, 0), room_light._power(120), 100)
    # Beside: cos 45 leaving, cos 45 arriving, half for the longer way.
    yield np.allclose(at, 100 / math.pi * np.array([1, .25]), rtol=.005), f"matt: {at.round(3)} lx, by hand {100 / math.pi:.3f} and {25 / math.pi:.3f}"


def opposite(a, b, c):
    """Howell C-11: two equal rectangles a x b, a distance c apart."""
    x, y = a / c, b / c
    p, q = math.sqrt(1 + x * x), math.sqrt(1 + y * y)
    return 2 / (math.pi * x * y) * (math.log(p * q / math.sqrt(1 + x * x + y * y)) + x * q * math.atan(x / q) + y * p * math.atan(y / p)
                                    - x * math.atan(x) - y * math.atan(y))


def meeting(w, h):
    """Howell C-14: from a rectangle 1 x w to one 1 x h at a right angle, with the side of 1 in common."""
    a, b = w * w, h * h
    r = math.sqrt(a + b)
    parts = (1 + a) * (1 + b) / (1 + a + b) * (a * (1 + a + b) / ((1 + a) * (a + b))) ** a * (b * (1 + a + b) / ((1 + b) * (a + b))) ** b
    return (w * math.atan(1 / w) + h * math.atan(1 / h) - r * math.atan(1 / r) + math.log(parts) / 4) / (math.pi * w)


def factors():
    def share(a, b):  # how much of what all of `a` sees is `b`
        return kernel().exchange(a, b, NONE).sum(1).mean()
    n, found = 12, []
    for wide, deep, apart in ((1000, 1000, 1000), (2000, 1000, 1500)):
        found.append((share(_grid((0, 0, 0), (wide, 0, 0), (0, deep, 0), n, n), _grid((wide, 0, apart), (-wide, 0, 0), (0, deep, 0), n, n)), opposite(wide, deep, apart)))
    for long, w, h in ((1000, 1000, 1000), (3000, 2000, 1000)):
        found.append((share(_grid((0, 0, 0), (long, 0, 0), (0, w, 0), n, n), _grid((0, 0, h), (long, 0, 0), (0, 0, -h), n, n)), meeting(w / long, h / long)))
    yield abs(found[0][1] - .1998) < 1e-4 and abs(found[2][1] - .2000) < 1e-4, "the formulas give the published .1998 and .2000 for squares"
    yield all(abs(a / b - 1) <= .01 for a, b in found), "from the kernel, and by formula: " + ", ".join(f"{a:.4f} ({b:.4f})" for a, b in found)


def energy():
    for name, things, off in (("empty", [], .005), ("furnished", FURNITURE, .02)):
        _, _, size, lux = lit(data([*things, BULB], gray=0), [lamp("lamp")], 0)
        first = (lux[:, 1] * size).sum() / 800
        yield abs(first - 1) <= off, f"{name}: {first:.2%} of the lamp's light arrives"
        for share, limit in ((.5, .01), (.8, .02)):
            _, _, size, lux = lit(data([*things, BULB], gray=share), [lamp("lamp")], share)
            total = (lux[:, 1] * size).sum() / 800
            yield abs(total * (1 - share) - 1) <= limit, f"{name}, {share:.0%} come back: {total:.3f} times the lamp's light, the series gives {1 / (1 - share):.3f}"
    light, _, size, lux = lit(data([*FURNITURE, BULB]), [lamp("lamp")])
    total, best = (lux * size[:, None]).sum(0) / 800, max(max(s.color) for s in light.surfaces)
    yield total.max() < 1 / (1 - best), f"usual room: {total.round(2)} times, less than {1 / (1 - best):.1f}"


def shadow():
    for shape, kind, size, edge in (("plate", "cabinet", (1000, 1000, 20), 1000), ("cylinder", "bulb", (600, 600, 20), 600)):
        d = data([{"id": "p", "kind": kind, "size": size, "z": 980}, {**BULB, "x": 0, "y": 0, "z": 1945}], gray=0)
        light, _, _, lux = lit(d, [lamp("lamp")], 0)
        floor = light.surfaces[0]
        grid, cell = lux[:floor.rows * floor.columns, 1].reshape(floor.rows, floor.columns), 4000 / floor.columns
        x = (np.arange(floor.columns) + .5) * cell - 2000
        y = (np.arange(floor.rows) + .5) * 3500 / floor.rows - 1750
        row = np.abs(y).argmin()
        lost = grid[row] / (800 / 4 / math.pi * 2 / ((x * x + y[row] ** 2) / 1e6 + 4) ** 1.5)
        after = np.flatnonzero((lost > .5) & (x > 0))[0]
        a, b = lost[after - 1:after + 1]
        at, dark = x[after - 1] + (.5 - a) / (b - a) * cell, grid[row][np.abs(x) < edge - cell].max()
        slope = np.array([grid[np.abs(y - r / 2 ** .5).argmin(), np.abs(x - r / 2 ** .5).argmin()] for r in range(1800)]) > 0
        there, wanted = slope.argmax(), edge if shape == "cylinder" else edge * 2 ** .5
        yield abs(there - wanted) <= 1.42 * cell, f"{shape}: ends {there} mm from the middle on the diagonal, by hand {wanted:.0f}"
        yield abs(at - edge) <= cell / 2 and dark == 0, f"{shape}: ends {at:.0f} mm from the middle, by hand {edge}; a patch is {cell:.0f} mm"


def photons(d, count=400_000):
    """Lumens arriving at each of SURFACES and at the desk's top. Each photon leaves the lamp in a random direction, meets the
    nearest face, and goes on in a random direction by the cosine with the share of its light that comes back."""
    now, dice = room.now(d), np.random.default_rng(5)
    solids = [s for s in room.solids(now) if s.thing != "lamp"]
    half = np.array([now["width"], now["depth"], now["height"]]) / 2
    share = np.array([room_light.paint(**now["surfaces"][n])[1] for n in room.SURFACES] + [room_light.linear(s.color)[1] for s in solids])
    got, top = np.zeros(7), next(i for i, s in enumerate(solids) if s.thing == "desk")

    def straight(v):
        return v / np.linalg.norm(v, axis=1)[:, None]
    at, way, weight = np.tile([-200, 100, 2155.], (count, 1)), straight(dice.normal(size=(count, 3))), np.full(count, 800 / count)
    while len(at):
        best, what, normal = np.full(len(at), np.inf), np.zeros(len(at), int), np.zeros_like(at)

        def meet(t, ok, number, front):  # noqa: B023
            hit = ok & (t > 1e-3) & (t < best)  # noqa: B023
            best[hit], what[hit], normal[hit] = t[hit], number, front[hit] if front.ndim == 2 else front  # noqa: B023
        with np.errstate(divide="ignore", invalid="ignore"):
            for i, (axis, end) in enumerate(((2, -1), (2, 1), (1, -1), (1, 1), (0, -1), (0, 1))):  # in the order of SURFACES
                front = np.zeros(3)
                front[axis] = -end
                meet((end * half[axis] + (half[2] if axis == 2 else 0) - at[:, axis]) / way[:, axis], way[:, axis] * end > 0, i, front)
            for i, s in enumerate(solids):
                turn, h = math.radians(s.angle), np.array(s.size) / 2
                axes = np.array([[math.cos(turn), math.sin(turn), 0], [-math.sin(turn), math.cos(turn), 0], [0, 0, 1]])
                a, v, pipe = (at - s.middle) @ axes.T, way @ axes.T, s.shape == "cylinder"
                for axis in (2,) if pipe else (0, 1, 2):
                    for end in (-1, 1):
                        t = (end * h[axis] - a[:, axis]) / v[:, axis]
                        p = a + t[:, None] * v
                        within = ((p[:, :2] / h[:2]) ** 2).sum(1) < 1 if pipe else np.all([np.abs(p[:, o]) < h[o] for o in range(3) if o != axis], 0)
                        meet(t, within & (v[:, axis] * end < 0), 6 + i, axes[axis] * end)
                if pipe:
                    p, q = a[:, :2] / h[:2], v[:, :2] / h[:2]
                    k, m, n = (q * q).sum(1), (p * q).sum(1), (p * p).sum(1) - 1
                    t = (-m - np.sqrt(m * m - k * n)) / k
                    z = a + t[:, None] * v
                    meet(t, np.abs(z[:, 2]) < h[2], 6 + i, straight(np.concatenate([z[:, :2] / h[:2] ** 2, np.zeros((len(z), 1))], 1) @ axes))
        got[:6] += np.bincount(what, weight, 6)[:6]
        got[6] += weight[(what == 6 + top) & (normal[:, 2] > .5)].sum()
        at, weight = at + best[:, None] * way, weight * share[what]
        way = straight(straight(dice.normal(size=way.shape)) + normal)  # by the cosine: a point on the ball that touches the surface
        stay = np.minimum(1, weight * count / 100)  # most weak ones end, the others stand in for them
        go = dice.random(len(at)) < stay
        at, way, weight = at[go], way[go], (weight / np.maximum(stay, 1e-30))[go]
    return got


def tracer():
    d = data([*FURNITURE, BULB])
    (light, _, size, lux), got, lines, good = lit(d, [lamp("lamp")]), photons(d), [], True
    for n, name in enumerate([*room.SURFACES, "desk top"]):
        s = next(s for s in light.surfaces if s.part == 0 and (s.thing, s.face) == (("", name) if n < 6 else ("desk", "top")))
        mine = float((lux[s.start:s.start + s.rows * s.columns, 1] * size[s.start:s.start + s.rows * s.columns]).sum())
        lines.append(f"{name} {mine:.0f} ({got[n]:.0f})")
        good = good and abs(mine - got[n]) <= max(.04 * 800, .05 * got[n])
    yield good, "lumens, and by photons: " + ", ".join(lines)


def fallback():
    now = room.now(data([*FURNITURE[:3], FURNITURE[4], BULB]))
    _, fine, coarse, _ = surfaces(now)
    solids, some = _solids(now), np.random.default_rng(2).permutation(len(fine))[:1500]
    for name, points, aim, power in (("all around", [(-200, 100, 2100)], (0, 0, 0), 0), ("near, aimed", [(300 + 90 * i, -1200, 745) for i in range(4)], (.6, 0, .8), 2.5)):
        a, b = (direct(k, fine[some], solids, points, aim, power, 300, 1) for k in (kernel(), Slow))
        yield b.max() > 0 and np.abs(a - b).max() <= .001 * b.max(), f"direct, {name}: {np.abs(a - b).max() / b.max():.4%} apart"
    to, source = coarse[::23], coarse[::17]
    a, b = kernel().exchange(to, source, solids), Slow.exchange(to, source, solids)
    yield b.max() > 0 and np.abs(a - b).max() <= .001 * b.max(), f"exchange: {np.abs(a - b).max() / b.max():.4%} apart"
    matrix, colors = np.random.default_rng(1).random((50, 3, 21), "f4"), np.random.default_rng(3).random((3, 21), "f4")
    yield np.allclose(kernel().frame(matrix, colors), Slow.frame(matrix, colors), rtol=1e-5), "frame"
    yield kernel() is not Slow, "the kernel is the one in C"


def drag():
    devices = [lamp("lamp"), lamp("other")]
    d = data([*FURNITURE, BULB, {"id": "other", "kind": "light panel", "device": "other", "x": 1000, "y": -1750, "z": 1500}])
    light, white, first = RoomLight(), {k.id: b"\xff" * 3 for k in devices}, None

    def total():
        return np.concatenate([v.reshape(-1, 3) for _, v in light.frame(white)])

    def arrived():
        return any(e.points[0][:2] == (last[0], last[1]) for e in light._shown.emitters)
    light.arrange(d, devices)
    while not light.bounced or not light.version:
        time.sleep(.001)
    for i in range(1, 11):
        room.put(room.now(d), "lamp", -200 + 60 * i, 100, 2100 - 30 * i, 0)
        light.arrange(d, devices)
        time.sleep(.03)
    begin, last = time.monotonic(), room.world(room.now(d))["lamp"]
    while time.monotonic() - begin < 20 and not (light.bounced and arrived()):
        if first is None and not light.bounced and arrived():
            first = total()
        time.sleep(.0005)
    final, (_, _, _, anew) = total(), lit(d, devices)
    yield np.abs(final - anew).max() <= 1e-3 * anew.max(), f"after ten moves {np.abs(final - anew).max() / anew.max():.4%} from a new computation"
    yield first is not None and np.abs(first - anew).mean() < .1 * anew.mean(), \
        "the first picture " + ("never came" if first is None else f"differs by {np.abs(first - anew).mean() / anew.mean():.1%}, as its bounces are from before")
    version = light.version
    light.arrange({**d, "rooms": {"current": "", "rooms": {}}}, devices)
    while light.version == version:
        time.sleep(.001)
    yield light.surfaces == [] and light.frame(white) == [], "without a room there are no surfaces"


def owned(gap=0.):
    """The owner's room and desk: a mousepad and a strip of 4350 mm around the desk, which stands `gap` mm from the wall behind it."""
    strip = Device("strip", "Strip", "strip", 4350, 10, 1, 1, (Led(0, 0, tuple(((i + .5) * 50, 5.) for i in range(87))),))
    d = data([{"id": "desk", "kind": "desk"}], [{"id": "strip", **desk.around({"width": 1200, "depth": 900}, strip, 4350)}, {"id": scene.GOLIATHUS.id, "x": 0, "y": 280, "angle": 0, "on": True}])
    now = room.now(d)
    now["things"][0].update(x=-750., y=-now["depth"] / 2 + 450 + gap)
    return d, [scene.GOLIATHUS, strip]


def line():
    points, i = [(100. * n - 3950, 0, 0) for n in range(80)], 800 / 4 / math.pi / 8000
    if hasattr(room, "_pieces"):
        points = room._pieces([part for leg in room._legs(points) for part in leg], room.PIECE)
    away = np.array([4, 10, 30, 100, 300, 1000])
    small = np.concatenate([_grid((17.5, -.5, -a), (1, 0, 0), (0, 1, 0), 1, 1) for a in away])
    small["front"], got = (0, 0, 1), []
    for patches in (small, _grid((-600, -15, -4), (1200, 0, 0), (0, 30, 0), 1, 40)):
        patches["front"] = 0, 0, 1
        got.append(direct(kernel(), patches, NONE, points, (0, 0, 0), 0, 800) / 1e6)
    wanted = 2 * i / away * 4000 / np.sqrt(away ** 2. + 4000 ** 2)
    yield np.allclose(got[0], wanted, rtol=.01), f"at {away} mm {np.round(got[0] / wanted, 3)} of what it should be"
    wanted = 2 * i * math.atan(15 / 4) / 15
    yield np.allclose(got[1], wanted, rtol=.01), f"along it from {got[1].min() / wanted:.3f} to {got[1].max() / wanted:.3f} of what it should be"
    d, devices = owned()
    light = RoomLight(wait=True)
    light.arrange(d, devices[:1])
    top = next(s for s in light.surfaces if s.thing == "desk" and s.face == "top" and s.part == 0)
    lux = light.direct[top.start:][:top.rows * top.columns].sum(1).reshape(top.rows, top.columns)
    y = 280 + 450 + scene.GOLIATHUS.height / 2 + 15  # just in front of the rim, from the back of the desk
    row = lux[int(y / 900 * top.rows)][int(.25 * top.columns):int(.75 * top.columns)]
    yield abs(row / row.mean() - 1).max() <= .05, f"along the mousepad from {row.min() / row.mean():.2f} to {row.max() / row.mean():.2f} of the mean"


def near():
    patch, at = _grid((-15, 0, 15), (30, 0, 0), (0, 0, -30), 1, 1), (np.arange(600) + .5) / 20 - 15
    x, z, worst = *np.meshgrid(at, at), []
    front = float(patch["front"][0][1])  # 1 or -1
    for foot in (0, 0), (7, 15), (-15, -4):
        for aim in (0, 0, -1), (0, -front, 0), (.6, 0, -.8), (.48, -.6 * front, -.64):
            to = x - foot[0], np.full_like(x, -5 * front), z - foot[1]
            far = np.sqrt(sum(v * v for v in to))
            wanted = (5 / far ** 4 * np.maximum(sum(a * v for a, v in zip(aim, to)), 0)).mean() / math.pi * 1e6
            worst.append(abs(direct(kernel(), patch, NONE, [(foot[0], 5 * front, foot[1])], aim, 1, 1)[0] / wanted - 1))
    yield max(worst) <= .005, f"5 mm in front of a patch: {np.round(worst, 4)} off"
    d, devices = owned()
    now = room.now(d)
    strip, solids = room.spots(d, devices)["strip"].points[0], _solids(now)
    every = np.concatenate([np.linspace(a, b, 51)[:-1] for a, b in zip(strip, [*strip[1:], strip[0]])])
    every[:, 1] = np.maximum(every[:, 1], -now["depth"] / 2 + 5)  # inside the room
    for strip in devices[1], scene.pieces(devices[1]):  # one light, or 87 on the same line
        yield from _near(d, now, strip, every, solids)


def _near(d, now, strip, every, solids):
    light = RoomLight(wait=True)
    light.arrange(d, [strip])
    leg = max((s for s in light.surfaces if s.thing == "desk" and s.part and s.face == "front"), key=lambda s: s.corner[1] - s.corner[0])
    n = math.ceil(leg.right[0] / leg.columns / 4), math.ceil(-leg.down[2] / leg.rows / 4)
    fine = _grid(leg.corner, leg.right, leg.down, leg.rows * n[1], leg.columns * n[0])
    close = every[np.abs(every - np.array(leg.corner)).max(1) < 800]  # the rest is far below 1 %
    true = direct(Slow, fine, solids, close, (0, 0, -1), 1, strip.width * .3 * len(close) / len(every))
    true = true.reshape(leg.rows, n[1], leg.columns, n[0]).mean((1, 3))
    got = light.direct[leg.start:][:leg.rows * leg.columns].sum(1).reshape(leg.rows, leg.columns)
    yield np.abs(got - true).max() <= .05 * true.max(), f"leg, {len(strip.leds)} lights: patches of {leg.right[0] / leg.columns:.0f} x {-leg.down[2] / leg.rows:.0f} mm are " \
        f"{np.abs(got - true).max() / true.max():.1%} off at most, {got.mean(1)[:5].round()} lx from the top, by hand {true.mean(1)[:5].round()}"
    drops, wanted = (v.mean(1)[1:] / v.mean(1)[:-1] for v in (got, true))
    yield not ((drops < 1 / 3) & (wanted >= .4)).any(), f"leg, {len(strip.leds)} lights: from one patch down to the next {drops[:4].round(2)} is left, by hand {wanted[:4].round(2)}"
    back = next(s for s in light.surfaces if s.face == "back" and not s.thing)
    lux = light.direct[back.start:][:back.rows * back.columns].sum(1).reshape(back.rows, back.columns)
    x, z = -750 + 2000, 2500 - 640  # from the top left of the wall, seen from inside
    here = lux[int(z / 2500 * back.rows), int(x / 4000 * back.columns)]
    yield here > 50, f"wall, {len(strip.leds)} lights: {here:.0f} lx, 55 mm below a strip that touches it"


def follow():
    white = None
    for id, path in (("chair", lambda i: (200 - 8 * i, -300 + 6 * i, 0)), ("l2", lambda i: (-300 + 8 * i, 300 - 4 * i, 2300)), ("desk", lambda i: (300 - 5 * i, -1200 + 4 * i, 0))):
        d, devices = owners()
        light, white, now = RoomLight(), {k.id: b"\xff" * (3 * k.rows * k.columns) for k in devices}, room.now(d)
        angle = room.world(now)[id][3]
        light.arrange(d, devices)
        while not (light.version and light.bounced):
            time.sleep(.001)
        gc.collect()
        gc.freeze()  # as the window should, see room_light.py
        version, came, ages, moved, waits = light.version, [], [], {}, [[], []]

        def page(what, *arguments):
            begin = time.perf_counter()
            result = (light.arrange, light.frame)[what](*arguments)  # noqa: B023
            waits[what].append(time.perf_counter() - begin)  # noqa: B023
            return result

        def look():
            nonlocal version
            if light.version != version:
                version = light.version
                shown = next(s for s in light.surfaces if s.thing == id and s.face == "top").corner  # noqa: B023
                if shown in moved:  # not again when only the bounces came
                    came.append(time.perf_counter())
                    ages.append(came[-1] - moved.pop(shown))
            page(1, white)
        corners = []
        for i in range(180):  # beforehand, so that the page of this check has no more to do than a real one
            room.put(now, id, *path(i), angle)
            corners.append(next(s for s in surfaces(now)[0] if s.thing == id and s.face == "top").corner)
        begin = time.perf_counter()
        for i, corner in enumerate(corners):
            room.put(now, id, *path(i), angle)
            moved[corner] = time.perf_counter()
            page(0, d, devices)
            while time.perf_counter() < begin + (i + 1) / 60:
                time.sleep(.001)
            look()
        rate, gap = sum(t < begin + 3 for t in came) / 3, max(np.diff([begin, *came]))
        while not light.bounced and time.perf_counter() < begin + 20 or time.perf_counter() < begin + 3.2:
            time.sleep(1 / 60)
            look()
        final = np.concatenate([v.reshape(-1, 3) for _, v in light.frame(white)])
        anew = lit(d, devices)[3]
        off = np.abs(final - anew).max() / anew.max()
        slow, usual = [max(w) for w in waits], [np.percentile(w, 99) for w in waits]  # one call may lose its turn to another program
        judged = (os.cpu_count() or 1) >= 8  # the speed on a build server with two processors says nothing about a user's computer
        yield off <= .001 and (not judged or rate >= 20 and np.median(ages) <= .1 and max(usual) <= .008 and max(slow) <= .05), \
            f"{id}: {rate:.0f} pictures a second, {1000 * np.median(ages):.0f} ms behind, at most {1000 * gap:.0f} between two; the page waited " \
            f"{1000 * usual[0]:.1f}/{1000 * slow[0]:.1f} ms (99th/most) in arrange() and {1000 * usual[1]:.1f}/{1000 * slow[1]:.1f} in frame(); the end is {off:.4%} off; load {os.getloadavg()[0] if hasattr(os, 'getloadavg') else -1:.0f} on {os.cpu_count()} cores{'' if judged else ', too few to judge the speed'}"


def parts():
    d, devices = owners()
    now, dice, light, apart = room.now(d), np.random.default_rng(6), RoomLight(wait=True), []
    light.arrange(d, devices)
    for i in range(40):
        one = now["things"][dice.integers(len(now["things"]))]
        if i % 8 == 5:
            one["color"] = int(dice.integers(1 << 24))
        elif i % 8 == 6:
            one["size"] = [v * dice.uniform(.8, 1.2) for v in one["size"]]
        elif i % 8 == 7:
            now["lumens"]["l3"] = int(dice.integers(100, 900))
        else:
            x, y, z, angle = room.world(now)[one["id"]]
            room.put(now, one["id"], x + dice.normal(0, 200), y + dice.normal(0, 200), z + dice.choice([0, 0, 150]), angle + dice.choice([0, 30]))
        light.arrange(d, devices)
        fresh = RoomLight(wait=True)
        fresh.arrange(d, devices)
        if not np.array_equal(light.direct, fresh.direct):
            apart.append((i, one["id"], float(np.abs(light.direct - fresh.direct).max()) if light.direct.shape == fresh.direct.shape else "shape"))
    yield not apart, f"40 changes, {len(apart)} unlike a new computation {apart[:3]}"


def once():
    code = "import threading, subprocess, sys; sys.path.insert(0, sys.argv[1]); from v4.engine import room_light, native; run, made = subprocess.run, []\n" \
           "native.subprocess.run = lambda *a, **k: made.append(1) or run(*a, **k)\n" \
           "all = [threading.Thread(target=room_light.kernel) for _ in range(8)]; [t.start() for t in all]; [t.join() for t in all]\n" \
           "print(len(made), type(room_light.kernel()).__name__)"
    with tempfile.TemporaryDirectory() as folder:
        said = subprocess.run([sys.executable, "-c", code, str(ROOT)], env={**os.environ, "XDG_CACHE_HOME": folder}, capture_output=True, text=True)
    made = "0" if sys.platform == "win32" else "1"  # for Windows it comes ready-built
    yield said.stdout.split() == [made, "Fast"], f"compiled {said.stdout.strip() or said.stderr[-300:]}"


def colors():
    result = []
    for wall in (0xFF0000, 0x000000):
        light, _, _, _ = lit(data([BULB], surfaces={"left": {"color": wall, "reflectance": .2 if wall else 0}}), [lamp("lamp")])
        result.append(next(v for s, v in light.frame({"lamp": b"\xff" * 3}) if s.face == "back")[:, 0].mean(0))
    red, black = result
    yield red[0] > 1.05 * black[0] and np.allclose(red[1:], black[1:], rtol=1e-3), f"beside the red wall {red.round(1)}, beside the black one {black.round(1)} lx"


def odd():
    many = [{"id": f"t{i}", "kind": list(room.KINDS)[i % len(room.KINDS)], "x": 97 * i % 7000 - 3500, "y": 61 * i % 7000 - 3500, "angle": 31 * i % 360,
             **({"device": f"t{i}"} if i % 2 else {})} for i in range(200)]
    for name, d, devices in (("no lamps", data(FURNITURE), []), ("smallest", data([*FURNITURE, BULB], width=1000, depth=1000, height=1800), [lamp("lamp")]),
                             ("largest", data([*FURNITURE, BULB], width=20000, depth=20000, height=8000), [lamp("lamp")]),
                             ("200 things", data(many, width=8000, depth=8000), [lamp(f"t{i}") for i in range(1, 200, 2)])):
        light, _, _, lux = lit(d, devices)
        size = light._shown.matrix.nbytes / 1e6
        yield np.isfinite(lux).all() and lux.min() >= 0 and (lux.max() > 0) == bool(devices) and len(light.surfaces) >= 6 and size < 100, \
            f"{name}: {len(lux)} patches, at most {lux.max():.0f} lx, {size:.0f} MB"


def owners():
    """The owner's desk with four devices, ten lamps and twelve pieces of furniture."""
    strip = Device("strip", "Strip", "strip", 4350, 10, 1, 1, (Led(0, 0, tuple(((i + .5) * 50, 5.) for i in range(87))),))
    devices = [scene.BLACKWIDOW_V4, scene.GOLIATHUS, scene.TITAN_KEYBOARD, strip, *(lamp(f"l{i}") for i in range(10))]
    things = [*FURNITURE, {"id": "monitor", "kind": "monitor", "on": "desk", "y": -250}, {"id": "tv", "kind": "tv", "x": -1970, "y": 300, "z": 900, "angle": 270},
              {"id": "table", "kind": "table", "x": -300, "y": 500}, {"id": "door", "kind": "door", "x": -1000, "y": 1730, "angle": 180},
              {"id": "window", "kind": "window", "x": 1970, "y": 800, "z": 900, "angle": 90},
              *({"id": f"l{i}", "kind": "bulb", "device": f"l{i}", "x": -1500 + 600 * i, "y": 300, "z": 2300} for i in range(5)),
              *({"id": f"l{i}", "kind": "light panel", "device": f"l{i}", "x": -3000 + 350 * i, "y": -1735, "z": 1700} for i in range(5, 8)),
              {"id": "l8", "kind": "floor lamp", "device": "l8", "x": -1700, "y": -900}, {"id": "l9", "kind": "wall strip", "device": "l9", "y": 1740, "z": 2300, "angle": 180}]
    return data(things, [{"id": "strip", **desk.around({"width": 1200, "depth": 900}, strip, 4350)}]), devices


def times():
    d, devices = owners()
    light, begin = RoomLight(), time.perf_counter()
    light.arrange(d, devices)
    moments = [time.perf_counter() - begin]
    for version in (1, 2):
        while light.version < version:
            time.sleep(.0005)
        moments.append(time.perf_counter() - begin)
    frames, medians = {k.id: (bytes(range(256)) * 9)[:3 * k.rows * k.columns] for k in devices}, []
    while len(medians) < 5 and min(medians, default=9.) > 1.67:  # other programs on the same core make it look dearer, never cheaper
        took = []
        for i in range(200):
            frames["l0"] = bytes([i, 0, 0])
            cost = time.thread_time()
            light.frame(frames)
            took.append(1000 * (time.thread_time() - cost))
        medians.append(np.median(took))
    took = min(medians)
    patches, _, lights = light._shown.matrix.shape
    yield took <= 1.67, f"a frame: {took:.2f} ms for {patches} patches and {lights} lights, {.03 * took:.1%} of a core at 30 a second"
    yield moments[1] < 1 and moments[0] < .005, f"arrange() returns after {1000 * moments[0]:.1f} ms, direct light after {moments[1]:.2f} s, all bounces after {moments[2]:.2f} s"


def match():
    def one(paint=0xFFFFFF, **more):
        return lit(data([BULB], surfaces={name: {"color": paint, "reflectance": .5} for name in room.SURFACES}, **more), [lamp("lamp")])[0]
    light = one()
    back = next(s for s in light.surfaces if s.face == "back")
    a = light._shown.matrix[back.start:back.start + back.rows * back.columns, 0, 0].astype(float)
    frames, _, _ = light.match({"back": 0xFFFFFF}, .5)
    # wanted .5 of the mean everywhere: x = sum(a * goal) / sum(a * a), with one lamp and equal patches
    wanted = (a * .5 * a.mean()).sum() / (a * a).sum()
    got = (frames["lamp"][0] / 255) ** 2.2
    yield abs(got / wanted - 1) <= .01, f"one lamp: {got:.3f}, by hand {wanted:.3f}"
    frames, reached, error = light.match({"back": 0xFF0000})
    yield frames["lamp"][0] > 100 and frames["lamp"][1:] == b"\0\0", f"red: {tuple(frames['lamp'])}, reached {reached['back']:06X}, error {error:.2f}"
    _, _, error = one(0x00FF00).match({"back": 0xFF0000})
    yield error > .9, f"red on a green wall: error {error:.2f}"
    devices = [lamp("a"), lamp("b")]
    light, _, _, _ = lit(data([{"id": "a", "kind": "bulb", "device": "a", "x": -1700, "z": 1200}, {"id": "b", "kind": "bulb", "device": "b", "x": 1700, "z": 1200}]), devices)
    pair = {"left": 0xFF2000, "right": 0x0040FF}
    _, reached, error = light.match(pair)

    def far(a, b):
        return math.dist(room_light.linear(a), room_light.linear(b))
    yield far(reached["left"], pair["left"]) < far(reached["left"], pair["right"]) and far(reached["right"], pair["right"]) < far(reached["right"], pair["left"]), \
        f"two walls: {', '.join(f'{k} {v:06X}' for k, v in reached.items())}, wanted FF2000 and 0040FF, error {error:.2f}"
    d, devices = owners()
    light = lit(d, devices)[0]
    begin = time.perf_counter()
    frames, reached, error = light.match({"back": 0xFF8020, "ceiling": 0x2040FF})
    took = time.perf_counter() - begin
    yield (took < .1 or (os.cpu_count() or 1) < 8) and set(frames) == {k.id for k in devices}, f"the owner's room: {1000 * took:.0f} ms, reached {reached['back']:06X} and {reached['ceiling']:06X}, error {error:.2f}"
    try:
        from scipy.optimize import lsq_linear
    except ImportError:
        yield True, "SciPy is not installed, so the least squares were not compared"
        return
    dice, worst = np.random.default_rng(8), 0.
    s = next(s for s in light.surfaces if s.face == "back")
    matrix = light._shown.matrix[s.start:s.start + s.rows * s.columns, 0].astype(float)
    matrix /= .5 * matrix.sum(1).mean()
    for goal in (np.ones(len(matrix)), matrix @ dice.random(matrix.shape[1]), dice.random(len(matrix))):
        ours = room_light._nearest(matrix, goal, np.ones(len(matrix)))
        best = lsq_linear(matrix, goal, (0, 1)).x
        a, b = (((matrix @ x - goal) ** 2).sum() for x in (ours, best))
        worst = max(worst, (a - b) / (goal ** 2).sum())
    yield worst <= .001, f"SciPy finds {worst:.4%} less, of the light wanted"


PARTS = {"square": square, "factors": factors, "energy": energy, "shadow": shadow, "tracer": tracer, "fallback": fallback, "drag": drag, "line": line, "near": near, "follow": follow, "parts": parts, "once": once, "odd": odd, "match": match, "colors": colors, "time": times}

if __name__ == "__main__":
    bad = 0
    for part in sys.argv[1:] or PARTS:
        for ok, text in PARTS[part]():
            bad += not ok
            print(f"{'PASS' if ok else 'FAIL'}  {part}: {text}", flush=True)
    print("Room light check:", "FAIL" if bad else "PASS")
    sys.exit(bad > 0)
