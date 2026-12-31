"""Light in numbers for the window: how it falls beside a device, and what effects look like in small.

The devices in the pages show the real colors that the service sends. Only the small previews are drawn here, by
the same engine as the lights, each with its own copy because an engine fades from one look to the next.
"""
import functools
import math

import numpy as np

from ..core import ambient, looks, scene
from ..core.layout import GROUPS, NAMES
from ..engine import native
from ..system import screen

AROUND = 420.  # mm beside a device that its light reaches
TYPED = "THEQUICKBROWNFOXJUMPSOVERTHELAZYDOG"  # for previews of effects that react to keys, 5 a second


class Glow:
    """The light one device throws on the desk around it, in the device's own coordinates."""
    def __init__(self, device):
        width, height = device.width + 2 * AROUND, device.height + 2 * AROUND
        self.area = -AROUND, -AROUND, width, height
        self.size = columns, rows = min(110, round(width / 14)), min(110, round(height / 14))
        x, y = np.meshgrid((np.arange(columns) + .5) * width / columns - AROUND, (np.arange(rows) + .5) * height / rows - AROUND)
        self.reach = np.zeros((rows * columns, len(device.leds)), np.float32)
        keys = device.kind in ("keyboard", "keypad")
        crowd = max(1, len(device.leds) / 30)  # a panel of 256 lights is one bright area, not 256 lamps
        for i, led in enumerate(device.leds):
            # Light on the edge shines sideways onto the desk, light under keys mostly upward.
            edge = any(min(px, py, device.width - px, device.height - py) < 1 for px, py in led.points)
            strength, wide = (.6, 28.) if edge else (.055, 20.) if keys else (.5 / crowd, 24.)
            for px, py in led.points:
                d2 = (x - px) ** 2 + (y - py) ** 2
                self.reach[:, i] += (strength / max(1, len(led.points) / 14) * (
                    np.exp(-d2 / (2 * wide ** 2)) + .07 / (1 + d2 / (3.4 * wide) ** 2) ** 1.5)).ravel()
        # Fade out before the border, so that no edge of the picture shows.
        border = np.minimum.reduce([x + AROUND, y + AROUND, width - AROUND - x, height - AROUND - y]) / (.45 * AROUND)
        self.reach *= np.clip(border, 0, 1).astype(np.float32).reshape(-1, 1) ** 1.5

    def picture(self, colors):
        """colors: (lights, 3), 0 to 1. Square roots of the light, so that 8 bits are enough in the dark. The result stays
        below 1 and keeps its hue, however many lights meet in one place."""
        total = self.reach @ colors.astype(np.float32) ** 2.2
        return np.sqrt(total / (1 + 1.6 * total.max(1, keepdims=True))).reshape(self.size[1], self.size[0], 3)


def frame_cells(device):
    """The place of each light in the frames of this device."""
    return np.array([led.row * device.columns + led.column for led in device.leds])


def colors_of(frame, cells):
    return np.frombuffer(frame, np.uint8).reshape(-1, 3)[cells].astype(np.float32) / 255


def covered(data, layer, device, found=None):
    """Which lights of a device a layer covers, as an array of True and False. `found` is regions.lights(), for layers limited to one."""
    on = np.zeros(len(device.leds), bool)
    if "lights" not in layer:
        return ~on
    at = {(led.row, led.column): i for i, led in enumerate(device.leds)}
    # drawable() replaces the user's groups and regions by their lights.
    for part in looks.drawable(data, {"tempo": 1, "layers": [{**layer, "on": True, "when": ""}]}, found=found)["layers"][0]["lights"]:
        if part.get("device", device.id) != device.id:
            continue
        cells = [NAMES[key] for key in part.get("keys", ()) if key in NAMES] + [tuple(c) for c in part.get("cells", ())]
        if part.get("group") in scene.KINDS:
            on[:] |= device.kind == scene.KINDS[part["group"]]
        elif "group" in part:
            cells += GROUPS.get(part["group"], [])
        elif not {"keys", "cells"} & part.keys():
            on[:] = True
        on[[at[cell] for cell in cells if cell in at]] = True
    return on


def test_sound(now):
    """Levels that stand in for music, at 112 beats a minute: a kick, a moving melody and hi-hats."""
    beat, x = now * 112 / 60, np.linspace(0, 1, 32)
    level = .95 * math.exp(-5 * (beat % 1)) * np.exp(-(x / .13) ** 2)
    for i, speed in enumerate((.25, .5, 1.)):
        middle = .3 + .13 * i + .1 * math.sin(int(beat * speed) * 2.4)
        level += .6 * math.exp(-2.2 * (beat * speed % 1)) * np.exp(-((x - middle) / .07) ** 2)
    return np.clip(level + .5 * math.exp(-9 * ((beat + .5) % 1)) * np.exp(-((x - .9) / .1) ** 2) + .05, 0, 1)


def test_music(now):
    """What the engine hears in it: three bars with the kick, one that builds up without it, and four chords."""
    beat, chords = now * 112 / 60, ((0, 4, 7), (9, 0, 4), (5, 9, 0), (7, 11, 2))
    since, place, builds = beat % 1, beat % 16, beat % 16 >= 12
    kick, snare = 0. if builds else .95 * math.exp(-4 * since), .8 * math.exp(-5 * since) if int(beat) % 2 or builds else 0.
    hat, tune = .7 * math.exp(-9 * ((beat + .5) % 1)), .2 + .6 * math.exp(-1.5 * (beat * 2 % 1)) * (int(beat * 2) * 7 % 5 > 1)
    notes, levels = [0.] * 12, np.interp(np.linspace(0, 1, 24), np.linspace(0, 1, 32), test_sound(now))
    for i, note in enumerate(chords[int(beat / 4) % 4]):
        notes[note] = 1 - .15 * i
    # on the keys: the chord from C3 on, and a tune of two notes a beat above it
    keys, presses, eighth = [0.] * 61, [0] * 61, int(beat * 2)
    for i, note in enumerate(chords[int(beat / 4) % 4]):
        keys[12 + note], presses[12 + note] = 1 - .2 * (beat / 4 % 1), int(beat / 4) + 1
    high = 36 + (0, 4, 7, 9, 7, 6, 4, 2)[eighth % 8]
    keys[high], presses[high] = 1 - .4 * (beat * 2 % 1), eighth + 1
    side, x = .6 * math.sin(beat / 3), np.linspace(0, 2 * math.pi, 128)
    wave = .55 * np.sin(3 * x) + .3 * np.sin(7 * x + beat) + .15 * np.sin(12 * x)
    return native.Music(level=min(1, .5 + .4 * max(kick, snare)), energy=.55 + .02 * place, bass=max(kick, .3), middle=max(tune, .5 * snare), treble=max(hat, .05 * place),
                        kick=kick, snare=snare, hat=hat, tempo=112, beat=since, bar=beat / 4 % 1, sure=1, bright=.5, rough=.3, side=side, wide=.5,
                        drop=math.exp(-place) if beat > 16 else 0, chroma=tuple(notes), key=tuple(keys), presses=tuple(presses), left=tuple(levels * min(1, 1 - side)), right=tuple(levels * min(1, 1 + side)),
                        wave=tuple(wave), kicks=int(beat / 16) * 12 + min(12, int(place) + 1), snares=int(beat), hats=int(beat + .5))


def test_pointer(now):
    """A hand that crosses the screen in curves, faster and slower, and rests now and then."""
    way = now - .4 * math.sin(2 * now)
    return .5 + .45 * math.sin(1.1 * way), .5 + .42 * math.sin(1.7 * way + 1)


@functools.lru_cache(maxsize=2)
def test_screen(count):
    """A made-up picture of a monitor, never what is on the real one: an evening sky with a sun that wanders over a dark hill. Ten of them are a second."""
    monitor = screen.Monitor(0, 0, 1920, 1080, 597, 336)
    columns, rows = monitor.grid
    x, y = np.meshgrid(np.linspace(0, 1, columns), np.linspace(0, 1, rows))
    at = .5 + .42 * math.sin(count / 23)
    sky = np.stack([.2 + .8 * y, .1 + .35 * y, .55 - .2 * y], axis=2) + np.exp(-((x - at) ** 2 * 3 + (y - .55) ** 2) * 25)[..., None] * (1, .75, .3)
    picture = np.where((y > .8 + .1 * np.sin(4 * x + 1))[..., None], (.02, .12, .1), sky)
    colors = np.zeros((rows, columns, 4), np.uint8)
    colors[..., :3] = np.clip(picture[..., ::-1], 0, 1) * 255
    return screen.Seen((monitor,), (colors.tobytes(),), 0., count)


class Preview:
    """Layers playing in small on the user's devices, typed on and fed with sound where they react to that. `stage`: what else
    native.Engine should know of the desk."""
    def __init__(self, data, layers, devices, places, found=None, stage=None):
        self.devices, self.cells, self.typed, self.typed_on = devices, [frame_cells(d) for d in devices], None, devices[0]
        self.look = looks.drawable(data, {"tempo": 1., "layers": [{**layer, "when": ""} for layer in layers]}, found=found)
        self.standing = functools.lru_cache(maxsize=2)(lambda monitors, shows: ambient.placed(data, monitors, shows))
        self.engine = native.Engine(devices, places, layers=max(1, len(layers)), **stage or {})
        known = native.patterns()
        self.reacts = {kind for layer in layers if layer["pattern"] in known for kind in known[layer["pattern"]].hears}

    def draw(self, now):
        """The color of every light, device after device."""
        key = int(now * 5)
        if "pointer" in self.reacts:  # not the real one, which only the service reads
            self.engine.point(test_pointer(now), now)
        if "screen" in self.reacts:
            self.engine.see(test_screen(int(now * 10)), self.standing)
        if "sound" in self.reacts:
            self.engine.bands(test_sound(now))
            self.engine.music(test_music(now))
        if "keys" in self.reacts and key != self.typed:
            self._type(self.engine, key, now)
        self.typed = key
        frames = self.engine.render(self.look, now)
        return np.concatenate([colors_of(frames[d.id], cells) for d, cells in zip(self.devices, self.cells)])

    def _type(self, engine, key, now):
        device = self.typed_on
        cell = NAMES[TYPED[key % len(TYPED)]]
        if any((led.row, led.column) == cell for led in device.leds):
            engine.press(device.id, *cell, now)
        else:  # no key of that name: anywhere on it
            engine.press(device.id, *((led := device.leds[key * 7 % len(device.leds)]).row, led.column), now)


if __name__ == "__main__":  # python3 -m v4.window.light
    keyboard, pad = scene.BLACKWIDOW_V4, scene.GOLIATHUS
    data = {"groups": {"Move": [{"device": keyboard.id, "keys": ["W", "A", "S", "D"]}]}}
    count = lambda layer, device: int(covered(data, layer, device).sum())  # noqa: E731
    assert count({"pattern": "sync"}, keyboard) == 132 and count({"pattern": "sync", "lights": []}, keyboard) == 0
    assert count({"pattern": "sync", "lights": [{"group": "Move"}]}, keyboard) == 4 and count({"pattern": "sync", "lights": [{"group": "Move"}]}, pad) == 0
    assert count({"pattern": "sync", "lights": [{"device": pad.id}, {"group": "numpad"}]}, keyboard) == 17, "a number pad has 17 keys"
    assert count({"pattern": "sync", "lights": [{"group": "mousepads"}]}, keyboard) == 0 < count({"pattern": "sync", "lights": [{"group": "mousepads"}]}, pad), "a kind of device"
    green, red = {"pattern": "sync", "colors": [0x00FF00]}, {"pattern": "sync", "colors": [0xFF0000], "blend": "add", "lights": [{"group": "Move"}]}
    shown = Preview(data, [green, red], [keyboard, pad], scene.DESK)
    for i in range(60):
        colors = shown.draw(i / 30)
    w, e = ([(led.row, led.column) for led in keyboard.leds].index(NAMES[k]) for k in "WE")
    assert np.allclose(colors[w], [1, 1, 0], atol=.01) and np.allclose(colors[e], [0, 1, 0], atol=.01) and np.allclose(colors[-1], [0, 1, 0], atol=.01)
    glow = Glow(pad)
    light = glow.picture(np.ones((1, 3), np.float32))
    assert light.max() < 1 and max(light[0].max(), light[-1].max(), light[:, 0].max(), light[:, -1].max()) < .04, "the light ends inside its picture"
    lit = Glow(keyboard).picture(np.tile(np.float32([1, 0, .3]), (len(keyboard.leds), 1)))
    assert lit.max() < 1 and lit[..., 1].max() == 0 and (lit[..., 0] >= lit[..., 2]).all(), "pink light stays pink where it is brightest"
    print("ok")
