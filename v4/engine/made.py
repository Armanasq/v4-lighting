"""Patterns whose colors are worked out here in Python, a picture at a time, and not by native/engine.c: those that need to know what a light is, where it
shines and when it will be seen. The C engine has their row in its table and mixes, fades and calms them like any other, see v4e_picture().

Each is a class Show in a module of its own, loaded when it is first shown and gone when it is not:

    show = Show(stage)                    a Stage: where all lights are. arrange(stage) when they move
    show.tell(values, colors, tempo)      {parameter: value} and the colors, whenever the user changes one
    show.layer                            the whole layer, set before tell()
    show.touch(x, y, z, strength, now)    a key or a click, in mm from the middle of the desk's top
    show.music(Music)                     the latest of what is heard
    show.point((x, y) or None, now)       where the mouse pointer is, 0 to 1 over all screens. Only if the pattern reacts to it
    show.hands(idle, now)                 seconds without a key or the mouse, None if this desktop does not say
    show.ask(message)                     what the user asks for on the page of the effect, see window/wonders.py
    show.see(seen, stands)                the screens as Engine.see() has them, only while show.wants is true: otherwise nobody reads them
    show.colors(now, locked)              (lights, 4): red, green and blue as sent to the light, and how much of the light it covers, all 0 to 1.
                                          All of them work with the light of a screen, and give it to Base.sent() or given() at the end, once: only there it becomes that of a strip

It says `awake` while it needs the lights although nobody is there.
"""
import importlib
from dataclasses import dataclass

import numpy as np

from ..core import pictures, scene

SHOWS = {name: name for name in ("sea", "drummer", "unsent", "silence", "elsewhere", "sealed", "being", "dream", "saver", "day", "spatial", "halo", "score", "mirror")}  # pattern: its module
WALL, RING, FLOOR, DESK = "wall", "ring", "floor", "desk"  # where a light shines: from the desk at the wall behind it, from a monitor at that wall, at the floor, or it lies on the desk
AWAY, NEAR = "away", 300.  # a strip somewhere else in the room: so many mm beyond the desk

# From the light of a screen (linear red, green and blue) to what a strip must be sent to look like it on a white wall. The parts of its LEDs are at (.69, .31), (.17, .71) and (.13, .07) of the
# CIE diagram and give .30, .55 and .15 of the brightness of white (WS2812B by its data sheets, which differ by a tenth). Sent as it is, white is violet on the wall and a low sun pink
_AT, _PART = np.array([(.69, .31), (.17, .71), (.13, .07)]), np.array((.30, .55, .15))
_STRIP = np.stack([_AT[:, 0], _AT[:, 1], 1 - _AT.sum(axis=1)]) / _AT[:, 1] * _PART
_SCREEN = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
AS_SEEN = (np.linalg.inv(_STRIP) @ _SCREEN).T
AS_SEEN = AS_SEEN / AS_SEEN.sum(axis=0).max()   # so that the brightest white is sent as .84, 1 and .50
FEW = .008  # two of the 255 steps of an LED: with fewer it cannot make a color, and the last rest of a warm light would be a green one


def clip(v, low, high):
    return np.minimum(np.maximum(v, low), high)   # np.clip takes three times as long for so few


def step(low, high, v):
    v = min(max((v - low) / (high - low), 0.), 1.) if isinstance(v, float) else clip((v - low) / (high - low), 0, 1)
    return v * v * (3 - 2 * v)



def on_wall(light):
    """The amounts of light to send to a strip, 0 to 1, for (lights, 3) as a screen has them. What is too bright for it gets darker and keeps its color."""
    light = np.maximum(light @ AS_SEEN, 0)
    most = light.max(axis=1, keepdims=True, initial=0)
    return light / np.maximum(most, 1) * np.clip(most / FEW - 1, 0, 1)


def as_screen(sent):
    """The way back: what a screen would show to look like a strip that was sent these amounts of light, (lights, 3). As bright as 1 at the most, and then darker with its color kept."""
    light = np.maximum(sent @ np.linalg.inv(AS_SEEN), 0)
    return light / np.maximum(light.max(axis=1, keepdims=True, initial=0), 1)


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
        x, y, z = self.spots.T
        far = (np.maximum(abs(x) - self.width / 2, abs(y) - self.depth / 2) > NEAR) | (z > 1000)
        self.shines = np.where(np.array(self.kinds) != "strip", DESK, np.where(far, AWAY, np.where(z > 40, RING, np.where(y <= -self.depth / 2 + 1, WALL, FLOOR))))
        # What is not on the desk shows what the edge of the desk nearest to it does, and changes nothing there
        out = np.isin(self.shines, (DESK, AWAY))
        out[[n for board in self.boards() for n in board]] = False
        there = self.spots
        self.spots = np.where(out[:, None], np.clip(there, (-self.width / 2, -self.depth / 2, -np.inf), (self.width / 2, self.depth / 2, np.inf)), there)
        # False for what is somewhere else, for the nodes of the mesh and for the corners of player.fitting(). They show what is at their place, and what all of the place shows must not depend on them
        self.lights = np.array([not id.startswith("/") for id in self.ids]) & (self.spots == there).all(axis=1)
        if not self.lights.any():
            self.lights[:] = True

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
    wants, awake = False, False  # whether it needs a picture of the screen, and the lights although nobody is there
    real = False  # whether these are the lights of the user, and not a small picture in the window: only then anything is remembered
    session = None  # the day.Session of these lights, which goes on while another profile covers them
    def __init__(self, stage):
        self.arrange(stage)

    def arrange(self, stage):
        self.stage = stage

    def tell(self, values, colors, tempo):
        self.values, self.palette, self.tempo = values, np.array([[c >> 16 & 255, c >> 8 & 255, c & 255] for c in colors]) / 255, tempo

    def given(self, light):
        """The amounts of light to give to each light, from those of a screen, (lights, 3): strips shine at something and have LEDs of their own, see on_wall(). They may be given more than 1."""
        return np.where((self.stage.shines == DESK)[:, None], light, on_wall(light))

    def sent(self, light):
        """What colors() gives back, from amounts of light as a screen has them: given(), as colors, over all that lies below."""
        out = np.ones((len(light), 4))
        out[:, :3] = pictures.encoded(self.given(light))
        return out

    def touch(self, x, y, z, strength, now):
        pass

    def music(self, now):
        pass

    def point(self, place, now):
        """Where the mouse pointer is, as Engine.point() has it. Only for a pattern that reacts to it."""

    def hands(self, idle, now):
        """Seconds without a key or the mouse, or None."""

    def see(self, seen, stands):
        """The screens, while it wants them."""

    def ask(self, message):
        """A dict from the window."""
