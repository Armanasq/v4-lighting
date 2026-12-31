"""Patterns whose colors are worked out here in Python, a picture at a time, and not by native/engine.c: those that need to know what a light is, where it
shines and when it will be seen. The C engine has their row in its table and mixes, fades and calms them like any other, see v4e_picture().

Each is a class Show in a module of its own, loaded when it is first shown and gone when it is not:

    show = Show(stage)                    a Stage: where all lights are. arrange(stage) when they move
    show.tell(values, colors, tempo)      {parameter: value} and the colors, whenever the user changes one
    show.touch(x, y, z, strength, now)    a key or a click, in mm from the middle of the desk's top
    show.music(Music)                     the latest of what is heard
    show.point((x, y) or None, now)       where the mouse pointer is, 0 to 1 over all screens. Only if the pattern reacts to it
    show.hands(idle, now)                 seconds without a key or the mouse
    show.ask(message)                     what the user asks for on the page of the effect, see window/wonders.py
    show.colors(now, locked)              (lights, 4): red, green and blue as sent to the light, and how much of the light it covers, all 0 to 1
"""
import importlib
from dataclasses import dataclass

import numpy as np

from ..core import pictures, scene

SHOWS = {"sea": "sea", "drummer": "drummer", "unsent": "unsent"}  # pattern: its module
WALL, RING, FLOOR, DESK = "wall", "ring", "floor", "desk"  # where a light shines: from the desk at the wall behind it, from a monitor at that wall, at the floor, or it lies on the desk
AWAY, NEAR = "away", 300.  # a strip somewhere else in the room: so many mm beyond the desk

# The amounts of red, green and blue light of a strip that a meter takes for white. All of it looks violet, as its blue is strong: of the brightness of white they give
# .30, .55 and .15 by the data sheets of the WS2812B, which differ by a tenth, and a screen .21, .72 and .07
WHITE = np.array((1., 1., .55))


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
        # What is not on the desk shows what the edge of the desk nearest to it does, and changes nothing there
        out = np.isin(self.shines, (DESK, AWAY))
        out[[n for board in self.boards() for n in board]] = False
        self.spots = np.where(out[:, None], np.clip(self.spots, (-self.width / 2, -self.depth / 2, -np.inf), (self.width / 2, self.depth / 2, np.inf)), self.spots)

    def _shines(self, kind, x, y, z):
        if kind != "strip":
            return DESK
        if max(abs(x) - self.width / 2, abs(y) - self.depth / 2) > NEAR or z > 1000:
            return AWAY
        return RING if z > 40 else WALL if y <= -self.depth / 2 + 1 else FLOOR

    def on(self, place):
        """The numbers of the lights that shine there. Those of a strip somewhere else in the room count to the desk."""
        return np.flatnonzero((self.shines == place) | (place == DESK) & (self.shines == AWAY))

    def boards(self):
        """The numbers of the lights of each device on the desk that has enough of them to show a picture: keyboards. With the nodes of the window's mesh that lie among them."""
        ids, found = np.array(self.ids), []
        for id in dict.fromkeys(self.ids):
            mine = (ids == id) & (self.shines == DESK)
            if id != scene.NET and mine.sum() >= 20:
                flat, own = self.spots[:, :2], self.spots[mine, :2]
                found.append(np.flatnonzero(mine | (ids == scene.NET) & ((flat >= own.min(0) - 1e-6) & (flat <= own.max(0) + 1e-6)).all(1)))
        return found


class Base:
    """What all of them have, and most need no more of."""
    locks = False  # whether it answers when the screen is locked: only then anybody looks for that
    real = False  # whether these are the lights of the user, and not a small picture in the window: only then anything is remembered
    def __init__(self, stage):
        self.arrange(stage)

    def arrange(self, stage):
        self.stage = stage

    def tell(self, values, colors, tempo):
        self.values, self.palette, self.tempo = values, np.array([[c >> 16 & 255, c >> 8 & 255, c & 255] for c in colors]) / 255, tempo

    def sent(self, light):
        """What colors() gives back, from amounts of light as a screen has them, (lights, 3)."""
        out = np.ones((len(light), 4))
        out[:, :3] = pictures.encoded(np.where((self.stage.shines == DESK)[:, None], light, light * WHITE))
        return out

    def touch(self, x, y, z, strength, now):
        pass

    def music(self, now):
        pass

    def point(self, place, now):
        """Where the mouse pointer is, as Engine.point() has it. Only for a pattern that reacts to it."""

    def hands(self, idle, now):
        """Seconds without a key or the mouse."""

    def ask(self, message):
        """A dict from the window."""
