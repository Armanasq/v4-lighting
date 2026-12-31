"""What the Desk page shows and can do, under the name `K`: the desk and what lies on it, from above, and what is chosen there.

Positions are those of core/desk.py: millimetres from the middle of the desk, x right, y toward the user. The page
turns them into pixels and back. Changes are edits of the bridge, so its undo covers them.
"""
import copy
import math
import time

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import desk, furniture, ipc, looks, places, room, segments
from ..engine import native
from .bridge import WHITE, hexed

WALLS = "left", "back", "right", "front"
CORNERS = {corner: corner.capitalize() for corner in desk.CORNERS}  # as the page names them
SIDES = "the back", "the right side", "the front", "the left side"  # clockwise from the first corner
NAMES = {"x": "Position", "y": "Position", "angle": "Angle", "length": "Length", "width": "Width of the desk", "depth": "Depth of the desk",
         **dict.fromkeys(WALLS, "Size of the room")}
# What a typed size can be, and how to say so
LIMITS = {"width": ("The desk", desk.WIDTHS, "wide"), "depth": ("The desk", desk.DEPTHS, "deep"), "wide": ("A device", desk.SIZES, "wide"),
          "deep": ("A device", desk.SIZES, "deep"), "tall": ("A device", desk.UPRIGHT["tall"], "high"), "length": ("A strip", desk.LENGTHS, "long")}
STEP = 15  # degrees in which the handle turns with Snap on or Shift held


def plain(value, digits):
    text = f"{value:.{digits}f}"
    text = text.rstrip("0").rstrip(".") if digits else text
    return "0" if text == "-0" else text


def measure(mm, unit):
    return plain(mm / desk.UNITS[unit], 1 if unit == "mm" else 2)


def read(text, unit):
    """The number that somebody typed, in mm if `unit` is a unit of length, with or without the unit behind it. Or None."""
    text = text.strip().lower().rstrip("°")
    ending = next((u for u in desk.UNITS if unit in desk.UNITS and text.endswith(u)), "")
    try:
        value = float(text.removesuffix(ending).strip().replace(",", ".").replace("−", "-"))
    except ValueError:
        return None
    return value * desk.UNITS.get(ending or unit, 1) if desk.number(value) else None


def outside(bridge, unit, value, what, limits, how=""):
    """Says so if a typed size will be another one than what was typed."""
    if measure(value, unit) != measure(desk.bounded(value, limits), unit) and not bridge.message:  # else why nothing changed
        low, high = (measure(end, unit) for end in limits)
        bridge.say(f"{what} can be {low} to {high} {'inch' if unit == 'in' else unit}{how and ' ' + how}.")


class Desk(QObject):
    changed, guided = Signal(), Signal()

    def __init__(self, bridge):
        super().__init__()
        self.bridge, self.chosen = bridge, []  # ids; the last one is the one whose numbers are shown
        self.held = False  # whether the mouse has hold of something
        self.start, self.wish, self.lines = {}, None, []  # of a drag: where all began, where it is now, what it snaps to
        self.grip, self.gripped = time.time_ns(), (None, 0.)  # changes with the same grip are one step to undo, so no earlier window may have had it
        self.pressed, self.turned = 0., ((),)  # where the handle was taken; and of the last turn by keys ((step, revision), start, angle)
        self.known, self.now, self.all, self.told, self.first = {}, {}, [], {}, {}  # told, first: the length of each strip that its light was told last, and that it had before
        self.loose = None, ""  # the drag that took a strip from its monitor or its place, and what is said about that
        self.said = None  # what `one` gives until the next change: a page asks for it hundreds of times
        bridge.changed.connect(self._refresh)
        bridge.ticked.connect(self._carry)
        bridge.lamps.changed.connect(self._tell)
        self._refresh()

    # What is there

    @property
    def data(self):
        return self.bridge.store.data

    def _refresh(self):
        self.known = {d.id: d for d in self.bridge.there if d.id in self.bridge.devices}
        saved = self.data["desk"]["arrangements"][self.data["desk"]["current"]]
        self.now, placed = copy.deepcopy(saved), {e["id"] for e in saved["devices"]}
        desk.fill(self.now, list(self.known.values()))
        self.chosen = [id for id in self.chosen if id in self.known]
        if self.held and not self.start.keys() <= self.known.keys():  # it was unplugged in the user's hand
            self.held, self.wish, self.lines = False, None, []
        shown = self.bridge._shown(on=True)
        self.all = [self._thing(level, e, e["id"] in placed, shown[e["id"]]) for level, e in enumerate(self.now["devices"]) if e["id"] in self.known]
        self.all.sort(key=lambda thing: thing["number"])
        self._fit()
        self._tell()

    def _fit(self):
        """Tell each light how long its strip is now, but not while that changes with the mouse."""
        if self.held:
            return
        for e in self.data["desk"]["arrangements"][self.data["desk"]["current"]]["devices"]:  # how many chips a strip has follows from its length, and every chip must be lit where it is, also after an undo
            lamp = self.bridge.lamps.known.get(e["id"]) or {}
            long = round(e.get("length") or self.first.get(e["id"], 0))  # only what its user said: the way around a room is not the length of a strip
            wants = lamp.get("spacing") and lamp["length"] != long or lamp.get("supply") is not None and lamp["kind"] == "strip" and (lamp["length"], lamp["measured"]) != (long, True)
            if long and wants and self.told.get(e["id"]) != long:  # its supply too: the shop tells the watts of one metre
                self.told[e["id"]] = long  # once, in case it is refused
                if lamp.get("measured"):
                    self.first.setdefault(e["id"], lamp["length"])
                self.bridge.lamps.ask(do="adjust", id=e["id"], length=long)

    def _lies(self, device, e):
        """Where a strip runs, in words. "" if it lies free: only then its middle and its angle say something."""
        if device.kind != "strip":
            return ""
        way = desk.kind_of(e)
        if way == "segments":
            return "In 1 segment" if len(e["segments"]) == 1 else f"In {len(e['segments'])} segments"
        said = desk.key_of(e if way else {"run": desk.ends(self.now, device, e)})  # not e["run"]: one that nobody has moved has none, and lies on its edge all the same
        return places.NAMES.get(said or desk.beside(self.now, device, e) and "desk", "")

    def _thing(self, level, e, placed, shown):
        """A device for the page. `line` is the middle of a strip, corner by corner, from the middle of its box, and `runs` are its straight parts
        with the lights on each, see _runs()."""
        device = self.known[e["id"]]
        made, line, runs = desk.shaped(device, e), [], []
        if device.kind == "strip":
            made, _, line = desk.strip(device, e)
            line = [[x - made.width / 2, y - made.height / 2] for x, y in line]
            runs = self._runs(device, e, line)
        across, down = desk.reach(made, e["angle"])
        on_pad = device.kind != "mousepad" and any(self.known[o["id"]].kind == "mousepad" and self._over(o, e) for o in self.now["devices"][:level] if o["id"] in self.known)
        lies = self._lies(device, e)
        where = lies or f"{self._text(e['x'])}, {self._text(e['y'])} {self.unit}, {self._plain(e['angle'], 1)}°"
        return {"id": e["id"], "name": self.bridge.name(e["id"]), "reported": self.bridge.reported(e["id"]), "kind": device.kind, "type": "Light" if device.kind == "other" else device.kind.capitalize(), "number": self.bridge._number(e["id"]), "level": level, "x": e["x"], "y": e["y"],
                "angle": e["angle"], "width": made.width, "height": made.height, "across": across, "down": down, "tall": e.get("tall", furniture.TALL.get(device.kind, furniture.TALL["other"])), "sized": "size" in e or "tall" in e, "tape": device.height, "onPad": on_pad, "line": line, "runs": runs, "way": desk.kind_of(e), "far": "in" in e,
                "length": sum(run["long"] for run in runs), "first": self.bridge.first[e["id"]], "count": len(device.leds),
                "seen": len(device.leds) * (1 - desk.hanging(e) / e["length"]) if desk.hanging(e) else len(device.leds), "together": device.together,
                "on": e["on"], "placed": placed, "chosen": e["id"] in self.chosen, "where": where,
                "says": f"{self.bridge.name(e['id'])}, " + (lies[0].lower() + lies[1:] if lies else f"{self._text(abs(e['x']))} {self.unit} {'left' if e['x'] < 0 else 'right'} and {self._text(abs(e['y']))} {self.unit} "
                        f"{'behind' if e['y'] < 0 else 'in front'} of the middle, turned {self._plain(e['angle'], 1)} degrees") + ("" if placed else ", not placed yet") + ("" if e["on"] else ", off"),
                "look": shown[0]["name"] if shown[0] else "Off", "mode": shown[1]}

    @staticmethod
    def _runs(device, e, line):
        """The straight parts of a strip, {"a", "b", "from", "to", "low", "high", "long"}: from here to there, which lights are on it, between which ones
        its colors go over into each other, and how many mm it is."""
        if desk.parts(e):
            return segments.runs(device, desk.parts(e), e.get("length"))
        count = len(device.leds)
        shown, found, at, whole = count * (1 - desk.hanging(e) / e["length"]) if desk.hanging(e) else count, [], 0., sum(math.dist(a, b) for a, b in zip(line, line[1:])) or 1
        for a, b in zip(line, line[1:]):
            long = math.dist(a, b)
            found.append({"a": a, "b": b, "from": shown * at / whole, "to": shown * (at + long) / whole, "low": 0, "high": shown, "long": long})
            at += long
        return found

    def _over(self, pad, e):
        """Whether the middle of a device is on this mousepad."""
        x, y = self._turned(e["x"] - pad["x"], e["y"] - pad["y"], -pad["angle"])
        shape = self._shape(pad)
        return abs(x) < shape.width / 2 and abs(y) < shape.height / 2

    _plain = staticmethod(plain)

    def _text(self, mm):
        return measure(mm, self.unit)

    @Slot(float, result=str)
    def typed(self, mm):
        """This length as its user would type it."""
        return self._text(mm)

    unit = Property(str, lambda self: self.data["desk"]["unit"], notify=changed)
    snap = Property(bool, lambda self: self.data["desk"]["snap"], notify=changed)
    things = Property("QVariantList", lambda self: self.all, notify=changed)
    ids = Property("QVariantList", lambda self: self.chosen, notify=changed)
    guides = Property("QVariantList", lambda self: self.lines, notify=guided)
    pulling = Property(bool, lambda self: self.held, notify=guided)
    arrangement = Property(str, lambda self: self.data["desk"]["current"], notify=changed)
    arrangements = Property("QVariantList", lambda self: list(self.data["desk"]["arrangements"]), notify=changed)

    @Property("QVariantMap", notify=changed)
    def space(self):
        """The desk and the walls, in mm to draw and as text to change."""
        left, back, right, front = desk.walls_of(self.now)
        width, depth = self.now["width"], self.now["depth"]
        turn = self.now.get("turn", 0)
        c, s = abs(math.cos(math.radians(turn))), abs(math.sin(math.radians(turn)))
        x, y = (width * c + depth * s) / 2, (width * s + depth * c) / 2  # how far its corners reach toward the walls
        free = [max(way, 0) for way in (-left - x, -back - y, right - x, front - y)]
        corners = list(zip(*(self._turned(a, b, turn) for a in (left, right) for b in (back, front))))
        return {"width": width, "depth": depth, "walls": [left, back, right, front], "turn": turn, "box": [*map(min, corners), *map(max, corners)], "room": "room" in self.now,
                "from": self._from(), "along": self._along(),
                "texts": {"width": self._text(width), "depth": self._text(depth), **dict(zip(WALLS, map(self._text, free)))},
                "size": f"{self._text(right - left)} x {self._text(front - back)} {self.unit}"}

    def _from(self):
        """The name of the room, of the page Room, in which this desk stands. Then its walls are the walls here, see room.walled()."""
        rooms = self.data["rooms"]
        now = room.now(self.data)
        return rooms["current"] if now and any(t["kind"] == "desk" and t["desk"] == self.data["desk"]["current"] for t in now["things"]) else ""

    def _along(self):
        """The strips along the walls, which keep those here while they are the walls of a room, and those that lie in the room."""
        return " and ".join(self.bridge.name(e["id"]) for e in self.now["devices"] if "in" in e or e.get("run", {}).get("edge") == "room" and self._from())

    @Property("QVariantMap", notify=changed)
    def one(self):
        """What is chosen: the numbers of the last one, and what all of them show."""
        if self.said is None:
            self.said = self._one()
        return self.said

    def _tell(self):
        self.said = None  # before the signal: the pages hear it earlier than any slot here
        self.changed.emit()

    def _one(self):
        if not self.chosen:
            return {"count": 0}
        members = [thing for id in self.chosen for thing in self.all if thing["id"] == id]
        last, entry = members[-1], next(e for e in self.now["devices"] if e["id"] == self.chosen[-1])
        modes, shown = {t["mode"] for t in members}, {t["look"] for t in members}
        lamp = self.bridge.lamps.known.get(last["id"], {})  # what it says about itself, if it is on the network or on Bluetooth
        state = self.bridge.state(last["id"])
        return {**last, "count": len(members), "title": last["name"] if len(members) == 1 else f"{len(members)} devices", "state": state,
                "texts": {"x": self._text(last["x"]), "y": self._text(last["y"]), "angle": self._plain(last["angle"], 1), "length": self._text(entry.get("length") or last["length"]),
                          "wide": self._text(last["width"]), "deep": self._text(last["height"]), "tall": self._text(last["tall"]),
                          "density": self._plain(lamp["density"], 0) if lamp.get("density") else "", "spacing": self._text(lamp["spacing"]) if lamp.get("spacing") else ""},
                "lamp": bool(lamp), "runs": lamp.get("runs"), "near": lamp.get("near") if not self.bridge.own(last["id"]) else None, "own": self.bridge.own(last["id"]), "ownEffects": self.bridge.own_effects(last["id"]), "pieces": self._pieces(last, lamp),
                "ends": self._tips(last, entry), **self._way(last, entry), "strip": last["kind"] == "strip" and not any(f.id == last["id"] for f in self.bridge.found), "on": any(t["on"] for t in members),
                "placed": all(t["placed"] for t in members), "mode": modes.pop() if len(modes) == 1 else "", "profile": shown.pop() if len(shown) == 1 else "Different profiles",
                "brightness": round(self.bridge._entry(last["id"])["brightness"]), "main": self.bridge._main() in self.chosen, "color": hexed(self._color()),
                "group": next((name for name, ids in self._groups().items() if set(ids) == set(self.chosen)), "")}

    def _tips(self, thing, entry):
        """Where a strip starts and ends, in numbers and words."""
        if thing["kind"] != "strip":
            return {}
        said = desk.ends(self.now, self.known[thing["id"]], entry)
        for key in ("start", "end"):
            tip = said[key]
            if said["edge"]:
                at, ahead = desk.CORNERS.index(tip["corner"]), tip["mm"] >= 0
                tip.update(corner=CORNERS[tip["corner"]], ahead=ahead, sides=[SIDES[at], SIDES[at - 1]], text=self._text(abs(tip["mm"])))
                tip["short"] = f"{tip['text']} {self.unit} from {tip['corner'].lower()}" if tip["mm"] else f"At the {tip['corner'].lower()} corner"
                tip["says"] = f"{tip['text']} {self.unit} from the corner {tip['corner'].lower()}, along {SIDES[at if ahead else at - 1]}"
            else:
                tip["short"] = ""
                tip["says"] = f"{self._text(tip['x'])}, {self._text(tip['y'])} {self.unit} from the middle of the desk"
        off, slack = said["off"], segments.slack(said["laid"], thing["count"])
        said["trouble"] = "" if abs(off) < slack else f"Its ends are {self._text(abs(off))} {self.unit} {'further apart' if off > 0 else 'closer together'} than the length you typed."
        if said["hangs"]:
            said["trouble"] = f"{self._text(said['hangs'])} {self.unit} of it hang off the desk behind its end."
        said["short"] = off <= -slack  # so the rest may hang there
        said["laidText"] = f"{self._text(said['laid'])} {self.unit}"
        return said

    def _way(self, thing, entry):
        """The corners of a strip in its order, and what is drawn at them: also at those of the desk that it does not pass."""
        if thing["kind"] != "strip":
            return {"way": [], "corners": []}
        device, said, drawn = self.known[thing["id"]], desk.ends(self.now, self.known[thing["id"]], entry), {}
        passed = desk.way(self.now, device, entry)
        for row, at in enumerate(passed, 1):
            known = drawn.setdefault(at["corner"] or row, {"x": at["x"], "y": at["y"], "corner": CORNERS.get(at["corner"], ""), "rows": []})
            known["rows"].append(row)
        if said["edge"]:
            edge = desk.Edge(self.now, device, said["edge"], said["faces"])
            for number, corner in enumerate(CORNERS):
                x, y = edge.point(sum(edge.sides[:number]))
                if math.dist((x, y), (said["start"]["x"], said["start"]["y"])) > 1:
                    drawn.setdefault(corner, {"x": x, "y": y, "corner": CORNERS[corner], "rows": []})
        return {"way": [{"name": f"{CORNERS[at['corner']]} corner" if at["corner"] else "", "right": at["right"], "at": self._text(at["mm"])} for at in passed],
                "corners": [{**at, "text": ", ".join(map(str, at["rows"]))} for at in drawn.values()]}

    def _pieces(self, thing, lamp):
        """What the numbers of a strip mean for its light, and what it shows now."""
        if thing["kind"] != "strip":
            return ""
        said, metres = [], thing["length"] / 1000  # as it lies here, which goes before the length the light itself knows
        if lamp.get("density"):
            said.append(f"{metres * lamp['density']:.0f} LEDs")
        if lamp.get("spacing"):
            said.append(f"{thing['length'] / lamp['spacing']:.0f} chips")
        effect = (self.bridge._lit().get(thing["id"]) or {}).get("effect")
        lit = (f"It runs its own effect {effect} now, so the picture is only close to it" if effect else
               f"The picture shows {thing['count']} pieces as calculated. So far its controller shows one color for all of them" if thing["together"] else
               "Its controller gives all of it one color" if thing["count"] == 1 else f"Its controller lights {thing['count']} pieces, each on its own")
        return (" with ".join(said) + ". " if said else "") + lit + "."

    # Choosing

    @Slot("QVariantList", str)
    def select(self, ids, how):
        """how: only, add or toggle."""
        ids = [str(id) for id in ids]
        old = [] if how == "only" else [id for id in self.chosen if id not in ids]
        self.chosen = old + [id for id in ids if id in self.known and not (how == "toggle" and id in self.chosen)]
        self._refresh()

    @Slot(float, float, float, result=str)
    def at(self, x, y, reach):
        """The device at this point, the top one, or "". `reach` is how many mm beside it still count."""
        return next((t["id"] for t in sorted(self.all, key=lambda t: -t["level"]) if self._hit(t, x, y, reach)), "")

    @staticmethod
    def _turned(x, y, angle):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        return x * c - y * s, x * s + y * c

    def _hit(self, thing, x, y, reach):
        x, y = self._turned(x - thing["x"], y - thing["y"], -thing["angle"])
        if not thing["line"]:
            return abs(x) <= max(thing["width"] / 2, reach) and abs(y) <= max(thing["height"] / 2, reach)

        def beside(run):
            (a, b), (c, d) = run["a"], run["b"]
            share = ((x - a) * (c - a) + (y - b) * (d - b)) / (((c - a) ** 2 + (d - b) ** 2) or 1)
            share = min(max(share, 0), 1)
            return math.dist((x, y), (a + (c - a) * share, b + (d - b) * share))
        return any(beside(run) <= thing["tape"] / 2 + reach for run in thing["runs"])

    @Slot(float, float, float, float, bool)
    def frame(self, x, y, width, height, more):
        """Choose what has its middle in this frame, or the whole of it if it is a strip."""
        def inside(t):
            points = [self._turned(a, b, t["angle"]) for a, b in t["line"]] or [(0, 0)]
            return all(x <= t["x"] + a <= x + width and y <= t["y"] + b <= y + height for a, b in points)
        self.select([t["id"] for t in self.all if inside(t)], "add" if more else "only")

    def _groups(self):
        """The groups made of whole devices. Others are of keys and belong to the device's own page."""
        return {name: [part["device"] for part in parts] for name, parts in self.data["groups"].items() if parts and all(part.keys() == {"device"} for part in parts)}

    @Property("QVariantList", notify=changed)
    def groups(self):
        return [{"name": name, "ids": ids, "on": set(ids) == set(self.chosen)} for name, ids in self._groups().items()]

    @Slot(str)
    def saveGroup(self, name):
        name, ids = desk.tidy_name(name) or looks.free_name(list(self.data["groups"]), "Group"), list(self.chosen)
        if name in self.data["groups"] and name not in self._groups():
            self.bridge.say(f"There is already a group of keys named {name}.")
            return
        self.bridge._edit(f"Group {name}", lambda data: data["groups"].update({name: [{"device": id} for id in ids]}))

    @Slot(str)
    def deleteGroup(self, name):
        if any({"group": name} == part for look in self.data["looks"] for layer in look["layers"] for part in layer.get("lights", ())):
            self.bridge.say(f"A profile uses the group {name}, so it stays.")
            return
        self.bridge._edit(f"Delete the group {name}", lambda data: data["groups"].pop(name, None))

    # Moving. Everything that changes a place goes through _change()

    def _change(self, text, change, drag=None, then=None):
        """One step. `change(now, members)` gets the arrangement and the entries of what is chosen, which are placed by that, and `then(data, members)` after
        that all of looks.json."""
        devices = list(self.known.values())

        def edit(data):
            saved = data["desk"]["arrangements"][data["desk"]["current"]]
            now, keep = copy.deepcopy(saved), {e["id"] for e in saved["devices"]} | set(self.chosen)
            desk.fill(now, devices)
            members, strips = [e for e in now["devices"] if e["id"] in self.chosen], self.bridge.serial(data)
            for e in members:
                self._know(e, strips)
            was = {e["id"]: copy.deepcopy(e) for e in members}
            change(now, members)
            desk.fill(now, devices)
            now["devices"] = [e for e in now["devices"] if e["id"] in keep]
            saved.clear()
            saved.update(now)
            if then:
                then(data, [e for e in now["devices"] if e["id"] in self.chosen])
            for e in now["devices"]:
                if e["id"] in was:
                    desk.remember(was[e["id"]], e)
                    if e["id"] in strips and "length" in e:
                        strips[e["id"]]["length"] = e["length"]
        return self.bridge._edit(text, edit, drag)

    def _know(self, e, strips):
        """How long a strip is, as its user said it to the light before it had a place, or in a version that kept it only there."""
        lamp = self.bridge.lamps.known.get(e["id"]) or {}
        if self.known[e["id"]].kind == "strip" and "length" not in e and (long := strips[e["id"]].get("length") if e["id"] in strips else lamp.get("measured") and lamp["length"]):
            e["length"] = desk.bounded(long, desk.LENGTHS)

    def _name(self):
        return self.bridge.together(self.chosen)

    def _spots(self):
        return {e["id"]: (e["x"], e["y"], e["angle"]) for e in self.now["devices"] if e["id"] in self.chosen}

    def _shape(self, e):
        return desk.shaped(self.known[e["id"]], e)

    def _tied(self):
        """What the chosen strips belong to: {id: what is said when it is taken from its monitor in the room, its ready-made place or its edge}."""
        names, found = {one["on"]: one["name"] for one in room.screens(self.data)}, {}
        for e in self.now["devices"]:
            if e["id"] in self.chosen and e.get("screen", {}).get("on") in names:
                found[e["id"]] = f"{self.bridge.name(e['id'])} does not move with {names[e['screen']['on']]} any more."
            elif e["id"] in self.chosen and "place" in e:
                found[e["id"]] = f"{self.bridge.name(e['id'])} is not at its place {places.NAMES[e['place']['kind']]} any more."
            elif e["id"] in self.chosen and self.known[e["id"]].kind == "strip" and (edge := desk.ends(self.now, self.known[e["id"]], e)["edge"]):
                found[e["id"]] = f"{self.bridge.name(e['id'])} does not follow the {'walls' if edge == 'room' else 'edge of the desk'} any more."
        return found

    def _moved(self, text, change, drag):
        """Move or turn by hand, and say if a strip does not belong to its monitor or its place after that. It is said until this drag ends."""
        was = self._tied()
        if not self._change(text, change, drag):
            return
        lost = [said for id, said in was.items() if id not in self._tied()]
        self.loose = (drag, f"{' '.join(lost)} Undo brings that back.") if lost else self.loose if drag and self.loose[0] == drag else (None, "")
        if self.loose[1]:
            self.bridge.say(self.loose[1])

    def _move(self, start, dx, dy, drag=None):
        """Move together from `start`, no further than all of them can go."""
        def change(now, members):
            ends = [(desk.settle(now, self._shape(e), start[e["id"]][0] + dx, start[e["id"]][1] + dy, e["angle"]), start[e["id"]]) for e in members]
            right, down = min((end["x"] - x for end, (x, _, _) in ends), key=abs), min((end["y"] - y for end, (_, y, _) in ends), key=abs)
            for e in members:
                x, y, _ = start[e["id"]]
                e.update(x=round(x + right, 2), y=round(y + down, 2))
        self._moved(f"Move {self._name()}", change, drag)

    def _turn(self, start, angle, drag=None):
        """Turn the last one to `angle`, and the others around it."""
        x0, y0, a0 = start[self.chosen[-1]]

        def change(now, members):
            for e in members:
                x, y, a = start[e["id"]]
                dx, dy = self._turned(x - x0, y - y0, angle - a0)
                e.update(desk.settle(now, self._shape(e), x0 + dx, y0 + dy, a + angle - a0))
        self._moved(f"Turn {self._name()}", change, drag)

    @Slot()
    def grab(self):
        self.start, self.grip, self.held = self._spots(), self.grip + 1, True

    @Slot(float, float, float)
    def drag(self, dx, dy, distance):
        """Mm since grab(). The change follows with the next picture, however often the mouse reports."""
        self.wish = "move", dx, dy, distance

    def _direction(self, x, y):
        """Of this point as seen from where the middle of the last chosen one was: degrees clockwise from the back."""
        x0, y0, _ = self.start[self.chosen[-1]]
        return math.degrees(math.atan2(x - x0, y0 - y))

    @Slot(float, float)
    def grabTurn(self, x, y):
        """The handle is taken at this point of the desk."""
        self.grab()
        self.pressed = self._direction(x, y)

    @Slot(float, float, bool, bool)
    def aim(self, x, y, shift, alt):
        """The pointer is here now: the last chosen one turns as far as the pointer went around it, in steps of STEP with Snap on or Shift, never with Alt."""
        if not self.held:
            return
        angle = self.start[self.chosen[-1]][2] + self._direction(x, y) - self.pressed
        step = STEP if (self.snap or shift) and not alt else .1
        self.wish = "turn", round(round(angle / step) * step, 1)

    def _carry(self):
        if not self.wish or not self.chosen or set(self.chosen) != set(self.start):
            return
        (kind, *how), self.wish = self.wish, None
        if callable(kind):  # something of strips.py
            kind(*how)
            return
        if kind == "corner":
            self._bend(*how)
            return
        if kind == "tip":
            self._tip(*how)
            return
        if kind == "row":
            self._row(*how)
            return
        if kind == "turn":
            self._turn(self.start, how[0], f"desk{self.grip}")
            return
        dx, dy, distance = how
        x0, y0, _ = self.start[self.chosen[-1]]
        x, y, lines = x0 + dx, y0 + dy, []
        if self.snap:
            x, y, lines = desk.snapped(self.now, self.known, self.chosen[-1], x, y, distance, self.chosen)
        self._move(self.start, x - x0, y - y0, f"desk{self.grip}")
        self.lines = [list(line) for line in lines]
        self.guided.emit()

    @Slot()
    def drop(self):
        if not self.held:  # Escape has let go of it before the mouse
            self.wish = None
            return
        self._carry()
        self.wish, self.lines, self.held = None, [], False
        self._fit()
        self.guided.emit()

    @Slot(result=bool)
    def cancel(self):
        """Leave everything as it was before the drag. Returns whether there was one. The mouse may still move: that does nothing any more."""
        held, self.wish, self.lines, self.held = self.held, None, [], False
        if held:
            if self.loose[1]:
                self.loose = None, ""
                self.bridge.say("")
            self.start, self.moved = {}, True
            self.guided.emit()
            self.bridge.let_go(f"desk{self.grip}")
        return held

    def _again(self, what):
        """The grip for keys: presses in quick succession are one step."""
        if self.gripped[0] != (what, tuple(self.chosen)) or time.monotonic() - self.gripped[1] > 1:
            self.grip += 1
        self.gripped = (what, tuple(self.chosen)), time.monotonic()
        return f"desk{self.grip}"

    @Slot(float, float)
    def nudge(self, dx, dy):
        if self.held:  # by the mouse
            return
        if len(self.chosen) == 1 and self.one["ends"].get("edge"):  # it stays there
            self.slideTip("start", dx, dy)
        elif self.chosen:
            self._move(self._spots(), dx, dy, self._again("move"))

    @Slot(float)
    def turn(self, by):
        if not self.chosen or self.held:
            return
        grip = self._again("turn") if abs(by) < 90 else None
        # Presses in quick succession count from where they began, as a drag does: what a wall pushed away comes back
        if grip is None or self.turned[0] != (grip, self.data["revision"]):
            spots = self._spots()
            self.turned = (), spots, spots[self.chosen[-1]][2]
        _, spots, angle = self.turned
        self._turn(spots, angle + by, grip)
        self.turned = (grip, self.data["revision"]), spots, angle + by

    @Slot(bool)
    def stack(self, front):
        def change(now, members):
            rest = [e for e in now["devices"] if e["id"] not in self.chosen]
            now["devices"] = rest + members if front else members + rest
        self._change(f"{self._name()} {'on top' if front else 'to the bottom'}", change)

    @Slot()
    def keep(self):
        """The places are right as they are."""
        self._change(f"Place {self._name()}", lambda now, members: None)

    @Slot(bool)
    def setOn(self, on):
        self._change(f"{self._name()} {'on' if on else 'off'}", lambda now, members: [e.update(on=on) for e in members])

    # Numbers

    def _read(self, text, unit):
        value = read(text, unit)
        if value is None:
            self.bridge.say("Please enter a number.")
            self._tell()  # so that the field shows the old one again
        return value

    def _outside(self, value, what, limits, how):
        outside(self.bridge, self.unit, value, what, limits, how)

    @Slot(str, str)
    def setNumber(self, key, text):
        value = self._read(text, "" if key in ("angle", "density") else self.unit)
        if value is None:
            return
        spots = self._spots()
        if key in ("x", "y"):
            x, y, _ = spots[self.chosen[-1]]
            self._move(spots, *((value - x, 0) if key == "x" else (0, value - y)))
            now = self._spots().get(self.chosen[-1], spots[self.chosen[-1]])["xy".index(key)]
            if abs(now - value) > 1 and not self.bridge.message:  # a wall, as nothing may get lost behind it
                self.bridge.say(f"{self._name()} can go no further than {self._text(now)} {self.unit}: there is the wall.")
        elif key == "angle":
            self._turn(spots, value)
        elif key in ("wide", "deep", "tall"):
            def change(now, members):
                e, one = members[-1], self.known[self.chosen[-1]]
                if key == "tall":
                    e["tall"] = desk.bounded(value, desk.UPRIGHT["tall"])
                    return
                size = e.get("size", [one.width, one.height])
                e["size"] = [desk.bounded(value, desk.SIZES), size[1]] if key == "wide" else [size[0], desk.bounded(value, desk.SIZES)]
                e.update(desk.settle(now, self._shape(e), e["x"], e["y"], e["angle"]))
            self._change(f"Size of {self._name()}", change)
        elif key in ("density", "spacing"):  # not an edit of the desk, so undo does not know it
            self.bridge.lamps.ask(do="adjust", id=self.chosen[-1], **{key: value})
        elif key == "length":
            self._strip("Length", lambda now, device, e: desk.set_length(now, device, e, value))
        elif key in ("width", "depth"):
            self._change(NAMES[key], lambda now, _: now.update({key: desk.bounded(value, desk.WIDTHS if key == "width" else desk.DEPTHS)}))
        elif self._from():
            self.bridge.say("The walls are those of the room. Change them on the page Room.")
        else:
            limits = 0, desk.FAR - self.now["width" if key in ("left", "right") else "depth"] / 2
            def change(now, _):
                at, half = WALLS.index(key), now["width" if key in ("left", "right") else "depth"] / 2
                walls = list(desk.walls_of(now))
                walls[at] = round(min(half + max(value, 0), desk.FAR), 2) * (-1 if at < 2 else 1)
                now["room"] = walls
            self._change(NAMES[key], change)
            self._outside(value, "That wall", limits, "from the desk")
        if key in LIMITS:  # after the change, which takes any message away
            self._outside(value, *LIMITS[key])

    @Slot()
    def standardSize(self):
        """The size of the device as its maker or its shape file gives it, instead of a typed one."""
        def change(now, members):
            e = members[-1]
            e.pop("size", None), e.pop("tall", None)
            e.update(desk.settle(now, self._shape(e), e["x"], e["y"], e["angle"]))
        self._change(f"Standard size of {self._name()}", change)

    @Slot()
    def standardDesk(self):
        self._change("Standard size of the desk", lambda now, _: now.update(zip(("width", "depth"), desk.USUAL)))

    def _begin(self, e):
        """Where a strip begins, on the desk."""
        made, _, line = desk.strip(self.known[e["id"]], e)
        x, y = self._turned(line[0][0] - made.width / 2, line[0][1] - made.height / 2, e["angle"])
        return e["x"] + x, e["y"] + y

    def _reshape(self, text, change, drag=None):
        """Change a strip. Its start stays where it is, or goes where `change` says."""
        def edit(_, members):
            e = next(e for e in members if e["id"] == self.chosen[-1])
            old = self._begin(e)
            x, y = change(e) or old
            e["bends"] = desk.tidy_bends(e.get("bends", []), self._long(e))
            now_x, now_y = self._begin(e)
            e.update(x=round(e["x"] + x - now_x, 2), y=round(e["y"] + y - now_y, 2))
        self._moved(f"{text} of {self._name()}", edit, drag)

    def _long(self, e):
        """How long a strip lies here."""
        return e.get("laid", e.get("length", self.known[e["id"]].width))

    # The ends of a strip

    CORNERS = Property("QVariantList", lambda self: list(CORNERS.values()), constant=True)

    def _strip(self, text, change, drag=None, then=None):
        """`change(now, device, entry)` for the chosen strip, with the calls of core/desk.py. `then`: see _change()."""
        id = self.chosen[-1]
        self._change(f"{text} of {self._name()}", lambda now, members: change(now, self.known[id], next(e for e in members if e["id"] == id)), drag, then)

    @Slot(str, str, bool, str)
    def setTip(self, key, corner, ahead, text):
        """The start or the end of a strip on an edge: this far from a corner, clockwise or the other way."""
        value = self._read(text, self.unit)
        name = next((k for k, v in CORNERS.items() if v == corner), None)
        if value is not None and name:
            place = [name, abs(value) if ahead else -abs(value)]
            self._strip(key.capitalize(), lambda now, device, e: (desk.set_start if key == "start" else desk.set_end)(now, device, e, place))

    @Slot(str)
    def grabTip(self, key):
        self.grip, self.held = self.grip + 1, True
        self.start = {self.chosen[-1]: key}

    @Slot(float, float)
    def dragTip(self, x, y):
        self.wish = "tip", x, y

    def _tip(self, x, y):
        key = self.start[self.chosen[-1]]
        put = desk.set_start if key == "start" else desk.set_end

        def change(now, device, e):
            put(now, device, e, (x, y))
            tip = desk.ends(now, device, e)
            if self.snap and tip["edge"]:  # whole centimetres are easier to measure
                put(now, device, e, [tip[key]["corner"], round(tip[key]["mm"] / 10) * 10])
        self._strip(key.capitalize(), change, f"desk{self.grip}")

    @Slot(str, float, float)
    def slideTip(self, key, dx, dy):
        """Move an end this way, as far as its edge allows."""
        if self.held:
            return
        tip = self.one["ends"][key]
        self._strip(key.capitalize(), lambda now, device, e: (desk.set_start if key == "start" else desk.set_end)(now, device, e, (tip["x"] + dx, tip["y"] + dy)), self._again(key))

    @Slot()
    def turnRound(self):
        self._strip("Direction", desk.turn_round)

    @Slot()
    def freeEnd(self):
        """Its end lies where the typed length says again."""
        self._strip("End", lambda now, device, e: desk.set_end(now, device, e, None))

    @Slot(bool)
    def hang(self, on):
        """What is longer than the way to its end hangs off the desk there; or its lights are spread over that way."""
        self._strip("End", lambda now, device, e: e.update(hangs=True) if on else e.pop("hangs", None))

    @Slot()
    def takeLength(self):
        """What lies between its ends is its length."""
        self._strip("Length", lambda now, device, e: desk.set_length(now, device, e, desk.ends(now, device, e)["laid"]))

    # The way of a strip: rows are its start, 0, then its corners, then its end

    lightened = Signal()
    litRow = Property(int, lambda self: self._lit, notify=lightened)
    _lit = -1

    @Slot(int, bool)
    def light(self, row, on):
        """This row is under the mouse, in the list or in the picture, or no longer."""
        if on or self._lit == row:
            self._lit = row if on else -1
            self.lightened.emit()

    @Slot(int)
    def startHere(self, row):
        self._strip("Start", lambda now, device, e: desk.start_at(now, device, e, row - 1))

    @Slot(str)
    def startCorner(self, corner):
        self.setTip("start", corner, True, "0")

    @Slot(int)
    def grabRow(self, row):
        self.grip, self.held = self.grip + 1, True
        self.start, self.moved = {self.chosen[-1]: (row, copy.deepcopy(next(e for e in self.now["devices"] if e["id"] == self.chosen[-1])))}, True

    @Slot(int)
    def moveRow(self, to):
        self.wish = "row", to

    def _row(self, to):
        """As if it had been moved from where it was taken, wherever it has been since."""
        row, was = self.start[self.chosen[-1]]

        def change(now, device, e):
            e.clear()
            e.update(copy.deepcopy(was))
            self.moved = desk.reorder(now, device, e, row, to) or row == to
        self._strip("Way", change, f"desk{self.grip}")

    @Slot()
    def dropRow(self):
        self.drop()
        self._explain()

    def _explain(self):
        if not self.moved:
            self.bridge.say("Along an edge the strip passes its corners in turn, so it goes on as before. The first corner says where it starts, the second which way round.", trouble=False)

    @Slot(int, int, result=int)
    def shiftRow(self, row, by):
        """Move a row by keyboard. Returns where it is now."""
        was, name = self.one["way"], None
        if 0 < row <= len(was):
            name = was[row - 1]["name"]
        to = min(max(row + by, 0), len(was) + 1)
        if to == row:
            return row
        self.grabRow(row)
        self._row(to)
        self.held = False
        self._explain()
        now = [at["name"] for at in self.one["way"]]
        return 0 if row == 0 else len(now) + 1 if name is None else to if not name else now.index(name) + 1 if name in now else 0

    @Slot()
    def addCorner(self):
        """In the middle of the longest straight part, turning right."""
        def change(e):
            ends = [0, *(abs(b) for b in e.get("bends", [])), self._long(e)]
            low, high = max(zip(ends, ends[1:]), key=lambda part: part[1] - part[0])
            e["bends"] = [*e.get("bends", []), round((low + high) / 2, 1)]
        self._reshape("New corner", change)

    @Slot(int, str)
    def setCorner(self, number, text):
        value = self._read(text, self.unit)
        if value is not None:
            self._reshape("Corner", lambda e: e["bends"].__setitem__(number, math.copysign(abs(value), e["bends"][number])))

    @Slot(int)
    def flipCorner(self, number):
        self._reshape("Corner", lambda e: e["bends"].__setitem__(number, -e["bends"][number]))

    @Slot(int)
    def removeCorner(self, number):
        self._reshape("Corner", lambda e: e["bends"].__delitem__(number))  # nothing is given back: that would be a new start

    @Slot(int)
    def grabCorner(self, number):
        """Hold a corner, counted from 0."""
        e = next(e for e in self.now["devices"] if e["id"] == self.chosen[-1])
        self.grip, self.held = self.grip + 1, True
        self.start = {e["id"]: (number + 1, copy.deepcopy(e))}

    @Slot(float, float, float)
    def dragCorner(self, x, y, distance):
        self.wish = "corner", x, y, distance

    @Slot(int, float, float)
    def nudgeCorner(self, number, dx, dy):
        """The same by keyboard, by so many mm."""
        if self.held:
            return
        at = desk.way(self.now, self.known[self.chosen[-1]], next(e for e in self.now["devices"] if e["id"] == self.chosen[-1]))[number]
        grip = self._again(f"corner {number}")
        self.grabCorner(number)
        self.held, self.grip = False, int(grip.removeprefix("desk"))
        self._bend(at["x"] + dx, at["y"] + dy, 0)
        self.lines = []
        self.guided.emit()

    def _bend(self, x, y, distance):
        """Bring the held corner here, or as near as the strip can lie. The other corners stay in their lines, and the end takes up the length."""
        (k, was), device = self.start[self.chosen[-1]], self.known[self.chosen[-1]]
        lines, half = [], device.height / 2
        if self.snap:
            walls = [[-self.now["width"] / 2, self.now["width"] / 2], [-self.now["depth"] / 2, self.now["depth"] / 2]]
            if "room" in self.now and not self.now.get("turn"):
                walls = [low_high + [self.now["room"][axis] + 2 * half, self.now["room"][axis + 2] - 2 * half] for axis, low_high in enumerate(walls)]
            spot = [x, y]
            for axis in (0, 1):  # beside an edge, on either side of it
                near = min((edge + side for edge in walls[axis] for side in (-half, half)), key=lambda at: abs(at - spot[axis]))
                if abs(near - spot[axis]) <= distance:
                    spot[axis] = near
                    lines.append((axis, near))
            x, y = spot
        begin = self._begin(was)
        _, _, line = desk.strip(device, was)
        points = [(a - line[0][0], b - line[0][1]) for a, b in line]
        way = [((c - a) / math.dist((a, b), (c, d)), (d - b) / math.dist((a, b), (c, d))) for (a, b), (c, d) in zip(points, points[1:])]
        dx, dy = (new - old for new, old in zip(self._turned(x - begin[0], y - begin[1], -was["angle"]), points[k]))

        def bent(before, after):
            """The points with the corner moved by so much along the part before it and the one after it, and how long the parts are then, but for the last."""
            made = points[:]
            made[k - 1] = points[k - 1][0] + after * way[k][0], points[k - 1][1] + after * way[k][1]  # its line moves sideways
            made[k] = points[k][0] + before * way[k - 1][0] + after * way[k][0], points[k][1] + before * way[k - 1][1] + after * way[k][1]
            made[k + 1] = points[k + 1][0] + before * way[k - 1][0], points[k + 1][1] + before * way[k - 1][1]
            return made, [(c - a) * u + (d - b) * v for (a, b), (c, d), (u, v) in zip(made, made[1:], way)][:-1]

        def most(goal, put):
            """As much of `goal` as leaves every part some length and all of them no more than the strip has."""
            low, high = 0., 1.
            for share in (1., *[None] * 20):
                share = (low + high) / 2 if share is None else share
                parts = bent(*put(goal * share))[1]
                low, high = (share, high) if min(parts) >= 1 and sum(parts) <= self._long(was) - 1 else (low, share)
                if low == 1:
                    break
            return goal * low
        before = most(dx * way[k - 1][0] + dy * way[k - 1][1], lambda by: (by, 0))
        after = most(dx * way[k][0] + dy * way[k][1], lambda by: (before, by))
        first = before  # the other part may be shorter now, and leave more for this one
        points, parts = bent(first + most(dx * way[k - 1][0] + dy * way[k - 1][1] - first, lambda by: (first + by, after)), after)
        moved = self._turned(*points[0], was["angle"])

        def change(e):
            at, bends = 0, []
            for part, bend in zip(parts, was["bends"]):
                at += part
                bends.append(round(math.copysign(at, bend), 2))
            e["bends"] = bends
            return begin[0] + moved[0], begin[1] + moved[1]
        self._reshape("Corner", change, f"desk{self.grip}")
        self.lines = [list(line) for line in lines]
        self.guided.emit()

    @Slot(str)
    def along(self, what, faces=()):
        """Lay the strip along the back of a rectangle and, if it is longer, around its corners. desk: outside its edge,
        under: below the desk, or on the upright edge of its top on the sides `faces`, room: inside the walls."""
        device = self.known[self.chosen[-1]]

        def change(now, members):
            e = next(e for e in members if e["id"] == device.id)
            was, before = desk.ends(now, device, e), e.get("past", {}).get(desk.key_of({"run": {"edge": what, "faces": [*faces]}}), {})
            if not was["edge"] and "run" in before:  # as it was there the last time
                desk.take_place(now, device, e, before)
                return
            for key in ("segments", "screen", "place", "at", "in"):
                e.pop(key, None)
            e.update(desk.along(now, device, e.get("length", device.width), what))
            if was["edge"]:  # it keeps its start, its direction and an end that was set
                desk.lay(now, device, e, {"edge": what, "clockwise": was["clockwise"], **{k: [was[k]["corner"], was[k]["mm"]] for k in ("start", "end") if was[k]["set"]}})
            if what == "under":  # also on none of them: then its user has said that
                desk.set_faces(now, device, e, faces)
        around = desk.Edge(self.now, device, what, faces).around
        long = next(e for e in self.now["devices"] if e["id"] == device.id).get("length", device.width)
        self._change(f"{self._name()} " + {"desk": "around the desk", "under": "under the desk", "room": "along the walls"}[what], change, then=lambda data, _: room.release(data, device.id))
        if what != "room" and long > around:
            self.bridge.say(f"The strip is {self._text(long - around)} {self.unit} longer than the way around, so its ends overlap.", trouble=False)

    # The arrangement

    @Slot(bool)
    def setRoom(self, on):
        self._change("Show the room" if on else "Only the desk", lambda now, _: now.update(room=list(desk.walls_of(now))) if on else now.pop("room", None))

    @Slot(str)
    def setUnit(self, unit):
        self.bridge._edit("Unit", lambda data: data["desk"].update(unit=unit))

    @Slot(bool)
    def setSnap(self, on):
        self.bridge._edit("Snapping", lambda data: data["desk"].update(snap=on))

    @Slot(str)
    def choose(self, name):
        self.bridge._edit(f"Arrangement {name}", lambda data: self._use(data, name))

    @staticmethod
    def _desks(data):
        """The desks of each room. Each one says which arrangement it is."""
        return [[thing for thing in room["things"] if thing["kind"] == "desk"] for room in data["rooms"]["rooms"].values()]

    def _use(self, data, name):
        """The desk in the room becomes this arrangement too, unless the room has another desk for it."""
        old, data["desk"]["current"] = data["desk"]["current"], name
        for desks in self._desks(data):
            if name not in [one["desk"] for one in desks]:
                next((one for one in desks if one["desk"] == old), {})["desk"] = name

    def _instead(self, data, old, name):
        """No desk may name an arrangement that is gone."""
        data["desk"]["current"] = name
        for one in sum(self._desks(data), []):
            if one["desk"] == old:
                one["desk"] = name

    @Slot()
    def copyArrangement(self):
        def change(data):
            all_ = data["desk"]["arrangements"]
            name = looks.free_name(list(all_), data["desk"]["current"])
            all_[name] = copy.deepcopy(all_[data["desk"]["current"]])
            self._use(data, name)
        self.bridge._edit("New arrangement", change)

    @Slot(str)
    def rename(self, name):
        name, old = desk.tidy_name(name), self.arrangement
        if name in ("", old):
            return
        if name in self.arrangements:
            self.bridge.say(f"There is already an arrangement named {name}.")
            return

        def change(data):
            data["desk"]["arrangements"] = {name if k == old else k: v for k, v in data["desk"]["arrangements"].items()}
            self._instead(data, old, name)
        self.bridge._edit(f"Rename {old}", change)

    @Slot()
    def deleteArrangement(self):
        def change(data):
            if len(data["desk"]["arrangements"]) > 1:
                old = data["desk"]["current"]
                del data["desk"]["arrangements"][old]
                self._instead(data, old, next(iter(data["desk"]["arrangements"])))
        self.bridge._edit(f"Delete the arrangement {self.arrangement}", change)

    # Light

    @Slot(float, float, result=bool)
    def press(self, x, y):
        """Start a wave here, or press the key that is here. Returns whether it could."""
        id = self.at(x, y, 0)
        if id and id == self.bridge._main():
            thing = next(t for t in self.all if t["id"] == id)
            a, b = self._turned(x - thing["x"], y - thing["y"], -thing["angle"])
            own = self.known[id]
            a, b = (a / thing["width"] + .5) * own.width, (b / thing["height"] + .5) * own.height
            key = next((s.light for s in self.bridge.spots[id] if s.cap and s.x <= a < s.x + s.w and s.y <= b < s.y + s.h), -1)
            if self.bridge.press_key(self.known[id], key):
                return True
        far = max(abs(x), abs(y)) > ipc.Presses.DESK
        if far:
            self.bridge.say(f"Waves can start up to {self._text(ipc.Presses.DESK)} {self.unit} from the middle of the desk.")
        else:
            self.bridge.presses.send((x, y), on_desk=True)
        return not far

    @Property(str, notify=changed)
    def calm(self):
        """The profile, if nothing in it answers a press."""
        def answers(look):
            return any(l.get("on", True) and l.get("when") != "idle" and (p := native.patterns().get(l["pattern"])) and "keys" in p.hears for l in look["layers"])
        shown = [look for look, *_ in self.bridge._shown().values() if look]
        return shown[0]["name"] if shown and not any(map(answers, shown)) else ""

    @Slot()
    def addWaves(self):
        """Put water over the profile that the button is about. It answers presses on every device that shows it."""
        name = self.calm or self.bridge.current
        self.bridge._edit(f"Waves in {name}", lambda data: self.bridge.put_layer(looks.find(data, name), {"pattern": "water", "blend": "add"}, "type"))

    @Slot(str)
    def identify(self, id, lights="", what=""):
        """`lights`: only these, "3-12", and `what` they are."""
        if self.bridge.off:  # the service would keep it until the lights are on again
            self.bridge.say("Turn the lights on first.")
            return
        light = self.bridge._lit().get(id) or {}
        if light.get("steady"):
            self.bridge.say(f"{self.bridge.name(id)} can't blink: it gets one still picture, as {light.get('because') or 'it may store each color'}.")
            return
        ipc.leave("identify", f"{id}\n{lights}" if lights else id)
        self.bridge.say(f"{what or self.bridge.name(id)} blinks white for 5 seconds.", trouble=False)

    @Slot(bool)
    def setNear(self, on):
        self.bridge.lamps.ask(do="adjust", id=self.chosen[-1], near=on)

    @Slot(int, str)
    def setBrightness(self, value, drag):
        self.bridge._edit(f"Brightness of {self._name()}", lambda data: [looks.set_device(data, id, brightness=value) for id in self.chosen], drag)

    @Slot(str)
    def setMode(self, mode):
        self.bridge.change_modes([id for id in self.chosen if mode != "mirror" or id != self.bridge._main()], mode)

    @Slot(str)
    def setProfile(self, name):
        """This profile for the chosen devices, whatever the others show."""
        self.bridge.give_profile(list(self.chosen), name)

    def _painted(self, look, ids):
        """The layer that gives exactly these devices one color, if the look has one."""
        return next((l for l in look["layers"] if self.bridge._still(l) and l.get("on", True) and "lights" in l
                     and sorted(map(str, l["lights"])) == sorted(str({"device": id}) for id in ids)), None)

    def _color(self):
        shown = self.bridge._shown()
        look = shown.get(self.chosen[-1], (None,))[0]  # none: it has just gone, and _refresh() comes in a moment
        layer = look and self._painted(look, self._sharing(shown)[look["name"]])
        return (layer or {}).get("colors", WHITE)[0]

    def _sharing(self, shown):
        """The chosen devices by the name of the profile they show."""
        found = {}
        for id in self.chosen:
            if shown[id][0]:
                found.setdefault(shown[id][0]["name"], []).append(id)
        return found

    @Slot(str, str)
    def setColor(self, color, drag):
        """One color on the chosen devices, over what they show."""
        value, sharing = int(color.lstrip("#")[-6:], 16), self._sharing(self.bridge._shown())
        if not sharing:
            self.bridge.say("Turn the lights on first.")

        def change(data):
            for name, ids in sharing.items():
                look = looks.find(data, name)
                layer = self._painted(look, ids)
                if layer:
                    layer["colors"] = [value]
                else:
                    self.bridge.put_layer(look, {"pattern": "sync", "colors": [value], "lights": [{"device": id} for id in ids]}, "base")
        if sharing:
            self.bridge._edit(f"Color of {self._name()}", change, drag)
