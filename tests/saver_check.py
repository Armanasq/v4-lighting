#!/usr/bin/env python3
"""Checks the screen savers that play over all devices: core/savers, engine/saver.py, service/saving.py, system/awake.py and window/saver.py. No device is touched and nothing is shown
on a real screen; a private Xvfb is the screen where one is needed.

    python3 tests/saver_check.py [part ...]

What must come out, written before the first run. The desk is 1200 x 600 mm, the lights of the keyboard go from y 102.4 to 237.6, its keys F1 to F12 are at 119.6, the picture of 597.73 x 336.22 mm stands at y -305
with its lower edge 110 mm up, a strip lies 20 mm inside its edges behind it (lights at 130 and 426.2 mm), and one is below the desk. Strips take a picture each 41 ms and show it 50 ms later.

way       A thing leaves the keyboard's front edge at 0 s and goes back over the desk and up at 200 mm/s. By hand: it is at the row of F5 after (237.6 - 119.6) / 200 = 0.590 s, at the foot of the picture's
          plane after (237.6 + 305) / 200 = 2.713 s, at the picture's lower edge after 110 / 200 more = 3.263 s, in the picture's middle after 4.103 s, and at the lights behind it at
          3.363 and 4.844 s. The keys and the strip show it there at these moments, as SEEN with all delays: within 20 ms for the keys and 45 ms for the strip (half of its pictures
          each side and the raster of this check). In the dark between, from 1.1 to 2.9 s, neither shows more than 4 % of it. "Lights 100 ms later" moves both by 100 ms.
pixel     The marble's own glass in the picture (at moments when no gong or bar sounds, which light the wood around it) as the graphics card (or Mesa's software) draws it is where the world says it is, by hand from mm to pixels, within a third of its size, for a
          picture of 1280 x 720. Another monitor beside it is a window into the same world: what is at its left edge follows from the same mm.
savers    Each saver: the same seed gives the same light, another seed another; all numbers are finite and no more than 1; no step of a light over .35 within a 60th of a second unless it
          is meant as a flash (at most 1 % of the pictures); a light under DARK is out; at least a third of all light-seconds are dark, and yet some light or the picture has something to see
          in every 12 s; no shader takes pow(x, 2.) or pow(x, 4.), which is not a number for x under 0 on some graphics cards and left a black hole in the picture; in each of these places: all, laptop (keys and picture), keyboard alone, without a strip, lights without a picture, a strip behind the monitor alone.
over      What goes over an edge stays the same thing. Dominoes, by hand: the first key is the nearest to (3.2, 170), the fall is at the picture's lower edge after 1.3 s and the way there at 170 mm/s,
          and at a light behind the upper edge, 316.2 mm higher, after |x - x0| / 190 + 3.162 s more: each light there is half as bright as ever at that moment, within 0.12 s. The marble: when it
          crosses the upper edge the brightest light behind the picture is within 40 mm of it, has the hue of the keys that it stepped on (cosine .99), and is half as bright 86 mm from it (of
          72 mm glow and 12 mm light: 1.177 x 73), within .2. The lanterns: more and more of the wall is lit, over a third more after half the time than after a tenth, and none in the
          night after they have risen.
colors    A light has one color on the picture and on the wall. The LEDs of a strip (WS2812B: 622, 525 and 468 nm) are at (.69, .31), (.17, .71) and (.13, .07) of the CIE diagram and give .30, .55
          and .15 of the brightness of white. By hand, a strip looks as white as a screen's white, (.3127, .3290), with .84 red, 1 green and .50 blue. For each color of each saver what the engine
          sends to the strip then lies within .010 of the screen's color in u'v' (what is just seen beside each other is .004, what was sent before was .038 off for the lighthouse, which made its
          yellow beam pink); the lights of the keyboard get the colors as they are.
flashes   Of each saver, through the real engine with its limiter: no light flashes more than three times within a second (the words of WCAG 2.3.1), for a minute.
load      World.light() for 400 lights and World.picture(): under 1 and 1.5 ms in the mean, the slowest of a minute's pictures under 16 ms. After an hour of the world's time memory
          has grown by less than 2 MB.
begins    One rule after the other: it comes at the minute that was set and not before; not if something is against it, and then as soon as nothing is; not on battery unless wanted; not if
          it is off; not while somebody else has the session; not twice; after a crash of its process the lights go back within 3 s, and after 20 s if
          the process is still there but says nothing. Where Qt is missing it ends by itself with a word about it: nobody is there who could answer a question about installing.
against   What pactl, GNOME, KDE and logind say is read right: a microphone in use counts, a paused one, a monitor of the sound card and our own reader do not. "idle:sleep" is
          idle, "sleep:handle-lid-switch" is not.
saved     What users save is cleaned: values out of range come to the nearest good one, unknown savers to the usual one, NaN and lists are dropped, what a newer version adds stays, files
          without it stay as they are.
whole     The real service with made-up lights, the real picture on Xvfb and a program below that writes down each key it gets: it comes after the time set; keys and strip show it; a mouse
          that trembles by 3 pixels does not end it; a key ends it, also when held for a second, and neither that key nor its repeats reach the program below; the next key does; the lights show
          exactly the bytes from before within 1.5 s.
page      The page Screen saver at 1440 x 900 and 820 x 520: everything that can have the keyboard has a name; all savers are in sight at 1440 whichever is chosen; Qt says nothing; its keys and its wall are lit as World.light() says for that
          moment; a click on a saver, a switch, a slider and a color save what they say and one Undo each takes it back; a system that puts the screen off after 5 minutes is told of when the
          saver comes after 10 and not when it comes after 3; once the page is left nothing of it is worked out any more.
seed      Its days, by hand: the first day 1, the same day again 1, the next day 2, three days later 3; a preview counts nothing; a damaged file begins with 1.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from v4.core import convert, desk, looks, savers, scene, settings  # noqa: E402
from v4.core.savers import stage as stages  # noqa: E402

BOARD, UNDER, BEHIND = scene.BLACKWIDOW_V4, "t:desk", "t:ring"
PICTURE, SEEN = .041, .05   # of a strip: seconds from one picture to the next, and until it shows
PARTS = {}


def part(function):
    PARTS[function.__name__] = function
    return function


def strip(count, length, id):
    return scene.Device(id, "Strip", "strip", length, 10., 1, count, tuple(scene.Led(0, i, (((i + .5) * length / count, 5.),)) for i in range(count)))


FLOOR, RING = strip(87, 4350, UNDER), strip(112, 1706, BEHIND)


def place(*there, layers=({"pattern": "sync"},)):
    """(looks.json, devices) of the desk of this check with some of its devices: "keys", "ring", "floor"."""
    now = {"width": 1200., "depth": 600., "devices": []}
    found = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    entries, devices = [], []
    if "keys" in there:
        entries.append({"id": BOARD.id, "on": True, "x": -40., "y": 170., "angle": 0}), devices.append(BOARD)
    if "floor" in there:
        entry = {"id": UNDER, "on": True, "length": 4350, **desk.along(now, FLOOR, 4350, "under")}
        desk.set_faces(now, FLOOR, entry, ("back",))
        entries.append(entry), devices.append(FLOOR)
    if "ring" in there:
        entries.append({"id": BEHIND, "on": True, **desk.behind_screen(now, RING, y=-305)}), devices.append(RING)
    found["desk"] = {"unit": "cm", "snap": True, "current": "A", "arrangements": {"A": {"width": 1200., "depth": 600., "devices": entries}}}
    looks.show(found, looks.add(found, "Saver", list(layers)))
    return looks.clean(found)[0], devices


PLACES = {"all": ("keys", "ring", "floor", "picture"), "laptop": ("keys", "picture"), "keyboard alone": ("keys",), "without a strip": ("keys", "picture"),
          "lights without a picture": ("keys", "ring", "floor"), "strip alone": ("ring", "picture")}


def staged(name):
    there = PLACES[name]
    data, devices = place(*there)
    stage = stages.of(data, devices)
    if name == "laptop":    # its picture stands right behind its keys, and is small
        x = sum(stage.board[::2]) / 2
        stage = stages.Stage(stage.board, stage.keys, ((x, stage.board[1] - 60, 12., 344., 194., 0),), (600., 400.), stage.there)
    stage = stage if "picture" in there else stage.without(stages.PICTURE)
    points = [p for _, light in stages.points(data, devices) for p in light]
    kinds = [device.kind for device in devices for _ in device.leds]
    return stage, stages.Lamps(kinds, points, stage.desk[1], stage)


class Runner(savers.Base):
    """The thing of `way`: a small light that goes at 200 mm/s from the keyboard's front at x 3 back over the desk and up."""
    def glows(self, t):
        gone = 200 * t
        flat = 237.56 + 305
        return [(3.2, 237.56 - gone if gone < flat else -305., max(0., gone - flat), 12., 1., 1., 1.)]


def seen(saver, seconds, there=("keys", "ring", "floor"), step=1 / 240, more=None, world=None):
    """[(second, {device id: (lights, 3) of 0 to 255})] as an eye sees them, through the app's own Player with the delays of the devices."""
    from v4.engine import player
    data, devices = place(*there)
    stage = stages.of(data, devices)
    build, savers.world = savers.world, world or savers.world
    try:
        one = player.Player()
        one.listen = lambda wanted: None
        leads = {d.id: PICTURE + SEEN if d.kind == "strip" else 0. for d in devices}
        one.arrange(data, devices, leads)
        one.saver = {"id": "saver", "pattern": "saver", "saver": {"name": saver, "seed": 7, "began": 1000., "late": 0, "stage": stage.said(), **(more or {})}}
        shown, queue, following, found, now = {}, [], 0., [], -.3
        while now < seconds:
            frames = one.frames(1000. + now)
            if now >= following:
                following = now + PICTURE
                queue.append((now + PICTURE + SEEN, {d.id: frames[d.id] for d in devices if d.kind == "strip"}))
            while queue and queue[0][0] <= now:
                shown.update(queue.pop(0)[1])
            shown.update({d.id: frames[d.id] for d in devices if d.kind != "strip"})
            if now >= 0:
                found.append((now, dict(shown)))
            now += step
        return found
    finally:
        savers.world = build


def light_of(frame, device):
    cells = np.frombuffer(frame, np.uint8).reshape(device.rows, device.columns, 3)
    return np.array([cells[led.row, led.column] for led in device.leds]).max(axis=1) / 255.


@part
def way():
    told, bad = [], []
    keep, savers.OPENS = savers.OPENS, 1e-6
    try:
        for late in (0, 100):
            film = seen("marble", 5.6, more={"late": late}, world=lambda said, stage: Runner(stage, said))
            data, devices = place("keys", "ring", "floor")
            spots = {d.id: np.array(p) for d, p in stages.points(data, devices)}
            when = np.array([t for t, _ in film])
            keys, ring = np.array([light_of(f[BOARD.id], BOARD) for _, f in film]), np.array([light_of(f[BEHIND], RING) for _, f in film if BEHIND in f])

            def moment(light, numbers):  # the middle of the time in which this light is at least half as bright as ever
                one = light[:, numbers]
                on = one >= .7 * one.max()
                return float(when[-len(one):][on].mean()), float(one.max())
            at = spots[BOARD.id]
            keys_ = int(np.argmin(np.hypot(at[:, 0] - 3.2, at[:, 1] - 119.6)))
            r = spots[BEHIND]
            low, high = (int(np.argmin(np.hypot(r[:, 0] - 3.2, r[:, 2] - z))) for z in (130, 426.2))
            for name, (t, most), true, near in (("F5", moment(keys, keys_), .590, .02), ("below", moment(ring, low), 3.363, .045), ("above", moment(ring, high), 4.844, .045)):
                told.append(f"{name} {t:.3f} for {true + late / 1000:.3f} s")
                bad += [name] if abs(t - true - late / 1000) > near or most < .5 else []
            between = (when > 1.1 + late / 1000) & (when < 2.9)
            dark = max(keys[between].max(), ring[between[-len(ring):]].max())
            linear = ((dark + .055) / 1.055) ** 2.4 if dark > .04 else dark / 12.92
            told.append(f"between {linear:.3f}")
            bad += ["between"] if linear > .04 else []
    finally:
        savers.OPENS = keep
    return not bad, "; ".join(told) + (f"; WRONG {bad}" if bad else "")


@part
def savers_():
    told, shaders = [], sorted((ROOT / "v4/window/shaders").glob("saver*.[fg]*"))
    bad = [f"{one.name} has {found[0]}" for one in shaders if one.suffix != ".qsb" and (found := re.search(r"pow\((?:[^()]|\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))*, *[24]\.\)", one.read_text()))]
    for name in savers.SAVERS:
        shares = []
        for spot in PLACES:
            stage, lamps = staged(spot)
            one, twin, other = (savers.world({"name": name, "seed": seed}, stage) for seed in (3, 3, 4))
            times = np.arange(0, 75, 1 / 60)
            light = np.array([one.light(lamps, t) for t in times])
            picture = np.array([one.picture(t) for t in times[::30]])
            wrong = []
            if not all(np.allclose(twin.light(lamps, t), light[int(t * 60)]) for t in (1, 20, 50, 74)):
                wrong.append("not the same again")
            if savers.SAVERS[name].moves and np.allclose(np.array([other.light(lamps, t) for t in range(5, 70, 3)]), light[300:4200:180]):
                wrong.append("another seed gives the same")
            if not np.isfinite(light).all() or light.min() < 0 or light.max() > 1.0001 or not np.isfinite(picture).all():
                wrong.append("numbers")
            jumps = (np.abs(np.diff(light, axis=0)).max(axis=(1, 2)) > .35).mean()
            if jumps > .01:
                wrong.append(f"{jumps:.1%} jumps")
            share = (light.max(axis=2) > 0).mean()
            shares.append(share)
            if share > .67 and spot == "all":
                wrong.append(f"{share:.0%} lit")
            busy = light.max(axis=(1, 2)) > .02
            if "picture" in PLACES[spot]:
                busy = busy | np.repeat([one.busy(t) for t in times[::30]], 30)[:len(busy)]
            quiet, longest = 0, 0
            for b in busy:
                quiet = 0 if b else quiet + 1
                longest = max(longest, quiet)
            if longest > 12 * 60:
                wrong.append(f"nothing for {longest / 60:.0f} s")
            bad += [f"{name}, {spot}: {', '.join(wrong)}"] if wrong else []
        told.append(f"{name} {shares[0]:.0%} lit")
    return not bad, "; ".join(told) + ("\n      " + "\n      ".join(bad) if bad else "")


@part
def over():
    told, bad = [], []
    stage, lamps = staged("all")
    ring = np.flatnonzero(lamps.what == stages.RING)
    top = ring[lamps.points[ring, 2] > 425]
    x = lamps.points[top, 0]

    one = savers.world({"name": "dominoes", "seed": 3, "hand": (3.2, 170.)}, stage)
    first = stage.key(3.2, 170.)
    times = np.arange(0, 12, 1 / 120)
    light = np.array([one.light(lamps, t)[top].max(axis=1) for t in times])
    half = times[(light > .5 * light.max(axis=0)).argmax(axis=0)]
    true = 1.3 + math.hypot(first[0] - first[0], first[1] + 305) / 170 + np.abs(x - first[0]) / 190 + 3.162
    off = np.abs(half - true).max()
    told.append(f"dominoes at the upper edge within {off:.3f} s")
    bad += ["dominoes"] if off > .12 else []

    one = savers.world({"name": "marble", "seed": 3}, stage)
    act, _, _ = one.acts.at(0.)
    when = next(t for t in np.arange(act.shot, act.shot + 2, 1 / 240) if act.way.at(t)[2] > 110 + 336.2)
    at = act.way.at(when)[0]
    light = one.light(lamps, when)[top]
    peak = int(light.max(axis=1).argmax())
    step = act.steps[len(act.steps) // 2]
    keys = one.light(lamps, step[0] + .03)[lamps.what == stages.KEYS]
    key = keys[keys.max(axis=1).argmax()]
    same = float(light[peak] @ key / np.linalg.norm(light[peak]) / np.linalg.norm(key))
    beside = [float(light[np.argmin(np.abs(x - at - d))].max() / light[peak].max()) for d in (-86, 86) if x.min() < at + d < x.max()]
    told.append(f"marble leaves at {at:.0f} mm, brightest at {x[peak]:.0f}, hue {same:.3f}, beside {', '.join(f'{b:.2f}' for b in beside)}")
    bad += ["marble"] if abs(x[peak] - at) > 40 or same < .99 or not beside or any(abs(b - .5) > .2 for b in beside) else []

    one = savers.world({"name": "lanterns", "seed": 3, "much": 10}, stage)
    share = [float((one.light(lamps, t)[ring].max(axis=1) > .1).mean()) for t in (60, 300, 600 + 13)]
    told.append("lanterns on the wall " + ", ".join(f"{s:.0%}" for s in share))
    bad += ["lanterns"] if share[1] < share[0] * 4 / 3 or share[2] > 0 else []
    return not bad, "; ".join(told) + (f"; WRONG {bad}" if bad else "")


class One(savers.Base):
    """The same light everywhere: the color `tint`."""
    def shine(self, lamps, t):
        return np.tile(self.said["tint"], (len(lamps), 1))


@part
def colors():
    from v4.engine import made, saver as engine
    stage, lamps = staged("all")
    at, part_ = np.array([(.69, .31), (.17, .71), (.13, .07)]), np.array((.30, .55, .15))
    strip_ = np.stack([at[:, 0], at[:, 1], 1 - at.sum(axis=1)]) / at[:, 1] * part_                              # to CIE XYZ, a column for each part of the LED
    screen = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
    where = lambda xyz: np.array([4 * xyz[0], 9 * xyz[1]]) / (xyz @ (1, 15, 3))     # noqa: E731
    kinds = ["strip" if n not in (stages.KEYS, stages.PAD) else "keyboard" for n in lamps.what]
    desk_ = made.Stage(kinds, ["x"] * len(kinds), lamps.points, np.zeros(len(kinds)), 1200., 600.)
    kept, worst, white, off_keys = savers.world, (0., ""), None, 0.
    try:
        for color, name in {**{c: name for name, one in savers.SAVERS.items() for c in one.colors}, 0xFFFFFF: "white"}.items():
            light = savers.rgb(color) * .8 / savers.rgb(color).max()
            savers.world = lambda said, place, light=light: One(place, {**said, "tint": light})
            show = engine.Show(desk_)
            show.layer = {"saver": {"name": "marble", "seed": 1, "began": 0., "stage": stage.said()}}
            show.tell({}, (), 1.)
            sent = show.colors(100., False)[:, :3]
            sent = np.where(sent <= .04045, sent / 12.92, ((sent + .055) / 1.055) ** 2.4)
            ring, key = sent[np.flatnonzero(lamps.what == stages.RING)[0]], sent[np.flatnonzero(lamps.what == stages.KEYS)[0]]
            worst = max(worst, (float(np.linalg.norm(where(strip_ @ ring) - where(screen @ light))), f"{name} {color:06X}"))
            off_keys, white = max(off_keys, float(np.abs(key - light).max())), ring / ring.max()
    finally:
        savers.world = kept
    good = worst[0] < .010 and off_keys < .003 and np.abs(white - (.84, 1, .50)).max() < .01
    return good, f"farthest off on the wall: {worst[0]:.4f} ({worst[1]}); white is sent as {', '.join(f'{v:.2f}' for v in white)}; keys off by {off_keys:.4f}"


@part
def flashes():
    """A flash is a pair of opposite changes of 10 % or more of the most brightness, the darker one below 80 %."""
    bad, told = [], []
    for name in savers.SAVERS:
        film = seen(name, 60, step=1 / 60)
        worst = 0
        for device in (BOARD, RING, FLOOR):
            light = np.array([light_of(f[device.id], device) for _, f in film if device.id in f])
            light = np.where(light <= .04045, light / 12.92, ((light + .055) / 1.055) ** 2.4)
            for one in light.T:
                turns, low, high, way_ = [], one[0], one[0], 0
                for i, v in enumerate(one):
                    low, high = min(low, v), max(high, v)
                    if way_ >= 0 and high - v >= .1 and v < .8:
                        turns.append(i)
                        way_, low, high = -1, v, v
                    elif way_ <= 0 and v - low >= .1 and low < .8:
                        turns.append(i)
                        way_, low, high = 1, v, v
                worst = max([worst, *(sum(a <= t < a + 60 for t in turns) for a in turns)])
        told.append(f"{name} {worst / 2:g}")
        bad += [name] if worst > 7 else []   # 3 pairs and one change that begins the next
    return not bad, "most flashes in a second: " + ", ".join(told) + (f"; TOO MANY {bad}" if bad else "")


@part
def load():
    stage, lamps = staged("all")
    lamps = stages.some(lamps, np.arange(400) % len(lamps))
    bad, told = [], []
    for name in savers.SAVERS:
        runs = []
        for _ in range(3):  # the same thing three times, and the fastest of each moment: whatever else this computer does is not the same
            one, spent = savers.world({"name": name, "seed": 1}, stage), []
            for i in range(3600):
                start = time.perf_counter()
                one.light(lamps, i / 60)
                middle = time.perf_counter()
                one.picture(i / 60)
                spent.append((middle - start, time.perf_counter() - middle))
            runs.append(spent)
        spent = np.min(runs, axis=0) * 1000
        tracemalloc.start()
        for t in range(70, 700, 2):
            one.light(lamps, t), one.picture(t)
        before = tracemalloc.get_traced_memory()[0]
        for t in range(700, 4300, 2):
            one.light(lamps, t), one.picture(t)
        grown = (tracemalloc.get_traced_memory()[0] - before) / 1e6
        tracemalloc.stop()
        means, worst = spent.mean(axis=0), spent.sum(axis=1).max()
        told.append(f"{name} {means[0]:.2f} + {means[1]:.2f} ms, slowest {worst:.1f}, {grown:+.2f} MB")
        bad += [name] if means[0] > 1 or means[1] > 1.5 or worst > 16 or grown > 2 else []
    return not bad, "; ".join(told) + (f"; WRONG {bad}" if bad else "")


@part
def begins():
    from v4.service import saving
    os.environ.setdefault("XDG_RUNTIME_DIR", tempfile.gettempdir())
    started, against = [], [""]

    class Process:
        over = None

        def poll(self):
            return self.over

    def begin(*words, hand=None):
        started.append(words)
        return Process()
    clock = [1000.]
    saving.time = None

    def run(one, seconds, idle, **more):
        """Let `seconds` go by, `idle` seconds of no use at their start. Returns when it was started, by seconds without use."""
        found = None
        for i in range(int(seconds * 4)):
            count = len(started)
            one.step(clock[0], lambda: idle + i / 4, more.get("data", data), more.get("battery", False), more.get("away", False))
            for _ in range(100):
                if not one.asking:
                    break
                time.sleep(.002)
            if len(started) > count:
                found = idle + i / 4 if found is None else found
            clock[0] += .25
        return found
    data, bad = {"saver": {"on": True, "minutes": 2, "battery": False}}, []

    def expect(name, good):
        bad.extend([] if good else [name])
    new = lambda: saving.Saving(why=lambda: against[0], begin=begin)  # noqa: E731
    expect("at its time", (at := run(new(), 140, 0)) is not None and 120 <= at <= 121)
    expect("off", run(new(), 200, 0, data={"saver": {"on": False, "minutes": 2}}) is None and run(new(), 200, 0, data={}) is None)
    expect("battery", run(new(), 200, 0, battery=True) is None and run(new(), 130, 0, battery=True, data={"saver": {"on": True, "minutes": 2, "battery": True}}) is not None)
    expect("away", run(new(), 200, 0, away=True) is None)
    one, against[0] = new(), "a program keeps the screen on"
    expect("film", run(one, 300, 0) is None)
    against[0] = ""
    expect("after the film", (at := run(one, 30, 300)) is not None and at <= 311)
    count = len(started)
    run(one, 100, 330)
    expect("not twice", len(started) == count)
    # its process says what it plays, then it dies without a word
    one = new()
    now = clock[0]
    one.live.publish({"stamp": now, "saver": {"name": "marble", "seed": 1}})
    one.step(now, lambda: 200., data)
    expect("lights follow", one.layer and one.layer["saver"]["name"] == "marble")
    layer = one.layer
    one.live.publish({"stamp": now + 1, "saver": {"name": "marble", "seed": 1}})
    one.step(now + 1, lambda: 200., data)
    expect("the same layer", one.layer is layer)
    one.step(now + 3.9, lambda: 200., data)
    still = bool(one.layer)
    one.step(now + 4.1, lambda: 200., data)
    expect("after a crash", still and one.layer is None)
    one.live.publish({"stamp": now + 5, "saver": {"name": "marble", "seed": 1}})
    one.step(now + 5, lambda: 200., data)
    one.live.publish({"stamp": 0, "saver": None})
    one.step(now + 5.01, lambda: 0., data)
    expect("ends at once", one.layer is None)
    # on a computer that is overloaded it says nothing for a while, but it is there
    one.process = Process()
    one.live.publish({"stamp": now + 20, "saver": {"name": "marble", "seed": 1}})
    one.step(now + 38, lambda: 200., data)
    still = bool(one.layer)
    one.step(now + 41, lambda: 200., data)
    expect("slow but there", still and one.layer is None)
    if os.path.exists("/usr/bin/python3") and sys.platform != "win32":    # -S: a Python without any package
        try:
            said = subprocess.run(["/usr/bin/python3", "-S", str(ROOT / "v4lighting.py"), "--saver", "idle"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30,
                                  env={k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")})
            expect("asks nothing", said.returncode and "Open V4 Lighting to install it" in said.stderr)
        except subprocess.TimeoutExpired:
            expect("asks nothing", False)
    return not bad, "all rules" if not bad else f"WRONG {bad}"


@part
def against():
    from v4.system import awake
    sources = "1\talsa_output.pci.analog-stereo.monitor\tmodule\ts16le\tIDLE\n2\talsa_input.pci.analog-stereo\tmodule\ts16le\tRUNNING\n"

    def output(source, corked, name):
        return f'Source Output #7\n\tDriver: protocol\n\tSource: {source}\n\tCorked: {corked}\n\tProperties:\n\t\tapplication.name = "{name}"\n'
    cases = [(output(2, "no", "Calls"), True), (output(2, "yes", "Calls"), False), (output(1, "no", "Meter"), False), (output(2, "no", awake.OWN), False), ("", False),
             (output(1, "no", "Meter") + output(2, "no", "Calls"), True)]
    bad = [text for text, true in cases if awake.recording(text, sources) is not true]
    said = {}
    keep = awake._said, awake._filled, awake.WINDOWS
    awake._said = lambda *command: next((answer for key, answer in said.items() if key in " ".join(command)), "")
    awake._filled, awake.WINDOWS = lambda: False, False
    try:
        for answers, true in (({}, ""), ({"IsInhibited": "(true,)"}, awake.ON), ({"IsInhibited": "(false,)"}, ""), ({"HasInhibit": "(true,)"}, awake.ON), ({"BlockInhibited": "(<'idle:sleep'>,)"}, awake.ON),
                              ({"BlockInhibited": "(<'sleep:handle-lid-switch'>,)"}, ""), ({"BlockInhibited": "(<'idle'>,)"}, awake.ON),
                              ({"source-outputs": output(2, "no", "Calls"), "short sources": sources}, awake.TALKS)):
            said.clear(), said.update(answers)
            bad += [f"{answers}: {awake.why()}"] if awake.why() != true else []
        awake._filled = lambda: True
        said.clear()
        bad += [] if awake.why() == awake.FULL else ["full"]
    finally:
        awake._said, awake._filled, awake.WINDOWS = keep
    return not bad, f"{len(cases) + 9} answers" + (f"; WRONG {bad}" if bad else "")


@part
def saved():
    data, _ = place("keys")
    bad = []

    def cleaned(raw):
        found, problems = looks.clean({**data, "saver": raw})
        return found["saver"], problems
    good = {**savers.USUAL, "on": True, "minutes": 7, "sets": {"marble": {"pace": 1.5, "much": 2}}}
    found, problems = cleaned(good)
    bad += [] if found == good and not problems else [f"good: {found} {problems}"]
    found, problems = cleaned({"on": True, "minutes": 900, "late": -999, "saver": "gone", "screens": 3, "later": {"a": 1}})
    bad += [] if (found["minutes"], found["late"], found["saver"], found["screens"], found["later"], found["on"]) == (120, -150, "marble", "all", {"a": 1}, True) and problems == ["saver"] else [f"range: {found} {problems}"]
    for raw in ({"minutes": math.nan}, [1], "x", 5, {"on": 1, "sets": [1]}, {"sets": {"marble": {"pace": "fast", "much": math.inf, "colors": [1]}, "gone": {}}}, {"minutes": True}):
        found, _ = cleaned(raw)
        try:
            json.dumps(found, allow_nan=False)
            bad += [] if found["minutes"] == 10 and found["on"] is False and found["sets"] in ({}, {"marble": {}}) else [f"{raw}: {found}"]
        except ValueError:
            bad.append(f"{raw} not JSON")
    bad += [] if "saver" not in looks.clean(data)[0] else ["comes by itself"]
    for name in (*savers.SAVERS, "any", "gone"):
        said = savers.show(name, {**data, "saver": good}, 5)
        bad += [] if said["name"] in savers.SAVERS and said == savers.show(name, {**data, "saver": good}, 5) else [f"show {name}"]
    return not bad, "8 files" if not bad else f"WRONG {bad}"


# With a screen

def child(name, **more):
    """That part in a process and folders of its own, on a private Xvfb of 1280 x 720."""
    import pointer_check
    folder = Path(tempfile.mkdtemp(prefix="v4-saver-"))
    (folder / "rt").mkdir(mode=0o700)
    try:
        with pointer_check.display(1280, 720):
            done = subprocess.run([sys.executable, __file__, "--child", name], env={**os.environ, "V4_CHECK": str(folder), "HOME": str(folder), "XDG_RUNTIME_DIR": str(folder / "rt"),
                                  "XDG_CACHE_HOME": str(folder / "cache"), "QT_QPA_PLATFORM": "xcb", "LIBGL_ALWAYS_SOFTWARE": "1", "V4_SCREEN": os.environ["DISPLAY"], **more},
                                  capture_output=True, text=True, timeout=170)
        said = done.stdout.strip().splitlines()
        return (said[-1].startswith("GOOD"), said[-1][5:]) if said and said[-1][:5] in ("GOOD ", "BAD  ") else (False, "it said " + (done.stderr or done.stdout)[-400:])
    except subprocess.TimeoutExpired:
        return False, "not over after 170 s"
    finally:
        shutil.rmtree(folder, ignore_errors=True)


@part
def pixel():
    return child("pixel")


@part
def whole():
    return child("whole")


@part
def page():
    return child("page")


@part
def seed():
    from v4.core.savers import seed
    folder = Path(tempfile.mkdtemp(prefix="v4-seed-"))
    kept, seed.settings.data = seed.settings.data, lambda: folder
    try:
        found = [seed.days(day, keep) for day, keep in ((5, False), (5, True), (5, True), (6, False), (6, True), (9, True), (9, True), (10, False), (10, False))]
        (folder / "seed.json").write_text('{"days": [], "day": 1e999}')
        found.append(seed.days(10, True))
    finally:
        seed.settings.data = kept
        shutil.rmtree(folder)
    return found == [1, 1, 1, 2, 2, 3, 3, 4, 4, 1], str(found)


def page_():
    os.environ.update(DISPLAY=os.environ["V4_SCREEN"], QSG_RENDER_LOOP="basic", V4_DATA=os.environ["V4_CHECK"], NO_AT_BRIDGE="1")
    from PySide6.QtCore import QPoint, Qt, qInstallMessageHandler
    from PySide6.QtGui import QAccessible
    from PySide6.QtTest import QTest
    from v4.core import ipc, pictures
    from v4.system import awake
    from v4.window import app
    ipc.start_service = lambda: None
    awake.sleeps = lambda: 300
    said, bad = [], []
    qInstallMessageHandler(lambda kind, where, text: said.append(text))
    QAccessible.setActive(True)
    qt = app.application()
    view, bridge = app.window()
    data, devices = place("keys", "ring", "floor")
    bridge.live_devices = devices
    bridge._edit("Desk", lambda now: now.update(desk=data["desk"]))
    bridge._scene()
    page = view.rootContext().contextProperty("X")
    view.resize(1440, 900)
    view.show(), view.requestActivate()

    def spin(seconds=.4):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            bridge.tick(), qt.processEvents()
            time.sleep(.01)

    def controls():
        found, waiting, corner = [], [QAccessible.queryAccessibleInterface(view)], view.mapToGlobal(QPoint(0, 0))
        while waiting:
            face = waiting.pop(0)
            for one in map(face.child, range(face.childCount())):
                if one and one.isValid() and not one.state().invisible:
                    found.append((one.text(QAccessible.Name), one.rect().translated(-corner), one))
                    waiting.append(one)
        return found

    def click(name, across=.5):
        rect = next(rect for text, rect, _ in controls() if text == name)
        QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(round(rect.x() + across * rect.width()), rect.center().y()))
        spin()
    saved = lambda: bridge.store.data.get("saver") or savers.USUAL    # noqa: E731

    def expect(name, good):
        bad.extend([] if good else [name])
    spin(1)
    page.choose("fireflies")    # not the first one: those before it must be there too
    view.rootObject().setProperty("place", "saver")
    spin(1.5)
    left = {}
    for text, rect, _ in controls():    # "Fireflies" is also a slider, further to the right
        left[text] = min(left.get(text, 9999), rect.left() if rect.right() > 0 else 9999)
    out = [one["label"] for one in page.worlds if left.get(one["label"], 9999) > 1000]
    expect(f"out of sight: {out}", not out)
    for size in ((820, 520), (1440, 900)):
        view.resize(*size)
        spin(1)
        expect(f"{size} without a name", all(text for text, _, face in controls() if face.state().focusable))
    page.choose("marble")
    click("The whale")
    expect("a click on a saver", saved()["saver"] == "whale" and page.picture.said["name"] == "whale")
    bridge.undo(), spin()
    expect("undone", saved()["saver"] == "marble")
    click("The whale")
    click("Screen saver comes by itself")
    expect("on", saved()["on"] is True)
    expect("the hint", "5 min" in page.all["when"])
    page.set("minutes", 3., "a")
    expect("no hint", page.all["when"] == "" and saved()["minutes"] == 3)
    click("Colors Milky sea")
    expect("colors", saved()["sets"]["whale"]["colors"] == [0x2BFFC8, 0xE8F4FF])
    bridge.undo(), spin()
    expect("colors undone", not saved()["sets"].get("whale", {}).get("colors"))
    page.setOne("much", 9., "b"), page.setOne("pace", 150, "c")
    expect("much and pace", saved()["sets"]["whale"] == {"much": 9, "pace": 1.5})
    page.usual()
    expect("as it was", "whale" not in saved()["sets"])
    spin()
    for t in (3., 8.):
        page.picture.began = time.monotonic() - t
        bridge.tick()       # it works its colors out at the end of a turn
        moment = time.monotonic() - page.picture.began
        first, light = bridge.first[BOARD.id], pictures.encoded(page.picture.world.light(page.lamps, moment))
        numbers = [n for n, at in enumerate(page.order) if first <= at < first + len(BOARD.leds)]
        shown = bridge.colors[page.row, first:first + len(BOARD.leds)]
        expect(f"the keys at {t:g} s", np.abs(shown - light[numbers]).max() < .12 and light.max() > .1)
        expect(f"the wall at {t:g} s", page.back.rows[3::2, :3].max() > .02)
    row = page.row
    view.rootObject().setProperty("place", "gear")
    spin()
    expect("it goes on unseen", page.picture is None and "saver" not in bridge.rows and row)
    expect("Qt says " + "; ".join(dict.fromkeys(said))[:300], not said)
    return not bad, "two sizes" + (f"; WRONG {bad}" if bad else "")


def pixel_():
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QVector4D
    from PySide6.QtQuick import QQuickView
    from v4.window import app, saver
    from v4.window.showing import Showing
    qt = app.application()
    stage, _ = staged("all")
    showing = Showing({"name": "marble", "seed": 3}, stage, 0.)
    x, _, foot, wide, high, _ = stage.screen
    world, bad, told = showing.world, [], []
    quiet = lambda t: not any(loud > .05 for *_, loud, _ in world.sounding(*world.acts.at(t * world.pace)[:2]))  # noqa: E731  a gong just struck lights the wood as brightly as the glass is
    times = [t for t in np.arange(4, 120, .5) if world.busy(t) and quiet(t)][::7][:5]
    for shift, name in ((0., "in front"), (200., "beside")):   # a picture that begins 200 mm further right
        view = QQuickView()
        view.resize(1280, 720)
        view.setResizeMode(QQuickView.SizeRootObjectToView)
        view.setInitialProperties({"world": showing, "rect": QVector4D(x - wide / 2 + shift, foot, wide, high)})
        view.setSource(QUrl.fromLocalFile(str(saver.HERE / "qml/SaverPicture.qml")))
        view.show()
        for t in times:
            showing.tick(float(t))
            qt.processEvents()
            image = view.grabWindow()
            got = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[:, :4 * image.width()].reshape(image.height(), image.width(), 4)[:, :, :3].astype(float).sum(axis=2)
            place = next(p for p, *_ in world.marbles(t))
            true = np.array([(place[0] + showing.shift.x() * -1 - (x - wide / 2 + shift)) / wide * 1280, (1 - (place[2] - showing.shift.y() - foot) / high) * 720])
            if not 40 < true[0] < 1240:
                continue
            r = world.r / wide * 1280
            rows, columns = np.mgrid[0:720, 0:1280]
            near = np.hypot(columns - true[0], rows - true[1]) < 3 * r
            bright = got * near > .55 * got[near].max()     # the glass
            found = np.array([columns[bright].mean(), rows[bright].mean()])
            off = float(np.hypot(*(found - true)))
            told.append(f"{off:.1f}")
            bad += [f"{name} at {t:g} s: {found.round()} for {true.round()}"] if off > r / 2 or got[near].max() < 300 else []
        view.close()
    return not bad and len(told) > 5, f"off by {', '.join(told)} pixels, the marble's radius is {world.r / wide * 1280:.0f}" + (f"; WRONG {bad}" if bad else "")


BELOW = """import sys
from PySide6.QtWidgets import QApplication, QTextEdit
class Text(QTextEdit):
    def keyPressEvent(self, e):
        print(e.text(), end="", flush=True)
app = QApplication(sys.argv)
text = Text()
text.resize(500, 300)
text.show()
text.activateWindow()
print(".", end="", flush=True)
app.exec()"""


def whole_():
    import service_check
    os.environ["DISPLAY"] = os.environ["V4_SCREEN"]     # which that one takes away
    from v4.service import saving
    from v4.system import awake
    folder, bad, told = Path(os.environ["V4_CHECK"]), [], []
    saving.Saving.__init__.__defaults__ = (lambda: "", awake.begin)
    below = subprocess.Popen([sys.executable, "-c", BELOW], stdout=open(folder / "keys", "w"))  # noqa: SIM115
    key = lambda *words: subprocess.run(["xdotool", *words], check=True)  # noqa: E731
    written = lambda: (folder / "keys").read_text()     # noqa: E731
    keyboard, ring = service_check.Seen(scene.BLACKWIDOW_V4), service_check.Seen(strip(112, 1706, "ring"))
    service, edit, run = service_check.serving(keyboard, ring)
    try:
        edit(lambda data: data.update(saver={"on": True, "minutes": 1, "saver": "marble"}))
        idle = [0.]
        service.idle = lambda: idle[0]
        while written() != ".":
            run(.1)
        key("mousemove", "100", "100")  # without a window manager the keys go to what is below the mouse, once the picture is gone
        run(.5)
        key("key", "a")
        run(.5)
        bad += [] if written() == ".a" else [f"the program below does not hear: {written()!r}"]
        before = keyboard.frames[-1][1], ring.frames[-1][1]
        idle[0] = 55.
        run(1)
        bad += ["too early"] if service.saving.layer else []
        idle[0] = 61.
        start = time.monotonic()
        while not service.saving.layer and time.monotonic() - start < 25:
            run(.05)
        told.append(f"came after {time.monotonic() - start:.1f} s")
        shown = time.monotonic()
        lit = [0]
        while min(lit) < 20 and time.monotonic() - shown < 15:     # the marble is on the keys for its first five seconds or so, and nothing of it is on the wall
            run(1)
            lit = [len({frame for when, frame in light.frames if when > start}) for light in (keyboard, ring)]
        bad += [f"pictures {lit}"] if min(lit) < 20 else []
        for x, y in ((3, 1), (-3, 2), (2, -3)):
            key("mousemove_relative", "--", str(x), str(y))
            run(.3)
        bad += [] if service.saving.layer else ["a trembling mouse ended it"]
        process = service.saving.process
        key("keydown", "b")
        begun = time.monotonic()
        while service.saving.layer and time.monotonic() - begun < 5:
            run(.01)
        told.append(f"the lights went back after {time.monotonic() - begun:.2f} s")
        bad += ["a key did not end it"] if service.saving.layer else []
        idle[0] = 0.
        run(max(0., 1 - (time.monotonic() - begun)))
        key("keyup", "b")
        while process and process.poll() is None and time.monotonic() - begun < 12:
            run(.05)
        bad += ["the picture stayed"] if process and process.poll() is None else []
        run(1.)
        bad += [] if written() == ".a" else [f"the key landed below: {written()!r}"]
        key("key", "c")
        run(.5)
        bad += [] if written() == ".ac" else [f"the next key did not: {written()!r}"]
        bad += [] if (keyboard.frames[-1][1], ring.frames[-1][1]) == before else ["the lights show something else than before"]
    finally:
        below.terminate(), below.wait()
        service.release()
    return not bad, "; ".join(told) + (f"; WRONG {bad}" if bad else "")


NEEDS = {"pixel": ("Xvfb",), "page": ("Xvfb",), "whole": ("Xvfb", "xdotool")}


def main():
    wanted = [{"savers": "savers_"}.get(name, name) for name in sys.argv[1:]] or list(PARTS)
    if set(wanted) - set(PARTS):
        sys.exit(f"Parts: {', '.join(PARTS)}")
    bad = []
    for name in wanted:
        missing = [tool for tool in NEEDS.get(name, ()) if not shutil.which(tool)]
        ok, detail = (None, f"needs {', '.join(missing)}") if missing else PARTS[name]()
        bad += [name] if ok is False else []
        print(f"{'SKIP' if ok is None else 'PASS' if ok else 'FAIL'}  {name.rstrip('_'):<9} {detail}", flush=True)
    print("Saver check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
    sys.exit(bool(bad))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        good, words = {"pixel": pixel_, "whole": whole_, "page": page_}[sys.argv[2]]()
        print("GOOD " if good else "BAD  ", words, sep="", flush=True)
        os._exit(0)
    main()
