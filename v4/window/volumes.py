"""The regions of the Room page, under the name `V`: parts of the room in three dimensions, that an effect can be limited to.

They are regions as on the desk (regions.py), with a lower side and a height, in mm from the middle of the floor. The page says from
where it is seen, with see(), and gives places of the picture in pixels from its middle, x right and y down.
"""
import itertools
import math

import numpy as np
from PySide6.QtCore import Property, QObject, Slot
from PySide6.QtGui import QVector3D

from ..core import desk, regions, room
from .nodes import Dots
from .mesh import CORNER
from .regions import BESIDE, SIDES, Regions
from .room import Mesh, along, settled

try:
    from .space import Wires
except ImportError:
    Wires = None

MANY = 40000                                    # nodes. More would run together in the picture, and take seconds
EMPTY, LIT, CHOSEN, HERE = -1., -2., -3., -4.   # what a node is drawn as, see nodes.frag
FLAT = .35                                      # sine of 20 degrees: from there on down the eye sees a wall better than the floor
CORNERS = [says for side, says in SIDES.items() if 0 not in side]


class Wiring:
    """A line from each node to the next one along every axis. `arrays` as space.Mesh wants them."""
    def __init__(self, places, many):
        self.places, self.many = places, many

    def arrays(self):
        number = np.arange(len(self.places)).reshape(self.many[::-1])  # z, y, x
        pairs = np.concatenate([np.stack([np.delete(number, -1, axis).ravel(), np.delete(number, 0, axis).ravel()], 1) for axis in range(3)])
        corners = np.zeros(pairs.shape, CORNER)
        corners["place"], corners["light"], corners["own"][:, 1, 0] = np.array(self.places)[pairs], pairs[:, None], 1
        return corners.ravel(), np.arange(pairs.size).astype(np.uint32)


class Boxes:
    """The twelve edges of each (x, y, z of the middle of its lower side, angle, size)."""
    def __init__(self, boxes):
        self.boxes = boxes

    def arrays(self):
        ends = np.array([(i, j, k) for k in (0, 1) for j in (-.5, .5) for i in (-.5, .5)])
        pairs = np.array([(a, b) for a in range(8) for b in range(a) if bin(a ^ b).count("1") == 1])
        places = []
        for x, y, z, angle, size in self.boxes:
            (u, v, up), turn = (ends * size).T, math.radians(angle)
            places.append(np.stack([x + u * math.cos(turn) - v * math.sin(turn), y + u * math.sin(turn) + v * math.cos(turn), z + up], 1)[pairs])
        places = np.concatenate(places).reshape(-1, 3)
        corners = np.zeros(len(places), CORNER)
        corners["place"] = places
        return corners, np.arange(len(places)).astype(np.uint32)


class Volumes(Regions):
    on, usual = "room", {"width": 1000., "depth": 1000., "height": 1000.}

    def __init__(self, bridge, table, in_room):
        super().__init__(bridge, table)
        self.room, self.faint = in_room, .6
        self.eye = self.right = self.up = self.back = np.zeros(3)
        self.k = 1.                   # pixels that something 1 mm long has 1 mm from the eye
        self.dotted, self.wired, self.drawn, self.wiring = None, None, None, None  # the shapes of the net, and what they show
        self.lined = None             # the edges of the room and of all in it
        self.live = False             # whether its nodes show their light, see simulate.py
        in_room.changed.connect(self._outline)

    @Slot(float, result=str)
    def text(self, mm):
        return self._text(mm)

    @property
    def data(self):
        """The settings with a room: until there is one, that which the page shows."""
        data = self.bridge.store.data
        return data if room.now(data) else {**data, "rooms": {"current": "room", "rooms": {"room": room.starter(data["desk"])}}}

    @Slot(QVector3D, QVector3D, QVector3D, QVector3D, float)
    def see(self, eye, right, up, back, k):
        self.eye, self.right, self.up, self.back = (np.array(v.toTuple(), float) for v in (eye, right, up, back))
        self.k = k

    def _way(self, x, y):
        """The direction of the line of sight through this place of the picture."""
        return -self.k * self.back + x * self.right - y * self.up

    def _in_picture(self, places):
        """Where places of the room are in the picture, and how far from the eye."""
        ways = np.array(places, float).reshape(-1, 3) - self.eye
        far = -ways @ self.back
        return np.stack([ways @ self.right, -(ways @ self.up)], 1) * self.k / np.maximum(far, 1)[:, None], far

    def _mm(self, pixels, place):
        return pixels * max(1., float((self.eye - place) @ self.back)) / self.k

    def _meet(self, way, place, axis=2):
        """Where a line of sight meets the plane through `place` across this axis, or None if it doesn't."""
        far = (place[axis] - self.eye[axis]) / way[axis] if abs(way[axis]) > 1e-9 else -1
        spot = self.eye + far * way
        return spot if far > 0 and np.abs(spot).max() < 1e6 else None

    # What is there

    def _axes(self):
        """The places of the nodes along each side of the room, as regions.mesh() has them."""
        now, apart = room.now(self.data), self.data["mesh"][self.on]
        found = []
        for low, high in ((-now["width"] / 2, now["width"] / 2), (-now["depth"] / 2, now["depth"] / 2), (0., now["height"])):
            steps = round((high - low) / apart)
            found.append([low + (high - low) * i / steps for i in range(steps + 1)] if steps else [low])
        return found

    def _sides(self):
        now = room.now(self.data)
        return now["width"], now["depth"], now["height"]

    def _nodes(self):
        if math.prod(map(len, self._axes())) > MANY:
            return [], self.data["mesh"][self.on]
        return super()._nodes()

    def _mesh(self):
        found, axes = super()._mesh(), self._axes()
        counts = " × ".join(str(len(axis)) for axis in axes)
        steps = [axis[1] - axis[0] if len(axis) > 1 else 1e6 for axis in axes]
        return {**found, **dict(zip(("xs", "ys", "zs"), axes)), "steps": steps, "counts": counts, "many": not self.nodes,
                "says": found["says"] if self.nodes else f"{counts} nodes are too many to draw. Choose a wider spacing."}

    def _size(self, region):
        return super()._size(region).replace(f" {self.table.unit}", f" × {self._text(region['height'])} {self.table.unit}")

    def _touched(self, region, thing, points):
        return any(regions.holds(region, *regions.in_room(self.data, point)) for point in points)

    def _list(self):
        found = super()._list()
        for one in found:
            region = self.draft if self.draft and one["chosen"] else self.all[one["name"]]
            one.update(low=region["z"], high=region["z"] + region["height"])
        return found

    def _one(self):
        found, region = super()._one(), self.region
        if region:
            found.update({key: region[key] for key in ("z", "width", "height")}, grasped=self.grasp >= 0)
            found["texts"].update({key: self._text(region[key]) for key in ("z", "height")})
        return found

    def _corner(self):
        points = self.region.get("points", ())
        return self.grasp % len(points) if 0 <= self.grasp < 2 * len(points) else -1

    def _handles(self, region=None):
        """Its corners below, those above, and the middles of its lower and its upper side."""
        region = region or self.region
        if not region:
            return []
        polygon, sides = region["shape"] == "polygon", {"lower": region["z"], "upper": region["z"] + region["height"]}
        ring = regions.outline(region if polygon else {**region, "shape": "box"})
        names = [f"Corner {i}" for i in range(1, len(ring) + 1)] if polygon else CORNERS
        return [{"x": x, "y": y, "z": z, "kind": "corner" if polygon else "size", "says": f"{name}, {side} end"} for side, z in sides.items() for (x, y), name in zip(ring, names)] + [
            {"x": region["x"], "y": region["y"], "z": z, "kind": side, "says": f"{side.capitalize()} side"} for side, z in sides.items()]

    def _things(self):
        return room.now(self.data)["things"]

    def _hidden(self):
        """The things that the picture leaves out."""
        kind, which = self.solo
        if kind == "thing":
            return [thing["id"] for thing in self._things() if thing["id"] != which]
        found = {id for id, away in self.away.items() if away and id != "mesh"}
        if kind == "region":
            inside = {part["device"] for part in self.bridge.regions_lights().get(which, ())}
            stay = {spot.owner for id, spot in room.spots(self.data, self.bridge.live_devices).items() if id in inside}
            found |= {thing["id"] for thing in self._things()} - stay
        return [*found]

    hidden = Property("QVariantList", _hidden, notify=Regions.changed)

    @Property("QVariantMap", notify=Regions.changed)
    def alone(self):
        kind, which = self.solo
        return {"kind": kind, "which": which, "name": next((thing["name"] for thing in self._things() if thing["id"] == which), "") if kind == "thing" else which}

    # The net

    @Property(QObject, constant=True)
    def cloud(self):
        if not self.dotted:
            self.dotted = Mesh()
            self.dotted.setParent(self)
        return self.dotted

    @Property(QObject, constant=True)
    def wires(self):
        if not self.wired:
            self.wired = Wires()
            self.wired.setParent(self)
        return self.wired

    @Property(QObject, constant=True)
    def edges(self):
        if not self.lined:
            self.lined = Wires()
            self.lined.setParent(self)
        return self.lined

    def simulated(self, live):
        if live != self.live:
            self.live = live
            self._show()
            self._outline()

    def _outline(self):
        """Without them nobody could tell where a node is."""
        if self.live and self.lined and self.room.now:
            now = self.room.now
            boxes = [(0, 0, 0, 0, (now["width"], now["depth"], now["height"])), *((t["x"], t["y"], t["z"], t["angle"], t["size"]) for t in self.room.all)]
            self.lined.show(Boxes(boxes))

    def _show(self):
        super()._show()
        if not self.dotted or self.mode not in ("mesh", "regions") and not self.live:
            return
        net, now = self.mesh, (self.mode, self.bridge.standing, frozenset(self.picked), self.node, self.live)
        if now == self.drawn:
            return
        self.drawn, main, lit = now, self.mode == "mesh", set(net["lit"])
        looks = [CHOSEN if i in self.picked else LIT if i in lit else EMPTY for i in range(len(self.nodes))]
        sizes = {EMPTY: (1.4, 5.), LIT: (3.2, 14.) if main else (2., 8.), CHOSEN: (4.2, 18.), HERE: (6., 26.)}
        places = [node[:3] for node in self.nodes]
        if self.live:  # with their light, and behind each chosen one a larger dot
            chosen = sorted(self.picked)
            places, looks = [places[i] for i in chosen] + places, [CHOSEN] * len(chosen) + [i + (.4 if i in lit else .2) for i in range(len(places))]
            wide = net["apart"] / 12  # half as wide, so that close ones don't grow together
            sizes = {CHOSEN: (5., 1.5 * wide), HERE: (6., 1.8 * wide), **{look: (2., wide) for look in looks if look >= 0}}
            if self.wired and self.wiring != (many := [node[:3] for node in self.nodes]):
                self.wiring = many
                self.wired.show(Wiring(many, [len(axis) for axis in self._axes()]))
        if main and self.node >= 0:
            places, looks = [*places, self.nodes[self.node][:3]], [*looks, HERE]
        self.dotted.show(Dots(places, looks, [sizes[look] for look in looks]))

    def near(self, x, y, reach):
        """The node nearest to this place of the picture. Of several behind each other the one in front."""
        if not self.nodes:
            return -1
        spots, far = self._in_picture([node[:3] for node in self.nodes])
        away = np.where(far > 1, np.hypot(*(spots - (x, y)).T), np.inf)
        return int(np.where(away <= away.min() + 2, far, np.inf).argmin()) if away.min() <= reach else -1

    @Slot(float, float, bool)
    def pick(self, x, y, more):
        node = self.near(x, y, 14)
        if node < 0:
            if not more:
                self.pickNone()
            return
        self.node = node
        self.picked = self.picked ^ {self.node} if more else {self.node}
        self._show()

    @Slot(float, float, float, float, bool)
    def pickFrame(self, x, y, u, v, more):
        """All nodes that are seen in the frame between two corners, however far away."""
        (x, u), (y, v) = sorted((x, u)), sorted((y, v))
        spots, far = self._in_picture([node[:3] for node in self.nodes])
        inside = (far > 1) & (spots >= (x, y)).all(1) & (spots <= (u, v)).all(1)
        self.picked = (self.picked if more else set()) | set(np.flatnonzero(inside).tolist())
        self._show()

    @Slot(int, int, int, bool)
    def go(self, dx, dy, dz, more):
        """The arrow keys: to the next node; with `more` both are chosen. The first press goes to the middle of the room."""
        if not self.nodes:
            return
        many = [len(axis) for axis in self._axes()]
        was = {self.node} if self.node >= 0 else set()
        at = [self.node % many[0], self.node // many[0] % many[1], self.node // many[0] // many[1]] if was else [n // 2 for n in many]
        i, j, k = (min(max(a + by, 0), n - 1) for a, by, n in zip(at, (dx, dy, dz) if was else (0, 0, 0), many))
        self.node = (k * many[1] + j) * many[0] + i
        if more:
            self.picked = self.picked | was | {self.node}
        self._show()

    @Property(str, notify=Regions.changed)
    def nodeSays(self):
        if not 0 <= self.node < len(self.nodes):
            return "Nodes of the mesh"
        *place, lit = self.nodes[self.node]
        return f"Node {', '.join(map(self._text, place))} {self.table.unit}, {'has a light' if lit else 'no light'}{', chosen' if self.node in self.picked else ''}"

    @staticmethod
    def _cut(region):
        """Not below the floor."""
        low = max(region["z"], 0.)
        return {**region, "z": low, "height": region["z"] + region["height"] - low}

    # Choosing

    @Slot(str)
    def setTab(self, tab):
        super().setTab(tab)
        self.room.select("")

    @Slot(float, float, result=str)
    def at(self, x, y):
        """The region at this place of the picture. Of several the smallest, as another one may be all around it."""
        way = self._way(x, y)
        return min((name for name, region in self.all.items() if region["shown"] and self._alone(name) and self._crossed(region, way)),
                   key=lambda name: math.prod(self.all[name][side] for side in ("width", "depth", "height")), default="")

    def _crossed(self, region, way):
        """Whether the line of sight goes through it: whether the middle of a piece between two of its sides lies in it."""
        (x, y, z), (a, b, c) = self.eye.tolist(), way.tolist()
        low, high = region["z"], region["z"] + region["height"]
        first, last = sorted((side - z) / c for side in (low, high)) if abs(c) > 1e-9 else (0, 1e6)
        cuts, ring = [], regions.outline(region)
        for (p, q), (r, s) in zip(ring, ring[1:] + ring[:1]):
            across = a * (s - q) - b * (r - p)
            if abs(across) > 1e-9 and 0 <= ((p - x) * b - (q - y) * a) / across <= 1:
                cuts.append(((p - x) * (s - q) - (q - y) * (r - p)) / across)
        first = max(first, 0)
        cuts = sorted([first, last, *(cut for cut in cuts if first < cut < last)]) if first < last else []
        return any(regions.holds(region, *(self.eye + (one + two) / 2 * way).tolist()) for one, two in itertools.pairwise(cuts))

    # Changing

    def _edit(self, text, edit, drag=None):
        def change(data):
            settled(data)  # places in the room mean nothing without one
            edit(data)
        return super()._edit(text, change, drag)

    def _bounds(self, data):
        now = room.now(data)
        return {**{axis: (-now[side] / 2 - BESIDE, now[side] / 2 + BESIDE) for axis, side in (("x", "width"), ("y", "depth"))}, "z": (0, now["height"])}

    def _net(self, value, axis, reach):
        """The nearest place of the net along this axis, if it is near enough."""
        spot = min(self._axes()[axis], key=lambda at: abs(at - value))
        return spot if self.table.snap and abs(spot - value) <= reach else value

    def _snap(self, x, y, reach):
        return self._net(x, 0, reach), self._net(y, 1, reach)

    def _carry(self):
        if not self.wish or not self.held:
            return
        (x, y, reach), (what, x0, y0, was, handle), self.wish = self.wish, self.held, None
        way, start = self._way(x, y), self._way(x0, y0)
        if what in ("draw", "turn"):
            floor = np.array([0, 0, was["z"] if was else 0.])
            a, b = self._meet(start, floor), self._meet(way, floor)
            if a is None or b is None:
                return
            if what == "draw":
                self._open(*a[:2].tolist(), *b[:2].tolist(), self._mm(reach, b))
            else:
                self._turn(was, *b[:2].tolist(), reach)
            self._show()
            return
        spot = self._handles(was)[handle] if what == "pull" else {"x": was["x"], "y": was["y"], "z": was["z"] + was["height"] / 2, "kind": what}
        old = np.array([spot[axis] for axis in "xyz"])
        axis = {"x": 0, "y": 1}.get(spot["kind"], 2) if spot["kind"] in ("x", "y", "z", "lower", "upper") else None
        if axis is not None:      # along one line
            line = np.eye(3)[axis]
            by, moved = line * (along(self.eye, way, old, line) - along(self.eye, start, old, line)), [axis]
        else:                     # in the plane that the eye looks at: the floor, or a wall
            across = 2 if self.back[2] > FLAT else int(np.abs(self.back[:2]).argmax())
            a, b = self._meet(start, old, across), self._meet(way, old, across)
            if a is None or b is None:
                return
            by, moved = b - a, [i for i in range(3) if i != across]
        reach = self._mm(reach, old)
        if what == "pull":
            place = [float(old[i] + by[i] * (i in moved)) for i in range(3)]
            place = [self._net(at, i, reach) if i in moved and (i == 2 or was["angle"] % 90 == 0) else at for i, at in enumerate(place)]
            self.draft = self._put(was, handle, place, 2 in moved)
        else:
            ends = [*zip(*regions.outline(was))] + [(was["z"], was["z"] + was["height"])]
            for i in moved:       # one of its two sides meets the net
                sides = [take(ends[i]) + by[i] for take in (min, max)]
                by[i] += min((put - side for side in sides if (put := self._net(side, i, reach)) != side), key=abs, default=0)
            self.draft = self._bounded({**was, **{"xyz"[i]: round(float(was["xyz"[i]] + by[i]), 2) for i in moved}}, self.data)
        self._show()

    def _put(self, was, handle, place, upright):
        """The region with this handle at another place. `upright`: its end goes up and down with it."""
        x, y, z = place
        found, spots = was, len(self._handles(was)) // 2 - 1  # corners at each end
        upper = handle >= spots if handle < 2 * spots else handle > 2 * spots
        if handle < 2 * spots:
            found = regions.put_corner(was, handle % spots, x, y) if was["shape"] == "polygon" else self._pulled(was, handle % spots * 2, x, y)
        if not upright:
            return found
        low, high, least = was["z"], was["z"] + was["height"], regions.SIZES[0]
        low, high = (low, max(z, low + least)) if upper else (max(0, min(z, high - least)), high)
        return regions.valid({**found, "z": round(float(low), 2), "height": round(float(high - low), 2)})

    @Slot(float, float, float, bool)
    def dot(self, x, y, reach, free):
        place = self._meet(self._way(x, y), (0, 0, 0))
        if place is not None:
            super().dot(*place[:2].tolist(), self._mm(reach, place), free)

    @Slot(int, int, int, bool)
    def shift(self, dx, dy, dz, far):
        """nudge() in three dimensions."""
        if not self.region or self.held:
            return
        by, at = np.array([dx, dy, dz]) * (self.data["mesh"][self.on] if far else 1.), self.grasp
        if at < 0:
            self._save(f"Move {self.name}", self.name, lambda r: {**r, **{axis: r[axis] + float(d) for axis, d in zip("xyz", by)}}, self._again("move"))
            return
        spot = self._handles()[at]
        place = [spot[axis] + float(d) for axis, d in zip("xyz", by)]
        self._save(f"Shape of {self.name}", self.name, lambda r: self._put(r, at, place, dz != 0), self._again("pull"))
