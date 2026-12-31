"""How the chosen strip runs if it is not in one piece at one height, under the name `Y`: which sides of the desk it is on the upright edge of,
behind which monitor it is, and its segments. See core/desk.py and core/segments.py.

It works on what is chosen on the Desk page, desk.py, and changes it the same way, so one undo takes back one drag here too.
"""
import copy
import math

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import ambient, desk, places, room, segments
from . import placing

SIDES = {"back": "Behind", "right": "Right", "front": "Front", "left": "Left"}
ON = {"top": "On the desk", "under": "Below the desk", "back": "Upright edge behind", "right": "Upright edge, right", "front": "Upright edge in front", "left": "Upright edge, left",
      "free": "Somewhere else"}
SHINES = {"up": "Up", "down": "Down", "back": "To the back", "front": "To the front", "left": "To the left", "right": "To the right", "all": "All around"}
TYPED = "Size as typed"
MANY = 4  # sides of a screen


def key_of(names, value):
    return next(key for key, name in names.items() if name == value)


class Strips(QObject):
    changed = Signal()

    def __init__(self, bridge, table):
        super().__init__(bridge)
        self.bridge, self.table = bridge, table
        self.which, self.row, self.spot = "", 0, -1  # the strip, its chosen segment and the chosen point of that, or -1
        self.shown = {}
        table.changed.connect(self._refresh)
        self._refresh()

    def _one(self):
        """The strip that is chosen alone and its entry, or None."""
        if len(self.table.chosen) != 1 or self.table.known[self.table.chosen[0]].kind != "strip":
            return None
        id = self.table.chosen[0]
        return self.table.known[id], next(e for e in self.table.now["devices"] if e["id"] == id)

    def _refresh(self):
        one = self._one()
        if (one[0].id if one else "") != self.which:
            self.which, self.row, self.spot = one[0].id if one else "", 0, -1
        self.shown = self._look(*one) if one else {"way": ""}
        self.changed.emit()

    now = Property("QVariantMap", lambda self: self.shown, notify=changed)
    surfaces = Property("QVariantList", lambda self: list(ON.values()), constant=True)
    aims = Property("QVariantList", lambda self: list(SHINES.values()), constant=True)
    corners = Property("QVariantList", lambda self: [corner.capitalize() for corner in segments.CORNERS], constant=True)

    def _look(self, device, entry):
        way, said = desk.kind_of(entry), desk.ends(self.table.now, device, entry)
        faces, key = said["faces"], desk.key_of(entry if way else {"run": said})  # what it lies on now: one that is new has no "run" yet, and one pulled off its edge none any more
        apart = 0 if key or way else desk.beside(self.table.now, device, entry)
        free = {"key": "", "label": {"segments": "In segments"}.get(way, f"Around the desk, {self._say(apart)} outside" if apart else "Lies free"), "hint": "", "picture": "place-desk" if apart else "place-line"}
        claims = next((thing["name"] for thing in (room.now(self.table.data) or {"things": []})["things"] if thing.get("device") == device.id), "")
        found = {"way": way, "faces": [{"side": side, "name": name, "on": side in faces} for side, name in SIDES.items()],
                 "card": next((card for card in self.cards if card["key"] == key), free),
                 "free": "Another strip is around the desk already, so this one is beside it until you say where it runs." if apart else "It lies free. Drag Start, or lay it along an edge to measure from a corner.",
                 "claims": f"In the room it is {claims}, and it is lit there. Choose a place to lay it here instead." if claims else ""}
        where = desk.at_wall(entry) or ("back" if said["edge"] == "desk" or "back" in faces else "")
        mm, color = entry.get("wall", (segments.WALL, segments.WHITE))
        found["wallLit"] = {"part": where, "away": self.table._text(mm), "unit": self.table.unit, "color": f"#{color:06X}", "same": self._say(ambient.FINEST / ambient.SPOT)} if where else {}
        return {**found, **{"screen": self._screen, "place": self._place, "segments": self._segments}.get(way, lambda *_: {})(device, entry)}

    def _say(self, mm):
        return f"{self.table._text(abs(mm))} {self.table.unit}"

    def _edit(self, text, change, drag=None, then=None):
        self.table._strip(text, change, drag, then)

    @Slot(str, bool)
    def setFace(self, side, on):
        """This side of a strip along the desk: on the upright edge of its top, or below it."""
        def change(now, device, e):
            faces = set(desk.ends(now, device, e)["faces"])
            desk.set_faces(now, device, e, faces | {side} if on else faces - {side})
        self._edit("Side", change)

    @Slot(str, bool)
    def sayUpright(self, id, on):
        """What nobody has said yet about a strip under the edge of the desk, see desk.unsaid(): its part behind is upright, or all of it is below. The rest stays."""
        self.table.select([id], "only")
        self.table.along("under", ["back"] if on else ())

    @Slot(str, str, str)
    def setWall(self, key, text, drag):
        """How far the wall is that this strip lights, or its color. The one behind a monitor has setScreen()."""
        one = self._one()
        if not one:
            return
        mm, color = one[1].get("wall", (segments.WALL, segments.WHITE))
        if key == "wall":
            if (mm := self.table._read(text, self.table.unit)) is None:
                return
        else:
            color = int(text[-6:], 16)
        self._edit("Distance to the wall" if key == "wall" else "Color of the wall", lambda now, device, e: desk.set_wall(now, device, e, mm, color), drag)
        if key == "wall":
            self.table._outside(mm, "The wall", segments.WALLS, "away")

    @Slot()
    def behindDesk(self):
        """On the upright edge behind, and below the desk on its other sides."""
        self.table.along("under", ["back"])

    # At a ready-made place, or one that the user made

    @Property("QVariantList", notify=changed)
    def cards(self):
        """All places, see placing.cards()."""
        return placing.cards(self.table.data)

    @Slot("QVariantMap", result="QVariantList")
    def fields(self, place):
        """The questions of any place, also for a strip that is not there yet, see placing.fields()."""
        return placing.fields(self.table.data, place, self.table.unit)

    def _place(self, device, entry):
        place, typed = entry["place"], entry.get("length")
        found = placing.seen(self.table.data, place, self.table.unit, typed, len(device.leds), device.height)
        return {**found, "view": {**found["view"], "first": self.bridge.first[device.id]}, "fields": self.fields(place), "wayText": self._say(found["long"]),
                "trouble": placing.trouble(found["off"], self._say, segments.slack(typed or found["long"], len(device.leds))) + ("" if found["long"] - desk.fits(entry)["way"] < 1 else " A part of this place is outside the room. The strip lies along the wall there."),
                "note": placing.unsure(self.table.data, place)}

    def _lay(self, text, place):
        self._edit(text, lambda now, device, e: None, then=lambda data, entries: (room.release(data, self.which), room.lay(data, entries[0], place)))

    @Slot(str)
    def choosePlace(self, key):
        """Lay the chosen strip at the place of this card."""
        one = self._one()
        if not one:
            return
        if key == self.shown["card"]["key"] and (self.shown["way"] or key != "walls"):  # it is there already
            if self.shown["claims"]:
                self._edit("Place", lambda now, device, e: None, then=self._free)
            return
        if key == "screen":
            self.toScreen()
        elif key in places.DESK:
            self.table.along("under" if key == "faces" else key, ["back"] if key == "faces" else ())
        elif key.startswith(placing.OWN):
            name = key.removeprefix(placing.OWN)
            values = self.table.data["places"][name]
            self._edit(name, lambda now, device, e: desk.take_place(now, device, e, values), then=self._free)
        else:
            was = self._past(key).get("place", {})
            there = {thing["id"] for thing in (room.now(self.table.data) or {"things": []})["things"]}
            self._lay("Place", was if was and was.get("of", "") in there | {""} else placing.fresh(self.table.data, key))

    def _past(self, key):
        """What desk.remember() kept of the chosen strip at this place, or {}."""
        one = self._one()
        return one[1].get("past", {}).get(key, {}) if one else {}

    def _free(self, data, _):
        room.release(data, self.which)

    @Slot(str, str)
    def answerPlace(self, key, text):
        """One answer about the place where it is."""
        one = self._one()
        if not one or "place" not in one[1]:
            return
        found = placing.told(self.table.data, one[1]["place"], key, text, self.table.unit)
        if not found:
            self.table._read("", "")  # says so, and the field shows the old one again
            return
        self._lay("Place", found[0])
        if found[1] and not self.bridge.message:
            self.bridge.say(found[1])

    @Slot(str, result=bool)
    def keepPlace(self, name):
        """Save how the chosen strip lies under a name, for another one."""
        name, one, own = desk.tidy_name(name), self._one(), self.table.data.get("places", {})
        if not name or not one:
            self.bridge.say("Choose one strip first, then save how it lies." if name else "Enter a name for the place.")
            return False
        if name in own:
            self.bridge.say(f"There is already a place named {name}.")
            return False
        if len(own) >= desk.MOST["places"]:
            self.bridge.say(f"You can keep {desk.MOST['places']} places. Delete one first.")
            return False
        done = self.bridge._edit(f"New place {name}", lambda data: data.setdefault("places", {}).update({name: desk.way_of(one[1])}))
        if done:
            self.bridge.say(f"{name} is saved. For any strip it is among the pictures that Change opens.", trouble=False)
        return done

    @Slot(str, str, result=bool)
    def renamePlace(self, old, name):
        name, own = desk.tidy_name(name), self.table.data.get("places", {})
        if name in ("", old) or old not in own:
            return False
        if name in own:
            self.bridge.say(f"There is already a place named {name}.")
            return False
        return self.bridge._edit(f"Rename {old}", lambda data: data.update(places={name if key == old else key: way for key, way in data["places"].items()}))

    @Slot(str)
    def deletePlace(self, name):
        """The strips that lie there stay where they are."""
        if name in self.table.data.get("places", {}) and self.bridge._edit(f"Delete the place {name}", lambda data: data["places"].pop(name)):
            self.bridge.say(f"{name} is deleted. Undo brings it back.", trouble=False)

    @Slot(str, result="QVariantMap")
    def lying(self, id):
        """How a small picture shows any strip: its view, the frame that has to be in sight and the body round which it lies, in mm from the middle, y down, and whether it is "below" the desk.
        {} for one that is a plain bar."""
        thing = next((one for one in self.table.all if one["id"] == id), None)
        if not thing or thing["kind"] != "strip":
            return {}
        device, entry = self.table.known[id], next(e for e in self.table.now["devices"] if e["id"] == id)
        if thing["way"] in ("screen", "place"):
            found = self._screen(device, entry) if thing["way"] == "screen" else self._place(device, entry)
            return {"thing": found["view"], "frame": [found["wide"], found["high"]], "body": found["thing"], "x": 0, "y": 0, "across": 0, "down": 0, "angle": 0, "stands": thing["way"] == "screen"}
        found = {"thing": thing, "frame": [0, 0], "body": {}, "x": 0, "y": 0, "across": thing["across"], "down": thing["down"], "angle": thing["angle"], "stands": False}
        edge = desk.ends(self.table.now, device, entry)["edge"]
        if edge in ("under", "desk"):
            wide, deep = self.table.now["width"], self.table.now["depth"]
            return {**found, "frame": [wide, deep], "body": {"x": -wide / 2, "y": -deep / 2, "wide": wide, "high": deep}, "x": thing["x"], "y": thing["y"], "below": edge == "under"}
        return found if len(thing["runs"]) > 1 else {}

    # Behind a screen

    def _screen(self, device, entry):
        screen, text = entry["screen"], self.table._text
        found, (wide, high) = desk.around_screen(entry), screen["size"]
        name = next((one["name"] for one in room.screens(self.table.data) if one["on"] == screen.get("on")), "")
        corner = segments.CORNERS.index(screen["corner"])
        ways = "Up", "Right", "Down", "Left"  # from each corner clockwise, as seen from the front, and the other way
        off_, last = found["off"], found["end"]
        at_start = screen["sides"] == MANY
        trouble = "" if abs(off_) < segments.slack(desk.measured(entry), len(device.leds)) else (
            f"The strip is {self._say(off_)} shorter than the way. It ends that far before {'its start' if at_start else 'the last corner'}" if off_ > 0 else
            f"The strip is {self._say(off_)} longer than the way. The rest is at the end of it") + (
            f", {self._say(last[0])} {'left' if last[0] < 0 else 'right'} of the middle and {self._say(last[1])} {'below' if last[1] < 0 else 'above'} the desk.")
        # From the front, in mm from the middle of the picture, y down
        runs, z, long = [], screen["z"] + high / 2, found["way"]
        path, fits = segments.behind(screen)["points"], long / entry.get("length", long)
        path = segments.cut(path, 1 / fits)[0] if fits > 1 else path
        count, at = len(device.leds), 0.
        lies = sum(math.dist(a, b) for a, b in zip(path, path[1:]))
        for a, b in zip(path, path[1:]):
            step, share = math.dist(a, b), count * min(1, fits) / lies
            runs.append({"a": [a[0], z - a[2]], "b": [b[0], z - b[2]], "from": at * share, "to": (at + step) * share, "low": 0, "high": count})
            at += step
        spot = [{"x": x * (wide / 2 - screen["inset"]), "y": y * (high / 2 - screen["inset"]), "corner": name_.capitalize(), "start": name_ == screen["corner"]}
                for name_, (x, y) in zip(segments.CORNERS, ((-1, 1), (-1, -1), (1, -1), (1, 1)))]
        return {"wide": wide, "high": high, "corners": spot, "end": runs[-1]["b"], "view": {"runs": runs, "first": self.bridge.first[device.id], "seen": count, "tape": device.height},
                "corner": screen["corner"].capitalize(), "goes": [{"name": "clockwise", "label": ways[corner]}, {"name": "other", "label": ways[(corner + 1) % 4]}],
                "clockwise": screen["clockwise"], "sides": screen["sides"], "monitor": name or TYPED, "own": not name, "trouble": trouble,
                "monitors": [*(one["name"] for one in room.screens(self.table.data)), TYPED], "wayText": self._say(long), "thing": {"x": -wide / 2, "y": -high / 2, "wide": wide, "high": high, "name": "Screen"}, "caption": "Seen from the front",
                "texts": {"inches": self.table._plain(math.hypot(wide, high) / 25.4, 1), "wide": text(wide), "high": text(high), "z": text(screen["z"]), "inset": text(screen["inset"]), "wall": text(screen["wall"])},
                "wall": f"#{screen['wall_color']:06X}",
                "says": f"The strip behind the screen, seen from the front: it starts at the {screen['corner']} and goes {ways[corner if screen['clockwise'] else (corner + 1) % 4].lower()}"}

    @Slot()
    def toScreen(self):
        """Behind the monitor of the room, or one of 27 inches at the back of the desk. A strip that was behind one before lies there as it did."""
        was, monitors = self._past("screen"), room.screens(self.table.data)
        said = was.get("screen", {})
        one = next((one for one in monitors if one["on"] == said.get("on")), monitors[0] if monitors and ("on" in said or not said) else {})
        if said:
            one = {**{key: was[key] for key in ("x", "y", "angle")}, **{key: value for key, value in said.items() if key not in ("on", "at")}, **one}

        def change(now, device, e):
            wall = dict(zip(("wall", "wall_color"), e.get("wall", ())))
            desk.take_way(e, desk.behind_screen(now, device, **{key: value for key, value in {**one, **wall}.items() if key != "name"}))
        self._edit("Monitor", change, then=self._free)

    @Slot(str)
    def setMonitor(self, name):
        one = next((one for one in room.screens(self.table.data) if one["name"] == name), None)

        def change(now, device, e):
            for key in ("on", "at"):
                e["screen"].pop(key, None)
            if one:
                e["screen"].update(on=one["on"], size=one["size"], z=one["z"])
                e.update(x=one["x"], y=one["y"], angle=one["angle"])
        self._edit("Monitor", change)

    def _on_screen(self, **values):
        self._edit("Monitor", lambda now, device, e: e["screen"].update(values))

    @Slot(str)
    def setCorner(self, name):
        if self.shown["way"] == "place":
            self.answerPlace("start", name)
            return
        self._on_screen(corner=name.lower())

    @Slot(bool)
    def setClockwise(self, on):
        self._on_screen(clockwise=on)

    @Slot(int)
    def setSides(self, number):
        self._on_screen(sides=number)

    @Slot(str, str)
    def setScreen(self, key, text):
        """inches, wide, high, z, inset or wall, as typed."""
        value = self.table._read(text, "" if key == "inches" else self.table.unit)
        one = self._one()
        if value is None or not one or "screen" not in one[1]:
            return
        wide, high = one[1]["screen"]["size"]
        if key == "inches":
            value *= 25.4 / math.hypot(wide, high)
            self._on_screen(size=[desk.bounded(side * value, segments.SCREENS) for side in (wide, high)])
        elif key in ("wide", "high"):
            value = desk.bounded(value, segments.SCREENS)
            self._on_screen(size=[value, high] if key == "wide" else [wide, value])
        else:
            limits = {"z": desk.UPRIGHT["z"], "inset": (0, min(wide, high) / 2 - 5), "wall": segments.WALLS}[key]
            self._on_screen(**{key: desk.bounded(value, limits)})
            if key == "wall":
                self.table._outside(value, "The wall", limits, "away")

    @Slot(str, str)
    def setWallColor(self, color, drag):
        self._edit("Color of the wall", lambda now, device, e: e["screen"].update(wall_color=int(color[-6:], 16)), drag)

    @Slot()
    def fitLength(self):
        """The strip is as long as its way is now."""
        self._edit("Length", lambda now, device, e: e.update(length=desk.bounded(desk.fits(e)["way"], desk.LENGTHS)))

    # In several segments

    def _segments(self, device, entry):
        parts, text = desk.parted(self.table.now, device, entry), self.table._text
        self.row, found = min(self.row, len(parts) - 1), []
        self.spot = min(self.spot, len(parts[self.row]["points"]) - 1)
        for i, (part, (low, high)) in enumerate(zip(parts, segments.numbers(device, parts))):
            line = segments.line(part)
            gap = math.dist(segments.line(parts[i - 1])[-1], line[0]) if i else 0
            said, long = segments.said(part), segments.long(part)
            found.append({"number": i + 1, "on": ON[part["on"]], "aim": SHINES[part.get("aim", segments.AIMS[part["on"]])], "long": self._say(long), "lights": high - low,
                          "points": [{"x": x, "y": y, "chosen": i == self.row and k == self.spot} for k, (x, y, _) in enumerate(line)], "chosen": i == self.row,
                          "gap": self._say(gap) if gap >= 1 else "", "from": low, "to": high,
                          "said": said is not None, "texts": {"length": text(long), "lights": str(high - low if said is None else said), "density": self.table._plain(1000 * (high - low if said is None else said) / long, 1) if long else ""},
                          "says": f"Segment {i + 1}, {ON[part['on']].lower()}, {self._say(long)}, {high - low} lights"})
        points = segments.line(parts[self.row])
        heights = [z for _, _, z in points]
        x, y, z = points[self.spot]
        off_ = segments.bounds(device, parts)[-1] - len(device.leds)
        trouble = "" if abs(off_) < .5 else (f"The segments are said to have {round(off_)} lights more than its controller has, so the last of them have none." if off_ > 0 else
                                             f"The segments are said to have {round(-off_)} lights less than its controller has. These lie at the end of the last segment.")
        fits = desk.fits(entry)  # one that was pulled from a ready-made place still has the length that was typed
        apart = abs(fits["off"]) >= 1 and all(segments.said(part) is None for part in parts)  # else the lights that were said decide where they are
        if not trouble and apart:
            trouble = f"The strip is {self._say(fits['off'])} " + ("shorter than its segments, so the last lights are that far before their end." if fits["off"] > 0 else "longer than its segments, so the rest is at the end of the last one.")
        return {"list": found, "row": self.row, "point": self.spot, "trouble": trouble, "wayText": self._say(fits["way"]) if apart else "", "one": found[self.row], "able": len(device.leds) > 1 and not device.together,
                "texts": {"height": text(heights[0]) if len(set(heights)) == 1 else "", "x": text(x), "y": text(y), "z": text(z)}}

    def _parts(self, text, change, drag=None):
        """One step. `change(parts, now, device)` gets the segments with their points as seen from the middle of the desk."""
        def edit(now, device, e):
            parts = desk.parted(now, device, e)
            change(parts, now, device)
            desk.part(e, parts)
        self._edit(text, edit, drag)

    @Slot()
    def toSegments(self):
        """Its straight parts become segments, which lie where they lay."""
        self._parts("Segments", lambda parts, now, device: None)

    @Slot()
    def onePiece(self):
        """All of it in one piece again, along the desk."""
        one = self._one()
        self.table.along("under" if one and one[1].get("segments", [{"on": ""}])[0]["on"] == "under" else "desk")

    @Slot(int, int)
    def choose(self, row, spot=-1):
        if not self.table.held and (row, spot) != (self.row, self.spot):  # Tab goes on while the mouse holds another one
            self.row, self.spot = row, spot
            self._refresh()

    @Slot()
    def add(self):
        """300 mm more, 100 mm behind the end of the last one and in the same direction, on the same surface."""
        def change(parts, now, device):
            (a, b), (c, d) = (point[:2] for point in parts[-1]["points"][-2:])
            long = math.dist((a, b), (c, d)) or 1
            u, v = ((c - a) / long, (d - b) / long) if (a, b) != (c, d) else (1, 0)
            parts.append({"points": [[c + u * at, d + v * at] for at in (100, 400)], "on": parts[-1]["on"]})
        self.row, self.spot = len(self.shown.get("list", ())), -1
        self._parts("New segment", change)

    @Slot()
    def split(self):
        """At the chosen point, or in the middle. The lights that its user said are shared by length."""
        row, spot = self.row, self.spot

        def change(parts, now, device):
            part = parts[row]
            points = [tuple(point) for point in part["points"]]
            if 0 < spot < len(points) - 1:
                halves = points[:spot + 1], points[spot:]
            elif len({len(point) for point in points}) == 1:
                halves = segments.cut(points, .5)
            else:
                halves = segments.cut(segments.line(part), .5)
            made = [{**part, "points": [list(point) for point in half]} for half in halves]
            if "lights" in part:
                first = round(part["lights"] * segments.long(made[0]) / (segments.long(part) or 1))
                made[0]["lights"], made[1]["lights"] = first, part["lights"] - first
            parts[row:row + 1] = made
        self.spot = -1
        self._parts("Split", change)

    @Slot()
    def remove(self):
        row = self.row
        if len(self.shown.get("list", ())) > 1:
            self.row, self.spot = max(0, row - 1), -1
            self._parts("Remove a segment", lambda parts, now, device: parts.pop(row))

    @Slot(int, result=int)
    def move(self, by):
        """Earlier or later on the data line. Returns where the chosen one is now."""
        row, to = self.row, min(max(self.row + by, 0), len(self.shown["list"]) - 1)
        if row != to:
            self.row = to
            self._parts("Order", lambda parts, now, device: parts.insert(to, parts.pop(row)))
        return to

    @Slot()
    def reverse(self):
        """The data comes in at its other end."""
        row = self.row
        self.spot = -1
        self._parts("Direction", lambda parts, now, device: parts[row]["points"].reverse())

    @Slot(str)
    def setOn(self, name):
        row, on = self.row, key_of(ON, name)
        self.spot = -1

        def change(parts, now, device):
            parts[row] = segments.lay(now["width"], now["depth"], device.height, parts[row], on)
        self._parts("Surface", change)

    @Slot(str)
    def setAim(self, name):
        row, aim = self.row, key_of(SHINES, name)
        self._parts("Direction of the light", lambda parts, now, device: parts[row].update(aim=aim))

    @Slot(str, str)
    def setNumber(self, key, text):
        """length, lights, density or height of the chosen segment, or x, y or z of its chosen point. Lights and density may be empty again."""
        row, spot, value = self.row, self.spot, None
        if text.strip() or key not in ("lights", "density"):
            value = self.table._read(text, "" if key in ("lights", "density") else self.table.unit)
            if value is None:
                return

        def change(parts, now, device):
            part = parts[row]
            points = part["points"]
            if key in ("lights", "density"):
                part.pop("lights", None), part.pop("density", None)
                if value is not None:
                    part[key] = min(max(0, round(value)), segments.MOST["lights"]) if key == "lights" else min(max(.1, value), segments.MOST["density"])
            elif key == "length":
                self._stretch(part, desk.bounded(value, (1, desk.LENGTHS[1])))
            elif key == "height":
                points[:] = [[*point[:2], desk.bounded(value, desk.UPRIGHT["z"])] for point in points]
            elif key == "z":
                points[spot] = [*points[spot][:2], desk.bounded(value, desk.UPRIGHT["z"])]
            else:
                points[spot]["xy".index(key)] = value
        self._parts({"lights": "Lights", "density": "Lights", "length": "Length"}.get(key, "Place"), change)

    @staticmethod
    def _stretch(part, long):
        """Make a segment as long as this at its end: longer in its last direction, or cut off."""
        now = segments.long(part)
        if long < now:
            points = part["points"] if len({len(point) for point in part["points"]}) == 1 else segments.line(part)
            part["points"] = [list(point) for point in segments.cut(points, long / now)[0]]
            return
        *_, a, b = part["points"]
        step = math.dist(a[:len(b)], b[:len(a)])
        way = [(q - p) / step for p, q in zip(a, b)] if step else [1, 0]
        part["points"][-1] = [q + w * (long - now) for q, w in zip(b, way)] + list(b[len(way):])

    @Slot()
    def addPoint(self):
        """A corner in the middle of the longest stretch, or behind the chosen point."""
        row, points = self.row, self.shown["one"]["points"]
        gaps = [math.dist((a["x"], a["y"]), (b["x"], b["y"])) for a, b in zip(points, points[1:])]
        at = self.spot if 0 <= self.spot < len(gaps) else gaps.index(max(gaps))
        if len(points) >= segments.MOST["points"]:
            self.bridge.say(f"A segment can have {segments.MOST['points']} points.")
            return
        self.spot = at + 1
        self._parts("New corner", lambda parts, now, device: parts[row]["points"].insert(at + 1, [(p + q) / 2 for p, q in zip(*parts[row]["points"][at:at + 2])]))

    @Slot()
    def removePoint(self):
        row, spot = self.row, self.spot
        if not self.table.held and spot >= 0 and len(self.shown["one"]["points"]) > 2:
            self.spot = -1
            self._parts("Corner", lambda parts, now, device: parts[row]["points"].pop(spot))

    @Slot()
    def show(self):
        """Blink its lights, to see which ones they are."""
        one = self.shown["one"]
        if one["to"] > one["from"]:
            self.table.identify(self.which, f"{one['from']}-{one['to'] - 1}", f"Segment {one['number']}")

    # In the picture

    @Slot(int, int)
    def grab(self, row, spot):
        """Hold a point of a segment, or all of it with -1."""
        self.choose(row, spot)
        self.table.grip, self.table.held = self.table.grip + 1, True
        self.table.start = {self.which: copy.deepcopy(self._one()[1])}

    @Slot(float, float, float)
    def drag(self, x, y, distance):
        """A point to this place, or a segment by so many mm. `distance` is how near it must come to a line to be pulled there."""
        self.table.wish = self._drag, x, y, distance

    def _drag(self, x, y, distance):
        was, row, spot, lines = self.table.start[self.which], self.row, self.spot, []

        def edit(now, device, e):
            e.clear()
            e.update(copy.deepcopy(was))
            parts = desk.parted(now, device, e)
            points = parts[row]["points"]
            if spot >= 0:
                self._put(parts, row, spot, self._pulled(now, device, parts, row, spot, x, y, distance if self.table.snap else 0, lines))
            else:
                a, b = points[0][:2]
                c, d = self._pulled(now, device, parts, row, 0, a + x, b + y, distance if self.table.snap else 0, lines)
                for point in points:
                    point[0], point[1] = point[0] + c - a, point[1] + d - b
            desk.part(e, parts)
        self._edit("Corner" if spot >= 0 else "Place", edit, f"desk{self.table.grip}")
        self.table.lines = [list(line) for line in lines]
        self.table.guided.emit()

    @staticmethod
    def _put(parts, row, spot, place):
        """A corner to this place, and with it the end of the segment that it is joined to: all of a segment moves away from there, but no corner does."""
        point = parts[row]["points"][spot]
        beside = [(row + 1, 0)] if spot == len(parts[row]["points"]) - 1 else [(row - 1, -1)] if spot == 0 else []
        for other, end in beside:
            if 0 <= other < len(parts) and parts[other]["on"] not in segments.SIDES and math.dist(parts[other]["points"][end][:2], point[:2]) < 1:
                parts[other]["points"][end][:2] = place
        point[:2] = place

    @staticmethod
    def _pulled(now, device, parts, row, spot, x, y, distance, lines):
        """A point beside an edge, below it, or in line with another point. On an upright edge it stays on that."""
        half, sides, place = device.height / 2, (now["width"] / 2, now["depth"] / 2), [x, y]
        fixed = segments.upright(now["width"], now["depth"], device.height, parts[row]["on"]) if parts[row]["on"] in segments.SIDES else (None, 0)
        for axis in (0, 1):
            if axis == fixed[0]:
                place[axis] = fixed[1]
                continue
            near = [sign * (sides[axis] + off) for sign in (-1, 1) for off in (half, -half, -desk.UNDER - half)]
            near += [point[axis] for i, part in enumerate(parts) for k, point in enumerate(part["points"]) if i != row or spot != k and abs(k - spot) <= 1]
            best = min(near, key=lambda at: abs(at - place[axis]))
            if abs(best - place[axis]) <= distance and distance:
                place[axis] = best
                lines.append((axis, best))
        return place

    @Slot(int, int, float, float)
    def nudge(self, row, spot, dx, dy):
        """The same by keyboard, by so many mm."""
        if self.table.held:
            return
        self.choose(row, spot)

        def change(parts, now, device):
            points = parts[row]["points"]
            if spot >= 0:
                self._put(parts, row, spot, self._pulled(now, device, parts, row, spot, points[spot][0] + dx, points[spot][1] + dy, 0, []))
                return
            for k, point in enumerate(points):
                point[:2] = self._pulled(now, device, parts, row, k, point[0] + dx, point[1] + dy, 0, [])
        self._parts("Corner" if spot >= 0 else "Place", change, self.table._again(f"segment {row} {spot}"))
