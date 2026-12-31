"""What the Room page shows and can do, under the name `R`: the room around the desk in three dimensions.

Places are those of core/room.py: mm from the middle of the floor, x right, y toward the user, z up. The page sends lines
of sight for the mouse, and what they meet is worked out here. Changes are edits of the bridge, so its undo covers them.
Until the first one, the room is one of usual size with the desk in it, and nothing of it is saved.
"""
import copy
import json
import math
import time
import zlib
from base64 import b64decode

import numpy as np
from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from ..core import desk, furniture, looks, room, segments
from ..engine.room_light import RoomLight
from . import mesh, wishes
from .bridge import hexed
from .desk import measure, outside, plain, read

try:
    from .space import Mesh, Picture
except ImportError:
    Mesh = Picture = None

ON_TOP = {"monitor", "speakers", "pc", "plant", "light bar"}  # what is put on a table when it is let go over one
LAMPS = "bulb", "floor lamp", "light panel", "light bar", "wall strip"
ORDER = ("desk", "chair", "monitor", "tv", "pc", "speakers", "shelf", "cabinet", "table", "sofa", "bed", "plant", "window", "door", *LAMPS)
GRID, SIZES = 50, ("wide", "deep", "tall")
FACES = {"back": "Back wall", "front": "Front wall", "left": "Left wall", "right": "Right wall", "ceiling": "Ceiling", "floor": "Floor"}
SIDES = {"width": "Width of the room", "depth": "Depth of the room", "height": "Height of the room"}


def along(origin, way, point, axis):
    """How far from `point` along `axis` the line of sight comes nearest to that line."""
    between, a, b, c = point - origin, way @ way, way @ axis, axis @ axis
    off = a * c - b * b
    return (b * (way @ between) - a * (axis @ between)) / off if abs(off) > 1e-4 * a * c else 0.


def settled(data):
    """The room of these settings. Without one they get one of usual size."""
    rooms = data["rooms"]
    if not rooms["current"]:
        rooms["current"] = "My room"
        rooms["rooms"].setdefault("My room", room.starter(data["desk"]))
    return room.now(data)


class Room(QObject):
    changed, lit, guided, moved = Signal(), Signal(), Signal(), Signal()

    def __init__(self, bridge, on_desk):
        super().__init__()
        self.bridge, self.on_desk, self.chosen, self.open = bridge, on_desk, "", False
        self.light = self.seen = self.now = self.glow = self.lux = self.walls = self.frame = None
        self.atlas, self.meshes, self.made, self.all = mesh.Atlas(), {}, {}, []
        self.held, self.wish, self.lines = None, None, []
        self.grip, self.gripped = time.time_ns(), ("", 0.)
        self.holds = True  # whether what was said of the wishes is still so
        self.bare = False  # while "Points and waves" shows the room without its light, see nodes.py
        self.pages = 0  # Room pages that are not deleted yet

    able = Property(bool, lambda self: Mesh is not None, constant=True)
    vacant = Property(bool, lambda self: not self.pages, notify=moved)

    @Slot(QObject)
    def built(self, page):
        """The next Room page may be built once this one is deleted with all that is in it, which is after `destroyed`."""
        page.destroyed.connect(lambda: QTimer.singleShot(0, self._deleted))
        self.pages += 1
        self.moved.emit()

    def _deleted(self):
        self.pages -= 1
        self.moved.emit()

    @Slot()
    def enter(self):
        """The page opens. Only now is anything computed."""
        if self.glow is None:
            self.light, self.glow, self.lux = RoomLight(), Picture(self), Picture(self)
            self.walls, self.frame = Mesh(), Mesh()
            self.walls.setParent(self), self.frame.setParent(self)
            self.bridge.changed.connect(self._refresh)
            self.bridge.ticked.connect(self._tick)
            self.bridge.framed.connect(self._shine)
        self.open = True
        self._refresh()
        self._shine()
        for shape in (*self.bridge.findChildren(Mesh), *self.bridge.findChildren(Picture)):
            shape.again()

    @Slot()
    def leave(self):
        self.open = False

    # What is there

    @property
    def data(self):
        return self.bridge.store.data

    def _refresh(self):
        if self.glow:  # also while another page is open: the next one reads it before enter()
            self.now = room.now(self.data) or room.starter(self.data["desk"])
        if not self.open:
            return
        self.devices = [d for d in self.bridge.there if d.id in self.bridge.devices]
        if self.chosen not in {t["id"] for t in self.now["things"]}:
            self.chosen = ""
            self.held, self.wish, self.lines = None, None, []  # it went out of the user's hand
        self.light.arrange(self._drawn(), self.devices)
        self._shape()
        at = room.world(self.now)
        self.all = [self._thing(t, at[t["id"]]) for t in self.now["things"]]
        look = looks.find(self.data, self.data["showing"]["look"])
        cause = self._wanted().get("cause")  # a profile from before this was saved has none
        self.holds = cause is None or cause == self._cause(self.data, look)
        self.changed.emit()

    def _drawn(self):
        """The saved data with the room as it is drawn, which nobody has saved yet if it is the one to start with."""
        return {"desk": self.data["desk"], "rooms": {"current": "room", "rooms": {"room": self.now}}}

    def _shape(self):
        """Make the shapes anew of what looks different. What only moved keeps its own."""
        lights = mesh.owned(self.now, self.data, self.devices, self.bridge.first)
        for gone in self.meshes.keys() - {t["id"] for t in self.now["things"]}:  # it may come back, and then needs a new shape
            self.meshes.pop(gone).deleteLater()
            self.made.pop(gone, None)
        for one in self.now["things"]:
            here = lights.get(one["id"], [])
            looks = repr([one["kind"], one["size"], one["details"], one["color"], one.get("path"),
                          [(d.id, first, placed and (placed[0].width, placed[0].height, placed[1:]), points[0][0], points[-1][-1], len(points)) for d, points, first, placed in here]])
            if self.made.get(one["id"]) != (looks, id(self.atlas)):
                if one["id"] not in self.meshes:
                    self.meshes[one["id"]] = Mesh()
                    self.meshes[one["id"]].setParent(self)
                self.meshes[one["id"]].show(mesh.thing(one, self.atlas, here))
                self.made[one["id"]] = looks, id(self.atlas)
        looks = repr([[self.now[key] for key in SIDES], self.now["surfaces"]]), id(self.atlas)
        if self.made.get("") != looks:
            self.walls.show(mesh.walls(self.now, self.atlas))
            self.made[""] = looks
        one = next((t for t in self.now["things"] if t["id"] == self.chosen), None)
        if one and self.made.get("frame") != one["size"]:
            self.frame.show(mesh.frame(one["size"], 5))
            self.made["frame"] = list(one["size"])

    def _thing(self, one, at):
        x, y, z, angle = at
        name, unit = one["name"], self.unit
        kind = furniture.KINDS[one["kind"]]
        on = next((t["name"] for t in self.now["things"] if t["id"] == one.get("on")), "")
        where = f"{measure(x, unit)}, {measure(y, unit)} {unit}" + (f", on the {on}" if on else f", {measure(z, unit)} {unit} up" if z else "")
        side = {"back": (0, 1), "front": (0, -1), "left": (1, 0), "right": (-1, 0)}
        wall = next((w for w, a in room.WALLS.items() if a == angle), "") if kind.wall else ""
        return {"id": one["id"], "kind": one["kind"], "name": name, "x": x, "y": y, "z": z, "angle": angle, "size": one["size"], "chosen": one["id"] == self.chosen,
                "faces": list(side.get(wall, ())), "where": where, "says": f"{name}, {measure(abs(x), unit)} {unit} {'left' if x < 0 else 'right'} and {measure(abs(y), unit)} {unit} "
                f"{'behind' if y < 0 else 'in front of'} the middle of the room" + (f", on the {on}" if on else "")}

    @property
    def unit(self):
        return self.data["desk"]["unit"]

    things = Property("QVariantList", lambda self: self.all, notify=changed)
    choice = Property(str, lambda self: self.chosen, notify=changed)
    guides = Property("QVariantList", lambda self: self.lines, notify=guided)
    pulling = Property(bool, lambda self: self.held is not None, notify=guided)
    kinds = Property("QVariantList", lambda self: [{"kind": k, "label": furniture.KINDS[k].label} for k in ORDER], constant=True)
    glowing = Property(QObject, lambda self: self.glow, notify=changed)
    falling = Property(QObject, lambda self: self.lux, notify=changed)
    sides = Property(QObject, lambda self: self.walls, notify=changed)
    around = Property(QObject, lambda self: self.frame, notify=changed)
    settling = Property(bool, lambda self: bool(self.light) and not self.light.bounced, notify=lit)

    @Slot(str, result=QObject)
    def shape(self, id):
        return self.meshes.get(id)

    @Slot(str, result="QVariantList")
    def tips(self, id):
        """Where the strips on this thing start and end."""
        found = []
        for spot in room.spots(self._drawn(), self.devices).values() if self.now else ():
            line = [p for light in spot.points for p in light]
            if spot.owner == id and spot.device.kind == "strip" and len(line) > 1 and not any(f.id == spot.device.id for f in self.bridge.found):
                # The first light is in the middle of the first piece, so the strip starts half a step before it.
                found += [{"first": first, "device": self.bridge.name(spot.device.id), **{k: p + (p - q) / 2 for k, p, q in zip("xyz", *pair)}}
                          for first, pair in ((False, line[:-3:-1]), (True, line[:2]))]
        return found

    @Property("QVariantMap", notify=changed)
    def space(self):
        now = self.now or room.starter(self.data["desk"])
        return {**{key: now[key] for key in SIDES}, "texts": {key: measure(now[key], self.unit) for key in SIDES}, "saved": room.now(self.data) is not None,
                "floor": hexed(now["surfaces"]["floor"]["color"]), "walls": hexed(now["surfaces"]["back"]["color"])}

    @Property("QVariantMap", notify=changed)
    def one(self):
        """The numbers of what is chosen."""
        one = next((t for t in self.now["things"] if t["id"] == self.chosen), None) if self.now else None
        if not one:
            return {}
        shown, kind = next(t for t in self.all if t["id"] == one["id"]), furniture.KINDS[one["kind"]]
        text = {key: measure(shown[key], self.unit) for key in "xyz"} | {"angle": plain(shown["angle"], 1)} | dict(zip(SIZES, (measure(v, self.unit) for v in one["size"])))
        fixed = one["kind"] == "wall strip"
        usual = list(desk.USUAL) + [kind.size[2]] if one["kind"] == "desk" else list(kind.size)
        return {**shown, "texts": text | {"length": measure(self._long(one), self.unit)} if fixed else text, "label": kind.label, "source": kind.source, "color": hexed(one["color"]),
                "wall": kind.wall, "fixed": fixed, "usual": (one["path"] == room.LINE if fixed else one["size"] == usual) and one["details"] == kind.usual(),
                "details": [{"key": key, "label": d.label, "text": measure(one["details"][key], self.unit)} for key, d in kind.details.items()],
                "lamp": one["kind"] in LAMPS, "device": next((name for name, id in self._lamps().items() if id == one["device"]), self.bridge.name(one["device"])) if one.get("device") else "No light of yours",
                "desk": one.get("desk", "")}

    @staticmethod
    def _long(one):
        return sum(math.dist(a, b) for a, b in zip(one["path"], one["path"][1:]))

    @Slot(float, float, float, float, float, float, float, result="QVariantMap")
    def at(self, x, y, z, a, b, c, near):
        """What a line of sight meets first, and where: from the eye at x, y, z in the direction a, b, c. Not asked of Qt, which
        misses things whose shape is just on its way to the graphics card. What hangs on a wall seen from behind is not there."""
        eye, way = np.array([x, y, z]), np.array([a, b, c])
        shown = {t["id"] for t in self.all if t["chosen"] or not t["faces"] or (x - t["x"]) * t["faces"][0] + (y - t["y"]) * t["faces"][1] > 0}
        boxes = [(s.thing, s.middle, s.size, s.angle) for s in room.solids(self.now) if s.thing in shown]
        for t in self.now["things"]:
            for p, q in zip(t.get("path", ()), t.get("path", ())[1:]):  # a strip is too thin to be a solid, and to be hit
                at = next(o for o in self.all if o["id"] == t["id"])
                if t["id"] in shown:
                    middle = room.turned((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, at["angle"])
                    boxes.append((t["id"], (at["x"] + middle[0], at["y"] + middle[1], at["z"] + (p[2] + q[2]) / 2), [abs(v - u) + near for u, v in zip(p, q)], at["angle"]))
        if not boxes:
            return {"id": ""}
        ids, middles, sizes, angles = zip(*boxes)
        turn = np.radians(angles)
        cos, sin = np.cos(turn), np.sin(turn)

        def inside(v):
            return np.stack([v[..., 0] * cos + v[..., 1] * sin, v[..., 1] * cos - v[..., 0] * sin, v[..., 2]], -1)
        start, go, half = inside(eye - np.array(middles)), inside(np.broadcast_to(way, (len(ids), 3))), np.array(sizes) / 2
        go = np.where(abs(go) < 1e-9, 1e-9, go)
        ends = (-half - start) / go, (half - start) / go
        first, last = np.minimum(*ends).max(-1), np.maximum(*ends).min(-1)
        first = np.where((first <= last) & (last > 0), first.clip(0), np.inf)
        best = int(first.argmin())
        return {"id": ids[best], "point": (eye + first[best] * way).tolist()} if np.isfinite(first[best]) else {"id": ""}

    # Light

    def _tick(self):
        """Every tick of the bridge: a drag first, then light that was computed meanwhile."""
        if not self.open:
            return
        self._carry()
        if self.light.version != self.seen:
            self.seen = self.light.version
            atlas = mesh.Atlas(self.light.surfaces)
            if not atlas.same(self.atlas):
                self.atlas = atlas
                self._shape()
            self.atlas.index = atlas.index
            self._shine()
            self.lit.emit()

    def _shine(self):
        """The colors of the lights now, and what they give to the room."""
        if not self.open:
            return
        sent = (self.bridge.frame or {}).get("colors", {})
        self.glow.show(self.bridge.colors[:1].clip(0, 1) ** 2.2)
        if self.bare:
            return
        found = self.light.frame({id: b64decode(colors) for id, colors in sent.items()})
        flat = np.concatenate([lux.reshape(-1, 3) for _, lux in found] + [np.full((2, 3), ((0.,), (mesh.UNKNOWN * self.light.white,)), "f4")]) / self.light.white
        self.lux.show(flat[np.minimum(self.atlas.index, len(flat) - 1)])

    # A color for a wall, and all lights to match. The wishes are part of the profile that comes of them: looks["wanted"] is
    # {"faces": {surface: color}, "reached": {surface: color}, "error": as match() says, "cause": see _cause()}

    def _wanted(self):
        look = looks.find(self.data, self.data["showing"]["look"])
        found = look.get("wanted") if look else None
        return found if isinstance(found, dict) and all(isinstance(found.get(key), dict) for key in ("faces", "reached")) else {"faces": {}, "reached": {}}

    def _below(self, layer):
        """Whether a layer covers what is below it. Those that a wish makes do, and what answers keys or comes on top does not."""
        return self.bridge._role(layer) == "base" and layer.get("blend", "normal") == "normal"

    def _able(self):
        """The devices that show the profile. One that is switched off on the desk stays dark."""
        on = desk.places(self.data["desk"], self.devices)
        return [d for d in self.devices if d.id in on and self.bridge._entry(d.id)["mode"] == "flow" and not self.bridge.own(d.id)]

    def _cause(self, data, look):
        """A number that stays while all is as it was when the wishes were worked out: the colors, the lights and the room."""
        able, now = {d.id for d in self._able()}, copy.deepcopy(data["desk"]["arrangements"][data["desk"]["current"]])
        desk.fill(now, self.devices)
        return zlib.crc32(json.dumps([[layer for layer in look["layers"] if self._below(layer)], [e for e in now["devices"] if e["id"] in able], room.now(data)], sort_keys=True).encode())

    @Property("QVariantMap", notify=changed)
    def wishes(self):
        now = self._wanted()
        if now["faces"] and not self.holds:
            now = {**now, "reached": {}}
        match = max(0, round(100 - 100 * now.get("error", 1)))
        return {"faces": [{"face": face, "label": label, "wanted": hexed(now["faces"][face]) if face in now["faces"] else "",
                           "reached": hexed(now["reached"][face]) if face in now["reached"] else ""} for face, label in FACES.items()],
                "text": "Your lights, the room or the profile are no longer as they were for these colors. Choose one again to match them anew." if not self.holds else
                        f"Match {match} %. " + ("The colors on the right are what your lights can do." if match >= 70 else
                        "Parts are too far from any light or too near to one." if len(now["faces"]) == 1 else "Too few lights reach only one of these surfaces.") if now["faces"] else ""}

    @Slot(str, str)
    def wishFor(self, face, color):
        """Bring this surface to a color with all lights that show the profile, or with "" stop asking for it."""
        now = self._wanted()
        faces = {**now["faces"], face: int(color[1:], 16)} if color else {f: c for f, c in now["faces"].items() if f != face}
        able = self._able()
        frames, reached, error = self.light.match(faces, devices={d.id for d in able}) if faces else ({}, {}, 1.)
        if faces and not frames:
            self.bridge.say("The light in the room is not worked out yet. Try again in a moment." if able else "No light here is on and set to \"With the desk\".")
            return
        name = FACES[face]

        def change(data):
            look = looks.find(data, data["showing"]["look"])
            if "wanted" not in look:  # the profile shown until now stays as it is
                look = looks.find(data, looks.add(data, "Room light", []))
            look["wanted"] = {"faces": faces, "reached": reached, "error": round(error, 3)}
            if faces:  # without any wish left the colors stay
                over = [layer for layer in look["layers"] if not self._below(layer)][:looks.LAYERS - 1]  # what the user put on top stays
                look["layers"] = looks.numbered(wishes.layers(frames, able, looks.LAYERS - len(over)) + over)
                look["wanted"]["cause"] = self._cause(data, look)
            looks.show(data, look["name"])
        self.bridge._edit(f"Color on the {name.lower()}" if color else f"No color for the {name.lower()}", change)

    # Changes. All of them go through _change()

    def _change(self, text, change, drag=None):
        """One step. `change(now, data)` gets the room, which is saved from then on."""
        return self.bridge._edit(text, lambda data: change(settled(data), data), drag)

    def _find(self, now, id=None):
        return next(t for t in now["things"] if t["id"] == (id or self.chosen))

    def _name(self):
        return self._find(self.now)["name"]

    @Slot(str)
    def select(self, id):
        if id != self.chosen:
            self.chosen = id
            self._refresh()

    def _new(self, kind, now, data):
        one = room.new(now, data["desk"], kind)
        same = sum(t["kind"] == kind for t in now["things"])
        one["name"] += f" {same + 1}" if same else ""
        now["things"].append(one)
        return one["id"]

    @Slot(str)
    def add(self, kind):
        """Put one of this kind into the room: on the desk if it belongs there, at a wall, or where the floor is free."""
        found = []

        def change(now, data):
            found[:] = [self._new(kind, now, data)]
            one, at = self._find(now, found[0]), room.world(now)
            wide, deep, _ = one["size"]
            board = next((t for t in now["things"] if t["kind"] == "desk" and t["id"] != one["id"]), None)
            if kind in ON_TOP and one["size"][2] < 700 and one["z"] == 0 and board:
                x, y, z, angle = at[board["id"]]
                back = min(0, deep / 2 + 20 - board["size"][1] / 2)
                a, b = room.turned(self._beside(now, board, one, back), back, angle)
                room.put(now, one["id"], x + a, y + b, z + board["size"][2], angle, board["id"])
                return
            taken = [(*at[t["id"]][:2], max(t["size"][:2]) / 2) for t in now["things"] if t["id"] != one["id"] and "on" not in t]
            half = now["width"] / 2, now["depth"] / 2
            spots = [(x, y) for y in np.linspace(deep / 2 - half[1], half[1] - deep / 2, 9) for x in np.linspace(wide / 2 - half[0], half[0] - wide / 2, 9)]
            if furniture.KINDS[kind].wall:
                spots = [(x, -half[1]) for x in np.linspace(0, half[0] - wide / 2, 7)] + [(-half[0], y) for y in np.linspace(-half[1] / 2, half[1] / 2, 5)]
            free = [min([math.dist((x, y), (a, b)) - r - max(wide, deep) / 2 for a, b, r in taken] or [0]) for x, y in spots]
            x, y = next((spot for spot, gap in zip(spots, free) if gap > 0), spots[int(np.argmax(free))])
            room.put(now, one["id"], float(x), float(y), one["z"], 0)
        if self._change(f"New {furniture.KINDS[kind].label.lower()}", change):
            self.select(found[0])

    @staticmethod
    def _beside(now, board, one, back):
        """How far right of the middle of a table a new thing goes so that it hides none that stands there: as little as it can."""
        half, others = one["size"][0] / 2, [t for t in now["things"] if t.get("on") == board["id"] and abs(t["y"] - back) < (t["size"][1] + one["size"][1]) / 2]
        ways = [0., *(desk.bounded(t["x"] + side * (t["size"][0] / 2 + half + 20), (-board["size"][0] / 2, board["size"][0] / 2)) for t in others for side in (1, -1))]
        free = {x: min([abs(t["x"] - x) - t["size"][0] / 2 - half for t in others] or [0]) for x in ways}
        return min([x for x in ways if free[x] >= 0] or [max(ways, key=free.get)], key=abs)

    @Slot()
    def remove(self):
        if self.chosen and not self.held:
            name = self._name()
            self._change(f"Remove {name}", lambda now, _: room.remove(now, self.chosen))

    @Slot()
    def copy(self):
        found = []

        def change(now, data):
            old = self._find(now)
            found[:] = [self._new(old["kind"], now, data)]
            one, (x, y, z, angle) = self._find(now, found[0]), room.world(now)[old["id"]]
            one.update(copy.deepcopy({key: old[key] for key in ("size", "details", "color", "path", "aim", "spread", "desk") if key in old}))
            a, b = room.turned(old["size"][0] + 50, 0, angle)
            on = old.get("on")
            if on and room.below(now, one["id"], x + a, y + b)[0] != on:
                a = b = 0.
            room.put(now, one["id"], x + a, y + b, z, angle, on)
        if self.chosen and not self.held and self._change(f"Copy {self._name()}", change):
            self.select(found[0])

    # Dragging: grab() what is under the mouse, drag() with every movement, drop() or cancel()

    def _grab(self, how, id, **more):
        self.grip += 1
        self.wish, one = None, self._find(self.now, id)
        self.held = {"how": how, "id": id, "start": room.world(self.now)[id], "size": list(one["size"]), "drag": f"room{self.grip}", **more}

    @Slot(str, float, float, float)
    def grab(self, id, x, y, z):
        """Hold a thing at this point of it."""
        self.chosen = id
        self._grab("move", id, point=np.array([x, y, z]))
        self._refresh()

    @Slot(str)
    def bring(self, kind):
        """Hold a new thing from the list, as it comes into the picture. Letting go puts it down, cancel() takes it back."""
        found = []
        label = furniture.KINDS[kind].label.lower()
        self.grip += 1
        if self._change(f"New {label}", lambda now, data: found.append(self._new(kind, now, data)), f"room{self.grip}"):
            self.chosen, self.grip = found[0], self.grip - 1  # the same step as the drag
            self._refresh()
            x, y, z, _ = room.world(self.now)[self.chosen]
            high = self._find(self.now)["size"][2]
            self._grab("move", self.chosen, point=np.array([x, y, z + high / 2 * furniture.KINDS[kind].wall]), text=f"New {label}")

    @Slot(str)
    def grabHandle(self, what):
        """turn, wide, deep or tall."""
        self._grab(what, self.chosen)

    @Slot()
    def taken(self):
        """The line of sight that drag() was given just now is where the mouse took the handle. It may be beside its middle, and nothing jumps."""
        self._carry()

    @Slot(float, float, float, float, float, float, float)
    def drag(self, x, y, z, a, b, c, distance):
        """The line of sight through the mouse: from the eye at x, y, z in the direction a, b, c. The change follows with the
        next tick. `distance` is how many mm away something still attracts."""
        self.wish = np.array([x, y, z]), np.array([a, b, c]), distance

    def _carry(self):
        if self.held and self.wish:
            (origin, way, near), self.wish = self.wish, None
            how = self.held["how"]
            {"move": self._move, "turn": self._turn}.get(how, self._stretch)(origin, way, near)
            self.guided.emit()

    @Slot()
    def drop(self):
        if not self.held:  # Escape has let go of it before the mouse, or the page is left and nobody may be told any more
            self.wish = None
            return
        self._carry()
        self.held, self.wish, self.lines = None, None, []
        self.guided.emit()

    @Slot(result=bool)
    def cancel(self):
        """Leave everything as it was before the drag. Returns whether there was one."""
        held, self.held, self.wish, self.lines = self.held, None, None, []
        self.guided.emit()
        if held:
            self.bridge.let_go(held["drag"])
        return bool(held)

    def _say(self, text):
        return self.held.get("text") or text

    @staticmethod
    def _meet(origin, way, height):
        """Where the line of sight comes to this height, or None if it never does."""
        far = (height - origin[2]) / way[2] if abs(way[2]) > 1e-6 else -1
        return origin + far * way if 0 < far < 1e6 else None

    def _move(self, origin, way, near):
        held = self.held
        (x, y, z, angle), grip = held["start"], held["point"]
        now = copy.deepcopy(self.now)
        one = self._find(now, held["id"])
        kind, on = furniture.KINDS[one["kind"]], None
        if kind.wall:
            spot = self._on_wall(now, one, origin, way, grip - (x, y, z))
            if spot is None:
                return
            x, y, z, angle = spot
            self.lines = []
        else:
            hangs = kind.z if "on" in one else one["z"]
            tops = sorted({a[2] + t["size"][2] for t, a in ((t, room.world(now)[t["id"]]) for t in now["things"]) if furniture.KINDS[t["kind"]].bears}, reverse=True) \
                if one["kind"] in ON_TOP and hangs == 0 else []
            for level in [*tops, hangs]:
                point = self._meet(origin, way, level + grip[2] - z)
                if point is None:
                    continue
                a, b = x + point[0] - grip[0], y + point[1] - grip[1]
                on, height = room.below(now, held["id"], a, b) if tops else (None, 0)
                if level == hangs or on and abs(height - level) < .5:
                    x, y, z = a, b, level
                    break
                on = None
            else:
                return
            on = on if z != hangs else None
            half = max(now["width"], now["depth"]) * 2
            x, y = min(max(x, -half), half), min(max(y, -half), half)
            self.lines = []
            if self.data["desk"]["snap"] and near:
                x, y, self.lines = self._snapped(now, one, x, y, angle, on, near)

        def change(now, _):
            room.put(now, held["id"], float(x), float(y), float(z), angle, on)
        self._change(self._say(f"Move {one['name']}"), change, held["drag"])

    @staticmethod
    def _on_wall(now, one, origin, way, offset):
        """Where on a wall the mouse is: of those that can be seen from inside, the one that the line of sight meets."""
        half, best = (now["width"] / 2, now["depth"] / 2), None
        for wall, angle in room.WALLS.items():
            axis, side = (0, -1 if wall == "left" else 1) if wall in ("left", "right") else (1, -1 if wall == "back" else 1)
            if origin[axis] * side >= half[axis] or way[axis] * side <= 1e-6:
                continue  # seen from behind
            point = origin + way * (side * half[axis] - origin[axis]) / way[axis]
            other = 1 - axis
            beside = max(0., abs(point[other]) - half[other]) + max(0., -point[2], point[2] - now["height"])
            if best is None or beside < best[0]:
                best = beside, point, angle
        if best is None:
            return None
        _, point, angle = best
        return float(point[0]), float(point[1]), float(point[2] - offset[2]), angle

    def _snapped(self, now, one, x, y, angle, on, near):
        """Pull it to walls, to the edges and middles of what stands on the same level, or else to a grid of 5 cm."""
        def reach(t, turn):
            c, s = abs(math.cos(math.radians(turn))), abs(math.sin(math.radians(turn)))
            return (t["size"][0] * c + t["size"][1] * s) / 2, (t["size"][0] * s + t["size"][1] * c) / 2
        at, own, away = room.world(now), reach(one, angle), room.carried(now, one["id"])
        boxes = [(*at[t["id"]][:2], *reach(t, at[t["id"]][3])) for t in now["things"] if t["id"] not in away and (t.get("on") == on or t["id"] == on)
                 and not furniture.KINDS[t["kind"]].wall]
        spot, lines = [x, y], []
        for axis, wall in enumerate((now["width"] / 2, now["depth"] / 2)):
            wishes = [(edge - side * own[axis], edge) for edge, side in ((-wall, -1), (wall, 1))]
            other = 1 - axis
            for box in boxes:
                if abs(box[other] - (x, y)[other]) > box[2 + other] + own[other] + 600:
                    continue
                middle, half = box[axis], box[2 + axis]
                wishes += [(middle, middle)] + [(middle + s * half + t * own[axis], middle + s * half) for s in (-1, 1) for t in (-1, 1)]
            place, line = min(wishes, key=lambda wish: abs(wish[0] - spot[axis]))
            if abs(place - spot[axis]) <= near:
                spot[axis] = place
                lines.append([axis, line])
            else:
                spot[axis] = round(spot[axis] / GRID) * GRID
        return *spot, lines

    def _turn(self, origin, way, near):
        held = self.held
        x, y, z, _ = held["start"]
        point = self._meet(origin, way, z)
        if point is None or math.dist(point[:2], (x, y)) < 20:
            return
        angle = math.degrees(math.atan2(point[0] - x, y - point[1]))
        if "taken" not in held:
            held["taken"] = angle
            return
        angle += held["start"][3] - held["taken"]
        self._put_turned(round(angle / 15) * 15 if self.data["desk"]["snap"] and near else round(angle), held["drag"])

    def _put_turned(self, angle, drag=None):
        def change(now, _):
            x, y, z, _ = room.world(now)[self.chosen]
            room.put(now, self.chosen, x, y, z, angle, self._find(now).get("on"))
        self._change(f"Turn {self._name()}", change, drag)

    def _stretch(self, origin, way, near):
        """Pull one side of it; the opposite one stays where it is."""
        held, axis = self.held, SIZES.index(self.held["how"])
        x, y, z, angle = held["start"]
        size = held["size"]
        if axis == 2:
            line, point = np.array([0., 0., 1.]), np.array([x, y, z + size[2]])
        else:
            line = np.array([*room.turned(*((1, 0), (0, 1))[axis], angle), 0.])
            point = np.array([x, y, z + size[2] / 2]) + line * size[axis] / 2
        pulled = along(origin, way, point, line)
        if "taken" not in held:
            held["taken"] = pulled
            return
        long = size[axis] + pulled - held["taken"]
        long = round(long / 10) * 10 if self.data["desk"]["snap"] and near else round(long)
        self._resize(axis, max(10, long), held["drag"], (x, y, z, angle), size)

    def _limits(self, axis):
        """The least and the most mm of the chosen thing that make sense: a tenth to ten times its usual size, and no more than the room has."""
        kind = self._find(self.now)["kind"]
        if kind == "desk" and axis < 2:
            return (desk.WIDTHS, desk.DEPTHS)[axis]
        usual = furniture.KINDS[kind].size[axis]
        least = max(usual / 10, segments.SCREENS[0]) if kind in room.SCREENS and axis != 1 else usual / 10  # what a strip on its back needs
        return least, max(usual, min(10 * usual, self.now["height"] if axis == 2 else max(self.now["width"], self.now["depth"])))

    def _resize(self, axis, long, drag=None, start=None, was=None):
        limits = self._limits(axis)
        long = desk.bounded(float(long), limits)

        def change(now, data):
            one = self._find(now)
            x, y, z, angle = start or room.world(now)[one["id"]]
            if one["kind"] == "desk" and axis < 2:
                board = data["desk"]["arrangements"][one["desk"]]
                key = ("width", "depth")[axis]
                board[key] = long
                for t in now["things"]:
                    if t.get("desk") == one["desk"]:
                        t["size"][axis] = board[key]
            else:
                one["size"][axis] = long
            if was and axis < 2:
                a, b = room.turned(*((one["size"][axis] - was[axis]) / 2 * (axis == i) for i in (0, 1)), angle)
                x, y = x + a, y + b
            room.put(now, one["id"], x, y, z, angle, one.get("on"))
        self._change(f"Size of {self._name()}", change, drag)

    # Keys and numbers

    def _again(self, what):
        if self.gripped[0] != (what, self.chosen) or time.monotonic() - self.gripped[1] > 1:
            self.grip += 1
        self.gripped = (what, self.chosen), time.monotonic()
        return f"room{self.grip}"

    def _shift(self, dx, dy, dz, text, drag=None):
        def change(now, _):
            x, y, z, angle = room.world(now)[self.chosen]
            on = self._find(now).get("on") if not dz else None
            if on and room.below(now, self.chosen, x + dx, y + dy)[0] != on:
                on, z = None, 0
            room.put(now, self.chosen, x + dx, y + dy, z + dz, angle, on)
        self._change(text, change, drag)

    @Slot(float, float, float)
    def nudge(self, dx, dy, dz):
        if self.chosen and not self.held:
            self._shift(dx, dy, dz, f"Move {self._name()}", self._again("move"))

    @Slot(float)
    def turn(self, by):
        if self.chosen and not self.held:
            self._put_turned(room.world(self.now)[self.chosen][3] + by, self._again("turn") if abs(by) < 90 else None)

    @Slot(str, float)
    def grow(self, what, by):
        """The size wide, deep or tall by so many mm."""
        if self.chosen and not self.held:
            axis = SIZES.index(what)
            self._resize(axis, self._find(self.now)["size"][axis] + by, self._again(what))

    @Slot(str, str)
    def setNumber(self, key, text):
        value = read(text, "" if key == "angle" else self.unit)
        if value is None:
            self.bridge.say("Please enter a number.")
            self.changed.emit()
        elif key in SIDES:
            self._room(SIDES[key], {key: value})
            outside(self.bridge, self.unit, value, SIDES[key], furniture.ROOM[key][:2])
        elif key in ("x", "y", "z"):
            here, axis, one = room.world(self.now)[self.chosen], "xyz".index(key), self._find(self.now)
            ends = [room.settle(self.now, one, *(far if i == axis else at for i, at in enumerate(here)))[axis] for far in (-1e6, 1e6)]
            self._shift(*((value - at) * (i == axis) for i, at in enumerate(here[:3])), f"Move {self._name()}")
            outside(self.bridge, self.unit, value, self._name(), ends, ("to the right of the middle", "toward you from the middle", "above the floor")[axis])
        elif key == "angle":
            self._put_turned(value)
        elif key in SIZES:
            self._resize(SIZES.index(key), value)
            outside(self.bridge, self.unit, value, self._name(), self._limits(SIZES.index(key)), {"wide": "wide", "deep": "deep", "tall": "high"}[key])
        elif key == "length":
            half = desk.bounded(value, desk.LENGTHS) / 2
            self._change(f"Length of {self._name()}", lambda now, _: self._find(now).update(path=[[-half, 0, 0], [half, 0, 0]], size=[2 * half, *self._find(now)["size"][1:]]))
            outside(self.bridge, self.unit, value, self._name(), desk.LENGTHS, "long")
        else:
            detail = furniture.KINDS[self._find(self.now)["kind"]].details[key]
            self._change(f"{detail.label} of {self._name()}", lambda now, _: self._find(now)["details"].update({key: desk.bounded(value, (detail.least, detail.most))}))
            outside(self.bridge, self.unit, value, detail.label, (detail.least, detail.most))

    def _room(self, text, sizes):
        def change(now, _):
            now.update({key: desk.bounded(value, furniture.ROOM[key][:2]) for key, value in sizes.items()})
            at = room.world(now)
            for one in now["things"]:  # everything stays inside
                if "on" not in one:
                    x, y, z, angle = at[one["id"]]
                    back = furniture.KINDS[one["kind"]].wall and angle in room.WALLS.values()
                    way = (0, 0) if not back else {0: (0, -1), 90: (1, 0), 180: (0, 1), 270: (-1, 0)}[angle]
                    room.put(now, one["id"], x + way[0] * 1e5, y + way[1] * 1e5, z, angle)
        self._change(text, change)

    @Slot()
    def standardRoom(self):
        self._room("Standard size of the room", {key: usual for key, (_, _, usual) in furniture.ROOM.items()})

    @Slot()
    def standardSize(self):
        def change(now, data):
            one = self._find(now)
            kind = furniture.KINDS[one["kind"]]
            one["size"], one["details"] = list(kind.size), kind.usual()
            if one["kind"] == "desk":
                data["desk"]["arrangements"][one["desk"]].update(zip(("width", "depth"), desk.USUAL))
                one["size"][:2] = desk.USUAL
            if "path" in one:
                one["path"] = copy.deepcopy(room.LINE)
            x, y, z, angle = room.world(now)[one["id"]]
            room.put(now, one["id"], x, y, z, angle, one.get("on"))
        self._change(f"Standard size of {self._name()}", change)

    @Slot(str, str)
    def rename(self, id, name):
        name = desk.tidy_name(name) or furniture.KINDS[self._find(self.now, id)["kind"]].label
        self._change("Rename " + self._find(self.now, id)["name"], lambda now, _: self._find(now, id).update(name=name))

    @Slot(str, str)
    def setColor(self, color, drag):
        self._change(f"Color of {self._name()}", lambda now, _: self._find(now).update(color=int(color[-6:], 16)), drag)

    @Slot(str, str, str)
    def paint(self, what, color, drag):
        """what: floor or walls."""
        faces = ["floor"] if what == "floor" else ["back", "front", "left", "right"]
        self._change(f"Color of the {what}", lambda now, _: [now["surfaces"][face].update(color=int(color[-6:], 16)) for face in faces], drag)

    def _lamps(self):
        """{name: device id}. Of several with the same name each gets a number."""
        names = [self.bridge.name(d.id) for d in self.devices]
        return {f"{name} ({names[:i].count(name) + 1})" if names.count(name) > 1 else name: d.id for i, (name, d) in enumerate(zip(names, self.devices))}

    @Property("QVariantList", notify=changed)
    def lights(self):
        """The lights that a lamp of the room can be."""
        return ["No light of yours", *(self._lamps() if self.now else [])]

    @Slot(str)
    def setLight(self, name):
        id = self._lamps().get(name)

        def change(now, _):
            for one in now["things"]:
                if one["id"] == self.chosen or id and one.get("device") == id:
                    one.pop("device", None)
            if id:
                self._find(now)["device"] = id
        self._change(f"Light of {self._name()}", change)

    @Slot(str, float, float, result=bool)
    def press(self, id, x, y):
        """Start a wave where the desk was clicked, given in the room, or press the key there. As on the Desk page."""
        one = self._find(self.now, id)
        if one["kind"] != "desk" or one["desk"] != self.data["desk"]["current"]:
            return False
        a, b, _, angle = room.world(self.now)[id]
        return self.on_desk.press(*room.turned(x - a, y - b, -angle))
