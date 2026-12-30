"""What each light shows of a screen: where the screens stand, which part of the picture each light continues, and how that changes over time.

    stands = placed(data, monitors, 0)             [(Stand, number of the monitor), ...]
    table = Table(stand, points, reach, wall, columns, rows)      once for a layout: which cells of the small picture each light takes, and how much of each
    calm = Calm(.3);  calm.step(light, now)        what they show now: cuts at once, small changes slowly

The picture comes as a small raster of cells with the mean light of each (native/engine.c, v4e_cells). A light takes a weighted mean of cells, so all the
geometry is worked out once and a picture costs a few thousand multiplications: see docs/dev/SCREEN.md for what was compared and measured.

Everything is in mm from the middle of the desk's top, as room.lifted() has it: x right, y toward the user, z up.
"""
import math
from dataclasses import dataclass

import numpy as np

from . import desk, room

SIDE = 3                    # pixels of the small picture in a cell, each way
USUAL = 597., 336.          # mm of a picture whose monitor does not say: 27 inches and 16:9
RAISED, BACK, GAP = 110., 100., 20.  # mm from the desk to the picture, from the back of the desk to a monitor and between two, as desk.py has them for a strip behind one
AROUND = 40.                # mm beyond its outline that still count as behind a monitor
BEHIND = -400., 60.         # mm from the plane of the picture to such a light, negative: away from the user
FADES = .25                 # a light elsewhere shows a mean this much wider for each mm that it is away from the picture
FINEST = 8.                 # mm: the sharpest that a light looks
BLACK, BARS = .002, (.03, .4)  # light of a cell that counts as black, and the least and most of the height or width that is a bar
SETTLES = 1.                # seconds that new bars must stay the same


@dataclass(frozen=True)
class Stand:
    """The picture of a monitor: the middle of its lower edge, where it looks (0: to the user, clockwise from above), its size, and the light that is
    fixed to its back, "" if none is known."""
    x: float
    y: float
    z: float
    angle: float
    width: float
    height: float
    light: str = ""

    def seen(self, points):
        """(across from its middle, up from its lower edge, in front of it) of points (x, y, z)."""
        points = np.asarray(points, float).reshape(-1, 3) - (self.x, self.y, self.z)
        c, s = math.cos(math.radians(self.angle)), math.sin(math.radians(self.angle))
        return points[:, 0] * c + points[:, 1] * s, points[:, 2], points[:, 1] * c - points[:, 0] * s


    def corners(self):
        """(x, y, z) of the picture's corners as seen from the front: lower left, lower right, upper right, upper left."""
        c, s = math.cos(math.radians(self.angle)), math.sin(math.radians(self.angle))
        return tuple((self.x + a * self.width / 2 * c, self.y + a * self.width / 2 * s, self.z + up) for a, up in ((-1, 0), (1, 0), (1, self.height), (-1, self.height)))


def stands(data):
    """[Stand, ...] of all pictures whose place the user has said: by a strip behind a monitor, or by a monitor or TV in the room."""
    found, known = [], set()
    for entry in data["desk"]["arrangements"][data["desk"]["current"]]["devices"]:
        screen = entry.get("screen")  # see desk.behind_screen()
        if isinstance(screen, dict):
            found.append(Stand(entry["x"], entry["y"], screen["z"], entry.get("angle", 0), *screen["size"], entry["id"]))
            known.add(screen.get("on"))
    now, at = room.now(data), room.desk_at(data)
    if now and at:
        places = room.world(now)
        for thing in now["things"]:
            if thing["kind"] in ("monitor", "tv") and thing["id"] not in known:
                x, y, z, angle = places[thing["id"]]
                (x, y), (wide, _, high) = room.turned(x - at[0], y - at[1], -at[3]), thing["size"]
                tall = min(high, thing["details"].get("screen", high))
                found.append(Stand(x, y, z - at[2] + high - tall, (angle - at[3]) % 360, wide, tall))
    return found


def placed(data, monitors, shows=0):
    """Which monitor is where: [(Stand, its number in `monitors`), ...]. `shows`: 0 for all, or the one that counts from the left, from 1. Each place gets the
    monitor whose size is nearest. Without any place they stand side by side at the back of the desk."""
    chosen = list(range(len(monitors))) if not shows else [shows - 1] if shows <= len(monitors) else []
    sizes = {n: (monitors[n].wide, monitors[n].high) if monitors[n].wide > 50 and monitors[n].high > 50 else
             (USUAL[0], USUAL[0] * monitors[n].height / monitors[n].width) for n in chosen}
    found, places, left = [], stands(data), set(chosen)
    while places and left:
        _, stand, n = min(((abs(math.log(sizes[n][0] / stand.width)) + abs(math.log(sizes[n][1] / stand.height)), i, n) for i, stand in enumerate(places) for n in left))
        found.append((places.pop(stand), n))
        left.remove(n)
    if found or not chosen:
        return found
    x, y = -(sum(wide for wide, _ in sizes.values()) + GAP * (len(chosen) - 1)) / 2, BACK - desk.size(data["desk"])[1] / 2
    for n in chosen:
        wide, high = sizes[n]
        found.append((Stand(x + wide / 2, y, RAISED, 0, wide, high), n))
        x += wide + GAP
    return found


def nearest(stands, points, light=""):
    """The number of the stand that a light belongs to: the one that it is fixed to, or the one whose picture is nearest."""
    own = [i for i, stand in enumerate(stands) if light and stand.light == light]
    return own[0] if own else min(range(len(stands)), key=lambda i: _away(stands[i], points)[0].mean())


def _away(stand, points):
    """(how far each point is from the nearest one of the picture, that one across and up)."""
    u, h, front = stand.seen(points)
    a, b = np.clip(u, -stand.width / 2, stand.width / 2), np.clip(h, 0, stand.height)
    return np.sqrt((u - a) ** 2 + (h - b) ** 2 + front ** 2), a, b


class Table:
    """The cells that each light takes: `first`, `cell` and `weight` as v4e_weigh() wants them. `lights`: [[(x, y, z), ...] of each light]. `depth`: how
    far into the picture they look, as a share of its height. `wall`: mm from a strip behind the monitor to the wall. `inside`: the part of the picture that
    is not black bars, (left, top, right, bottom) from 0 to 1."""
    def __init__(self, stand, lights, depth, wall, columns, rows, inside=(0., 0., 1., 1.)):
        self.first, cells, weights = np.zeros(len(lights) + 1, np.int32), [], []
        across, up = (np.arange(columns) + .5) / columns, 1 - (np.arange(rows) + .5) / rows
        # where each cell is in mm if what is between the bars were the whole picture
        x = ((across - inside[0]) / (inside[2] - inside[0]) - .5) * stand.width
        y = (up - (1 - inside[3])) / (inside[3] - inside[1]) * stand.height
        within = (np.abs(x) <= stand.width / 2 + 1e-6, (y >= -1e-6) & (y <= stand.height + 1e-6))
        for i, points in enumerate(lights):
            sum_ = 0.
            for middle, spread in _parts(stand, points, depth * stand.height, wall):
                a, b = (np.where(ok, np.exp(-.5 * ((at - m) / s) ** 2), 0) for at, ok, m, s in zip((x, y), within, middle, spread))
                sum_ = sum_ + np.outer(b / max(b.sum(), 1e-12), a / max(a.sum(), 1e-12))
            flat = (sum_ / len(points)).ravel()
            some = np.flatnonzero(flat > flat.max() * .004)
            cells.append(some)
            weights.append(flat[some] / flat[some].sum())
            self.first[i + 1] = self.first[i] + len(some)
        self.cell, self.weight = np.concatenate(cells).astype(np.int32), np.concatenate(weights).astype(np.float32)


def _parts(stand, points, depth, wall):
    """((across, up), (spread across, spread up)) in mm of the bell that each point of a light sees the picture through."""
    u, h, front = stand.seen(points)
    away, a, b = _away(stand, points)
    for i in range(len(u)):
        if abs(u[i]) <= stand.width / 2 + AROUND and -AROUND <= h[i] <= stand.height + AROUND and BEHIND[0] <= front[i] <= BEHIND[1]:
            sides = stand.width / 2 - abs(u[i]), h[i], stand.height - h[i]  # to the edge beside it, below it and above it
            side, along = min(sides), max(FINEST, .5 * wall)
            at = [math.copysign(stand.width / 2, u[i]) if sides[0] == side else a[i], (0. if sides[1] == side else stand.height) if side != sides[0] else b[i]]
            yield at, (max(depth / 2, FINEST), along) if side == sides[0] else (along, max(depth / 2, FINEST))
        else:
            along = max(FINEST, FADES * away[i])
            inward = max(depth / 2, along)
            yield (a[i], b[i]), (inward if abs(u[i]) > stand.width / 2 else along, inward if not 0 < h[i] < stand.height else along)


class Bars:
    """The black bars of a film, which are not what a light should show. New ones count once they stayed the same for a while, as a dark scene has some too."""
    def __init__(self):
        self.now, self.new, self.since = (0, 0, 0, 0), None, 0.

    def look(self, cells, now):
        """The part of the picture (rows, columns, 3) between them, as Table() takes it."""
        lit = cells.max(axis=2) > BLACK
        if lit.any():
            rows, columns = np.flatnonzero(lit.any(axis=1)), np.flatnonzero(lit.any(axis=0))
            found = _pair(rows[0], len(lit) - 1 - rows[-1], len(lit)) + _pair(columns[0], lit.shape[1] - 1 - columns[-1], lit.shape[1])
            if found != self.new:
                self.new, self.since = found, now
            if now - self.since >= SETTLES or not any(found):
                self.now = found
        above, below, left, right = self.now
        return left / lit.shape[1], above / lit.shape[0], 1 - right / lit.shape[1], 1 - below / lit.shape[0]


def _pair(one, other, count):
    """Two bars if they are about as wide as each other, else none."""
    return (int(one), int(other)) if abs(one - other) <= 1 and BARS[0] * count <= min(one, other) and max(one, other) <= BARS[1] * count else (0, 0)


class Calm:
    """Follows what the lights should show: a change that is seen at once is shown at once, and small ones, as from noise or a slow film, take up to a second.
    In the square root of light, in which equal steps look about equal."""
    def __init__(self, amount):
        self.slow, self.shown, self.last = amount, None, None

    def step(self, wanted, now):
        wanted = np.sqrt(np.clip(wanted, 0, 1))
        if self.shown is None or self.shown.shape != wanted.shape:
            self.shown = wanted
        else:
            off = np.abs(wanted - self.shown).max(axis=1, keepdims=True)
            takes = self.slow / (1 + (off / .08) ** 2)  # seconds
            part = 1 - np.exp(-max(now - self.last, 0.) / np.maximum(takes, 1e-6))
            self.shown = np.where(off < .002, wanted, self.shown + (wanted - self.shown) * part)  # half a step of 255: it arrives, so that the service can rest
        self.last = now
        return self.shown ** 2


def tinted(light, vivid, wall):
    """The colors for the lights: stronger or weaker than on the screen, and so that they look right on a wall of this color (0xRRGGBB). Too much light keeps its hue."""
    if vivid != 1:
        gray = light @ (.2126, .7152, .0722)
        light = gray[:, None] + (light - gray[:, None]) * vivid
    if wall != 0xFFFFFF:
        back = np.maximum(((np.array([wall >> 16 & 255, wall >> 8 & 255, wall & 255]) / 255) ** 2.2), .05)
        light = light * back.min() / back
    light = np.maximum(light, 0)
    return light / np.maximum(light.max(axis=1, keepdims=True), 1)
