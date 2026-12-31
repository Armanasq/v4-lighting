"""The one world that a screen saver plays in: every light and every picture at its true place, in mm from the middle of the desk's top, x right, y toward the
user, z up, as room.lifted() has them.

    stage = of(data, devices, monitors)        where the keys and the pictures are, and what there is to show anything at all
    lamps = Lamps(kinds, points, depth, stage)       the lights, and where on the stage each of them is seen
    stage.over(...), stage.below(...)          ways from one device to the next, for whatever moves

Seen from the chair, the light behind a monitor lies on the wall right beside the picture. So a light there counts as in the plane of the picture, and what leaves the picture at a
place goes on at the same one. What lies on the desk is on it, and the strips at the desk's rear edge and below it are where they are. The way of a thing is then one line: over the keys,
the dark of the desk, up the picture, out over its edge onto the wall, down behind the desk, along the floor and up at the front edge to the keys.
"""
import copy
import math
from dataclasses import asdict, dataclass

import numpy as np

from .. import ambient, desk, room, scene

KEYS, PAD, RING, REAR, FLOOR, LAMP = range(6)  # what a light is: on the desk, one light for a large area, behind a monitor, at the desk's rear edge, below it, anywhere else in the room
PICTURE = "picture"             # in `there`: the monitors show something
NAMES = "keys", "pad", "ring", "rear", "floor", "lamp"
WIDE = {KEYS: 7., PAD: 150., RING: 12., REAR: 26., FLOOR: 40., LAMP: 200.}  # mm: how blurred each sees the world, about half the way to its neighbor
HIGH = 40.                      # mm over the desk from which a strip counts as behind a monitor
GLOW = 72.                      # mm: how wide the light of a thing is around it: on the wall, in the picture and faintly on the keys the same, so that the eye takes it for one thing that crosses over
OUT = 72.                       # mm beside the picture at which a thing on the wall passes: near enough to be seen, as the wall's light is about so wide


@dataclass(frozen=True)
class Stage:
    board: tuple    # (left, back, right, front) of the keys, or () without a keyboard
    keys: tuple     # ((x, y), ...) of each
    screens: tuple  # ((x, y, z, width, height, number of the monitor), ...): the middle of the lower edge of each picture, from the main one on
    desk: tuple     # width, depth
    there: tuple    # of NAMES and PICTURE: what there is

    def has(self, *names):
        return all(name in self.there for name in names)

    @property
    def screen(self):
        """The main picture, or where one would be."""
        return self.screens[0] if self.screens else (0., ambient.BACK - self.desk[1] / 2, ambient.RAISED, *ambient.USUAL, 0)

    @property
    def outside(self):
        """Whether something beside the picture can be seen."""
        return self.has("ring")

    def key(self, x, y):
        """The place of the key nearest to it."""
        return min(self.keys, key=lambda k: (k[0] - x) ** 2 + (k[1] - y) ** 2) if self.keys else (x, y)

    def without(self, *names):
        return Stage(self.board, self.keys, self.screens, self.desk, tuple(n for n in self.there if n not in names))

    def said(self):
        return asdict(self)


def back(said):
    """The Stage of what said() gave, also after JSON."""
    plain = {key: tuple(tuple(v) if isinstance(v, (list, tuple)) else v for v in said[key]) for key in ("board", "keys", "screens", "desk", "there")}
    return Stage(**plain)


def shines(kind, x, y, z, depth):
    """What a light is, by its kind and its place."""
    if kind == "strip":
        return RING if z > HIGH else REAR if y <= -depth / 2 + 1 else FLOOR if z < 0 else KEYS
    if z > 200 or abs(y) > 3 * depth or z < -20:
        return LAMP
    return PAD if kind in ("mousepad", "mouse", "headset") else KEYS


def of(data, devices, monitors=(), pictures=True):
    """What there is, by looks.json, the devices that are lit (scene.Device) and the monitors (with .wide, .high, .width and .height, see system/screen.py)."""
    width, depth = desk.size(data["desk"])
    lights = list(points(data, devices))
    boards = sorted((one for one in lights if one[0].kind in ("keyboard", "keypad")), key=lambda one: -len(one[1]))
    keys = tuple(sorted({(round(x, 2), round(y, 2)) for (x, y, _) in boards[0][1]})) if boards else ()
    there = {NAMES[shines(device.kind, *point, depth)] for device, points in lights for point in points}
    if not boards:
        there.discard(NAMES[KEYS])      # a strip that lies on the desk shines there too, but nothing has keys to visit
    stands = ambient.placed(data, tuple(monitors), 0) if monitors else [(stand, n) for n, stand in enumerate(ambient.stands(data))]
    screens = tuple((round(s.x, 2), round(s.y, 2), round(s.z, 2), round(s.width, 2), round(s.height, 2), n) for s, n in stands)
    main = min(range(len(screens)), key=lambda i: (abs(screens[i][0]), i)) if screens else 0
    return Stage(_box(keys), keys, screens[main:main + 1] + screens[:main] + screens[main + 1:], (width, depth), tuple(sorted(there | ({PICTURE} if pictures and screens else set()))))


def points(data, devices):
    """(device, the place of each of its lights, in mm) of all."""
    lifted = room.lifted(data, devices)
    for id, (device, place) in desk.places(data["desk"], devices).items():
        found = lifted.get(id)
        yield device, [tuple(float(v) for v in np.mean([(*p[:3], 0.)[:3] for p in light], axis=0)) for light in (found or [w for _, w in scene.on_desk(device, place)])]


def _box(keys):
    if not keys:
        return ()
    x, y = zip(*keys)
    return min(x), min(y), max(x), max(y)


def around(kinds, points, depth, width, ids):
    """The Stage as far as the lights alone say it: for one without a picture. `ids`: of the device of each. The keys are those of the device with the most of them, as in of()."""
    points = np.asarray(points, float).reshape(-1, 3)
    what = np.array([shines(kind, *point, depth) for kind, point in zip(kinds, points)])
    boards = [id for id, n in zip(ids, what) if n == KEYS]
    main = max(dict.fromkeys(boards), key=boards.count, default="")
    keys = tuple(sorted({(round(x, 2), round(y, 2)) for (x, y, _), n, id in zip(points, what, ids) if n == KEYS and id == main}))
    ring, screens = points[what == RING], ()
    if len(ring) > 3:
        low, high = ring.min(axis=0), ring.max(axis=0)
        screens = ((float(low[0] + high[0]) / 2, float(ring[:, 1].mean()), float(low[2]) - 20, float(high[0] - low[0]) + 40, float(high[2] - low[2]) + 40, 0),)
    return Stage(_box(keys), keys, screens, (width, depth), tuple(sorted({NAMES[n] for n in what})))


class Lamps:
    """The lights as the world sees them. `seen`: where each is on the stage, `what` it is, and how `wide` it looks."""
    def __init__(self, kinds, points, depth, stage):
        self.points = np.asarray(points, float).reshape(-1, 3)
        self.what = np.array([shines(kind, *point, depth) for kind, point in zip(kinds, self.points)], int)
        self.wide = np.array([WIDE[n] for n in self.what], float)
        self.seen = self.points.copy()
        ring = self.what == RING
        self.seen[ring, 1] = stage.screen[1]
        self.seen[np.isin(self.what, (KEYS, PAD)), 2] = 0

    def __len__(self):
        return len(self.points)


def some(lamps, numbers):
    """The Lamps with these numbers."""
    found = copy.copy(lamps)
    found.points, found.what, found.wide, found.seen = (v[numbers] for v in (lamps.points, lamps.what, lamps.wide, lamps.seen))
    return found


def lit(lamps, glows):
    """(lights, 3): the light that round glows give, (x, y, z, how wide, red, green, blue) each. A light that looks wider sees the same glow wider and weaker."""
    glows = np.asarray(glows, np.float32).reshape(-1, 7)    # half as exact is exact enough, and twice as fast
    glows = glows[glows[:, 4:].max(axis=1, initial=0) > .0005]
    if not len(glows) or not len(lamps):
        return np.zeros((len(lamps), 3))
    under = glows[:, 2] < -8                # the desk lies between what is above it and what is below
    places, own = glows[:, :3], glows[:, 3] ** 2
    seen = lamps.seen.astype(np.float32)
    far = (seen ** 2).sum(axis=1)[:, None] + (places ** 2).sum(axis=1) - 2 * seen @ places.T
    each = 1 / (own + (lamps.wide.astype(np.float32) ** 2)[:, None])
    much = np.exp(far * (-.5 * each)) * (own * each)
    if under.any():
        much[lamps.what == FLOOR] *= under
        much[(lamps.what != FLOOR) & (lamps.what != REAR)] *= ~under
    else:
        much[lamps.what == FLOOR] = 0
    return (much @ glows[:, 4:]).astype(float)


# Ways

class Trail:
    """Where a thing is at each moment: `t` rising, `p` (moments, values). Before and after it stays where it began and ended."""
    def __init__(self, t, p):
        self.t, self.p = np.asarray(t, float), np.asarray(p, float)

    def at(self, t):
        i = int(np.searchsorted(self.t, t))
        if i <= 0 or i >= len(self.t):
            return self.p[0 if i <= 0 else -1]
        a, b = self.t[i - 1], self.t[i]
        return self.p[i - 1] + (self.p[i] - self.p[i - 1]) * ((t - a) / (b - a) if b > a else 1.)

    def many(self, times):
        """at() of many moments: (moments, values)."""
        return np.stack([np.interp(times, self.t, values) for values in self.p.T], axis=1)

    @property
    def long(self):
        return float(self.t[-1])


def joined(*parts):
    """Trails one after the other."""
    t, p, at = [], [], 0.
    for part in parts:
        t.append(part.t - part.t[0] + at)
        p.append(part.p)
        at = t[-1][-1]
    return Trail(np.concatenate(t), np.concatenate(p))


def smooth(points, step=8.):
    """A line through these points without corners (Catmull and Rom), as points `step` mm apart."""
    points = np.asarray(points, float)
    if len(points) < 2:
        return points
    ends = np.vstack([2 * points[0] - points[1], points, 2 * points[-1] - points[-2]])
    found = []
    for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:]):
        n = max(2, int(math.dist(b, c) / step))
        s = (np.arange(n) / n)[:, None]
        found.append(.5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s ** 2 + (3 * b - a - 3 * c + d) * s ** 3))
    return np.vstack([*found, points[-1:]])


def along(points, speed):
    """A Trail along these points: `speed` in mm/s, one number or one for each point."""
    points = np.asarray(points, float)
    steps, speed = np.linalg.norm(np.diff(points[:, :3], axis=0), axis=1), np.broadcast_to(np.asarray(speed, float), len(points))
    return Trail(np.concatenate([[0.], np.cumsum(2 * steps / np.maximum(speed[1:] + speed[:-1], 1e-3))]), points)


def flat(stage, x, y, z):
    """Where the picture has a thing: (across, up). The desk in front of it goes on below its lower edge, so the light of a thing that comes near is in it before the thing is."""
    _, plane, foot, *_ = stage.screen
    return x, z if z > 0 else foot - (y - plane)


def beside(stage, side):
    """x on the wall right (1) or left (-1) of the main picture where a thing passes."""
    x, _, _, width, *_ = stage.screen
    return x + side * (width / 2 + OUT)


def below(stage, x, to, side):
    """The points of the way from the wall behind the desk at x to the place `to` (x, y) on the desk: down behind it, along the floor light at this side and up at the front edge.
    Without lights there it comes back over the rear edge of the keys, as nobody would see the long way."""
    wide, deep = stage.desk
    rear, front = -deep / 2, deep / 2
    way = [(x, rear, -12.)]
    if stage.has("floor"):
        out = side * (wide / 2 - 30)
        way += [(x + (out - x) * .6, rear + 40, -40.), (out, rear + 130, -40.), (out, 0., -40.), (out, front - 90, -40.), (out * .82, front - 32, -40.), (to[0] + side * 60, front - 30, -40.), (to[0], front, -10.)]
    return [*way, (to[0], (front + to[1]) / 2 if stage.has("floor") else (stage.board or (0., to[1] - 40))[1] - 20, 0.), (*to, 0.)]
