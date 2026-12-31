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
  rate      30 and 60 frames/s give the same picture at the same times, within 1. With sound the mean
            difference is at most 2 of 255 while attack and release are 0, and 5 with them. (It was to be
            2 for both. Up to 3.7 came out, and vanished with attack and release at 0: a frame applies
            them to the newest level over all the time since the last frame.)
  travel    a wave from the keyboard peaks on a second device later by distance / speed, within 5 %
            (a frame is 1.7 % here), also after that device is turned by 90 degrees
  crossing  two drops 400 mm apart, water as it comes, in light (values above or below the resting water):
            where both crests arrive together at least 1.3 times what one gives there; where a crest meets the
            other's trough at most .7 times; beyond the meeting point each goes on: the first peak behind it is
            as bright and as late as alone, within 5 % and 0.02 s
  first     a touch before the first frame, or together with a new look, shows
  typing    12 presses a second for a minute: brightness of the last 20 s is at most 1.2 times that
            of the 20 s before, and under 2 % of the lights are white
  silence   sound looks show exactly their background, or black, after silence and for hiss below the floor. Not those of
            native/music.h, which stay lit: tests/music_scenes_check.py says how
  slow      a light that is averaged over s seconds covers 1 - 1/e of a change in s, within 3 %, and
            at 10 updates per second changes less from one to the next than when sampled
  far       lamps 1 to 5 m away change nothing on the desk, in any pattern. In patterns that are laid out on the
            desk and have an end there, a lamp 3 m away gets the color of the desk's edge nearest to it
  room      written before the engine could do it. Times are distance / speed, by hand; `arrival` is when a light first
            shows 10 % of its own largest change
    arrival   water, drop, ripple, shockwave and bass rings from the desk reach lamps at 1, 2.5 and 5 m, and one
              3.2 m away diagonally, within 5 %. The traveling wave shows there what the keyboard showed distance / speed ago
    visible   the peak 5 m away is at least 20 % of that at the desk's edge
    seam      a light 650 mm from the drop shows the same whether the desk ends behind it or before it: arrival
              within 0.03 s, peak within 15 %
    crossing  two drops that meet at a lamp off the desk: crest on crest at least 1.3 times one, crest in trough at most .7
    coming in a drop 2.5 m away reaches the keyboard within 5 % of distance / speed, with at least 20 % of the light
              that a drop 700 mm away on the desk gives there. A ring that comes from 3 m away is wide, so over the
              desk it fades little: 1300 mm further its height is sqrt(2.35 / 3.65) = .80 of before, so in light at least half
    typing    ten more presses a second do not take a ring away before it gets to a lamp 5 m away: still at least
              half of what a press alone gives there
    scanner   with `room` it passes the four places in order, at times proportional to their distance, within 5 %
    one color a 3 m strip of one color shows a passing wave with at least half the light of a lamp in its middle
  height    written before the first run. Lamps beside, over and under the desk, x, y, z in mm from the middle of its top
    flat      given as places at height 0, everything has the same bytes as given without, in every pattern
    arrival   water, drop, ripple, shockwave and bass rings from the middle of the desk reach lamps 1500 straight above, at (0, -1500, 2000),
              that is 2500 away, and at (900, 0, -740), 1165 away, within 5 % of distance / speed. Pressed on a key of a keyboard that itself
              stands 600 higher, a ring reaches a lamp 1500 straight above that key after 1500 / speed
    distance  Rings of color, Spiral at the same bearing: a lamp at (0, -1200, 1600) shows what one at (0, -2000, 0) shows, within 1
    under     a strip 28 under the desk's edge shows a wave of water as one that lies there does, within 3 of 255 on average
    picture   a room whose lamps are 200 apart from 0 to 1600 above the desk on the back, the left and the right wall. Fire with `room`: every wall
              is brighter in its lower half than in its upper one. Rain with `room`: the light of 400 further down follows, as in the picture's
              own speed, later and not earlier. Scanner upward (direction 270) with `room`: all walls at one height together, within 1
  move      moving a device around and back leaves the others as if it had never moved.
            (Was: the same bytes after 6 s. While flashing is calmed the smoothing remembers, less every 2 s,
            so then within 2 of 255 after 15 s)
  flicker   no sample, with typing and music, flashes more than 3 times in any second on more than a
            quarter of the keyboard at once (WCAG 2.3.1, general and red flash, own detector)
  strobe    the detector counts known flashes right; a strobe of 7.5 flashes a second is calmed
  pointer   on a grid the light is brightest where the pointer is, at five places by hand
  distinct  with equal colors, every two patterns lie apart, on at least 3 of about 140 measures of shape and
            movement, by twice as much as either varies over four films in two palettes with four seeds.
            Two such groups of the same pattern must not (on fewer than any two patterns).
            Without the games: each takes another course every time, so its films are not alike, and
            games_scene_check.py distinct tells them from all other patterns in another way
  samples   at least 40 samples in all categories and 24 palettes, valid, used parameters only, no doubles
  layers    colors mixed by hand come out, within 1 where they are blended; masks, see-through layers,
            Follow, tempo and brightness do what engine.h says; a layer that moves keeps its state
  limits    33 devices, 4097 points or a missing layout are refused and the old layout stays; damaged
            values in a look are left out
  windows   with ziglang installed: builds a Windows DLL that exports exactly the functions of engine.h
  time      a frame takes under 1 ms of processor time for 2 devices and for 10, with the water
            running; moving a device under 2 ms
  broken    copies of the engine with one deliberate mistake each must fail the part that covers it
"""
import collections
import concurrent.futures
import dataclasses
import hashlib
import importlib.util
import json
import math
import multiprocessing
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests/support")]
from v4.core import color, savers, scene, settings  # noqa: E402
from v4.core.layout import KEYS  # noqa: E402
from v4.core.scene import KEY, Device, Led, Place  # noqa: E402
from v4.engine import native, samples  # noqa: E402
from made_music import Song  # noqa: E402

# ---- the desk used here: the owner's devices as docs/HARDWARE.md lists them, positions assumed ----

KEYBOARD = scene.BLACKWIDOW_V4
PAD = scene.GOLIATHUS
MOUSE = Device("mouse", "M99 Pro", "mouse", 72, 125, 1, 3, (Led(0, 0, ((36, 105),)), Led(0, 1, ((8, 60),)), Led(0, 2, ((36, 25),))))
LAPTOP = Device("laptop", "KLC", "keyboard", 370, 130, 6, 19, tuple(
    Led(r, c, ((12 + 19.2 * c, 12 + 21 * r),)) for r in range(6) for c in range(19)))
BAR = Device("bar", "ALC", "strip", 360, 8, 1, 24, tuple(Led(0, c, ((7.5 + 15 * c, 4),)) for c in range(24)))
DEVICES = [KEYBOARD, PAD, MOUSE, LAPTOP, BAR]
PLACES = {**scene.DESK, "mouse": Place(250, -20, -8), "laptop": Place(-60, -300), "bar": Place(-60, -210)}
KB = KEYBOARD.id
HOME = (-500, -400, 500, 200)  # a desk around all of them
SONG = Song(7, bpm=112, parts=(("groove", 2), ("build", 1), ("loud", 2), ("quiet", 2), ("silence", 1), ("groove", 3), ("loud", 2)))  # 28 s of what struct v4e_music tells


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


def hand(t):
    """Where a made-up mouse pointer is, 0 to 1: curves over the whole screen, now slow, now fast, in 30 straight pieces a second, so that
    it goes the same way however often it is asked."""
    def at(t):
        way = t - .4 * math.sin(2 * t)
        return .5 + .45 * math.sin(1.1 * way), .5 + .42 * math.sin(1.7 * way + 1)
    n = math.floor(30 * t + 1e-6)
    return tuple(a + (b - a) * (30 * t - n) for a, b in zip(at(n / 30), at((n + 1) / 30)))


def play(look, seconds, fps=60, rate=0., sound=0, devices=DEVICES, places=PLACES, engine=None, seed=1):
    """Render a look with typing and music. Yields (time, frames)."""
    engine = engine or native.Engine(devices, places)
    presses = typing(rate, seconds, seed) if rate else []
    for i in range(round(seconds * fps) + 1):
        now = i / fps
        while presses and presses[0][0] <= now:
            at, row, column = presses.pop(0)
            engine.press(KB, row, column, at)
        if sound:
            heard = math.floor(now * sound + 1e-6) / sound
            engine.bands(music(heard))
            engine.music(SONG.moment(heard))
        engine.point(hand(now), now)
        yield now, engine.render(look, now)


def layers_of(look):
    return look.get("layers", [look])


def reacts_to(look):
    """The inputs that a look needs: "keys", "sound"."""
    return {kind for layer in layers_of(look) for kind in native.patterns()[layer["pattern"]].hears}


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
        reacts = reacts_to(look)
        left = list(moments)
        for now, frames in play(look, moments[-1], rate=rate * ("keys" in reacts), sound=60 * ("sound" in reacts),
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


# ---- the checks: each part yields (passed, what was measured) ----

START = "spawn" if sys.platform == "win32" else "fork"  # Windows can't fork
LINUX_PARTS = "colors", "water", "fuzz", "broken"  # they compile with GCC and its sanitizers
ENGINE = Path(os.environ.get("V4_ENGINE") or native.SOURCES[0])  # `broken` points this at a damaged copy
native.SOURCES = [ENGINE, *native.SOURCES[1:]]
GRID = Device("grid", "Grid", "keyboard", 22 * KEY, 6 * KEY, 6, 22, tuple(
    Led(r, c, ((c * KEY, r * KEY),)) for r in range(6) for c in range(22)))
TALL = dataclasses.replace(GRID, leds=tuple(Led(k.row, k.column, ((k.points[0][0], 1.1 * k.points[0][1]),)) for k in GRID.leds))
SIX = [0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF]
LISTED = [r * 22 + c for _, r, c, *_ in KEYS]


def array(frame):
    return np.frombuffer(frame, np.uint8).reshape(-1, 3).astype(int)


def c_program(name, *flags):
    """engine_check.c, built once per engine and set of flags."""
    text = b"".join(p.read_bytes() for p in (ENGINE, *native.SOURCES[1:], ROOT / "tests/native/engine_check.c"))
    path = Path(tempfile.gettempdir()) / f"v4-engine-{os.getuid()}-{name}-{hashlib.sha256(text).hexdigest()[:12]}"
    if not path.exists():
        temp = path.with_suffix(f".{os.getpid()}")
        subprocess.run(["gcc", "-std=c11", "-g", "-Wall", "-Wextra", "-Werror", *flags, f'-DENGINE="{ENGINE}"', "-I", str(native.NATIVE),
                        "-o", temp, str(ROOT / "tests/native/engine_check.c"), "-lm"], check=True)
        temp.replace(path)
    return path


def c_part(*arguments, sanitize=False):
    flags = ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"] if sanitize else ["-O3"]
    done = subprocess.run([c_program("fuzz" if sanitize else "check", *flags), *map(str, arguments)], capture_output=True, text=True)
    for line in done.stdout.splitlines():
        yield line.startswith("PASS"), line[6:]
    if done.returncode and "FAIL" not in done.stdout:
        yield False, f"engine_check {arguments} stopped with {done.returncode}: {done.stderr[:1500]}"


def fuzz(seed):
    yield from c_part("fuzz", seed, 84000, sanitize=True)


def reference_blend(a, b, t):
    """Oklab from the published forward matrices (inverted by numpy), a cube for the curve, saturation restored."""
    first = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])
    second = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099], [.0259040371, .7827717662, -.8086757660]])
    x, y = (second @ np.cbrt(first @ (np.array(c) / 255) ** 3) for c in (a, b))
    mix = x * (1 - t) + y * t
    want, have = np.hypot(*x[1:]) * (1 - t) + np.hypot(*y[1:]) * t, np.hypot(*mix[1:])
    if 1e-9 < have < want:
        mix[1:] *= (want / have) ** .6
    linear = np.linalg.inv(first) @ (np.linalg.inv(second) @ mix) ** 3
    return tuple(int(math.floor(v * 255 + .5)) for v in np.cbrt(np.clip(linear, 0, 1)))


def reference_sample(palette, phase):
    at = phase % 1 * len(palette)
    i = int(at)
    return reference_blend(color.rgb(palette[i]), color.rgb(palette[(i + 1) % len(palette)]), at - i)


def reference_gradient(palette, t):
    at = min(1, max(0, t)) * (len(palette) - 1)
    i = int(at)
    return reference_blend(color.rgb(palette[i]), color.rgb(palette[min(i + 1, len(palette) - 1)]), at - i)


def old_and_new(style, times, device=GRID, change=(), source=None, feed=None, blend=True, more=()):
    """The same moments from effects.py and from the engine: two arrays, moments x cells x 3."""
    from types import SimpleNamespace
    from unittest import mock
    import first_renderer as effects
    values = json.loads(json.dumps(settings.DEFAULTS))
    values[style].update(change)
    old, new, look = effects.Engine(), native.Engine([device]), {**native.from_style(style, values), **dict(more)}
    old.style, old.last, old.phase, old.pad_phase = style, 0., 0., 0.  # not select(): that would open the keyboard
    old.source = SimpleNamespace(**source) if source else None
    result = [], []
    sample, gradient = (reference_sample, reference_gradient) if blend else (color.sample, color.gradient)
    with mock.patch.multiple(effects, sample=sample, gradient=gradient), mock.patch.object(color, "sample", sample):
        for now in times:
            if feed:
                feed(old, new, now)
            result[0].append(np.array(old.frame(values, now)[0], int).reshape(-1, 3))
            result[1].append(array(new.render(look, now)["grid"]))
    return np.array(result[0]), np.array(result[1])


def ported():
    def worst(a, b):
        return int(np.abs(a - b)[:, LISTED].max())
    times = np.arange(0, 12, .083)
    for style in ("sync", "ember", "ice"):
        yield (e := worst(*old_and_new(style, times))) <= 1, f"{style}: within {e} of the first renderer with the same blending"
        cycle = settings.DEFAULTS[style]
        exact = np.arange(24) * cycle["seconds"] / len(cycle["colors"])
        yield (e := worst(*old_and_new(style, exact, blend=False))) == 0, f"{style}: within {e} of the unchanged one at palette colors"

    def press(old, new, now):
        for at, row, column in ((.2, 3, 7), (.55, 1, 15), (.55, 5, 7), (1.3, 2, 2)):
            if now - .05 < at <= now:
                old.source.pressed.append(((row, column), ""))
                new.press("grid", row, column, now)
    for echo in (True, False):
        a, b = old_and_new("drop", np.arange(0, 3.2, .05), TALL, {"colors": [0x40A0FF], "echo": echo}, {"pressed": collections.deque()}, press)
        yield (e := worst(a, b)) <= 1 and a.max() > 200, f"drop, echo {echo}: within {e}"

    # inputs.Sound applies gain and release to the levels; or the look has them and the engine does it
    for gain, release, own in ((0, .14, 0), (0, .14, 1), (-12, .5, 1), (20, .05, 1)):
        level = np.zeros(110)

        def hear(old, new, now):
            level[:] = np.maximum(np.clip(music(now) + gain / 68, 0, 1), level * math.exp(-.05 / release))
            old.source.bands = level
            new.bands(music(now) if own else level)
        a, b = old_and_new("music", np.arange(0, 4, .05), source={"bands": np.zeros(110)}, feed=hear, more={"spread": 1, **({"gain": gain, "release": release} if own else {})})
        yield (e := worst(a, b)) <= 1 and a.max() > 200, f"music, gain {gain} dB, release {release} s, by {'the engine' if own else 'inputs.Sound'}: within {e}"

    # every key in palette order from a place of its own: find that place, then all moments must agree
    # (soft colors: full ones can change by more than 1 between two of the 6000 places tried)
    soft = [0xA08060, 0x60A080, 0x8060A0]
    a, b = old_and_new("aurora", times, change={"independent": False, "random_next": False, "colors": soft})
    circle = np.array([reference_sample(soft, p) for p in np.arange(6000) / 6000])
    step, offsets, off = times / settings.DEFAULTS["aurora"]["seconds"], [], 0
    for film_ in (a, b):
        offsets.append([])
        for key in range(film_.shape[1]):
            near = np.flatnonzero(np.abs(circle - film_[0, key]).max(axis=1) <= 2) / 6000
            wrong = [np.abs(circle[((step + p) * 6000).astype(int) % 6000] - film_[:, key]).max() for p in near]
            off = max(off, min(wrong, default=255))
            offsets[-1].append(near[int(np.argmin(wrong))] if wrong else 0)
    yield off <= 1, f"cycle: every key runs through the palette, within {off}"
    apart = [np.mean([np.abs((np.diff(np.reshape(o, (6, 22)), axis=n) + .5) % 1 - .5).mean() for n in (0, 1)]) for o in offsets]
    # Until 24 December 2026 at least .95 of the first renderer's. Arman then asked that lights at nearly the same place look alike, so
    # neighbors can no longer be as unlike as possible: they still have to be .15 of the palette apart, about one color of six
    yield apart[1] > .15, f"cycle: neighbors {apart[1]:.3f} of the palette apart (first renderer {apart[0]:.3f})"

    # random fades between black and white, where both blend alike
    long = np.arange(0, 900, .5)
    a, b = old_and_new("aurora", long, change={"colors": [0, 0xFFFFFF]}, blend=False)
    speed, spread = ([f(x[:, LISTED, 0]) for x in (a, b)] for f in (lambda v: np.abs(np.diff(v, axis=0)).mean(), np.std))
    yield abs(speed[1] / speed[0] - 1) < .05 and abs(spread[1] / spread[0] - 1) < .05, \
        f"drift: fades {speed[1] / speed[0]:.3f} as fast and varies {spread[1] / spread[0]:.3f} as much"

    # steps: jumps at the same moments, every key changes at every jump, fades over a third
    times = np.arange(0, 60, .1)
    a, b = old_and_new("aurora", times, change={"hold": True, "seconds": 2.})
    jumps = [np.any(np.diff(x, axis=0) != 0, axis=2) for x in (a, b)]
    yield np.array_equal(*jumps) and jumps[1].sum() > 3000, "steps: every key changes when the first renderer's keys change"
    a, b = old_and_new("aurora", times, change={"hold": True, "fade": True, "seconds": 2., "colors": [0, 0xFFFFFF]})
    e = np.minimum(np.abs(a - b).max(axis=(0, 2)), np.abs(255 - a - b).max(axis=(0, 2)))[LISTED].max()
    yield e <= 1, f"steps with fades between two colors: within {e} (each key may start with either)"
    for name, change in (("steps", {"hold": True, "seconds": .5}), ("fixed", {"constant": True, "colors": SIX})):
        share = []
        for n in range(60 if name == "fixed" else 1):
            b = old_and_new("aurora", np.arange(.1, 60 if name == "steps" else .2, .5), change={**change, "constant_seed": n})[1]
            share.append([(b == color.rgb(c)).all(axis=2).mean() for c in SIX])
        share = np.mean(share, axis=0)
        yield abs(share.sum() - 1) < 1e-9 and np.abs(share * 6 - 1).max() < .1, f"{name}: each color takes {share.min():.3f} to {share.max():.3f} (1/6 = .167)"


def inputs(name):
    hears = native.patterns()[name].hears
    return {"rate": 4 if "keys" in hears else 0, "sound": 60 * ("sound" in hears)}


def same():
    wrong = [name for name in native.patterns() if any(
        a != b for (_, a), (_, b) in zip(play({"pattern": name}, 3, **inputs(name)), play({"pattern": name}, 3, **inputs(name))))]
    yield not wrong, f"{len(native.patterns())} patterns give the same bytes twice {wrong or ''}"


def rate():
    def gap(name, more):
        """Every moment's mean and the largest difference on the keyboard, both hearing the same 30 levels a second."""
        engines, films, calmed = [native.Engine([KEYBOARD, PAD], scene.DESK) for _ in "ab"], ([], []), False
        for fps, engine, frames in zip((30, 60), engines, films):
            for _, frame in play({"pattern": name, **more}, 6, fps, engine=engine, **{**inputs(name), "sound": inputs(name)["sound"] // 2}):
                if engine.calming:  # it works on the frames it sees, so it may start one frame apart
                    calmed = True
                    break
                frames.append(array(frame[KB]))
        n = min(len(films[0]), (len(films[1]) + 1) // 2)
        apart = np.abs(np.array(films[0][:n]) - films[1][:2 * n:2])
        return float(apart.mean()), int(apart.max()), name, calmed
    plain = [gap(n, {}) for n in native.patterns() if not inputs(n)["sound"]]
    tracked, raw = ([gap(n, more) for n in native.patterns() if inputs(n)["sound"]] for more in ({}, {"attack": 0, "release": 0}))
    worst = max(plain, key=lambda g: g[1])
    calmed = [g[2] for g in plain + tracked if g[3]]
    yield worst[1] <= 1, f"30 and 60 frames/s differ by at most {worst[1]}; compared until calming starts ({', '.join(calmed) or 'never'})"
    yield max(raw)[0] <= 2, f"with sound, attack and release off, by {max(raw)[0]:.2f} on average at most ({max(raw)[2]})"
    yield max(tracked)[0] <= 5, f"with sound as it comes by {max(tracked)[0]:.2f} on average at most ({max(tracked)[2]})"


def travel():
    other = dataclasses.replace(LAPTOP, id="other")
    look = {"pattern": "water", "speed": 400, "thickness": 80, "crests": 1, "colors": [0xFFFFFF], "background": 0, "decay": 10, "damping": 0}
    for angle in (0, 90):
        places = {KB: Place(-250, 0), "other": Place(330, 0, angle)}
        where = {(d.id, k.row, k.column): p[0] for d in (KEYBOARD, other) for k, p in scene.on_desk(d, places[d.id]) if len(p) == 1}
        start = where[KB, 3, 7]
        far = lambda key: math.dist(start, where[key])
        first = next(k for k in where if k[0] == KB and 90 < far(k) < 110)
        targets = [k for k in where if k[0] == "other"][::17]
        engine = native.Engine([KEYBOARD, other], places)
        engine.press(KB, 3, 7, 0)
        frames = [(now, frame) for now, frame in play(look, 2.4, engine=engine)]
        cells = {KB: KEYBOARD.columns, "other": other.columns}

        def peak(key):
            level = np.array([frame[key[0]][(key[1] * cells[key[0]] + key[2]) * 3] for _, frame in frames], float)
            i = int(level.argmax())
            a, b, c = level[i - 1:i + 2]
            return (i + .5 * (a - c) / (a - 2 * b + c)) / 60
        errors = [(peak(k) - peak(first)) / ((far(k) - far(first)) / 400) - 1 for k in targets]
        yield max(map(abs, errors)) < .05, f"second device at {angle} degrees: {len(errors)} lights {min(map(far, targets)):.0f} to " \
            f"{max(map(far, targets)):.0f} mm away, time off by {min(errors):+.1%} to {max(errors):+.1%}"


def crossing():
    points = Device("line", "Line", "strip", 700, 1, 1, 2, tuple(Led(0, i, ((350. + x, 0.),)) for i, x in enumerate((0, 200))))

    def light(point, *drops):
        """The light at a point (0: the middle, 1: 200 mm to the right) for drops at (x, seconds)."""
        engine, look, seen = native.Engine([points], {}, HOME), {"pattern": "water"}, []
        for i in range(360):
            for x, at in drops:
                if i == round(120 * at):
                    engine.touch(x, 0, i / 120)
            seen.append(array(engine.render(look, i / 120)["line"])[point].sum())
        return np.array(seen) - seen[0]
    left, right, late = (-200, .1), (200, .1), (200, .1 + 95 / 2 / 300)  # half a wave at the pattern's speed and thickness
    one, both = light(0, left), light(0, left, right)
    yield both.max() >= 1.3 * max(one.max(), light(0, right).max()) and one.max() > 60, \
        f"crests that meet give {both.max() / one.max():.2f} times the light of one ({one.max()} of 765 above the resting water)"
    crest, both = int(one.argmax()), light(0, left, late)
    yield both[crest] <= .7 * one[crest], f"a crest in a trough gives {both[crest] / one[crest]:.2f} times its light alone"
    # the other drop's two crests are over at 200 mm after 150 mm + 190 mm, the first one's come after 550 mm
    alone, met = light(1, (-350, .1)), light(1, (-350, .1), (350, .1))
    seen = slice(int(120 * (.1 + 450 / 300)), None)
    gone, stays = int(met[seen].argmax()) - int(alone[seen].argmax()), met[seen].max() / alone[seen].max()
    yield abs(stays - 1) <= .05 and abs(gone) <= 2 and alone[seen].max() > 20, \
        f"after crossing: {stays:.2f} of the light alone ({alone[seen].max()} of 765), {gone / 120:+.3f} s"


def first():
    """What is pressed before the first frame, or together with a new look, must show. Not in The Sealed Letter: it follows how several keys come after each other. Nor in the dream: a key only wakes it, see dream_check.py."""
    lost = [[], []]
    for name in (n for n, p in native.patterns().items() if "keys" in p.hears and n not in ("sealed", "dream")):
        for change in (0, 1):
            pressed, quiet = native.Engine([KEYBOARD], {}), native.Engine([KEYBOARD], {})
            for engine in (pressed, quiet):
                for i in range(30 * change):
                    engine.render({"pattern": "glow"}, 100 + i / 60)
            pressed.touch(0, 0, 100.5)
            look = {"pattern": name, "presses": 20}  # with 200 keys for a full strip, as "typed" comes, one key moves its light by less than a key's width
            if not any(pressed.render(look, 100.5 + i / 60) != quiet.render(look, 100.5 + i / 60) for i in range(60)):
                lost[change].append(name)
    yield not lost[0], f"a touch before the first frame shows {lost[0] or ''}"
    yield not lost[1], f"a touch together with a new look shows {lost[1] or ''}"


def typing_():
    for name in ("water", "ripple", "shockwave", "sparks", "drop"):
        picture = film({"pattern": name}, 60, fps=20, rate=12, devices=[KEYBOARD, PAD])[:, LISTED]
        early, late = picture[400:800].mean(), picture[800:].mean()
        white = (picture[400:].min(axis=2) > 235).mean()
        yield late < 1.2 * early and white < .02, f"{name}: brightness {early:.0f} then {late:.0f} of 255, {white:.2%} white"


def silence():
    noise = np.random.default_rng(1)
    for name, pattern in native.patterns().items():
        if pattern.reacts != "sound" or "gain" not in pattern.parameters:
            continue  # the pictures of music in native/music.h rest in silence and stay lit, see tests/music_scenes_check.py
        engine, look = native.Engine(DEVICES, PLACES), {"pattern": name}
        before = engine.render(look, 0.)
        for now, _ in play(look, 4, sound=60, engine=engine):
            pass
        loud = engine.render(look, now)
        for i in range(1, 1501):  # 20 s without sound, so that water is flat again, then 5 s of hiss under the floor
            engine.bands(np.zeros(110) if i <= 1200 else noise.uniform(0, .1, 110))
            engine.music(native.Music())
            after = engine.render(look, now + i / 60)
            if i == 1200:
                quiet = after
        background = np.array(color.rgb(int(pattern.parameters["background"].default)))
        lit = np.concatenate([array(f)[array(b).sum(axis=1) > 0] for f, b in zip(after.values(), before.values())])
        yield quiet == before == after and loud != before and (lit == background).all(), f"{name}: background only, in silence and in hiss"


def slow():
    look, bar = {"pattern": "steps", "colors": [0, 0xFFFFFF], "seconds": 4, "softness": 0}, {"bar": Place()}
    for s in (.1, .3, 1.):
        plain, soft = (np.array([array(f["bar"])[0, 0] for _, f in play(look, 11.9, fps=120, devices=[BAR], places=bar,
                                 engine=native.Engine([BAR], bar, smooth={"bar": v}))]) for v in (0, s))
        jump = int(np.flatnonzero(np.diff(plain))[1])  # the second change, long after the start
        start, end = soft[jump], int(plain[jump + 1])
        share = (int(soft[jump + round(s * 120)]) - int(start)) / (end - int(start))
        yield abs(share - (1 - math.exp(-1))) < .03, f"averaged over {s} s: {share:.3f} of a change after that time (1 - 1/e = .632)"
    look = {"pattern": "music", "colors": [0xFFFFFF]}
    steps = [np.abs(np.diff(film(look, 12, "bar", fps=10, sound=60, devices=[BAR], places=bar,
                                 engine=native.Engine([BAR], bar, smooth={"bar": s})).astype(int), axis=0)).mean() for s in (0, .3)]
    yield steps[1] < .5 * steps[0], f"at 10 updates/s music changes by {steps[1]:.1f} per update instead of {steps[0]:.1f}"


LAMP = Device("lamp", "Lamp", "light", 60, 60, 1, 1, (Led(0, 0, ((30, 30),)),))
SPOTS = {"1": (1000, 0), "2": (2500, 0), "5": (5000, 0), "corner": (-2000, 2500)}
LAMPS = [dataclasses.replace(LAMP, id=name) for name in SPOTS]
FAR = {name: Place(*spot) for name, spot in SPOTS.items()}


def far():
    differ, moved = [], []
    desk = (-300, -120, 300, 140)
    for name, pattern in native.patterns().items():
        look = {"pattern": name, **({"spread": 0} if "spread" in pattern.parameters else {})}
        three, edge = (native.Engine([KEYBOARD, PAD, LAMP], {**scene.DESK, "lamp": p}, desk) for p in (Place(3000, 40), Place(302, 40)))
        for (_, a), (_, b) in zip(*(play(look, 2, fps=20, engine=e, **inputs(name)) for e in (three, edge))):
            if name not in ("wave", "radial", "spiral", "plasma", "radar", "turning", "rings", "water", "pond", "splash",
                            "drift", "cycle", "steps", "fixed", "stars", "notes", "picture") and a["lamp"] != b["lamp"]:
                differ.append(name)
        near, alone = (native.Engine([KEYBOARD, PAD, *lamps], {**scene.DESK, **FAR}, HOME) for lamps in (LAMPS, []))
        for (_, c), (_, d) in zip(*(play({"pattern": name}, 6, engine=e, **inputs(name)) for e in (near, alone))):
            if any(c[k] != d[k] for k in d):
                moved.append(name)
    yield not differ, f"a lamp 3 m away shows what one 2 mm beyond the desk shows {sorted(set(differ)) or ''}"
    yield not moved, f"lamps 1 to 5 m away change nothing on the desk {sorted(set(moved)) or ''}"


def room():
    desk, fps = (-700, -350, 700, 350), 60
    middle = {**{k: Place(0, 0) for k in (KB,)}, **FAR, "edge": Place(690, 0)}

    def film(look, seconds, drops=((0, 0, .1),), devices=(KEYBOARD, *LAMPS), places=middle, area=desk, bass=None):
        """{device: moments x lights: how far each light is from what it shows at rest}"""
        engine, drops, seen = native.Engine(list(devices), places, area), sorted(drops, key=lambda d: d[2]), {d.id: [] for d in devices}
        for i in range(round(seconds * fps)):
            now = i / fps
            while drops and drops[0][2] <= now:
                x, y, at = drops.pop(0)
                engine.touch(x, y, at)
            if bass:
                engine.bands([1.] * 27 + [0.] * 83 if bass <= now < bass + .25 else [0.] * 110)
            for name, frame in engine.render(look, now).items():
                seen[name].append(array(frame))
        return {name: np.abs(np.array(v) - v[0]).sum(axis=2) for name, v in seen.items()}

    def arrival(level):
        return int(np.argmax(level > .1 * level.max())) / fps
    names = {"water": {"speed": 1000}, "drop": {"scale": 1000, "seconds": 1}, "ripple": {"speed": 1000}, "shockwave": {"speed": 1000}, "rings": {"speed": 1000}}
    dim = []
    lights = [p[0] for _, p in scene.on_desk(KEYBOARD, Place(0, 0))] + [(690, 0)]  # all on the desk, the lamp at its edge too
    origin = [(min(v) + max(v)) / 2 for v in zip(*lights)]
    for name, more in names.items():
        start, sound = (origin, .5) if name == "rings" else ((0, 0), None)
        look = {"pattern": name, "room": 1, **more}
        seen = film(look, 7, () if sound else ((0, 0, .1),), (KEYBOARD, *LAMPS, dataclasses.replace(LAMP, id="edge")), bass=sound)
        off = {k: (arrival(seen[k][:, 0]) - (sound or .1)) / (math.dist(start, SPOTS[k]) / 1000) - 1 for k in SPOTS}
        yield max(map(abs, off.values())) <= .05, f"arrival: {name}: " + ", ".join(f"{math.dist(start, SPOTS[k]) / 1000:.1f} m {v:+.1%}" for k, v in off.items())
        dim.append((seen["5"].max() / max(1, seen["edge"].max()), name))
    yield min(dim)[0] >= .2, "visible: 5 m away, of the light at the desk's edge: " + ", ".join(f"{n} {v:.0%}" for v, n in dim)
    x0, y0 = next(p[0] for led, p in scene.on_desk(KEYBOARD, Place(0, 0)) if (led.row, led.column) == (3, 7))
    frames = {"1": 112, "2": 278, "5": 556, "corner": -223}  # of 9 mm
    engine, seen = native.Engine([KEYBOARD, *LAMPS], {KB: Place(0, 0), **{k: Place(x0 + 9 * n, FAR[k].y) for k, n in frames.items()}}, desk), []
    for i in range(700):
        seen.append(engine.render({"pattern": "wave", "seconds": 1, "scale": 900}, i / 100))
    gap = max(int(np.abs(array(seen[600][k])[0] - array(seen[500 - n % 100][KB])[3 * 23 + 7]).max()) for k, n in frames.items())
    yield gap <= 2, f"arrival: wave: within {gap} of what H showed distance / speed ago"

    lamp = [dataclasses.replace(LAMP, id="edge")]
    # On the blue this was written for: 29.2 ms on it and on black, seen at 240 frames/s, but black rounds up to two frames of 60.
    inside, outside = (film({"pattern": "water", "room": 0, "background": 0x001432}, 4, devices=lamp, places={"edge": Place(650, 0)}, area=(-half, -350, half, 350))["edge"][:, 0]
                       for half in (700, 400))
    yield abs(arrival(inside) - arrival(outside)) <= .03 and abs(outside.max() / inside.max() - 1) <= .15, \
        f"seam: {arrival(outside) - arrival(inside):+.3f} s and {outside.max() / inside.max():.2f} times the light if the desk ends before it"
    places, half = {"edge": Place(0, 1500)}, 95 / 2 / 1000
    one, two, late = (film({"pattern": "water", "speed": 1000}, 4, drops, lamp, places)["edge"][:, 0]
                      for drops in (((-600, 0, .1),), ((-600, 0, .1), (600, 0, .1)), ((-600, 0, .1), (600, 0, .1 + half))))
    crest = int(one.argmax())
    yield two.max() >= 1.3 * one.max() and late[crest] <= .7 * one[crest], \
        f"crossing 1.6 m away: crest on crest {two.max() / one.max():.2f} times one, crest in trough {late[crest] / one[crest]:.2f}"
    seen, near = (film({"pattern": "water", "speed": 1000}, 5, ((x, 0, .1),))[KB] for x in (2500, 690))
    cells = {(led.row * 23 + led.column): p[0] for led, p in scene.on_desk(KEYBOARD, Place(0, 0))}
    off = [(arrival(seen[:, c]) - .1) / (math.dist((2500, 0), cells[c]) / 1000) - 1 for c in (3 * 23 + 7, 24, 5 * 23 + 19)]
    yield max(map(abs, off)) <= .05 and seen.max() >= .2 * near.max(), \
        f"coming in from 2.5 m: {', '.join(f'{v:+.1%}' for v in off)}, {seen.max() / near.max():.0%} of the light of a drop on the desk"
    seen = film({"pattern": "water", "speed": 1000, "damping": 0, "decay": 20}, 5, ((3000, 0, .1),), [LAMP, dataclasses.replace(LAMP, id="edge")],
                {"lamp": Place(-650, 0), "edge": Place(650, 0)})
    yield seen["lamp"].max() >= .5 * seen["edge"].max(), f"coming in from 3 m: beyond the desk's other end {seen['lamp'].max() / seen['edge'].max():.0%} of the light at this one"
    lost = {}
    for name, more in {"water": {"speed": 300}, "drop": {"scale": 300, "seconds": 1}, "ripple": {"speed": 300}, "shockwave": {"speed": 300}}.items():
        one, many = (film({"pattern": name, "room": 1, **more}, 17.5, [(0, 0, .1 * n) for n in range(1, presses)], lamp, {"edge": Place(5000, 0)})["edge"].max()
                     for presses in (2, 175))
        lost[name] = many / max(1, one)
    yield min(lost.values()) >= .5, f"typing: 5 m away, of the light of a press alone: {', '.join(f'{n} {v:.0%}' for n, v in lost.items())}"
    line = [dataclasses.replace(LAMP, id=str(x)) for x in (0, 1000, 2500, 5000)]
    seen = film({"pattern": "scanner", "seconds": 10, "room": 1, "softness": 0}, 5, (), [KEYBOARD, *line],
                {KB: Place(0, 0), **{d.id: Place(int(d.id), 0) for d in line}})
    at = [int(seen[d.id][:, 0].argmax()) / fps for d in line]
    pace = (at[3] - at[0]) / 5000
    yield 0 < at[0] < at[1] < at[2] < at[3] and all(abs((t - at[0]) / (pace * int(d.id)) - 1) <= .05 for t, d in zip(at[1:], line[1:])), \
        f"scanner: passes 0, 1, 2.5 and 5 m at {', '.join(f'{t:.2f}' for t in at)} s"
    strip = Device("strip", "Strip", "strip", 3000, 10, 1, 1, (Led(0, 0, tuple((25. * i, 5.) for i in range(121))),))
    for name, more in (("water", {"speed": 1000}), ("ripple", {"speed": 1000, "room": 1}), ("wave", {"scale": 400, "colors": [0xFFFFFF, 0, 0]})):
        seen = film({"pattern": name, **more}, 5, devices=[strip, *lamp], places={"strip": Place(0, -900), "edge": Place(0, -900)})
        yield seen["strip"].max() >= .5 * seen["edge"].max() > 0, f"one color: {name}: a 3 m strip shows {seen['strip'].max() / max(1, seen['edge'].max()):.0%} of a lamp's light"


def height():
    desk, fps, middle = (-700, -350, 700, 350), 60, {KB: Place(0, 0)}

    def film(look, seconds, lamps, press=None, lift=0., bass=None, touch=((0, 0, .1),), strip=False):
        """moments x lamps x 3. `lamps`: (x, y, z) or (x, y, z, across, along), as core/room.py's lifted() gives them"""
        lamps = [(*p, *p[:2]) if len(p) == 3 else p for p in lamps]
        known = [dataclasses.replace(LAMP, id=f"l{i}") for i in range(len(lamps))]
        room = {d.id: ((p,),) for d, p in zip(known, lamps)}
        if lift:
            room[KB] = tuple(tuple((x, y, lift, x, y - lift) for x, y in where) for _, where in scene.on_desk(KEYBOARD, Place(0, 0)))
        engine, seen, waiting = native.Engine([KEYBOARD, *known], middle, desk, room=room), [], list(touch)
        for i in range(round(seconds * fps)):
            now = i / fps
            while waiting and waiting[0][2] <= now:
                x, y, at = waiting.pop(0)
                engine.touch(x, y, at) if press is None else engine.press(KB, *press, at)
            if bass:
                engine.bands([1.] * 27 + [0.] * 83 if bass <= now < bass + .25 else [0.] * 110)
            frame = engine.render(look, now)
            seen.append([list(frame[d.id]) for d in known])
        return np.array(seen, float)

    def arrival(shown):
        level = np.abs(shown - shown[0]).sum(axis=-1)
        return np.argmax(level > .1 * level.max(axis=0), axis=0) / fps
    apart = []
    for name in native.patterns():
        frames, more = [], inputs(name)
        for room in (None, {d.id: tuple(tuple((x, y, 0., x, y) for x, y in where) for _, where in scene.on_desk(d, PLACES[d.id])) for d in DEVICES}):
            engine = native.Engine(DEVICES, PLACES, HOME, room=room)
            frames.append([frame for _, frame in play({"pattern": name}, 3, engine=engine, **more)])
        if frames[0] != frames[1]:
            apart.append(name)
    yield not apart, f"flat: at height 0 the same bytes in {len(native.patterns())} patterns" + (f", but not in {apart}" if apart else "")
    lights = [p[0] for _, p in scene.on_desk(KEYBOARD, Place(0, 0))]
    origin = [(min(v) + max(v)) / 2 for v in zip(*lights)]
    spots = (0, 0, 1500), (0, -1500, 2000), (900, 0, -740)
    for name, more in {"water": {}, "drop": {"scale": 1000, "seconds": 1}, "ripple": {}, "shockwave": {}, "rings": {}}.items():
        start, sound = ((*origin, 0), .5) if name == "rings" else ((0, 0, 0), None)
        seen = film({"pattern": name, "room": 1, "speed": 1000, **more}, 6, spots, bass=sound, touch=() if sound else ((0, 0, .1),))
        off = [(t - (sound or .1)) / (math.dist(start, p) / 1000) - 1 for t, p in zip(arrival(seen), spots)]
        yield max(map(abs, off)) <= .05, f"arrival: {name}: " + ", ".join(f"{math.dist(start, p):.0f} mm {v:+.1%}" for p, v in zip(spots, off))
    x, y = next(p[0] for led, p in scene.on_desk(KEYBOARD, Place(0, 0)) if (led.row, led.column) == (3, 7))
    seen = film({"pattern": "ripple", "room": 1, "speed": 1000}, 4, ((x, y, 2100),), press=(3, 7), lift=600.)
    yield abs((arrival(seen)[0] - .1) / 1.5 - 1) <= .05, f"arrival: 1500 above a key of a keyboard at 600: after {arrival(seen)[0] - .1:.2f} s"
    for name in ("radial", "spiral"):
        x, y = origin
        seen = film({"pattern": name}, 3, ((x, y - 1200, 1600), (x, y - 2000, 0)), touch=())
        gap = np.abs(seen[:, 0] - seen[:, 1]).max()
        yield gap <= 1 and np.ptp(seen[:, 0]) > 100, f"distance: {name}: 2000 mm away up on the wall and flat, {gap:.0f} apart"
    seen = film({"pattern": "water"}, 4, [(x, 340, z) for x in range(-600, 601, 200) for z in (-28, 0)])
    gap = np.abs(seen[:, ::2] - seen[:, 1::2]).mean()
    yield gap <= 3 and np.ptp(seen[:, ::2]) > 60, f"under: {gap:.2f} of 255 from what the edge of the desk shows"

    # Walls behind and on both sides, as lifted() unfolds them: back at -1000, the sides at 2000
    high = range(0, 1601, 200)
    walls = [[(x, -1000, z, x, -1000 - z) for x in range(-1600, 1601, 400) for z in high]] + [
        [(side * 2000, y, z, side * (2000 + y + 1000), -1000 - z) for y in range(-800, 801, 400) for z in high] for side in (-1, 1)]
    every, ends = [p for wall in walls for p in wall], np.cumsum([0] + [len(wall) for wall in walls])
    picked = [slice(a, b) for a, b in zip(ends, ends[1:])]
    wide = Device("walls", "Walls", "other", 10, 10, 1, len(every), tuple(Led(0, i, ((0., 0.),)) for i in range(len(every))))

    def show(look, seconds):
        engine = native.Engine([KEYBOARD, wide], middle, desk, room={"walls": tuple((p,) for p in every)})
        return np.array([list(engine.render(look, i / fps)["walls"]) for i in range(round(seconds * fps))], float).reshape(-1, len(every), 3)
    seen, tall = show({"pattern": "fire", "room": 1}, 20).sum(axis=2).mean(axis=0), np.array([p[2] for p in every])
    parts = [(seen[w][tall[w] < 800].mean(), seen[w][tall[w] > 800].mean()) for w in picked]
    yield all(low > 1.2 * up for low, up in parts), "picture: fire, lower and upper half of each wall: " + ", ".join(f"{a:.0f} and {b:.0f}" for a, b in parts)
    seen, falls = show({"pattern": "rain", "room": 1, "density": 1}, 60).sum(axis=2), []
    # The picture goes from the front of the keyboard, y = 70 or so, to -2600. A drop takes 2.4 s / (.7 to 1.3) for that and its tail.
    zoom = min(10, (max(y for _, y in lights) + 2600) / (max(y for _, y in lights) - min(y for _, y in lights)))
    whole = max(y for _, y in lights) + 2600 + (scene.KEY + 2 * 23) * zoom
    for start in range(0, len(every), len(high)):
        a, b = seen[:, start + 6], seen[:, start + 4]  # 1200 and 800 high
        lags = range(-30, 90)
        best = max(lags, key=lambda n: np.corrcoef(a[30:-90], b[30 + n:len(b) - 90 + n])[0, 1])  # noqa: B023
        falls.append(best / fps)
    least, most = 400 / whole * 2.4 / 1.3, 400 / whole * 2.4 / .7
    yield min(falls) >= least - .034 and max(falls) <= most + .034, f"picture: rain takes {min(falls):.2f} to {max(falls):.2f} s for 400 mm, by hand {least:.2f} to {most:.2f}"
    seen = show({"pattern": "scanner", "room": 1, "direction": 270}, 5)
    gap = max(np.ptp(seen[:, tall == z], axis=1).max() for z in high)
    peaks = [int(seen[:78, tall == z][:, 0].sum(axis=1).argmax()) for z in high]
    yield gap <= 1 and peaks == sorted(peaks) and peaks[-1] > peaks[0], f"picture: scanner upward: {gap:.0f} between the walls, passes the heights at frames {peaks}"


def move(part, parts):
    wrong = []
    for name in list(native.patterns())[part::parts]:
        still, moving = native.Engine(DEVICES, PLACES, HOME), native.Engine(DEVICES, PLACES, HOME)
        for i, ((_, a), (_, b)) in enumerate(zip(*(play({"pattern": name}, 15, engine=e, **inputs(name)) for e in (still, moving)))):
            faint = 2 * (i == 899 and still.calming)
            if i in (0, 899) and max(int(np.abs(array(a[k]) - array(b[k])).max()) for k in a if k != "mouse" or not i) > faint:
                wrong.append(name)
            moving.arrange(DEVICES, PLACES if not 5 < i < 160 else {**PLACES, "mouse": Place(250 + i % 40, -20, i)}, HOME)
    yield not wrong, f"moving a device and putting it back leaves no trace on the others {wrong or ''}"


def flashes(picture, fps):
    """WCAG 2.3.1 on a film, own reading: how often more than a quarter of the lights flash within a second, at
    most, for brightness and for red. A flash is two opposite turns, and lights flash together if they turn the
    same way within a tenth of a second."""
    v = picture / 255
    linear = np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)
    red = np.maximum(0, linear[..., 0] - linear[..., 1] - linear[..., 2]) * (linear[..., 0] >= .8 * np.maximum(linear.sum(axis=-1), 1e-9)) * 320
    result = []
    for value, least, dark in ((linear @ [.2126, .7152, .0722], .1, .8), (red, 20, np.inf)):
        turns = np.zeros((2, *value.shape), int)
        low, high, way = value[0].copy(), value[0].copy(), np.zeros(value.shape[1], int)
        for i, now in enumerate(value):
            low, high = np.minimum(low, now), np.maximum(high, now)
            up, down = (way <= 0) & (now - low >= least) & (low < dark), (way >= 0) & (high - now >= least) & (now < dark)
            turns[0, i], turns[1, i], way = up, down, np.where(up, 1, np.where(down, -1, way))
            high, low = np.where(up, now, high), np.where(down, now, low)
        most, tenth, quarter = 0, max(1, fps // 10), value.shape[1] // 4
        for i in range(len(value)):
            count = turns[:, max(0, i - fps + 1):i + 1].sum(axis=(0, 1))
            for together in turns[:, max(0, i - tenth + 1):i + 1].any(axis=1):
                most = max(most, int(np.sort(count * together)[::-1][quarter]))
        result.append(most // 2)
    return result


def flicker(part, parts):
    seconds, fps, calmed = 10, 60, []
    for s in samples.SAMPLES[part::parts]:
        reacts, engine = reacts_to(s["look"]), native.Engine([KEYBOARD, PAD], scene.DESK)
        frames, calm = [], 0
        for _, frame in play(s["look"], seconds, fps, rate=8 * ("keys" in reacts), sound=60 * ("sound" in reacts), engine=engine):
            frames.append(np.frombuffer(frame[KB], np.uint8).reshape(-1, 3)[LISTED])
            calm += engine.calming
        general, red = flashes(np.array(frames), fps)
        if calm:
            calmed.append(f"{s['name']} {calm / len(frames):.0%}")
        if max(general, red) > 3:
            yield False, f"{s['name']}: {general} flashes in a second, {red} red ones"
    yield True, f"{len(samples.SAMPLES[part::parts])} samples hold the limit; smoothed at times: {', '.join(calmed) or 'none'}"


def strobe():
    test = np.zeros((120, 4, 3), int)
    test[(np.arange(120) // 6) % 2 == 1] = 255   # 5 flashes a second
    calm = np.zeros((120, 4, 3), int)
    calm[(np.arange(120) // 12) % 2 == 1] = 255  # 2.5 a second
    found = flashes(test, 60)[0], flashes(calm, 60)[0], flashes(test * [1, 0, 0], 60)[1], flashes(test * [0, 0, 1], 60)[1]
    yield found[0] in (4, 5) and found[1] in (2, 3) and found[2] in (4, 5) and found[3] == 0, \
        f"the detector counts {found[0]} where 5 are, {found[1]} where 2.5 are, and red only in red"
    engine, frames = native.Engine([KEYBOARD, PAD], scene.DESK), []
    for i in range(600):
        engine.bands(np.full(110, float(i // 4 % 2)))  # 7.5 a second
        frames.append(array(engine.render({"pattern": "notes", "colors": [0xFFFFFF], "attack": 0, "release": 0}, i / 60)[KB])[LISTED])
    first, later = flashes(np.array(frames)[:60], 60)[0], flashes(np.array(frames)[30:], 60)[0]
    yield first <= 4 and later <= 3, f"a strobe of 7.5 flashes a second shows {first} in the first second, later {later}"


def structure(look, seed):
    """What a film looks like whatever its colors, its phase and its seed: how light repeats over distance
    and time, where it is, and how it is spread between dark and bright."""
    seconds, fps = 24, 10
    look = {**look, **({"seed": seed} if "seed" in native.patterns()[look["pattern"]].parameters else {})}
    picture = film(look, seconds, "grid", fps=fps, devices=[GRID], places={}, engine=FedGrid(), rate=3, sound=60, seed=seed).astype(float)
    light = (picture @ [.3, .59, .11]).reshape(-1, 6, 22)[fps:]
    level = (light - light.mean()) / (light.std() + 1)
    repeat = [np.mean(level[:len(level) - t, max(0, -y):6 - max(0, y), max(0, -x):22 - max(0, x)] *
                      level[t:, max(0, y):6 + min(0, y), max(0, x):22 + min(0, x)])
              for t in (0, 1, 3, 6, 12) for y in (-2, 0, 2) for x in (-6, -3, -1, 0, 1, 3, 6)]
    x, y = np.meshgrid(np.linspace(-1, 1, 22), np.linspace(-1, 1, 6))
    still, moving = level.mean(axis=0), level.std(axis=0)
    where = [(m * w).mean() for m in (still, moving) for w in (x, np.abs(x) - .5, y, np.abs(y) - .6, np.hypot(x, y) - .8)]
    spread = np.quantile(level, np.linspace(.02, .98, 15))
    steps = np.abs(np.diff(level, axis=0))
    whole = [level.mean(axis=(1, 2)).std(), level.std(axis=(1, 2)).mean(), level.std(axis=(1, 2)).std(), still.std(),
             steps.mean(), steps.mean(axis=(1, 2)).std(), np.quantile(steps, .99), level.mean(axis=2).std(), level.mean(axis=1).std()]
    return np.concatenate([np.array(repeat), 3 * np.array(where), spread, whole])


class FedGrid(native.Engine):
    """Takes the presses that play() makes for the keyboard."""
    def __init__(self):
        super().__init__([GRID])

    def press(self, device, row, column, now):
        super().press("grid", row, column, now)


def pointer():
    engine, wrong = native.Engine([GRID], desk=(-11 * KEY, -3 * KEY, 10 * KEY, 2 * KEY)), []  # up to its outermost lights
    for i, (row, column) in enumerate(((0, 0), (0, 21), (5, 0), (5, 21), (2, 7))):
        engine.point((column / 21, row / 5), i)
        light = array(engine.render({"pattern": "cursor", "colors": [0xFFFFFF], "trail": 0, "scale": 30}, i)["grid"]).max(axis=1)
        wrong += [] if light.argmax() == 22 * row + column and light.max() == 255 else [(row, column, divmod(int(light.argmax()), 22))]
    yield not wrong, f"the cursor is where the pointer is; wrong: {wrong}"


def distinct():
    names = [n for n in native.patterns() if n not in ("map", "zones", "follow", "blocks", "football", "hungry_snake", "wall", "rally", "car", "city", "jungle", "street")]
    blue, orange = {"colors": [0x001040, 0x0060C0, 0x90E8FF], "background": 0x000408}, {"colors": [0x301000, 0xB04800, 0xFFE8A0], "background": 0x080200}
    kinds = [(blue, 1), (orange, 2), (blue, 3), (orange, 4), (blue, 5), (orange, 6), (blue, 7), (orange, 8)]
    with multiprocessing.get_context(START).Pool(12) as pool:
        films = np.array(pool.starmap(structure, [({"pattern": n, **c}, seed) for n in names for c, seed in kinds]))
    films = films.reshape(len(names), 2, 4, -1)

    def differences(a, b):
        """On how many measures two groups of films lie apart by twice as much as either group varies."""
        gap = np.maximum(a.min(axis=0) - b.max(axis=0), b.min(axis=0) - a.max(axis=0))
        return int((gap > 2 * np.maximum(np.maximum(np.ptp(a, axis=0), np.ptp(b, axis=0)), .01)).sum())
    alike = max((differences(*f), n) for f, n in zip(films, names))
    pairs = sorted((min(differences(films[i, k], films[j, k]) for k in (0, 1)), names[i], names[j]) for i in range(len(names)) for j in range(i))
    yield pairs[0][0] >= 3 and pairs[0][0] > alike[0], f"{len(names)} patterns, {films.shape[-1]} measures. Closest: " + \
        ", ".join(f"{a}/{b} differ on {r}" for r, a, b in pairs[:5]) + f". One pattern in other colors with another seed: at most {alike[0]} ({alike[1]})"


def samples_():
    known, wrong = native.patterns(), []
    for s in samples.SAMPLES:
        look = s["look"]
        for layer in layers_of(look):
            ranges = known[layer["pattern"]].parameters
            own = {"saver"} if layer["pattern"] == "saver" and layer.get("saver") in [{"name": name} for name in savers.SAVERS] else set()  # which of the screen savers it shows
            extra = set(layer) - set(ranges) - own - {"pattern", "colors", "brightness", "keys"} - ({"blend", "opacity", "lights", "when", "after", "signal", "only", "timeline", "label"} if "layers" in look else set())
            outside = [k for k, p in ranges.items() if k in layer and not p.low <= layer[k] <= p.high]
            if extra or outside or layer.get("blend", "add") not in native.BLENDS or not all(0 <= c <= 0xFFFFFF for c in layer.get("colors", ())):
                wrong.append((s["name"], extra, outside))
        native.Engine([KEYBOARD]).render(look, 0)
    categories = {s["category"] for s in samples.SAMPLES}
    names, looks = {s["name"] for s in samples.SAMPLES}, {json.dumps(s["look"], sort_keys=True) for s in samples.SAMPLES}
    n = len(samples.SAMPLES)
    yield not wrong, f"{n} looks use only what their pattern has {wrong or ''}"
    yield n >= 40 and n == len(names) == len(looks) and len(samples.PALETTES) >= 24 and len(categories) >= 9, \
        f"{n} different looks in {len(categories)} categories, {len(samples.PALETTES)} palettes"
    yield len(known) >= 26, f"{len(known)} patterns"


def limits():
    engine, one = native.Engine([KEYBOARD], scene.DESK), Device("one", "One", "strip", 9000, 1, 1, 4097, tuple(Led(0, i, ((i, 0),)) for i in range(4097)))
    look = {"pattern": "wave"}
    before = engine.render(look, 1.)
    for name, devices in (("33 devices", [dataclasses.replace(MOUSE, id=str(i)) for i in range(33)]), ("4097 points", [one]), ("no device", [])):
        try:
            engine.arrange(devices)
            yield False, f"{name} were accepted"
        except ValueError:
            yield engine.render(look, 1.) == before, f"{name}: refused, and the old layout stays"
    yield len(native.Engine([dataclasses.replace(MOUSE, id=str(i)) for i in range(32)]).render(look, 0)) == 32, "32 devices are accepted"
    damaged = {"tempo": "fast", "layers": [
        {"pattern": "nothing"}, {"pattern": "wave", "seconds": "5", "scale": [1], "opacity": None, "blend": 7, "colors": None},
        {"pattern": "map", "keys": {"Nokey W": 0xFF0000}, "lights": [{"device": "gone"}, {"group": "none"}, {"keys": ["W", "Nokey"]}]}]}
    whole = {"layers": [{"pattern": "wave"}, {"pattern": "map", "keys": {"W": 0xFF0000}, "lights": [{"keys": ["W"]}]}]}
    a, b = (native.Engine([KEYBOARD]).render(look, 1.) for look in (damaged, whole))
    yield a == b, "what is unknown, missing or no number in a look is left out"
    many = {"layers": [{"pattern": "wave", "opacity": .1}] * 40}
    yield len(native.Engine([KEYBOARD]).render(many, 1.)) == 1 and not any(native.Engine([KEYBOARD]).render({"layers": []}, 1.)[KB]), \
        "40 layers draw the first 16, none is black"


def layers():
    """Known answers for mixing are worked out by hand: 0x643214 is 100, 50, 20 and 0xC86432 is 200, 100, 50."""
    def shown(*parts, now=1., devices=(KEYBOARD, PAD), **more):
        return {k: array(v) for k, v in native.Engine(list(devices), scene.DESK).render({"layers": list(parts), **more}, now).items()}
    low, high = {"pattern": "map", "background": 0x643214}, {"pattern": "map", "background": 0xC86432}
    h, w = 3 * 23 + 7, next(r * 23 + c for label, r, c, *_ in KEYS if label == "W")
    for mode, opacity, answer in (("add", 1, (255, 150, 70)), ("add", .5, (200, 100, 45)), ("lighten", 1, (200, 100, 50)), ("lighten", .4, (100, 50, 20)),
                                  ("multiply", 1, (78, 20, 4)), ("multiply", .5, (89, 35, 12)), ("screen", 1, (222, 130, 66)),
                                  ("normal", 1, (200, 100, 50)), ("normal", .5, reference_blend((100, 50, 20), (200, 100, 50), .5))):
        got = shown(low, {**high, "blend": mode, "opacity": opacity})[KB][h]
        yield np.abs(got - answer).max() <= (opacity < 1), f"{mode} at {opacity}: {tuple(map(int, got))}, by hand {answer}"

    lights = [{"device": KB, "keys": ["W"]}, {"device": PAD.id}, {"group": "numpad"}, {"cells": [[3, 7]]}, {"device": "gone"}]
    frames = shown(low, {**high, "lights": lights})
    on = {r * 23 + c for _, r, c, *_ in KEYS if c >= 18} | {w, h}
    have = set(map(int, np.flatnonzero((frames[KB] == (200, 100, 50)).all(axis=1))))
    others = (frames[KB] == (100, 50, 20)).all(axis=1).sum()
    yield have == on and others == len(KEYBOARD.leds) - len(on) and tuple(frames[PAD.id][0]) == (200, 100, 50), f"a mask of keys, a group, a cell and a device: {len(have)} keys"
    yield (shown(low, {**high, "lights": []})[KB] == shown(low)[KB]).all(), "an empty mask shows nothing"

    names = [n for n, p in native.patterns().items() if p.reacts == "keys" and "background" in p.parameters]
    clear = all((shown({"pattern": "wave"}, {"pattern": n})[KB] == shown({"pattern": "wave"})[KB]).all() for n in names)
    solid = all((shown({"pattern": "wave"}, {"pattern": n, "background": 0x102030})[KB][h] == (16, 32, 48)).all() for n in names)
    yield clear and solid, f"{len(names)} patterns for keys are see-through until something is pressed, unless they have a background"

    frames = shown({"pattern": "drift"}, {"pattern": "follow", "from": {"keys": ["H"]}, "lights": [{"device": PAD.id}]})
    lost = shown({"pattern": "drift"}, {"pattern": "follow", "from": {"device": "gone"}, "lights": [{"device": PAD.id}]})
    yield (frames[PAD.id][0] == frames[KB][h]).all() and (lost[PAD.id] == shown({"pattern": "drift"})[PAD.id]).all(), \
        "follow shows the color of its light, or what is below if there is none"

    # moved to the front and back again, a layer goes on as if nothing had happened, if it has an id
    left, right = {"id": 7, "pattern": "water"}, {"id": 9, "pattern": "drift", "seconds": 5, "opacity": .5}
    ends = []
    for moved in (False, True):
        engine = native.Engine([KEYBOARD, PAD], scene.DESK)
        engine.press(KB, 3, 7, 0)
        for i in range(120):
            order = [right, left] if moved and 30 < i < 60 else [left, right]
            frame = engine.render({"layers": order}, i / 60)
        ends.append(frame)
    yield ends[0] == ends[1], "layers that change places and back keep their water and phase"

    for look in ({"pattern": "drift"}, {"pattern": "water"}, {"layers": [{"pattern": "rain"}, {"pattern": "ripple"}]}):
        double, plain = native.Engine([KEYBOARD, PAD], scene.DESK), native.Engine([KEYBOARD, PAD], scene.DESK)
        for i in range(90):
            if i == 10:
                double.press(KB, 3, 7, 10 / 60)
                plain.press(KB, 3, 7, 20 / 60)
            a, b = double.render({**look, "tempo": 2}, i / 60), plain.render(look, i / 30)
        gap = max(int(np.abs(array(a[k]) - array(b[k])).max()) for k in a)
        yield gap <= 1, f"{look.get('pattern', 'rain and ripple')} at tempo 2: within {gap} of the same at twice the time"
    # a new tempo must go on from where the pattern is, so the switch equals tempo 1 at the time the pattern has reached
    fast, plain = native.Engine([KEYBOARD], scene.DESK), native.Engine([KEYBOARD], scene.DESK)
    gap = 0
    for i in range(560):
        a = fast.render({"pattern": "wave", "tempo": 1 if i < 500 else 4}, i / 60)[KB]
        b = plain.render({"pattern": "wave"}, (i if i < 500 else 499 + 4 * (i - 499)) / 60)[KB]
        gap = max(gap, int(np.abs(array(a) - array(b)).max()))
    yield gap <= 1, f"a new tempo goes on from the same point: within {gap}"

    look = {"pattern": "gradient"}
    full, half = (native.Engine([KEYBOARD, PAD], scene.DESK, brightness=b).render(look, 0) for b in (None, {PAD.id: .5}))
    engine.render(look, 100.)
    whole, dimmed = array(engine.render(look, 101.)[KB]), array(engine.render(look, 101., .5)[KB])
    yield np.abs(dimmed - whole / 2).max() <= 1 and whole.max() > 200, "half brightness is half the values, at once"
    yield full[KB] == half[KB] and np.abs(array(half[PAD.id]) - array(full[PAD.id]) / 2).max() <= 1, "one device can be dimmed alone"
    small = native.tile(16, 6)
    yield len(native.Engine([small]).render(look, 0)["tile"]) == 16 * 6 * 3, "a tile is an image"


def windows():
    if not importlib.util.find_spec("ziglang"):
        yield None, "ziglang is not installed (pip install --target DIR ziglang, then PYTHONPATH=DIR)"
        return
    with tempfile.TemporaryDirectory() as folder:
        os.environ["XDG_CACHE_HOME"] = folder
        path = native.build("x86_64-windows-gnu")
        listing = subprocess.run(["objdump", "-p", path], capture_output=True, text=True).stdout
        names = sorted(set(re.findall(r"\bv4e_\w+", listing)))
        said = sorted(re.findall(r"^V4E_API .*?\b(v4e_\w+)\(", native.SOURCES[1].read_text(encoding="utf-8"), re.M))
        yield names == said and "pei-x86-64" in listing, f"{path.name}, {path.stat().st_size // 1024} KB, exports {len(names)}: {' '.join(names)}"
        yield sorted(p.name for p in path.parent.iterdir()) == [path.name], "nothing else is left in the cache folder"


def time_():
    import first_renderer as effects
    ten = [*DEVICES, *(dataclasses.replace(d, id=f"{d.id}-{i}") for i, d in enumerate((BAR, BAR, MOUSE, LAPTOP, PAD)))]
    spots = {**PLACES, **{d.id: Place(-400 + 200 * i, 260) for i, d in enumerate(ten[5:])}}
    clock = time.perf_counter if sys.platform == "win32" else time.thread_time  # not wall time, or other programs would count; Windows counts that only in steps of 16 ms
    judged = (os.cpu_count() or 1) >= 8  # as in room_light_check.py: the speed on a build server says nothing about a user's computer
    few = "" if judged else f" on {os.cpu_count()} cores, too few to judge the speed"
    for devices, places in (([KEYBOARD, PAD], scene.DESK), (ten, spots)):
        cost, again = {}, 0
        for name in (names := [*native.patterns()]):
            engine, took = native.Engine(devices, places), []
            for i in range(240):
                now = i / 60
                if i % 8 == 0:
                    engine.press(KB, 3, 1 + i % 11, now)
                engine.bands(music(now))
                engine.music(SONG.moment(now))
                begin = clock()
                engine.render({"pattern": name}, now)
                took.append(clock() - begin)
            cost[name] = min(1000 * float(np.median(took[60:])), cost.get(name, 9.))
            if cost[name] >= 1 and again < 5:  # measured anew: other programs on the same core make it look dearer, never cheaper
                again += 1
                names.append(name)
        order = sorted(cost, key=cost.get)
        yield not judged or cost[order[-1]] < 1, f"{len(devices)} devices, {sum(len(d.leds) for d in devices)} lights: median {cost[order[len(order) // 2]]:.2f} ms, " \
            f"water {cost['water']:.2f}, pond {cost['pond']:.2f}, slowest {order[-1]} {cost[order[-1]]:.2f} ms a frame{few}"
    took = []
    for i in range(200):
        begin = clock()
        engine.arrange(ten, {**spots, "mouse": Place(i, -20, i)})
        took.append(clock() - begin)
    yield not judged or np.median(took) < .002, f"moving one of 10 devices: {1000 * np.median(took):.2f} ms{few}"
    old, took = effects.Engine(), []
    old.resize(KEYBOARD.rows, KEYBOARD.columns)
    old.select("aurora")
    for i in range(300):
        begin = clock()
        old.frame(settings.DEFAULTS, i / 60)
        took.append(clock() - begin)
    yield True, f"for comparison, the first renderer: {1000 * float(np.median(took)):.2f} ms for the keyboard's aurora"


BROKEN = (  # name, part that must notice, text in engine.c, its replacement
    ("walls let waves through", "water", "back >= 1 && here != there", "0"),
    ("no beach", "water", "(float)exp(-(1.8 *", "(float)exp(-(0 *"),
    ("dull blending", "ported", "pow(mean.c / dull, .6)", "pow(mean.c / dull, .1)"),
    ("animation per frame, not per second", "rate", "e->phase += step / seconds;", "e->phase += (step > 0) / 60. / seconds;"),
    ("flashing is not smoothed", "strobe", "#define FLASH 0.09 ", "#define FLASH 9.0 "),
    ("early touches are lost", "first", "if (e->touch[i].landed)", "if (e->touch[i].id)"),
    ("water never calms down", "water", "* out * out + 1 / w->decay) * dt", "* out * out) * dt"),
    ("a mask hides nothing", "layers", "if (e->overlay[i] == V4E_BELOW)", "if (0)"),
    ("layers go by position", "layers", "struct v4e *one = e + looks[i].slot;", "struct v4e *one = e + i;"),
    ("waves reach the whole room at once", "room", "* w->speed - r) / w->length", "* w->speed - 0 * r) / w->length"),
    ("far lights stay at the desk's edge", "room", "held = !own && !(how & ENDLESS) && !vast;", "held = !own;"),
    ("a strip shows the mean of all its places", "room", "apart(real, place) > beside)", "apart(real, place) > 1e9 + beside)"),
    ("typing takes far rings away", "room", "enum { TOUCHES = 512,", "enum { TOUCHES = 64,"),
    ("height does not count", "height", "fabs(a.z - b.z) > 0 ?", "0 ?"),
    ("water above the desk shows what is below it", "height", " && fabs(p.z) <= .25 * e->water.length;", ";"),
    ("left on the screen is right on the lights", "pointer", "clamp(x, 0, 1), clamp(y, 0, 1), 0}", "1 - clamp(x, 0, 1), clamp(y, 0, 1), 0}"),
    ("one light too many", "fuzz", "led < 0 || led >= e->led_count", "led < 0"),
)


def broken():
    text = native.SOURCES[0].read_text()
    with tempfile.TemporaryDirectory() as folder:
        running = []
        for i, (name, part, good, bad) in enumerate(BROKEN):
            if text.count(good) != 1:
                yield False, f"{name}: the text to break occurs {text.count(good)} times"
                continue
            copy = Path(folder) / str(i) / "engine.c"
            copy.parent.mkdir()
            copy.write_text(text.replace(good, bad))
            for header in native.SOURCES[1:]:
                copy.with_name(header.name).write_bytes(header.read_bytes())
            running.append((name, part, subprocess.Popen([sys.executable, __file__, part], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                                         env={**os.environ, "V4_ENGINE": str(copy), "XDG_CACHE_HOME": folder, "TMPDIR": folder})))
        for name, part, process in running:
            output = process.communicate()[0]
            failed = [line for line in output.splitlines() if line.startswith("FAIL")]
            yield process.returncode == 1 and bool(failed), f"{name}: {part} says {(failed or [output[-300:]])[0][:150]!r}"


PARTS = {
    "colors": [(c_part, "colors")], "water": [(c_part, "water"), (c_part, "energy")], "fuzz": [(fuzz, seed) for seed in range(1, 13)],
    "ported": [(ported,)], "same": [(same,)], "rate": [(rate,)], "travel": [(travel,)], "crossing": [(crossing,)], "first": [(first,)], "typing": [(typing_,)], "silence": [(silence,)],
    "slow": [(slow,)], "far": [(far,)], "room": [(room,)], "height": [(height,)], "layers": [(layers,)], "move": [(move, i, 12) for i in range(12)], "flicker": [(flicker, i, 6) for i in range(6)], "strobe": [(strobe,)], "pointer": [(pointer,)], "distinct": [(distinct,)],
    "samples": [(samples_,)], "limits": [(limits,)], "windows": [(windows,)], "broken": [(broken,)], "time": [(time_,)],
}


def run(names):
    """Every job in a process of its own, as many at once as there are processors; `time` last and alone."""
    native.library()  # built once, before the others need it
    if {"water", "colors"} & set(names):
        c_program("check", "-O3")
    if "fuzz" in names:
        c_program("fuzz", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all")
    begin, bad = time.monotonic(), 0
    for group in ([n for n in names if n != "time"], [n for n in names if n == "time"]):
        jobs = [(name, work, arguments) for name in group for work, *arguments in PARTS[name]]
        with concurrent.futures.ThreadPoolExecutor(1 if group == ["time"] else int(os.environ.get("V4_JOBS") or os.cpu_count())) as pool:
            for (name, *_), (lines, seconds) in zip(jobs, pool.map(lambda job: alone(*job[1:]), jobs)):
                for ok, text in lines:
                    bad += ok is False
                    print(f"{'SKIP' if ok is None else 'PASS' if ok else 'FAIL'}  {name}: {text}", flush=True)
    print(f"{'FAILED ' + str(bad) if bad else 'All passed'} in {time.monotonic() - begin:.0f} s")
    return bad > 0


def job(pipe, work, arguments):
    try:
        lines = [(None if ok is None else bool(ok), text) for ok, text in work(*arguments)]
    except Exception:
        lines = [(False, traceback.format_exc())]
    pipe.send(lines)


def alone(work, arguments):
    context, begin = multiprocessing.get_context(START), time.monotonic()
    ours, theirs = context.Pipe(False)
    process = context.Process(target=job, args=(theirs, work, arguments))
    process.start()
    theirs.close()
    try:
        lines = ours.recv()
    except EOFError:
        lines = [(False, f"{work.__name__} crashed")]
    process.join()
    return lines, time.monotonic() - begin


if __name__ == "__main__":
    if sys.argv[1:2] == ["--sheets"]:
        sheets(sys.argv[2])
    elif unknown := set(sys.argv[1:]) - set(PARTS):
        sys.exit(f"There is no part named {', '.join(unknown)}. Parts: {' '.join(PARTS)}")
    else:
        names = sys.argv[1:] or list(PARTS)
        for name in [name for name in names if name in LINUX_PARTS and sys.platform == "win32"]:
            names.remove(name)
            print(f"SKIP  {name}: compiles with GCC and its sanitizers, as Linux has them")
        sys.exit(run(names))
