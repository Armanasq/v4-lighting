"""Where the lights of a device sit when no source publishes it: a sensible place per kind, not a measured one.

A light with such a shape keeps `map = "assumed"`, so the window can say so.
"""
import re

from ..core.layout import KEYS, WIDTH
from ..core.scene import Device, Led, edge

BODIES = {"keyboard": (440, 140), "keypad": (150, 200), "mouse": (68, 125), "mousepad": (355, 255),
          "headset": (180, 200), "strip": (300, 10), "other": (150, 150)}  # width and height in mm
SPOTS = (("logo", .5, .8), ("scroll|wheel", .5, .2), ("left", 0, .5), ("right", 1, .5))  # share of width and height


def grid(rows, columns, width, height):
    """One light in the middle of every cell."""
    return [((column + .5) * width / columns, (row + .5) * height / rows) for row in range(rows) for column in range(columns)]


def spot(name):
    """Where a named light usually is, as a share of width and height."""
    return next(((x, y) for words, x, y in SPOTS if re.search(words, name, re.I)), (.5, .5))


def line(kind, count, width, height):
    """A row of lights follows the edge of a mousepad or mouse, and is straight on anything else."""
    if count > 1 and kind in ("mousepad", "mouse"):
        return edge(width, height, count)
    return grid(1, count, width, height)


def matrix(id, name, kind, rows, columns):
    """A device that only says how many rows and columns it has."""
    width, height = BODIES[kind]
    if (rows, columns) == (6, 22) and kind == "keyboard":  # Razer's own grid, so the place of every key is known
        unit, tall = width / WIDTH, height / 6
        places = [(row, column, (x + size / 2) * unit, (row + .5) * tall) for _, row, column, x, size, *_ in KEYS]
    elif rows * columns == 1 and kind == "mousepad":  # one color all around
        return Device(id, name, kind, width, height, 1, 1, (Led(0, 0, edge(width, height, 48)),))
    else:
        points = line(kind, columns, width, height) if rows == 1 else grid(rows, columns, width, height)
        places = [(*divmod(i, columns), x, y) for i, (x, y) in enumerate(points)]
    return Device(id, name, kind, width, height, rows, columns, tuple(Led(r, c, ((x, y),)) for r, c, x, y in places))
