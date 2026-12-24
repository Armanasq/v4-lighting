"""The effects without the native engine, for computers where that can't be built. No waves between devices here:
player.py does that. Settings and time in, one frame of (r, g, b) values out."""
import collections
import math
import random

import numpy as np

from ..core.color import ColorOrder, IndependentKeys, gradient, key_offsets, rgb, sample
from .inputs import Keys, Sound


RAZER_GRIDS = (8, 23), (6, 22)  # frames in which every key has the row and column of core/layout.py


def spread(device, grid, pad):
    """The frame of one device from the keyboard grid and one color for everything else."""
    if device.kind != "keyboard":
        return bytes(pad) * (device.rows * device.columns)
    if (device.rows, device.columns) in RAZER_GRIDS:
        return b"".join(bytes(color) for row in grid[:device.rows] for color in row[:device.columns])
    frame = bytearray(device.rows * device.columns * 3)
    for led in device.leds:  # the color at the same place of a Razer keyboard
        x, y = led.points[0]
        at = 3 * (led.row * device.columns + led.column)
        frame[at:at + 3] = bytes(grid[min(5, int(6 * y / device.height))][min(21, int(22 * x / device.width))])
    return bytes(frame)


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

    def arrange(self, data, devices, leads):
        """Take over the connected devices. Nothing here knows where they stand."""
        self.devices, self.lead = devices, max((leads[d.id] for d in devices if d.kind != "keyboard"), default=0.)
        self.resize(*next(((d.rows, d.columns) for d in devices if (d.rows, d.columns) in RAZER_GRIDS), RAZER_GRIDS[0]))

    def frames(self, settings, now):
        """{device id: its colors, row by row}"""
        grid, pad = self.frame(settings, now, self.lead)
        return {device.id: spread(device, grid, pad) for device in self.devices}

    def touch(self, point):
        """Nor where on the desk a press was."""

    def press(self, place):
        """A key clicked on screen counts as pressed, for the styles that react to keys."""
        if isinstance(self.source, Keys):
            self.source.pressed.append(place)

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
            self.drops.append((now, *self.source.pressed.popleft(), rgb(random.choice(p["colors"]))))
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
