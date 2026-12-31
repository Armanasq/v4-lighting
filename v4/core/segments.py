"""A strip in several segments: where each of them runs, on which side of the desk, and which lights are on it.

"segments" of a strip in desk.py is a list in the order of the data line. Without it a strip is one line, as "run", "bends" and
"length" say. A segment:

{"points": [[x, y], ...],     mm from the strip's place, turned with it, x right, y toward the user, in the order that the data takes. Any
                              angle and any way. A third number is the height of the lights there above the top of the desk
 "on": one of SURFACES,       says the height of points without one, and where the lights shine
 "aim": one of SHINES,        only if they shine another way
 "lights": 22,                how many of the controller's lights are on it, or
 "density": 20}               how many there are on each metre. Without either the strip goes on from the segments before and after with
                              the lights just as far apart, so what is left is shared by length

Between two segments there is only cable, so no light, however far apart they are.
"""
import math
from itertools import accumulate, pairwise

from .furniture import HANGS, KINDS, TALL, screen

AIMS = {"top": "up", "under": "down", "back": "back", "right": "right", "front": "front", "left": "left", "free": "up"}
SURFACES, SHINES = tuple(AIMS), ("up", "down", "front", "back", "left", "right", "all")
SIDES = "back", "right", "front", "left"  # clockwise
BOARD = KINDS["desk"].details["top"].usual  # mm: how thick the top of a desk is, where no room says
MOST = {"segments": 40, "points": 60, "lights": 5000, "density": 1000}


CORNERS = "bottom left", "top left", "top right", "bottom right"  # of a screen, clockwise for who sits in front of it
SCREEN = tuple(round(side, 1) for side in screen(27))  # mm: the usual one, 27 inches and 16:9
SCREENS = 50, 5000
WALL, WALLS, WHITE = 70, (10, 1000), 0xFFFFFF  # mm from a strip behind a screen to the wall that it lights, where nobody said, its limits, and the color of that wall


def height(on, board=BOARD):
    """mm above the top of the desk of what is on this surface: a strip on an upright edge is in the middle of it."""
    return {"top": TALL["strip"], "free": TALL["strip"], "under": -board - HANGS}.get(on, -board / 2)


def line(segment, board=BOARD):
    """Its points with their heights, [(x, y, z), ...]."""
    return [(*point[:2], point[2] if len(point) > 2 else height(segment["on"], board)) for point in segment["points"]]


def behind(screen):
    """The way behind a screen as a segment, from "screen" of an entry: see desk.behind_screen(). Its place is the middle of the screen's back."""
    (wide, high), inset, z = screen["size"], screen["inset"], screen["z"]
    x, low, up = wide / 2 - inset, z + inset, z + high - inset
    corners = [[-x, 0., low], [-x, 0., up], [x, 0., up], [x, 0., low]]
    first, way = CORNERS.index(screen["corner"]), 1 if screen["clockwise"] else -1
    return {"points": [corners[(first + way * i) % 4] for i in range(screen["sides"] + 1)], "on": "free", "aim": "back"}


def long(segment):
    """How many mm of strip it is."""
    return sum(math.dist(a, b) for a, b in pairwise(line(segment)))


def slack(length, lights):
    """The mm by which a strip may miss the end of its way before anybody is told: from one light to the next, as nobody lays or measures it better. 50 for one with few lights."""
    return min(50, max(1, length / max(lights, 1)))


def flat(segment):
    """Whether it lies on the desk like everything did before there were heights."""
    return AIMS[segment["on"]] == "up" and all(len(point) == 2 for point in segment["points"])


def along(path, share):
    """The point at this share of the length of a path."""
    left = min(max(share, 0), 1) * sum(math.dist(a, b) for a, b in pairwise(path))
    for a, b in pairwise(path):
        length = math.dist(a, b)
        if left <= length and length:
            return tuple(p + (q - p) * left / length for p, q in zip(a, b))
        left -= length
    return tuple(path[-1])


def cut(points, share):
    """The points before this share of the way and those from there on. The one where it is cut is in both."""
    left, whole = [tuple(points[0])], sum(math.dist(a, b) for a, b in pairwise(points))
    here, at = along(points, share), 0.
    for i, (a, b) in enumerate(pairwise(points)):
        at += math.dist(a, b)
        if at >= share * whole - 1e-6:
            return [*left, here], [here, *(tuple(p) for p in points[i + 1:] if math.dist(p, here) > 1e-6 or p is points[-1])]
        left.append(tuple(b))
    return left, [here, here]


def said(segment):
    """How many lights its user says there are on it, or None."""
    return round(long(segment) * segment["density"] / 1000) if "density" in segment else segment.get("lights")


def bounds(device, parts, length=None):
    """Where each segment begins on the data line, counted in lights of the device, and where the last one ends: 22 lights, then 20 are
    [0, 22, 42]. A light is on the one where its middle is. If the last is not the number of lights, what the user said does not fit them. `length`: that of
    the strip in mm, if it is known. Where nobody said how many lights are where, a strip that is shorter than the way ends before its end then."""
    count, own, longs = len(device.leds), [said(part) for part in parts], [long(part) for part in parts]
    stretch = sum(longs) / length if length and own.count(None) == len(own) else 1
    if count == 1 or device.together:  # one color for all: the numbers of the user are those of the chips, which nobody else counts
        weights = longs if None in own or not sum(own) else own
        return [0, *(at * count / (sum(weights) or 1) * stretch for at in accumulate(weights))]
    left, rest = max(0, count - sum(n for n in own if n is not None)), sum(l for l, n in zip(longs, own) if n is None)
    return [0, *accumulate(n if n is not None else left * l / rest * stretch if rest else 0 for l, n in zip(longs, own))]


def numbers(device, parts, length=None):
    """[(first light, the one after the last)] of each segment."""
    return [tuple(min(len(device.leds), math.ceil(round(at - .5, 6))) for at in ends) for ends in pairwise(bounds(device, parts, length))]


def lights(device, parts, board=BOARD, length=None):
    """[(its segment, ((x, y, z), ...)) for each light of the device], as the points of the segments are. What the segments leave over is at
    the end of the last one, like what hangs off the end of a strip in one piece. `length`: that of the strip, see bounds()."""
    ends, ways, count = [round(at, 6) for at in bounds(device, parts, length)], [line(part, board) for part in parts], len(device.leds)

    def place(point):
        at = point[0] / device.width * count  # on the data line. Several points of one light are beside each other
        k = next((k for k, end in enumerate(ends[1:]) if at < end), None)
        if k is None:
            return parts[-1], ways[-1][-1]
        return parts[k], along(ways[k], (at - ends[k]) / (ends[k + 1] - ends[k]))
    found = [[place(point) for point in led.points] for led in device.leds]
    return [(places[0][0], tuple(at for _, at in places)) for places in found]


def runs(device, parts, length=None, put=lambda point: list(point[:2])):
    """The straight parts of a strip as far as it reaches: {"a", "b", "from", "to", "low", "high", "long"}, from here to there, which lights are on it, between
    which ones its colors go over into each other, and how many mm it is. `length`: see bounds(). `put`: a point (x, y, z) in the picture."""
    ends, found, count = bounds(device, parts, length), [], len(device.leds)
    for part, (first, last), (low, high) in zip(parts, pairwise(ends), numbers(device, parts, length)):
        path, there = line(part), last
        if length and last > count + 1e-6 and all(said(one) is None for one in parts):  # shorter than the way
            if first >= count - 1e-6:
                break
            path, there = cut(path, (count - first) / (last - first))[0], count
        at, whole = 0., sum(math.dist(a, b) for a, b in pairwise(path)) or 1
        for a, b in pairwise(path):
            step = math.dist(a, b)
            found.append({"a": put(a), "b": put(b), "from": first + (there - first) * at / whole, "to": first + (there - first) * (at + step) / whole, "low": low, "high": high, "long": step})
            at += step
    return found


def upright(width, depth, tape, on):
    """The line of a strip on this upright edge of the desk: which coordinate it fixes, 0 for x and 1 for y, and where."""
    side = SIDES.index(on)
    return 1 - side % 2, (-depth / 2 - tape / 2, width / 2 + tape / 2, depth / 2 + tape / 2, -width / 2 - tape / 2)[side]


def lay(width, depth, tape, part, on, under=30):
    """Put a segment, with its points as seen from the middle of the desk, on another surface. On an upright edge it is straight and as long
    as before, beside where it was, and its data goes the way that it went. Below and on the desk it stays, but not beyond the edges."""
    part, length = {key: value for key, value in part.items() if key != "aim"} | {"on": on}, long(part)
    points = [list(point[:2]) for point in part["points"]]
    if on in SIDES:
        fixed, at = upright(width, depth, tape, on)
        along_ = 1 - fixed
        way = points[-1][along_] - points[0][along_]
        way = math.copysign(length / 2, way if abs(way) > 1 else 1 if on in SIDES[:2] else -1)  # clockwise, if it did not go along here
        middle, room = (min(p[along_] for p in points) + max(p[along_] for p in points)) / 2, max(0, ((width, depth)[along_] - length) / 2)
        middle = min(max(middle, -room), room)
        points = [[end, at] if fixed else [at, end] for end in (middle - way, middle + way)]
    elif on != "free":
        x, y = (side / 2 - (under if on == "under" else 0) - tape / 2 for side in (width, depth))
        points = [[min(max(a, -x), x), min(max(b, -y), y)] for a, b in points]
    return {**part, "points": points}
