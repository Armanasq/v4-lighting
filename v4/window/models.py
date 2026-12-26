"""What the furniture of the room and the devices on the desk look like, drawn over the plain parts of core/furniture.py.

Light knows only those parts: a detail drawn here takes the light of the surface of a part that it sits on, so nothing
that is computed changes. A grid is (places, normals), both rows x columns x 3; which way it winds does not matter.
"""
import functools
import math
import random
import zlib

import numpy as np

from ..core import room
from ..engine.room_light import linear

PLAIN, FLOOR, WOOD, FABRIC = 1., .5, .25, .75   # what is drawn on a surface, in the fourth value of its color
AXES = {"right": (1, 0, 0), "left": (-1, 0, 0), "front": (0, 1, 0), "back": (0, -1, 0), "top": (0, 0, 1), "bottom": (0, 0, -1)}


# Shapes

def _line(low, high, edge, cuts):
    """Where the lines of one side are, closer together where it is rounded."""
    turns = edge * np.tan(np.pi / 4 * np.arange(2, 0, -1) / 2)
    return np.concatenate([low + edge - turns, np.linspace(low + edge, high - edge, cuts + 2), high - edge + turns[::-1]])


def cross(a, b):
    """np.cross, which takes three times as long for the many small grids here."""
    return a[..., (1, 2, 0)] * b[..., (2, 0, 1)] - a[..., (2, 0, 1)] * b[..., (1, 2, 0)]


def slab(low, high, edge=4., cuts=0):
    """A box with rounded edges between two corners. `cuts`: more lines across each side, so that it can be bent."""
    low, high = np.array(low, float), np.array(high, float)
    middle, size = (low + high) / 2, tuple(np.round(high - low, 2).tolist())
    return [(place + middle, normal) for place, normal in _box(size, edge, cuts)]


@functools.lru_cache(512)
def _box(size, edge, cuts):
    """slab() around zero, made once for each size. Not to be written into."""
    high = np.array(size) / 2
    low, edge = -high, max(.05, min(edge, .45 * min(size)))
    found = []
    for axis in range(3):
        a, b = (i for i in range(3) if i != axis)
        u, v = np.meshgrid(_line(low[a], high[a], edge, cuts), _line(low[b], high[b], edge, cuts))
        for end in (low[axis], high[axis]):
            flat = np.empty((*u.shape, 3))
            flat[..., a], flat[..., b], flat[..., axis] = u, v, end
            inner = flat.clip(low + edge, high - edge)
            out = flat - inner
            normal = out / np.linalg.norm(out, axis=-1, keepdims=True)
            found.append((inner + edge * normal, normal))
    return found


def loft(rings, pieces=24, square=1.):
    """A surface through ellipses lying flat. rings: [(z, half width, half depth, x, y)], from the top down.
    square: under 1 makes the ellipses nearer to rectangles."""
    turn = np.linspace(0, 2 * np.pi, pieces + 1)
    c, s = np.cos(turn), np.sin(turn)
    c, s = np.sign(c) * np.abs(c) ** square, np.sign(s) * np.abs(s) ** square
    place = np.array([np.stack([x + a * c, y + b * s, np.full(pieces + 1, float(z))], -1) for z, a, b, x, y in rings])
    down, around = np.gradient(place, axis=0), np.gradient(place, axis=1)
    around[:, 0] = around[:, -1] = (around[:, 0] + around[:, -1]) / 2   # the seam
    normal = cross(down, around)
    length = np.linalg.norm(normal, axis=-1, keepdims=True)
    normal = np.where(length > 1e-9, normal / np.maximum(length, 1e-9), (0., 0., 1.))
    middle = np.array([(x, y) for _, _, _, x, y in rings])[:, None]
    if ((place[..., :2] - middle) * normal[..., :2]).sum() < 0:
        normal = -normal
    return [(place, normal)]


def disc(middle, wide, deep, z0, z1, round_=2., pieces=24):
    """An upright cylinder, closed, with rounded rims. middle: x, y."""
    x, y, a, b = *middle, wide / 2, deep / 2
    r = max(.05, min(round_, .9 * a, .9 * b, .48 * (z1 - z0)))
    bend = [(math.sin(p), math.cos(p)) for p in (0, math.pi / 4, math.pi / 2)]
    rings = [(z1, 0., 0., x, y)] + [(z1 - r + r * c, a - r + r * s, b - r + r * s, x, y) for s, c in bend]
    rings += [(z0 + r - r * c, a - r + r * s, b - r + r * s, x, y) for s, c in reversed(bend)] + [(z0, 0., 0., x, y)]
    found = []
    for first, last in ((0, 2), (1, 7), (6, 8)):   # top, side and bottom apart, so that each takes its own light
        place, normal = loft(rings, pieces)[0]
        flat = (0., 0., 1.) if last == 2 else (0., 0., -1.) if first == 6 else None
        normal = normal[first:last] if flat is None else np.broadcast_to(flat, place[first:last].shape)
        found.append((place[first:last], normal))
    return found


def facing(middle, wide, high, thick, round_=2., pieces=20):
    """A disc that stands and looks to the front. middle: its middle."""
    x, y, z = middle
    return [(np.stack([p[..., 0] + x, p[..., 2] + y, z - p[..., 1]], -1), np.stack([n[..., 0], n[..., 2], -n[..., 1]], -1))
            for p, n in disc((0, 0), wide, high, -thick / 2, thick / 2, round_, pieces)]


def tube(points, wide, pieces=8):
    """A round bar along the points."""
    points = np.array(points, float)
    along = np.gradient(points, axis=0)
    along /= np.linalg.norm(along, axis=-1, keepdims=True)
    side = np.cross(along, (0., 0., 1.))
    flat = np.linalg.norm(side, axis=-1) < .2
    side[flat] = np.cross(along[flat], (0., 1., 0.))
    side /= np.linalg.norm(side, axis=-1, keepdims=True)
    other = np.cross(side, along)
    turn = np.linspace(0, 2 * np.pi, pieces + 1)[None, :, None]
    normal = np.cos(turn) * side[:, None] + np.sin(turn) * other[:, None]
    return [(points[:, None] + wide / 2 * normal, normal)]


def turn(grids, angle, middle=(0, 0, 0)):
    """The grids turned around the upright line through `middle`, in degrees."""
    c, s, middle = math.cos(math.radians(angle)), math.sin(math.radians(angle)), np.array(middle, float)
    matrix = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    return [((p - middle) @ matrix + middle, n @ matrix) for p, n in grids]


def bend(grids, middle, half, by):
    """The sides of something `2 * half` wide drawn `by` mm toward the front, like the back of a chair."""
    found = []
    for place, normal in grids:
        x = (place[..., 0] - middle) / half
        place, normal = place.copy(), np.array(normal, float)
        place[..., 1] += by * x * x
        normal[..., 0] -= 2 * by * x / half * normal[..., 1]
        found.append((place, normal / np.linalg.norm(normal, axis=-1, keepdims=True)))
    return found


def outward(place, normal):
    """The grid, wound so that it is seen from the side that its normals look to."""
    normal = np.broadcast_to(normal, place.shape)
    across, down = np.diff(place, axis=1)[:-1], np.diff(place, axis=0)[:, :-1]
    if (cross(across, down) * normal[:-1, :-1]).sum() < 0:
        return place[:, ::-1], normal[:, ::-1]
    return place, normal


# Devices on the desk, around their middle, z up from the desk. What shines on them is put there by mesh.py

MOUSE = ((0, 1.), (.4, .96), (.72, .84), (.92, .58), (1., .3))   # how far out, and how high the back of a mouse is there


def mouse_height(x, y, wide, deep, high):
    out = math.hypot(2 * x / wide, 2 * y / deep)
    return high * float(np.interp(out, *zip(*MOUSE)))


def mouse(wide, deep, high):
    """[(grids, shade)]: the shell, the split of its buttons and its wheel. The buttons are at the back."""
    rings = [(high, 0, 0, 0, 0)] + [(high * z, wide / 2 * out, deep / 2 * out, 0, 0) for out, z in MOUSE[1:]]
    shell = loft(rings + [(high * .06, wide * .48, deep * .48, 0, 0), (0, wide * .43, deep * .44, 0, 0)], 32, .86)

    def over(x, y):
        return x, y, mouse_height(x, y, wide, deep, high) + .3
    split = tube([over(0, y) for y in np.linspace(-deep * .47, -deep * .06, 7)], 1.8, 5)
    across = tube([over(x, -deep * .06 + abs(x) * .18) for x in np.linspace(-wide * .42, wide * .42, 9)], 1.4, 5)
    y, size = -deep * .27, min(24., deep * .2)
    z = mouse_height(0, y, wide, deep, high) - size * .22
    wheel = turn(facing((0, y, z), size, size, min(10., wide * .16), 3, 18), 90, (0, y, 0))
    return [(shell, 1.), (split + across, .2), (wheel, 2.6)]


def headset(cups, wide, deep, high):
    """[(grids, shade)]: it hangs on a stand. cups: [(x, y, width, depth)] as seen from above, `high` their top."""
    low = high * .42
    found = [(disc((0, 0), wide * .46, deep * .46, 0, 10, 5, 28), .8), (disc((0, 0), 16, 16, 6, high + 22, 3, 12), 1.6),
             (disc((0, 0), 46, 30, high + 18, high + 30, 5, 16), 1.)]
    ends = []
    for x, y, w, d in cups:
        x, way = x * 1.18, 1. if x > 0 else -1.   # hanging, they are farther apart than lying flat
        middle, tall = (low + high - 1) / 2, high - 1 - low
        for at, wide, up, thick, shade in ((x, d * .92, tall, w * .42, 1.3), (x - way * w * .27, d * .8, tall * .86, w * .2, .5)):   # shell, cushion
            found.append((turn(facing((at, y, middle), wide, up, thick, min(14., thick * .45), 28), 90, (at, y, 0)), shade))
        ends.append((x, y))
    if len(ends) == 2:
        (x0, y0), (x1, y1) = ends
        for off, width, shade in ((0., 19., 1.3), (-8., 11., .5)):
            arc = [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, high - 14 + (50 + off) * math.sin(math.pi * t) ** .8) for t in np.linspace(0, 1, 25)]
            found.append((tube(arc, width, 8), shade))
    return found


def ring(middle, radius, band, high):
    """[(grids, shade)]: a round tube on three feet."""
    thick = min(band, high * .8)
    z = high - thick / 2 - 1
    found = [(tube([(middle[0] + radius * math.cos(t), middle[1] + radius * math.sin(t), z) for t in np.linspace(0, 2 * np.pi, 49)], thick, 12), 1.)]
    for k in range(3):
        t = 2 * np.pi * k / 3 + np.pi / 2
        found.append((disc((middle[0] + radius * math.cos(t), middle[1] + radius * math.sin(t)), thick * .8, thick * .8, 0, z, 2, 10), .6))
    return found


def lamp(wide, high):
    """(the foot, the diffuser over it) of a single light."""
    r, foot = wide / 2, high * .35
    dome = [(foot + (high - foot) * math.cos(p), r * .92 * math.sin(p), r * .92 * math.sin(p), 0, 0) for p in np.linspace(0, np.pi / 2, 7)]
    return disc((0, 0), wide, wide, 0, foot, 4, 28), loft(dome, 28)


# Where their light comes from

def light(atlas, id, number, part, place, face):
    """The places in the picture of the light for places that lie on or before this surface of a part."""
    low, high = np.array(part.low, float), np.array(part.high, float)
    size = high - low
    x, y, z = (place[..., i] for i in range(3))
    down = (high[2] - z) / size[2]
    if face in ("top", "bottom"):
        u = (x - low[0]) / size[0] if face == "top" else (high[0] - x) / size[0]
        v = (y - low[1]) / size[1]
    elif part.shape == "cylinder":
        middle = (low + high) / 2
        u = np.arctan2(-(y - middle[1]) / size[1], (x - middle[0]) / size[0]) / (2 * np.pi)
        mean = math.atan2(float(np.sin(2 * np.pi * u).sum()), float(np.cos(2 * np.pi * u).sum())) / (2 * np.pi)
        u, v, face = mean % 1 + (u - mean + .5) % 1 - .5, down, "side"   # without a jump where the angles begin anew
    else:
        u = {"front": x - low[0], "back": high[0] - x, "left": y - low[1], "right": high[1] - y}[face]
        u, v = u / size[0 if face in ("front", "back") else 1], down
    return atlas.at((id, number, face), u, v)


class Drawn:
    """One thing that is being drawn into a Shape of mesh.py."""
    def __init__(self, shape, atlas, one, parts, color):
        self.shape, self.atlas, self.one, self.parts, self.color = shape, atlas, one, parts, color

    def paint(self, shade, color=None):
        return linear(room.shaded(self.color if color is None else color, shade))

    def add(self, grids, host, shade=1., color=None, *, pattern=PLAIN, own=(0., 0.), face=None):
        """host: the number of the part whose light it takes. face: of that part, else the one the grid looks to most."""
        rgb = self.paint(shade, color)
        for place, normal in grids:
            place, normal = outward(place, normal)
            mean = normal.reshape(-1, 3).mean(0)
            seen = face or (max(AXES, key=lambda name: float(np.dot(AXES[name], mean))) if np.abs(mean).max() > .35 else "front")
            found = light(self.atlas, self.one["id"], host, self.parts[host], place, seen)
            self.shape.grid(place, normal, found, rgb, pattern, own)

    def box(self, low, high, host, shade=1., edge=4., color=None, *, cuts=0, **more):
        if all(b - a > .2 for a, b in zip(low, high)):
            self.add(slab(low, high, edge, cuts), host, shade, color, **more)


# The furniture. Each gets the thing as it is drawn, its size, and what a lit part of it shines with.

def _board(d, w, deep, high, lit):
    top, legs = d.parts[0], d.parts[1:5]
    d.box(top.low, top.high, 0, 1., 4, pattern=WOOD)
    under = top.low[2]
    for number, leg in enumerate(legs, 1):
        d.box(leg.low, leg.high, number, .6, min(6., (leg.high[0] - leg.low[0]) / 4))
        (x0, y0, _), (x1, y1, _) = leg.low, leg.high
        d.box((x0 - 1.5, y0 - 1.5, 0), (x1 + 1.5, y1 + 1.5, 12), number, .3, 3)
    wide = legs[0].high[0] - legs[0].low[0]
    x, y, rail = w / 2 - wide, deep / 2 - wide, min(70., under * .15)
    if x > 20 and y > 20 and rail > 10:   # the apron under the board, set back into the legs
        for side in (-1, 1):
            d.box((-x, side * (y + wide * .5) - 10, under - rail), (x, side * (y + wide * .5) + 10, under), 0, .55, 2, face="front")
            d.box((side * (x + wide * .5) - 10, -y, under - rail), (side * (x + wide * .5) + 10, y, under), 0, .55, 2)


def _chair(d, w, deep, high, lit):
    foot, column, seat, back = d.parts[:4]
    reach = min(w, deep) / 2
    wheel = min(52., reach * .3)
    for k in range(5):
        angle = 72 * k + 90
        x, y = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        far = reach - wheel / 2
        d.add(tube([(0, 0, wheel + 22), (x * far * .55, y * far * .55, wheel + 8), (x * far, y * far, wheel + 2)], 30, 8), 0, .9)
        d.add(turn(facing((x * far, y * far, wheel / 2), wheel, wheel, wheel * .62, 8, 14), angle + 90, (x * far, y * far, 0)), 0, .45)
    d.add(disc((0, 0), 90, 90, wheel + 4, wheel + 42, 10, 20), 0, .8)
    z0, z1 = wheel + 40, seat.low[2]
    d.add(disc((0, 0), 66, 66, z0, z0 + (z1 - z0) * .55, 4, 16), 1, .55)
    d.add(disc((0, 0), 40, 40, z0 + (z1 - z0) * .5, z1, 1, 12), 1, 1.9)
    x, (_, y0, z0), (_, y1, z1) = seat.high[0], seat.low, seat.high
    d.box((-x * .5, y0 + (y1 - y0) * .2, z0 - 25), (x * .5, y1 - (y1 - y0) * .2, z0 + 5), 2, .45, 8)
    d.box((-x, y0, z0), (x, y1, z1), 2, 1.05, (z1 - z0) * .48, pattern=FABRIC, cuts=2)
    (bx0, by0, bz0), (bx1, by1, bz1) = back.low, back.high
    thick, rise = by1 - by0, bz1 - bz0
    start = bz0 + min(70., rise * .15)
    plate = slab((bx0 * .94, by0, start), (bx1 * .94, by0 + thick * .9, bz1), thick * .45, cuts=5)
    d.add(bend(plate, 0, bx1, thick * .7), 3, 1.0, pattern=FABRIC)
    pad = slab((bx0 * .66, by0 + thick * .6, start + rise * .06), (bx1 * .66, by0 + thick * 1.12, start + rise * .34), thick * .26, cuts=4)
    d.add(bend(pad, 0, bx1, thick * .7), 3, 1.2, pattern=FABRIC)
    d.box((-34, by0 + 8, z0 - 10), (34, by0 + thick * .55, start + rise * .2), 3, .5, 10)
    arm = min(210., (bz1 - z1) * .34)
    for side in (-1, 1):
        at = side * (x + 16)
        d.box((at - 17, y0 + (y1 - y0) * .3, z0), (at + 17, y0 + (y1 - y0) * .44, z1 + arm), 2, .5, 8)
        d.box((min(at, side * x * .8), y0 + (y1 - y0) * .32, z0), (max(at, side * x * .8), y0 + (y1 - y0) * .42, z0 + 22), 2, .5, 6)
        d.box((at - 36, y0 + (y1 - y0) * .14, z1 + arm - 6), (at + 36, y0 + (y1 - y0) * .76, z1 + arm + 28), 2, .65, 16)


def _monitor(d, w, deep, high, lit):
    screen, neck, foot = d.parts[:3]
    (x0, y0, z0), (x1, y1, z1) = screen.low, screen.high
    thick, tall = y1 - y0, z1 - z0
    edge, chin = min(9., w * .02), min(22., tall * .07)
    d.box((x0, y0 + thick * .5, z0), (x1, y1, z1), 0, 1., min(5., thick * .2))
    d.box((x0 * .8, y0, z0 + tall * .12), (x1 * .8, y0 + thick * .55, z1 - tall * .12), 0, .75, thick * .3)
    d.box((x0 + edge, y1 - 1, z0 + chin), (x1 - edge, y1 + 1.2, z1 - edge), 0, 1., .4, color=0x10141C, face="front")
    d.box((-14, y1 - .5, z0 + chin * .42), (14, y1 + .8, z0 + chin * .62), 0, 1., .3, color=0x6B6E75)
    (nx0, ny0, nz0), (nx1, ny1, nz1) = neck.low, neck.high
    d.box((nx0 * .95, ny0, nz0 - 4), (nx1 * .95, ny1, nz1), 1, 1.25, 10)
    d.box((nx0 * 1.5, ny1 - 8, nz1 - 70), (nx1 * 1.5, y0 + 2, nz1 + 8), 1, .8, 5)
    (fx0, fy0, _), (fx1, fy1, fz1) = foot.low, foot.high
    middle = (ny0 + ny1) / 2
    d.add(loft([(fz1, 34, 24, 0, middle), (fz1 * .7, (fx1 - fx0) * .34, (fy1 - fy0) * .3, 0, middle * .5),
                (fz1 * .3, (fx1 - fx0) / 2, (fy1 - fy0) / 2, 0, 0), (0, (fx1 - fx0) / 2, (fy1 - fy0) / 2, 0, 0)], 28, .6), 2, 1.1)


def _tv(d, w, deep, high, lit):
    y, edge, chin = deep / 2, min(10., w * .015), min(20., high * .04)
    d.box((-w / 2, -y * .2, 0), (w / 2, y, high), 0, 1., 4)
    d.box((-w * .36, -y, high * .08), (w * .36, -y * .1, high * .62), 0, .8, 12)
    d.box((-w / 2 + edge, y - 1, chin), (w / 2 - edge, y + 1.2, high - edge), 0, 1., .4, color=0x0D1118, face="front")
    d.box((-26, y - .5, chin * .35), (26, y + .8, chin * .65), 0, 1., .3, color=0x6B6E75)


def _pc(d, w, deep, high, lit):
    x, y, foot = w / 2, deep / 2, min(16., high * .04)
    for side in (-1, 1):
        for end in (-1, 1):
            d.add(disc((side * (x - 30), end * (y - 40)), 34, 46, 0, foot + 2, 4, 14), 0, .35)
    d.box((-x, -y, foot), (x, y - 6, high), 0, 1., 8)
    d.box((-x + 4, y - 8, foot + 4), (x - 4, y, high - 4), 0, .8, 5)   # the front panel
    count = max(3, int((w - 50) // 16))
    for i in range(count):
        at = -x + 26 + (w - 52) * i / (count - 1)
        d.box((at - 3.5, y - 1, high * .1), (at + 3.5, y + 1.5, high * .76), 0, .3, 1.2, face="front")
    d.box((-x + 26, y - 1, high * .86), (x - 26, y + 1, high * .875), 0, 1.5, .8, face="front")
    d.add(disc((x - 40, y - 45), 24, 24, high - 1, high + 3, 2, 16), 0, 2.4)
    for i in range(int((deep * .5) // 22)):   # air leaves at the top
        at = -y + 40 + i * 22
        d.box((-x + 30, at, high - 1), (x - 30, at + 8, high + 1), 0, .35, 1)
    for side in (-1, 1):   # a window in one side, a plain panel in the other
        if side < 0:
            d.box((-x - 1, -y + 28, foot + 28), (-x + 1, y - 40, high - 28), 0, 1., .5, color=0x0C0F15, face="left")
        else:
            d.box((x - 1, -y + 16, foot + 16), (x + 1, y - 24, high - 16), 0, 1.12, .8, face="right")


def _speakers(d, w, deep, high, lit):
    for number, part in enumerate(d.parts[:2]):
        (x0, y0, _), (x1, y1, z1) = part.low, part.high
        x, each, front = (x0 + x1) / 2, x1 - x0, y1 - 8
        d.box((x0, y0, 6), (x1, front, z1), number, .9, min(14., each * .1))
        d.box((x0 + 5, y0 + 10, 0), (x1 - 5, y1 - 10, 8), number, .4, 2)
        d.box((x0 + 4, front - 3, 10), (x1 - 4, y1, z1 - 4), number, 1.1, 6)
        big = min(each * .74, high * .46)
        low, up = high * .34, min(high - big * .28, high * .76)
        d.add(facing((x, y1 + 1, low), big, big, 4, 2, 28), number, .45, face="front")
        d.add(facing((x, y1 + 2.5, low), big * .78, big * .78, 3, 1.5, 28), number, 1.25, face="front")
        d.add(facing((x, y1 + 4, low), big * .3, big * .3, 6, 3, 18), number, .7, face="front")
        d.add(facing((x, y1 + 1, up), big * .5, big * .5, 4, 2, 22), number, .45, face="front")
        d.add(facing((x, y1 + 3, up), big * .24, big * .24, 6, 3, 16), number, 1.5, face="front")
        d.add(facing((x, y1 + .5, high * .09), each * .12, each * .12, 2, 1, 12), number, .3, face="front")


def _shelf(d, w, deep, high, lit):
    for number, part in enumerate(d.parts):
        (x0, y0, z0), (x1, y1, z1) = part.low, part.high
        if number == 2:   # the back wall, a thin darker sheet
            d.box(part.low, part.high, number, .86, .5)
        else:
            d.box(part.low, part.high, number, 1. if number < 2 else 1.04, 1.5)
        if number > 3 and z1 < high - 1:   # pins that hold a board
            for side in (x0, x1):
                for end in (y0 + 30, y1 - 30):
                    d.box((side - 4, end - 4, z0 - 7), (side + 4, end + 4, z0 + 1), number, .5, 1.5)
    inside = d.parts[1].low[0]
    d.box((-inside, deep / 2 - 24, 0), (inside, deep / 2 - 12, min(60., high * .05)), 3, .85, 1.5, face="front")


def _sofa(d, w, deep, high, lit):
    seat, back, *arms = d.parts   # without arms there are two parts
    x, y = w / 2, deep / 2
    legs, top = seat.low[2], seat.high[2]
    cushion = min(150., (top - legs) * .42)
    if legs > 8:
        for side in (-1, 1):
            for end in (-1, 1):
                at = side * (x - 60), end * (y - 60)
                d.add(loft([(legs + 4, 28, 28, *at), (0, 17, 17, *at)], 14), 0, 1., color=0x3A2A1E)
    x0, x1, y0, y1 = seat.low[0], seat.high[0], seat.low[1], seat.high[1]
    d.box((x0 - 4, y0 - 6, legs), (x1 + 4, y1 - 6, top - cushion + 6), 0, .82, 14, pattern=FABRIC)
    count = max(1, round((x1 - x0) / 620))
    each = (x1 - x0) / count
    behind, thick = back.high[1], back.high[1] - back.low[1]
    d.box((back.low[0], back.low[1], legs), (back.high[0], behind - thick * .42, back.high[2] - 30), 1, .82, min(60., thick * .3), pattern=FABRIC)
    for i in range(count):
        a, b = x0 + i * each + 3, x0 + (i + 1) * each - 3
        d.box((a, behind - 20, top - cushion), (b, y1 + 8, top), 0, 1.06, cushion * .4, pattern=FABRIC, cuts=1)
        d.box((a, behind - thick * .6, top - 10), (b, behind + thick * .2, back.high[2] + 10), 1, 1.02, min(95., thick * .42), pattern=FABRIC, cuts=1)
    for number, arm in enumerate(arms, 2):
        (a0, b0, c0), (a1, b1, c1) = arm.low, arm.high
        if a1 - a0 < 10:
            continue
        roll = min(85., (a1 - a0) * .5, (c1 - c0) * .3)
        d.box((a0, b0 - 8, c0), (a1, b1, c1), number, .94, roll, pattern=FABRIC, cuts=1)


def _bed(d, w, deep, high, lit):
    head, frame, mattress = d.parts[:3]
    x, y = w / 2, deep / 2
    d.box((head.low[0], head.low[1], 80), head.high, 0, 1., 22, pattern=FABRIC)
    pad = head.high[2] - mattress.high[2]
    if pad > 120:
        for i in range(2):
            a = head.low[0] + 40 + i * (w - 80) / 2
            d.box((a + 6, head.high[1] - 8, mattress.high[2] - 40), (a + (w - 80) / 2 - 6, head.high[1] + 18, head.high[2] - 40), 0, 1.25, 20, pattern=FABRIC)
    for side in (-1, 1):
        d.box((side * (x - 4) - 26, head.low[1] + 4, 0), (side * (x - 4) + 26, head.high[1] - 4, 80), 0, 1., 8, color=0x3A2A1E)
        d.box((side * (x - 50) - 26, y - 76, 0), (side * (x - 50) + 26, y - 24, frame.low[2] + 4), 1, 1., 8, color=0x3A2A1E)
    d.box(frame.low, frame.high, 1, 1.05, 14, pattern=FABRIC)
    d.box(mattress.low, mattress.high, 2, 1.04, min(55., (mattress.high[2] - mattress.low[2]) * .3), pattern=FABRIC)
    top, begin = mattress.high[2], mattress.low[1]
    long = mattress.high[1] - begin
    fold = begin + long * .34
    d.box((-x - 12, fold, top - min(110., (top - mattress.low[2]) * .6)), (x + 12, y + 8, top + 46), 2, .84, 34, pattern=FABRIC, cuts=3)
    d.box((-x - 16, fold - 6, top + 8), (x + 16, fold + min(190., long * .12), top + 64), 2, 1.12, 24, pattern=FABRIC, cuts=2)
    two = w > 1150
    for i in range(2 if two else 1):
        wide = w * (.39 if two else .7)
        middle = (-w * .235 if i == 0 else w * .235) if two else 0.
        d.box((middle - wide / 2, begin + 50, top - 6), (middle + wide / 2, begin + min(440., long * .24), top + 105), 2, 1.16, 55, pattern=FABRIC, cuts=2)


def _cabinet(d, w, deep, high, lit):
    x, y = w / 2, deep / 2
    base, board = min(60., high * .08), min(28., high * .05)
    d.box((-x + 18, -y + 10, 0), (x - 18, y - 30, base), 0, .55, 3)
    d.box((-x + 3, -y, base), (x - 3, y - 16, high - board), 0, .92, 3)
    d.box((-x, -y, high - board), (x, y, high), 0, 1.04, 5)
    count = max(1, round((w - 6) / 420))
    each = (w - 6) / count
    for i in range(count):
        a, b = -x + 3 + i * each + 2, -x + 3 + (i + 1) * each - 2
        d.box((a, y - 18, base + 3), (b, y - 1, high - board - 4), 0, 1., 4, face="front")
        d.box((a + 36, y - 3, base + 39), (b - 36, y + .5, high - board - 40), 0, .93, 1.5, face="front")
        knob = b - 22 if i % 2 == 0 and i + 1 < count or count == 1 else a + 22
        d.add(tube([(knob, y + 12, high * .55), (knob, y + 12, high * .55 + min(120., high * .16))], 11, 8), 0, 1., color=0x8A8D94, face="front")
        for z in (high * .55 + 8, high * .55 + min(120., high * .16) - 8):
            d.add(tube([(knob, y - 4, z), (knob, y + 12, z)], 8, 6), 0, 1., color=0x8A8D94, face="front")


def _plant(d, w, deep, high, lit):
    pot, stem, crown = d.parts[:3]
    a, b, z = pot.high[0], pot.high[1], pot.high[2]
    d.add(loft([(z - 12, a * .84, b * .84, 0, 0), (z, a * .9, b * .9, 0, 0), (z, a, b, 0, 0), (z - min(34., z * .14), a, b, 0, 0),
                (z - min(34., z * .14), a * .93, b * .93, 0, 0), (6, a * .72, b * .72, 0, 0), (0, a * .66, b * .66, 0, 0), (0, 0, 0, 0, 0)], 28),
          0, 1., color=0xB4684A, face="front")
    d.add(loft([(z - 6, 0, 0, 0, 0), (z - 14, a * .85, b * .85, 0, 0)], 24), 0, 1., color=0x34261C, face="top")
    base, middle = crown.low[2], (crown.low[2] + crown.high[2]) / 2
    rx, ry, rz = w / 2, deep / 2, (crown.high[2] - base) / 2
    dice = random.Random(zlib.crc32(str(d.one["id"]).encode()))
    for i in range(3):
        angle = 2.1 * i + dice.random()
        d.add(tube([(0, 0, z - 20), (math.cos(angle) * 14, math.sin(angle) * 14, (z + base) / 2),
                    (math.cos(angle) * rx * .28, math.sin(angle) * ry * .28, middle + dice.uniform(-.3, .3) * rz)], 14, 6), 1, .9, color=0x6D5A3C)
    for i in range(110):
        up = -1 + 2 * (i + .5) / 110
        angle = i * 2.39996 + dice.uniform(-.3, .3)
        flat = math.sqrt(1 - up * up)
        far = dice.uniform(.42, .84) if i % 3 else dice.uniform(.15, .5)
        out = np.array([math.cos(angle) * flat, math.sin(angle) * flat, up])
        at = out * (rx, ry, rz) * far + (0, 0, middle)
        long = min(rx, rz) * dice.uniform(.34, .52)
        way = out + (dice.uniform(-.4, .4), dice.uniform(-.4, .4), dice.uniform(-.55, .25))
        way /= np.linalg.norm(way)
        side = np.cross(way, (0., 0., 1.))
        side /= max(np.linalg.norm(side), 1e-6)
        over = np.cross(side, way)
        t = np.array([0., .2, .5, .78, 1.])[:, None]
        spine = at + way * long * t - over * long * .22 * t * t   # it hangs a little at its tip
        half = long * .3 * np.sin(np.pi * (t * .9 + .05))
        half[0] = half[-1] = 0
        leaf = spine[:, None] + (side * half)[:, None] * np.array([-1., 0., 1.])[:, None]
        leaf[:, 1] -= over * long * .06   # folded along its middle
        shade = dice.uniform(.72, 1.22)
        for sign, tone in ((1., 1.), (-1., .72)):   # two sides, the lower one in its own shade
            place, normal = leaf + over * .4 * sign, np.broadcast_to(over * sign, leaf.shape)
            d.add([(place, normal)], 2, shade * tone, face="top" if over[2] * sign > .6 else "side")


def _window(d, w, deep, high, lit):
    x, y = w / 2, deep / 2
    frame, rail = min(60., w * .08), 0xE4E2DC
    for low, up in (((-x, -y, 0), (-x + frame, y, high)), ((x - frame, -y, 0), (x, y, high)),
                    ((-x + frame, -y, high - frame), (x - frame, y, high)), ((-x + frame, -y, 0), (x - frame, y, frame))):
        d.box(low, up, 0, 1., 5, color=rail, face="front")
    d.box((-x + frame, -y, frame), (x - frame, y * .2, high - frame), 0, 1., .5, face="front")   # the glass
    leaves = 2 if w > 800 else 1
    for i in range(leaves):
        a = -x + frame + i * (w - 2 * frame) / leaves
        b = a + (w - 2 * frame) / leaves
        for low, up in (((a, 0, frame), (a + frame * .6, y * .8, high - frame)), ((b - frame * .6, 0, frame), (b, y * .8, high - frame)),
                        ((a, 0, high - frame * 1.6), (b, y * .8, high - frame)), ((a, 0, frame), (b, y * .8, frame * 1.6))):
            d.box(low, up, 0, .92, 3, color=rail, face="front")
    handle = -frame * .3 if leaves == 2 else x - frame * 1.3
    d.box((handle - 7, y * .7, high * .47), (handle + 7, y + 12, high * .47 + 26), 0, 1., 4, color=0x9A9DA4, face="front")
    d.box((handle - 6, y + 2, high * .47 - 90), (handle + 6, y + 20, high * .47 + 12), 0, 1., 5, color=0x9A9DA4, face="front")
    d.box((-x - 30, -y, -28), (x + 30, y + 90, 0), 0, 1.04, 6, color=rail, face="top")   # the sill


def _door(d, w, deep, high, lit):
    x, y = w / 2, deep / 2
    frame = min(55., w * .08)
    for low, up in (((-x, -y, 0), (-x + frame, y, high)), ((x - frame, -y, 0), (x, y, high)), ((-x + frame, -y, high - frame), (x - frame, y, high))):
        d.box(low, up, 0, 1.05, 6, face="front")
    d.box((-x + frame + 3, -y, 6), (x - frame - 3, y * .5, high - frame - 3), 0, .97, 2, face="front")
    inset, bar = min(130., w * .16), 22
    for z0, z1 in ((high * .1, high * .4), (high * .47, high * .88)):
        a, b = -x + inset, x - inset
        for low, up in (((a, 0, z0), (a + bar, y * .8, z1)), ((b - bar, 0, z0), (b, y * .8, z1)), ((a + bar, 0, z1 - bar), (b - bar, y * .8, z1)), ((a + bar, 0, z0), (b - bar, y * .8, z0 + bar))):
            d.box(low, up, 0, .88, 6, face="front")
    at, z, steel = x - frame - 70, min(1050., high * .53), 0xA7AAB0
    d.add(facing((at, y * .5 + 6, z), 54, 54, 12, 4, 18), 0, 1., color=steel, face="front")
    d.add(facing((at, y * .5 + 4, z - 90), 34, 34, 8, 3, 14), 0, .8, color=steel, face="front")
    d.add(tube([(at, y * .5 + 4, z), (at, y + 34, z), (at - 18, y + 40, z), (at - 120, y + 40, z)], 19, 10), 0, 1., color=steel, face="front")
    for hinge in (high * .14, high * .5, high * .82):
        d.add(tube([(-x + frame + 2, y * .5 + 4, hinge), (-x + frame + 2, y * .5 + 4, hinge + 90)], 14, 8), 0, .8, color=steel, face="front")


def _floor_lamp(d, w, deep, high, lit):
    base, pole, shade = d.parts[:3]
    a, b = base.high[0], base.high[1]
    d.add(loft([(34, 14, 14, 0, 0), (22, a * .3, b * .3, 0, 0), (14, a * .96, b * .96, 0, 0), (8, a, b, 0, 0), (0, a * .97, b * .97, 0, 0), (0, 0, 0, 0, 0)], 32), 0, 1.3)
    d.add(disc((0, 0), pole.high[0] - pole.low[0], pole.high[1] - pole.low[1], 24, pole.high[2] + 40, 1, 12), 1, 1.6)
    z0, z1, rx, ry = shade.low[2], shade.high[2], w / 2, deep / 2
    outer = [(z1, rx * .74, ry * .74, 0, 0), ((z0 + z1) / 2, rx * .87, ry * .87, 0, 0), (z0, rx, ry, 0, 0)]
    d.add(loft(outer, 36), 2, 1., own=lit, face="side")
    inner = loft([(z, p - 4, q - 4, x, y) for z, p, q, x, y in outer], 36)
    d.add([(place, -normal) for place, normal in inner], 2, .9, own=(lit[0], lit[1] * .8), face="side")
    for z, p, q, x, y in (outer[0], outer[-1]):   # the hems
        ring = [(math.cos(t) * (p - 2), math.sin(t) * (q - 2), z) for t in np.linspace(0, 2 * np.pi, 37)]
        d.add(tube(ring, 9, 6), 2, .8, own=(lit[0], lit[1] * .6), face="side")
    d.add(disc((0, 0), 44, 44, z0 + (z1 - z0) * .4, z0 + (z1 - z0) * .72, 18, 16), 2, 1.1, own=lit, face="side")


def _bulb(d, w, deep, high, lit):
    a, b, neck = w / 2, deep / 2, high * .66
    glass = [(neck, a * .5, b * .5, 0, 0)]
    r = min(a, high * .34)
    for p in np.linspace(.28 * np.pi, np.pi, 11):
        glass.append((r + r * math.cos(p), a * math.sin(p), b * math.sin(p), 0, 0))
    glass[-1] = (0, 0, 0, 0, 0)
    d.add(loft(glass, 24), 0, 1., own=lit, face="side")
    rings = [(neck + i * high * .034, a * (.5 if i % 2 else .46), b * (.5 if i % 2 else .46), 0, 0) for i in range(8, -1, -1)]
    d.add(loft([(rings[0][0] + 3, 0, 0, 0, 0), *rings], 20), 0, 1., color=0xA9ACB2, face="side")
    d.add(disc((0, 0), a * .5, b * .5, rings[0][0], high, 3, 16), 0, 1., color=0x2A2B2F, face="side")


def _light_panel(d, w, deep, high, lit):
    x, y, rim = w / 2, deep / 2, min(10., w * .04)
    d.box((-x, -y, 0), (x, y - 5, high), 0, .35, 6)
    d.box((-x + rim, y - 7, rim), (x - rim, y, high - rim), 0, 1., 4, own=lit, face="front")


def _light_bar(d, w, deep, high, lit):
    x, y, cap = w / 2, deep / 2, min(16., w * .05)
    d.box((-x + cap, -y * .8, 0), (x - cap, y * .8, high * .5), 0, .4, 4)
    for side in (-1, 1):
        d.box((side * x - (cap if side > 0 else 0), -y, 0), (side * x + (cap if side < 0 else 0), y, high * .92), 0, .3, 5)
    d.box((-x + cap - 1, -y * .72, high * .3), (x - cap + 1, y * .72, high), 0, 1., min(y * .6, high * .34), own=lit)


MODELS = {"desk": _board, "table": _board, "chair": _chair, "monitor": _monitor, "tv": _tv, "pc": _pc, "speakers": _speakers,
          "shelf": _shelf, "sofa": _sofa, "bed": _bed, "cabinet": _cabinet, "plant": _plant, "window": _window, "door": _door,
          "floor lamp": _floor_lamp, "bulb": _bulb, "light panel": _light_panel, "light bar": _light_bar}


def _plain(d, w, deep, high, lit):
    """A kind without a drawing of its own: its parts as they are. A strip has none."""
    for number, part in enumerate(d.parts):
        (x0, y0, z0), (x1, y1, z1) = part.low, part.high
        if part.shape == "cylinder":
            d.add(disc(((x0 + x1) / 2, (y0 + y1) / 2), x1 - x0, y1 - y0, z0, z1, 5), number, part.shade)
        else:
            d.box(part.low, part.high, number, part.shade, 5)


# With fewer parts than these, some did not fit into the size, and the others are drawn as they are
PARTS = {"desk": 5, "table": 5, "chair": 4, "monitor": 3, "speakers": 2, "shelf": 4, "sofa": 2, "bed": 3, "plant": 3, "floor lamp": 3}


class _Marks:
    """Stands in for the Atlas while a thing is drawn: a place is u + 2 * the number of its surface, and v."""
    def __init__(self):
        self.keys = {}

    def at(self, key, u, v):
        number = self.keys.setdefault(key, len(self.keys))
        return np.stack([2 * number + np.clip(u, 0, 1), np.clip(v, 0, 1)], -1)


_drawn = {}   # what was drawn last. Resizing one thing moves the light of all others in the picture, not their shapes


def furniture(shape, atlas, one, parts, lit=(0., 0.)):
    """Draw one thing. lit: what a part of it that shines has as `own`, see Shape.grid."""
    if not parts:
        return
    key = (one["id"], one["kind"], tuple(one["size"]), tuple(sorted(one["details"].items())), one["color"], tuple(lit))
    if key not in _drawn:
        marks = _Marks()
        made = type(shape)(marks)
        found = MODELS.get(one["kind"]) if len(parts) >= PARTS.get(one["kind"], 1) else None
        (found or _plain)(Drawn(made, marks, one, parts, one["color"]), *one["size"], lit)
        while len(_drawn) >= 128:
            del _drawn[next(iter(_drawn))]
        _drawn[key] = *made.arrays(), list(marks.keys)
    corners, triangles, surfaces = _drawn[key]
    corners = corners.copy()
    u, v = corners["light"][:, 0].astype(float), corners["light"][:, 1].astype(float)
    number = (u // 2).astype(int)
    ends = np.array([atlas.at(surface, np.array([0., 1.]), np.array([0., 1.])) for surface in surfaces])
    first, last = ends[number, 0], ends[number, 1]
    corners["light"] = first + (last - first) * np.stack([u - 2 * number, v], -1)
    shape.extend(corners, triangles)
