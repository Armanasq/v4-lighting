"""Regions: parts of the desk or of the room, in mm, that layers of a look can be limited to. The "regions" of looks.json.

{"Keyboard zone": {"on": "desk", "shape": "polygon", "x": 0, "y": 60, "width": 720, "depth": 340, "angle": 0,
                   "points": [[-360, -170], [360, -170], [300, 170], [-360, 170]], "color": 16769177, "shown": true},
 "Wall wash":     {"on": "room", "shape": "box", "x": 0, "y": -1600, "z": 1000, "width": 2400, "depth": 300, "height": 800, "angle": 0}}

  on       "desk": x and y from the middle of the desk, so it goes where the desk goes; for what is on, at or just below the desk.
           "room": x and y from the middle of the room, z from the floor to its lower side
  shape    "box", "ellipse" (of a room: a cylinder) or "polygon", whose "points" are measured from its x and y
  angle    degrees clockwise as seen from above, around its x and y
  color    how the window draws it, and "shown" whether it does. Neither changes a light

A layer names it in "lights", {"region": "Keyboard zone"}, next to devices, keys and groups. Which lights lie in it follows from
where they stand, so it is right again after something moved. It masks an effect, it doesn't squeeze it: a wave goes on through
the whole desk, and the region is a window onto it. Where regions overlap, the order of the layers and their blend decide.
There is no second priority: two orders could contradict each other.

A light is what its device can light by itself, a key, 50 mm of a strip or a whole mousepad. It can't be half on, so it belongs
to a region if at least half of it lies there.
"""
import math

from . import ambient, desk, room, scene

SHAPES = "box", "ellipse", "polygon"
MOST = 100, 1000        # regions, and points of one
SIZES = 5, 20000        # mm, of a side
LEVEL = -300, 500       # mm from the top of the desk: what a region of the desk takes in
USUAL = {"x": 0., "y": 0., "z": 0., "angle": 0., "width": 400., "depth": 200., "height": 500.}
MESH = {"desk": (50, 10, 500), "room": (500, 100, 2000)}  # mm between two nodes: usual, least, most


def _within(value, limits):
    return desk.number(value) and limits[0] <= value <= limits[1]


def valid(raw, _=""):
    """The region to keep. Raises ValueError."""
    if not isinstance(raw, dict) or raw.get("on") not in ("desk", "room") or raw.get("shape") not in SHAPES:
        raise ValueError
    found = {**raw, "color": raw.get("color", 0x35D6D0), "shown": raw.get("shown", True)}
    for key, usual in USUAL.items():
        if raw["on"] == "desk" and key in ("z", "height"):
            found.pop(key, None)
            continue
        if raw["shape"] == "polygon" and key in ("width", "depth"):
            continue  # follow from its points, also where these lie in one line
        found[key] = value = raw.get(key, usual)
        if not _within(value, SIZES if key in ("width", "depth", "height") else (-SIZES[1], SIZES[1])):
            raise ValueError
    found["angle"] %= 360
    if type(found["color"]) is not int or not 0 <= found["color"] <= 0xFFFFFF or type(found["shown"]) is not bool:
        raise ValueError
    if raw["shape"] == "polygon":
        points = raw.get("points")
        if not isinstance(points, list) or not 3 <= len(points) <= MOST[1] or not all(
                isinstance(p, list) and len(p) == 2 and all(_within(v, (-SIZES[1], SIZES[1])) for v in p) for p in points):
            raise ValueError
        for key, values in zip(("width", "depth"), zip(*points)):
            found[key] = round(max(values) - min(values), 2)
    return found


def holds(region, x, y, z=0.):
    """Whether a point lies in it, in mm as the region itself is measured."""
    x, y = room.turned(x - region["x"], y - region["y"], -region["angle"])
    low, high = LEVEL if region["on"] == "desk" else (region["z"], region["z"] + region["height"])
    if not low <= z <= high:
        return False
    if region["shape"] == "polygon":
        points, odd = region["points"], False
        for (a, b), (c, d) in zip(points, points[1:] + points[:1]):
            if (b > y) != (d > y) and x < a + (y - b) / (d - b) * (c - a):
                odd = not odd
        return odd
    x, y = 2 * x / region["width"], 2 * y / region["depth"]
    return math.hypot(x, y) <= 1 if region["shape"] == "ellipse" else max(abs(x), abs(y)) <= 1


def standing(places, lifted):
    """{device id: [(row, column, [(x, y, z), ...] of the light, from the middle of the desk's top), ...]}. `places` as from
    desk.places() and `lifted` as from room.lifted()."""
    found = {}
    for name, (device, place) in places.items():
        where = lifted.get(name) or [points for _, points in scene.on_desk(device, place)]
        found[name] = [(led.row, led.column, [(*point, 0.)[:3] for point in points]) for led, points in zip(device.leds, where)]
    return found


def in_room(data, point):
    """A point measured from the desk, as measured from the middle of the room's floor. Without a desk in the room both are the same."""
    x0, y0, z0, angle = room.desk_at(data) or (0., 0., 0., 0.)
    x, y = room.turned(*point[:2], angle)
    return x0 + x, y0 + y, z0 + point[2]


PLACES = {"behind": "Behind the monitor", "desk": "Round the desk", "gear": "Keyboard, mouse and the like", "room": "In the room", "facing": "In front of you"}
AWAY, HIGH = 150, 900  # mm beside the desk or above it from which a light belongs to the room


def places(data, where, strips):
    """What stands where, for looks that give each place another part: {name in PLACES: [{"device", "cells"}, ...]}. Each light is in one of the first four, and
    "facing" are those that shine at who sits there: behind the monitor, by way of the wall, and those of the room that are above the desk and before its
    front edge. Without anything behind a monitor what is round the desk takes that part, and else all there is: a look for the monitor is never dark.
    `strips`: the ids of those devices that are strips."""
    stands, (width, depth), found = ambient.stands(data), desk.size(data["desk"]), {}
    for device, leds in where.items():
        for row, column, points in leds:
            x, y, z = (sum(point[i] for point in points) / len(points) for i in range(3))
            back = device != scene.NET and any(stand.light == device or stand.backs(points) for stand in stands)
            far = abs(x) > width / 2 + AWAY or abs(y) > depth / 2 + AWAY or z > HIGH
            place = "behind" if back else "room" if far else "desk" if device in strips else "gear"
            for name in (place, *(["facing"] if back or far and z > 0 and y < depth / 2 else [])):
                found.setdefault(name, {}).setdefault(device, []).append([row, column])
    for other in () if "behind" in found else ("desk", "gear", "room"):
        if other in found:
            found["behind"] = found.pop(other)
            found["facing"] = {**found.get("facing", {}), **found["behind"]}
            break
    return {name: [{"device": device, "cells": cells} for device, cells in devices.items()] for name, devices in found.items()}


def lights(data, where, strips=()):
    """{name of a region: [{"device", "cells"}, ...]} as "lights" of a layer, and for ("place", name) what places() gives. `where` is standing()."""
    found = {("place", name): some for name, some in places(data, where, strips).items()} if "desk" in data else {}
    for name, region in data.get("regions", {}).items():
        found[name] = []
        for device, leds in where.items():
            cells = []
            for row, column, points in leds:
                if region["on"] == "room":
                    points = [in_room(data, point) for point in points]
                if 2 * sum(holds(region, *point) for point in points) >= len(points):
                    cells.append([row, column])
            if cells:
                found[name].append({"device": device, "cells": cells})
    return found


def _net(data, on):
    """How many mm the nodes are apart, both ends of each side, and how many steps there are along it. No sides without a room."""
    apart = data.get("mesh", {}).get(on, MESH[on][0])
    if on == "desk":
        width, depth = desk.size(data["desk"])
        sides = (-width / 2, width / 2), (-depth / 2, depth / 2), (0., 0.)
    else:
        now = room.now(data)
        sides = ((-now["width"] / 2, now["width"] / 2), (-now["depth"] / 2, now["depth"] / 2), (0., now["height"])) if now else ()
    return apart, sides, [round((high - low) / apart) for low, high in sides]


def count(data, on="desk"):
    """How many nodes mesh() gives, without making them: in a large room there can be millions."""
    counts = _net(data, on)[2]
    return math.prod(n + 1 for n in counts) if counts else 0


def mesh(data, where, on="desk"):
    """The nodes of the net over the desk or through the room, [(x, y, z, whether a light is at it), ...], and how many mm they are
    apart. A light is at the node nearest to it. The net is for seeing, snapping and choosing, and the
    resolution of the effects only if the user wants that, see followed(): keys are 19 mm apart, so a net of 50 mm makes them coarser."""
    apart, sides, counts = _net(data, on)
    if not sides:
        return [], apart
    taken = set()
    for leds in where.values():
        for _, _, points in leds:
            for point in points:
                point = in_room(data, point) if on == "room" else point
                if on == "room" or LEVEL[0] <= point[2] <= LEVEL[1]:
                    taken.add(tuple(min(max(math.floor((v - low) * n / (high - low) + .5), 0), n) if n else 0 for v, (low, high), n in zip(point, sides, counts)))
    axes = [[low + (high - low) * i / n for i in range(n + 1)] if n else [low] for (low, high), n in zip(sides, counts)]
    return [(x, y, z, (i, j, k) in taken) for k, z in enumerate(axes[2]) for j, y in enumerate(axes[1]) for i, x in enumerate(axes[0])], apart


# Editing. Each gives a new region and leaves the one it got as it is. Places are in mm from the middle of the desk or of the room.

def _corners(region):
    """Its corners as measured from its x and y, before it is turned."""
    if region["shape"] == "polygon":
        return region["points"]
    x, y = region["width"] / 2, region["depth"] / 2
    if region["shape"] == "ellipse":
        return [(x * math.cos(i * math.tau / 48), y * math.sin(i * math.tau / 48)) for i in range(48)]
    return [(-x, -y), (x, -y), (x, y), (-x, y)]


def outline(region):
    """[(x, y), ...] of its corners as they lie on the desk. An ellipse has 48."""
    return [(region["x"] + a, region["y"] + b) for a, b in (room.turned(x, y, region["angle"]) for x, y in _corners(region))]


def _around(region, points):
    """The region as a polygon with these corners, measured from its x and y, which move to the middle of it."""
    x, y = ((max(values) + min(values)) / 2 for values in zip(*points))
    a, b = room.turned(x, y, region["angle"])
    return valid({**region, "shape": "polygon", "x": round(region["x"] + a, 2), "y": round(region["y"] + b, 2),
                  "points": [[round(p - x, 2), round(q - y, 2)] for p, q in points]})


def drawn(points, on="desk", **more):
    """A polygon with corners at these places. Raises ValueError with fewer than three."""
    if len(points) < 3:
        raise ValueError("A region needs at least three corners.")
    return _around(valid({"on": on, "shape": "box", **more}) | {"x": 0., "y": 0., "angle": 0.}, points)


def resized(region, width, depth, hold=(0, 0)):
    """With another size. `hold` is the side that stays: -1 left or back, 1 right or front, 0 the middle, before it is turned."""
    width, depth = desk.bounded(width, SIZES), desk.bounded(depth, SIZES)
    a, b = room.turned(hold[0] * (region["width"] - width) / 2, hold[1] * (region["depth"] - depth) / 2, region["angle"])
    found = {**region, "x": round(region["x"] + a, 2), "y": round(region["y"] + b, 2), "width": width, "depth": depth}
    if region["shape"] == "polygon":
        found["points"] = [[round(x * width / max(region["width"], .01), 2), round(y * depth / max(region["depth"], .01), 2)] for x, y in region["points"]]
    return valid(found)


def put_corner(region, i, x, y):
    points = list(_corners(region))
    points[i] = room.turned(x - region["x"], y - region["y"], -region["angle"])
    return _around(region, points)


def add_corner(region, i):
    """In the middle of the side that begins at corner i."""
    points = list(_corners(region))
    (a, b), (c, d) = points[i], points[(i + 1) % len(points)]
    return _around(region, [*points[:i + 1], ((a + c) / 2, (b + d) / 2), *points[i + 1:]])


def drop_corner(region, i):
    points = list(_corners(region))
    if len(points) <= 3:
        raise ValueError("A region needs at least three corners.")
    return _around(region, points[:i] + points[i + 1:])


def snapped(data, x, y, on="desk"):
    """The crossing of the net nearest to a place."""
    nodes, _ = mesh(data, {}, on)
    return min((node[:2] for node in nodes), key=lambda node: math.dist(node, (x, y)), default=(x, y))


def chosen(data, nodes, on="desk"):
    """[region, ...] around these nodes of mesh(), given as (x, y, z): on the desk a polygon around exactly those of each part that hangs
    together, in the room one box around all of them, which may take in others."""
    every, apart = mesh(data, {}, on)
    axes = [sorted({node[i] for node in every}) for i in range(3)]
    steps = [axis[1] - axis[0] if len(axis) > 1 else 0. for axis in axes]
    left = {tuple(round((v - axis[0]) / step) if step else 0 for v, axis, step in zip(node, axes, steps)) for node in nodes}
    if not left:
        return []
    steps = [step or apart for step in steps]  # around the only node of a side it is as wide as the net
    if on == "room":
        (x, a), (y, b), (z, c) = ((axis[0] + (min(v) + max(v)) / 2 * step, (max(v) - min(v) + 1) * step) for v, axis, step in zip(zip(*left), axes, steps))
        return [valid({"on": on, "shape": "box", "x": x, "y": y, "z": z - c / 2, "width": min(a, SIZES[1]), "depth": min(b, SIZES[1]), "height": c})]
    found = []
    while left:
        part, fresh = set(), {left.pop()}
        while fresh:
            part |= fresh
            fresh = {(i + a, j + b, 0) for i, j, _ in fresh for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))} & left
            left -= fresh
        found.append(drawn([(axes[0][0] + (i - .5) * steps[0], axes[1][0] + (j - .5) * steps[1]) for i, j in _rim(part)]))
    return found


def _rim(cells):
    """The way around cells (i, j, 0) from corner to corner. A hole is reached by a way there and the same way back, which
    holds() counts twice and so not at all."""
    sides = {}  # {corner: the next ones}, with the cell on the right hand
    for i, j, _ in cells:
        for a, b, c, d, e, f in ((i, j, i + 1, j, 0, -1), (i + 1, j, i + 1, j + 1, 1, 0), (i + 1, j + 1, i, j + 1, 0, 1), (i, j + 1, i, j, -1, 0)):
            if (i + e, j + f, 0) not in cells:
                sides.setdefault((a, b), []).append((c, d))
    ways = []
    while sides:
        at = first = min(sides)
        way = []
        while not way or at != first:
            way.append(at)
            after = sides[at].pop()
            if not sides[at]:
                del sides[at]
            at = after
        ways.append([b for a, b, c in zip(way[-1:] + way, way, way[1:] + way[:1]) if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1])])
    whole = ways[0]  # the outer one, as it has the corner farthest left
    for hole in ways[1:]:
        whole = [*whole, whole[0], *hole, hole[0]]
    return whole


def followed(data):
    """The function that puts a point, measured from the middle of the desk's top as (x, y) or as in room.lifted(), on the node of the mesh
    nearest to it, or None if effects follow no mesh. With "desk" in data["mesh"]["effects"] that is done for what is on the desk, with
    "room" for the rest: the lights near one node then share its color, so the mesh is the resolution of the effects."""
    which = data.get("mesh", {}).get("effects", ())
    if not which:
        return None
    width, depth = desk.size(data["desk"])
    fine, here = data["mesh"], room.now(data)

    def nearest(value, whole, on):
        """On an axis of mesh(), which goes on beside it: a strip along the desk may hang off."""
        count = round(whole / fine[on])
        if not count:
            return -whole / 2  # the only one
        step = whole / count
        return math.floor((value + whole / 2) / step + .5) * step - whole / 2

    def put(point):
        x, y, *more = point
        z = more[0] if more else 0.
        ours = tuple(more[1:]) == (x, y - max(z, 0.)) if len(point) == 5 else not z or abs(x) <= width / 2 and abs(y) <= depth / 2  # as room.lifted() has it
        if ours and LEVEL[0] <= z <= LEVEL[1]:  # as mesh() counts the lights of the desk
            if "desk" not in which:
                return point
            across, along = nearest(x, width, "desk"), nearest(y, depth, "desk")
            return (across, along, 0., across, along)[:len(point)]
        if "room" not in which or not here:
            return point
        a, b, c = in_room(data, (x, y, z))
        a, b = (min(max(nearest(v, whole, "room"), -whole / 2), whole / 2) for v, whole in ((a, here["width"]), (b, here["depth"])))
        c = min(max(nearest(c - here["height"] / 2, here["height"], "room") + here["height"] / 2, 0.), here["height"])
        return room.raised(data, [(a, b, c)])[0][:len(point)]
    return put


def clean_mesh(raw, problems):
    found = {}
    for on, (usual, least, most) in MESH.items():
        value = raw.get(on, usual) if isinstance(raw, dict) else None
        if not _within(value, (least, most)):
            problems.append(f"mesh.{on}")
            value = usual
        found[on] = value
    effects = raw.get("effects", []) if isinstance(raw, dict) else []
    if not isinstance(effects, list) or any(on not in MESH for on in effects if isinstance(on, str)) or not all(isinstance(on, str) for on in effects):
        problems.append("mesh.effects")
        effects = []
    if effects:
        found["effects"] = [on for on in MESH if on in effects]
    return found


def rename(data, name, new):
    """Rename a region wherever a look uses it. A deleted one stays named there, and those layers show nothing until it is back."""
    data["regions"] = {new if key == name else key: region for key, region in data["regions"].items()}
    for look in data["looks"]:
        for layer in look["layers"]:
            for part in layer.get("lights", []):
                if part.get("region") == name:
                    part["region"] = new
