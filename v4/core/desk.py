"""Where the user's devices stand, how that is saved and checked, and where new ones go.

Used by the service, which lights the devices, and by the page that arranges them. Positions are those
of scene.py: millimetres from the middle of the desk, x right, y toward the user.
"""
import copy
import math
from dataclasses import replace

from . import scene

GAP = 10     # mm left between a new device and its neighbors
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
MOST = {"arrangements": 50, "devices": 100, "bends": 120}  # a strip of 20 m around the smallest desk has 113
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
    return entry, fine


def _good_run(run):
    def spot(value):
        return isinstance(value, list) and len(value) == 2 and isinstance(value[0], str) and value[0] in CORNERS and number(value[1])
    return (isinstance(run, dict) and {"edge", "clockwise", "start", "at"} <= set(run) <= {"edge", "clockwise", "start", "at", "end", "about"}
            and isinstance(run["edge"], str) and run["edge"] in EDGES and type(run["clockwise"]) is bool and spot(run["start"])
            and ("end" not in run or spot(run["end"])) and number(run.get("about", 0))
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


# What the service needs

def size(data):
    """Width and depth of the desk now in use, in mm. Its middle is (0, 0)."""
    now = data["arrangements"][data["current"]]
    return now["width"], now["depth"]


def walls_of(now, margin=ROOM):
    """Left, back, right and front end of where things may stand, in mm from the middle of the desk."""
    x, y = now["width"] / 2 + margin, now["depth"] / 2 + margin
    return now.get("room") or [-x, -y, x, y]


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

    `bends` are the distances from its start where it turns a right corner, negative for a left one.
    With "hangs" the lights keep the distance that they have on the typed length. Those behind the end hang there, so they are at the end.
    """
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


def shaped(device, entry):
    """The device with the size that its user measured: "length" and "bends" of a strip, "size" of anything else."""
    if device.kind == "strip":
        return strip(device, entry)[0] if "length" in entry or "laid" in entry or entry.get("bends") else device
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


def along(now, device, length, what):
    """The same along one of EDGES: its middle is at the middle of the back. It stays there when the desk gets another size, see below."""
    line = Edge(now, device, what)
    entry = {"run": {"edge": what, "clockwise": True, "start": line.name((line.sides[0] - length) / 2)},
             **({"length": round(length, 2)} if length != device.width else {})}
    _lay(now, device, entry)
    return entry


# The two ends of a strip. One on an edge has "run" in its entry, and its place follows from that:
#   {"edge": one of EDGES, "clockwise": bool, "start": [one of CORNERS, mm], "end": the same, only if the user set it, "at": ...}
# and maybe "about": the length that locate.py measured, which says how many times it goes around if none was typed since.
# The mm are what a tape along the edge of the desk or the wall shows, clockwise from that corner, negative the other way.
# "length" is what the user typed and is only changed by typing. "laid" is there if both ends are set: the way from one to the
# other, over which the LEDs are spread, or, with "hangs", only as many as really lie there. "at" is the place that followed; if the entry has another one, somebody moved the
# strip by hand, so it has left the edge. A strip without "run" lies free, as "x", "y", "angle" and "bends" say.

class Edge:
    """The line that the middle of a strip follows around the desk or the room, in mm from the back left corner, clockwise."""
    def __init__(self, now, device, what):
        x, y = now["width"] / 2, now["depth"] / 2
        self.walls = walls_of(now) if what == "room" else (-x, -y, x, y)
        self.turn = now.get("turn", 0) if what == "room" else 0
        left, back, right, front = self.walls
        self.inside = {"desk": 0, "under": UNDER + device.height, "room": device.height}[what] - device.height / 2
        self.middle = (left + right) / 2, (back + front) / 2
        self.edges = (right - left, front - back) * 2
        self.sides = tuple(edge - 2 * self.inside for edge in self.edges)
        self.around = sum(self.sides)

    def at(self, spot):
        """Where on the line [corner, mm] is. Outside the desk it reaches a little beyond each corner, and so may the mm."""
        ahead, left = spot[1] >= 0, abs(spot[1]) % (2 * sum(self.edges))
        side = (CORNERS.index(spot[0]) + ahead - 1) % 4
        while left > self.edges[side] + max(0, -self.inside):
            left, side = left - self.edges[side], (side + (1 if ahead else -1)) % 4
        at = left if ahead else self.edges[side] - left
        return sum(self.sides[:side]) + min(max(at - self.inside, 0), self.sides[side])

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
        at += self.inside
        far = at < 0 or self.edges[side] / 2 < at <= self.edges[side]
        return [CORNERS[(side + far) % 4], round(at - far * self.edges[side], 2)]

    def point(self, at):
        return _turned(*self._point(at), self.turn)

    def _point(self, at):
        side, at = self.side(at)
        (left, back, right, front), i = self.walls, self.inside
        return ((left + i + at, back + i), (right - i, back + i + at), (right - i - at, front - i), (left + i, front - i - at))[side]

    def nearest(self, x, y):
        """The place on the line that is nearest to a point."""
        found, (x, y) = [], _turned(x, y, -self.turn)
        for side in range(4):
            start, (a, b) = sum(self.sides[:side]), ((1, 0), (0, 1), (-1, 0), (0, -1))[side]
            from_x, from_y = self._point(start)
            at = min(max((x - from_x) * a + (y - from_y) * b, 0), self.sides[side])
            found.append((math.dist((x, y), (from_x + a * at, from_y + b * at)), start + at))
        return min(found)[1] % self.around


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
    run, line = entry["run"], Edge(now, device, entry["run"]["edge"])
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
    for what in EDGES:
        laid = along(now, device, entry.get("length", device.width), what)
        if len(_where(laid)) == len(_where(entry)) and max(abs(a - b) for a, b in zip(_where(laid), _where(entry))) < .05:
            return laid["run"]
    return None


def lay(now, device, entry, run):
    """Put a strip on an edge with all values of its "run" but "at"."""
    entry["run"] = run
    _lay(now, device, entry)


def ends(now, device, entry):
    """All about the ends of a strip, for the window. `now` is the arrangement, `entry` one of its devices after fill().

    "edge"            one of EDGES, or "" if it lies free. Then "clockwise" is None and the ends have no "corner" and "mm"
    "start", "end"    {"x", "y"} on the desk, {"corner", "mm"} as above, and "set": whether the user fixed it. An end that
                      is not set lies where the length says
    "length"          as typed, or None. "laid" is the way from start to end that the LEDs are spread over
    "off"             laid - length: how many mm the ends and the typed length do not agree by. 0 if they do or nothing was typed
    "hangs"           how many mm hang off the desk behind its end. "off" is 0 then
    "overlap"         mm that lie on top of its own beginning, because it is longer than the way around"""
    run, tips = _run(now, device, entry), _tips(device, entry)
    typed, laid = entry.get("length"), entry.get("laid", entry.get("length", device.width))
    found = {"edge": "", "clockwise": None, "length": typed, "laid": laid, "off": round(laid - typed, 2) if typed and not hanging(entry) else 0, "hangs": round(hanging(entry), 2), "overlap": 0,
             "start": {"set": True}, "end": {"set": "laid" in entry}}
    if run:
        line = Edge(now, device, run["edge"])
        end = line.at(run["start"]) + laid * (1 if run["clockwise"] else -1)
        found.update(edge=run["edge"], clockwise=run["clockwise"], overlap=round(max(0, laid - line.around), 2))
        for key, spot in (("start", run["start"]), ("end", run.get("end") or line.name(end))):
            found[key].update(corner=spot[0], mm=spot[1])
    for key, (x, y) in zip(("start", "end"), tips):
        found[key].update(x=round(x, 2), y=round(y, 2))
    return found


def _set(now, device, entry, key, at):
    """Bring one end somewhere: [corner, mm], or a point (x, y), of which a strip on an edge takes the nearest place there."""
    run = _run(now, device, entry)
    if run:
        line = Edge(now, device, run["edge"])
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
    line = Edge(now, device, run["edge"]) if run else None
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
            spot = around(now, device, device.width) if device.kind == "strip" and device.width > now["width"] else (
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
