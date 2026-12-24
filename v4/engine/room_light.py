"""How the lights fill the room: what every wall, piece of furniture and floor gets, for the 3D picture.

    light = RoomLight()
    light.arrange(data, devices)            looks.json data and the devices, again whenever something moves. Returns at once
    if light.version != seen: ...           a new picture is ready, take light.surfaces again
    for surface, lux in light.frame(frames): ...    frames: {device id: bytes}, as the service sends them

Call gc.collect() and gc.freeze() once when the window is built. While something is dragged Python otherwise looks through all
objects of the program for garbage about once a second, and nothing is drawn for 10 ms or more.

Each surface is a grid of patches, and `lux` is its rows x columns x 3 of float32: the light that arrives, linear, in
lux for the assumed lumens. What an eye sees there is lux x surface.color; exposure and tone mapping belong to the window,
and `light.white` is the light on a usual lit place with every lamp white, to set the exposure by.

The other way round, light.match({"back": 0xFF8000}) finds the colors of all lamps that bring the back wall nearest to
that color.

First comes the direct light, with shadows, and once nothing has moved for a moment what the walls and things pass on to each other. For that each
light gets a column that says what it alone gives to each patch at full brightness; a frame is these columns times the
colors of the moment. So changing colors costs next to nothing, and moving something a new computation, of what the move
can have changed: see v4r_direct in room_light.c.
(Precomputed light transport; see Ng, Ramamoorthi and Hanrahan 2003 and Hasan, Pellacini and Bala 2006. The code is ours.)

Physics: inverse square, cosine, shadows, the solid angle of near patches, any number of bounces between matt surfaces of the
colors in room.py. Assumed or left out: lumens of most devices and how they spread their light, that no surface is shiny,
that light through a lampshade or past a device's own body is not weakened, no daylight.
"""
import contextlib
import copy
import ctypes
import functools
import logging
import math
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np

from ..core import desk, room
from . import native

SOURCES = [native.NATIVE / "room_light.c"]
FINE, COARSE = 12000, 4       # patches to aim for in all; patches of the picture in one that bounces, each way
CLOSE = 30.                   # mm: patches of what lights stand on
PARTS = 128                   # as in room_light.c: a piece of a line is taken as so many points at most
PATCH = np.dtype([("middle", "f4", 3), ("across", "f4", 3), ("down", "f4", 3), ("front", "f4", 3)])
SOLID = np.dtype([("middle", "f4", 3), ("half", "f4", 3), ("c", "f4"), ("s", "f4"), ("ball", "f4"), ("round", "i4"), ("thing", "i4")])
LIGHTS = np.dtype([("aim", "f4", 3), ("power", "f4"), ("lumens", "f4"), ("own", "i4"), ("first", "i4"), ("points", "i4"), ("fresh", "i4")])
OFF = .5                      # as in room_light.c
THREADS = max(1, min(16, (os.cpu_count() or 2) // 2))
STILL = .1                    # seconds without a move before the bounces are computed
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


_surface = functools.lru_cache(maxsize=2048)(Surface)  # most stay as they are; new ones each time make the garbage collector stop all for 10 ms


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


@functools.lru_cache(maxsize=512)
def _middles(rows, columns):
    """How far along the sides of a rectangle its patches lie, 0 to 1."""
    v, u = (g.reshape(-1, 1) for g in np.mgrid[0:rows, 0:columns] + .5)
    return u / columns, v / rows


def _grid(corner, right, down, rows, columns):
    """The patches of a flat rectangle, row by row."""
    (a, b, c), (d, e, f), (u, v) = right, down, _middles(rows, columns)
    front = b * f - c * e, c * d - a * f, a * e - b * d
    size = math.hypot(*front)
    found = np.empty((rows * columns, 12), "f4")
    found[:, :3] = u * np.array(right, float) + v * np.array(down, float) + corner
    found[:, 3:] = [*(p / columns / 2 for p in right), *(p / rows / 2 for p in down), *(p / size for p in front)]
    return found.view(PATCH)[:, 0]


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


@functools.lru_cache(maxsize=2048)
def _faces(solid, lies):
    """(face, corner, right, down, its lengths, the solid if round) of each face of a part. `lies`: on the floor, so nothing is below it."""
    half, found = np.array(solid.size) / 2, []
    for face, *lines in BOX:
        if face == "bottom" and lies:
            continue
        if solid.shape == "cylinder" and face not in ("top", "bottom"):
            if face == "front":
                around = math.pi * (half[0] + half[1])
                found.append(("side", (0., 0., 0.), (0., around, 0.), (0., 0., -solid.size[2]), (around, solid.size[2]), solid))
            continue
        corner, right, down = ((*room.turned(*(v * half)[:2], solid.angle), (v * half)[2]) for v in np.array(lines, float))
        found.append((face, *(tuple(map(float, v)) for v in (np.add(corner, solid.middle), right, down)), (math.hypot(*right), math.hypot(*down)), None))
    return found


@functools.lru_cache(maxsize=8192)
def _patches(corner, right, down, pipe, rows, columns):
    """The patches of one face. What didn't move keeps its own, as making them all takes longer than lighting them."""
    return _pipe(pipe, rows, columns) if pipe else _grid(corner, right, down, rows, columns)


@functools.lru_cache(maxsize=4)
def _joins(shapes):
    """For ((rows, columns, coarse rows, coarse columns), ...) of the faces: which coarse patch each patch lies in, and four coarse
    ones with their weights, to draw between them without steps."""
    parents, places, weights, start = [], [], [], 0
    for rows, columns, few_rows, few_columns in shapes:
        row, column = np.mgrid[0:rows, 0:columns]
        parents.append((start + row * few_rows // rows * few_columns + column * few_columns // columns).ravel())
        ends = []
        for many, few in ((rows, few_rows), (columns, few_columns)):
            at = np.clip((np.arange(many) + .5) * few / many - .5, 0, few - 1)
            low = np.minimum(at.astype(int), max(0, few - 2))
            ends.append((low, np.minimum(low + 1, few - 1), at - low))
        (r0, r1, v), (c0, c1, u) = ends
        places.append(np.stack([(start + r[:, None] * few_columns + c).ravel() for r in (r0, r1) for c in (c0, c1)], 1))
        weights.append(np.stack([(a[:, None] * b).ravel() for a in (1 - v, v) for b in (1 - u, u)], 1))
        start += few_rows * few_columns
    return np.concatenate(parents), np.concatenate(places), np.concatenate(weights).astype("f4")


def surfaces(now, close=()):
    """([Surface, ...], patches, coarse patches, rows and columns of each surface in both, as _joins() takes them).

    `close` are the things that lights stand on or hang from. They get finer patches, for the glow around a keyboard and below a strip."""
    sides = []  # thing, part, face, corner, right, down, lengths, solid if round, color
    half = np.array([now["width"], now["depth"], now["height"]]) / 2
    for face, *lines in ROOM:
        corner, right, down = (tuple((v * half + (0, 0, half[2] * (not i))).tolist()) for i, v in enumerate(np.array(lines, float)))
        sides.append(("", 0, face, corner, right, down, (math.hypot(*right), math.hypot(*down)), None, paint(**now["surfaces"][face])))
    for solid in room.solids(now):
        color = tuple(min(.95, c) for c in linear(solid.color))
        sides += [(solid.thing, solid.part, *face, color) for face in _faces(solid, solid.middle[2] - solid.size[2] / 2 < 1)]
    cell = math.sqrt(sum(math.prod(side[6]) for side in sides) / FINE)
    close = set(close) - {t["id"] for t in now["things"] if t.get("device")}  # but not the lamps themselves
    near = max(CLOSE, math.sqrt(sum(math.prod(side[6]) for side in sides if side[0] in close) / FINE))
    found, fine, coarse, shapes, start = [], [], [], [], 0
    for thing, part, face, corner, right, down, (wide, high), pipe, color in sides:
        size = min(cell, near) if thing in close else cell
        small = [max(1, round(v / size)) for v in (wide, high)]                   # patches along its sides
        if pipe:
            small[0] = max(8, small[0])
        few = [max(1, round(v * size / (COARSE * cell))) for v in small]  # and those that bounce
        if pipe:
            few[0] = max(4, few[0])
        few = [min(a, b) for a, b in zip(few, small)]
        small = [b * max(1, round(a / b)) for a, b in zip(small, few)]            # whole patches in each of those
        (columns, rows), (few_columns, few_rows) = small, few
        fine.append(_patches(corner, right, down, pipe, rows, columns))
        coarse.append(_patches(corner, right, down, pipe, few_rows, few_columns))
        found.append(_surface(thing, part, face, rows, columns, corner, right, down, tuple(fine[-1]["front"][0].tolist()), color, start))
        shapes.append((rows, columns, few_rows, few_columns))
        start += rows * columns
    return found, _joined(fine), _joined(coarse), tuple(shapes)


def area(patches):
    """Square metres of each patch."""
    return 4e-6 * np.linalg.norm(patches["across"], axis=1) * np.linalg.norm(patches["down"], axis=1)


def lights(given):
    """(LIGHTS, points) for the kernel, from [(points, aim, power, lumens, own), ...]. Points are (x, y, z), or pieces as in room.Emitter."""
    found, first = np.zeros(len(given), LIGHTS), 0
    for one, (points, aim, power, lumens, own) in zip(found, given):
        one["aim"], one["power"], one["lumens"], one["own"], one["first"], one["points"], one["fresh"] = aim, power, lumens, own, first, len(points), 1
        first += len(points)
    return found, np.array([(*p, 1 / len(points), 0, 0, 0)[:7] for points, *_ in given for p in points], "f4").reshape(-1, 7)


def _plain(records):
    """Their bytes, a row for each, to compare them all at once."""
    return records.view(np.uint32).reshape(len(records), records.itemsize // 4)


def _joined(records):
    """np.concatenate for records of 4-byte fields; NumPy does it field by field, a hundred times slower."""
    return np.concatenate([_plain(one) for one in records]).view(records[0].dtype)[:, 0]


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

_one_at_a_time = threading.Lock()


def kernel():
    with _one_at_a_time:  # or every thread that asks before it is there compiles its own
        return _kernel()


@functools.lru_cache(maxsize=1)
def _kernel():
    try:
        path = str(native.build(sources=SOURCES))
        # A frame takes less time than getting Python's lock back from a busy thread, so it keeps it.
        lib, short = ctypes.CDLL(path), ctypes.PyDLL(path)
    except (native.EngineError, OSError):
        return Slow
    pointer, size = ctypes.c_void_p, ctypes.c_size_t
    lib.v4r_direct.argtypes = [pointer, size, pointer, size, pointer, size, pointer, pointer, size, pointer, pointer, pointer]
    lib.v4r_exchange.argtypes = [pointer, size, pointer, size, pointer, size, pointer]
    short.v4r_frame.argtypes = [pointer, size, size, pointer, pointer]
    lib.v4r_direct.restype = lib.v4r_exchange.restype = short.v4r_frame.restype = None
    return Fast(lib, short)


def _dense(*arrays):
    """The kernel gets addresses, so what it reads must lie there without gaps."""
    return [np.ascontiguousarray(a) for a in arrays]


class Fast:
    def __init__(self, lib, short):
        self.lib, self.short = lib, short

    def direct(self, patches, solids, lights, points, out, moved=None, stale=None, pool=None):
        """Write the lux of each light on each patch into `out`, patches x lights. With `stale` (a byte for each patch), `moved` (solids as they
        were and are) and "fresh" in the lights only what these can have changed; the rest of `out` stays. All threads of a `pool` work on it."""
        patches, solids, lights, points = _dense(patches, solids, lights, points)
        assert out.flags.c_contiguous and out.shape == (len(patches), len(lights)) and out.dtype == np.float32
        moved = solids[:0] if moved is None else _dense(moved)[0]
        taken = ctypes.c_size_t(0)
        work = functools.partial(self.lib.v4r_direct, patches.ctypes.data, len(patches), solids.ctypes.data, len(solids), moved.ctypes.data, len(moved),
                                 None if stale is None else stale.ctypes.data, lights.ctypes.data, len(lights), points.ctypes.data, out.ctypes.data,
                                 ctypes.addressof(taken))
        # Each thread gets one call and not a slice after the other: whoever draws waits for Python's lock whenever they come back for more.
        busy = []
        try:
            for _ in range(THREADS if pool else 0):
                busy.append(pool.submit(work))
            work()
        finally:  # not before the last one is done with the arrays
            for one in busy:
                one.result()

    def exchange(self, to, source, solids):
        to, source, solids = _dense(to, source, solids)
        out = np.zeros((len(to), len(source)), "f4")
        self.lib.v4r_exchange(to.ctypes.data, len(to), source.ctypes.data, len(source), solids.ctypes.data, len(solids), out.ctypes.data)
        return out

    def frame(self, matrix, colors):
        matrix, colors = _dense(matrix, colors)
        out = np.empty((len(matrix), 3), "f4")
        self.short.v4r_frame(matrix.ctypes.data, len(matrix), matrix.shape[2], colors.ctypes.data, out.ctypes.data)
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
    def direct(patches, solids, lights, points, out, moved=None, stale=None, pool=None):  # all of it, whatever moved
        for one, column in zip(lights, out.T):
            here = points[one["first"]:one["first"] + one["points"]]
            column[:] = Slow._direct(patches, solids, here, one["aim"], one["power"], one["lumens"], one["own"])

    @staticmethod
    def _direct(patches, solids, points, aim, power, lumens, own):
        middle, across, down, front = (patches[name].astype(float) for name in ("middle", "across", "down", "front"))
        wide, high = np.linalg.norm(across, axis=1), np.linalg.norm(down, axis=1)
        size, total, aim = np.maximum(wide, high), np.zeros(len(patches)), np.asarray(aim, float)

        def corner(x, y, h):
            return np.arctan(x * y / (h * np.sqrt(x * x + y * y + h * h)))

        def matt(corners):
            """pi times _polygon() for many at once: a light that shines as a matt surface."""
            sides, cut = [], [np.zeros_like(middle[:len(corners[0])]), np.zeros_like(middle[:len(corners[0])])]
            for a, b in zip(corners, [*corners[1:], corners[0]]):
                start, end = a @ aim, b @ aim
                cross = a + (b - a) * (start / np.where((start > 0) != (end > 0), start - end, 1))[:, None]
                for n, which in enumerate(((start > 0) & (end <= 0), (start <= 0) & (end > 0))):
                    cut[n][which] = cross[which]
                sides.append((np.where(start[:, None] > 0, a, cut[1]), np.where(end[:, None] > 0, b, cut[0]), (start > 0) | (end > 0)))
            total = 0
            for a, b, there in (*sides, (*cut, True)):
                normal = np.cross(a, b)
                length = np.sqrt(_dot(normal, normal))
                total = total + np.where(there, np.arctan2(length, _dot(a, b)) * (normal @ aim) / np.maximum(length, 1e-30), 0)
            return np.abs(total) / 2

        def point(p, here):
            """What one point gives to the patches in `here`."""
            way, x_, y_, w, v = middle[here] - p, across[here], down[here], wide[here] / 2, high[here] / 2
            height = -_dot(way, front[here])
            near, h, found = _dot(way, way) <= 25 * size[here] ** 2, np.maximum(height, .01), np.zeros(len(way))
            for a, b in QUARTERS:
                to = way + a * x_ + b * y_
                d = np.sqrt(_dot(to, to))
                x, y = _dot(to, x_) / (2 * w), _dot(to, y_) / (2 * v)
                part, far, k = (corner(x + w, y + v, h) - corner(x - w, y + v, h) - corner(x + w, y - v, h) + corner(x - w, y - v, h)) / (4 * w * v), h / d ** 3, near & (height >= .01)
                if power > 0:
                    straight = matt([to[k] + m * x_[k] + n * y_[k] for m, n in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))]) / (4 * w * v)[k]
                    part[k], far = part[k] * (straight / np.maximum(part[k], 1e-30)) ** power, far * np.maximum(to @ aim / d, 0) ** power
                part = np.where(near, part, far)
                found += np.where(height >= .01, part, 0) * _open(solids, np.broadcast_to(p, to.shape), p + to + OFF * front[here], own)
            return found
        for *p, share, a, b, c in lights([(points, aim, power, lumens, own)])[1].astype(float):
            p, line = np.array(p), np.array([a, b, c])
            parts = Slow._parts(middle - p, front, size, line)
            for many in np.unique(parts):
                here = np.flatnonzero(parts == many)
                for j in range(many):
                    total[here] += share / many * point(p + ((2 * j + 1) / many - 1) * line, here)
        return (total * 1e6 * lumens / (4 * math.pi if power <= 0 else 2 * math.pi / (power + 1)) / 4).astype("f4")

    @staticmethod
    def _parts(way, front, size, line):
        """As parts() in room_light.c."""
        long, parts = math.hypot(*line), np.ones(len(way), int)
        if long > 0:
            off = way - np.clip(way @ line / long ** 2, -1, 1)[:, None] * line
            gap = np.maximum(np.maximum(np.sqrt(_dot(off, off)) - 1.5 * size, np.abs(_dot(way, front)) - np.abs(front @ line)) * .4, size / 8)
            while (more := (parts < PARTS) & (2 * long > gap * parts)).any():
                parts[more] *= 2
        return parts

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


def _behind():
    """This thread leaves the processor to the one that draws, which otherwise waits up to 20 ms for it on a busy computer."""
    if sys.platform == "linux":  # elsewhere it would be for the whole program
        with contextlib.suppress(OSError):
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)


@dataclass
class _Picture:
    surfaces: list
    emitters: list
    cells: dict           # {device id: the frame cell of each light}, in the order of `emitters`
    sizes: dict           # {device id: cells in a frame}
    matrix: np.ndarray    # patches x 3 x emitters: lux at full brightness
    white: float
    bounced: bool
    job: int              # the number of the call of arrange() that it shows


@dataclass
class _Last:
    """What the direct light was computed from, to see what a move changes."""
    fine: np.ndarray
    solids: np.ndarray
    lights: np.ndarray
    points: np.ndarray


class RoomLight:
    """See above. The computation has a thread of its own, everything else is for the thread that draws.
    With wait=True arrange() returns when all is done."""
    def __init__(self, wait=False):
        self._shown, self.version = _Picture([], [], {}, {}, np.zeros((0, 3, 0), "f4"), 1., True, 0), 0
        self._wait, self._job, self._asked, self._news, self._drawn = wait, None, 0, threading.Condition(), None
        self.direct, self._last, self._emitters, self._desk, self._indirect = np.zeros((0, 0), "f4"), None, (None, []), (None, {}), None
        self._pool = ThreadPoolExecutor(THREADS, initializer=_behind)
        if not wait:
            threading.Thread(target=self._run, daemon=True).start()

    surfaces = property(lambda self: self._shown.surfaces)
    white = property(lambda self: self._shown.white)
    # False while the picture, or only its bounces, is still that from before the last move
    bounced = property(lambda self: self._shown.bounced and self._shown.job == self._asked)

    def arrange(self, data, devices):
        """Take over where everything is. Without a room there are no surfaces."""
        self._asked += 1
        job = self._asked, copy.deepcopy({key: data[key] for key in ("desk", "rooms")}) if room.now(data) else None, list(devices)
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
            try:
                self._compute(job)
            except Exception as error:  # the next move gets another chance; a thread that ended would leave the light as it is for good
                if "shutdown" in str(error):  # of the pool, as the program ends
                    return
                logging.exception("The light of the room could not be computed")

    def _show(self, picture):
        self._shown, self.version = picture, self.version + 1

    def _compute(self, job):
        number, data, known = job
        if not data:
            self._show(_Picture([], [], {}, {}, np.zeros((0, 3, 0), "f4"), 1., True, number))
            return
        now, devices = room.now(data), {d.id: d for d in known}
        names, at = {t["id"]: i for i, t in enumerate(now["things"])}, room.world(now)
        # Where the lights are takes a while to find out, and changes only with the desks and lamps.
        cause = data["desk"], known, now["lumens"], [(t, at[t["id"]]) for t in now["things"] if t.get("device") or t["kind"] == "desk"]
        if self._emitters[0] != cause:
            if self._desk[0] != (data["desk"], known):
                full = copy.deepcopy(data["desk"])  # or a free place on it is looked for each time, for every lamp in the room
                desk.fill(full["arrangements"][full["current"]], known)
                self._desk = (data["desk"], known), full
            self._emitters = cause, room.emitters({**data, "desk": self._desk[1]}, known)
        emitters = self._emitters[1]
        found, fine, coarse, shapes = surfaces(now, {e.owner for e in emitters})
        solids = _solids(now)
        cells = {}
        for e in emitters:
            leds, columns = devices[e.device].leds, devices[e.device].columns
            cells.setdefault(e.device, []).append([leds[i].row * columns + leds[i].column for i in e.lights])
        lamps = {t["id"] for t in now["things"] if t.get("device")}  # a lamp doesn't shade itself
        given = lights([(e.points, e.aim, _power(e.spread), e.lumens, names[e.owner] if e.owner in lamps else -1) for e in emitters])
        self._light(fine, solids, *given)
        key = [(s.thing, s.part, s.face, s.rows, s.columns) for s in found], [(e.device, e.lights) for e in emitters]

        def show(bounced):
            matrix = self.direct[:, None, :] + (self._indirect[1] if self._indirect and self._indirect[0] == key else np.zeros((1, 3, 1), "f4"))
            lit = kernel().frame(matrix, np.ones((3, len(emitters)), "f4")).mean(1)
            self._show(_Picture(found, emitters, cells, {id: devices[id].rows * devices[id].columns for id in cells}, matrix,
                                float(np.percentile(lit, 90)) or 1. if len(lit) else 1., bounced, number))
        if not self._wait:
            show(False)
            with self._news:
                if self._news.wait_for(lambda: self._job is not None, STILL):  # it moves on
                    return
        parents, places, weights = _joins(shapes)
        bounced = self._bounce(found, fine, coarse, parents, solids)
        if bounced is not None:
            self._indirect = key, sum(weights[:, k, None, None] * bounced[places[:, k]] for k in range(4))
            show(True)

    def _light(self, fine, solids, lights, points):
        """Bring self.direct up to date."""
        last, self._last = self._last, None  # if this fails halfway, all is computed the next time
        moved = stale = None
        if last and len(last.fine) == len(fine) and len(last.solids) == len(solids) and len(last.lights) == len(lights):
            stale = (_plain(fine) != _plain(last.fine)).any(1).astype(np.uint8)
            other = (_plain(solids) != _plain(last.solids)).any(1)
            moved = _joined([last.solids[other], solids[other]])
            for one, before in zip(lights, last.lights):
                here, there = (p[k["first"]:k["first"] + k["points"]] for p, k in ((points, one), (last.points, before)))
                one["fresh"] = any(one[name].tobytes() != before[name].tobytes() for name in ("aim", "power", "lumens", "own")) or not np.array_equal(here, there)
        else:
            self.direct = np.empty((len(fine), len(lights)), "f4")
        if len(lights) and (stale is None or stale.any() or len(moved) or lights["fresh"].any()):
            kernel().direct(fine, solids, lights, points, self.direct, moved, stale, self._pool)
        self._last = _Last(fine, solids, lights, points)

    def _bounce(self, found, fine, coarse, parents, solids):
        """What arrives at each coarse patch by way of others, coarse patches x 3 x emitters. None if something moves meanwhile."""
        size = area(fine) * _covered(fine, solids)
        order = np.argsort(parents, kind="stable")
        starts = np.flatnonzero(np.diff(parents[order], prepend=-1))
        total = np.add.reduceat((self.direct * area(fine)[:, None])[order], starts)
        first = total / np.maximum(np.add.reduceat(size[order], starts), 1e-12)[:, None]
        parts = np.array_split(np.arange(len(coarse)), max(1, len(coarse) // 16))
        share = list(self._pool.map(lambda part: None if self._job else kernel().exchange(coarse[part], coarse, solids), parts))
        if any(one is None for one in share):
            return None
        share = np.concatenate(share)
        # The room is closed, so whatever a patch looks at is a patch, and its shares add up to 1 but for the few rays that were looked at.
        seen = share.sum(1)
        share /= np.where(seen > 1e-3, seen, 1)[:, None]
        colors = np.empty((len(coarse), 3), "f4")
        colors[parents] = np.repeat([one.color for one in found], [one.rows * one.columns for one in found], 0)
        result = np.empty((len(coarse), 3, first.shape[1]), "f4")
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
        if not shown.surfaces:
            return []
        colors = np.zeros((3, len(shown.emitters)), "f4")
        at = 0
        for device, groups in shown.cells.items():
            if frames.get(device):
                light = LIGHT[np.frombuffer(frames[device], np.uint8).reshape(-1, 3)]
                many = [len(cells) for cells in groups]
                each = light[[cell for cells in groups for cell in cells]]
                colors[:, at:at + len(groups)] = (np.add.reduceat(each, np.cumsum([0, *many[:-1]])) / np.array(many, "f4")[:, None]).T
            at += len(groups)
        if not self._drawn or self._drawn[0] is not shown or not np.array_equal(self._drawn[1], colors):
            lux = kernel().frame(shown.matrix, colors)
            self._drawn = shown, colors, [(s, lux[s.start:s.start + s.rows * s.columns].reshape(s.rows, s.columns, 3)) for s in shown.surfaces]
        return self._drawn[2]

    def match(self, wanted, level=.5, devices=None):
        """The nearest that the lights can bring some surfaces to these colors: (frames, reached, error).

        wanted: {one of room.SURFACES or the id of a thing: 0xRRGGBB}, as an eye sees it there. `level` is how bright, of
        what the surface gets on average with everything white. `frames` are for frame() and for the devices. `reached` is the mean
        color of each surface then, on the same scale as `wanted`, and `error` the root mean square of what is missing or
        too much anywhere on them, as a share of what was wanted: 0 is perfect, 1 no better than darkness.
        `devices` are the ids of those that may be used, None is all; the others count as dark."""
        shown, rows, goals, weights, faces = self._shown, [], [], [], {}
        used = np.array([devices is None or e.device in devices for e in shown.emitters], bool)
        for one in shown.surfaces:
            name = one.thing or one.face
            if name in wanted and used.any():
                seen = shown.matrix[one.start:one.start + one.rows * one.columns].astype(float) * np.array(one.color)[:, None] * used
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
            if used[at]:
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
