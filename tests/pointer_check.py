#!/usr/bin/env python3
"""Checks the effects that follow the mouse pointer, from its place on the screen to the bytes a keyboard gets. The pointer is one of a private Xvfb,
moved with xdotool or made up; the real screen, pointer and lights of whoever runs this are never read. About a minute.

    python3 tests/pointer_check.py [part ...]

Needs xvfb, xdotool, xrandr and cc for the parts "screen" and "delay"; they say SKIP without. Pass criteria, written before the first run. Known
answers are worked out by hand from the places of the lights in core/scene.py and the size of the screens, never by the engine:
screen    v4/system/pointer.py on Xvfb. On 1920 x 1080 the four corners are (0, 0), (1, 0), (0, 1), (1, 1), and pixel (480, 270) is (480 / 1919, 270 / 1079).
          Two screens side by side are one area of 3200 x 1080 to X: (2560, 512) is (2560 / 3199, 512 / 1079). When the area shrinks to 1920 x 1080 while
          it is read, the pointer that lay at (480, 270) is there again with (480 / 1919, 270 / 1079), without starting anew
refused   under Wayland, without an X server, and when the X server is killed under it: None, a sentence for the user, and no crash. Within 4 s of a
          new server on the same display it reads again. Under Wayland nothing is even connected to
windows   the same with a made-up user32: a screen of 1920 x 1080 to the left of the main one of 2560 x 1440: (-1920, 0) is (0, 0), (2559, 1439) is (1, 1),
          and (0, 0) is (1920 / 4479, 0). While the lock screen is in front Windows says nothing: None
place     cursor of 70 mm on a grid of lights 5 mm apart: the middle of its light is where the hand calculation says, for the middle and points inside
          within 1 mm. In the four corners the brightest light is the one in that corner. The same on the two keyboards of a desk, where the light
          nearest to the calculated place is the brightest, or within 2 % of it. A strip 5 mm outside the edge of the desk shows it where the pointer is at the edge of the screen
turned    a keyboard turned by 0, 90, 180 and 220 degrees: as the pointer goes right, the middle of the light goes right on the desk at each step, and does
          not go up or down by more than 10 mm; as it goes down, the same downward. With "Each device", the same
size      30, 70 and 200 mm at softness 0, .6 and 1: the light is brighter than half over that width, within half a key, 9.5 mm
smooth    30 mm wide and hard, moved in steps of 1 mm along the letters: no light changes by more than 25 of 255 in one step, and between the keys the
          brightest one still has at least half of the light
trail     .5 s: a pointer that jumps 200 mm to the right leaves light behind it on the way, .25 s later darker, after .6 s none. With 0 none at any time.
          At 30 and at 60 pictures a second the same picture, within 1
rest      "Brightness at rest" 20 %: after 4 s without moving the brightest light has .2 of before, within 2 %, and all of it again in the first picture
          in which the pointer has moved
swing     the comet hangs on a spring: after a jump it flies past the pointer by exp(-pi z / sqrt(1 - z^2)) of the way, 37 % for a damping z of .3, within 3 %;
          for a hand that moves in curves its head is within 7.5 mm of where the equation of the spring, solved here in small steps, has it
embers    the same way of 200 mm made in .1 s throws light at least twice as far beyond its end as in .6 s. After 3 s of rest only the glow is left
river     black within 3/4 of the stone's radius. Beside the stone, at 1.2 radii from its middle, the picture drifts 1 + 1 / 1.2^2 = 1.69 times as fast as far
          away, within 10 %: the speed there in the textbooks' flow around a cylinder
frost     half a second at one place melts it there and nothing 200 mm away; after 60 s the ice is as it was without a pointer, within 2
paint     white paint on black is there along the whole stroke, 240 or more after half a second; 9 s after the stroke, has exp(-1) of its values, as the engine dims all light (engine_check.py, C2): 94 of 255, within 3; and after three widths
          of the screen the same color comes again, within 8
steady    all of them: the same way at 30, 60 and 120 pictures a second gives the same picture, within 3, and after an hour without a picture they go on
nobody    no place known: black, or what lies below for a layer over another one
reads     in the service: another effect, an idle layer that waits, all lights off and lights gone dark for idleness bring 0 reads of the pointer; the cursor
          one for each picture. Nothing about where it is goes to the window
delay     the real service, hub and driver with a simulated BlackWidow V4: from just before the pointer is put somewhere to the last byte of the first
          picture with another place, 150 times at random moments. The median is under 33 ms, two pictures at 60 a second, and the worst under 100 ms
flash     a pointer that jumps between two corners 10 times a second, shakes, or circles 6 times a second, with cursors of 70 to 600 mm: at most 3
          flashes in any second on more than a quarter of the keyboard, counted by engine_check.py's own detector
time      a picture costs no more processor time than `water` on the same desk with an open pointer trail of 3 s, median of 5 runs
"""
import contextlib
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tests/native")]
from v4.core import scene  # noqa: E402
from v4.core.scene import Device, Led, Place  # noqa: E402
from v4.engine import native  # noqa: E402
from v4.system import pointer  # noqa: E402

results = []
KEYBOARD, PAD, TITAN = scene.BLACKWIDOW_V4, scene.GOLIATHUS, scene.TITAN_KEYBOARD
WIDE, HIGH = 490, 200
FINE = Device("fine", "Fine", "other", WIDE, HIGH, 41, 99, tuple(Led(r, c, ((5. * c, 5. * r),)) for r in range(41) for c in range(99)))
CURSOR = {"pattern": "cursor", "colors": [0xFFFFFF], "trail": 0.}


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}", flush=True)


def lights(engine, device, look, place, now=1.):
    """(where each light of the device is in mm, how bright it is, 0 to 255) with the pointer at this place."""
    engine.point(place, now)
    frame = np.frombuffer(engine.render(look, now)[device.id], np.uint8).reshape(-1, 3)
    return np.array([np.mean(light, axis=0)[:2] for light in engine.points[device.id]]), frame[[k.row * device.columns + k.column for k in device.leds]].max(axis=1).astype(float)


def middle(at, bright):
    return (at * bright[:, None]).sum(axis=0) / max(bright.sum(), 1e-9)


@contextlib.contextmanager
def display(width=1920, height=1080, number=None):
    """A private X server. -noreset, or the pointer would go back to the middle whenever the last program closes its connection."""
    r, w = os.pipe()
    server = subprocess.Popen(["Xvfb", *([number] if number else []), "-displayfd", str(w), "-screen", "0", f"{width}x{height}x24", "-nolisten", "tcp", "-noreset"],
                              pass_fds=[w], stderr=subprocess.DEVNULL)
    os.close(w)
    with open(r) as said:
        name = ":" + said.readline().strip()
    with mock.patch.dict(os.environ, DISPLAY=name, XDG_SESSION_TYPE="x11"):
        os.environ.pop("WAYLAND_DISPLAY", None)
        try:
            yield name, server
        finally:
            server.terminate()  # not kill: it would leave its lock and socket to the next one
            server.wait()


def move(x, y):
    subprocess.run(["xdotool", "mousemove", str(x), str(y)], check=True)


def near(a, b, most=1e-6):
    return a is not None and all(abs(p - q) <= most for p, q in zip(a, b))


def screen():
    told = []
    with display():
        read = pointer.watch()
        for x, y, *want in ((0, 0, 0, 0), (1919, 0, 1, 0), (0, 1079, 0, 1), (1919, 1079, 1, 1), (480, 270, 480 / 1919, 270 / 1079)):
            move(x, y)
            told.append(near(read(), want))
    with display(3200, 1080):
        seen = pointer.Pointer()
        move(2560, 512)
        told.append(near(seen.read(0.), (2560 / 3199, 512 / 1079)))
        move(480, 270)
        first = seen.read(0.)
        for arguments in (["--newmode", "one", "60", "1920", "1930", "1940", "2000", "1080", "1090", "1100", "1110"], ["--addmode", "screen", "one"], ["--output", "screen", "--mode", "one"]):
            subprocess.run(["xrandr", *arguments], check=True)
        move(480, 270)
        told += [near(first, (480 / 3199, 270 / 1079)), near(seen.read(0.), (480 / 1919, 270 / 1079))]
    check("screen", all(told), f"corners, a point inside, two screens, a screen that goes: {told}")


def refused():
    told, opened = [], []
    with mock.patch.dict(os.environ, XDG_SESSION_TYPE="wayland", DISPLAY=":0"), mock.patch.object(pointer.ctypes, "CDLL", opened.append):
        seen = pointer.Pointer()
        told.append((seen.read(0.) is None and "Wayland" in seen.trouble and not opened, seen.trouble))
    with mock.patch.dict(os.environ, XDG_SESSION_TYPE="x11", DISPLAY=":987"):
        os.environ.pop("WAYLAND_DISPLAY", None)
        seen = pointer.Pointer()
        told.append((seen.read(0.) is None and "X11" in seen.trouble, seen.trouble))
    if shutil.which("Xvfb"):
        with display() as (name, server):
            seen = pointer.Pointer()
            before = seen.read(0.)
            server.terminate()
            server.wait()
            told.append((before is not None and seen.read(1.) is None and "X11" in seen.trouble and seen.read(2.) is None, seen.trouble))
            with display(number=name):
                told.append((seen.read(5.) is not None and not seen.trouble, "back"))
    check("refused", all(ok for ok, _ in told), "; ".join(f"{ok}: {text}" for ok, text in told))


def windows():
    at = [0, 0, True]

    def place(point):
        point.x, point.y = at[:2]
        return at[2]
    user = types.SimpleNamespace(GetCursorPos=mock.Mock(side_effect=place), GetSystemMetrics=mock.Mock(side_effect={76: -1920, 77: 0, 78: 4480, 79: 1440}.get))
    told = []
    with mock.patch.object(pointer.ctypes, "WinDLL", lambda name: user, create=True), mock.patch.object(sys, "platform", "win32"):
        read = pointer.watch()
        for x, y, *want in ((-1920, 0, 0, 0), (2559, 1439, 1, 1), (0, 0, 1920 / 4479, 0)):
            at[:2] = x, y
            told.append(near(read(), want))
        at[2] = False
        told.append(read() is None)
    check("windows", all(told), str(told))


def place():
    engine, wrong = native.Engine([FINE]), []
    for x, y in ((.5, .5), (.25, .5), (.7, .3)):
        at, bright = lights(engine, FINE, CURSOR, (x, y))
        got, want = middle(at, bright), ((x - .5) * WIDE, (y - .5) * HIGH)
        wrong += [] if math.dist(got, want) <= 1 else [((x, y), want, got)]
    desk = {KEYBOARD.id: Place(-140, 230), TITAN.id: Place(0, -150)}
    both = native.Engine([KEYBOARD, TITAN], desk)
    spots = np.array([points[0] for device in (KEYBOARD, TITAN) for _, points in scene.on_desk(device, desk[device.id])])
    left, top, right, bottom = *spots.min(axis=0), *spots.max(axis=0)
    fits = []
    for engine, devices, box in ((native.Engine([FINE]), [FINE], (-WIDE / 2, -HIGH / 2, WIDE / 2, HIGH / 2)), (both, [KEYBOARD, TITAN], (left, top, right, bottom))):
        for x, y in ((0, 0), (1, 0), (0, 1), (1, 1), (.5, .5), (.3, .9), (.6, .2)):
            want, seen = (box[0] + x * (box[2] - box[0]), box[1] + y * (box[3] - box[1])), []
            for device in devices:
                at, bright = lights(engine, device, {**CURSOR, "scale": 200, "softness": 1.}, (x, y))
                seen += [(math.dist(spot, want), value) for spot, value in zip(at, bright)]
            nearest, brightest = min(seen)[1], max(value for _, value in seen)
            fits.append(f"{min(seen)[0]:.0f}")
            wrong += [] if nearest >= .98 * brightest and (brightest > 0 or min(seen)[0] > 200) else [((x, y), nearest, brightest)]
    rim = [(-600 + 50 * i, y) for y in (-455, 455) for i in range(25)] + [(x, -450 + 50 * i) for x in (-605, 605) for i in range(19)]  # 5 mm outside a desk of 1200 x 900
    strip = Device("rim", "Rim", "strip", 0, 0, 1, len(rim), tuple(Led(0, i, (point,)) for i, point in enumerate(rim)))
    around = native.Engine([KEYBOARD, strip], {"rim": Place()}, (-600, -450, 600, 450))
    for x, y in ((0, 0), (1, 1), (1, .5), (.25, 0), (.5, 1)):
        at, bright = lights(around, strip, CURSOR, (x, y))
        want = -600 + 1200 * x, -450 + 900 * y
        wrong += [] if bright.max() > 200 and math.dist(at[bright.argmax()], want) <= 30 else [("rim", (x, y), bright.max(), at[bright.argmax()])]
    check("place", not wrong, f"mm from the calculated place to the nearest light: {' '.join(fits)}; wrong: {wrong[:3]}")


def turned():
    wrong, steps = [], 0
    for angle in (0, 90, 180, 220):
        for spread in (0, 1):
            engine = native.Engine([KEYBOARD, TITAN], {KEYBOARD.id: Place(-300, 0, angle), TITAN.id: Place(300, 0)})
            spots = [point[0] for id in (KEYBOARD.id, TITAN.id) for light in engine.points[id] for point in light]
            over = .5 if spread else (-300 - min(spots)) / (max(spots) - min(spots))  # the middle of the keyboard
            for axis in (0, 1):
                path = []
                for i in range(41):
                    share = [over, .5]
                    share[axis] = i / 40
                    at, bright = lights(engine, KEYBOARD, {**CURSOR, "spread": spread, "scale": 200, "softness": 1.}, share, i / 60)
                    if spread and .1 < share[axis] < .9 or bright.max() > 250:  # well on the keyboard
                        path.append(middle(at, bright))
                way = np.diff(np.array(path), axis=0)
                steps += len(way)
                if len(way) < 5 or (way[:, axis] <= 0).any():
                    wrong.append((angle, spread, "right" if axis == 0 else "down", len(way), float(way[:, axis].min()) if len(way) else None))
    check("turned", not wrong, f"{steps} steps; wrong: {wrong}")


def size():
    wrong, seen = [], []
    for wide in (30, 70, 200):
        for softness in (0, .6, 1):
            at, bright = lights(native.Engine([FINE]), FINE, {**CURSOR, "scale": wide, "softness": softness}, (.5, .5))
            row = abs(at[:, 1]) < 1
            got = 5 * (bright[row] > 127).sum()
            seen.append(f"{got}")
            wrong += [] if abs(got - wide) <= 9.5 else [(wide, softness, got)]
    check("size", not wrong, f"mm: {' '.join(seen)}; wrong: {wrong}")


def smooth():
    engine, spots = native.Engine([KEYBOARD]), [points[0] for _, points in scene.on_desk(KEYBOARD, Place())]
    left, top, right, bottom = min(x for x, _ in spots), min(y for _, y in spots), max(x for x, _ in spots), max(y for _, y in spots)
    keys = {label: points[0] for label, points in ((led_label(led), points) for led, points in scene.on_desk(KEYBOARD, Place())) if label}
    before, jump, least = None, 0, 255
    for name, (x0, y0), way in (("along", keys["W"], 150), ("between", (keys["W"][0] + 9.5, (keys["W"][1] + keys["S"][1]) / 2), 130)):
        before = None
        for step in range(way):
            _, bright = lights(engine, KEYBOARD, {**CURSOR, "scale": 30, "softness": 0.}, ((x0 + step - left) / (right - left), (y0 - top) / (bottom - top)), step / 60)
            jump = max(jump, abs(bright - before).max() if before is not None else 0)
            before, least = bright, min(least, bright.max())
    check("smooth", jump <= 25 and least >= 127, f"largest change for 1 mm: {jump:.0f} of 255; darkest moment: {least:.0f}")


def led_label(led):
    from v4.core.layout import NAMES
    return next((name for name, cell in NAMES.items() if cell == (led.row, led.column)), "")


def trail():
    def run(seconds, fps):
        engine, seen = native.Engine([FINE]), []
        for i in range(2 * fps + 1):
            now = i / fps
            at, bright = lights(engine, FINE, {**CURSOR, "trail": seconds}, (.5 + (.2 if now >= 1 else -.2), .5), now)
            way = (abs(at[:, 1]) < 1) & (abs(at[:, 0]) < 40)
            seen.append(bright[way].min())
            if abs(now - 1.2) < 1e-6:
                picture = bright
        return [seen[round(t * fps)] for t in (1 + 2 / 30, 1.25, 1.6)], picture
    (first, later, last), at_30 = run(.5, 30)
    _, at_60 = run(.5, 60)
    none, _ = run(0., 30)
    # The jump happens within one step between two readings, so with fewer readings it is a slower one: compare what is there of it all the same
    apart = abs(at_30 - at_60).max()
    check("trail", first > later > 0 == last and none == [0, 0, 0] and first > 100, f"halfway: {first:.0f}, {later:.0f}, {last:.0f}; without: {none}; 30 against 60 pictures: {apart:.0f} apart")
    slow = [None, None]
    for n, fps in enumerate((30, 60)):
        engine = native.Engine([FINE])
        for i in range(fps + 1):
            _, slow[n] = lights(engine, FINE, {**CURSOR, "trail": .5}, (.2 + .6 * i / fps, .5), i / fps)
    check("rate", abs(slow[0] - slow[1]).max() <= 1, f"a steady move at 30 and 60 pictures a second: {abs(slow[0] - slow[1]).max():.0f} apart")


def rest():
    engine, look = native.Engine([FINE]), {**CURSOR, "rest": .2}
    seen = [lights(engine, FINE, look, (.5, .5), i / 60)[1].max() for i in range(241)]
    after = lights(engine, FINE, look, (.51, .5), 241 / 60)[1].max()
    check("rest", abs(seen[-1] - .2 * seen[0]) <= .02 * 255 and after >= .99 * seen[0] and seen[0] > 250, f"{seen[0]:.0f}, at rest {seen[-1]:.0f}, moved again {after:.0f}")


def drawn(engine, look, place, now):
    """How bright each light of FINE is, as lights() says it."""
    engine.point(place, now)
    return np.frombuffer(engine.render(look, now)["fine"], np.uint8).reshape(-1, 3).max(axis=1).astype(float)


def head(engine, look, place, now):
    at, bright = lights(engine, FINE, look, place, now)
    return at[bright.argmax()]


def swing():
    look, corner = {"pattern": "swing", "colors": [0xFFFFFF], "trail": .1, "scale": 40}, np.array([-2.5, -2.5])
    engine, jump = native.Engine([FINE]), []
    corner = np.array([lights(engine, FINE, CURSOR, (0, 0), 0.)[0].min(axis=0), lights(engine, FINE, CURSOR, (0, 0), 0.)[0].max(axis=0)])
    engine = native.Engine([FINE])
    for i in range(181):
        jump.append((head(engine, look, (.2 if i < 60 else .6, .5), i / 60)[0] - corner[0][0]) / (corner[1][0] - corner[0][0]))
    past, want = (max(jump) - .6) / .4, math.exp(-math.pi * .3 / math.sqrt(1 - .09))
    way = lambda t: np.array([.5 + .3 * math.sin(2.1 * t), .5 + .25 * math.sin(3.3 * t)])  # noqa: E731
    engine, x, u, off, parts = native.Engine([FINE]), way(0), np.zeros(2), 0., 200
    for i in range(1, 241):
        a, b = way((i - 1) / 60), way(i / 60)
        for n in range(parts):
            u = u + (36 * (a + (b - a) * (n + .5) / parts - x) - 2 * .3 * 6 * u) / 60 / parts
            x = x + u / 60 / parts
        if i == 1:
            head(engine, look, tuple(way(0)), 0.)  # its time begins with the first picture
        found = head(engine, look, tuple(b), i / 60)
        off = max(off, math.dist(found, corner[0] + x * (corner[1] - corner[0])))
    check("swing", abs(past - want) <= .03 and off <= 7.5, f"past the pointer by {past:.3f}, by the formula {want:.3f}; at most {off:.1f} mm from the solved spring")


def embers():
    def beyond(seconds):
        engine, far = native.Engine([FINE]), 0
        for i in range(260):
            now = i / 60
            at, bright = lights(engine, FINE, {"pattern": "embers"}, (.1 + .4 * min(1, now / seconds), .3), now)
            seen = at[bright > 25][:, 0].max() - at[:, 0].min() - .5 * 490
            far = max(far, seen if now > seconds else 0)
        return far, bright
    (fast, end), (slow, _) = beyond(.1), beyond(.6)
    at, glow = lights(native.Engine([FINE]), FINE, {"pattern": "embers"}, (.5, .3), 0.)
    check("embers", fast >= 2 * slow and abs(end - glow).max() <= 1, f"{fast:.0f} mm beyond the end of a fast way, {slow:.0f} of a slow one; at rest {abs(end - glow).max():.0f} from the glow alone")


def river():
    look, radius = {"pattern": "river", "spread": 0}, 125.
    spots = [(x, y) for y in (150., 1500.) for x in (-3., 0., 3.)] + [(0., 0.), (90., 0.), (0., -90.), (-1000., -1500.), (1000., 1500.)]
    device = Device("line", "Line", "other", 1, 1, 1, len(spots), tuple(Led(0, i, (p,)) for i, p in enumerate(spots)))
    engine, seen = native.Engine([device], {"line": Place()}, (-2000, -2000, 2000, 2000)), []
    at = np.array([np.mean(light, axis=0)[:2] for light in engine.points["line"]])
    low, high = at.min(axis=0), at.max(axis=0)
    place = tuple((at[6] - low) / (high - low))
    for i in range(18000):
        engine.point(place, i / 60)
        seen.append(np.frombuffer(engine.render(look, i / 60)["line"], np.uint8).reshape(-1, 3).astype(float)[:, 1])
    seen = np.array(seen)
    speed = []
    for n in (1, 4):
        change, slope = (seen[2:, n] - seen[:-2, n]) * 30, (seen[1:-1, n + 1] - seen[1:-1, n - 1]) / 6
        speed.append(-(change * slope).sum() / (slope ** 2).sum())
    want = 1 + (radius / 150) ** 2
    check("river", seen[:, 6:9].max() == 0 and abs(speed[0] / speed[1] / want - 1) <= .1, f"{speed[0]:.0f} mm/s beside the stone, {speed[1]:.0f} far away: {speed[0] / speed[1]:.2f} times, by the formula {want:.2f}")


def frost():
    look, engine, calm = {"pattern": "frost", "background": 0}, native.Engine([FINE]), native.Engine([FINE])
    at, _ = lights(engine, FINE, look, (.25, .5), 0.)
    for i in range(31):
        warm, cold = drawn(engine, look, (.25, .5), i / 60), drawn(calm, look, None, i / 60)
    middle_ = at.min(axis=0) + (at.max(axis=0) - at.min(axis=0)) * (.25, .5)
    away = np.hypot(*(at - middle_).T)
    for i in range(31, 1831):
        back, ever = drawn(engine, look, None, i / 30), drawn(calm, look, None, i / 30)
    check("frost", warm[away < 20].max() <= 5 and abs(warm - cold)[away > 200].max() <= 1 and cold.min() > 30 and abs(back - ever).max() <= 2,
          f"at the pointer {warm[away < 20].max():.0f} of {cold[away < 20].max():.0f}, far away {abs(warm - cold)[away > 200].max():.0f} apart, after a minute {abs(back - ever).max():.0f}")


def paint():
    look, engine = {"pattern": "paint", "colors": [0xFFFFFF], "background": 0}, native.Engine([FINE])
    for i in range(31):
        drawn(engine, look, (i / 30, .5), i / 60)
    at, fresh = lights(engine, FINE, look, None, .5)
    for i in range(1, 541):
        dry = drawn(engine, look, None, .5 + i / 60)
    line = abs(at[:, 1] - at[:, 1].mean()) < 3
    want, last = 255 * math.exp(-1), dry[line & (at[:, 0] > at[:, 0].max() - 20)].max()
    engine, frames = native.Engine([FINE]), []
    for i in range(361):  # three times to the right side and back
        place = abs((i / 60 + 1) % 2 - 1), .5
        engine.point(place, i / 60)
        frames.append(np.frombuffer(engine.render({"pattern": "paint"}, i / 60)["fine"], np.uint8).reshape(-1, 3).astype(int)[20 * 99 + round(98 * place[0])])
    again = max(abs(a - b).max() for a, b in zip(frames[10:170], frames[190:350]))  # 180 pictures are three widths; at 180 the hand is on the other side
    check("paint", abs(last - want) <= 3 and fresh[line].min() >= 240 and again <= 8, f"after 9 s {last:.0f}, by the formula {want:.0f}; after three widths the color is {again} apart")


def steady():
    import engine_check
    apart, dead = {}, []
    for name in FOLLOWERS:
        films = []
        for fps in (30, 60, 120):
            engine, film = native.Engine([FINE]), []
            for i in range(3 * fps + 1):
                n, part = divmod(i / fps * 30 + 1e-9, 1)
                a, b = engine_check.hand(n / 30), engine_check.hand((n + 1) / 30)
                engine.point(tuple(p + (q - p) * part for p, q in zip(a, b)), i / fps)
                frame = engine.render({"pattern": name}, i / fps)["fine"]
                if i * 3 % fps == 0:
                    film.append(np.frombuffer(frame, np.uint8).astype(int))
            films.append(np.array(film))
        apart[name] = max(int(abs(films[0] - film).max()) for film in films[1:])
        engine.point((.5, .5), 3603.)
        engine.render({"pattern": name}, 3603.)
        engine.point((.5, .52), 3603.02)
        dead += [] if any(engine.render({"pattern": name}, 3603.02)["fine"]) else [name]
    check("steady", max(apart.values()) <= 3 and not dead, f"most apart: {apart}; dark after an hour: {dead}")


def nobody():
    engine = native.Engine([KEYBOARD])
    alone = engine.render(CURSOR, 0.)[KEYBOARD.id]
    over = native.Engine([KEYBOARD]).render({"layers": [{"pattern": "sync", "colors": [0x204060]}, {**CURSOR, "blend": "normal"}]}, 0.)[KEYBOARD.id]
    engine.point((.5, .5), 1.)
    seen = engine.render(CURSOR, 1.)[KEYBOARD.id]
    engine.point(None, 1.1)
    gone = engine.render(CURSOR, 1.1)[KEYBOARD.id]
    check("nobody", not any(alone) and any(seen) and not any(gone) and set(zip(*[iter(over)] * 3)) <= {(0x20, 0x40, 0x60), (0, 0, 0)} and (0x20, 0x40, 0x60) in set(zip(*[iter(over)] * 3)), "dark, or the layer below")


def service(folder):
    """service_check.py's service with made-up lights, in this process."""
    os.environ["V4_CHECK"] = str(folder)
    import service_check
    return service_check


def reads():
    if "V4_CHECK" not in os.environ:
        return alone("reads")
    c = service(os.environ["V4_CHECK"])
    from v4.core import looks
    light, asked = c.Seen(KEYBOARD), []
    made, edit, run = c.serving(light)
    made.pointer = pointer.Pointer(lambda: lambda: asked.append(1) or (.5, .5))
    idle = [0.]
    made.idle = lambda: idle[0]
    told = {}

    def count(name, seconds=1.):
        run(.3)
        asked.clear()
        frames = len(light.frames)
        run(seconds)
        told[name] = len(asked), len(light.frames) - frames
    count("White")
    edit(lambda saved: (looks.add(saved, "Cursor", [dict(CURSOR)]), looks.show(saved, "Cursor")))
    count("Cursor")
    frame = made.live.read()
    edit(lambda saved: saved["app"].update(idle_minutes=1))
    idle[0] = 100.
    count("asleep")
    idle[0] = 0.
    edit(lambda saved: (looks.add(saved, "Later", [{"pattern": "sync", "colors": [255]}, {**CURSOR, "when": "idle", "after": 30}]), looks.show(saved, "Later"), saved["app"].update(idle_minutes=0)))
    count("waiting")
    idle[0] = 40.
    count("its time")
    idle[0] = 0.
    edit(lambda saved: (looks.show(saved, "Cursor"), saved["showing"].update(off=True)))
    count("off")
    made.release()
    quiet = all(told[name][0] == 0 for name in ("White", "asleep", "waiting", "off"))
    check("reads", quiet and told["Cursor"][0] >= 25 and told["its time"][0] >= 15 and frame["pointer"] == "" and ".5" not in str(frame.get("touches")),
          f"(reads, pictures sent) in a second: {told}")


def alone(name, **more):
    """This part in a process of its own, with folders of its own."""
    with tempfile.TemporaryDirectory(prefix="v4-pointer-") as folder:
        for part in ("rt", "config", "hid"):
            (Path(folder) / part).mkdir(mode=0o700)
        done = subprocess.run([sys.executable, __file__, name], env={**os.environ, "V4_CHECK": folder, **more}, capture_output=True, text=True, timeout=110)
        for line in done.stdout.splitlines():
            if line.startswith(("PASS", "FAIL")):
                results.append(line.startswith("PASS"))
                print(line, flush=True)
        if done.returncode and "FAIL" not in done.stdout:
            check(name, False, done.stderr[-1500:])


def delay():
    if "V4_CHECK" not in os.environ:
        with display() as (name, _), tempfile.TemporaryDirectory(prefix="v4-pointer-") as folder:
            subprocess.run(["cc", "-shared", "-fPIC", "-o", f"{folder}/fake.so", str(ROOT / "tests/support/fake_hidraw.c"), "-ldl"], check=True)
            return alone("delay", LD_PRELOAD=f"{folder}/fake.so", POINTER_DISPLAY=name)
    c = service(os.environ["V4_CHECK"])
    import ctypes
    import threading
    from v4.core import looks
    from v4.devices.backends import razer
    os.environ["DISPLAY"] = os.environ["POINTER_DISPLAY"]
    folder = c.TMP / "hid/hidraw9"
    (folder / "device").mkdir(parents=True)
    (folder / "device/uevent").write_text("HID_ID=0003:00001532:00000287\nHID_PHYS=usb-0000:00:14.0-6/input3\n")
    (folder / "identity").write_text("1532 0287 usb-0000:00:14.0-6/input3")
    (folder / "node").touch(), (folder / "sent").touch()
    c.hub._load = lambda: {"razer": razer.find}
    made, edit, run = c.serving()
    c.hub._load = lambda: {"razer": razer.find}
    made.release()
    edit(lambda saved: (looks.add(saved, "Cursor", [{**CURSOR, "scale": 60}]), looks.show(saved, "Cursor")))
    sent, over = folder / "sent", threading.Event()

    def serve():  # as Service.loop() does
        while not over.is_set():
            start = time.monotonic()
            pause = made.step()
            time.sleep(max(.001, pause - (time.monotonic() - start)))
    x = ctypes.CDLL("libX11.so.6")
    x.XOpenDisplay.restype, x.XDefaultRootWindow.restype = ctypes.c_void_p, ctypes.c_ulong
    x.XWarpPointer.argtypes, x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, *[ctypes.c_int] * 2, *[ctypes.c_uint] * 2, *[ctypes.c_int] * 2], [ctypes.c_void_p, ctypes.c_int]
    shown = ctypes.c_void_p(x.XOpenDisplay(None))
    root = x.XDefaultRootWindow(shown)

    def put(place):
        x.XWarpPointer(shown, 0, root, 0, 0, 0, 0, *place)
        x.XSync(shown, 0)

    rows, done, pictures = {}, 0, 0

    def look_on():
        """Read what was sent since the last time. The driver sends only rows that changed, and then the order to show them: `pictures` counts those
        that brought another color."""
        nonlocal done, pictures, other
        with open(sent, "rb") as file:
            file.seek(done)
            data = file.read()
        for i in range(0, len(data) - 89, 90):
            r = data[i:i + 90]
            if r[6:8] == b"\x0f\3":
                other |= rows.get(r[10]) != r[13:82]
                rows[r[10]] = r[13:82]
            elif r[6:8] == b"\x0f\2":
                pictures, other = pictures + other, False
            done += 90
    other = False
    threading.Thread(target=serve, daemon=True).start()
    put((960, 540))
    end = time.monotonic() + 40
    while time.monotonic() < end and not pictures:
        time.sleep(.05)
        look_on()
    time.sleep(1.5)  # past the engine's own fade into the look
    rng, took = random.Random(4), []
    places = [(480, 300), (1400, 800)]
    for n in range(150):
        time.sleep(rng.uniform(.06, .16))
        look_on()
        before, begin = pictures, time.monotonic()
        put(places[n % 2])
        while pictures == before and time.monotonic() < begin + 1:
            time.sleep(.0003)
            look_on()
        took.append(1000 * (time.monotonic() - begin))
    over.set()
    time.sleep(.1)
    fps = made.hub.fps
    made.release()
    took.sort()
    check("delay", took[75] < 33 and took[-1] < 100, f"ms from the move to the last byte of the picture: median {took[75]:.1f}, 9 of 10 under {took[134]:.1f}, worst {took[-1]:.1f}; "
          f"the service draws {fps:.0f} pictures a second")


def flash():
    import engine_check
    wild = {"corners": lambda t: (float(int(20 * t) % 2),) * 2, "shaken": lambda t: (.5 + .3 * math.sin(2 * math.pi * 5 * t), .5), "side": lambda t: (float(int(20 * t) % 2), .5),
            "circles": lambda t: (.5 + .4 * math.cos(2 * math.pi * 6 * t), .5 + .4 * math.sin(2 * math.pi * 6 * t))}
    worst, calmed = [], 0
    for name in FOLLOWERS:
        for hand, way in wild.items():
            for wide in ((70, 300, 600) if name == "cursor" else (None,)):
                look = {"pattern": name, "spread": 1, **({"scale": wide, "colors": [0xFFFFFF]} if wide else {})}
                engine, film = native.Engine([KEYBOARD]), []
                for i in range(300):
                    engine.point(way(i / 60), i / 60)
                    film.append(np.frombuffer(engine.render(look, i / 60)[KEYBOARD.id], np.uint8).reshape(-1, 3)[engine_check.LISTED])
                    calmed += engine.calming
                worst.append((max(engine_check.flashes(np.array(film), 60)), name, hand, wide))
    check("flash", max(worst)[0] <= 3 and calmed, f"most in a second: {max(worst)}; {calmed} pictures were calmed")


def cost():
    clock = time.thread_time
    strip = Device("strip", "Strip", "strip", 1200, 8, 1, 87, tuple(Led(0, i, ((13.8 * i, 4.),)) for i in range(87)))
    devices, places = [KEYBOARD, TITAN, PAD, strip], {KEYBOARD.id: Place(-140, 230), TITAN.id: Place(0, -150), PAD.id: Place(0, 270), "strip": Place(0, -380)}

    def once(look):
        engine, took = native.Engine(devices, places), []
        for i in range(360):
            now = i / 60
            if i % 15 == 0:
                engine.press(KEYBOARD.id, 3, 1 + i % 11, now)
            engine.point((.5 + .5 * math.sin(1.1 * now), .5 + .5 * math.sin(1.7 * now)), now)
            begin = clock()
            engine.render(look, now)
            took.append(clock() - begin)
        return 1000 * float(np.median(took[180:]))
    water = float(np.median([once({"pattern": "water"}) for _ in range(5)]))
    found = {name: float(np.median([once({"pattern": name, **({"trail": 3} if name == "cursor" else {})}) for _ in range(5)])) for name in FOLLOWERS}
    check("time", all(value <= water for value in found.values()), f"ms a picture: water {water:.3f}, " + ", ".join(f"{name} {value:.3f}" for name, value in found.items()))


FOLLOWERS = [name for name, pattern in native.patterns().items() if pattern.reacts == "pointer"]
PARTS = {"screen": screen, "refused": refused, "windows": windows, "place": place, "turned": turned, "size": size, "smooth": smooth, "trail": trail, "rest": rest,
         "swing": swing, "embers": embers, "river": river, "frost": frost, "paint": paint, "steady": steady,
         "nobody": nobody, "reads": reads, "delay": delay, "flash": flash, "time": cost}
NEEDS = {"screen": ("Xvfb", "xdotool", "xrandr"), "delay": ("Xvfb", "cc"), "reads": ()}

if __name__ == "__main__":
    for name in sys.argv[1:] or PARTS:
        missing = [tool for tool in NEEDS.get(name, ()) if not shutil.which(tool)] + ["Linux"] * (sys.platform == "win32" and name in (*NEEDS, "refused"))
        if missing:
            print(f"SKIP  {name}: needs {', '.join(missing)}", flush=True)
        else:
            PARTS[name]()
    print("pointer check:", "PASS" if all(results) else "FAIL")
    sys.exit(not all(results))
