"""What "Points and waves" on the Room page shows, under the name `N`: every light as a point at its place, and the waves on their way.

Nothing is worked out twice: the places of the lights, the speeds of the effects and the moments of the presses come from the
service, which tells them as the engine has them (Service.show_points). Only the turn from the desk into the room is made here.
"""
import itertools
import math

import numpy as np
from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QVector4D

from ..core import ipc, room
from ..core.waves import Front, nearest
from .desk import measure
from .mesh import CORNER

try:
    from .space import Mesh
except ImportError:
    Mesh = None

WAVES = 4                 # shown at once; room_skin.frag has as many
# Half the width of a node: at least so many pixels, and as many mm where that is more
ALONE, ONE, SHARED = (4.5, 9.), (1.5, 7.), (1.8, 3.)   # the only light of a device, one of several, a place that a light only shares
AIR = 150                 # mm around the lights in the picture
FAR = 9e4                 # mm, where a wave is that isn't there


class Dots:
    """A square for each point, which nodes.vert turns to the eye. `arrays` as space.Mesh wants them."""
    def __init__(self, places, lights, sizes):
        self.places, self.lights, self.sizes = places, lights, sizes

    def arrays(self):
        count = len(self.places)
        corners = np.zeros((count, 4), CORNER)
        if count:
            corners["place"] = np.array(self.places)[:, None]
            corners["normal"][..., :2] = (-1, -1), (1, -1), (1, 1), (-1, 1)
            corners["normal"][..., 2] = np.array(self.sizes)[:, :1]
            corners["own"][..., 0], corners["own"][..., 1] = np.array(self.lights)[:, None], np.array(self.sizes)[:, 1:]
        return corners.ravel(), (np.arange(count)[:, None] * 4 + (0, 1, 2, 0, 2, 3)).ravel().astype(np.uint32)


def pieces(points):
    """The straight parts of a strip, as (from, to): a new one where it bends, none where it is interrupted."""
    points = np.array(points, float)
    ways = np.diff(points, axis=0)
    long = np.linalg.norm(ways, axis=1)
    found, start = [], 0
    for i, (way, far) in enumerate(zip(ways, long)):
        bends = i > start and way @ (points[i] - points[start]) < math.cos(math.radians(5)) * far * np.linalg.norm(points[i] - points[start])
        gap = far > 2.5 * np.median(long)
        if (bends or gap) and i > start:
            found.append((points[start].tolist(), points[i].tolist()))
        start = i + 1 if gap else i if bends else start
    if start < len(points) - 1:
        found.append((points[start].tolist(), points[-1].tolist()))
    return found


class Nodes(QObject):
    changed, named, moved = Signal(), Signal(), Signal()  # other lights, another press or name, and every picture

    def __init__(self, bridge, on_desk, in_room):
        super().__init__()
        self.bridge, self.on_desk, self.room = bridge, on_desk, in_room
        self.live, self.told, self.turn, self.shown = ipc.Live("points"), {}, None, False
        self.mesh, self.touch, self.lines, self.tags, self.age, self.fronts = None, None, [], [], 0., [QVector4D(0, 0, 0, -FAR)] * WAVES
        self.count, self.box = 0, []
        bridge.ticked.connect(self._tick)
        bridge.changed.connect(self._names)

    # On and off

    @Slot(bool)
    def show(self, on):
        self.shown = self.room.bare = on
        if on and not self.mesh:
            self.mesh = Mesh()
            self.mesh.setParent(self)
        self.turn = None
        self._tick()
        self.room._shine()
        self.changed.emit(), self.moved.emit()

    on = Property(bool, lambda self: self.shown, notify=changed)
    dots = Property(QObject, lambda self: self.mesh, notify=changed)
    nodes = Property(int, lambda self: self.count, notify=changed)
    around = Property("QVariantList", lambda self: self.box, notify=changed)  # the corners of the space with all lights
    strips = Property("QVariantList", lambda self: self.lines, notify=changed)
    labels = Property("QVariantList", lambda self: self.tags, notify=named)
    start = Property("QVariantList", lambda self: self._out(self.touch[0]) if self.touch else [], notify=named)
    waves = Property("QVariantList", lambda self: self.fronts, notify=moved)
    since = Property(float, lambda self: self.age, notify=moved)

    @Property(str, notify=changed)
    def says(self):
        front = self._front(self.bridge._main())
        if not front:
            return "Click anywhere to start a wave"
        unit = self.room.unit
        return f"Click anywhere or press a key: waves run {measure(front.speed, unit)} {unit}/s" + (f", {measure(front.reach, unit)} {unit} far" if front.reach else "")

    # From the desk, as the engine counts, into the room and back

    def _desk(self):
        now = self.room.now or room.starter(self.room.data["desk"])
        return self.told.get("desk") or room.desk_at({**self.room.data, "rooms": {"current": "room", "rooms": {"room": now}}}) or (0., 0., 0., 0.)

    def _out(self, point):
        x, y, z, angle = self._desk()
        a, b = room.turned(point[0], point[1], angle)
        return [x + a, y + b, z + point[2]]  # a list, which QML can read

    @Slot(float, float, float)
    def press(self, x, y, z):
        """Start a wave at this place of the room."""
        a, b, c, angle = self._desk()
        self.bridge.presses.send((*room.turned(x - a, y - b, -angle), z - c), on_desk=True)

    @Slot(float, float, float, float, float, float)
    def reach(self, x, y, z, a, b, c):
        """The same where a line of sight from x, y, z in the direction a, b, c leaves the room: at a wall that is drawn, or the floor."""
        size = self.room.space
        half = size["width"] / 2, size["depth"] / 2
        ends = [((far if way > 0 else near) - at) / way for at, way, near, far in ((x, a, -half[0], half[0]), (y, b, -half[1], half[1]), (z, c, 0, size["height"])) if abs(way) > 1e-6]
        self.press(*(at + min(ends) * way for at, way in ((x, a), (y, b), (z, c))))

    # What the service tells

    def _tick(self):
        if not self.shown or not self.room.open:
            return
        frame = self.bridge.frame or {}
        if frame.get("points") != self.turn:
            told = self.live.read()
            if told and told["turn"] == frame["points"]:  # else it is being written
                self.told, self.turn = told, told["turn"]
                self._draw()
        touches = [(tuple(point), at) for point, at in frame.get("touches", ())]
        if touches and touches[-1] != self.touch:
            self.touch = touches[-1]
            self._names()
        self._go(touches, frame.get("stamp", 0.))

    def _front(self, id):
        front = self.told.get("devices", {}).get(id, {}).get("front")
        return front and Front(*front)

    def _draw(self):
        """A node for every light, a small one for every other place of it, and which way the strips run."""
        places, lights, sizes, self.lines, first = [], [], [], [], self.bridge.first
        for id, one in self.told["devices"].items():
            if id not in first:
                continue
            for number, (where, middle) in enumerate(zip([one["way"]] if one["way"] else one["points"], one["middles"])):
                order = [i for i in range(len(where)) if i != middle] + [middle] if len(one["middles"]) > 1 else range(len(where))
                places += [self._out(where[i]) for i in order]  # of several lights, the place that counts is drawn over the others
                sizes += [SHARED] * (len(order) - 1) + [ONE] if len(one["middles"]) > 1 else [SHARED if len(order) > 1 else ALONE] * len(order)
                lights += [first[id] + number] * len(order)
            device = self.bridge.devices[id]
            if device.kind == "strip":
                way = [self._out(p) for where in one["points"] for p in where]
                self.lines.append({"name": self.bridge.name(id), "pieces": [{"a": a, "b": b} for a, b in pieces(way)], "start": way[0], "end": way[-1]})
        self.count = len(set(lights))
        self.mesh.show(Dots(places, lights, sizes))
        low, high = np.min(places, 0) - AIR, np.max(places, 0) + AIR
        self.box = [[float(v) for v in corner] for corner in itertools.product(*zip(low, high))]
        self.changed.emit()
        self._names()

    def _names(self):
        """How far it is from the last press to each device, and when the wave is there."""
        if not self.shown:
            return
        self.tags, unit = [], self.room.unit
        for id, one in self.told.get("devices", {}).items():
            if id not in self.bridge.devices:
                continue
            way, front, device = one["way"], self._front(id), self.bridge.devices[id]
            anchors = way or [where[middle] for where, middle in zip(one["points"], one["middles"])]
            tag = {"id": id, "name": self.bridge.name(id), "at": self._out(anchors[0]), "text": "", "more": "", "far": -1., "time": -1., "line": False}
            if device.together:
                tag["more"] = f"{len(anchors)} pieces, lit as one"
            elif way and len(way) > 1:
                tag["more"] = f"one light, {len(way)} places"
            elif device.kind == "strip":
                tag["more"] = f"{len(anchors)} lights"
            if self.touch:
                far, place = nearest(self.touch[0], way) if way else min((math.dist(self.touch[0], a), a) for a in anchors)
                counts = math.dist(self.touch[0], one["from"]) if one["from"] else far
                time = front.arrives(counts) if front and id not in self.told["still"] else None
                tag.update(line=True, at=self._out(place), far=far, time=-1. if time is None else time,
                           text=f"{measure(round(far), unit)} {unit}, " + ("no waves" if not front or id in self.told["still"] else "out of reach" if time is None
                                                                               else f"{time:.2f} s" + (" with the key H" if one["from"] else "")))
            if tag["text"] or tag["more"]:
                self.tags.append(tag)
        self.named.emit()

    def _go(self, touches, now):
        """Where the waves are at the moment of this frame."""
        if self.touch:
            self.age = max(0., now - self.touch[1]) if now else self.age
        size = self.room.space
        gone, found = math.hypot(size["width"], size["depth"], size["height"]), []
        kinds = list(dict.fromkeys(tuple(one["front"]) for one in self.told.get("devices", {}).values() if one["front"]))
        for point, at in reversed(touches):
            for kind in kinds:
                radius = Front(*kind).radius(now - at)
                if radius is not None and radius < gone and len(found) < WAVES:
                    x, y, z = self._out(point)
                    found.append(QVector4D(x, z, y, radius))
        found += [QVector4D(0, 0, 0, -FAR)] * (WAVES - len(found))
        if found != self.fronts or touches:
            self.fronts = found
            self.moved.emit()
