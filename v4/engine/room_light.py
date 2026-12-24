"""How the lights fill the room: what every wall, piece of furniture and floor gets, for the 3D picture.

    light = RoomLight()
    light.arrange(data, devices)            looks.json data and the devices, again whenever something moves. Returns at once
    if light.version != seen: ...           a new picture is ready, take light.surfaces again
    for surface, lux in light.frame(frames): ...    frames: {device id: bytes}, as the service sends them

Each surface is a grid of patches, and `lux` is its rows x columns x 3 of float32: the light that arrives, linear, in
lux for the assumed lumens. What an eye sees there is lux x surface.color; exposure and tone mapping belong to the window,
and `light.white` is the light on a usual lit place with every lamp white, to set the exposure by.

The other way round, light.match({"back": 0xFF8000}) finds the colors of all lamps that bring the back wall nearest to
that color.

First comes the direct light, with shadows, and soon after what the walls and things pass on to each other. For that each
light gets a column that says what it alone gives to each patch at full brightness; a frame is these columns times the
colors of the moment. So moving something costs a new computation, and changing colors costs next to nothing.
(Precomputed light transport; see Ng, Ramamoorthi and Hanrahan 2003 and Hasan, Pellacini and Bala 2006. The code is ours.)

Physics: inverse square, cosine, shadows, the solid angle of near patches, any number of bounces between matt surfaces of the
colors in room.py. Assumed or left out: lumens of most devices and how they spread their light, that no surface is shiny,
that light through a lampshade or past a device's own body is not weakened, no daylight.
"""
import copy
import ctypes
import functools
import math
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np

from ..core import room
from . import native

SOURCES = [native.NATIVE / "room_light.c"]
FINE, COARSE = 12000, 4       # patches to aim for in all; patches of the picture in one that bounces, each way
CLOSE = 30.                   # mm: patches on top of what lights stand on
PATCH = np.dtype([("middle", "f4", 3), ("across", "f4", 3), ("down", "f4", 3), ("front", "f4", 3)])
SOLID = np.dtype([("middle", "f4", 3), ("half", "f4", 3), ("c", "f4"), ("s", "f4"), ("ball", "f4"), ("round", "i4"), ("thing", "i4")])
OFF = .5                      # as in room_light.c
LIGHT = ((np.arange(256) / 255) ** 2.2).astype("f4")  # of a color value


# Surfaces

@dataclass(frozen=True)
class Surface:
    """A grid of patches. Seen from its front, the first patch is at the top left.

    Flat ones: `corner` is that corner, `right` and `down` lead along the edges, all in mm of the room. For what lies flat,
    "top" is the back, away from the user, seen from above; for the undersides seen from below, so left and right change.
    A "side" goes around a cylinder, `columns` flat pieces from its right side (+x at angle 0) by its back (-y)."""
    thing: str     # "" for the room
    part: int      # the number of the part among room.solids() of this thing, 0 for the room
    face: str      # one of room.SURFACES; or front, back, left, right, top or bottom of a box, side, top or bottom of a cylinder
    rows: int
    columns: int
    corner: tuple
    right: tuple
    down: tuple
    front: tuple   # the direction it looks
    color: tuple   # linear, 0 to 1: the share of red, green and blue light that it returns
    start: int     # its first patch among all


def linear(color):
    """The light of an 0xRRGGBB color, 0 to 1 for each channel. A plain power of 2.2, as in window/light.py."""
    return tuple(((color >> at & 255) / 255) ** 2.2 for at in (16, 8, 0))


def paint(color, reflectance):
    """The returned shares of a wall: the hue of its color, as bright as its reflectance says."""
    r, g, b = linear(color)
    bright = .2126 * r + .7152 * g + .0722 * b
    return tuple(min(.95, c / bright * reflectance) for c in (r, g, b)) if bright > 1e-4 else (reflectance,) * 3


# (face, corner, right, down) of a box around zero with sides of 2, and the same for a room, which is seen from inside
BOX = (("front", (-1, 1, 1), (2, 0, 0), (0, 0, -2)), ("back", (1, -1, 1), (-2, 0, 0), (0, 0, -2)), ("left", (-1, -1, 1), (0, 2, 0), (0, 0, -2)),
       ("right", (1, 1, 1), (0, -2, 0), (0, 0, -2)), ("top", (-1, -1, 1), (2, 0, 0), (0, 2, 0)), ("bottom", (1, -1, -1), (-2, 0, 0), (0, 2, 0)))
ROOM = (("floor", (-1, -1, -1), (2, 0, 0), (0, 2, 0)), ("ceiling", (1, -1, 1), (-2, 0, 0), (0, 2, 0)), ("back", (-1, -1, 1), (2, 0, 0), (0, 0, -2)),
        ("front", (1, 1, 1), (-2, 0, 0), (0, 0, -2)), ("left", (-1, 1, 1), (0, -2, 0), (0, 0, -2)), ("right", (1, -1, 1), (0, 2, 0), (0, 0, -2)))


def _grid(corner, right, down, rows, columns):
    """The patches of a flat rectangle, row by row."""
    corner, right, down = (np.asarray(v, np.float64) for v in (corner, right, down))
    found = np.zeros(rows * columns, PATCH)
    v, u = (g.ravel()[:, None] for g in np.mgrid[0:rows, 0:columns] + .5)
    found["middle"] = corner + u / columns * right + v / rows * down
    found["across"], found["down"] = right / columns / 2, down / rows / 2
    front = np.cross(right, down)
    found["front"] = front / np.linalg.norm(front)
    return found


def _pipe(solid, rows, columns):
    """The patches around a cylinder: flat pieces that touch it from outside."""
    turn = -(np.arange(columns) + .5) * 2 * math.pi / columns  # to the right for who looks at it
    flat, half = math.tan(math.pi / columns), np.array(solid.size) / 2
    c, s = np.cos(turn), np.sin(turn)
    middle, across = np.stack([c * half[0], s * half[1]], 1), np.stack([s * half[0], -c * half[1]], 1) * flat
    angle = math.radians(solid.angle)
    turned = np.array([[math.cos(angle), math.sin(angle)], [-math.sin(angle), math.cos(angle)]])
    found = np.zeros((rows, columns), PATCH)
    found["middle"][..., :2] = middle @ turned + solid.middle[:2]
    found["middle"][..., 2] = solid.middle[2] + half[2] - (np.arange(rows)[:, None] + .5) * solid.size[2] / rows
    found["across"][..., :2] = across @ turned
    found["down"][..., 2] = -half[2] / rows
    front = np.cross(found["across"], found["down"])
    found["front"] = front / np.linalg.norm(front, axis=-1, keepdims=True)
    return found.ravel()


def surfaces(now, close=()):
    """([Surface, ...], patches, coarse patches, which coarse patch each patch lies in, rows and columns of the coarse ones).

    `close` are the things that lights stand on: their tops get finer patches, for the glow around a keyboard."""
    sides = []  # thing, part, face, corner, right, down, color, solid if round
    half = np.array([now["width"], now["depth"], now["height"]]) / 2
    for face, corner, right, down in ROOM:
        one = now["surfaces"][face]
        sides.append(("", 0, face, corner * half + (0, 0, half[2]), right * half, down * half, paint(**one), None))
    for solid in room.solids(now):
        half, angle = np.array(solid.size) / 2, solid.angle
        color = tuple(min(.95, c) for c in linear(solid.color))
        for face, *lines in BOX:
            if face == "bottom" and solid.middle[2] - half[2] < 1:  # it lies on the floor
                continue
            if solid.shape == "cylinder" and face not in ("top", "bottom"):
                if face == "front":
                    sides.append((solid.thing, solid.part, "side", (0, 0, 0), (0, math.pi * (half[0] + half[1]), 0), (0, 0, -solid.size[2]), color, solid))
                continue
            corner, right, down = ((*room.turned(*(v * half)[:2], angle), (v * half)[2]) for v in np.array(lines, float))
            sides.append((solid.thing, solid.part, face, np.add(corner, solid.middle), right, down, color, None))
    lengths = [(math.hypot(*right), math.hypot(*down)) for _, _, _, _, right, down, _, _ in sides]
    cell = math.sqrt(sum(a * b for a, b in lengths) / FINE)
    near = max(CLOSE, math.sqrt(sum(a * b for (a, b), side in zip(lengths, sides) if side[2] == "top" and side[0] in close) / FINE))
    found, fine, coarse, parents, shapes = [], [], [], [], []
    start = many = 0
    for (thing, part, face, corner, right, down, color, pipe), (wide, high) in zip(sides, lengths):
        size = min(cell, near) if face == "top" and thing in close else cell
        small = [max(1, round(v / size)) for v in (wide, high)]                   # patches along its sides
        if pipe:
            small[0] = max(8, small[0])
        few = [max(1, round(v * size / (COARSE * cell))) for v in small]  # and those that bounce
        if pipe:
            few[0] = max(4, few[0])
        few = [min(a, b) for a, b in zip(few, small)]
        small = [b * max(1, round(a / b)) for a, b in zip(small, few)]            # whole patches in each of those
        (columns, rows), (few_columns, few_rows) = small, few
        make = (lambda r, c: _pipe(pipe, r, c)) if pipe else (lambda r, c: _grid(corner, right, down, r, c))  # noqa: B023
        fine.append(make(rows, columns))
        coarse.append(make(few_rows, few_columns))
        row, column = np.mgrid[0:rows, 0:columns]
        parents.append((many + row * few_rows // rows * few_columns + column * few_columns // columns).ravel())
        found.append(Surface(thing, part, face, rows, columns, tuple(map(float, corner)), tuple(map(float, right)), tuple(map(float, down)),
                             tuple(fine[-1]["front"][0].tolist()), color, start))
        shapes.append((few_rows, few_columns))
        start, many = start + rows * columns, many + few_rows * few_columns
    return found, np.concatenate(fine), np.concatenate(coarse), np.concatenate(parents), shapes


def area(patches):
    """Square metres of each patch."""
    return 4e-6 * np.linalg.norm(patches["across"], axis=1) * np.linalg.norm(patches["down"], axis=1)


def _solids(now):
    parts, names = room.solids(now), {t["id"]: i for i, t in enumerate(now["things"])}
    found = np.zeros(len(parts), SOLID)
    for k, part in zip(found, parts):
        turn = math.radians(part.angle)
        k["middle"], k["half"], k["c"], k["s"] = part.middle, np.array(part.size) / 2, math.cos(turn), math.sin(turn)
        k["ball"] = math.hypot(*part.size) / 2
        k["round"], k["thing"] = part.shape == "cylinder", names[part.thing]
    return found


# The kernel, in C or without a compiler in NumPy

@functools.lru_cache(maxsize=1)
def kernel():
    try:
        lib = ctypes.CDLL(str(native.build(sources=SOURCES)))
    except (native.EngineError, OSError):
        return Slow
    pointer, size, real = ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float
    lib.v4r_direct.argtypes = [pointer, size, pointer, size, pointer, size, pointer, real, real, ctypes.c_int32, pointer]
    lib.v4r_exchange.argtypes = [pointer, size, pointer, size, pointer, size, pointer]
    lib.v4r_frame.argtypes = [pointer, size, size, pointer, pointer]
    lib.v4r_direct.restype = lib.v4r_exchange.restype = lib.v4r_frame.restype = None
    return Fast(lib)


def _dense(*arrays):
    """The kernel gets addresses, so what it reads must lie there without gaps."""
    return [np.ascontiguousarray(a) for a in arrays]


class Fast:
    def __init__(self, lib):
        self.lib = lib

    def direct(self, patches, solids, points, aim, power, lumens, own):
        patches, solids, points, aim = _dense(patches, solids, np.asarray(points, "f4"), np.asarray(aim, "f4"))
        out = np.zeros(len(patches), "f4")
        self.lib.v4r_direct(patches.ctypes.data, len(patches), solids.ctypes.data, len(solids), points.ctypes.data, len(points),
                            aim.ctypes.data, power, lumens, own, out.ctypes.data)
        return out

    def exchange(self, to, source, solids):
        to, source, solids = _dense(to, source, solids)
        out = np.zeros((len(to), len(source)), "f4")
        self.lib.v4r_exchange(to.ctypes.data, len(to), source.ctypes.data, len(source), solids.ctypes.data, len(solids), out.ctypes.data)
        return out

    def frame(self, matrix, colors):
        matrix, colors = _dense(matrix, colors)
        out = np.empty((len(matrix), 3), "f4")
        self.lib.v4r_frame(matrix.ctypes.data, len(matrix), matrix.shape[2], colors.ctypes.data, out.ctypes.data)
        return out


QUARTERS = [(a, b) for b in (-.5, .5) for a in (-.5, .5)]


def _dot(a, b):
    return np.einsum("...i,...i", a, b)


def _open(solids, a, b, own=-1):
    """1 where nothing stands between the places a and b (n x 3), else 0."""
    free = np.ones(len(a))
    for k in solids:
        if k["thing"] == own:
            continue
        turn = np.array([[k["c"], -k["s"], 0], [k["s"], k["c"], 0], [0, 0, 1]], float)
        start, way = (a - k["middle"]) @ turn, (b - a) @ turn
        over = 1 / np.where(np.abs(way) > 1e-6, way, 1e-6)
        t = np.stack([(-k["half"] - start) * over, (k["half"] - start) * over])
        first, last = np.maximum(t.min(0).max(1), 0), np.minimum(t.max(0).min(1), 1)
        hit = first < last
        if k["round"]:
            p, d = start[:, :2] / k["half"][:2], way[:, :2] / k["half"][:2]
            near = np.minimum(last, np.maximum(first, -_dot(p, d) / np.maximum(_dot(d, d), 1e-30)))
            hit &= ((p + near[:, None] * d) ** 2).sum(1) < 1
        free[hit] = 0
    return free


class Slow:
    """The same in NumPy: some hundred times slower, and the test for the kernel."""
    @staticmethod
    def direct(patches, solids, points, aim, power, lumens, own):
        middle, across, down, front = (patches[name].astype(float) for name in ("middle", "across", "down", "front"))
        wide, high = np.linalg.norm(across, axis=1), np.linalg.norm(down, axis=1)
        size, total = np.maximum(wide, high), np.zeros(len(patches))

        def corner(x, y, h):
            return np.arctan(x * y / (h * np.sqrt(x * x + y * y + h * h)))
        for p in np.asarray(points, float):
            way = middle - p
            height = -_dot(way, front)
            lit = height >= .01
            near, h = _dot(way, way) <= 25 * size * size, np.maximum(height, .01)
            for a, b in QUARTERS:
                to = way + a * across + b * down
                d = np.sqrt(_dot(to, to))
                x, y, w, v = _dot(to, across) / wide, _dot(to, down) / high, wide / 2, high / 2
                part = np.where(near, (corner(x + w, y + v, h) - corner(x - w, y + v, h) - corner(x + w, y - v, h) + corner(x - w, y - v, h)) / (wide * high),
                                h / d ** 3)
                if power > 0:
                    part = part * np.maximum(to @ np.asarray(aim, float) / d, 0) ** power
                total += np.where(lit, part, 0) * _open(solids, np.broadcast_to(p, to.shape), p + to + OFF * front, own)
        return (total * 1e6 * lumens / len(points) / (4 * math.pi if power <= 0 else 2 * math.pi / (power + 1)) / 4).astype("f4")

    @staticmethod
    def exchange(to, source, solids):
        out = np.zeros((len(to), len(source)))
        corners = np.stack([source["middle"] + a * source["across"] + b * source["down"] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]).astype(float)
        looks = [source["middle"] + a * source["across"] + b * source["down"] + OFF * source["front"] for a, b in QUARTERS]
        for n, k in enumerate(to):
            for a, b in QUARTERS:
                place = (k["middle"] + a * k["across"] + b * k["down"] + OFF * k["front"]).astype(float)
                seen = _dot(place - source["middle"], source["front"]) > 0
                for m in np.flatnonzero(seen):
                    share = _polygon(corners[:, m] - place, k["front"].astype(float))
                    if share >= 1e-7:
                        ends = np.array([look[m] for look in looks], float)
                        out[n, m] += share * _open(solids, np.broadcast_to(place, ends.shape), ends).mean() / 4
        return out.astype("f4")

    @staticmethod
    def frame(matrix, colors):
        return np.einsum("ncl,cl->nc", matrix, colors)


def _polygon(points, front):
    kept = []
    for a, b in zip(points, np.roll(points, -1, 0)):
        u, v = a @ front, b @ front
        if u > 0:
            kept.append(a)
        if (u > 0) != (v > 0):
            kept.append(a + u / (u - v) * (b - a))
    total = 0.
    for a, b in zip(kept, kept[1:] + kept[:1]):
        turn = np.cross(a, b)
        length = np.linalg.norm(turn)
        if length > 1e-9:
            total += math.atan2(length, a @ b) * (turn @ front) / length
    return abs(total) / (2 * math.pi)


# From a room to its light

def _power(spread):
    """The exponent of the cosine that is one half at half of `spread` degrees; 0 for a light that shines all around."""
    return 0. if spread >= 180 else math.log(.5) / math.log(math.cos(math.radians(spread) / 2))


def _covered(patches, solids):
    """The share of each patch that no solid stands on or runs through."""
    free = np.zeros(len(patches), "f4")
    for a, b in QUARTERS:
        place = patches["middle"] + a * patches["across"] + b * patches["down"] + OFF * patches["front"]
        inside = np.zeros(len(patches), bool)
        for k in solids:
            x, y, z = (place - k["middle"]).T
            u, v = (x * k["c"] + y * k["s"]) / k["half"][0], (y * k["c"] - x * k["s"]) / k["half"][1]
            inside |= (np.abs(z) < k["half"][2]) & ((u * u + v * v < 1) if k["round"] else (np.abs(u) < 1) & (np.abs(v) < 1))
        free += ~inside / 4.
    return free


def _between(surfaces, coarse_shapes):
    """For every patch of the picture four coarse ones and their weights, to draw between them without steps."""
    places, weights, start = [], [], 0
    for one, (rows, columns) in zip(surfaces, coarse_shapes):
        ends = []
        for many, few in ((one.rows, rows), (one.columns, columns)):
            at = np.clip((np.arange(many) + .5) * few / many - .5, 0, few - 1)
            low = np.minimum(at.astype(int), max(0, few - 2))
            ends.append((low, np.minimum(low + 1, few - 1), at - low))
        (r0, r1, v), (c0, c1, u) = ends
        places.append(np.stack([(start + r[:, None] * columns + c).ravel() for r in (r0, r1) for c in (c0, c1)], 1))
        weights.append(np.stack([(a[:, None] * b).ravel() for a in (1 - v, v) for b in (1 - u, u)], 1))
        start += rows * columns
    return np.concatenate(places), np.concatenate(weights).astype("f4")


@dataclass
class _Picture:
    surfaces: list
    emitters: list
    cells: dict           # {device id: the frame cell of each light}, in the order of `emitters`
    sizes: dict           # {device id: cells in a frame}
    matrix: np.ndarray    # patches x 3 x emitters: lux at full brightness
    white: float
    bounced: bool


class RoomLight:
    """See above. The computation has a thread of its own, everything else is for the thread that draws.
    With wait=True arrange() returns when all is done."""
    def __init__(self, wait=False):
        self.version, self._shown, self._indirect = 0, _Picture([], [], {}, {}, np.zeros((0, 3, 0), "f4"), 1., True), None
        self._wait, self._job, self._news, self._drawn = wait, None, threading.Condition(), None
        self._pool = ThreadPoolExecutor(max(1, min(8, (os.cpu_count() or 2) // 2)))
        if not wait:
            threading.Thread(target=self._run, daemon=True).start()

    surfaces = property(lambda self: self._shown.surfaces)
    white = property(lambda self: self._shown.white)
    bounced = property(lambda self: self._shown.bounced)  # False while the bounces are still those from before the last move

    def arrange(self, data, devices):
        """Take over where everything is. Without a room there are no surfaces."""
        job = copy.deepcopy({key: data[key] for key in ("desk", "rooms")}) if room.now(data) else None, list(devices)
        if self._wait:
            self._compute(job)
            return
        with self._news:
            self._job = job
            self._news.notify()

    def _run(self):
        while True:
            with self._news:
                self._news.wait_for(lambda: self._job is not None)
                job, self._job = self._job, None
            self._compute(job)

    def _show(self, picture):
        self._shown, self.version = picture, self.version + 1

    def _compute(self, job):
        data, known = job
        if not data:
            self._show(_Picture([], [], {}, {}, np.zeros((0, 3, 0), "f4"), 1., True))
            return
        now, emitters, devices = room.now(data), room.emitters(data, known), {d.id: d for d in known}
        names, close = {t["id"]: i for i, t in enumerate(now["things"])}, {e.owner for e in emitters}
        found, fine, coarse, parents, shapes = surfaces(now, close)
        solids = _solids(now)
        cells = {}
        for e in emitters:
            leds, columns = devices[e.device].leds, devices[e.device].columns
            cells.setdefault(e.device, []).append([leds[i].row * columns + leds[i].column for i in e.lights])
        lamps = {t["id"] for t in now["things"] if t.get("device")}  # a lamp doesn't shade itself

        def column(e):
            return kernel().direct(fine, solids, e.points, e.aim, _power(e.spread), e.lumens, names[e.owner] if e.owner in lamps else -1)
        kernel()  # once, before the threads: each would build it
        direct = np.stack(list(self._pool.map(column, emitters)), 1) if emitters else np.zeros((len(fine), 0), "f4")
        places, weights = _between(found, shapes)
        shape = [(s.thing, s.part, s.face, s.rows, s.columns) for s in found], [(e.device, e.lights) for e in emitters]

        def picture(indirect, bounced):
            matrix = np.repeat(direct[:, None, :], 3, 1)
            if indirect is not None:
                for k in range(4):
                    matrix += weights[:, k, None, None] * indirect[places[:, k]]
            lit = matrix.sum(2).mean(1)
            return _Picture(found, emitters, cells, {id: devices[id].rows * devices[id].columns for id in cells}, matrix, float(np.percentile(lit, 90)) or 1. if len(lit) else 1., bounced)
        old = self._indirect[1] if self._indirect and self._indirect[0] == shape else None
        if not self._wait:
            self._show(picture(old, False))
            if self._job is not None:  # it moved on
                return
        self._indirect = shape, self._bounce(direct, found, fine, coarse, parents, solids)
        self._show(picture(self._indirect[1], True))

    def _bounce(self, direct, found, fine, coarse, parents, solids):
        """What arrives at each coarse patch by way of others, coarse patches x 3 x emitters."""
        size = area(fine) * _covered(fine, solids)
        order = np.argsort(parents, kind="stable")
        starts = np.flatnonzero(np.diff(parents[order], prepend=-1))
        total = np.add.reduceat((direct * area(fine)[:, None])[order], starts)
        first = total / np.maximum(np.add.reduceat(size[order], starts), 1e-12)[:, None]
        parts = np.array_split(np.arange(len(coarse)), max(1, len(coarse) // 16))
        share = np.concatenate(list(self._pool.map(lambda part: kernel().exchange(coarse[part], coarse, solids), parts)))
        # The room is closed, so whatever a patch looks at is a patch, and its shares add up to 1 but for the few rays that were looked at.
        seen = share.sum(1)
        share /= np.where(seen > 1e-3, seen, 1)[:, None]
        colors = np.empty((len(coarse), 3), "f4")
        colors[parents] = np.repeat([one.color for one in found], [one.rows * one.columns for one in found], 0)
        result = np.empty((len(coarse), 3, direct.shape[1]), "f4")
        for c in range(3):
            one = arriving = share @ (colors[:, c, None] * first)
            while one.max(initial=0) > 1e-4 * arriving.max(initial=0):  # one bounce after the other, until they no longer count
                one = share @ (colors[:, c, None] * one)
                arriving = arriving + one
            result[:, c] = arriving
        return result

    def frame(self, frames):
        """[(surface, lux)] for the colors in `frames`, {device id: rows x columns x 3 bytes}. A device without a frame is dark."""
        shown = self._shown
        colors = np.zeros((3, len(shown.emitters)), "f4")
        at = 0
        for device, groups in shown.cells.items():
            if frames.get(device):
                light = LIGHT[np.frombuffer(frames[device], np.uint8).reshape(-1, 3)]
                for i, cells in enumerate(groups):
                    colors[:, at + i] = light[cells].mean(0)
            at += len(groups)
        if not self._drawn or self._drawn[0] is not shown or not np.array_equal(self._drawn[1], colors):
            lux = kernel().frame(shown.matrix, colors)
            self._drawn = shown, colors, [(s, lux[s.start:s.start + s.rows * s.columns].reshape(s.rows, s.columns, 3)) for s in shown.surfaces]
        return self._drawn[2]

    def match(self, wanted, level=.5):
        """The nearest that the lights can bring some surfaces to these colors: (frames, reached, error).

        wanted: {one of room.SURFACES or the id of a thing: 0xRRGGBB}, as an eye sees it there. `level` is how bright, of
        what the surface gets on average with everything white. `frames` are for frame() and for the devices. `reached` is the mean
        color of each surface then, on the same scale as `wanted`, and `error` the root mean square of what is missing or
        too much anywhere on them, as a share of what was wanted: 0 is perfect, 1 no better than darkness."""
        shown, rows, goals, weights, faces = self._shown, [], [], [], {}
        for one in shown.surfaces:
            name = one.thing or one.face
            if name in wanted and shown.emitters:
                seen = shown.matrix[one.start:one.start + one.rows * one.columns].astype(float) * np.array(one.color)[:, None]
                scale = level * seen.sum(2).mean() or 1.
                size = math.dist((0, 0, 0), one.right) * math.dist((0, 0, 0), one.down) / len(seen)
                rows.append(seen / scale)
                goals.append(np.broadcast_to(linear(wanted[name]), (len(seen), 3)))
                weights.append(np.full(len(seen), size))
                faces.setdefault(name, []).append((seen / scale, size))
        if not rows:
            return {}, {}, 1.
        matrix, goal, weight = np.concatenate(rows), np.concatenate(goals), np.concatenate(weights)
        colors = np.stack([_nearest(matrix[:, c], goal[:, c], weight) for c in range(3)])
        missing = (weight[:, None] * (np.einsum("ncl,cl->nc", matrix, colors) - goal) ** 2).sum()
        whole = (weight[:, None] * goal ** 2).sum()
        reached = {}
        for name, parts in faces.items():
            mean = sum(size * np.einsum("ncl,cl->c", part, colors) for part, size in parts) / sum(size * len(part) for part, size in parts)
            reached[name] = int.from_bytes(_value(mean).tolist(), "big")
        frames, at, values = {}, 0, _value(colors.T)
        for device, groups in shown.cells.items():
            frame = np.zeros((shown.sizes[device], 3), np.uint8)
            for i, cells in enumerate(groups):
                frame[cells] = values[at + i]
            frames[device] = frame.tobytes()
            at += len(groups)
        return frames, reached, math.sqrt(missing / whole) if whole else math.sqrt(missing)


def _value(light):
    """The color values, 0 to 255, that give this light: linear() the other way round."""
    return (np.clip(light, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)


def _nearest(matrix, goal, weight, steps=3000):
    """0 <= x <= 1 with the least weighted square of matrix x - goal. A lamp that hardly matters for it stays dark."""
    square, toward = matrix.T @ (matrix * weight[:, None]), matrix.T @ (goal * weight)
    square += np.eye(len(square)) * 1e-4 * (square.diagonal().max() or 1)
    pace, x, ahead, t = 1 / np.linalg.norm(square, 2), np.zeros(len(toward)), np.zeros(len(toward)), 1.
    for _ in range(steps):  # downhill with momentum (Beck and Teboulle 2009), and back into the box
        new = np.clip(ahead - pace * (square @ ahead - toward), 0, 1)
        step = new - x
        if (ahead - new) @ step > 0:  # it overshot: start again from here (O'Donoghue and Candes 2015)
            t = 1.
        t, last = (1 + math.sqrt(1 + 4 * t * t)) / 2, t
        ahead, x = new + (last - 1) / t * step, new
        if step @ step < 1e-12:
            break
    return x
