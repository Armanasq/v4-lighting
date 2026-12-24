"""The clock of a light that runs a rainbow of its own, such as a mouse that must not be sent every color. The others follow it."""
import functools
import math

from ..core.color import rgb

SETTLE = .3  # seconds in which a correction is taken over, so that nothing jumps


@functools.lru_cache(maxsize=32)
def _wheel(colors):
    """[(hue, place in the palette)] around the wheel once, or None if the colors are no rainbow. Hues of 0 to 1, going up from the first;
    `down` means that the palette goes the other way."""
    hues = []
    for color in colors:
        r, g, b = rgb(color)
        most, least = max(r, g, b), min(r, g, b)
        if most - least < 77:  # nearly gray or dark
            return None
        hues.append(((g - b) / (most - least) if most == r else 2 + (b - r) / (most - least) if most == g else 4 + (r - g) / (most - least)) / 6 % 1)
    steps = [(b - a + .5) % 1 - .5 for a, b in zip(hues, hues[1:] + hues[:1])]
    way = 1 if min(steps) >= 0 else -1 if max(steps) <= 0 else 0
    if not way or len(colors) < 3 or abs(abs(sum(steps)) - 1) > 1e-6:
        return None
    places = [(0., 0.)]
    for number, step in enumerate(steps, 1):
        places.append((places[-1][0] + abs(step), number / len(colors)))
    return way, hues[0], tuple(places)


def _between(points, x):
    for (a, low), (b, high) in zip(points, points[1:]):
        if x <= b:
            return low + (high - low) * (x - a) / (b - a) if b > a else high
    return points[-1][1]


class Leader:
    def __init__(self):
        self.round, self.red, self.points, self.behind, self.last = 0., 0., (), 0., 0.

    def set(self, now, round, red, green=None, blue=None):
        """It is red at `red` and every `round` seconds from there on, green and blue at these parts of the round. What that changes comes softly."""
        green, blue = 1 / 3 if green is None else green, 2 / 3 if blue is None else blue
        points = ((0., 0.), (green, 1 / 3), (blue, 2 / 3), (1., 1.)) if green < blue else ((0., 1.), (blue, 2 / 3), (green, 1 / 3), (1., 0.))
        if (round, red, points) != (self.round, self.red, self.points):
            self.tick(now)
            before = self.round and (now - self.red) / self.round + self.behind
            self.behind = self.round and (before - (now - red) / round + .5) % 1 - .5
            self.round, self.red, self.points = round, red, points

    def tick(self, now):
        """Before each frame."""
        self.behind *= math.exp(-max(0., now - self.last) / SETTLE)
        self.last = now

    def turn(self, colors, at):
        """The place in this palette, 0 to 1, that has the color which the leading light has at that time. None if it is no rainbow."""
        wheel = _wheel(colors)
        if not wheel:
            return None
        way, first, places = wheel
        hue = _between(self.points, ((at - self.red) / self.round + self.behind) % 1)
        return _between(places, way * (hue - first) % 1)
