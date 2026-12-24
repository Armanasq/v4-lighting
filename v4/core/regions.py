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

from . import desk, room, scene

SHAPES = "box", "ellipse", "polygon"
MOST = 100, 100         # regions, and points of one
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


def lights(data, where):
    """{name of a region: [{"device", "cells"}, ...]} as "lights" of a layer. `where` is standing()."""
    found = {}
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


def mesh(data, where, on="desk"):
    """The nodes of the net over the desk or through the room, [(x, y, z, whether a light is at it), ...], and how many mm they are
    apart. A light is at the node nearest to it. The net is for seeing, snapping and choosing. Effects don't go through it: they are
    worked out at the exact place of each light, as keys are 19 mm apart and a net of 50 mm would blur them."""
    apart = data.get("mesh", {}).get(on, MESH[on][0])
    if on == "desk":
        width, depth = desk.size(data["desk"])
        sides = (-width / 2, width / 2), (-depth / 2, depth / 2), (0., 0.)
    else:
        now = room.now(data)
        if not now:
            return [], apart
        sides = (-now["width"] / 2, now["width"] / 2), (-now["depth"] / 2, now["depth"] / 2), (0., now["height"])
    counts = [round((high - low) / apart) for low, high in sides]
    taken = set()
    for leds in where.values():
        for _, _, points in leds:
            for point in points:
                point = in_room(data, point) if on == "room" else point
                if on == "room" or LEVEL[0] <= point[2] <= LEVEL[1]:
                    taken.add(tuple(min(max(math.floor((v - low) * n / (high - low) + .5), 0), n) if n else 0 for v, (low, high), n in zip(point, sides, counts)))
    axes = [[low + (high - low) * i / n for i in range(n + 1)] if n else [low] for (low, high), n in zip(sides, counts)]
    return [(x, y, z, (i, j, k) in taken) for k, z in enumerate(axes[2]) for j, y in enumerate(axes[1]) for i, x in enumerate(axes[0])], apart


def clean_mesh(raw, problems):
    found = {}
    for on, (usual, least, most) in MESH.items():
        value = raw.get(on, usual) if isinstance(raw, dict) else None
        if not _within(value, (least, most)):
            problems.append(f"mesh.{on}")
            value = usual
        found[on] = value
    return found


def rename(data, name, new):
    """Rename a region wherever a look uses it. A deleted one stays named there, and those layers show nothing until it is back."""
    data["regions"] = {new if key == name else key: region for key, region in data["regions"].items()}
    for look in data["looks"]:
        for layer in look["layers"]:
            for part in layer.get("lights", []):
                if part.get("region") == name:
                    part["region"] = new
