"""Patterns whose colors are worked out here in Python, a picture at a time, and not by native/engine.c: those that need to know what a light is, where it
shines and when it will be seen. The C engine has their row in its table and mixes, fades and calms them like any other, see v4e_picture().

Each is a class Show in a module of its own, loaded when it is first shown and gone when it is not:

    show = Show(stage)                    a Stage: where all lights are. arrange(stage) when they move
    show.tell(values, colors, tempo)      {parameter: value} and the colors, whenever the user changes one
    show.touch(x, y, z, strength, now)    a key or a click, in mm from the middle of the desk's top
    show.music(Music)                     the latest of what is heard
    show.colors(now, locked)              (lights, 4): red, green and blue as sent to the light, and how much of the light it covers, all 0 to 1
"""
import importlib
from dataclasses import dataclass

import numpy as np

SHOWS = {}  # pattern: its module
WALL, RING, FLOOR, DESK = "wall", "ring", "floor", "desk"  # where a light shines: from the desk at the wall behind it, from a monitor at that wall, at the floor, or it lies on the desk


def show(pattern, stage):
    return importlib.import_module(f".{SHOWS[pattern]}", __package__).Show(stage)


@dataclass
class Stage:
    kinds: list         # of the device of each light, as scene.Device has it
    ids: list           # and its id
    spots: np.ndarray   # (lights, 3): mm from the middle of the desk's top, x right, y toward the user, z up
    early: np.ndarray   # seconds until a color sent now is seen
    width: float        # of the desk
    depth: float

    def __post_init__(self):
        self.shines = np.array([self._shines(kind, *spot) for kind, spot in zip(self.kinds, self.spots)])

    def _shines(self, kind, x, y, z):
        if kind != "strip":
            return DESK
        return RING if z > 40 else WALL if y <= -self.depth / 2 + 1 else FLOOR

    def on(self, place):
        """The numbers of the lights that shine there."""
        return np.flatnonzero(self.shines == place)


class Base:
    """What all of them have, and most need no more of."""
    def __init__(self, stage):
        self.arrange(stage)

    def arrange(self, stage):
        self.stage = stage

    def tell(self, values, colors, tempo):
        self.values, self.palette, self.tempo = values, np.array([[c >> 16 & 255, c >> 8 & 255, c & 255] for c in colors]) / 255, tempo

    def touch(self, x, y, z, strength, now):
        pass

    def music(self, now):
        pass
