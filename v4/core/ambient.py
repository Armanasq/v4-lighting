"""What each light shows of a screen: where the screens stand, which part of the picture each light continues, and how that changes over time.

    stands = placed(data, monitors, 0)             [(Stand, number of the monitor), ...]
    table = Table(stand, points, depth, columns, rows)      once for a layout: which cells of the small picture each light takes, and how much of each
    calm = Calm(.3);  calm.step(light, now)        what they show now: cuts at once, small changes slowly

The picture comes as a small raster of cells with the mean light of each (native/engine.c, v4e_cells). A light takes a weighted mean of cells, so all the
geometry is worked out once and a picture costs a few thousand multiplications: see docs/dev/SCREEN.md for what was compared and measured.

Everything is in mm from the middle of the desk's top, as room.lifted() has it: x right, y toward the user, z up.
"""
import math
from dataclasses import dataclass, replace

import numpy as np

from . import desk, pictures, room

SIDE = 3                    # pixels of the small picture in a cell, each way
USUAL = 597., 336.          # mm of a picture whose monitor does not say: 27 inches and 16:9
RAISED, BACK, GAP = 110., 100., 20.  # mm from the desk to the picture, from the back of the desk to a monitor and between two, as desk.py has them for a strip behind one
AROUND = 40.                # mm beyond its outline that still count as behind a monitor
BEHIND = -400., 60.         # mm from the plane of the picture to such a light, negative: away from the user
FADES = .25                 # a light elsewhere shows a mean this much wider for each mm that it is away from the picture
FINEST = 8.                 # mm: the sharpest that a light looks, half the way from one to the next at 60 a metre
SPOT = .1                   # of the way to the wall: how wide a light behind a monitor looks. Its spot there is .64 of it to each side where it has half its strength
WALL, WHITE = 70., 0xFFFFFF  # mm from a strip behind a monitor to the wall, and its color, where nobody said it
LEAST = .2                  # of its strongest color part that a wall is taken to give back at least of the others: a light can't make up for more
BLACK, BARS = .002, (.03, .4)  # light of a cell that counts as black, and the least and most of the height or width that is a bar
SETTLES, SLIP = 1., .2      # seconds that new bars must stay the same, and how long they may look different meanwhile
DARK = .01, .02             # red, green and blue of a light together, at most 3: goes out below the first, and on above the second. In less than that an LED has
                            # one or two steps of each color, and gray turns blue or green. Of the light that leaves: of the light of the screen it put half of a dark film out
STILL, THERE = .01, .002    # in the square root of light: less than that is no change, and so near to it a change has arrived. 1 / 255 on a screen is .003 to .013
SLOWEST = 1.2                # seconds of `ease` that count in full; less counts by its square, see Calm
NOISE = .015                 # what is this far off its aim, in the same measure, is followed twice as fast as noise is, and three times as far ten times as fast
LEVEL = .1                   # how calm the light is at least that is made brighter than the picture: that makes noise up to twice as large. See Calm
GLOW = .06                  # the most light of a light that glows where the screen is black


@dataclass(frozen=True)
class Stand:
    """The picture of a monitor: the middle of its lower edge, where it looks (0: to the user, clockwise from above), its size, the light that is
    fixed to its back, "" if none is known, and how far that is from the wall and the color of the wall. `walls`: those of the other strips that light one, see walls()."""
    x: float
    y: float
    z: float
    angle: float
    width: float
    height: float
    light: str = ""
    wall: float = WALL
    color: int = WHITE
    walls: tuple = ()

    def wall_of(self, light, points):
        """(mm, color) of the wall that these points of a strip light, which is not the one behind a monitor, or None."""
        return next(((mm, color) for id, mm, color, back in self.walls if id == light and all(point[1] <= back for point in points)), None)

    def seen(self, points):
        """(across from its middle, up from its lower edge, in front of it) of points (x, y, z)."""
        points = np.asarray(points, float).reshape(-1, 3) - (self.x, self.y, self.z)
        c, s = math.cos(math.radians(self.angle)), math.sin(math.radians(self.angle))
        return points[:, 0] * c + points[:, 1] * s, points[:, 2], points[:, 1] * c - points[:, 0] * s

    def backs(self, points):
        """Whether a light with these points is behind this monitor."""
        u, h, front = self.seen(points)
        return bool(np.all((np.abs(u) <= self.width / 2 + AROUND) & (h >= -AROUND) & (h <= self.height + AROUND) & (front >= BEHIND[0]) & (front <= BEHIND[1])))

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
            found.append(Stand(entry["x"], entry["y"], screen["z"], entry.get("angle", 0), *screen["size"], entry["id"], screen.get("wall", WALL), screen.get("wall_color", WHITE)))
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


def walls(data):
    """((id, mm, color, back), ...) of the strips whose user has said what the wall is like that they light, see desk.at_wall(). `back`: only their lights up to there, y, do."""
    behind = 1 - desk.size(data["desk"])[1] / 2
    return tuple((entry["id"], *entry["wall"], behind if where == "back" else math.inf)
                 for entry in data["desk"]["arrangements"][data["desk"]["current"]]["devices"] if "wall" in entry and (where := desk.at_wall(entry)))


def placed(data, monitors, shows=0):
    """Which monitor is where: [(Stand, its number in `monitors`), ...]. `shows`: 0 for all, or the one that counts from the left, from 1. Each place gets the
    monitor whose size is nearest. Without any place they stand side by side at the back of the desk."""
    chosen = list(range(len(monitors))) if not shows else [shows - 1] if shows <= len(monitors) else []
    sizes = {n: (monitors[n].wide, monitors[n].high) if monitors[n].wide > 50 and monitors[n].high > 50 else
             (USUAL[0], USUAL[0] * monitors[n].height / monitors[n].width) for n in chosen}
    lit = walls(data)
    found, places, left = [], [replace(stand, walls=lit) for stand in stands(data)], set(chosen)
    while places and left:
        _, stand, n = min(((abs(math.log(sizes[n][0] / stand.width)) + abs(math.log(sizes[n][1] / stand.height)), i, n) for i, stand in enumerate(places) for n in left))
        found.append((places.pop(stand), n))
        left.remove(n)
    if found or not chosen:
        return found
    x, y = -(sum(wide for wide, _ in sizes.values()) + GAP * (len(chosen) - 1)) / 2, BACK - desk.size(data["desk"])[1] / 2
    for n in chosen:
        wide, high = sizes[n]
        found.append((Stand(x + wide / 2, y, RAISED, 0, wide, high, walls=lit), n))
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
    far into the picture they look, as a share of its height. `back`: for each light the color of the wall that it shines at. `inside`: the part of the picture that
    is not black bars, (left, top, right, bottom) from 0 to 1. `walls`: for each light what Stand.wall_of() says, or nothing."""
    def __init__(self, stand, lights, depth, columns, rows, inside=(0., 0., 1., 1.), walls=()):
        self.first, cells, weights = np.zeros(len(lights) + 1, np.int32), [], []
        across, up = (np.arange(columns) + .5) / columns, 1 - (np.arange(rows) + .5) / rows
        # where each cell is in mm if what is between the bars were the whole picture
        x = ((across - inside[0]) / (inside[2] - inside[0]) - .5) * stand.width
        y = (up - (1 - inside[3])) / (inside[3] - inside[1]) * stand.height
        within = (np.abs(x) <= stand.width / 2 + 1e-6, (y >= -1e-6) & (y <= stand.height + 1e-6))
        self.back = np.ones((len(lights), 3))
        for i, points in enumerate(lights):
            sum_ = 0.
            for middle, spread, color in _parts(stand, points, depth * stand.height, walls[i] if walls else None):
                self.back[i] = pictures.linear(np.array([color >> 16 & 255, color >> 8 & 255, color & 255]) / 255)
                a, b = (np.where(ok, np.exp(-.5 * ((at - m) / s) ** 2), 0) for at, ok, m, s in zip((x, y), within, middle, spread))
                sum_ = sum_ + np.outer(b / max(b.sum(), 1e-12), a / max(a.sum(), 1e-12))
            flat = (sum_ / len(points)).ravel()
            some = np.flatnonzero(flat > flat.max() * .004)
            cells.append(some)
            weights.append(flat[some] / flat[some].sum())
            self.first[i + 1] = self.first[i] + len(some)
        self.cell, self.weight = np.concatenate(cells).astype(np.int32), np.concatenate(weights).astype(np.float32)


def _parts(stand, points, depth, wall=None):
    """((across, up), (spread across, spread up), the color of the wall it lights) in mm of the bell that each point of a light sees the picture through."""
    far, color = wall or (stand.wall, stand.color)
    spot = SPOT * far
    u, h, front = stand.seen(points)
    away, a, b = _away(stand, points)
    for i in range(len(u)):
        if abs(u[i]) <= stand.width / 2 + AROUND and -AROUND <= h[i] <= stand.height + AROUND and BEHIND[0] <= front[i] <= BEHIND[1]:
            sides = stand.width / 2 - abs(u[i]), h[i], stand.height - h[i]  # to the edge beside it, below it and above it
            side, along = min(sides), max(FINEST, spot)
            at = [math.copysign(stand.width / 2, u[i]) if sides[0] == side else a[i], (0. if sides[1] == side else stand.height) if side != sides[0] else b[i]]
            yield at, (max(depth / 2, FINEST), along) if side == sides[0] else (along, max(depth / 2, FINEST)), color
        else:
            along = max(FINEST, FADES * away[i])
            if wall and spot > FINEST:  # its light is that much wider there
                along = math.hypot(along, math.sqrt(spot ** 2 - FINEST ** 2))
            inward = max(depth / 2, along)
            yield (a[i], b[i]), (inward if abs(u[i]) > stand.width / 2 else along, inward if not 0 < h[i] < stand.height else along), color if wall else WHITE


class Bars:
    """The black bars of a film, which are not what a light should show. New ones count once they stayed the same for a while, as a dark scene has some too."""
    def __init__(self):
        self.now, self.new, self.since, self.same = (0, 0, 0, 0), None, 0., 0.

    def look(self, cells, now):
        """The part of the picture (rows, columns, 3) between them, as Table() takes it."""
        lit = cells.max(axis=2) > BLACK
        if lit.any():
            rows, columns = np.flatnonzero(lit.any(axis=1)), np.flatnonzero(lit.any(axis=0))
            found = _pair(rows[0], len(lit) - 1 - rows[-1], len(lit)) + _pair(columns[0], lit.shape[1] - 1 - columns[-1], lit.shape[1])
            if found == self.new:
                self.same = now
            elif self.new is None or now - self.same >= SLIP:
                self.new, self.since, self.same = found, now, now
            if now - self.since >= SETTLES:
                self.now = self.new
        above, below, left, right = self.now
        return left / lit.shape[1], above / lit.shape[0], 1 - right / lit.shape[1], 1 - below / lit.shape[0]


def _pair(one, other, count):
    """Two bars if they are about as wide as each other, else none. One more cell each, as the one where a bar ends has a part of it."""
    return (int(one) + 1, int(other) + 1) if abs(one - other) <= 1 and BARS[0] * count <= min(one, other) and max(one, other) <= BARS[1] * count else (0, 0)


class Calm:
    """Follows what the lights should show: a change that is seen at once is shown at once, and small ones, as from noise or a slow film, take up to a second.
    It never goes past its aim, and a light goes out as a whole and not one color after the other. In the square root of light, in which equal steps look about equal."""
    def __init__(self, amount, ease=0.):
        """`ease`: seconds that also a cut takes, all of them at SLOWEST and ever fewer below, .03 at .2: with .2 in full the light came 0.4 s after a cut, which looked late and not calm."""
        self.slow, self.ease, self.shown, self.last = amount, ease * min(ease / SLOWEST, 1), None, None  # moves: which lights are on their way, and most: how far off they were of late

    def step(self, wanted, now):
        if self.shown is None or self.shown.shape != wanted.shape:
            self.shown, self.last = np.zeros_like(wanted), None
            self.out = self.moves = np.ones((len(wanted), 1), bool)
            self.most = np.zeros((len(wanted), 1))
        self.out = wanted.sum(axis=1, keepdims=True) < np.where(self.out, DARK[1], DARK[0])
        wanted = np.where(self.out, 0, np.sqrt(np.clip(wanted, 0, 1)))
        off = np.abs(wanted - self.shown).max(axis=1, keepdims=True)
        gone = max(now - self.last, 0.) if self.last is not None else math.inf
        self.most = np.maximum(off, self.most * math.exp(-gone / .2))  # so that a cut goes on as fast as it began
        part = 1 - np.exp(-np.minimum(gone * (1 + (self.most / NOISE) ** 2) / max(self.slow, 1e-6), gone / max(self.ease, 1e-6)))
        self.moves = self.moves | (off >= STILL)
        self.shown = np.where(self.moves, np.where(off < THERE, wanted, self.shown + (wanted - self.shown) * part), self.shown)
        self.moves, self.last = self.moves & (off >= THERE), now  # it arrives and stays, so that the service can rest
        light = self.shown ** 2
        return np.where(light.sum(axis=1, keepdims=True) < DARK[0], 0, light)


def lifted(light, much):
    """The same colors with more light, where `much` is 1 up to four times as much of the dark ones, and white as it is. What is darker on the screen stays darker:
    a curve that gave all that a light can from (51, 51, 51) on made a night and a day look the same. In the square root of light, in which equal steps look about equal."""
    most = light.max(axis=1, keepdims=True)
    root = np.sqrt(most)
    return light * (root + much * root * (1 - root)) ** 2 / np.maximum(most, 1e-9)


def tinted(light, vivid, back, glow=0., bright=.5):
    """The light that the lights give: with stronger or weaker colors than the screen, and so that it looks right on a wall that gives back `back` of it (linear).
    That never takes more current than without, and too much light keeps its hue. `glow`, 0 to 1: how much of a white glow stays where the screen is black.
    `bright`: .5 is the light of the screen, 1 up to four times as much, see lifted(), 0 none."""
    if vivid != 1 or glow or bright > .5:
        gray = (light @ (.2126, .7152, .0722))[:, None]
        light, glows = np.maximum(gray + (light - gray) * vivid, 0), np.maximum(glow * GLOW - gray, 0)
        light = (lifted(light, 2 * bright - 1) if bright > .5 else light) + glows
    given = light / np.maximum(back / np.maximum(back.max(axis=1, keepdims=True), 1e-6), LEAST)
    given = given * light.sum(axis=1, keepdims=True) / np.maximum(given.sum(axis=1, keepdims=True), 1e-9)
    return given / np.maximum(given.max(axis=1, keepdims=True), 1) * min(2 * bright, 1) ** 2
