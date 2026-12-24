"""Plays the selected style on the whole desk with the native engine.

Effects are laid out in millimetres on the desk, so what leaves the keyboard reaches the next device when
it gets there. Each device goes one of three ways: "flow" takes part in that, "mirror" shows what the
keyboard shows at the same moment, and "own" runs a style of its own.
"""
from dataclasses import replace

from ..core import desk, scene, settings
from ..core.color import rgb
from . import native
from .effects import RAZER_GRIDS
from .inputs import Keys, Sound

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
    """The same calls as effects.Engine. Every light of every device has its own color here."""
    def __init__(self):
        self.style, self.source, self.waiting = None, None, []
        self.engines = {}  # {"desk" or a device id: Engine}
        self.single = native.Engine([scene.GOLIATHUS])  # for the colors Aurora can give a mousepad of its own

    def arrange(self, data, devices, leads):
        """Take over which devices there are, where they stand, which way each goes and how late each responds."""
        self.places, self.leads = desk.places(data["desk"], devices, everything=True), leads
        self.main = min(devices, key=lambda d: (d.kind != "keyboard", (d.rows, d.columns) not in RAZER_GRIDS))
        self.ways = {name: data["devices"].get(name, settings.DEVICE) for name in self.places}
        width, depth = desk.size(data["desk"])
        area = -width / 2, -depth / 2, width / 2, depth / 2
        groups = {"desk": [name for name, way in self.ways.items() if way["mode"] != "own"]}
        groups.update({name: [name] for name, way in self.ways.items() if way["mode"] == "own"})
        shown = {name: replace(device, leds=desk.open_side(device, place, [
            other for key, other in self.places.items() if key != name]))
            if len(device.leds) == 1 and device.width > desk.STRETCH else device for name, (device, place) in self.places.items()}
        spots = {name: place for name, (_, place) in self.places.items()}
        for key in self.engines.keys() - {key for key, names in groups.items() if names}:
            del self.engines[key]
        for key, names in groups.items():
            names.sort(key=lambda name: name != self.main.id)  # the engine wants the main device first
            if names:
                where = [shown[name] for name in names], spots, area, leads
                self.engines[key].arrange(*where) if key in self.engines else self.engines.update({key: native.Engine(*where)})
        self.keys = {(led.row, led.column): points[0] for led, points in scene.on_desk(*self.places[self.main.id])}
        self.copies = {device.id: neighbors(device) for device in devices if device.kind == "keyboard"}

    def select(self, style, now=0.):
        self.style = style
        wanted = {style, *(way["style"] for way in self.ways.values() if way["mode"] == "own")} if style else set()  # None: the end
        # ponytail: one source at a time, so with Music on one device, Water Drop on another reacts to clicks only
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

    def frames(self, data, now):
        """{device id: its colors, row by row}"""
        while isinstance(self.source, Keys) and self.source.pressed:
            self.press(self.source.pressed.popleft())
        for x, y in self.waiting:
            for engine in self.engines.values():
                engine.touch(x, y, now)
        self.waiting, found = [], {}
        for key, engine in self.engines.items():
            style = self.style if key == "desk" else self.ways[key]["style"]
            if style == "music" and isinstance(self.source, Sound):
                self.source.gain, self.source.release = data["music"]["gain"], data["music"]["release"]
                engine.bands([float(v) for v in self.source.bands])
            found.update(engine.render(look(style, data), now))
        for name, copies in self.copies.items():
            frame = bytearray(found[name])
            for cell, source in copies:
                frame[3 * cell:3 * cell + 3] = frame[3 * source:3 * source + 3]
            found[name] = bytes(frame)
        for name, (device, _) in self.places.items():
            color, way = None, self.ways[name]["mode"]
            if way == "mirror" and name != self.main.id:
                color = self.cell(found, FOLLOWED)
            elif way == "flow" and self.style == "aurora" and device.kind == "mousepad":
                color = self.aurora(data["aurora"], found, now + self.leads[name])
            if color:
                found[name] = color * (device.rows * device.columns)
        return found

    def cell(self, found, place):
        """The color of one key of the main device, or of its first light if it has no such key."""
        row, column = place
        at = 3 * (row * self.main.columns + column) if row < self.main.rows and column < self.main.columns else 0
        return found[self.main.id][at:at + 3]

    def aurora(self, p, found, now):
        """Per-Key Aurora has settings of its own for the mousepad. None: it takes part like any other device."""
        mode, pad = p["pad"]["mode"], p["pad"]
        if mode == "solid":
            return bytes(rgb(pad["solid"]))
        if mode == "key":
            return self.cell(found, pad["key"])
        if mode == "cycle":
            colors, seconds = pad["colors"], pad["seconds"]
            return self.single.render(
                {"pattern": "drift", "colors": colors, "seconds": max(.5, seconds / len(colors)), "randomness": 1.} if pad["shuffle"]
                else {"pattern": "sync", "colors": colors, "seconds": seconds}, now)[scene.GOLIATHUS.id][:3]
        if p["constant"] or p["hold"] or p["random_next"]:
            return self.cell(found, FOLLOWED)
        return None


def neighbors(device):
    """[(cell, the cell to copy)] for cells without a known light, so an unknown one is not dark."""
    known, found = {led.row * device.columns + led.column for led in device.leds}, []
    for cell in range(device.rows * device.columns):
        if cell not in known:
            column = cell % device.columns
            found.append((cell, cell - 1 if column else cell - device.columns if cell else min(known)))
    return found
