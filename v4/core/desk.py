"""Where the user's devices stand, how that is saved and checked, and where new ones go.

Used by the service, which lights the devices, and by the page that arranges them. Positions are those
of scene.py: millimetres from the middle of the desk, x right, y toward the user.
"""
import copy
import math
from dataclasses import replace

from . import places as spots, scene, segments

GAP = 10     # mm left between a new device and its neighbors
BESIDE = 40  # mm from a strip around the desk to the next one that nobody has placed
ROOM = 1000  # mm around the desk where things may stand too, unless the arrangement has a room of its own
FAR = 10000  # mm from the middle of the desk to the farthest wall
WIDTHS, DEPTHS = (300, 5000), (200, 3000)  # smallest and largest desk, mm
LENGTHS = 50, 20000  # of a light strip, mm
SIZES = 20, 3000  # width and depth of any other device, mm
UNDER = 30  # mm from the edge of the desk to a strip below it
# For room.py: mm from the desk's top to the bottom of the device, mm from there to its lights, degrees that the light spreads.
UPRIGHT = {"z": (-2000, 3000), "tall": (0, 1000), "spread": (1, 360)}
AIMS = "up", "down", "front", "back", "all"         # and where it shines, "aim"
# A new desk: the usual size for office work under EN 527-1, mm. Read in other publications, not in the standard itself.
USUAL = 1600, 800
UNITS = {"cm": 10, "mm": 1, "in": 25.4}  # that sizes are shown and typed in, in mm; everything saved is in mm
MOST = {"arrangements": 50, "devices": 100, "places": 50, "bends": 120}  # a strip of 20 m around the smallest desk has 113
CORNERS = "back left", "back right", "front right", "front left"  # of the desk or of the walls, clockwise as seen from above
EDGES = "desk", "under", "room"  # outside the edge of the desk, below the desk, inside the walls
DEFAULT = {"unit": "cm", "snap": True, "current": "My desk",
           "arrangements": {"My desk": {"width": USUAL[0], "depth": USUAL[1], "devices": []}}}  # devices from bottom to top


# Saved data

def number(value):
    return type(value) in (int, float) and -1e6 < value < 1e6  # false for NaN too


def bounded(value, limits):
    return round(min(max(value, limits[0]), limits[1]), 2)


def tidy_name(value):
    return " ".join("".join(c for c in value if c.isprintable()).split())[:40] if isinstance(value, str) else ""


def tidy_bends(bends, length):
    """Bends in order, without those past the end or twice at one place."""
    found = {round(abs(b), 2): round(b, 2) for b in bends if .01 <= abs(b) < length}
    return [found[at] for at in sorted(found)][:MOST["bends"]]


def _numbers(value, count):
    return isinstance(value, list) and len(value) == count and all(map(number, value))


def _segment(raw):
    """One saved segment of a strip, see segments.py, and whether it was fine, or None if nobody can tell where it is."""
    points = raw.get("points") if isinstance(raw, dict) else None
    if not (isinstance(points, list) and 2 <= len(points) <= segments.MOST["points"]
            and all(isinstance(point, list) and len(point) in (2, 3) and all(map(number, point)) for point in points)):
        return None
    good, limits = {"points": [[bounded(v, ends) for v, ends in zip(point, ((-LENGTHS[1], LENGTHS[1]),) * 2 + (UPRIGHT["z"],))] for point in points], "on": "top"}, segments.MOST
    for key, fine in (("on", lambda v: isinstance(v, str) and v in segments.SURFACES), ("aim", lambda v: isinstance(v, str) and v in segments.SHINES),
                      ("lights", lambda v: type(v) is int and 0 <= v <= limits["lights"]), ("density", lambda v: number(v) and 0 < v <= limits["density"])):
        if key in raw and fine(raw[key]):
            good[key] = raw[key]
    return good, "on" in raw and all(good.get(key) == raw[key] for key in ("on", "aim", "lights", "density") if key in raw)


def _screen(raw):
    """What is saved of the screen that a strip is behind, see behind_screen(), with all values, and whether they were fine."""
    given = raw if isinstance(raw, dict) else {}
    size, found, usual = given.get("size"), {}, {"size": list(segments.SCREEN), "z": 110, "inset": 20, "corner": "bottom right", "clockwise": False, "sides": 4, "wall": segments.WALL, "wall_color": segments.WHITE}
    given = {**{key: usual[key] for key in ("wall", "wall_color")}, **given}  # not in files of before
    good = {"size": isinstance(size, list) and len(size) == 2 and all(map(number, size)), "z": number(given.get("z")), "inset": number(given.get("inset")),
            "corner": isinstance(given.get("corner"), str) and given["corner"] in segments.CORNERS, "clockwise": type(given.get("clockwise")) is bool,
            "sides": type(given.get("sides")) is int and 1 <= given["sides"] <= 4,
            "wall": number(given["wall"]) and segments.WALLS[0] <= given["wall"] <= segments.WALLS[1], "wall_color": type(given["wall_color"]) is int and 0 <= given["wall_color"] <= 0xFFFFFF}
    for key, fine in good.items():
        found[key] = given[key] if fine else usual[key]
    found.update(size=[bounded(value, segments.SCREENS) for value in found["size"]], z=bounded(found["z"], UPRIGHT["z"]))
    found["inset"] = bounded(found["inset"], (0, min(found["size"]) / 2 - 5))
    fine = all(good.values())
    if "on" in given:
        if isinstance(given["on"], str) and 0 < len(given["on"]) <= 100:
            found["on"] = given["on"]
            if _numbers(given.get("at"), 3):
                found["at"] = list(given["at"])
        else:
            fine = False
    return found, fine


def _entry(raw, limits, found):
    """One saved device and whether it was fine, or None if it can't be used: then it gets a free spot."""
    if not isinstance(raw, dict) or not (number(raw.get("x")) and number(raw.get("y"))):
        return None
    name, angle, on = raw.get("id"), raw.get("angle", 0), raw.get("on", True)
    if not (isinstance(name, str) and 0 < len(name) <= 100 and name not in found and len(found) < MOST["devices"]):
        return None
    entry = {"id": name, "x": bounded(raw["x"], limits[::2]), "y": bounded(raw["y"], limits[1::2]),
             "angle": round(angle, 2) % 360 if number(angle) else 0, "on": on is not False}
    fine = number(angle) and type(on) is bool
    bends = raw.get("bends")
    for key, ends in {"length": LENGTHS, "laid": (1, LENGTHS[1]), **UPRIGHT}.items():
        if raw.get(key) is not None:
            if number(raw[key]):
                entry[key] = bounded(raw[key], ends)
            fine = fine and number(raw[key])
    if raw.get("aim") is not None:
        good = isinstance(raw["aim"], str) and raw["aim"] in AIMS
        if good:
            entry["aim"] = raw["aim"]
        fine = fine and good
    if raw.get("size") is not None:
        size = raw["size"]
        good = isinstance(size, list) and len(size) == 2 and all(map(number, size))
        if good:
            entry["size"] = [bounded(value, SIZES) for value in size]
        fine = fine and good
    if bends is not None:
        good = isinstance(bends, list) and all(map(number, bends))
        if good:
            entry["bends"] = tidy_bends(bends, LENGTHS[1])
        fine = fine and good
    if raw.get("hangs") is not None:
        good = type(raw["hangs"]) is bool
        if good and raw["hangs"]:
            entry["hangs"] = True
        fine = fine and good
    if raw.get("run") is not None:
        good = _good_run(raw["run"])
        if good:
            entry["run"] = copy.deepcopy(raw["run"])
            if raw["run"]["at"][:2] == [raw["x"], raw["y"]]:  # still on its edge, from which fill() works out its place, also when the walls have moved
                entry.update(x=raw["x"], y=raw["y"])
        fine = fine and good
    if raw.get("segments") is not None:
        parts = [_segment(part) for part in raw["segments"][:segments.MOST["segments"]]] if isinstance(raw["segments"], list) else []
        fine = fine and bool(parts) and len(parts) == len(raw["segments"]) and all(part and part[1] for part in parts)
        parts = [part[0] for part in parts if part]
        if parts:
            entry["segments"] = parts
    if raw.get("screen") is not None:
        screen, good = _screen(raw["screen"])
        fine = fine and good and "segments" not in entry
        entry["screen"] = screen
    for key, count in (("in", 4), ("at", 3)):  # see room.lay()
        if raw.get(key) is not None:
            fine = fine and _numbers(raw[key], count)
            if _numbers(raw[key], count) and "segments" in entry:
                entry[key] = list(raw[key])
    if raw.get("place") is not None:
        place, good = spots.clean(raw["place"])
        fine = fine and good and "at" in entry
        if place and "at" in entry:
            entry["place"] = place
    if "place" not in entry:
        entry.pop("at", None)
    if raw.get("past") is not None:  # see remember()
        past, good = {key: _way(value) for key, value in raw["past"].items()} if isinstance(raw["past"], dict) else {}, isinstance(raw["past"], dict)
        entry["past"] = {key: {name: value for name, value in found[0].items() if name != "length"} for key, found in past.items() if found and key in spots.NAMES and key_of(found[0]) == key}
        fine = fine and good and len(entry["past"]) == len(past) and all(found[1] for found in past.values())
    if raw.get("wall") is not None:  # see at_wall()
        good = isinstance(raw["wall"], list) and len(raw["wall"]) == 2 and number(raw["wall"][0]) and segments.WALLS[0] <= raw["wall"][0] <= segments.WALLS[1] and type(raw["wall"][1]) is int and 0 <= raw["wall"][1] <= 0xFFFFFF
        if good:
            entry["wall"] = list(raw["wall"])
        fine = fine and good
    if "screen" in entry or "segments" in entry:  # these say all of its way
        entry = {key: value for key, value in entry.items() if key not in (("run", "bends", "laid", "hangs", "segments", "place", "at", "in") if "screen" in entry else ("run", "bends", "laid", "hangs"))}
    return entry, fine


def _good_faces(faces):
    return isinstance(faces, list) and len(faces) <= 4 and all(isinstance(side, str) and side in segments.SIDES for side in faces) and len(set(faces)) == len(faces)


def _good_run(run):
    def spot(value):
        return isinstance(value, list) and len(value) == 2 and isinstance(value[0], str) and value[0] in CORNERS and number(value[1])
    return (isinstance(run, dict) and {"edge", "clockwise", "start", "at"} <= set(run) <= {"edge", "clockwise", "start", "at", "end", "about", "faces"}
            and isinstance(run["edge"], str) and run["edge"] in EDGES and type(run["clockwise"]) is bool and spot(run["start"])
            and ("end" not in run or spot(run["end"])) and number(run.get("about", 0)) and ("faces" not in run or run["edge"] == "under" and _good_faces(run["faces"]))
            and isinstance(run["at"], list) and 3 <= len(run["at"]) <= 3 + MOST["bends"] and all(map(number, run["at"])))


def _arrangement(raw, where, problems):
    if not isinstance(raw, dict):
        problems.append(where)
        raw = {}
    result = {}
    for key, limits, usual in (("width", WIDTHS, USUAL[0]), ("depth", DEPTHS, USUAL[1])):
        value = raw.get(key, usual)
        if not number(value):
            problems.append(f"{where}.{key}")
        result[key] = bounded(value if number(value) else usual, limits)
    if raw.get("room") is not None:
        walls = raw["room"]
        if isinstance(walls, list) and len(walls) == 4 and all(map(number, walls)):  # left, back, right, front
            x, y = result["width"] / 2, result["depth"] / 2  # the desk stands in the room
            result["room"] = [bounded(at, limits) for at, limits in zip(walls, ((-FAR, -x), (-FAR, -y), (x, FAR), (y, FAR)))]
        else:
            problems.append(where + ".room")
    entries, found = raw.get("devices", []), {}
    if not isinstance(entries, list):
        problems.append(where + ".devices")
        entries = []
    limits = walls_of(result)
    if number(raw.get("turn")):  # the walls stand aslant (room.walled() sets this again): their corners reach farther out
        limits = [end(axis) for end in (min, max) for axis in zip(*(_turned(x, y, raw["turn"]) for x in limits[::2] for y in limits[1::2]))]
    for i, item in enumerate(entries):
        entry, fine = _entry(item, limits, found) or (None, False)
        if not fine:
            problems.append(f"{where}.devices.{i}")
        if entry:
            found[entry["id"]] = entry
    return {**result, "devices": list(found.values())}


def clean(raw):
    """Complete, valid desk data and the names of values that were replaced or dropped. Never raises."""
    if raw is None:
        return copy.deepcopy(DEFAULT), []
    if not isinstance(raw, dict):
        return copy.deepcopy(DEFAULT), ["desk"]
    problems, found = [], {}
    arrangements = raw.get("arrangements", {})
    if not isinstance(arrangements, dict):
        problems.append("desk.arrangements")
        arrangements = {}
    for key, value in arrangements.items():
        name = tidy_name(key)
        if not name or name in found or len(found) >= MOST["arrangements"]:
            problems.append("desk.arrangements." + (name or "?"))
        else:
            found[name] = _arrangement(value, "desk." + name, problems)
    found = found or copy.deepcopy(DEFAULT["arrangements"])
    data = {"unit": raw.get("unit", "cm"), "snap": raw.get("snap", True),
            "current": raw.get("current", next(iter(found))), "arrangements": found}
    for key, good, usual in (("unit", isinstance(data["unit"], str) and data["unit"] in UNITS, "cm"), ("snap", type(data["snap"]) is bool, True),
                             ("current", tidy_name(data["current"]) in found, next(iter(found)))):
        if not good:
            problems.append("desk." + key)
            data[key] = usual
    data["current"] = tidy_name(data["current"])
    return data, problems


def _way(raw):
    """What way_of() gave, as it was saved, and whether it was fine. None if nobody can tell where that is."""
    entry, fine = isinstance(raw, dict) and _entry({**{key: value for key, value in raw.items() if key != "past"}, "id": "way", "on": True}, (-FAR, -FAR, FAR, FAR), {}) or (None, False)
    return entry and ({key: value for key, value in entry.items() if key not in ("id", "on")}, fine and "past" not in raw)


def clean_places(raw):
    """The places for a strip that the user made: {name: what way_of() gives}, and what was dropped. Never raises."""
    if not isinstance(raw, dict):
        return {}, [] if raw is None else ["places"]
    found, problems = {}, []
    for key, value in raw.items():
        name, way = tidy_name(key), _way(value)
        if name and way and name not in found and len(found) < MOST["places"]:
            found[name] = way[0]
            problems += [] if way[1] else ["places." + name]
        else:
            problems.append("places." + (name or "?"))
    return found, problems


# What the service needs

def size(data):
    """Width and depth of the desk now in use, in mm. Its middle is (0, 0)."""
    now = data["arrangements"][data["current"]]
    return now["width"], now["depth"]


def walls_of(now, margin=ROOM):
    """Left, back, right and front end of where things may stand, in mm from the middle of the desk."""
    x, y = now["width"] / 2 + margin, now["depth"] / 2 + margin
    return now.get("room") or [-x, -y, x, y]


def keep_inside(data):
    """Bring what stands outside the walls to the nearest place at them, as they may just have moved. Else the next reading would do it, and undo() would find other places than it knows."""
    for now in data["arrangements"].values():
        turn, walls = now.get("turn", 0), walls_of(now)
        for e in now["devices"]:
            at = _turned(e["x"], e["y"], -turn)
            inside = [min(max(one, low), high) for one, low, high in zip(at, walls, walls[2:])]
            if math.dist(at, inside) > .01 and e.get("run", {}).get("at", [])[:2] != [e["x"], e["y"]]:  # not only rounded, and not on an edge: fill() moves that one
                e["x"], e["y"] = (round(one, 2) for one in _turned(*inside, turn))


def places(data, devices, everything=False):
    """{device id: (Device, Place)} for the devices that are switched on, new ones included. Or for all of them.

    Use the Device given here: a strip has the length and corners the user gave it. Its LEDs keep their order.
    """
    now = copy.deepcopy(data["arrangements"][data["current"]])
    fill(now, devices)
    known = {device.id: device for device in devices}
    return {e["id"]: (shaped(known[e["id"]], e), scene.Place(e["x"], e["y"], e["angle"]))
            for e in now["devices"] if (everything or e["on"]) and e["id"] in known}


STRETCH = 120  # mm: longer, and a wave's light and dark parts average out; the mouse stands beyond it


def open_side(device, place, others):
    """The one light of a device, as if it were only where the device can be seen beside what lies on it.

    A mousepad's light runs all around it, so it is under the keyboard and beside it at once, and an effect
    would never arrive from one to the other. This takes a stretch next to what covers it, on its wider open side."""
    low, high = device.width, 0.
    c, s = math.cos(math.radians(place.angle)), math.sin(math.radians(place.angle))
    for other, spot in others:
        corners = replace(other, leds=(scene.Led(0, 0, ((0, 0), (other.width, 0), (0, other.height), (other.width, other.height))),))
        points = [((x - place.x) * c + (y - place.y) * s + device.width / 2, (y - place.y) * c - (x - place.x) * s + device.height / 2)
                  for x, y in scene.on_desk(corners, spot)[0][1]]
        xs, ys = zip(*points)
        if min(xs) < device.width and max(xs) > 0 and min(ys) < device.height and max(ys) > 0:
            low, high = min(low, max(0., min(xs))), max(high, min(device.width, max(xs)))
    if low > high:  # nothing lies on it
        start = max(0, (device.width - STRETCH) / 2)
    elif device.width - high >= low:
        start = min(high, device.width - STRETCH)
    else:
        start = low - STRETCH
    return tuple(replace(led, points=tuple((max(0, start) + i * STRETCH / 6, device.height / 2) for i in range(7))) for led in device.leds)


def blink(seconds):
    """Color of an identified device `seconds` after the request: white once a second, None when it is over."""
    return None if not 0 <= seconds < 5 else 0xFFFFFF if seconds % 1 < .5 else 0


# Strips

def hanging(entry):
    """How many mm of a strip hang off the desk behind its end."""
    return max(0, entry["length"] - entry["laid"]) if entry.get("hangs") and "length" in entry and "laid" in entry else 0


def strip(device, entry):
    """A strip as the user has it: the Device, its outline and its middle line, both from its top left corner.

    `bends` are the distances from its start where it turns a right corner, negative for a left one. With "segments" and behind a "screen" the line
    goes through all of their points, also over the cable between them, and the outline is only the box around them.
    With "hangs" the lights keep the distance that they have on the typed length. Those behind the end hang there, so they are at the end.
    """
    if parts(entry):
        points = [point[:2] for part in parts(entry) for point in part["points"]]
        x, y = (max(abs(point[axis]) for point in points) + device.height / 2 for axis in (0, 1))  # around the middle, wherever that is
        leds = tuple(replace(led, points=tuple((a + x, b + y) for a, b, _ in where)) for led, (_, where) in zip(device.leds, raised(device, entry)))
        return (replace(device, width=2 * x, height=2 * y, leds=leds), [(0, 0), (2 * x, 0), (2 * x, 2 * y), (0, 2 * y)],
                [(a + x, b + y) for a, b in points])
    length, half = entry.get("laid", entry.get("length", device.width)), device.height / 2
    whole = length + hanging(entry)
    bends = tidy_bends(entry.get("bends", ()), length)
    starts, ways, line = [0, *map(abs, bends)], [(1, 0)], [(0, 0)]
    for bend in bends:
        x, y = ways[-1]
        ways.append((-y, x) if bend > 0 else (y, -x))
    for start, end, (x, y) in zip(starts, [*starts[1:], length], ways):
        line.append((line[-1][0] + x * (end - start), line[-1][1] + y * (end - start)))
    sides = [], []
    for i, (x, y) in enumerate(line):
        # The sides meet where both parts of a corner are half a strip away. An end has only one part.
        across = [(-b * half, a * half) for a, b in ways[max(0, i - 1):i + 1]]
        dx, dy = sum(a for a, _ in across), sum(b for _, b in across)
        sides[0].append((x - dx, y - dy))
        sides[1].insert(0, (x + dx, y + dy))
    outline = sides[0] + sides[1]
    left, top = min(x for x, _ in outline), min(y for _, y in outline)

    def bent(x, y):
        along, off = min(x * whole / device.width, length), y - half
        part = max(i for i, start in enumerate(starts) if start <= max(along, 0))
        (a, b), (from_x, from_y) = ways[part], line[part]
        return from_x + a * (along - starts[part]) - b * off - left, from_y + b * (along - starts[part]) + a * off - top
    leds = tuple(replace(led, points=tuple(bent(*point) for point in led.points)) for led in device.leds)
    outline, line = ([(x - left, y - top) for x, y in points] for points in (outline, line))
    width, height = max(x for x, _ in outline), max(y for _, y in outline)
    return replace(device, width=width, height=height, leds=leds), outline, line


def parts(entry):
    """The segments of a strip that has some, or that is behind a screen, with their points as seen from its place. [] for one in one piece."""
    return [segments.behind(entry["screen"])] if entry.get("screen") else entry.get("segments", [])


def lies_flat(entry):
    """Whether all of a strip in segments lies on the desk, like everything did before there were heights."""
    return bool(entry.get("segments")) and all(map(segments.flat, entry["segments"]))


def raised(device, entry, board=segments.BOARD):
    """[(where it shines, ((x, y, z), ...)) for each light] of a strip whose parts are at different heights: as seen from its place, before
    it is turned, and from the top of the desk. None for one that has one height, see room._on_desk(). `board`: how thick the top is."""
    if device.kind != "strip":
        return None
    if parts(entry):
        found = segments.lights(device, parts(entry), board, entry.get("length"))
        return [(part.get("aim", segments.AIMS[part["on"]]), where) for part, where in found]
    run = entry.get("run") or {}
    if not run.get("faces") or run["at"] != _where(entry):  # moved by hand it lies free
        return None
    made, found = strip(device, entry)[0], []
    length = entry.get("laid", entry.get("length", device.width))
    starts = [0, *map(abs, tidy_bends(entry.get("bends", ()), length))]
    first = round(entry["angle"] / 90) + (0 if run["clockwise"] else 2)  # its direction says which side of the desk it begins on
    for old, led in zip(device.leds, made.leds):
        points = []
        for (x, _), (a, b) in zip(old.points, led.points):
            passed = sum(start <= min(x * (length + hanging(entry)) / device.width, length) for start in starts) - 1
            side = segments.SIDES[(first + (passed if run["clockwise"] else -passed)) % 4]
            on = side if side in run["faces"] else "under"
            points.append((a - made.width / 2, b - made.height / 2, segments.height(on, board)))
        found.append((segments.AIMS[on], tuple(points)))
    return found


def shaped(device, entry):
    """The device with the size that its user measured: "length" and "bends" of a strip, "size" of anything else."""
    if device.kind == "strip":
        return strip(device, entry)[0] if "length" in entry or "laid" in entry or entry.get("bends") or parts(entry) else device
    if "size" not in entry:
        return device
    (width, height), x, y = entry["size"], entry["size"][0] / device.width, entry["size"][1] / device.height
    return replace(device, width=width, height=height,
                   leds=tuple(replace(led, points=tuple((a * x, b * y) for a, b in led.points)) for led in device.leds))


def around(now, device, length):
    """The entry values that lay a strip along the back of the desk and, if it is longer, around its corners."""
    wide, deep = now["width"] + device.height, now["depth"] + device.height  # its middle line, just outside the desk
    rest = max(0, (length - wide) / 2)  # what is left for each side
    bends = [rest, rest + wide] if rest else []
    if rest > deep:
        bends = [rest - deep, *bends, rest + wide + deep]
    low = deep / 2 + device.height / 2 if rest > deep else rest - deep / 2 if rest else (device.height - deep) / 2
    return {"x": 0, "y": round((low - (deep + device.height) / 2) / 2, 2), "angle": 180 if rest > deep else 270 if rest else 0,
            "length": round(length, 2), "bends": [round(b, 2) for b in bends]}


def beside(now, device, entry):
    """How many mm outside the edge of the desk fill() laid a strip around it, as others are there already. 0 for any other one."""
    if parts(entry):
        return 0
    for apart in range(BESIDE, BESIDE * len(now["devices"]) + 1, BESIDE):
        laid = around({**now, "width": now["width"] + 2 * apart, "depth": now["depth"] + 2 * apart}, device, entry.get("length", device.width))
        if len(_where(laid)) == len(_where(entry)) and max(abs(a - b) for a, b in zip(_where(laid), _where(entry))) < .05:
            return apart
    return 0


def along(now, device, length, what):
    """The same along one of EDGES: its middle is at the middle of the back. It stays there when the desk gets another size, see below."""
    line = Edge(now, device, what)
    entry = {"run": {"edge": what, "clockwise": True, "start": line.name((line.sides[0] - length) / 2)},
             **({"length": round(length, 2)} if length != device.width else {})}
    _lay(now, device, entry)
    return entry


# The two ends of a strip. One on an edge has "run" in its entry, and its place follows from that:
#   {"edge": one of EDGES, "clockwise": bool, "start": [one of CORNERS, mm], "end": the same, only if the user set it, "at": ...}
# With "under" there may be "faces": the sides of the desk, of segments.SIDES, where it is not below the desk but on the upright edge of its top. Empty: on
# none of them, as its user said. Not there: nobody has said it, see unsaid().
# and maybe "about": the length that locate.py measured, which says how many times it goes around if none was typed since.
# The mm are what a tape along the edge of the desk or the wall shows, clockwise from that corner, negative the other way.
# "length" is what the user typed and is only changed by typing. "laid" is there if both ends are set: the way from one to the
# other, over which the LEDs are spread, or, with "hangs", only as many as really lie there. "at" is the place that followed; if the entry has another one, somebody moved the
# strip by hand, so it has left the edge. A strip without "run" lies free, as "x", "y", "angle" and "bends" say.

class Edge:
    """The line that the middle of a strip follows around the desk or the room, in mm from the back left corner, clockwise."""
    def __init__(self, now, device, what, faces=()):
        x, y = now["width"] / 2, now["depth"] / 2
        self.walls = walls_of(now) if what == "room" else (-x, -y, x, y)
        self.turn = now.get("turn", 0) if what == "room" else 0
        left, back, right, front = self.walls
        usual = {"desk": 0, "under": UNDER + device.height, "room": device.height}[what] - device.height / 2
        self.inside = [-device.height / 2 if side in faces else usual for side in segments.SIDES]  # how far the line is inside each edge
        self.middle = (left + right) / 2, (back + front) / 2
        self.edges = (right - left, front - back) * 2
        self.sides = tuple(edge - self.inside[i - 1] - self.inside[(i + 1) % 4] for i, edge in enumerate(self.edges))
        self.around = sum(self.sides)

    def at(self, spot):
        """Where on the line [corner, mm] is. Outside the desk it reaches a little beyond each corner, and so may the mm."""
        ahead, left = spot[1] >= 0, abs(spot[1]) % (2 * sum(self.edges))
        side = (CORNERS.index(spot[0]) + ahead - 1) % 4
        while left > self.edges[side] + max(0, -self.inside[(side + (1 if ahead else -1)) % 4]):
            left, side = left - self.edges[side], (side + (1 if ahead else -1)) % 4
        at = left if ahead else self.edges[side] - left
        return sum(self.sides[:side]) + min(max(at - self.inside[side - 1], 0), self.sides[side])

    def side(self, at):
        """The number of the side and how far along it."""
        side, at = 0, at % self.around
        while side < 3 and at >= self.sides[side]:
            at, side = at - self.sides[side], side + 1
        return side, at

    def name(self, at):
        """[corner, mm] of a place on the line, from the nearer corner. Beyond a corner from the other one: mm before a corner
        would be on the side before it."""
        side, at = self.side(at)
        at += self.inside[side - 1]
        far = at < 0 or self.edges[side] / 2 < at <= self.edges[side]
        return [CORNERS[(side + far) % 4], round(at - far * self.edges[side], 2)]

    def point(self, at):
        return _turned(*self._point(at), self.turn)

    def _point(self, at):
        side, at = self.side(at)
        (left, back, right, front), (b, r, f, l) = self.walls, self.inside
        return ((left + l + at, back + b), (right - r, back + b + at), (right - r - at, front - f), (left + l, front - f - at))[side]

    def nearest(self, x, y):
        """The place on the line that is nearest to a point."""
        found, (x, y) = [], _turned(x, y, -self.turn)
        for side in range(4):
            start, (a, b) = sum(self.sides[:side]), ((1, 0), (0, 1), (-1, 0), (0, -1))[side]
            from_x, from_y = self._point(start)
            at = min(max((x - from_x) * a + (y - from_y) * b, 0), self.sides[side])
            found.append((math.dist((x, y), (from_x + a * at, from_y + b * at)), start + at))
        return min(found)[1] % self.around


def _edge(now, device, run):
    return Edge(now, device, run["edge"], run.get("faces", ()))


def _turned(x, y, angle):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return x * c - y * s, x * s + y * c


def _points(device, entry):
    """Where a strip starts, turns and ends, on the desk."""
    shape, _, line = strip(device, entry)
    return [tuple(at + by for at, by in zip((entry["x"], entry["y"]), _turned(x - shape.width / 2, y - shape.height / 2, entry["angle"]))) for x, y in line]


def _tips(device, entry):
    points = _points(device, entry)
    return [points[0], points[-1]]


def _corners(device, entry):
    """Its bends without those behind its end, where the length was typed smaller or the light says another one. strip() has it so too."""
    return tidy_bends(entry.get("bends", ()), entry.get("laid", entry.get("length", device.width)))


def _hold(device, entry, point, tip=0):
    """Move a strip so that its start, or its end with tip=1, is at this point."""
    old = _tips(device, entry)[tip]
    entry.update({key: round(entry[key] + new - was, 2) for key, new, was in zip("xy", point, old)})


def _lay(now, device, entry):
    """Put a strip where its "run" says."""
    run, line = entry["run"], _edge(now, device, entry["run"])
    start, way, laid = line.at(run["start"]), 1 if run["clockwise"] else -1, entry.get("length", device.width)
    entry.pop("laid", None)
    if "end" in run:  # it may go around more than once: as often as comes nearest to its length
        gap = (line.at(run["end"]) - start) * way % line.around
        laid = run.get("about", laid)
        rounds = min(round((laid - gap) / line.around), int((LENGTHS[1] - gap) / line.around))
        laid = max(1, gap + line.around * max(0 if gap else 1, rounds))
        laid = entry["laid"] = round(min(laid, LENGTHS[1]), 2)
    side, at = line.side(start)
    if way < 0 and at < .01:  # at a corner, it leaves along the side before
        side, at = (side + 3) % 4, line.sides[side - 1]
    elif way > 0 and line.sides[side] - at < .01:
        side, at = (side + 1) % 4, 0
    entry["angle"], bends, to = round(90 * side + (0 if way > 0 else 180) + line.turn, 2) % 360, [], line.sides[side] - at if way > 0 else at
    while round(to, 2) < laid and len(bends) < MOST["bends"]:
        bends.append(round(way * to, 2))
        side = (side + way) % 4
        to += line.sides[side]
    entry.update(x=0, y=0, bends=bends)
    _hold(device, entry, line.point(start))
    run["at"] = _where(entry)


def _where(entry):
    return [entry["x"], entry["y"], entry["angle"], *entry.get("bends", ())]


def _run(now, device, entry):
    """What an entry says about its edge, also of one that along() laid before that was saved. None if it lies free."""
    if "run" in entry:
        return entry["run"] if entry["run"]["at"] == _where(entry) else None
    if parts(entry):
        return None
    for what in EDGES:
        laid = along(now, device, entry.get("length", device.width), what)
        if len(_where(laid)) == len(_where(entry)) and max(abs(a - b) for a, b in zip(_where(laid), _where(entry))) < .05:
            return laid["run"]
    return None


def lay(now, device, entry, run):
    """Put a strip on an edge with all values of its "run" but "at"."""
    entry["run"] = run
    _lay(now, device, entry)


def set_faces(now, device, entry, faces):
    """Which sides of a strip along the desk are on the upright edge of its top. The others are below it."""
    entry["run"] = {**_run(now, device, entry), "edge": "under", "faces": [side for side in segments.SIDES if side in faces]}
    _lay(now, device, entry)


def unsaid(entry):
    """Whether a strip lies under the edge of the desk and nobody has said yet if a side of it is upright: version 0.1.0 could not ask."""
    run = entry.get("run") or {}
    return run.get("edge") == "under" and "faces" not in run and run["at"] == _where(entry)


def at_wall(entry):
    """Which of its lights a strip throws at a wall that is not behind a monitor, as places.lights_wall() says it. What it is like there is in
    entry["wall"]: [mm from the strip to the wall, its color], or nothing where nobody said it: then it is segments.WALL away and white."""
    run = entry.get("run") or {}
    if "screen" in entry:
        return ""
    if "place" in entry:
        return spots.lights_wall(entry["place"])
    if "segments" in entry:
        return "back" if any(part["on"] == "back" for part in entry["segments"]) else ""
    return "back" if run and run["at"] == _where(entry) and (run["edge"] == "desk" or "back" in run.get("faces", ())) else ""


def set_wall(now, device, entry, mm, color):
    """How far that wall is and which color it has."""
    if not entry.keys() & {"screen", "segments"} and (run := _run(now, device, entry)):  # also of one that nobody has moved yet
        entry["run"] = run
    entry["wall"] = [bounded(mm, segments.WALLS), color]


def ends(now, device, entry):
    """All about the ends of a strip, for the window. `now` is the arrangement, `entry` one of its devices after fill().

    "edge"            one of EDGES, or "" if it lies free. Then "clockwise" is None and the ends have no "corner" and "mm"
    "faces"           the sides where it is on the upright edge of the desk
    "start", "end"    {"x", "y"} on the desk, {"corner", "mm"} as above, and "set": whether the user fixed it. An end that
                      is not set lies where the length says
    "length"          as typed, or None. "laid" is the way from start to end that the LEDs are spread over
    "off"             laid - length: how many mm the ends and the typed length do not agree by. 0 if they do or nothing was typed
    "hangs"           how many mm hang off the desk behind its end. "off" is 0 then
    "overlap"         mm that lie on top of its own beginning, because it is longer than the way around"""
    run, tips = _run(now, device, entry), _tips(device, entry)
    typed, laid = entry.get("length"), entry.get("laid", entry.get("length", device.width))
    found = {"edge": "", "faces": [], "clockwise": None, "length": typed, "laid": laid, "off": round(laid - typed, 2) if typed and not hanging(entry) else 0, "hangs": round(hanging(entry), 2), "overlap": 0,
             "start": {"set": True}, "end": {"set": "laid" in entry}}
    if run:
        line = _edge(now, device, run)
        end = line.at(run["start"]) + laid * (1 if run["clockwise"] else -1)
        found.update(edge=run["edge"], faces=list(run.get("faces", ())), clockwise=run["clockwise"], overlap=round(max(0, laid - line.around), 2))
        for key, spot in (("start", run["start"]), ("end", run.get("end") or line.name(end))):
            found[key].update(corner=spot[0], mm=spot[1])
    for key, (x, y) in zip(("start", "end"), tips):
        found[key].update(x=round(x, 2), y=round(y, 2))
    return found


def _set(now, device, entry, key, at):
    """Bring one end somewhere: [corner, mm], or a point (x, y), of which a strip on an edge takes the nearest place there."""
    run = _run(now, device, entry)
    if run:
        line = _edge(now, device, run)
        entry["run"] = {**run, key: [at[0], round(at[1], 2)] if isinstance(at[0], str) else line.name(line.nearest(*at))}
        return _lay(now, device, entry)
    if isinstance(at[0], str):
        raise ValueError("Only a strip on an edge is measured from a corner")
    entry.pop("run", None)
    if key == "start" and "laid" not in entry:  # its end was not set, so all of it moves
        return _hold(device, entry, at)
    tips, first = _tips(device, entry), key == "start"
    kept, laid, bends = tips[first], entry.get("laid", entry.get("length", device.width)), _corners(device, entry)
    if "bends" in entry:
        entry["bends"] = bends
    if not bends:
        a, b = (at, kept) if first else (kept, at)
        entry["angle"], laid = round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), 2) % 360, math.dist(a, b)
    else:  # its corners stay, and the end slides along the straight part that it is on
        turns = 0 if first else sum(1 if bend > 0 else -1 for bend in bends)
        a, b = _turned(1, 0, entry["angle"] + 90 * turns)
        more = ((at[0] - tips[not first][0]) * a + (at[1] - tips[not first][1]) * b) * (-1 if first else 1)
        more = max(more, 1 - (abs(bends[0]) if first else laid - abs(bends[-1])))
        entry["bends"] = [round(math.copysign(abs(bend) + more, bend), 2) for bend in bends] if first else bends
        laid += more
    entry["laid"] = round(min(max(laid, 1), LENGTHS[1]), 2)
    _hold(device, entry, kept, tip=int(first))


def set_start(now, device, entry, at):
    """Set where a strip starts: [corner, mm] or a point (x, y). An end that was set stays where it is, else it follows. Changes `entry`."""
    _set(now, device, entry, "start", at)


def set_end(now, device, entry, at):
    """The same for its end. None: it is not known any more, and lies where the length says."""
    if at is not None:
        return _set(now, device, entry, "end", at)
    run, start = _run(now, device, entry), _tips(device, entry)[0]
    if run:
        entry["run"] = {key: value for key, value in run.items() if key != "end"}
        return _lay(now, device, entry)
    entry.pop("laid", None)
    entry["bends"] = _corners(device, entry)
    _hold(device, entry, start)


def set_length(now, device, entry, length):
    """The length as typed. Its start stays where it is, and so does an end that was set: ends() says if they disagree.
    None: not known, so it is what the light says or what lies between the ends."""
    run, start = _run(now, device, entry), _tips(device, entry)[0]
    entry.pop("length", None)
    if length is not None:
        entry["length"] = bounded(length, LENGTHS)
    if run:
        entry["run"] = {key: value for key, value in run.items() if key != "about"}
        return _lay(now, device, entry)
    entry["bends"] = _corners(device, entry)
    _hold(device, entry, start)


def turn_round(now, device, entry):
    """From the same start the other way around the edge. A free strip turns around its start."""
    run, start = _run(now, device, entry), _tips(device, entry)[0]
    if run:
        entry["run"] = {**run, "clockwise": not run["clockwise"]}
        return _lay(now, device, entry)
    entry["angle"] = round(entry["angle"] + 180, 2) % 360
    _hold(device, entry, start)


def swap_ends(now, device, entry):
    """It lies where it lies, but starts at its other end."""
    was = ends(now, device, entry)
    if was["edge"]:
        start, end = ([was[key]["corner"], was[key]["mm"]] for key in ("start", "end"))
        run = {**_run(now, device, entry), "clockwise": not was["clockwise"], "start": end}
        entry["run"] = {**run, "end": start} if "end" in run else run
        return _lay(now, device, entry)
    bends = _corners(device, entry)
    turns = sum(1 if bend > 0 else -1 for bend in bends)
    entry["bends"] = [round(math.copysign(was["laid"] - abs(bend), -bend), 2) for bend in reversed(bends)]
    entry["angle"] = round(entry["angle"] + 180 + 90 * turns, 2) % 360
    _hold(device, entry, (was["end"]["x"], was["end"]["y"]))


def way(now, device, entry):
    """The corners in the order the strip passes them: {"corner": one of CORNERS, "" for a free strip, "mm": how far from its
    start, "right": whether it turns right there, "x", "y"}. A strip that goes around more than once passes some again."""
    run, bends = _run(now, device, entry), _corners(device, entry)
    line = _edge(now, device, run) if run else None
    places = {corner: line.point(sum(line.sides[:i])) for i, corner in enumerate(CORNERS)} if run else {"": (0, 0)}
    return [{"corner": min(places, key=lambda name: math.dist(places[name], (x, y))), "mm": abs(bend), "right": bend > 0, "x": round(x, 2), "y": round(y, 2)}
            for bend, (x, y) in zip(bends, _points(device, entry)[1:])]


def start_at(now, device, entry, number):
    """Start at the corner with this place in way(), from 0. The rest of the way stays: a free strip leaves out what was before it."""
    at = way(now, device, entry)[number]
    if at["corner"]:
        return set_start(now, device, entry, [at["corner"], 0])
    bends = _corners(device, entry)
    entry["angle"] = round(entry["angle"] + 90 * sum(1 if bend > 0 else -1 for bend in bends[:number + 1]), 2) % 360
    entry["bends"] = [round(math.copysign(abs(bend) - at["mm"], bend), 2) for bend in bends[number + 1:]]
    if "laid" in entry:  # its end was set and stays
        entry["laid"] = round(entry["laid"] - at["mm"], 2)
    _hold(device, entry, (at["x"], at["y"]))


def reorder(now, device, entry, row, to):
    """Move a row of the list [start, corners as in way(), end] to another place in it. Returns whether that changed the way.

    On an edge only the ways around it exist. The first corner says where it starts and the others which way round, whichever
    of the two comes nearer. The start moved below a corner is at this corner, and so is the end moved above one.
    A free strip goes its parts in the new order, each with the turn at its end. Its start or end moved swaps both."""
    run, passed = _run(now, device, entry), way(now, device, entry)
    end = len(passed) + 1
    if row == to or not run and not passed or not (0 <= row <= end and 0 <= to <= end):
        return False
    if row in (0, end):
        if not run:
            swap_ends(now, device, entry)
        elif not passed:
            return False
        else:
            at = passed[min(max(to, 1), end - 1) - 1]
            if row:
                entry["run"] = {**run, "end": [at["corner"], 0], "about": at["mm"]}  # it may pass this corner more than once
                _lay(now, device, entry)
            else:
                set_start(now, device, entry, [at["corner"], 0])
        return True
    to = min(max(to, 1), end - 1)
    if row == to:
        return False
    if not run:
        start, bends = _tips(device, entry)[0], _corners(device, entry)
        parts = [(abs(bend) - (abs(bends[i - 1]) if i else 0), bend) for i, bend in enumerate(bends)]
        parts.insert(to - 1, parts.pop(row - 1))
        at, entry["bends"] = 0, []
        for long, turn in parts:
            at += long
            entry["bends"].append(round(math.copysign(at, turn), 2))
        _hold(device, entry, start)
        return True
    order = [at["corner"] for at in passed]
    first = order[0]
    order.insert(to - 1, order.pop(row - 1))
    order = list(dict.fromkeys(order))
    order += [corner for corner in CORNERS if corner not in order]
    here = CORNERS.index(order[0])

    def far(clockwise):
        around = [CORNERS[(here + (i if clockwise else -i)) % 4] for i in range(4)]
        return sum(abs(order.index(corner) - i) for i, corner in enumerate(around)), clockwise != run["clockwise"]
    clockwise = min((True, False), key=far)
    if order[0] == first and clockwise == run["clockwise"]:
        return False
    entry["run"] = {**run, "clockwise": clockwise, "start": [order[0], 0]}
    _lay(now, device, entry)
    return True


# In several segments or behind a screen, see segments.py

# What an entry says about its way. "place" is the ready-made one that it is, see places.py, "at" the [x, y, angle] that this gave, and "in" the
# [x, y, z, angle] of the desk in the room when it was laid: it is in the room and not on the desk, so room.follow() keeps it there.
WAY = "run", "bends", "laid", "hangs", "segments", "screen", "place", "at", "in"

def parted(now, device, entry):
    """The segments of a strip, with their points as seen from the middle of the desk. One in one piece is divided at its corners,
    and its lights stay where they are: each side of the desk that it runs along is another surface."""
    if parts(entry):
        return [{**part, "points": [[*_out(entry, point), *point[2:]] for point in part["points"]]} for part in parts(entry)]
    run, found = _run(now, device, entry) or {"edge": ""}, []
    points = _points(device, entry)
    for a, b in zip(points, points[1:]):
        line = _edge(now, device, run) if run["edge"] in ("desk", "under") else None
        side = line and segments.SIDES[line.side(line.nearest((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))[0]]
        found.append({"points": [list(a), list(b)], "on": side if run["edge"] == "desk" or side in run.get("faces", ()) else {"under": "under", "room": "free"}.get(run["edge"], "top")})
    return found


def _out(entry, point):
    x, y = _turned(*point[:2], entry["angle"])
    return entry["x"] + x, entry["y"] + y


def part(entry, laid):
    """Lay a strip in these segments, with points as parted() gives them. Its angle stays, and its place is the middle of the box around them. Its length
    is what its user said, however long they are: see fits(). None: it is in one piece again, straight, and still has to be laid somewhere."""
    for key in WAY[:-1] if laid else WAY:  # it stays in the room where it is
        entry.pop(key, None)
    if not laid:
        return
    turned = [[_turned(*point[:2], -entry["angle"]) for point in one["points"]] for one in laid]
    x, y = ((min(axis) + max(axis)) / 2 for axis in zip(*(point for one in turned for point in one)))
    entry["x"], entry["y"] = (round(at, 2) for at in _turned(x, y, entry["angle"]))
    entry["segments"] = [{**one, "points": [[round(a - x, 2), round(b - y, 2), *(round(z, 2) for z in point[2:])] for (a, b), point in zip(own, one["points"])]}
                         for own, one in zip(turned, laid)]


def behind_screen(now, device, inches=27, shape=(16, 9), size=None, x=0, y=None, z=110, angle=0, inset=20, corner="bottom right", clockwise=False, sides=4, wall=segments.WALL, wall_color=segments.WHITE, length=None, on=None):
    """The entry values that lay a strip behind a monitor, along its edges, shining to the wall: put them in place of what the entry said
    about its way with take_way(). Left, right and clockwise are as seen by who sits in front of it.

    inches, shape    the diagonal of the picture and its shape, or `size`: its width and height in mm
    x, y, angle      where the back of the monitor is, as for any device. Without y 100 mm from the back of the desk
    z                mm from the top of the desk to the lower edge of the picture
    inset            mm from the edges of the picture to the middle of the strip
    corner           where it starts, one of segments.CORNERS. From there it goes along so many `sides`, 1 to 4: bottom right,
                     not clockwise and 4 is up, left, down and right, back to where it began
    wall             mm from the strip to the wall that it lights, 10 to 1000. Saved as entry["screen"]["wall"], 70 where nobody said
    wall_color       of that wall, 0xRRGGBB as a number. Saved as entry["screen"]["wall_color"], 0xFFFFFF (white) where nobody said
    length           of the strip, if it is known: what is longer than the way is at its end. Else the lights are spread over all of the way
    on               the id of a monitor in the room that it belongs to: then it goes where that one goes, see room.follow()"""
    screen = {"size": list(size or segments.screen(inches, *shape)), "z": z, "inset": inset, "corner": corner, "clockwise": clockwise, "sides": sides, "wall": wall, "wall_color": wall_color, **({"on": on} if on else {})}
    return {"x": x, "y": round(-now["depth"] / 2 + 100, 2) if y is None else y, "angle": angle, "screen": _screen(screen)[0], **({"length": bounded(length, LENGTHS)} if length else {})}


def kind_of(entry):
    """How a strip lies: "screen" behind a monitor, "place" at a ready-made place, "segments", or "" in one piece."""
    return next((key for key in ("screen", "place", "segments") if key in entry), "")


def key_of(entry):
    """At which of places.NAMES a strip lies, or "". Of one that nobody has moved yet ends() knows it."""
    if "place" in entry:
        return entry["place"]["kind"]
    run = entry.get("run") or {"edge": ""}
    return "screen" if "screen" in entry else "faces" if run.get("faces") == ["back"] else {"room": "walls"}.get(run["edge"], run["edge"])


def remember(old, entry):
    """`entry` lies in another way than `old`, the same strip before: "past" keeps what was said about each place that it left, {one of places.NAMES: way_of()},
    for when it comes back there. The wall that it lit behind a monitor is the one that it lights now, as far as its user says nothing else."""
    for key in ("past", "wall"):
        if key in old and key not in entry:
            entry[key] = copy.deepcopy(old[key])
    key = key_of(old)
    if key and key != key_of(entry):
        entry["past"] = {**entry.get("past", {}), key: {name: value for name, value in way_of(old).items() if name != "length"}}
        if "screen" in old:
            entry["wall"] = [old["screen"]["wall"], old["screen"]["wall_color"]]


def way_of(entry):
    """How a strip lies, to lay another one the same way with take_place()."""
    return copy.deepcopy({key: entry[key] for key in ("x", "y", "angle", "length", *WAY) if key in entry})


def take_place(now, device, entry, values):
    """Lay a strip like the one that way_of() was asked about, however long that one was. How many lights are on a segment holds only for a strip with as many."""
    values = copy.deepcopy({key: value for key, value in values.items() if key != "length"})
    count = sum(part.get("lights", 0) for part in values.get("segments", ()))
    for part in values.get("segments", ()) if count > len(device.leds) else ():
        part.pop("lights", None)
    take_way(entry, values)
    if "run" in entry:
        _lay(now, device, entry)


def measured(entry):
    """How long a strip looks, as far as its entry says: as typed, or as the way that its lights are spread over. Else None. It has that length only if it was typed."""
    return entry.get("length") or (fits(entry)["way"] if parts(entry) else None)


def fits(entry):
    """How long the way of a strip in segments or behind a screen is, and whether it fits: {"way": mm, "off": how many mm the way is longer than the typed
    length, "end": where its last mm is, (x, y, z) as in segments.line()}. A strip that is longer has the rest at its end."""
    ways = [segments.line(part) for part in parts(entry)]
    long = [sum(math.dist(a, b) for a, b in zip(way, way[1:])) for way in ways]
    whole = sum(long)
    left, k = min(entry.get("length", whole), whole), 0
    while k < len(ways) - 1 and left > long[k]:
        left, k = left - long[k], k + 1
    return {"way": round(whole, 2), "off": round(whole - entry.get("length", whole), 2), "end": tuple(round(at, 2) for at in segments.along(ways[k], left / long[k] if long[k] else 1))}


def around_screen(entry):
    """fits() of a strip behind a screen, with "end" as (mm right of the middle of the screen, mm above the desk)."""
    found = fits(entry)
    return {**found, "end": found["end"][::2]}


def take_way(entry, values):
    """Give an entry another way, as behind_screen() and along() give it. What it said about the old one goes. A length that it has stays: how long
    a strip is and how many lights it has does not depend on where it lies."""
    for key in WAY:
        entry.pop(key, None)
    entry.update({key: value for key, value in values.items() if key != "length" or key not in entry})


# Places

def reach(device, angle):
    """Half the width and depth of the upright box around a turned device."""
    c, s = abs(math.cos(math.radians(angle))), abs(math.sin(math.radians(angle)))
    return (device.width * c + device.height * s) / 2, (device.width * s + device.height * c) / 2


def settle(now, device, x, y, angle, walls=None):
    """The nearest place between the walls, so that nothing can get lost."""
    turn = 0 if walls else now.get("turn", 0)
    walls, result = walls or walls_of(now), []
    for at, half, low, high in zip(_turned(x, y, -turn) if turn else (x, y), reach(device, angle - turn), walls, walls[2:]):
        ends = sorted((low + half, high - half))  # something larger than all this must cover it
        result.append(bounded(at, (max(ends[0], low), min(ends[1], high))))
    if turn:
        result = [round(at, 2) for at in _turned(*result, turn)]
    return {"x": result[0], "y": result[1], "angle": round(angle, 2) % 360}


def fill(now, devices):
    """Give new devices a free spot and keep the others near the desk. Unplugged ones are left alone."""
    known = {device.id: device for device in devices}
    for e in now["devices"]:
        if e["id"] in known:
            if "run" in e and known[e["id"]].kind == "strip" and e["run"]["at"] == _where(e):
                _lay(now, known[e["id"]], e)
                continue
            e.pop("run", None)  # moved by hand
            e.update(settle(now, shaped(known[e["id"]], e), e["x"], e["y"], e["angle"]))
    placed = {e["id"] for e in now["devices"]}
    order = {"mousepad": 0, "keyboard": 1}
    for device in sorted(known.values(), key=lambda d: (order.get(d.kind, 2), d.id)):
        if device.id not in placed:
            beside = 2 * BESIDE * sum(known[e["id"]].kind == "strip" and bool(e.get("bends")) for e in now["devices"] if e["id"] in known)  # each around those that are there, so that all can be seen
            spot = around({**now, "width": now["width"] + beside, "depth": now["depth"] + beside}, device, device.width) if device.kind == "strip" and device.width > now["width"] else (
                _free_spot(now, known, device))
            now["devices"].insert(0 if device.kind == "mousepad" else len(now["devices"]),
                                  {"id": device.id, **spot, "on": True})


def boxes(now, known, skip=()):
    """(device, x, y, half width, half depth) of every connected device."""
    return [(known[e["id"]], e["x"], e["y"], *reach(shaped(known[e["id"]], e), e["angle"])) for e in now["devices"]
            if e["id"] in known and e["id"] not in skip]


def _usual(device, now):
    """Where such a device usually stands: the mousepad in front of the user, the laptop behind it."""
    side, back, pad = now["width"] / 2, -now["depth"] / 2, now["depth"] / 2 - 170
    behind = 0, back + device.height / 2 + 15
    return {"1532:0287": (-140, pad - 40), "1038:113a": behind, "1038:1146": (0, back + 8)}.get(device.id) or {
        "keyboard": (-140, pad - 40), "mousepad": (0, pad), "mouse": (260, pad), "laptop": behind,
        "strip": (0, back - device.height / 2), "headset": (side, back)}.get(device.kind, (-side, back))


def _free_spot(now, known, device):
    def layer(d):  # things stand on a mousepad, and strips run behind or under things
        return d.kind if d.kind in ("mousepad", "strip") else ""
    x, y = _usual(device, now)
    across, down = reach(device, 0)
    others = [box[1:] for box in boxes(now, known) if layer(box[0]) == layer(device)]
    columns, rows = {x}, {y}
    for box_x, box_y, w, h in others:
        columns |= {box_x - w - across - GAP, box_x, box_x + w + across + GAP}
        rows |= {box_y - h - down - GAP, box_y, box_y + h + down + GAP}
    desk = walls_of({**now, "room": None}, device.height if device.kind == "strip" else 0)
    spots = [settle(now, device, a, b, 0, desk) for a in columns for b in rows]

    def cost(spot):
        overlap = sum(max(0, w + across - abs(spot["x"] - a)) * max(0, h + down - abs(spot["y"] - b))
                      for a, b, w, h in others)
        return overlap, math.hypot(spot["x"] - x, spot["y"] - y), spot["x"], spot["y"]
    return min(spots, key=cost)


def snapped(now, known, name, x, y, distance, skip=()):
    """Pull a device to edges and centers of the others and of the desk. Returns x, y and the lines it met."""
    entry = next(e for e in now["devices"] if e["id"] == name)
    own = reach(shaped(known[name], entry), entry["angle"])
    others = [(0, 0, now["width"] / 2, now["depth"] / 2), *(box[1:] for box in boxes(now, known, {name, *skip}))]
    if "room" in now and not now.get("turn"):  # aslant ones have no line to pull along
        left, back, right, front = now["room"]
        others.append(((left + right) / 2, (back + front) / 2, (right - left) / 2, (front - back) / 2))
    result, lines = [], []
    for axis, at in enumerate((x, y)):
        pulls = [(box[axis] - at, box[axis]) for box in others]
        pulls += [(edge - at + end * own[axis], edge) for box in others for edge in
                  (box[axis] - box[axis + 2], box[axis] + box[axis + 2]) for end in (-1, 1)]
        pull, line = min(pulls, key=lambda p: abs(p[0]))
        if abs(pull) <= distance:
            at += pull
            lines.append((axis, line))
        result.append(at)
    return (*result, lines)
