"""Plays the selected style on the whole desk with the native engine.

Effects are laid out in millimetres on the desk, so what leaves the keyboard reaches the next device when
it gets there. Each device goes one of three ways: "flow" takes part in that, "mirror" shows what the
keyboard shows at the same moment, and "own" runs a style of its own.
"""
from dataclasses import replace

from ..core import desk, scene, settings
from ..core.color import rgb
from . import native
from .inputs import Keys, Sound

MAIN, PAD = scene.BLACKWIDOW_V4, scene.GOLIATHUS
FOLLOWED = 3, 7  # H, in the middle of the keyboard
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


class Player:
    """The same calls as effects.Engine, plus arrange() and touch()."""
    def __init__(self):
        self.style, self.source, self.waiting = None, None, []
        self.engines = {}  # {"desk" or a device id: Engine}
        self.single, self.lead = native.Engine([PAD]), 0.
        self.resize(6, 22)

    def resize(self, rows, columns):
        self.rows, self.columns = rows, columns

    def arrange(self, data):
        """Take over where the devices stand and which way each of them goes."""
        self.data = data
        self.places = desk.places(data["desk"], [MAIN, PAD], everything=True)
        self.ways = {name: data["devices"].get(name, settings.DEVICE) for name in self.places}
        width, depth = desk.size(data["desk"])
        area, early = (-width / 2, -depth / 2, width / 2, depth / 2), {PAD.id: self.lead}
        groups = {"desk": [name for name, way in self.ways.items() if way["mode"] != "own"]}
        groups.update({name: [name] for name, way in self.ways.items() if way["mode"] == "own"})
        shown = {name: replace(device, leds=desk.open_side(device, place, [
            other for key, other in self.places.items() if key != name])) if len(device.leds) == 1 else device
            for name, (device, place) in self.places.items()}
        spots = {name: place for name, (_, place) in self.places.items()}
        for key in self.engines.keys() - {key for key, names in groups.items() if names}:
            del self.engines[key]
        for key, names in groups.items():
            names.sort(key=lambda name: name != MAIN.id)  # the engine wants the main device first
            if names and key in self.engines:
                self.engines[key].arrange([shown[name] for name in names], spots, area, early)
            elif names:
                self.engines[key] = native.Engine([shown[name] for name in names], spots, area, early)
        self.keys = {(led.row, led.column): points[0] for led, points in scene.on_desk(*self.places[MAIN.id])}

    def styles(self):
        return {self.style, *(way["style"] for way in self.ways.values() if way["mode"] == "own")}

    def select(self, style, now=0.):
        self.style = style
        wanted = self.styles() if style else set()  # None: the service ends
        kind = Sound if "music" in wanted else Keys if "drop" in wanted else None
        if type(self.source) is not (kind or type(None)):
            if self.source:
                self.source.stop.set()
            self.source = kind() if kind else None

    def press(self, place):
        """A key clicked on screen counts as pressed, for the styles that react to keys."""
        if place in self.keys:
            self.touch(self.keys[place])

    def touch(self, point):
        """The same anywhere on the desk, in mm."""
        self.waiting.append(point)

    def frame(self, data, now, lead=0.):
        """(keyboard rows of (r, g, b), mousepad color). `lead` runs the pad ahead, as it responds late there."""
        if lead != self.lead:
            self.lead = lead
            self.arrange(self.data)
        while isinstance(self.source, Keys) and self.source.pressed:
            self.press(self.source.pressed.popleft())
        for x, y in self.waiting:
            for engine in self.engines.values():
                engine.touch(x, y, now)
        self.waiting = []
        frames = {}
        for key, engine in self.engines.items():
            style = self.style if key == "desk" else self.ways[key]["style"]
            if style == "music":
                p = data["music"]
                self.source.gain, self.source.release = p["gain"], p["release"]
                engine.bands([float(v) for v in self.source.bands])
            frames.update(engine.render(look(style, data), now))
        grid = native.grid(frames[MAIN.id], MAIN.columns)
        for row in grid:
            row.extend([row[-1]] * (self.columns - len(row)))
        pad = tuple(frames[PAD.id][:3])
        if self.ways[PAD.id]["mode"] == "mirror":
            pad = grid[FOLLOWED[0]][FOLLOWED[1]]
        elif self.ways[PAD.id]["mode"] == "flow" and self.style == "aurora":
            pad = self._aurora_pad(data["aurora"], grid, pad, now + lead)
        return [row[:self.columns] for row in self._neighbors(grid)[:self.rows]], pad

    def _aurora_pad(self, p, grid, pad, now):
        """Per-Key Aurora has settings of its own for the mousepad."""
        mode = p["pad"]["mode"]
        if mode == "solid":
            return rgb(p["pad"]["solid"])
        if mode == "key":
            return grid[p["pad"]["key"][0]][p["pad"]["key"][1]]
        if mode == "cycle":
            colors, seconds = p["pad"]["colors"], p["pad"]["seconds"]
            return tuple(self.single.render(
                {"pattern": "drift", "colors": colors, "seconds": max(.5, seconds / len(colors)), "randomness": 1.} if p["pad"]["shuffle"]
                else {"pattern": "sync", "colors": colors, "seconds": seconds}, now)[PAD.id][:3])
        if mode == "shared" and (p["constant"] or p["hold"] or p["random_next"]):
            return grid[FOLLOWED[0]][FOLLOWED[1]]
        return pad

    @staticmethod
    def _neighbors(grid):
        """Cells without a known light repeat the light beside them, so an unknown one is not dark."""
        known = {(led.row, led.column) for led in MAIN.leds}
        for r, row in enumerate(grid):
            for c in range(len(row)):
                if (r, c) not in known:
                    row[c] = row[c - 1] if c else grid[r - 1][c] if r else row[c + 1]
        return grid
