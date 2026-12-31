"""Writes down one row of thirteen colors for each minute of the day, for the lights to dream of, see core/kept.py. Only if the user chose that; else it does nothing at all.

It asks for the picture of the screen for a moment once a minute, unless an effect reads it anyway, and keeps its thirteen colors alone. While nobody is there or the screen
is locked nothing is written, as nothing happens. While the lights are off it doesn't look at the screen either, and the minute is a dark one.
"""
import logging
import time

import numpy as np

from ..core import kept, pictures, scene
from ..engine import made

EVERY, WAITS = 60, 4      # seconds between two rows, and how long the first picture of the screen may take
THERE = 90                # seconds without a key or the mouse after which nobody is taken to be there. A film goes on longer than that, see step()
FILM = 7200               # the same while the picture on the screen changes


def thirteen(light):
    """The colors of the lower half of a picture (rows, columns, 3) of light in seven parts, then of the upper half in six. What has a color counts more than gray."""
    found, middle = [], (len(light) + 1) // 2
    for half, count in ((light[middle:] if len(light) > 1 else light, kept.LOWER), (light[:middle], kept.UPPER)):
        for part in np.array_split(half, count, axis=1):
            part = part.reshape(-1, 3) if part.size else half.reshape(-1, 3)
            much = .03 + part.max(axis=1) - part.min(axis=1)
            found.append((part * much[:, None]).sum(axis=0) / much.sum())
    return np.round(255 * pictures.encoded(np.array(found))).astype(np.uint8)


class Diary:
    def __init__(self):
        self.next, self.asked, self.pressed, self.before, self.failed = 0., None, 0, None, False

    @property
    def looks(self):
        """Whether it needs the picture of the screen now."""
        return self.asked is not None

    def step(self, now, on, idle, player, screen, frames=None):
        """frames: what the lights show, None while they are off."""
        kept.on = on
        if not on or now < self.next:
            self.asked = None
            return
        if self.asked is None:
            if idle > (FILM if frames else THERE):
                self.next = now + EVERY
                return
            self.asked = now
        seen = screen.seen
        if frames and seen is None and not screen.trouble and now - self.asked < WAITS:
            return
        self.asked, self.next = None, now + EVERY
        typed, self.pressed = player.pressed - self.pressed, player.pressed
        if not frames:
            colors, marks = np.zeros((kept.LOWER + kept.UPPER, 3), np.uint8), kept.DARK
        elif seen:
            number = max(range(len(seen.monitors)), key=lambda n: seen.monitors[n].width * seen.monitors[n].height)
            columns, rows = seen.monitors[number].grid
            colors, marks = thirteen(pictures.linear(np.frombuffer(seen.pictures[number], np.uint8).reshape(rows, columns, 4)[..., 2::-1] / 255)), 0
        elif screen.trouble:  # it can't be read here: what the lights showed. ponytail: in the order of the lights, not where they are
            strips = {id for id, (device, _) in player.places.items() if device.kind == "strip"}   # they are sent other colors than one sees, and a dream turns what it shows into those again
            light = {id: pictures.linear(np.frombuffer(one, np.uint8).reshape(-1, 3) / 255) for id, one in frames.items()}
            colors, marks = thirteen(np.concatenate([made.as_screen(one) if id.removesuffix(scene.ONE) in strips else one for id, one in light.items()])[None]), kept.LIGHTS
        else:  # locked
            return
        same, self.before = self.before is not None and np.abs(colors.astype(int) - self.before).max() < 3, colors
        if idle > THERE and (same or marks):
            return
        sound = player.sources.get("sound")
        marks |= kept.MUSIC * bool(sound and sound.peak)
        try:
            kept.add(time.time(), colors, marks, typed)
            self.failed = False
        except OSError as error:
            if not self.failed:
                logging.warning("The day can't be written down: %s", error)
            self.failed = True
