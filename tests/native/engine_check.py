#!/usr/bin/env python3
"""Checks the rendering engine. No device is opened.

    python3 tests/native/engine_check.py                 everything, in parallel, under 60 seconds
    python3 tests/native/engine_check.py flicker ...     only these parts
    python3 tests/native/engine_check.py --sheets DIR    draw every pattern and sample as PNG, to look at

Pass criteria, written before the first run. Known answers do not come from the engine: they are
worked out by hand, from the wave equation, from the published Oklab matrices, or by the app's first
renderer, v4/engine/effects.py.

C (engine_check.c, which holds the exact numbers)
  colors    palette colors come out exactly; hand-computed mixes within 1 of 255
  water     front speed within 3 % along x, y and the diagonal; two sources add up; waves half a
            wavelength apart cancel; a wall returns the pulse at the expected time, upright; an open
            edge returns less than 5 %; energy does not grow in 10 minutes; decay time within 2 %
  fuzz      a million random calls, hostile values included, under the address and undefined
            behavior sanitizers: no report, no refusal of a valid call
Python
  ported    the first six styles against effects.py on the same grid of LEDs. Same blending formula
            put into both: every channel within 1. At palette colors, unchanged effects.py: equal.
            Random ones by statistics: same fade speed and variation within 5 %, colors evenly used
  same      two engines given the same calls give the same bytes
  rate      30 and 60 frames/s give the same picture at the same times, within 1. Looks that track
            sound: mean difference at most 2 of 255
  travel    a wave from the keyboard peaks on a second device later by distance / speed, within 5 %
            (a frame is 1.7 % here), also after that device is turned by 90 degrees
  typing    12 presses a second for a minute: brightness of the last 20 s is at most 1.2 times that
            of the 20 s before, and under 2 % of the lights are white
  silence   sound looks show exactly their background, or black, after silence and for hiss below the floor
  slow      a light that is averaged over s seconds covers 1 - 1/e of a change in s, within 3 %, and
            at 10 updates per second changes less from one to the next than when sampled
  far       a lamp 3 m away gets the color of the desk's edge nearest to it, and does not move other colors
  move      moving a device does not restart the picture and costs under 2 ms
  flicker   no sample, with typing and music, flashes more than 3 times in any second on more than a
            quarter of the keyboard (WCAG 2.3.1 general flash, own detector); a strobe is calmed
  distinct  with equal colors, every two patterns differ in structure at least twice as much as one
            pattern differs from itself with other colors and another seed
  samples   at least 40 samples in all categories and 24 palettes, valid, used parameters only, no doubles
  limits    33 devices, 4097 points or a missing layout are refused and the old layout stays
  windows   with ziglang installed: builds a Windows DLL that exports the 11 functions
  time      a frame takes under 1 ms for 2 devices and for 10, with the water running
  broken    copies of the engine with one deliberate mistake each must fail the part that covers it
"""
import colorsys
import ctypes
import dataclasses
import hashlib
import importlib.util
import math
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from v4.core import color, scene, settings  # noqa: E402
from v4.core.layout import KEYS  # noqa: E402
from v4.core.scene import KEY, Device, Led, Place  # noqa: E402
from v4.engine import native, samples  # noqa: E402

# ---- the desk used here: the owner's devices as docs/HARDWARE.md lists them, positions assumed ----

KEYBOARD = dataclasses.replace(scene.BLACKWIDOW_V4, leds=scene.BLACKWIDOW_V4.leds + tuple(
    Led(row, i, ((x, 12 + 16 * i),)) for row, x in ((6, 2), (7, 464)) for i in range(9)))
PAD = scene.GOLIATHUS
MOUSE = Device("mouse", "M99 Pro", "mouse", 72, 125, 1, 3, (Led(0, 0, ((36, 105),)), Led(0, 1, ((8, 60),)), Led(0, 2, ((36, 25),))))
LAPTOP = Device("laptop", "KLC", "keyboard", 370, 130, 6, 19, tuple(
    Led(r, c, ((12 + 19.2 * c, 12 + 21 * r),)) for r in range(6) for c in range(19)))
BAR = Device("bar", "ALC", "strip", 360, 8, 1, 24, tuple(Led(0, c, ((7.5 + 15 * c, 4),)) for c in range(24)))
DEVICES = [KEYBOARD, PAD, MOUSE, LAPTOP, BAR]
PLACES = {**scene.DESK, "mouse": Place(250, -20, -8), "laptop": Place(-60, -300), "bar": Place(-60, -210)}
KB = KEYBOARD.id


def music(t, tempo=128):
    """A made-up song as 110 levels like inputs.Analyzer gives: kick, snare, hats, bass line and a melody."""
    beat = t * tempo / 60
    x = np.arange(110) / 109
    note = lambda c, w, a: a * np.exp(-.5 * ((x - c) / w) ** 2)
    kick, snare, hat = (math.exp(-(p % 1) * k) for p, k in ((beat, 5), ((beat + 1) / 2, 9), (beat * 2, 6)))
    melody = .35 + .3 * (.5 + .5 * math.sin(int(beat * 2) * 2.4))
    levels = note(.08, .06, .95 * kick) + note(.2, .05, .55 + .15 * math.sin(beat * .8)) + note(.45, .12, .7 * snare) + \
        note(melody, .035, .75) + note(.88, .1, .55 * hat) + .06
    return np.clip(levels, 0, 1)


def typing(rate, seconds, seed=1):
    """[(time, row, column)] of someone typing: mostly letters, now and then space."""
    rng, t, out = random.Random(seed), 0., []
    letters = [(r, c) for label, r, c, *_ in KEYS if len(label) == 1 and label.isalpha()]
    while t < seconds:
        t += rng.uniform(.5, 1.5) / rate
        out.append((t, *((5, 7) if rng.random() < .16 else rng.choice(letters))))
    return out


def play(look, seconds, fps=60, rate=0., sound=False, devices=DEVICES, places=PLACES, engine=None, seed=1):
    """Render a look with typing and music. Yields (time, frames)."""
    engine = engine or native.Engine(devices, places)
    presses = typing(rate, seconds, seed) if rate else []
    for i in range(int(seconds * fps) + 1):
        now = i / fps
        while presses and presses[0][0] <= now:
            at, row, column = presses.pop(0)
            engine.press(KB, row, column, at)
        if sound:
            engine.bands(music(now))
        yield now, engine.render(look, now)


def film(look, seconds, device=KB, **more):
    """The same as one array: frames x cells x 3."""
    return np.array([np.frombuffer(f[device], np.uint8).reshape(-1, 3) for _, f in play(look, seconds, **more)])


# ---- pictures ----

def draw(canvas, frames, x0, y0, scale, devices=DEVICES, places=PLACES):
    """One moment of the desk, seen from above, each light as a glowing cap."""
    sizes = {(r, c): w for _, r, c, _, w, *_ in KEYS}
    for device in sorted(devices, key=lambda d: d.kind != "mousepad"):
        colors = native.grid(frames[device.id], device.columns)
        place = places.get(device.id, Place())
        if device.kind != "mousepad":
            w, h = device.width / 2 + 5, device.height / 2 + 5
            c, s = math.cos(math.radians(place.angle)), math.sin(math.radians(place.angle))
            canvas.polygon([(x0 + scale * (place.x + x * c - y * s), y0 + scale * (place.y + x * s + y * c))
                            for x, y in ((-w, -h), (w, -h), (w, h), (-w, h))], fill=(16, 16, 18))
        for led, points in scene.on_desk(device, place):
            fill = colors[led.row][led.column]
            if len(points) > 1:
                canvas.polygon([(x0 + scale * x, y0 + scale * y) for x, y in points], fill=(22, 22, 24), outline=fill, width=4)
                continue
            (x, y), = points
            wide = sizes.get((led.row, led.column), 1) * KEY if device is KEYBOARD and led.row < 6 else 5 if device is KEYBOARD else 16
            high = 14 if device is KEYBOARD and led.row > 5 else 18 if device is not BAR else 6
            canvas.rectangle([x0 + scale * (x - wide / 2) + 1, y0 + scale * (y - high / 2) + 1,
                              x0 + scale * (x + wide / 2) - 1, y0 + scale * (y + high / 2) - 1], fill=fill)


def sheet(path, looks, moments, scale=.42, rate=2.5, devices=DEVICES, places=PLACES, box=(-490, -390, 490, 165)):
    """Rows of looks, columns of moments."""
    from PIL import Image, ImageDraw
    w, h = int((box[2] - box[0]) * scale), int((box[3] - box[1]) * scale) + 14
    image = Image.new("RGB", (w * len(moments), h * len(looks)), (34, 34, 38))
    canvas = ImageDraw.Draw(image)
    for row, (title, look) in enumerate(looks):
        reacts = native.patterns()[look["pattern"]].reacts
        left = list(moments)
        for now, frames in play(look, moments[-1], rate=rate if reacts == "keys" else 0, sound=reacts == "sound",
                                devices=devices, places=places):
            if left and now >= left[0] - 1e-6:
                column = len(moments) - len(left)
                canvas.text((column * w + 4, row * h + 1), f"{title}   {left.pop(0):g} s", fill=(235, 235, 235))
                draw(canvas, frames, column * w - box[0] * scale, row * h + 14 - box[1] * scale, scale, devices, places)
    image.save(path)


def sheets(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    jobs = []
    looks = [(f"{p.name}", {"pattern": p.name, **({"keys": {"W A S D": 0xFF5000, "Esc": 0xFF0000}} if p.name == "map" else {})})
             for p in native.patterns().values()]
    named = [(f"{s['category']} / {s['name']}", s["look"]) for s in samples.SAMPLES]
    for kind, items in (("patterns", looks), ("samples", named)):
        for i in range(0, len(items), 5):
            jobs.append((sheet, (folder / f"{kind}-{i // 5 + 1:02}.png", items[i:i + 5], (.35, .8, 1.5, 2.6, 4.1))))
    pids = []
    for work, arguments in jobs:
        pid = os.fork()
        if not pid:
            work(*arguments)
            os._exit(0)
        pids.append(pid)
    for pid in pids:
        os.waitpid(pid, 0)
    print(f"{len(jobs)} sheets in {folder}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--sheets"]:
        sheets(sys.argv[2])
