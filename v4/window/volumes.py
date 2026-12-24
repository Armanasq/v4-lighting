"""The mesh through the room, under the name `V`: its nodes in mm from the middle of the floor, and the shapes they are drawn with.

The page says from where it is seen, with see(), and gives places of the picture in pixels from its middle, x right and y down.
"""
import math

import numpy as np
from PySide6.QtCore import Property, QObject, Slot
from PySide6.QtGui import QVector3D

from ..core import room
from .nodes import Dots
from .mesh import CORNER
from .regions import Regions
from .room import Mesh

try:
    from .space import Wires
except ImportError:
    Wires = None

MANY = 40000                                    # nodes. More would run together in the picture, and take seconds
EMPTY, LIT, CHOSEN, HERE = -1., -2., -3., -4.   # what a node is drawn as, see nodes.frag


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
        pairs = [(a, b) for a in range(8) for b in range(a) if bin(a ^ b).count("1") == 1]
        places = []
        for x, y, z, angle, size in self.boxes:
            (u, v, up), turn = (ends * size).T, math.radians(angle)
            places.append(np.stack([x + u * math.cos(turn) - v * math.sin(turn), y + u * math.sin(turn) + v * math.cos(turn), z + up], 1)[pairs])
        places = np.concatenate(places).reshape(-1, 3)
        corners = np.zeros(len(places), CORNER)
        corners["place"] = places
        return corners, np.arange(len(places)).astype(np.uint32)


class Volumes(Regions):
    on = "room"

    def __init__(self, bridge, table, in_room):
        super().__init__(bridge, table)
        self.room, self.faint = in_room, .6
        self.eye = self.right = self.up = self.back = np.zeros(3)
        self.k = 1.                   # pixels that something 1 mm long has 1 mm from the eye
        self.dotted, self.wired, self.drawn, self.wiring = None, None, None, None  # the shapes of the net, and what they show
        self.lined = None             # the edges of the room and of all in it
        self.live = False             # whether its nodes show their light, see simulate.py
        in_room.changed.connect(self._outline)

    @property
    def data(self):
        """The settings with a room: until there is one, that which the page shows."""
        data = self.bridge.store.data
        return data if room.now(data) else {**data, "rooms": {"current": "room", "rooms": {"room": room.starter(data["desk"])}}}

    @Slot(QVector3D, QVector3D, QVector3D, QVector3D, float)
    def see(self, eye, right, up, back, k):
        self.eye, self.right, self.up, self.back = (np.array(v.toTuple(), float) for v in (eye, right, up, back))
        self.k = k

    def _in_picture(self, places):
        """Where places of the room are in the picture, and how far from the eye."""
        ways = np.array(places, float).reshape(-1, 3) - self.eye
        far = -ways @ self.back
        return np.stack([ways @ self.right, -(ways @ self.up)], 1) * self.k / np.maximum(far, 1)[:, None], far

    # What is there

    def _axes(self):
        """The places of the nodes along each side of the room, as regions.mesh() has them."""
        now, apart = room.now(self.data), self.data["mesh"][self.on]
        found = []
        for low, high in ((-now["width"] / 2, now["width"] / 2), (-now["depth"] / 2, now["depth"] / 2), (0., now["height"])):
            steps = round((high - low) / apart)
            found.append([low + (high - low) * i / steps for i in range(steps + 1)] if steps else [low])
        return found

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
