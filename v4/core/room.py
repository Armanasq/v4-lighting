"""The room around the desk: its walls, what stands in it, and where every light is in three dimensions.

This is "rooms" in looks.json, and it is about the room only. The desk is arranged in desk.py, and a desk in the
room says which arrangement it is:

{"current": "My room", "rooms": {"My room": {
    "width": 4000, "depth": 3500, "height": 2500,
    "surfaces": {"floor": {"color": 0x8A6B4C, "reflectance": .25}, ...},   one for each of SURFACES
    "things": [{"id": "desk", "kind": "desk", "name": "Desk", "desk": "My desk", "x": 0, "y": -1300, "z": 0, "angle": 0,
                "size": [1200, 900, 740], "details": {"top": 25, "legs": 50}, "color": 0xB08D62}, ...],
    "lumens": {"1532:0287": 40}}}}                                         what the user set, else it is assumed

Without a room ("current" is "" and "rooms" empty) everything is flat, as it was before there were rooms.

Millimetres from the middle of the floor: x right, y toward the user, z up. Angles are degrees, clockwise as seen from
above. At angle 0 the front of a thing looks toward the user (+y). A thing's place is the middle of its bottom. "size" is
width, depth, height; the width and depth of a desk follow its arrangement. "details" are the other measures of its kind,
like the thickness of the top. furniture.py has all kinds with their standard sizes, which hold for what is not given.

"on" is the id of the thing it stands on. Then x, y, z and angle count from the middle of that thing's top, turned with
it, so whatever stands on a desk moves with the desk. world() gives places in the room, and put() takes them.
"device" makes a thing the place of a light: a bulb, a panel, a strip along the wall. A light that no thing claims is
where the desk arrangement has it. "aim" is where it shines, one of AIMS. A "wall strip" runs along "path", points
[x, y, z] counted from its place.
"""
import math
from dataclasses import dataclass

from . import desk, places, scene, segments
from .desk import AIMS, bounded, number, tidy_name
from .furniture import HANGS, KINDS, ROOM, TALL

SURFACES = "floor", "ceiling", "back", "front", "left", "right"  # back is the wall at the smallest y
# Usual shares of light that come back, as lighting design assumes them (EN 12464-1: ceiling .7 to .9, walls .5 to .8, floor .2 to .4).
PAINT = {"floor": (0x8A6B4C, .25), "ceiling": (0xFFFFFF, .8), **{wall: (0xF2EFEA, .65) for wall in SURFACES[2:]}}
MOST = {"rooms": 20, "things": 200, "path": 50}
WAYS = {"up": (0, 0, 1), "down": (0, 0, -1), "front": (0, 1, 0), "back": (0, -1, 0), "all": (0, 0, 0), "left": (-1, 0, 0), "right": (1, 0, 0)}  # for each of AIMS and segments.SHINES
WALLS = {"back": 0, "right": 90, "front": 180, "left": 270}  # the angle at which a thing on this wall looks into the room


LINE = [[-1000, 0, 0], [1000, 0, 0]]  # a new strip


# Saved data

def starter(desks):
    """A room to begin with: the desk in use stands at the middle of the back wall."""
    wide, deep = desk.size(desks)
    room = {key: usual for key, (_, _, usual) in ROOM.items()}
    room["width"], room["depth"] = max(room["width"], wide + 1000), max(room["depth"], deep + 1500)
    board = {"id": "desk", "kind": "desk", "desk": desks["current"], "x": 0, "y": deep / 2 - room["depth"] / 2 + 50}
    return _room({**room, "things": [board]}, "", desks, [])


def new(room, desks, kind, **more):
    """A thing of this kind with the usual values, for room["things"]. put() then finds it a place."""
    taken, base, count = {t["id"] for t in room["things"]}, kind.replace(" ", "-"), 1
    while (id := base if count == 1 else f"{base}-{count}") in taken:
        count += 1
    return _thing({"id": id, "kind": kind, "z": KINDS[kind].z, **more}, room, desks)[0]


def _thing(raw, room, desks):
    """One thing with all its values and whether they were fine, or None if it can't be used."""
    if not isinstance(raw, dict) or not isinstance(raw.get("kind"), str) or raw["kind"] not in KINDS \
            or not isinstance(raw.get("id"), str) or not 0 < len(raw["id"]) <= 100:
        return None
    kind, fine = KINDS[raw["kind"]], True
    far = max(room["width"], room["depth"], room["height"])
    thing = {"id": raw["id"], "kind": raw["kind"], "name": tidy_name(raw.get("name")) or kind.label}
    for key in ("x", "y", "z", "angle"):
        value = raw.get(key, 0)
        fine = fine and number(value)
        value = value if number(value) else 0
        thing[key] = round(value % 360, 2) % 360 if key == "angle" else bounded(value, (-far, far))
    size, color = raw.get("size", kind.size), raw.get("color", kind.color)
    good = isinstance(size, (list, tuple)) and len(size) == 3 and all(number(v) and v > 0 for v in size)
    thing["size"] = [bounded(v, (1, 20000)) for v in (size if good else kind.size)]
    given = raw.get("details", {})
    whole = isinstance(given, dict)
    thing["details"] = {}
    for key, detail in kind.details.items():
        value = given.get(key, detail.usual) if whole else detail.usual
        fine = fine and number(value)
        thing["details"][key] = bounded(value if number(value) else detail.usual, (detail.least, detail.most))
    fine = fine and whole
    right = type(color) is int and 0 <= color <= 0xFFFFFF
    thing["color"] = color if right else kind.color
    fine = fine and good and right
    for key, ok in (("on", lambda v: isinstance(v, str)), ("device", lambda v: isinstance(v, str) and 0 < len(v) <= 100),
                    ("aim", lambda v: isinstance(v, str) and v in AIMS), ("spread", lambda v: number(v) and 1 <= v <= 360)):
        if raw.get(key) is not None:
            if ok(raw[key]):
                thing[key] = raw[key]
            else:
                fine = False
    if raw["kind"] == "desk":
        name = raw.get("desk", desks["current"])
        fine = fine and isinstance(name, str)
        thing["desk"] = name if isinstance(name, str) and name in desks["arrangements"] else desks["current"]  # its own was renamed or deleted
        board = desks["arrangements"][thing["desk"]]
        thing["size"][:2] = board["width"], board["depth"]
    if raw["kind"] == "wall strip":
        path = raw.get("path", LINE)
        good = isinstance(path, list) and 2 <= len(path) <= MOST["path"] and all(
            isinstance(p, (list, tuple)) and len(p) == 3 and all(map(number, p)) for p in path)
        thing["path"] = [[bounded(v, (-far, far)) for v in p] for p in (path if good else LINE)]
        thing["size"] = [bounded(max(thing["details"]["band"], max(c) - min(c)), (1, 20000)) for c in zip(*thing["path"])]
        fine = fine and good
    return thing, fine


def _room(raw, where, desks, problems):
    if not isinstance(raw, dict):
        problems.append(where)
        raw = {}
    room = {}
    for key, (least, most, usual) in ROOM.items():
        value = raw.get(key, usual)
        if not number(value):
            problems.append(f"{where}.{key}")
        room[key] = bounded(value if number(value) else usual, (least, most))
    given, room["surfaces"] = raw.get("surfaces", {}), {}
    if not isinstance(given, dict):
        problems.append(where + ".surfaces")
        given = {}
    for name, (color, share) in PAINT.items():
        one = given.get(name, {})
        tint, back = (one.get("color", color), one.get("reflectance", share)) if isinstance(one, dict) else (None, None)
        if not (type(tint) is int and 0 <= tint <= 0xFFFFFF and number(back) and 0 <= back <= 1):
            problems.append(f"{where}.surfaces.{name}")
            tint, back = color, share
        room["surfaces"][name] = {"color": tint, "reflectance": round(min(back, .95), 3)}
    things, found, claimed = raw.get("things", []), {}, set()
    if not isinstance(things, list):
        problems.append(where + ".things")
        things = []
    for i, item in enumerate(things):
        thing, fine = _thing(item, room, desks) or (None, False)
        if thing and (thing["id"] in found or len(found) >= MOST["things"]):
            thing, fine = None, False
        if thing and thing.get("device") in claimed:  # a light is in one place
            del thing["device"]
            fine = False
        if not fine:
            problems.append(f"{where}.things.{i}")
        if thing:
            found[thing["id"]] = thing
            claimed |= {thing["device"]} if "device" in thing else set()
    for thing in found.values():  # what stands on something that is gone, or in a circle on itself, stands in the room
        seen, at = {thing["id"]}, thing
        while "on" in at:
            if at["on"] not in found or at["on"] in seen:
                problems.append(f"{where}.things.{at['id']}.on")
                del at["on"]
                break
            at = found[at["on"]]
            seen.add(at["id"])
    for thing in found.values():  # the size of a desk changes on another page, and what stands on something doesn't know of its size
        if "on" in thing:
            thing.update({axis: bounded(thing[axis], (-side / 2, side / 2)) for axis, side in zip("xy", found[thing["on"]]["size"])})
        elif thing["kind"] == "desk":
            x, y, *_ = settle(room, thing, thing["x"], thing["y"], thing["z"], thing["angle"])
            thing.update(x=round(x, 2), y=round(y, 2))
    room["things"] = list(found.values())
    lumens = raw.get("lumens", {})
    good = isinstance(lumens, dict)
    room["lumens"] = {id: bounded(v, (0, 20000)) for id, v in lumens.items() if isinstance(id, str) and number(v)} if good else {}
    if not good or len(room["lumens"]) < len(lumens):
        problems.append(where + ".lumens")
    return room


def clean(raw, desks):
    """Complete, valid rooms and the names of values that were replaced or dropped. `desks` is clean desk data. Never raises."""
    empty = {"current": "", "rooms": {}}
    if raw is None:
        return empty, []
    if not isinstance(raw, dict) or not isinstance(raw.get("rooms", {}), dict):
        return empty, ["rooms"]
    found, problems = {}, []
    for key, value in raw.get("rooms", {}).items():
        name = tidy_name(key)
        if not name or name in found or len(found) >= MOST["rooms"]:
            problems.append("rooms." + (name or "?"))
        else:
            found[name] = _room(value, "rooms." + name, desks, problems)
    current = tidy_name(raw.get("current", ""))
    if current not in found and (current or raw.get("current", "") != ""):
        problems.append("rooms.current")
        current = next(iter(found), "")
    return {"current": current, "rooms": found}, problems


def now(data):
    """The room in use, or None. `data` is all of looks.json."""
    rooms = data.get("rooms") or {"current": ""}
    return rooms["rooms"][rooms["current"]] if rooms["current"] else None


# Places

def turned(x, y, angle):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return x * c - y * s, x * s + y * c


def world(room):
    """{id: (x, y, z, angle)} of every thing in the room, whatever it stands on."""
    things, found = {t["id"]: t for t in room["things"]}, {}

    def find(thing):
        if thing["id"] not in found:
            x, y, z, angle = thing["x"], thing["y"], thing["z"], thing["angle"]
            if "on" in thing:
                below = things[thing["on"]]
                a, b, c, d = find(below)
                x, y = turned(x, y, d)
                x, y, z, angle = a + x, b + y, c + below["size"][2] + z, (d + angle) % 360
            found[thing["id"]] = x, y, z, angle
        return found[thing["id"]]
    for thing in things.values():
        find(thing)
    return found


def carried(room, id):
    """The ids of a thing and of everything that stands on it, directly or not."""
    found = {id}
    while more := {t["id"] for t in room["things"] if t.get("on") in found} - found:
        found |= more
    return found


def put(room, id, x, y, z, angle, on=None):
    """Place a thing where it is meant in the room, kept between the walls. `on` is what it stands on, as below() says."""
    thing = next(t for t in room["things"] if t["id"] == id)
    x, y, z, angle = settle(room, thing, x, y, z, angle)
    thing.pop("on", None)
    if on and on not in carried(room, id):
        a, b, _, d = world(room)[on]
        x, y = turned(x - a, y - b, -d)
        z, angle, thing["on"] = 0, angle - d, on
    thing.update(x=round(x, 2), y=round(y, 2), z=round(z, 2), angle=round(angle % 360, 2) % 360)


def remove(room, id):
    """Take a thing away. What stood on it goes down to the floor."""
    at, left = world(room), [t["id"] for t in room["things"] if t.get("on") == id]
    room["things"] = [t for t in room["things"] if t["id"] != id]
    for other in left:
        x, y, _, angle = at[other]
        next(t for t in room["things"] if t["id"] == other).pop("on")
        put(room, other, x, y, 0, angle)


def release(data, device):
    """This light is no thing of the room in use any more, as its place in the desk arrangement counts from now on. A strip that was only there for it goes."""
    room = now(data)
    for thing in [t for t in room["things"] if t.get("device") == device] if room else ():
        if "path" in thing:
            remove(room, thing["id"])
        else:
            del thing["device"]


def settle(room, thing, x, y, z, angle):
    """The nearest place inside the room. What hangs on a wall goes to the nearest wall and looks into the room."""
    half, wall = (room["width"] / 2, room["depth"] / 2), None
    if KINDS[thing["kind"]].wall:
        gaps = {"left": x + half[0], "right": half[0] - x, "back": y + half[1], "front": half[1] - y}
        wall = min(gaps, key=gaps.get)
        angle = WALLS[wall]
        x = math.copysign(half[0], gaps["left"] - gaps["right"]) if wall in ("left", "right") else x
        y = math.copysign(half[1], gaps["back"] - gaps["front"]) if wall in ("back", "front") else y
    c, s = abs(math.cos(math.radians(angle))), abs(math.sin(math.radians(angle)))
    wide, deep, high = thing["size"]
    x, y = (min(max(at, own - end), end - own) if own < end else 0.
            for at, own, end in ((x, (wide * c + deep * s) / 2, half[0]), (y, (wide * s + deep * c) / 2, half[1])))
    return x, y, min(max(z, 0), max(0, room["height"] - high)), angle % 360


def below(room, id, x, y):
    """What a thing that is let go at (x, y) would stand on, the highest that can bear it: (id, height), or (None, 0) for the floor."""
    own, best, at = carried(room, id), (None, 0.), world(room)
    for thing in room["things"]:
        if thing["id"] not in own and KINDS[thing["kind"]].bears:
            a, b, z, angle = at[thing["id"]]
            across, along = turned(x - a, y - b, -angle)
            if abs(across) <= thing["size"][0] / 2 and abs(along) <= thing["size"][1] / 2 and z + thing["size"][2] > best[1]:
                best = thing["id"], z + thing["size"][2]
    return best


# Shapes, for the picture and for the shadows

@dataclass(frozen=True)
class Solid:
    """One part of a thing in the room, in mm, turned by `angle` around the upright line through its middle."""
    thing: str
    part: int      # its number among the parts of the thing
    shape: str     # box or cylinder
    middle: tuple  # x, y, z
    size: tuple    # width, depth, height
    angle: float
    color: int


def shaded(color, shade):
    return sum(min(255, round((color >> at & 255) * shade)) << at for at in (16, 8, 0))


def solids(room):
    """Every part of every thing. Strips have none, they are too thin."""
    found, at = [], world(room)
    for thing in room["things"]:
        x, y, z, angle = at[thing["id"]]
        for i, part in enumerate(KINDS[thing["kind"]].shape(thing["size"], thing["details"])):
            low, high = part.low, part.high
            a, b = turned((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, angle)
            found.append(Solid(thing["id"], i, part.shape, (x + a, y + b, z + (low[2] + high[2]) / 2),
                               tuple(h - l for l, h in zip(low, high)), angle, shaded(thing["color"], part.shade)))
    return found


# Lights

# Nobody publishes how much light most devices give. These are assumptions about what they give with everything white at
# full brightness, in lumens; for a strip per metre. The user corrects them with "lumens" in the room.
LUMENS = {"keyboard": 40, "keypad": 10, "mousepad": 25, "mouse": 4, "headset": 6, "laptop": 30, "strip": 300, "other": 60}
LAMPS = {"bulb": 800, "floor lamp": 800, "light panel": 100, "light bar": 300}  # a thing of the room that is a light
PIECE = 200  # mm of a long light that are one piece
LONG = "strip", "mousepad"  # whose lights are parts of one line, one after the other
INSIDE = 5   # mm from the walls to the nearest light, and from the back of a screen
SCREENS = "monitor", "tv"  # that a strip can be behind


@dataclass(frozen=True)
class Spot:
    """Where a device is: the points (x, y, z) of each of its lights in the room, in the order of Device.leds."""
    device: scene.Device
    points: tuple
    aim: tuple      # the direction it shines, (0, 0, 0) for all around
    spread: float   # degrees between the directions of half brightness, as data sheets give it. 120 is a matt surface, 360 all around
    lumens: float   # of the whole device, all white
    assumed: bool   # whether the lumens are ours and not the user's
    owner: str      # the thing that it is or lies on
    flat: bool      # it lies on the desk in use, like everything did before there were rooms
    aims: tuple = ()  # the direction of each light, where they differ: a strip in several segments


def _in_thing(thing, at, device):
    """The points of a device that is a thing of the room, and where it shines."""
    (x, y, z, angle), (wide, deep, high) = at, thing["size"]
    aim = thing.get("aim") or KINDS[thing["kind"]].aim or "all"

    def place(px, py):
        u, v = px / max(1, device.width) - .5, py / max(1, device.height) - .5
        if "path" in thing:
            a, b, c = segments.along(thing["path"], u + .5)
        elif aim == "all":
            a, b, c = 0, 0, high - (thing["details"]["shade"] if thing["kind"] == "floor lamp" else high) / 2
        elif aim in ("up", "down"):
            a, b, c = u * wide, v * deep, high * (aim == "up")
        else:
            a, b, c = u * wide, math.copysign(deep / 2, WAYS[aim][1]), (.5 - v) * high
        return (*(p + q for p, q in zip((x, y), turned(a, b, angle))), z + c)
    return tuple(tuple(place(*p) for p in led.points) for led in device.leds), aim


def _on_desk(board, device, entry, place):
    """Height of a light above the desk's top, where it shines, and its usual lumens."""
    kind = device.kind if device.kind in TALL else "other"
    tall, usual, aim = entry.get("tall", TALL[kind]), LUMENS[kind], "all"
    if device.id == scene.TITAN_REAR.id:  # it shines out of the laptop, not from under the desk
        tall, usual, aim = entry.get("tall", TALL["laptop"]), LUMENS["laptop"], "back"
    elif kind == "strip":
        usual, aim = (desk.measured(entry) or device.width) / 1000 * LUMENS["strip"], "up"
        points = [p for _, where in scene.on_desk(device, place) for p in where]
        beside = sum(abs(x) > board["size"][0] / 2 - 15 or abs(y) > board["size"][1] / 2 - 15 for x, y in points)
        under = entry.get("run", {}).get("edge") == "under"  # laid there before that was saved, it counts as lying on the desk
        if (under or beside > len(points) / 2) and "z" not in entry:
            return -board["details"]["top"] - HANGS, entry.get("aim", "down"), usual
        if entry.get("z", 0) < 0:  # below the top
            tall, aim = 0, "down"
    return entry.get("z", 0) + tall, entry.get("aim", aim), usual


def spots(data, devices):
    """{device id: Spot} for every device that has a place in the room now in use. `data` is all of looks.json.

    A thing that names the device comes first, then the desk with the arrangement in use, then the other desks."""
    room, found = now(data), {}
    if not room:
        return found
    at, known, desks = world(room), {device.id: device for device in devices}, data["desk"]

    def add(device, points, aim, angle, spread, usual, owner, flat, aims=()):
        own, (a, b, c) = room["lumens"].get(device.id), WAYS[aim]
        found[device.id] = Spot(device, points, (*turned(a, b, angle), c), spread or (360. if aim == "all" else 120.),
                                usual if own is None else own, own is None, owner, flat, tuple((*turned(*WAYS[one][:2], angle), WAYS[one][2]) for one in aims))
    for thing in room["things"]:
        device = known.get(thing.get("device"))
        if device:
            points, aim = _in_thing(thing, at[thing["id"]], device)
            usual = sum(map(math.dist, thing["path"], thing["path"][1:])) / 1000 * LUMENS["strip"] if "path" in thing else (
                LAMPS.get(thing["kind"], LUMENS["other"]))
            add(device, points, aim, at[thing["id"]][3], thing.get("spread"), usual, thing["id"], False)
    first = None
    for board in sorted((t for t in room["things"] if t["kind"] == "desk"), key=lambda t: t["desk"] != desks["current"]):
        name, (x, y, z, angle) = board["desk"], at[board["id"]]
        first = first or board["id"]
        entries = {e["id"]: e for e in desks["arrangements"][name]["devices"]}
        for id, (device, place) in desk.places({**desks, "current": name}, devices, everything=True).items():
            if id in found or id not in entries and name != desks["current"]:  # a new device goes on the desk in use
                continue
            entry = entries.get(id, {})
            height, aim, usual = _on_desk(board, device, entry, place)
            up = desk.raised(known[id], entry, board["details"]["top"])
            if up:
                points = tuple(tuple((x + a, y + b, z + board["size"][2] + c) for (_, _, c), (a, b) in zip(heights, (turned(*p, angle) for p in where)))
                               for (_, heights), (_, where) in zip(up, scene.on_desk(device, place)))
                flat = board["id"] == first and desk.lies_flat(entry)
                add(device, points, up[0][0], angle + place.angle, entry.get("spread"), usual, board["id"], flat, [aim for aim, _ in up])
                continue
            points = tuple(tuple((x + a, y + b, z + board["size"][2] + height) for a, b in (turned(*p, angle) for p in where))
                           for _, where in scene.on_desk(device, place))
            add(device, points, aim, angle + place.angle, entry.get("spread"), usual, board["id"],
                board["id"] == first and height > 0 and "z" not in entry)
    return found


def walled(data):
    """Give the arrangement of each desk in the room now in use the walls of that room, if it shows walls or has a strip along them. They are in
    mm from the middle of the desk, as desk.walls_of() has them. If the desk doesn't stand square to them, "turn" says by how many degrees they
    are turned around its middle."""
    room, arrangements = now(data), data["desk"]["arrangements"]
    if not room:
        return
    at, done = world(room), set()
    for thing in room["things"]:
        if thing["kind"] != "desk" or thing["desk"] in done:
            continue
        done.add(thing["desk"])
        arrangement, (x, y, _, angle) = arrangements[thing["desk"]], at[thing["id"]]
        if "room" in arrangement or any(e.get("run", {}).get("edge") == "room" or "in" in e for e in arrangement["devices"]):
            _walls(arrangement, room, x, y, angle)


def _walls(arrangement, room, x, y, angle):
    square = round(angle / 90) * 90
    corners = [turned(a * room["width"] / 2 - x, b * room["depth"] / 2 - y, -square) for a, b in ((-1, -1), (1, 1))]
    arrangement["room"] = [round(end(axis), 2) for end in (min, max) for axis in zip(*corners)]
    if angle != square:
        arrangement["turn"] = round(square - angle, 2)


def screens(data):
    """[{"on", "name", "size", "x", "y", "z", "angle"}] of the monitors and TVs in the room now in use, measured from the desk in use as desk.behind_screen()
    takes them: a strip goes on their back. The size is that of the screen with its frame."""
    return [{"on": thing["id"], "name": thing["name"], **_back(now(data), thing, desk_at(data))} for thing in (now(data) or {"things": []})["things"]
            if thing["kind"] in SCREENS] if desk_at(data) else []


def _back(room, thing, at):
    """The back of a screen, as seen from the top of a desk that is `at` (x, y, z, angle)."""
    (x, y, z, angle), (wide, deep, high) = world(room)[thing["id"]], thing["size"]
    tall, thick = min(high, thing["details"].get("screen", high)), thing["details"].get("thick", deep)
    a, b = turned(0, -thick / 2 - INSIDE, angle)
    x, y = turned(x + a - at[0], y + b - at[1], -at[3])
    return {"size": [wide, round(tall, 2)], "x": round(x, 2), "y": round(y, 2), "z": round(z + high - tall - at[2], 2), "angle": round(angle - at[3], 2) % 360}


def follow(data):
    """Bring each strip that belongs to a screen of the room now in use behind it, wherever it is now. One that somebody has moved on
    its own since then ("at" says where it was put) does not belong to it any more. A strip at a ready-made place goes where that is now, and one
    that somebody laid in the room stays there when the desk moves."""
    at, found = desk_at(data), {one["on"]: one for one in screens(data)}
    for entry in data["desk"]["arrangements"][data["desk"]["current"]]["devices"]:
        if "place" in entry:
            if any(abs(a - entry[key]) > .06 for a, key in zip(entry["at"], ("x", "y", "angle"))):  # moved by hand
                del entry["place"], entry["at"]
            elif at or places.KINDS[entry["place"]["kind"]].frame == "desk":
                lay(data, entry, entry["place"])
        if at and "in" in entry and entry["in"] != list(at):
            (x, y, z, angle), entry["in"] = entry["in"], list(at)
            a, b = turned(entry["x"], entry["y"], angle)
            a, b = turned(x + a - at[0], y + b - at[1], -at[3])
            entry.update(x=round(a, 2), y=round(b, 2), angle=round(entry["angle"] + angle - at[3], 2) % 360)
            for point in (point for part in entry["segments"] for point in part["points"] if len(point) == 3):
                point[2] = round(point[2] + z - at[2], 2)
    for entry in data["desk"]["arrangements"][data["desk"]["current"]]["devices"] if at else ():
        screen = entry.get("screen", {})
        if screen.get("on") not in found:
            continue
        if screen.get("at", place := [entry["x"], entry["y"], entry["angle"]]) != place:
            del screen["on"], screen["at"]
            continue
        one = found[screen["on"]]
        entry.update(x=one["x"], y=one["y"], angle=one["angle"])
        screen.update(size=one["size"], z=one["z"], at=[one["x"], one["y"], one["angle"]])


def _place(room, place):
    """The answers for a ready-made place, with those that a thing of the room gives, and where its frame is: (x, y, z, angle) in the room."""
    size, kind = (room["width"], room["depth"], room["height"]), places.KINDS[place["kind"]]
    if kind.frame == "room":
        return places.answers(place, size), (0, 0, 0, 0)
    thing = next((t for t in room["things"] if t["id"] == place.get("of") and t["kind"] in kind.things), None)
    if not thing:
        said = places.answers(place, size)
        half = size[said["wall"] in ("back", "front")] / 2
        return said, (*turned(said.get("across", 0), -half, WALLS[said["wall"]]), said.get("up", 0), WALLS[said["wall"]])
    (wide, deep, high), (x, y, z, angle) = thing["size"], world(room)[thing["id"]]
    told = {"wide": wide, "deep": deep, "high": high}
    if thing["kind"] == "shelf":  # its boards as furniture.py draws them
        board = thing["details"]["board"]
        count = max(1, round((high - board) / thing["details"]["gap"]))
        told = {"wide": wide - 2 * board, "deep": deep, "boards": count, "first": (high - board) / count, "gap": (high - board) / count}
    a, b = turned(0, -deep / 2, angle)
    return places.answers({**place, **{ask.key: told[ask.key] for ask in kind.asks if ask.key in told}}, size), (x + a, y + b, z, angle)


def answered(data, place):
    """All answers for a ready-made place as it is now, and the room that they are about: that in use, or a usual one while there is none."""
    room = now(data) or starter(data["desk"])
    if places.KINDS[place["kind"]].frame == "desk":
        size = (*desk.size(data["desk"]), 0)
        return places.answers(place, size), size
    return _place(room, place)[0], (room["width"], room["depth"], room["height"])


def lay(data, entry, place):
    """Lay a strip at a ready-made place, see places.py. `entry` is its one in the desk arrangement in use, and `place` what is said about the place. Its
    typed length stays: desk.fits() says if it is another one than that of the way. Without a room a usual one is assumed, until there is one."""
    room, desks, typed = now(data) or starter(data["desk"]), data["desk"], entry.get("length")
    if places.KINDS[place["kind"]].frame == "desk":
        said, size = answered(data, place)
        entry.pop("in", None)
        entry["angle"], laid = 0, [{"points": points, "on": on} for points, on in places.pieces(said, size)]
    else:
        said, (x, y, z, angle) = _place(room, place)
        (left, back, top, turn), laid = _stands(room, desks) or _stands(starter(desks), desks), []
        ends = [(places.OFF - side / 2, side / 2 - places.OFF) for side in (room["width"], room["depth"])] + [(0, room["height"])]
        for points, aim in places.pieces(said, (room["width"], room["depth"], room["height"])):
            found = []
            for a, b, c in points:
                a, b = turned(a, b, angle)
                a, b, c = (min(max(at, low), high) for at, (low, high) in zip((x + a, y + b, z + c), ends))
                found.append([*turned(a - left, b - back, -turn), c - top])
            laid.append({"points": found, "on": "free", "aim": aim})
        entry.update({"angle": round(angle - turn, 2) % 360, "in": [left, back, top, turn]})
        arrangement = desks["arrangements"][desks["current"]]
        if "room" not in arrangement:
            _walls(arrangement, room, left, back, turn)
    desk.part(entry, laid)
    entry.pop("length")
    entry.update({"place": dict(place), "at": [entry["x"], entry["y"], entry["angle"]], **({"length": typed} if typed else {})})


def desk_at(data):
    """(x, y, z, angle) of the middle of the top of the desk in use, in the room now in use, or None."""
    return _stands(now(data), data["desk"])


def _stands(room, desks):
    board = room and next((t for t in room["things"] if t["kind"] == "desk" and t["desk"] == desks["current"]), None)
    if not board:
        return None
    x, y, z, angle = world(room)[board["id"]]
    return x, y, z + board["size"][2], angle


def lifted(data, devices):
    """{device id: ((x, y, z, across, along), ...) for each point of each light} of all that doesn't lie flat on the desk
    in use, for the engine. All in mm from the middle of that desk's top: where the light is, x, y and z, and where it is in the
    picture that an effect draws on the desk.

    That picture goes on over the walls as if the room were a box of cardboard: at the wall behind the desk it folds up,
    and the other walls follow to the left and right, with a seam behind the user. So "back" on the desk is up on every wall. What stands
    free is where it would throw its shadow on the walls from a light in the middle of the room. 
    Without a room only strips are in it whose parts are at different heights, see desk.raised()."""
    room, found = now(data), {}
    if not room:  # all is flat but the segments of strips: they say themselves how high they are
        entries = {e["id"]: e for e in data["desk"]["arrangements"][data["desk"]["current"]]["devices"] if e.keys() & {"segments", "screen"} or "faces" in e.get("run", {})}
        for id, both in desk.places(data["desk"], devices, everything=True).items() if entries else ():
            up = id in entries and not desk.lies_flat(entries[id]) and desk.raised(next(d for d in devices if d.id == id), entries[id])
            if up:
                found[id] = tuple(tuple((x, y, z, x, y - max(z, 0.)) for (x, y), (_, _, z) in zip(where, heights)) for (_, where), (_, heights) in zip(scene.on_desk(*both), up))
        return found
    things, place = {t["id"]: t for t in room["things"]}, _unfolded(data, room)
    board = next((t for t in room["things"] if t["kind"] == "desk" and t["desk"] == data["desk"]["current"]), None)
    for id, spot in spots(data, devices).items():
        if not spot.flat:
            stands = spot.owner
            while things[stands].get("on"):
                stands = things[stands]["on"]
            near = bool(board) and stands == board["id"]
            found[id] = tuple(tuple(place(point, near) for point in light) for light in spot.points)
    return found


def raised(data, points):
    """[(x, y, z, across, along), ...] as lifted() has them, of any points measured from the middle of the room's floor. What is up to
    500 mm above the desk counts as standing on it. Empty without a room."""
    room, found = now(data), []
    if not room:
        return found
    place, width, depth = _unfolded(data, room), *desk.size(data["desk"])
    for point in points:
        x, y, z, *_ = low = place(point, True)
        over = desk_at(data) and abs(x) <= width / 2 and abs(y) <= depth / 2 and 0 <= z <= 500
        found.append(low if over else place(point, False))
    return found


def _unfolded(data, room):
    """The way from the room into the picture that lifted() describes: place(point, near)."""
    x0, y0, z0, angle = desk_at(data) or (0., 0., 0., 0.)
    quarter = round(angle / 90) * 90  # the desk looks at this wall, more or less
    middle, half = turned(-x0, -y0, -quarter), (room["width"] / 2, room["depth"] / 2)
    half = half[::-1] if quarter % 180 else half
    left, right, back = middle[0] - half[0], middle[0] + half[0], middle[1] - half[1]

    def on_wall(x, y):
        """How far along the unfolded walls."""
        x, y = (v - m for v, m in zip(turned(x - x0, y - y0, -quarter), middle))
        far = max(abs(x) / half[0], abs(y) / half[1])
        x, y = (x / far, y / far) if far > 1e-6 else (0., -half[1])
        if abs(y) < half[1] - 1e-6:  # on a side wall
            return right + y + half[1] if x > 0 else left - y - half[1]
        return middle[0] + x if y < 0 else right + 2 * half[1] + half[0] - x if x >= 0 else left - 2 * half[1] - half[0] - x

    def place(point, near):
        x, y = turned(point[0] - x0, point[1] - y0, -angle)
        z = point[2] - z0
        return (x, y, z, x, y - max(z, 0.)) if near else (x, y, z, on_wall(*point[:2]), back - z)
    return place


@dataclass(frozen=True)
class Emitter:
    """Lights that shine as one: the mean of their colors, from all these points together."""
    device: str
    lights: tuple  # numbers in Device.leds
    points: tuple  # (x, y, z, share, a, b, c) in the room, straight pieces as _pieces() gives them. a, b, c are 0 for a point
    aim: tuple
    spread: float
    lumens: float  # of all of them, white
    assumed: bool
    owner: str


def _legs(points):
    """[((from, place), (place, to))] of each place on a long light: the line that it stands for reaches half way to its neighbors."""
    ways = [math.dist(a, b) for a, b in zip(points, [*points[1:], points[0]])]
    usual = sorted(ways[:-1])[(len(ways) - 1) // 2] if len(points) > 1 else 0
    far = 2.5 * usual  # farther than that, nothing is between them
    if len(points) < 4 or ways[-1] > 1.5 * usual:  # no ring
        ways[-1] = math.inf

    def half(a, b):
        return tuple((p + q) / 2 for p, q in zip(a, b))
    found = []
    for i, place in enumerate(points):
        before, after = (half(place, points[n % len(points)]) if way <= far else None for n, way in ((i - 1, ways[i - 1]), (i + 1, ways[i])))
        before, after = before or after and _over(place, after) or place, after or before and _over(place, before) or place
        found.append(((before, place), (place, after)))
    return found


def _over(place, end):
    """The end on the other side."""
    return tuple(2 * p - q for p, q in zip(place, end))


def _pieces(legs, most):
    """Those lines as few straight pieces, (x, y, z, share, a, b, c): the middle, the share of the light, and the way from there to an end.
    Each line has the same share, half of a place's, also where a strip is cut short at a corner. What goes on straight is one piece, up to `most` mm."""
    kept = []
    for a, b in legs:
        far = math.dist(a, b)
        if far < 1e-6:
            continue
        if kept and kept[-1][1] == a and kept[-1][2] + far <= most + .1 and math.dist(kept[-1][0], b) > .9999 * (kept[-1][2] + far):
            kept[-1] = kept[-1][0], b, kept[-1][2] + far, kept[-1][3] + 1
        else:
            kept.append((a, b, far, 1))
    total = sum(count for *_, count in kept)
    return [(*((p + q) / 2 for p, q in zip(a, b)), count / total, *((q - p) / 2 for p, q in zip(a, b))) for a, b, _, count in kept] or [(*legs[0][0], 1., 0., 0., 0.)]


def emitters(data, devices, cell=110.):
    """[Emitter, ...] of the room now in use. Lights of one device within the same `cell` mm shine as one."""
    found, room = [], now(data)
    if not room:
        return found
    ends = [(-room["width"] / 2, room["width"] / 2), (-room["depth"] / 2, room["depth"] / 2), (0, room["height"])]
    for id, spot in spots(data, devices).items():
        # A strip between a desk and the wall it touches lies on the wall, not in it.
        where = [[tuple(min(max(p, low + INSIDE), high - INSIDE) for p, (low, high) in zip(place, ends)) for place in light] for light in spot.points]
        legs, groups = [_legs(light) if len(light) > 1 else [] for light in where], {}
        if spot.device.kind in LONG and len(where) > 1 and all(len(light) == 1 for light in where):
            legs = [[leg] for leg in _legs([place for place, in where])]
        for i, points in enumerate(spot.points):
            on_device = spot.device.leds[i].points[0]  # so that the groups stay the same while it is dragged
            groups.setdefault((*(math.floor(c / cell) for c in on_device), *((math.floor(points[0][2] / cell), spot.aims[i]) if spot.aims else ())) if len(points) == 1 else i, []).append(i)
        for lights in groups.values():
            lines = [part for i in lights for leg in legs[i] for part in leg]
            points = _pieces(lines, max(PIECE, sum(math.dist(*line) for line in lines) / 100)) if lines else [
                (*(sum(c) / len(lights) for c in zip(*(where[i][0] for i in lights))), 1., 0., 0., 0.)]
            found.append(Emitter(id, tuple(lights), tuple(points), spot.aims[lights[0]] if spot.aims else spot.aim, spot.spread,
                                 spot.lumens * len(lights) / len(spot.points), spot.assumed, spot.owner))
    return found
