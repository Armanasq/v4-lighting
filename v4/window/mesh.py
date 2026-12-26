"""The things of the room as triangles, and where on them the light of engine/room_light.py goes. Numbers only, no Qt.

A Shape collects corners. Each has a place and a normal in mm of the thing it belongs to (x right, y toward the user, z
up, from the middle of its bottom), a place in the picture of the light, a color, and the light of a device that shines
there, if there is one. Every surface that room_light.py knows is a rectangle in that picture, with a border of one
patch around it, so that the light runs on smoothly to the edge.
"""
import functools
import math

import numpy as np

from ..core import desk, room, scene
from ..core.furniture import KINDS, TALL
from ..engine.room_light import BOX, ROOM, linear, paint
from . import bodies, keycaps, models
from .models import FLOOR, PLAIN

TO_QT = [0, 2, 1]    # Qt counts x right, y up, z toward the user
WIDE = 256           # patches in a row of the picture of the light
UNKNOWN = .3         # light on what has just appeared, until it is computed
CORNER = np.dtype([("place", "f4", 3), ("normal", "f4", 3), ("light", "f4", 2), ("own", "f4", 2), ("color", "f4", 4)])
LAMPS = {"bulb", "light panel", "light bar", "floor lamp"}  # what shines as a whole if it is a light of one color
DARK, CAP, BODY = (.012, .012, .014), (.02, .02, .023), (.035, .035, .039)


class Atlas:
    """Where each surface has its rectangle: `index` says for every pixel which patch it shows, -1 for UNKNOWN, -2 for dark."""
    def __init__(self, surfaces=()):
        self.found, self.columns, x, y, tall = {}, max([WIDE, *(s.columns + 2 for s in surfaces)]), 6, 0, 3
        for s in sorted(surfaces, key=lambda s: -s.rows):
            if x + s.columns + 2 > self.columns:
                x, y, tall = 0, y + tall, 0
            self.found[s.thing, s.part, s.face] = x + 1, y + 1, s.columns, s.rows
            x, tall = x + s.columns + 2, max(tall, s.rows + 2)
        self.rows = y + tall
        self.index = np.full((self.rows, self.columns), -2, np.int32)
        self.index[:3, :3] = -1
        self.things = {s.thing for s in surfaces}
        for s in surfaces:
            x, y, columns, rows = self.found[s.thing, s.part, s.face]
            across = np.arange(-1, columns + 1)
            across = across % columns if s.face == "side" else across.clip(0, columns - 1)
            self.index[y - 1:y + rows + 1, x - 1:x + columns + 1] = s.start + np.arange(-1, rows + 1).clip(0, rows - 1)[:, None] * columns + across

    def at(self, key, u, v):
        """The place in the picture, 0 to 1, for u and v from 0 to 1 across and down the surface."""
        # A side without light lies on the floor. A thing without any is new, and its light is still being computed.
        x, y, columns, rows = self.found.get(key) or (4.5 if key and key[0] in self.things else 1.5, 1.5, 0, 0)
        return np.stack([(x + np.clip(u, 0, 1) * columns) / self.columns, (y + np.clip(v, 0, 1) * rows) / self.rows], -1)

    def same(self, other):
        return (self.found, self.rows, self.columns) == (other.found, other.rows, other.columns)


# Grids of corners: places and normals, both rows x columns x 3, rows down and columns to the right as seen from the front

def _steps(half, edge, count):
    """Where the lines of a rounded side are, from -half to half."""
    turns = edge * np.tan(np.pi / 4 * np.arange(count, 0, -1) / count)
    return np.concatenate([edge - half - turns, [edge - half, half - edge], half - edge + turns[::-1]])


@functools.lru_cache(512)
def box(size, edge, count=2):
    """[(face, places, normals, u, v)] of a box around zero with rounded edges."""
    half = np.array(size) / 2
    edge, found = min(edge, half.min() * .9), []
    for face, corner, right, down in BOX:
        right, down = np.array(right) / 2, np.array(down) / 2
        a, b = _steps(abs(right @ half), edge, count), _steps(abs(down @ half), edge, count)
        front = np.cross(right, down)
        flat = front * half + b[:, None, None] * down + a[None, :, None] * right
        inner = flat.clip(edge - half, half - edge)
        normal = (flat - inner) / np.linalg.norm(flat - inner, axis=-1, keepdims=True)
        u, v = np.meshgrid(a / (2 * abs(right @ half)) + .5, b / (2 * abs(down @ half)) + .5)
        found.append((face, inner + edge * normal, normal, u, v))
    return found


@functools.lru_cache(512)
def drum(size, edge):
    """The same for an upright cylinder that fills this box: top, side and bottom."""
    a, b, high = np.array(size) / 2
    edge = min(edge, .9 * min(a, b), .95 * high)
    pieces = 12 if min(a, b) < 40 else 40
    turn = np.linspace(0, 2 * np.pi, pieces + 1)
    c, s, bends = np.cos(turn), -np.sin(turn), np.linspace(0, np.pi / 2, 5 if edge > 10 else 3)
    out = np.stack([c / a, s / b], -1)
    out /= np.linalg.norm(out, axis=-1, keepdims=True)

    def rings(profile):
        """profile: [(how far inward from the rim, height, slope of the normal)]"""
        place = np.array([np.stack([c * (a - i), s * (b - i), np.full_like(c, z)], -1) for i, z, _ in profile])
        normal = np.array([np.concatenate([out * math.cos(p), np.full((len(c), 1), math.sin(p))], -1) for *_, p in profile])
        return place, normal
    side = [(edge * (1 - math.sin(p)), high - edge * (1 - math.cos(p)), math.pi / 2 - p) for p in bends]
    side += [(i, -z, -p) for i, z, p in reversed(side)]
    found = []
    for face, profile in (("top", [(min(a, b), high, math.pi / 2), (edge, high, math.pi / 2)]), ("side", side),
                          ("bottom", [(edge, -high, -math.pi / 2), (min(a, b), -high, -math.pi / 2)])):
        place, normal = rings(profile)
        if face == "side":
            u, v = np.broadcast_to(turn / (2 * np.pi), place.shape[:2]), .5 - place[..., 2] / (2 * high)
        else:
            u, v = place[..., 0] / (2 * a) * (1 if face == "top" else -1) + .5, place[..., 1] / (2 * b) + .5
        found.append((face, place, normal, u, v))
    return found


def turned(points, angle):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return points @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])


class Shape:
    def __init__(self, atlas):
        self.atlas, self.corners, self.triangles, self.count = atlas, [], [], 0

    def grid(self, place, normal, light, color, pattern=PLAIN, own=(0., 0.)):
        """own: the number of the light that shines here, and how much of it is seen."""
        rows, columns = place.shape[:2]
        found = np.zeros((rows, columns), CORNER)
        found["place"], found["normal"], found["light"], found["own"] = place, normal, light, own
        found["color"][..., :3], found["color"][..., 3] = color, pattern
        a = self.count + np.arange(rows - 1)[:, None] * columns + np.arange(columns - 1)
        self.triangles.append(np.stack([a, a + columns, a + columns + 1, a, a + columns + 1, a + 1], -1).ravel())
        self.corners.append(found.ravel())
        self.count += rows * columns

    def extend(self, corners, triangles):
        """Corners that are made already, and the triangles between them."""
        self.corners.append(corners)
        self.triangles.append(triangles + self.count)
        self.count += len(corners)

    def block(self, middle, size, edge, color, light, *, angle=0., own=(0., 0.), pattern=PLAIN, round_=False, count=2):
        """A box or drum. `light`: a function of (face, places, u, v) that gives the places in the picture of the light."""
        size = tuple(max(.2, float(v)) for v in size)
        for face, place, normal, u, v in drum(size, edge) if round_ else box(size, edge, count):
            place, normal = (turned(place, angle), turned(normal, angle)) if angle else (place, normal)
            place = place + middle
            self.grid(place, normal, light(face, place, u, v), color, pattern, own[face] if isinstance(own, dict) else own)

    def arrays(self):
        if not self.corners:
            return np.zeros(0, CORNER), np.zeros(0, np.uint32)
        return np.concatenate(self.corners), np.concatenate(self.triangles).astype(np.uint32)


# The room and its things

def walls(now, atlas):
    """The six sides of the room, seen only from inside: a wall between the eye and the room is not there."""
    shape, half = Shape(atlas), np.array([now["width"], now["depth"], now["height"]]) / 2
    v, u = np.mgrid[0:2, 0:2].astype("f4")
    for face, corner, right, down in ROOM:
        corner, right, down = corner * half + (0, 0, half[2]), right * half, down * half
        normal = np.cross(right, down)
        normal, color = normal / np.linalg.norm(normal), paint(**now["surfaces"][face])
        shape.grid(corner + u[..., None] * right + v[..., None] * down, normal, atlas.at(("", 0, face), u, v), color, FLOOR if face == "floor" else PLAIN)
        if face in ("floor", "ceiling"):
            continue
        # a skirting board along its foot: a front and a top, which the wall's own light falls on
        high, out, foot = min(60., now["height"] * .03), normal * 10, corner + down
        above, board = 1 - high / now["height"], tuple(min(1., c * 1.18) for c in color)
        shape.grid(foot + out + u[..., None] * right + (1 - v)[..., None] * (0, 0, high), normal, atlas.at(("", 0, face), u, 1 - (1 - v) * (1 - above)), board)
        shape.grid(foot + (0, 0, high) + u[..., None] * right + v[..., None] * out, np.array((0., 0., 1.)), atlas.at(("", 0, face), u, np.full_like(v, above)), board)
    return shape


def thing(one, atlas, lights=()):
    """One piece of furniture. `lights`: [(device, points of each light in the thing, number of its first light, how it is placed)]
    of the devices on it, or of the one that it is; placed is (shaped device, place on the desk, height above the top) or None."""
    kind, shape = KINDS[one["kind"]], Shape(atlas)
    own = next(((device, points, first) for device, points, first, placed in lights if not placed), None)
    whole = own and len(own[0].leds) == 1 and one["kind"] in LAMPS
    models.furniture(shape, atlas, one, kind.shape(one["size"], one["details"]), (own[2], 1.) if whole else (0., 0.))
    wide, deep, high = one["size"]

    def on_top(face, place, u, v):
        return atlas.at((one["id"], 0, "top"), place[..., 0] / wide + .5, place[..., 1] / deep + .5)
    for device, points, first, placed in lights:
        if placed:
            _device(shape, device, points, first, *placed, high, on_top)
        elif not whole:
            _pieces(shape, points, first, one["details"].get("band", 10.), on_top)
    if one.get("path") and not lights:  # a strip that is none of the user's lights
        for a, b in zip(np.array(one["path"], float), np.array(one["path"][1:], float)):
            band = one["details"]["band"]
            up = abs(b - a)[2] > abs(b - a)[:2].sum()
            shape.block((a + b) / 2, (band, 5, abs(b - a)[2]) if up else (np.linalg.norm(b - a), 5, band), 1.5, linear(room.shaded(one["color"], 1.)), on_top,
                        angle=0. if up else math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), count=1)
    return shape


def _pieces(shape, points, first, width, light, high=5., closed=False):
    """Lit pieces along the points of a strip or a rim, or around single lights."""
    every = np.array([p for light_ in points for p in light_], float)
    which = [first + i for i, light_ in enumerate(points) for _ in light_]
    if len(every) == 1:
        shape.block(every[0], (width * 2, width * 2, high), 2, DARK, light, own=(which[0], 1.3), count=1)
        return
    ends = [(i, (i + 1) % len(every)) for i in range(len(every) - (not closed))]
    usual = np.median([np.linalg.norm(every[j] - every[i]) for i, j in ends])
    for i, j in ends:
        a, b = every[i], every[j]
        if not 0 < np.linalg.norm(b - a) < 2.5 * usual:  # nothing between two separate rows, but they still shine themselves
            for one in {i, j}:
                shape.block(every[one], (width, width, high), 1.5, DARK, light, own=(which[one], 1.3), count=1)
            continue
        middle = (a + b) / 2
        for start, end, lamp in [(a, b, which[i])] if which[i] == which[j] else [(a, middle, which[i]), (middle, b, which[j])]:
            way = end - start
            if abs(way[2]) > abs(way[0]) + abs(way[1]):  # up a wall
                size, angle = (width, high, abs(way[2]) + .5), 0
            else:
                size, angle = (np.linalg.norm(way) + width * .4, width, high), math.degrees(math.atan2(way[1], way[0]))  # a little longer, to close the corners
            shape.block((start + end) / 2, size, 1.5, DARK, light, angle=angle, own=(lamp, 1.3), count=1)


def _device(shape, device, points, first, made, place, above, high, light):
    """A device as it lies on the desk: its body, its keys, and what shines. `above` the top, `high` is that of the desk."""
    tall = TALL.get(device.kind, TALL["other"])
    if device.kind == "strip":
        _pieces(shape, points, first, max(8., device.height), light)
        return
    body, low = tall * .5 if device.kind in ("keyboard", "keypad") else max(1., tall - 1), high + above
    spots, sx, sy = keycaps.spots(device), made.width / device.width, made.height / device.height
    form = bodies.form(device, spots)

    def put(grids, color, own=(0., 0.)):
        """Grids around the middle of the device, z up from what it lies on."""
        for found, normal in models.turn(grids, place.angle):
            found, normal = models.outward(found + (place.x, place.y, low), normal)
            shape.grid(found, normal, light("top", found, None, None), color, PLAIN, own)

    def shaded(parts, color):
        for grids, shade in parts:
            put(grids, tuple(c * shade for c in color))
    if form == "mouse":
        shaded(models.mouse(made.width, made.height, body), tuple(c * 2 for c in BODY))
    elif form == "headset":
        cups = [(c.center().x() * sx - made.width / 2, c.center().y() * sy - made.height / 2, c.width() * sx, c.height() * sy)
                for c in bodies.cups(device.width, device.height)]
        shaded(models.headset(cups, made.width, made.height, body), BODY)
    elif form == "ring":
        middle, radius, band = bodies.ring(device)
        shaded(models.ring((middle[0] * sx - made.width / 2, middle[1] * sy - made.height / 2), radius * min(sx, sy), band * min(sx, sy), body), BODY)
    elif form == "lamp":
        foot, dome = models.lamp(min(made.width, made.height) * .9, body)
        put(foot, BODY)
        put(dome, CAP, (first + spots[0].light, 1.))
    else:
        edge = {"mousepad": 1.5, "strip": 1.}.get(form, 5.)
        put(models.slab((-made.width / 2, -made.height / 2, 0), (made.width / 2, made.height / 2, body), edge), BODY)
        if form == "keyboard":   # a lip along the back, above the body and below the keys
            put(models.slab((-made.width / 2 + 3, -made.height / 2 + 1, body - 1), (made.width / 2 - 3, -made.height / 2 + 7, body + 3), 2), tuple(c * 1.6 for c in BODY))

    def at(x, y):
        a, b = room.turned(x * sx - made.width / 2, y * sy - made.height / 2, place.angle)
        return place.x + a, place.y + b
    rest = []
    for s in spots:
        if not s.cap:
            if form != "lamp":   # whose diffuser shines as a whole
                rest.append(s.light)
            continue
        x, y = at(s.x + s.w / 2, s.y + s.h / 2)
        w, h, number = s.w * sx, s.h * sy, first + s.light
        shape.block((x, y, low + body + .5), (w - .6, h - .6, 1), .4, DARK, light, angle=place.angle, own=(number, 1.1), count=1)
        shape.block((x, y, low + body + 1 + tall * .2), (w - 2.6, h - 2.6, tall * .4), 1.6, CAP, light, angle=place.angle, count=1,
                    own={"top": (number, .38), "bottom": (number, 0.), **dict.fromkeys(("front", "back", "left", "right"), (number, .22))})
    if rest:
        def height(x, y):
            if form != "mouse":
                return low + body + .5
            return low + models.mouse_height(*room.turned(x - place.x, y - place.y, -place.angle), made.width, made.height, body) + .5
        shown = [[(x, y, height(x, y)) for x, y, _ in points[i]] for i in rest]
        if form in ("mouse", "headset"):   # dots, as their tops are not flat
            for i, light_ in zip(rest, shown):
                for point in light_:
                    shape.block(point, (9, 9, 2.4), 1, DARK, light, own=(first + i, 1.2), round_=True)
        elif len(rest) == 1 and len(shown[0]) == 1:
            shape.block(shown[0][0], (*[min(made.width, made.height) * .3] * 2, 3), 1.5, DARK, light, own=(first + rest[0], 1.2), round_=True)
        elif len(rest) == 1:
            _pieces(shape, shown, first + rest[0], 5., light, 3., closed=device.kind == "mousepad")
        else:
            for i, light_ in zip(rest, _runs(shown)):
                shape.block(light_[0], light_[1], 1, DARK, light, angle=light_[2], own=(first + i, 1.2), count=1)


def _runs(lights):
    """[(middle, size, angle)] of lights with one point each: each piece reaches half way to the nearest other one."""
    places = np.array([light[0] for light in lights], float)
    gaps = np.linalg.norm(places[:, None] - places[None], axis=-1) + np.eye(len(places)) * 1e9
    for i, place in enumerate(places):
        j = int(gaps[i].argmin())
        way = places[j] - place
        yield place, (min(gaps[i, j], 60.) - .5, 5., 2.), math.degrees(math.atan2(way[1], way[0]))


def frame(size, thick):
    """The edges of a box from its bottom up: shown around what is chosen."""
    shape, half = Shape(Atlas()), np.array(size) / 2 + thick
    for axis in range(3):
        a, b = (i for i in range(3) if i != axis)
        for p in (-1, 1):
            for q in (-1, 1):
                middle, long = np.zeros(3), np.full(3, thick)
                middle[a], middle[b], long[axis] = p * half[a], q * half[b], 2 * half[axis] + thick
                shape.block(middle + (0, 0, size[2] / 2), long, thick / 3, (1., .74, .34), lambda face, place, u, v: np.zeros((*u.shape, 2)), own=(-1., 1.), count=1)
    return shape


def owned(now, data, devices, first):
    """{thing id: `lights` for thing()} of the room now. `first`: {device id: number of its first light}."""
    found, at = {}, room.world(now)
    whole = {**data, "rooms": {"current": "room", "rooms": {"room": now}}}
    known, boards = {d.id: d for d in devices}, {t["id"]: t for t in now["things"] if t["kind"] == "desk"}
    for id, spot in room.spots(whole, devices).items():
        x, y, z, angle = at[spot.owner]
        local = [[(*room.turned(a - x, b - y, -angle), c - z) for a, b, c in points] for points in spot.points]
        placed = None
        if spot.owner in boards and not any(t.get("device") == id for t in now["things"]):
            name = boards[spot.owner]["desk"]
            made, place = desk.places({**data["desk"], "current": name}, devices, everything=True)[id]
            entry = next((e for e in data["desk"]["arrangements"][name]["devices"] if e["id"] == id), {})
            placed = made, place, max(0., entry.get("z", 0.))
        found.setdefault(spot.owner, []).append((known[id], local, first[id], placed))
    order = [d.id for d in devices]
    for lights in found.values():
        lights.sort(key=lambda one: order.index(one[0].id))
    return found


if __name__ == "__main__":  # python3 -m v4.window.mesh
    def volume(shape):
        """By the divergence theorem, which also shows whether every triangle looks outward."""
        corners, triangles = shape.arrays()
        a, b, c = (corners["place"][triangles[i::3]][:, TO_QT].astype(float) for i in range(3))
        return float((a * np.cross(b, c)).sum() / 6)
    empty = Atlas()
    for round_, size, want in ((False, (300, 200, 100), 6e6), (True, (300, 300, 100), math.pi * 150 ** 2 * 100)):
        shape = Shape(empty)
        shape.block((0, 0, 0), size, 1., (1, 1, 1), lambda face, place, u, v: empty.at((), u, v), round_=round_)
        assert abs(volume(shape) / want - 1) < .02, (volume(shape), want)
        corners, triangles = shape.arrays()
        a, b, c = (corners[triangles[i::3]] for i in range(3))
        out = np.cross((b["place"] - a["place"])[:, TO_QT], (c["place"] - a["place"])[:, TO_QT])
        assert ((out * a["normal"][:, TO_QT]).sum(-1) > -1e-3).all(), "the normals look the same way as the triangles"
    data = {"desk": desk.clean(None)[0]}
    now = room.starter(data["desk"])
    lamp = room.new(now, data["desk"], "bulb")
    now["things"].append(lamp)
    lit = owned(now, data, [scene.BLACKWIDOW_V4, scene.GOLIATHUS], {scene.BLACKWIDOW_V4.id: 0, scene.GOLIATHUS.id: 132})
    corners, _ = thing(now["things"][0], empty, lit["desk"]).arrays()
    assert set(corners["own"][:, 0]) == set(range(133)), "every light of the desk is somewhere"
    top = corners["place"][:, 2].max()
    assert 740 < top < 780, top
    print("ok:", len(corners), "corners on the desk")
