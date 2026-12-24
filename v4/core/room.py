"""The room around the desk: its walls, what stands in it, and where every light is in three dimensions.

This is "rooms" in looks.json, and it is about the room only. The desk is arranged in desk.py, and a desk in the
room says which arrangement it is:

{"current": "My room", "rooms": {"My room": {
    "width": 4000, "depth": 3500, "height": 2500,
    "surfaces": {"floor": {"color": 0x8A6B4C, "reflectance": .25}, ...},   one for each of SURFACES
    "things": [{"id": "desk", "kind": "desk", "name": "Desk", "desk": "My desk", "x": 0, "y": -1300, "z": 0, "angle": 0,
                "size": [1200, 900, 740], "color": 0xB08D62}, ...],
    "lumens": {"1532:0287": 40}}}}                                         what the user set, else it is assumed

Without a room ("current" is "" and "rooms" empty) everything is flat, as it was before there were rooms.

Millimetres from the middle of the floor: x right, y toward the user, z up. Angles are degrees, clockwise as seen from
above. At angle 0 the front of a thing looks toward the user (+y). A thing's place is the middle of its bottom. "size" is
width, depth, height; that of a desk follows its arrangement, only its height is the user's.

"on" is the id of the thing it stands on. Then x, y, z and angle count from the middle of that thing's top, turned with
it, so whatever stands on a desk moves with the desk. world() gives places in the room, and put() takes them.
"device" makes a thing the place of a light: a bulb, a panel, a strip along the wall. A light that no thing claims is
where the desk arrangement has it. "aim" is where it shines, one of AIMS. A "wall strip" runs along "path", points
[x, y, z] counted from its place.
"""
import math
from dataclasses import dataclass

from . import desk, scene
from .desk import AIMS, bounded, number, tidy_name

SURFACES = "floor", "ceiling", "back", "front", "left", "right"  # back is the wall at the smallest y
SIZES = {"width": (1000, 20000, 4000), "depth": (1000, 20000, 3500), "height": (1800, 8000, 2500)}  # least, most, usual
# Usual shares of light that come back, as lighting design assumes them (EN 12464-1: ceiling .7 to .9, walls .5 to .8, floor .2 to .4).
PAINT = {"floor": (0x8A6B4C, .25), "ceiling": (0xFFFFFF, .8), **{wall: (0xF2EFEA, .65) for wall in SURFACES[2:]}}
MOST = {"rooms": 20, "things": 200, "path": 50}
DESK_HEIGHT, TOP = 740, 25  # mm: a usual desk and its board
WAYS = {"up": (0, 0, 1), "down": (0, 0, -1), "front": (0, 1, 0), "back": (0, -1, 0), "all": (0, 0, 0)}  # for each of AIMS
WALLS = {"back": 0, "right": 90, "front": 180, "left": 270}  # the angle at which a thing on this wall looks into the room


@dataclass(frozen=True)
class Part:
    """A box, or a cylinder that stands upright in it, in shares of the thing's size: x and y from -.5 to .5, z from 0 to 1."""
    shape: str
    low: tuple
    high: tuple
    shade: float = 1.  # how bright its color is beside the thing's own


def _box(x0, y0, z0, x1, y1, z1, shade=1.):
    return Part("box", (x0, y0, z0), (x1, y1, z1), shade)


def _round(wide, z0, z1, shade=1.):
    return Part("cylinder", (-wide / 2, -wide / 2, z0), (wide / 2, wide / 2, z1), shade)


def _legs(wide, deep, top):
    return tuple(_box(min(x, x + a), min(y, y + b), 0, max(x, x + a), max(y, y + b), top, .6)
                 for x, a in ((-.5, wide), (.5, -wide)) for y, b in ((-.5, deep), (.5, -deep)))


@dataclass(frozen=True)
class Kind:
    label: str
    size: tuple
    color: int
    parts: tuple
    bears: bool = False  # other things can stand on it
    wall: bool = False   # hangs on a wall
    aim: str = ""        # it can be a light, and usually shines this way
    z: float = 0.        # the usual height of its bottom


_FULL = _box(-.5, -.5, 0, .5, .5, 1)
_BOARD = 1 - TOP / DESK_HEIGHT
KINDS = {
    "desk": Kind("Desk", (1200, 900, DESK_HEIGHT), 0xB08D62, (_box(-.5, -.5, _BOARD, .5, .5, 1), *_legs(.04, .05, _BOARD)), True),
    "chair": Kind("Chair", (600, 600, 1150), 0x2B2D33, (
        _round(1, 0, .06, .7), _round(.1, .06, .38, .7), _box(-.42, -.4, .38, .42, .45, .46), _box(-.4, -.5, .46, .4, -.38, 1))),
    "monitor": Kind("Monitor", (610, 200, 460), 0x18191C, (_box(-.5, -.1, .23, .5, .1, 1), _box(-.05, -.25, .03, .05, -.1, .6), _box(-.2, -.5, 0, .2, .5, .03))),
    "tv": Kind("TV", (1230, 60, 710), 0x111214, (_FULL,), wall=True, z=900),
    "pc": Kind("PC", (220, 450, 460), 0x222429, (_FULL,), True),
    "speakers": Kind("Speakers", (1000, 180, 270), 0x26272B, (_box(-.5, -.5, 0, -.34, .5, 1), _box(.34, -.5, 0, .5, .5, 1))),
    "shelf": Kind("Shelf", (800, 300, 1800), 0xD9D2C5, (
        _box(-.5, -.5, 0, -.48, .5, 1), _box(.48, -.5, 0, .5, .5, 1), _box(-.48, -.5, 0, .48, -.46, 1),
        *(_box(-.48, -.46, at, .48, .5, at + .0125) for at in (.0375, .275, .5125, .75, .9875))), True),
    "sofa": Kind("Sofa", (2000, 900, 800), 0x596273, (
        _box(-.4, -.25, .08, .4, .5, .53), _box(-.5, -.5, .08, .5, -.25, 1), _box(-.5, -.25, .08, -.4, .5, .72), _box(.4, -.25, .08, .5, .5, .72))),
    "bed": Kind("Bed", (1600, 2100, 1000), 0xC9CCD4, (_box(-.5, -.5, 0, .5, -.47, 1, .5), _box(-.5, -.47, .1, .5, .5, .3, .5), _box(-.49, -.47, .3, .49, .49, .52))),
    "table": Kind("Table", (1000, 600, 450), 0x8F6B47, (_box(-.5, -.5, .93, .5, .5, 1), *_legs(.05, .08, .93)), True),
    "cabinet": Kind("Cabinet", (800, 400, 750), 0xE4E1DB, (_FULL,), True),
    "plant": Kind("Plant", (450, 450, 1000), 0x4E7A46, (_round(.55, 0, .3, .8), _round(.12, .3, .5, .6), _round(1, .5, 1))),
    "window": Kind("Window", (1200, 60, 1200), 0x2A3442, (_FULL,), wall=True, z=900),
    "door": Kind("Door", (900, 50, 2050), 0xE8E4DC, (_FULL,), wall=True),
    "floor lamp": Kind("Floor lamp", (320, 320, 1600), 0xE9E4D8, (_round(.8, 0, .02, .3), _round(.08, .02, .82, .3), _round(1, .82, 1)), aim="all"),
    "bulb": Kind("Bulb", (60, 60, 110), 0xF4F2EC, (_round(1, 0, 1),), aim="all", z=2200),
    "light panel": Kind("Light panel", (300, 30, 300), 0xF4F4F4, (_FULL,), wall=True, aim="front", z=1200),
    "light bar": Kind("Light bar", (450, 30, 30), 0xEDEDED, (_FULL,), aim="up"),
    "wall strip": Kind("Light strip", (2000, 12, 12), 0xF0F0F0, (), wall=True, aim="front", z=2000),
}
LINE = [[-1000, 0, 0], [1000, 0, 0]]  # a new strip


# Saved data

def starter(desks):
    """A room to begin with: the desk in use stands at the middle of the back wall."""
    wide, deep = desk.size(desks)
    room = {key: usual for key, (_, _, usual) in SIZES.items()}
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
        known = isinstance(name, str) and name in desks["arrangements"]
        thing["desk"], fine = name if known else desks["current"], fine and known
        board = desks["arrangements"][thing["desk"]]
        thing["size"][:2] = board["width"], board["depth"]
    if raw["kind"] == "wall strip":
        path = raw.get("path", LINE)
        good = isinstance(path, list) and 2 <= len(path) <= MOST["path"] and all(
            isinstance(p, (list, tuple)) and len(p) == 3 and all(map(number, p)) for p in path)
        thing["path"] = [[bounded(v, (-far, far)) for v in p] for p in (path if good else LINE)]
        thing["size"] = [bounded(max(12, max(c) - min(c)), (1, 20000)) for c in zip(*thing["path"])]
        fine = fine and good
    return thing, fine


def _room(raw, where, desks, problems):
    if not isinstance(raw, dict):
        problems.append(where)
        raw = {}
    room = {}
    for key, (least, most, usual) in SIZES.items():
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
    part: int      # its number in KINDS[...].parts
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
        for i, part in enumerate(KINDS[thing["kind"]].parts):
            low, high = ([v * s for v, s in zip(end, thing["size"])] for end in (part.low, part.high))
            a, b = turned((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, angle)
            found.append(Solid(thing["id"], i, part.shape, (x + a, y + b, z + (low[2] + high[2]) / 2),
                               tuple(h - l for l, h in zip(low, high)), angle, shaded(thing["color"], part.shade)))
    return found


# Lights

# Nobody publishes how much light most devices give. These are assumptions about what they give with everything white at
# full brightness, in lumens; for a strip per metre. The user corrects them with "lumens" in the room.
LUMENS = {"keyboard": 40, "keypad": 10, "mousepad": 25, "mouse": 4, "headset": 6, "laptop": 30, "strip": 300, "other": 60}
LAMPS = {"bulb": 800, "floor lamp": 800, "light panel": 100, "light bar": 300}  # a thing of the room that is a light
BODIES = {"keyboard": 32, "keypad": 32, "mousepad": 4, "mouse": 38, "headset": 180, "laptop": 22, "strip": 4, "other": 40}  # mm high, assumed
UNDER = -45  # mm: a strip around the edge of a desk hangs just below its board
NEAR = 90    # mm between the points that stand for a long light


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


def _along(path, share):
    """The point at this share of the length of a path."""
    left = min(max(share, 0), 1) * sum(map(math.dist, path, path[1:]))
    for a, b in zip(path, path[1:]):
        length = math.dist(a, b)
        if left <= length and length:
            return [p + (q - p) * left / length for p, q in zip(a, b)]
        left -= length
    return path[-1]


def _in_thing(thing, at, device):
    """The points of a device that is a thing of the room, and where it shines."""
    (x, y, z, angle), (wide, deep, high) = at, thing["size"]
    aim = thing.get("aim") or KINDS[thing["kind"]].aim or "all"

    def place(px, py):
        u, v = px / max(1, device.width) - .5, py / max(1, device.height) - .5
        if "path" in thing:
            a, b, c = _along(thing["path"], u + .5)
        elif aim == "all":
            a, b, c = 0, 0, high * (.91 if thing["kind"] == "floor lamp" else .5)
        elif aim in ("up", "down"):
            a, b, c = u * wide, v * deep, high * (aim == "up")
        else:
            a, b, c = u * wide, math.copysign(deep / 2, WAYS[aim][1]), (.5 - v) * high
        return (*(p + q for p, q in zip((x, y), turned(a, b, angle))), z + c)
    return tuple(tuple(place(*p) for p in led.points) for led in device.leds), aim


def _on_desk(board, device, entry, place):
    """Height of a light above the desk's top, where it shines, and its usual lumens."""
    if device.kind != "strip":
        kind = device.kind if device.kind in BODIES else "other"
        return entry.get("z", 0) + BODIES[kind], entry.get("aim", "all"), LUMENS[kind]
    points = [p for _, where in scene.on_desk(device, place) for p in where]
    beside = sum(abs(x) > board["size"][0] / 2 - 15 or abs(y) > board["size"][1] / 2 - 15 for x, y in points) > len(points) / 2
    if device.id == scene.TITAN_REAR.id:  # it shines out of the laptop, not from under the desk
        return entry.get("z", BODIES["laptop"]), entry.get("aim", "back"), LUMENS["laptop"]
    return (entry.get("z", UNDER if beside else BODIES["strip"]), entry.get("aim", "down" if beside else "up"),
            entry.get("length", device.width) / 1000 * LUMENS["strip"])


def spots(data, devices):
    """{device id: Spot} for every device that has a place in the room now in use. `data` is all of looks.json.

    A thing that names the device comes first, then the desk with the arrangement in use, then the other desks."""
    room, found = now(data), {}
    if not room:
        return found
    at, known, desks = world(room), {device.id: device for device in devices}, data["desk"]

    def add(device, points, aim, angle, spread, usual, owner, flat):
        own, (a, b, c) = room["lumens"].get(device.id), WAYS[aim]
        found[device.id] = Spot(device, points, (*turned(a, b, angle), c), spread or (360. if aim == "all" else 120.),
                                usual if own is None else own, own is None, owner, flat)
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
            points = tuple(tuple((x + a, y + b, z + board["size"][2] + height) for a, b in (turned(*p, angle) for p in where))
                           for _, where in scene.on_desk(device, place))
            add(device, points, aim, angle + place.angle, entry.get("spread"), usual, board["id"],
                board["id"] == first and height > 0 and "z" not in entry)
    return found


@dataclass(frozen=True)
class Emitter:
    """Lights that shine as one: the mean of their colors, from all these points together."""
    device: str
    lights: tuple  # numbers in Device.leds
    points: tuple  # (x, y, z) in the room
    aim: tuple
    spread: float
    lumens: float  # of all of them, white
    assumed: bool
    owner: str


def _thinned(points, most=100):
    """Fewer points that still stand for all, in the same order."""
    gap, kept = max(NEAR, sum(map(math.dist, points, points[1:])) / most), [points[0]]
    for point in points[1:]:
        if math.dist(point, kept[-1]) >= gap - .1:
            kept.append(point)
    return kept


def emitters(data, devices, cell=110.):
    """[Emitter, ...] of the room now in use. Lights of one device within the same `cell` mm shine as one."""
    found = []
    for id, spot in spots(data, devices).items():
        groups = {}
        for i, points in enumerate(spot.points):
            on_device = spot.device.leds[i].points[0]  # so that the groups stay the same while it is dragged
            groups.setdefault(tuple(math.floor(c / cell) for c in on_device) if len(points) == 1 else i, []).append(i)
        for lights in groups.values():
            points = spot.points[lights[0]]
            points = _thinned(points) if len(points) > 1 else [tuple(sum(c) / len(lights) for c in zip(*(spot.points[i][0] for i in lights)))]
            found.append(Emitter(id, tuple(lights), tuple(points), spot.aim, spot.spread,
                                 spot.lumens * len(lights) / len(spot.points), spot.assumed, spot.owner))
    return found
