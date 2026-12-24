"""What the app drew before the C engine and the looks: the reference for engine_check.py and looks_check.py.

Settings and time in, one frame of (r, g, b) values out. The app itself doesn't use this."""
import collections
import math
import random

import numpy as np

from v4.core import scene
from v4.core.color import ColorOrder, IndependentKeys, gradient, key_offsets, rgb, sample
from v4.engine import native
from v4.engine.inputs import Keys, Sound

CROSS = 23 * scene.KEY  # mm: the width that "seconds to cross" means


def look(style, saved):
    """The engine's look for a style and its saved settings."""
    p = saved[style]
    if style == "wave":
        return {"pattern": "wave", "colors": p["colors"], "seconds": p["seconds"], "direction": p["direction"], "scale": p["size"]}
    if style == "drop" and p["water"]:
        # Measured on the default desk: one wave is still seen on the mousepad, and crests that meet are about 1.8
        # times as bright as one alone and reach the last color.
        return {"pattern": "water", "colors": p["colors"], "speed": CROSS / p["seconds"], "crests": 2 if p["echo"] else 1,
                "thickness": p["thickness"], "decay": p["fade_time"], "edges": p["edges"], "intensity": 1.5, "sharpness": .15, "background": 0}
    return native.from_style(style, saved)


class Engine:
    def __init__(self):
        self.style, self.source = None, None
        self.order, self.independent = ColorOrder(), IndependentKeys()
        self.drops = collections.deque(maxlen=32)
        self.resize(6, 22)

    def resize(self, rows, columns):
        self.rows, self.columns = rows, columns
        self.offsets = key_offsets(rows, columns)

    def select(self, style, now=0.):
        if style == self.style:
            return
        if self.source:
            self.source.stop.set()
        self.style, self.last, self.phase, self.pad_phase = style, now, 0., 0.
        self.drops.clear()
        self.source = Keys() if style == "drop" else Sound() if style == "music" else None

    def press(self, place):
        """A key clicked on screen counts as pressed, for the styles that react to keys."""
        if isinstance(self.source, Keys):
            self.source.pressed.append((place, ""))

    def frame(self, settings, now, lead=0.):
        """Render the selected style. `lead` runs the pad ahead, for pads that respond late."""
        p = settings[self.style]
        elapsed, self.last = now - self.last, now
        self.phase += elapsed / p["seconds"]  # accumulated, so a new speed never makes colors jump
        if self.style == "drop":
            return self._drops(p, now)
        if self.style == "music":
            return self._music(p)
        ahead = self.phase + lead / p["seconds"]
        if self.style != "aurora":
            color = sample(p["colors"], self.phase)
            return [[color] * self.columns] * self.rows, sample(p["colors"], ahead)
        grid = [[self.order.pixel((r, c), p["colors"], self.phase, self.offsets[r, c], p, self.independent)
                 for c in range(self.columns)] for r in range(self.rows)]
        self.pad_phase += elapsed / p["pad"]["seconds"]
        return grid, self._pad(p, grid, ahead, lead)

    def _pad(self, p, grid, ahead, lead):
        pad = p["pad"]
        if pad["mode"] == "solid":
            return rgb(pad["solid"])
        if pad["mode"] == "cycle":
            t = self.pad_phase + lead / pad["seconds"]
            return self.order.step("pad", pad["colors"], t, True) if pad["shuffle"] else sample(pad["colors"], t)
        if pad["mode"] == "key":
            return grid[pad["key"][0]][pad["key"][1]]
        if p["constant"] or p["hold"] or p["random_next"]:
            return grid[3][7]  # no single palette position to share, so mirror the H key
        return sample(p["colors"], ahead)

    def _drops(self, p, now):
        while self.source.pressed:
            self.drops.append((now, *self.source.pressed.popleft()[0], rgb(random.choice(p["colors"]))))
        while self.drops and now - self.drops[0][0] > p["seconds"]:
            self.drops.popleft()
        grid, pad = np.zeros((self.rows, self.columns, 3)), np.zeros(3)
        y, x = np.ogrid[:self.rows, :self.columns]
        for start, row, column, color in self.drops:
            t = min(1, (now - start) / p["seconds"])
            delta = np.hypot((y - row) * 1.10, x - column) - 23 * t
            level = np.exp(-.5 * (delta / .72) ** 2)
            if p["echo"]:
                level += .36 * np.exp(-.5 * ((delta + 2.7) / .63) ** 2)
            strength = (1 - t) ** 1.4
            grid += level[:, :, None] * strength * color
            pad += np.array(color) * strength * math.exp(-t * 6)
        return ([[tuple(map(int, v)) for v in row] for row in np.minimum(255, grid)],
                tuple(map(int, np.minimum(255, pad))))

    def _music(self, p):
        self.source.gain, self.source.release = p["gain"], p["release"]
        bands = self.source.bands
        heights = bands.reshape(22, 5).max(axis=1) * 6
        grid = []
        for r in range(self.rows):
            up = 5 - min(r, 5)  # rows below the keys (V4 underglow) follow the bottom key row
            color = gradient(p["colors"], up / 5)
            grid.append([tuple(int(v * min(1, max(0, float(heights[min(c, 21)]) - up))) for v in color)
                         for c in range(self.columns)])
        bass = float(bands[:27].max())
        return grid, tuple(int(v * bass) for v in gradient(p["colors"], bass))
