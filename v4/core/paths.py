"""The way along a device: how far each of its lights is from the start, in mm. Effects that run around a strip go by that and not by the number of a
light, so a dense strip, a loose one and one with corners all show the same.

path() works it out from where the lights really are, and decides three things so that all devices agree:
- A strip that comes back to its start is closed: a ring. What it has beyond that lies on its own beginning, and shows the same as that.
- A ring begins at the middle of its near or lower side, in front of you, and goes clockwise as you see it: from above for one that lies, from the
  front for one that stands. Another one begins at its left or lower end. So it does not matter from which end a strip was laid.
- Keys have no order on a line. There the way goes along the rows, from the back to the front, to the right and back to the left.
"""
import math
from dataclasses import dataclass
from itertools import pairwise
from statistics import median

ROW = 19.05  # mm: keys that are nearer than half of this to one line are in one row
SHORT = 500  # mm. On a mouse a light would be back before anyone sees it run, so its way counts as this long
CABLE = 150  # mm. Between the segments of a strip there may be meters of cable, and no light is to be gone for as long as these would take
OPEN = .1    # of its length: with a gap larger than this between its ends a strip is no ring
UPRIGHT = 100  # mm from the lowest to the highest light


@dataclass(frozen=True)
class Path:
    ways: tuple         # mm from the start to each point of each light, one after the other
    length: float       # of all of it, for a ring once around
    grain: float        # what one light covers of it
    again: float = 0.   # how much of a ring has a second light on it
    closed: bool = False


def path(device, lights):
    """`lights`: the points of each light, (x, y) or (x, y, z) in mm from the middle of the desk's top."""
    points = [(*point[:2], point[2] if len(point) > 2 else 0.) for light in lights for point in light]
    if device.kind != "strip" and (device.rows > 1 or device.kind in ("keyboard", "keypad")) and len(points) == len(device.leds) > 1:
        return _rows(device)
    if len(points) == 1:
        return Path((SHORT / 2,), SHORT, SHORT)
    found = _line(points)
    if device.kind == "strip" or found.length >= SHORT:
        return found
    more = SHORT / found.length
    return Path(tuple(way * more for way in found.ways), SHORT, found.grain * more, found.again * more, found.closed)


def _rows(device):
    at = [led.points[0] for led in device.leds]
    left, top = min(x for x, _ in at), min(y for _, y in at)
    wide, rows = max(x for x, _ in at) - left + ROW, [round((y - top) / ROW) for _, y in at]
    number = {row: i for i, row in enumerate(sorted(set(rows)))}  # rows of a light panel may lie farther apart
    ways = tuple(number[row] * wide + (wide - (x - left) if number[row] % 2 else x - left) + (ROW / 2 if number[row] % 2 == 0 else -ROW / 2) for (x, _), row in zip(at, rows))
    return Path(ways, len(number) * wide, ROW)


def _line(points):
    steps = [math.dist(a, b) for a, b in pairwise(points)]
    grain = median([step for step in steps if step > .01] or [1.])
    straight = lambda step, usual: usual if .6 * usual <= step <= 1.25 * usual else min(step, max(CABLE, grain))  # noqa: E731
    # Around a corner the straight line from one light to the next is shorter than the strip
    beside = [[steps[n] for n in (i - 1, i + 1) if 0 <= n < len(steps)] for i in range(len(steps))]
    steps = [straight(step, max(near) if near and max(near) <= 1.03 * min(near) else grain) for step, near in zip(steps, beside)]
    ways = [0.]
    for step in steps:
        ways.append(ways[-1] + step)
    ring = _ring(points, ways, grain)
    if ring:
        start, clockwise = _beginning(points, ways, ring)
        again = max(0., ways[-1] + grain - ring)
        return Path(tuple((way - start if clockwise else start - way) % ring for way in ways), ring, grain, again if again > 1.5 * grain else 0., True)
    (x, y, z), (a, b, c) = points[0], points[-1]
    across, up = a - x, (c - z) - (b - y)
    length = ways[-1] + grain
    return Path(tuple(length - grain / 2 - way if (across if abs(across) >= abs(up) else up) < 0 else way + grain / 2 for way in ways), length, grain)


def _ring(points, ways, grain):
    """How long it is once around, or 0 if the strip does not come back to its start."""
    first, whole = points[0], ways[-1] + grain
    for i, (point, way) in enumerate(zip(points, ways)):
        if way < 6 * grain or math.dist(point, first) > (.75 if i < len(points) - 1 else .5) * grain:  # the last one may be next to it around a corner
            continue
        ahead = [(b - a) / (ways[1] or 1) for a, b in zip(first, points[1])]
        length, n = way - sum(d * (b - a) for d, a, b in zip(ahead, first, point)), 0
        for other, far in zip(points[i:], ways[i:]):  # and the rest lies on its beginning, or it only passes by
            while n + 1 < i and abs(ways[n + 1] - far + length) <= abs(ways[n] - far + length):
                n += 1
            if math.dist(other, points[n]) > 1.5 * grain:
                break
        else:
            return length
    gap = math.dist(points[-1], first)
    if len(points) < 6 or gap > max(3 * grain, OPEN * whole):
        return 0.
    return ways[-1] + (grain if gap <= 1.25 * grain else gap)


def _beginning(points, ways, ring):
    """(where on the ring the middle of its near or lower side is, whether it goes clockwise from there)"""
    ring_ = [(x, y, z, way) for (x, y, z), way in zip(points, ways) if way < ring - .01]
    size = [max(values) - min(values) for values in list(zip(*ring_))[:3]]
    upright = size[2] > UPRIGHT
    side = 1 if upright and size[1] > size[0] else 0
    flat = [(point[side], point[2] if upright else -point[1], point[3]) for point in ring_]  # as you see it: to the right and up
    turned = sum(a * d - c * b for (a, b, _), (c, d, _) in zip(flat, [*flat[1:], flat[0]]))
    middle, low = (max(x for x, *_ in flat) + min(x for x, *_ in flat)) / 2, min(up for _, up, _ in flat)
    i = min(range(len(flat)), key=lambda i: abs(flat[i][0] - middle) + 2 * (flat[i][1] - low))
    (x, _, way), (after, _, next_) = flat[i], flat[(i + 1) % len(flat)]
    slope = (after - x) / ((next_ - way) % ring or 1)
    return way + ((middle - x) / slope if abs(slope) > .5 else 0.), turned < 0
