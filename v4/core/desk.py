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
MOST = {"arrangements": 50, "devices": 100, "bends": 20}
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
    for key, ends in {"length": LENGTHS, **UPRIGHT}.items():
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
    return entry, fine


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

def strip(device, entry):
    """A strip as the user has it: the Device, its outline and its middle line, both from its top left corner.

    `bends` are the distances from its start where it turns a right corner, negative for a left one.
    """
    length, half = entry.get("length", device.width), device.height / 2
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
        along, off = x * length / device.width, y - half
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
        return strip(device, entry)[0] if "length" in entry or entry.get("bends") else device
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
    """The same for a strip outside the edge of the desk ("desk"), below the desk ("under") or inside the walls ("room")."""
    x, y = now["width"] / 2, now["depth"] / 2
    left, back, right, front = walls_of(now) if what == "room" else (-x, -y, x, y)
    inset = {"desk": 0, "under": UNDER + device.height, "room": device.height}[what]  # around() lays it outside
    spot = around({"width": right - left - 2 * inset, "depth": front - back - 2 * inset}, device, length)
    return {**spot, "x": round(spot["x"] + (left + right) / 2, 2), "y": round(spot["y"] + (back + front) / 2, 2)}


# Places

def reach(device, angle):
    """Half the width and depth of the upright box around a turned device."""
    c, s = abs(math.cos(math.radians(angle))), abs(math.sin(math.radians(angle)))
    return (device.width * c + device.height * s) / 2, (device.width * s + device.height * c) / 2


def settle(now, device, x, y, angle, walls=None):
    """The nearest place between the walls, so that nothing can get lost."""
    walls, result = walls or walls_of(now), []
    for at, half, low, high in zip((x, y), reach(device, angle), walls, walls[2:]):
        ends = sorted((low + half, high - half))  # something larger than all this must cover it
        result.append(bounded(at, (max(ends[0], low), min(ends[1], high))))
    return {"x": result[0], "y": result[1], "angle": round(angle, 2) % 360}


def fill(now, devices):
    """Give new devices a free spot and keep the others near the desk. Unplugged ones are left alone."""
    known = {device.id: device for device in devices}
    for e in now["devices"]:
        if e["id"] in known:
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
    if "room" in now:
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
