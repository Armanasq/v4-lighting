"""What the Desk page shows and can do with regions, under the name `G`: parts of the desk, in mm from its middle as in core/desk.py,
that an effect can be limited to. Those of the room are in volumes.py. All geometry is that of core/regions.py. While the mouse holds something only the picture
follows; letting go saves it, as one step to undo.
"""
import math
import time

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import desk, looks, regions, room
from ..engine import native
from .bridge import STILL, hexed, swapped
from .desk import plain, read
from .studio import fresh

COLORS = 0x35D6D0, 0xB56CFF, 0xFF7A6B, 0x9BDD5A, 0x5AA2FF, 0xFF6FC8  # of new regions, in turn
SHAPES = {"box": "Rectangle", "ellipse": "Ellipse", "polygon": "Polygon"}
SIDES = {(-1, -1): "Back left corner", (0, -1): "Back side", (1, -1): "Back right corner", (1, 0): "Right side",
         (1, 1): "Front right corner", (0, 1): "Front side", (-1, 1): "Front left corner", (-1, 0): "Left side"}
BESIDE = 200  # mm that the middle of a region may lie beside the desk
NEW = "New region"
QUICK = {"desk": (100, 50, 25, 19), "room": (1000, 500, 250, 100)}  # mm between two nodes. A key is 19 wide
KEY, PIECE = 19, 50                 # mm: how close lights are at best, on a keyboard and on a strip


class Regions(QObject):
    changed, hovered = Signal(), Signal()
    on, usual = "desk", {}              # where its regions are measured from, and what a new one is without being drawn

    def __init__(self, bridge, table):
        super().__init__(bridge)
        self.bridge, self.table = bridge, table
        self.mode, self.pen = "layout", "arrow"
        self.name, self.grasp = "", -1     # the chosen region, and which of its handles
        self.held, self.wish, self.draft = None, None, None  # what the mouse holds, where it wants it, and what that makes of the region
        self.dots = []                     # the corners so far of a polygon that is being drawn
        self.away = {"mesh": False}        # what this window doesn't show: "mesh" and device ids. Their light goes on
        self.grip, self.gripped = time.time_ns(), (None, 0.)
        self.over, self.made = "", {}
        self.faint, self.solo = 1., ("", "")  # how strongly devices are drawn while regions are edited; what is shown alone: "region" or "device", and which
        self.net, self.nodes = None, []
        self.picked, self.node = set(), -1  # numbers in self.nodes, and the one that the arrow keys are at
        bridge.changed.connect(self._refresh)
        bridge.ticked.connect(self._carry)

    data = property(lambda self: self.bridge.store.data)
    all = property(lambda self: {name: region for name, region in self.data["regions"].items() if region["on"] == self.on})
    region = property(lambda self: self.draft or self.all.get(self.name))

    def _refresh(self):
        if self.solo[0] == "region" and self.solo[1] not in self.all:
            self.solo = "", ""
        if self.name not in self.all and not self.held:
            self.name, self.grasp = "", -1
        elif self.grasp >= len(self._handles()):
            self.grasp = -1
        self._show()

    def _show(self):
        self.made = {}
        self.changed.emit()

    # What is there. The page asks for these again and again, so they are kept until something changes

    def _kept(self, what, make):
        if what not in self.made:
            self.made[what] = make()
        return self.made[what]

    list = Property("QVariantList", lambda self: self._kept("list", self._list), notify=changed)
    names = Property("QVariantList", lambda self: [*self.data["regions"]], notify=changed)  # also of those that are measured from elsewhere
    place = Property(str, lambda self: self.on, constant=True)
    one = Property("QVariantMap", lambda self: self._kept("one", self._one), notify=changed)
    mesh = Property("QVariantMap", lambda self: self._kept("mesh", self._mesh), notify=changed)

    def _text(self, mm):
        return self.table._text(mm)

    def _lights(self, region):
        """[(device, how many of its lights lie in it, how many it has)], and the devices with one light that it touches and leaves out."""
        self.bridge.regions_lights()
        where = self.bridge.where
        inside = {part["device"]: len(part["cells"]) for part in regions.lights({**self.data, "regions": {"": region}}, where)[""]}
        out = [thing["id"] for thing in self.table.all if thing["id"] not in inside and len(where.get(thing["id"], ())) == 1 and self._touched(region, thing, where[thing["id"]][0][2])]
        return [(id, n, len(where[id])) for id, n in inside.items()], out

    def _touched(self, region, thing, points):
        return any(self.table._hit(thing, x, y, 0) for x, y in regions.outline(region)) or any(regions.holds(region, *point) for point in points)

    def _list(self):
        found, shown = [], dict(self.all)
        if self.draft:
            shown[self.name or NEW] = self.draft
        for name, region in shown.items():
            chosen = name == (self.name or self.draft and NEW)
            found.append({"name": name, "color": hexed(region["color"]), "shown": (region["shown"] or chosen) and self._alone(name, chosen), "eye": region["shown"], "chosen": chosen, "x": region["x"], "y": region["y"],
                          "outline": [[x, y] for x, y in regions.outline(region)], "size": self._size(region),
                          "says": f"{name}, {SHAPES[region['shape']].lower()}, {self._size(region)}" + ("" if region["shown"] else ", hidden")})
        return found

    def _alone(self, name, chosen=False):
        return self.solo[0] != "region" or self.solo[1] == name or chosen

    def _size(self, region):
        return f"{self._text(region['width'])} × {self._text(region['depth'])} {self.table.unit}"

    def _one(self):
        """The chosen region, or the one that is being drawn."""
        region = self.region
        if not region:
            return {"name": "", "handles": [], "devices": [], "out": [], "layers": [], "texts": {}}
        inside, out = self._lights(region)
        handles, name = self._handles(), self.bridge.name
        total = sum(n for _, n, _ in inside)
        return {"name": self.name or NEW, "shape": region["shape"], "kind": SHAPES[region["shape"]], "color": hexed(region["color"]), "x": region["x"], "y": region["y"], "angle": region["angle"],
                "depth": region["depth"], "handles": handles, "corner": self._corner(), "corners": len(region.get("points", ())),
                "texts": {**{key: self._text(region[key]) for key in ("x", "y", "width", "depth")}, "angle": plain(region["angle"], 1),
                          **({"cornerx": self._text(handles[self.grasp]["x"]), "cornery": self._text(handles[self.grasp]["y"])} if self.grasp >= 0 else {})},
                "lights": f"{total} light{' lies' if total == 1 else 's lie'} in it" if total else "No light lies in it",
                "devices": [{"name": name(id), "text": f"{n} of {many}" if many > 1 else "Its light"} for id, n, many in inside],
                "out": [f"{name(id)} stays out: it has one light, and at least half of that has to lie here." for id in out],
                "layers": self._layers(), "effect": next((l["effect"] for l in self._layers() if l["alone"]), "No effect of its own")}

    def _corner(self):
        """Which corner of a polygon is chosen, or -1."""
        return self.grasp if self.grasp >= 0 and self.region["shape"] == "polygon" else -1

    def _layers(self):
        """The effects of the profile that shows now which are limited to this region, the top one first."""
        look = looks.find(self.data, self.bridge.current)
        if not look:
            return []
        labels, many = self.bridge.labels(look), len(look["layers"])
        return [{"id": layer["id"], "label": labels[layer["id"]], "effect": self.bridge._label(layer), "place": f"{many - i} of {many}", "on": layer.get("on", True),
                 "alone": all(part.get("region") == self.name for part in layer["lights"])}
                for i, layer in reversed([*enumerate(look["layers"])]) if any(part.get("region") == self.name for part in layer.get("lights", ()))]

    def _handles(self):
        """What can be pulled: the corners of a polygon, and a place on each side for a new one; or the corners and sides of a box."""
        region = self.region
        if not region:
            return []
        if region["shape"] == "polygon":
            corners = regions.outline(region)
            found = [{"x": x, "y": y, "kind": "corner", "says": f"Corner {i}"} for i, (x, y) in enumerate(corners, 1)]
            return found + [{"x": (a + c) / 2, "y": (b + d) / 2, "kind": "add", "says": f"Add a corner after corner {i}"}
                            for i, ((a, b), (c, d)) in enumerate(zip(corners, corners[1:] + corners[:1]), 1)]
        corners = regions.outline({**region, "shape": "box"})
        spots = [spot for a, b in zip(corners, corners[1:] + corners[:1]) for spot in (a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))]
        return [{"x": x, "y": y, "kind": "side" if 0 in side else "size", "says": says} for (x, y), (side, says) in zip(spots, SIDES.items())]

    def _nodes(self):
        return regions.mesh(self.data, self.bridge.where, self.on)

    def _mesh(self):
        """The net over the desk: to see, to snap to, and the resolution of the effects if the user wants that."""
        self.bridge.regions_lights()
        if self.net is None or self.net["of"] is not self.bridge.standing:
            was, (self.nodes, apart) = [node[:3] for node in self.nodes], self._nodes()
            if was != [node[:3] for node in self.nodes]:  # another spacing or another desk
                self.picked, self.node = set(), -1
            lit = [i for i, node in enumerate(self.nodes) if node[3]]
            self.net = {"of": self.bridge.standing, "xs": sorted({node[0] for node in self.nodes}), "ys": sorted({node[1] for node in self.nodes}), "apart": apart, "lit": lit,
                        "says": f"{len(lit)} of {len(self.nodes)} nodes have a light", **self._fineness(apart)}
        return {**{key: value for key, value in self.net.items() if key != "of"}, "text": f"{self._text(self.net['apart'])} {self.table.unit}", "number": self._text(self.net["apart"]), "shown": not self.away["mesh"]}

    def _sides(self):
        return desk.size(self.data["desk"])

    def _fineness(self, apart):
        """How many nodes there are, what that does to the effects, and how fine a net the engine can show."""
        steps = lambda mm: [round(side / mm) + 1 for side in self._sides()]  # as regions.mesh() has it
        most = native.POINTS - 2 * sum(len(points) for lights in self.bridge.where.values() for _, _, points in lights)  # as Player.nodes() has it
        _, least, wide = regions.MESH[self.on]
        finest = next((mm for mm in range(least, wide + 1, 1 if self.on == "desk" else 10) if math.prod(steps(mm)) <= most), 0)
        many, follows, text = steps(apart), self.on in self.data["mesh"].get("effects", ()), lambda mm: f"{self._text(mm)} {self.table.unit}"
        over = math.prod(many) > most
        return {"across": many[0], "sum": f"{' × '.join(map(str, many))} = {math.prod(many)} nodes", "follows": follows, **self._shared(apart, follows),
                "quick": [{"mm": mm, "text": text(mm), "on": abs(mm - apart) < .05} for mm in QUICK[self.on]],
                "finest": finest if over else 0, "finestText": text(finest),
                "over": f"Simulate can show {text(finest)} at the finest here. " + (f"The lights still follow the mesh of {text(apart)}." if follows else "The lights are as fine as ever.") if over and finest else ""}

    def _shared(self, apart, follows):
        """At how many different places the engine sees the lights of this page, with and without the net."""
        data, width = self.data, desk.size(self.data["desk"])[0]
        node, ours = (regions.followed({**data, "mesh": {**data["mesh"], **more}}) for more in ({"effects": [self.on]}, {"effects": ["desk"], "desk": 4 * width}))
        found = []
        for id, lights in self.bridge.where.items():
            for points in self.bridge.lifted.get(id) or [points for _, _, points in lights]:
                if any(ours(point) != tuple(point) for point in points) == (self.on == "desk"):  # with one node at each corner of the desk all that belongs to it moves
                    found.append(tuple(map(tuple, points)))
        lights, places, nodes = len(found), len({*found}), len({tuple(map(node, points)) for points in found})
        if not lights:
            return {"places": "No light is on the desk." if self.on == "desk" else "All lights are on the desk now, so this changes nothing yet.", "enough": ""}
        close = f": a key is about {self._text(KEY)} {self.table.unit} wide, a piece of a strip {self._text(PIECE)}" if self.on == "desk" else ""
        they, own = ("it", "its own it is") if lights == 1 else ("they", "their own they are")
        many = lambda n, what: f"{n} {what}{'' if n == 1 else 's'}"
        return {"places": f"Lights near one node share its color: {many(lights, 'light')} at {many(nodes, 'node')}. On {own} at {many(places, 'place')}." if follows else
                f"Every light shows the effect where it is: {many(lights, 'light')} at {many(places, 'place')}. With this mesh {they} would be at {many(nodes, 'node')}.",
                "enough": f"Every light has a node of its own now, so a finer mesh shows no more{close}." if nodes >= places else f"A finer mesh shows hardly more{close}." if apart <= KEY else ""}

    def _hidden(self):
        """The devices that the picture leaves out."""
        kind, which = self.solo
        if kind == "device":
            return [id for id in self.table.known if id != which]
        found = {id for id, away in self.away.items() if away and id != "mesh"}
        if kind == "region":
            found |= set(self.table.known) - {part["device"] for part in self.bridge.regions_lights().get(which, ())}
        return [*found]

    @Property("QVariantMap", notify=changed)
    def alone(self):
        kind, which = self.solo
        return {"kind": kind, "which": which, "name": self.bridge.name(which) if kind == "device" else which}

    @Property("QVariantMap", notify=changed)
    def choice(self):
        """The chosen nodes, and what a region around them would hold."""
        self._kept("mesh", self._mesh)  # which knows whether they are still there
        lit = sum(self.nodes[i][3] for i in self.picked)
        many = f"{len(self.picked)} node{'' if len(self.picked) == 1 else 's'} chosen, {lit} with a light" if self.picked else "No node is chosen"
        return {"nodes": sorted(self.picked), "at": self.node, "text": many, "devices": self._kept("choice", self._choice)}

    def _choice(self):
        found = {}
        for region in regions.chosen(self.data, [self.nodes[i][:3] for i in self.picked], self.on):
            for part in regions.lights({**self.data, "regions": {"": region}}, self.bridge.where)[""]:
                found.setdefault(part["device"], []).extend(map(tuple, part["cells"]))
        return [{"id": id, "name": self.bridge.name(id), "text": f"{len(cells)} of {len(self.bridge.where[id])}" if len(self.bridge.where[id]) > 1 else "Its light",
                 "lights": [i for i, led in enumerate(self.table.known[id].leds) if (led.row, led.column) in cells]} for id, cells in found.items() if id in self.table.known]

    hidden = Property("QVariantList", _hidden, notify=changed)
    strength = Property(float, lambda self: self.faint, notify=changed)
    tab = Property(str, lambda self: self.mode, notify=changed)
    tool = Property(str, lambda self: self.pen, notify=changed)
    points = Property("QVariantList", lambda self: [list(dot) for dot in self.dots], notify=changed)
    shapes = Property("QVariantList", lambda self: list(SHAPES.values()), constant=True)

    pointed = Property(str, lambda self: self.over, notify=hovered)

    @Slot(str)
    def point(self, name):
        """The region under the mouse."""
        if name != self.over:
            self.over = name
            self.hovered.emit()

    # Choosing

    @Slot(str)
    def setTab(self, tab):
        self._leave()
        self.mode, self.name = tab, self.name if tab == "regions" else ""
        if tab != "layout" and self.table.ids:
            self.table.select([], "only")
        self._show()

    @Slot(str)
    def setTool(self, tool):
        self._leave()
        self.pen = tool
        if tool != "arrow":
            self.name = ""
        self._show()

    def _leave(self):
        self.pen, self.grasp, self.held, self.wish, self.draft, self.dots = "arrow", -1, None, None, None, []

    @Slot(str)
    def choose(self, name):
        self._leave()
        self.name = name if name in self.all else ""
        if self.name and self.solo[0] == "region":  # the chosen one is always seen, so it is the one shown alone from now on
            self.solo = "region", self.name
        self._show()

    @Slot(int)
    def chooseHandle(self, number):
        self.grasp = number
        self._show()

    @Slot(result=bool)
    def cancel(self):
        """One step back: out of what the mouse holds, the drawing, the tool, the corner, then the region. Whether there was one."""
        if self.mode == "preview":
            self.setTab("layout")
            return True
        if self.mode == "mesh" and self.picked:
            self.pickNone()
            return True
        if self.mode != "regions":
            return False
        if self.held or self.dots or self.pen != "arrow" or self.grasp >= 0:
            pen = self.pen if self.dots or self.held and self.held[0] == "draw" else "arrow"
            self._leave()
            self.pen = pen
        elif self.name:
            self.name = ""
        else:
            return False
        self._show()
        return True

    @Slot(float, float, result=str)
    def at(self, x, y):
        """The region at this point. Of several the smallest, as another one may cover all of it."""
        return min((name for name, region in self.all.items() if region["shown"] and self._alone(name) and regions.holds(region, x, y)),
                   key=lambda name: self.all[name]["width"] * self.all[name]["depth"], default="")

    @Slot(float, float, float, result=int)
    def handleAt(self, x, y, reach):
        found = [(math.dist((x, y), (h["x"], h["y"])), i) for i, h in enumerate(self._handles())]
        far, number = min(found, default=(reach + 1, -1))
        return number if far <= reach else -1

    @Slot(str)
    def toggle(self, what):
        """Show or hide the net or a device in this window. A device keeps its light."""
        self.away[what] = not self.away.get(what)
        self._show()

    @Slot(str, str)
    def isolate(self, kind, which):
        """Show only this region with the devices in it, or only this device; a second time shows all again."""
        self.solo = ("", "") if self.solo == (kind, which) else (kind, which)
        if self.solo[0] == "region" and self.mode == "regions":
            self.choose(which)
        self._show()

    @Slot(float)
    def setStrength(self, value):
        self.faint = desk.bounded(value, (0, 1))
        self._show()

    # Nodes of the net

    def _node(self, x, y):
        """The number of the nearest node."""
        across, down = (min(range(len(axis)), key=lambda i: abs(axis[i] - at)) for axis, at in ((self.mesh["xs"], x), (self.mesh["ys"], y)))
        return down * len(self.mesh["xs"]) + across

    def near(self, x, y, reach):
        """The nearest node if it is not more than `reach` away, or -1."""
        node = self._node(x, y)
        return node if math.dist(self.nodes[node][:2], (x, y)) <= reach else -1

    @Slot(float, float, bool)
    def pick(self, x, y, more):
        self.node = self._node(x, y)
        self.picked = self.picked ^ {self.node} if more else {self.node}
        self._show()

    @Slot(float, float, float, float, bool)
    def pickFrame(self, x, y, u, v, more):
        """All nodes in the frame between two corners."""
        (x, u), (y, v) = sorted((x, u)), sorted((y, v))
        self.picked = (self.picked if more else set()) | {i for i, node in enumerate(self.nodes) if x <= node[0] <= u and y <= node[1] <= v}
        self._show()

    @Slot(float, float, float, float, bool)
    def brush(self, x, y, u, v, away):
        """Choose the nodes along this way, or take them away from the choice."""
        steps = math.ceil(math.dist((x, y), (u, v)) / self.mesh["apart"] * 2) or 1
        under = {self._node(x + (u - x) * i / steps, y + (v - y) * i / steps) for i in range(steps + 1)}
        self.picked = self.picked - under if away else self.picked | under
        self._show()

    @Slot(int, int, bool)
    def goNode(self, dx, dy, more):
        """The arrow keys: to the next node; with `more` both are chosen. The first press goes to the middle of the desk."""
        across, down = len(self.mesh["xs"]), len(self.mesh["ys"])
        was = {self.node} if self.node >= 0 else set()
        if was:
            self.node = min(max(self.node // across + dy, 0), down - 1) * across + min(max(self.node % across + dx, 0), across - 1)
        else:
            self.node = down // 2 * across + across // 2
        if more:
            self.picked = self.picked | was | {self.node}
        self._show()

    @Property(str, notify=changed)
    def nodeSays(self):
        if not 0 <= self.node < len(self.nodes):
            return "Nodes of the mesh"
        x, y, _, lit = self.nodes[self.node]
        return f"Node {self._text(x)}, {self._text(y)} {self.table.unit}, {'has a light' if lit else 'no light'}{', chosen' if self.node in self.picked else ''}"

    @Slot()
    def toggleNode(self):
        if self.node >= 0:
            self.picked = self.picked ^ {self.node}
            self._show()

    @Slot()
    def pickLit(self):
        self.picked = set(self.mesh["lit"])
        self._show()

    @Slot()
    def pickNone(self):
        self.picked = set()
        self._show()

    @Slot(str)
    def setSpacing(self, text):
        value = read(text, self.table.unit)
        if value is None:
            self.bridge.say("Please enter a number.")
            self._show()
        else:
            self.setApart(value)

    @Slot(float)
    def setApart(self, mm):
        _, least, most = regions.MESH[self.on]
        self.bridge._edit("Spacing of the mesh", lambda data: data["mesh"].update({self.on: desk.bounded(mm, (least, most))}))
        if not least <= mm <= most:
            self.bridge.say(f"Nodes can be {self._text(least)} to {self._text(most)} {self.table.unit} apart.")

    @Slot(str)
    def setAcross(self, text):
        """As many nodes from left to right."""
        value = read(text, "")
        if value is None:
            self.bridge.say("Please enter a number.")
            self._show()
            return
        whole, steps = self._sides()[0], max(round(value) - 1, 1)
        self.setApart(next((mm for mm in (round(whole / steps, 1), round(whole / steps, 2)) if mm and round(whole / mm) == steps), whole / steps))

    @Slot(bool)
    def setFollows(self, follows):
        """Whether the net is the resolution of the effects here."""
        def edit(data):
            which = [on for on in regions.MESH if (follows if on == self.on else on in data["mesh"].get("effects", ()))]
            data["mesh"].pop("effects", None)
            if which:
                data["mesh"]["effects"] = which
        self.bridge._edit("Resolution of the effects", edit)

    _cut = staticmethod(lambda region: region)

    @Slot()
    def surround(self):
        """A region around the chosen nodes, or one around each part of them."""
        made, names = [*map(self._cut, regions.chosen(self.data, [self.nodes[i][:3] for i in sorted(self.picked)], self.on))], []
        used = [r["color"] for r in self.all.values()]

        def edit(data):
            for region in made:
                names.append(looks.free_name([*data["regions"]], "Region"))
                data["regions"][names[-1]] = {**region, "color": min(COLORS, key=used.count)}
                used.append(data["regions"][names[-1]]["color"])
        if made and self._edit("New region" if len(made) == 1 else f"{len(made)} new regions", edit):
            self.picked, self.node = set(), -1
            self.setTab("regions")
            self.choose(names[0])

    # Changing

    def _edit(self, text, edit, drag=None):
        return self.bridge._edit(text, edit, drag)

    def _bounds(self, data):
        """How far off the middle a region may be, {axis: (least, most)}."""
        return {axis: (-side / 2 - BESIDE, side / 2 + BESIDE) for axis, side in zip("xy", desk.size(data["desk"]))}

    def _bounded(self, region, data):
        return regions.valid({**region, **{axis: desk.bounded(region[axis], limits) for axis, limits in self._bounds(data).items()}})

    def _save(self, text, name, change, drag=None):
        """One step. `change(region)` gives the new one, or `change` is it."""
        def edit(data):
            region = change(data["regions"][name]) if callable(change) else change
            data["regions"][name] = self._bounded(region, data)
        return self._edit(text, edit, drag)

    def _color(self):
        used = [r["color"] for r in self.all.values()]
        return min(COLORS, key=used.count)

    def _new(self, region, text="New region"):
        name = looks.free_name(list(self.data["regions"]), "Region")
        if self._save(text, name, {**region, "color": self._color()}):
            self.choose(name)

    def _snap(self, x, y, reach):
        """The crossing of the net, on each axis for itself, if it is near enough."""
        if not self.table.snap:
            return x, y
        a, b = regions.snapped(self.data, x, y)
        return a if abs(a - x) <= reach else x, b if abs(b - y) <= reach else y

    @Slot(str, float, float, int)
    def grab(self, what, x, y, handle):
        """what: draw, move, turn or pull, that is a handle."""
        self.held, self.draft, self.grasp, self.grip = (what, x, y, self.region, handle), None, handle, self.grip + 1
        if what == "pull" and self._handles()[handle]["kind"] == "add":  # it is there from now on, and what is held is that corner
            many = len(self.region["points"])
            self.draft, self.grasp = regions.add_corner(self.region, handle - many), handle - many + 1
            self.held = what, x, y, self.draft, self.grasp
        self._show()

    @Slot(float, float, float, bool)
    def drag(self, x, y, reach, free):
        """The mouse is here. `reach`: how many mm beside a crossing of the net still count. The change follows with the next picture."""
        self.wish = (x, y, 0 if free else reach) if self.held else None

    def _carry(self):
        if not self.wish or not self.held:
            return
        (x, y, reach), (what, x0, y0, was, handle), self.wish = self.wish, self.held, None
        if what == "draw":
            self._open(x0, y0, x, y, reach)
        elif what == "move":
            dx, dy, outline = x - x0, y - y0, regions.outline(was)
            shifts = [[], []]
            for take in (min, max):  # its left or right and its back or front meet the net
                for axis, (now, put) in enumerate(zip(spot := [take(values) + by for values, by in zip(zip(*outline), (dx, dy))], self._snap(*spot, reach))):
                    if now != put:
                        shifts[axis].append(put - now)
            dx, dy = (by + min(shift, key=abs, default=0) for by, shift in zip((dx, dy), shifts))
            self.draft = {**was, "x": round(was["x"] + dx, 2), "y": round(was["y"] + dy, 2)}
        elif what == "turn":
            self._turn(was, x, y, reach)
        elif was["shape"] == "polygon":
            self.draft = regions.put_corner(was, handle, *self._snap(x, y, reach))
        else:
            self.draft = self._pulled(was, handle, *(self._snap(x, y, reach) if was["angle"] % 90 == 0 else (x, y)))
        self._show()

    def _open(self, x0, y0, x, y, reach):
        """A new region from one corner to the other."""
        (a, b), (c, d) = self._snap(x0, y0, reach), self._snap(x, y, reach)
        if min(abs(a - c), abs(b - d)) >= regions.SIZES[0]:
            self.draft = regions.valid({**self.usual, "on": self.on, "shape": self.pen, "color": self._color(), "x": round((a + c) / 2, 2), "y": round((b + d) / 2, 2), "width": round(abs(c - a), 2), "depth": round(abs(d - b), 2)})

    def _turn(self, was, x, y, reach):
        angle = math.degrees(math.atan2(x - was["x"], was["y"] - y))
        right = round(angle / 90) * 90
        self.draft = regions.valid({**was, "angle": float(right if reach and self.table.snap and abs(angle - right) < 5 else round(angle)) % 360})

    @staticmethod
    def _pulled(was, handle, x, y):
        """A box with this side or corner brought here. The other side stays."""
        a, b = [*SIDES][handle]
        u, v = room.turned(x - was["x"], y - was["y"], -was["angle"])
        return regions.resized(was, a * u + was["width"] / 2 if a else was["width"], b * v + was["depth"] / 2 if b else was["depth"], (-a, -b))

    @Slot()
    def drop(self):
        self._carry()
        held, draft = self.held, self.draft
        self.held = self.wish = self.draft = None
        if draft and held[0] == "draw":
            self.pen = "arrow"
            self._new(draft)
        elif draft:
            self._save({"turn": "Turn", "pull": "Shape of"}.get(held[0], "Move") + f" {self.name}", self.name, draft)
        elif held and held[0] == "draw":
            self.bridge.say("Hold the button down and pull the shape open.", trouble=False)
        self._refresh()

    @Slot(float, float, float, bool)
    def dot(self, x, y, reach, free):
        """A corner of the polygon that is being drawn. On the first one again it is closed."""
        if len(self.dots) > 2 and math.dist((x, y), self.dots[0]) <= reach:
            self.close()
            return
        self.dots.append(self._snap(x, y, 0 if free else reach))
        self._show()

    @Slot()
    def close(self):
        """The polygon is done."""
        dots = [dot for i, dot in enumerate(self.dots) if dot != self.dots[i - 1]]
        try:
            region = regions.drawn(dots, self.on)
        except ValueError as error:
            self.bridge.say(str(error))
            return
        self._leave()
        self._new(region)

    @Slot()
    def undot(self):
        self.dots = self.dots[:-1]
        self._show()

    @Slot()
    def add(self):
        """One in the middle, for those who can't or won't draw one."""
        self.setTab("regions")
        self._new(regions.valid({**self.usual, "on": self.on, "shape": "box"}))

    def _again(self, what):
        """The grip for keys: presses in quick succession are one step."""
        now = what, self.name, self.grasp
        if self.gripped[0] != now or time.monotonic() - self.gripped[1] > 1:
            self.grip += 1
        self.gripped = now, time.monotonic()
        return f"regions{self.grip}"

    @Slot(int, int, bool)
    def nudge(self, dx, dy, far):
        """Move the chosen handle, or else the region, by 1 mm or by one step of the net."""
        if not self.region or self.held:
            return
        by = self.data["mesh"][self.on] if far else 1
        dx, dy, handles = dx * by, dy * by, self._handles()
        if self.grasp < 0:
            self._save(f"Move {self.name}", self.name, lambda r: {**r, "x": r["x"] + dx, "y": r["y"] + dy}, self._again("move"))
            return
        spot, at = handles[self.grasp], self.grasp
        if spot["kind"] != "add":
            put = regions.put_corner if spot["kind"] == "corner" else self._pulled
            self._save(f"Shape of {self.name}", self.name, lambda r: put(r, at, spot["x"] + dx, spot["y"] + dy), self._again("pull"))

    @Slot(str, str)
    def setNumber(self, key, text):
        value = read(text, "" if key == "angle" else self.table.unit)
        if value is None:
            self.bridge.say("Please enter a number.")
            self._show()
            return
        spot = self._handles()[self.grasp] if key.startswith("corner") and self.grasp >= 0 else None

        def change(r):
            if spot:
                return regions.put_corner(r, self._corner(), *((value, spot["y"]) if key == "cornerx" else (spot["x"], value)))
            if key in ("width", "depth"):
                return regions.resized(r, *((value, r["depth"]) if key == "width" else (r["width"], value)))
            return {**r, key: value}
        self._save({"angle": "Turn", **dict.fromkeys("xyz", "Move")}.get(key, "Shape of") + f" {self.name}", self.name, change)

    @Slot(str)
    def setShape(self, label):
        shape = next(key for key, value in SHAPES.items() if value == label)

        def change(r):
            if shape != "polygon":
                return {key: value for key, value in {**r, "shape": shape}.items() if key != "points"}
            if r["shape"] == "ellipse":  # 12 of its 48 corners, as nobody wants to pull all of them
                return regions.drawn(regions.outline(r)[::4], **{key: value for key, value in r.items() if key in ("on", "color", "shown", "z", "height")})
            return regions.put_corner(r, 0, *regions.outline(r)[0])  # the corners as they are
        if shape != self.region["shape"]:
            self.grasp = -1
            self._save(f"Shape of {self.name}", self.name, change)

    @Slot(str, str)
    def setColor(self, color, drag):
        self._save(f"Color of {self.name}", self.name, lambda r: {**r, "color": int(color.lstrip("#")[-6:], 16)}, drag)

    @Slot(str, bool)
    def setShown(self, name, shown):
        self._save(f"{'Show' if shown else 'Hide'} {name}", name, lambda r: {**r, "shown": shown})

    @Slot(int)
    def addCorner(self, number):
        """After this one, in the middle of the side."""
        if self._save(f"Shape of {self.name}", self.name, lambda r: regions.add_corner(r, number)):
            self.chooseHandle(number + 1)

    @Slot()
    def remove(self):
        """The chosen corner of a polygon, or else the region."""
        if self.held or not self.region:
            return
        spot = self._handles()[self.grasp] if self.grasp >= 0 else {"kind": ""}
        if spot["kind"] == "corner":
            at, self.grasp = self._corner(), -1
            self._save(f"Shape of {self.name}", self.name, lambda r: regions.drop_corner(r, at))
        else:
            self.removeRegion(self.name)

    @Slot(str)
    def removeRegion(self, name):
        used = [look["name"] for look in self.data["looks"] if any(part.get("region") == name for layer in look["layers"] for part in layer.get("lights", ()))]
        if self.bridge._edit(f"Delete {name}", lambda data: data["regions"].pop(name)) and used:
            self.bridge.say(f"Effects that were limited to {name} show nothing now, in {', '.join(used[:3])}{' and others' if len(used) > 3 else ''}. Undo brings it back.")

    @Slot()
    def copy(self):
        step = self.data["mesh"][self.on]
        self._new({**self.region, "x": self.region["x"] + step, "y": self.region["y"] + step, "shown": True}, f"Copy {self.name}")

    @Slot(str)
    def rename(self, new):
        new, old = desk.tidy_name(new), self.name
        if new in ("", old):
            self._show()
            return
        if any(new.casefold() == name.casefold() for name in self.data["regions"] if name != old):
            self.bridge.say(f"There is already a region named {new}.")
            return
        self.name = new  # else it is gone when the change arrives
        if not self.bridge._edit(f"Rename {old}", lambda data: regions.rename(data, old, new)):
            self.name = old

    @Slot(str)
    def putEffect(self, effect):
        """The effect that shows in this region only: the top layer of the present profile that is limited to it changes, or a new one is added."""
        name, look = self.name, self.bridge.current
        mine = next((layer["id"] for layer in self._layers() if layer["alone"]), None)

        def change(data):
            stack = looks.find(data, look)
            if mine is not None:
                swapped(looks.layer(stack, mine), effect)
                return
            layer, role, _ = fresh(effect)
            self.bridge.put_layer(stack, {**layer, "lights": [{"region": name}]}, role)
        self.bridge._edit(f"{'One color' if effect == STILL else native.patterns()[effect].label} in {name}", change)
