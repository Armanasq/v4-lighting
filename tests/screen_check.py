#!/usr/bin/env python3
"""Checks the effect that goes on where the screen ends, from the pixels to what a light is given. The screen is one of a private Xvfb with made-up
pictures; the real screen of whoever runs this is never read. About a minute and a half.

    python3 tests/screen_check.py [part ...]

Needs xvfb, xrandr and libX11 for the parts "read", "gone", "delay" and "cost"; they say SKIP without. Pass criteria, written before the first run. Known answers
are worked out by hand; WALLS lists those of the wall with their sums:
read      1920 x 1080, 8 x 8 pixels in each of the small picture: red left of the middle and blue right of it, with a green square of 160 pixels in the upper left
          corner, comes as exactly those bytes, but for the column on each side of a border. Two monitors side by side come in that order, the
          right one blue. While nothing changes for 1 s, and while the mouse pointer moves about, not one new picture. A change is there within 100 ms
gone      Wayland: one sentence for the user, and nothing is connected to. No X server: the same. The X server is killed: no crash, a sentence, nothing seen, and within
          5 s of a new one it reads again. The screen is locked: nothing is seen; unlocked: again
windows   with a made-up GDI: the same picture again is no new one, nothing is seen while another desktop is in front, and an idle screen is asked 5 times a second at most
cells     black and white columns, one pixel each: .5 in light and not .21, the light of the mean value 128. Sizes that don't fit are refused
strip     112 LEDs around a 27 inch picture, 20 mm inside its edge, from the lower right corner up, left, down and right, as the user's: red left of the middle and blue right
          of it are seen from the front as red left and blue right, pure in all LEDs more than 50 mm from the middle; the change is within one LED (17 mm) of the middle,
          above and below. A white window of 60 x 40 mm in the upper right corner lights no LED that is more than 90 mm from it, and the LED nearest to it to at least .5.
          Four colors on the four sides are on their sides. A monitor turned by 90 degrees on the desk, lights with it: the same bytes
wall      WALLS: 50 and 400 mm to a wall, and a warm beige one, within .0055 of the numbers by hand: half a step of a byte is up to .0045 in light, and the cells of the picture are 7.5 mm wide. No wall takes more light (the sum of the colors) than a white one, a wall
          of pure red gives numbers and nothing above 1. In the service, a changed wall shows within .2 s while the screen stands still
others    a light 300 mm to the right of the picture shows what is on the right, at the same height, and one 300 mm in front of the lower edge the lower middle, within .01 of the numbers by hand. The farther away,
          the wider: a stripe of 60 mm lights it less at 600 mm than at 150. No LEDs behind a monitor: a monitor in the room is used, else the back of the desk
bars      a film with bars of 12 % above and below: after 1.1 s the lights above and below show the film and not the bars. One odd picture of .1 s in between changes nothing,
          nor does a black one or a dark one with a lamp in it for .5 s; without bars again: back after 1.1 s
calm      a cut has 90 % of its way behind it 2 pictures later at 60 a second and is there within .25 s, at the usual setting and at the calmest; no light ever goes past its aim.
          Film grain (sigma 6 of 255 in each pixel of the small picture) on gray 128 and on (25, 25, 35) for 10 s: a light of 8 bits, as LEDs have, changes by one step at most
          and less than twice a second on the mean. A picture that gets darker over 20 s from (128, 128, 128): no step of more than 3 of 255 between two pictures
dark      (25, 25, 35) and grays from 40 down to 0, over 8 s and at once: LEDs of 8 bits show red and green alike and never blue alone, and go out all three together, once.
          At the edge where they go out, a picture that wavers by 1 of 255 doesn't make them flicker. With the glow at 100 %, black gives a white light of .06, and white stays white
flash     a screen that flashes black and white 10 times a second, and one with red: at most 3 flashes in any second, counted by engine_check.py's own detector
says      the window, off screen, while the service says that Wayland hides the screen: the reason is on the Profiles page as a warning, in the line about the lights at the top, and in
          the effect's settings, each a text that a screen reader gets, at 1440 x 900 and 820 x 520. Once there is a screen again it is gone from the last two. Of other effects it says nothing
reads     in the service: another profile, an idle layer that waits, all lights off, and lights gone dark for idleness bring 0 reads; the screen effect some. Nothing of the picture goes to the window
lag       36000 pictures, 10 minutes at 60 a second, for a light that takes 5 times as long as the time between two: the picture it is given is never older than two of its own turns,
          at the end as at the beginning
delay     the real service on Xvfb: from just before a change of the screen to the call that gives a light another frame, 60 times at random moments: median under 50 ms, all under 120
cost      the same with 1, 5 and 10 lights of 112 LEDs and a picture that changes 30 times a second: processor time of the service; the 10 lights cost less than 40 % of one core more than with one color
"""
import contextlib
import ctypes
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tests/native")]
from v4.core import ambient, pictures  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402
from v4.engine import native  # noqa: E402
from v4.system import screen  # noqa: E402

results = []
WIDE, HIGH = 597., 336.
MONITOR = screen.Monitor(0, 0, 1920, 1080, WIDE, HIGH)
COLUMNS, ROWS = MONITOR.grid  # 240 x 135
STAND = ambient.Stand(0, -300, 110, 0, WIDE, HIGH, "strip")
RED, BLUE, GREEN, WHITE, BLACK = (255, 0, 0), (0, 0, 255), (0, 255, 0), (255, 255, 255), (0, 0, 0)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}", flush=True)


# Made-up pictures and lights

def flat(color=BLACK):
    return np.full((ROWS, COLUMNS, 3), color, np.uint8)


def halves():
    picture = flat(RED)
    picture[:, COLUMNS // 2:] = BLUE
    return picture


def seen(picture, number=1):
    pixels = np.zeros((ROWS, COLUMNS, 4), np.uint8)
    pixels[..., :3] = picture[..., ::-1]
    return screen.Seen((MONITOR,), (pixels.tobytes(),), 0., number)


def around(count=112, inset=20.):
    """(across, up) of each LED as seen from the front, in the order of the strip."""
    x, low, high = WIDE / 2 - inset, inset, HIGH - inset
    way = [(x, low), (x, high), (-x, high), (-x, low), (x, low)]
    along = np.cumsum([0, *(math.dist(a, b) for a, b in zip(way, way[1:]))])
    at = (np.arange(count) + .5) / count * along[-1]
    return np.stack([np.interp(at, along, [p[i] for p in way]) for i in (0, 1)], axis=1)


def line(count, id="strip"):
    return Device(id, "Strip", "strip", 10. * count, 10, 1, count, tuple(Led(0, i, ((10. * i + 5, 5.),)) for i in range(count)))


class Wall:
    """The effect on lights at places (x, y, z), without a service: show(picture, now) gives their bytes."""
    def __init__(self, points, stand=STAND, **said):
        self.device, self.stand, self.look, self.count = line(len(points)), stand, {"pattern": "screen", **said}, 0
        self.engine = native.Engine([self.device], room={"strip": [((x, y, z, x, -600. - z),) for x, y, z in points]})

    def show(self, picture, now, new=True):
        if picture is not None and new:
            self.count += 1
            self.last = seen(picture, self.count)
        self.engine.see(self.last if picture is not None else None, lambda monitors, shows: [(self.stand, 0)])
        return np.frombuffer(self.engine.render(self.look, now)["strip"], np.uint8).reshape(-1, 3).astype(int)


def behind(stand=STAND, at=None, **said):
    """LEDs behind the picture, 40 mm from it."""
    c, s = math.cos(math.radians(stand.angle)), math.sin(math.radians(stand.angle))
    return Wall([(stand.x + a * c + 40 * s, stand.y + a * s - 40 * c, stand.z + up) for a, up in (around() if at is None else at)], stand, **said)


def leds(frame):
    """What an LED of 8 bits makes of a frame."""
    return np.round(255 * pictures.linear(frame / 255.)).astype(int)


# The parts

@contextlib.contextmanager
def display(number=None, width=1920, height=1080):
    from pointer_check import display as private
    with private(width, height, number) as (name, server):
        yield name, server


class Painter:
    """Draws on the root window of the X server in DISPLAY."""
    def __init__(self):
        x = self.x = ctypes.CDLL("libX11.so.6")
        big, whole = ctypes.c_ulong, ctypes.c_int
        x.XOpenDisplay.restype, x.XDefaultRootWindow.restype, x.XCreateGC.restype = ctypes.c_void_p, big, ctypes.c_void_p
        x.XOpenDisplay.argtypes, x.XDefaultRootWindow.argtypes, x.XCreateGC.argtypes = [ctypes.c_char_p], [ctypes.c_void_p], [ctypes.c_void_p, big, big, ctypes.c_void_p]
        x.XSetForeground.argtypes, x.XFillRectangle.argtypes = [ctypes.c_void_p, ctypes.c_void_p, big], [ctypes.c_void_p, big, ctypes.c_void_p, *[whole] * 2, *[ctypes.c_uint] * 2]
        x.XSync.argtypes, x.XCloseDisplay.argtypes = [ctypes.c_void_p, whole], [ctypes.c_void_p]
        x.XWarpPointer.argtypes = [ctypes.c_void_p, big, big, *[whole] * 2, *[ctypes.c_uint] * 2, *[whole] * 2]
        self.shown = x.XOpenDisplay(None)
        self.root = x.XDefaultRootWindow(self.shown)
        self.gc = x.XCreateGC(self.shown, self.root, 0, None)

    def fill(self, color, *area):
        self.x.XSetForeground(self.shown, self.gc, color)
        self.x.XFillRectangle(self.shown, self.root, self.gc, *(area or (0, 0, 1920, 1080)))
        self.x.XSync(self.shown, 0)

    def point(self, x, y):
        self.x.XWarpPointer(self.shown, 0, self.root, 0, 0, 0, 0, x, y)
        self.x.XSync(self.shown, 0)

    def close(self):
        self.x.XCloseDisplay(self.shown)


def until(true, seconds=5.):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not true():
        time.sleep(.002)
    return bool(true())


@contextlib.contextmanager
def reading():
    one = screen.Screen()
    one.want(True)
    try:
        yield one
    finally:
        one.close()


def colors(shown, monitor=0):
    columns, rows = shown.monitors[monitor].grid
    return np.frombuffer(shown.pictures[monitor], np.uint8).reshape(rows, columns, 4)[..., 2::-1]


def read():
    with display() as (_, server):
        painter = Painter()
        painter.fill(0xFF0000, 0, 0, 960, 1080), painter.fill(0x0000FF, 960, 0, 960, 1080), painter.fill(0x00FF00, 0, 0, 160, 160)
        with reading() as one:
            until(lambda: one.seen)
            want = halves()
            want[:20, :20] = GREEN
            off = (colors(one.seen) != want).any(axis=2)
            off[:, [19, 20, 119, 120]] = off[[19, 20], :20] = False
            exact = one.seen.monitors[0].grid == (240, 135) and not off.any()
            before = one.seen.number
            time.sleep(1)
            for i in range(60):
                painter.point(100 + 20 * i, 500 + 5 * i)
                time.sleep(.01)
            still, took = one.seen.number - before, []
            for i in range(20):
                number, start = one.seen.number, time.monotonic()
                painter.fill((0xFFFFFF, 0x202020)[i % 2], 400, 400, 300, 300)
                until(lambda number=number: one.seen.number > number, 1)
                took.append(1000 * (time.monotonic() - start))
                time.sleep(.05)
            painter.fill(0xFF0000, 0, 0, 960, 1080), painter.fill(0x0000FF, 960, 0, 960, 1080)
            for name, area in (("B", "960/290x1080/320+960+0"), ("A", "960/290x1080/320+0+0")):
                subprocess.run(["xrandr", "--setmonitor", name, area, "screen" if name == "B" else "none"], check=True)
            both = until(lambda: one.seen and len(one.seen.monitors) == 2) and one.seen
            two = both and [m.x for m in both.monitors] == [0, 960] and (colors(both, 0) == RED).all(axis=2)[:, :-1].all() and (colors(both, 1) == BLUE).all(axis=2)[:, 1:].all()
        painter.close()
    check("read", exact and not still and max(took) < 100 and two,
          f"exact: {exact}; new pictures of a still screen with a moving pointer: {still}; a change after {np.median(took):.1f} ms, at most {max(took):.1f}; two monitors: {bool(two)}")


def gone():
    told, opened = [], []
    with mock.patch.dict(os.environ, XDG_SESSION_TYPE="wayland", DISPLAY=":0"), mock.patch.object(screen.ctypes, "CDLL", opened.append), reading() as one:
        told.append(until(lambda: "Wayland" in one.trouble) and one.seen is None and not opened)
    with mock.patch.dict(os.environ, XDG_SESSION_TYPE="x11", DISPLAY=":987"), reading() as one:
        told.append(until(lambda: "X11" in one.trouble) and one.seen is None)
    with tempfile.TemporaryDirectory(prefix="v4-screen-") as folder, display() as (name, server):
        said, happens = Path(folder, "said"), Path(folder, "happens")  # instead of logind: what it says, and what it tells
        said.write_text("no\n"), happens.touch()
        for program, text in (("loginctl", f"cat {said}"), ("gdbus", f"exec tail -n +1 -f {happens}")):
            Path(folder, program).write_text(f"#!/bin/sh\n{text}\n")
            Path(folder, program).chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f"{folder}:{os.environ['PATH']}"), reading() as one:
            told.append(until(lambda: one.seen))
            for locked in ("yes", "no"):
                said.write_text(f"{locked}\n")
                with happens.open("a") as file:
                    file.write("PropertiesChanged ({'LockedHint': <...>})\n")
                told.append(until(lambda locked=locked: (one.seen is None) == (locked == "yes"), 2))
            server.terminate()
            server.wait()
            told.append(until(lambda: "X11" in one.trouble) and one.seen is None)
            with display(name):
                told.append(until(lambda: one.seen and not one.trouble, 5))
    check("gone", all(told), f"Wayland, no server, there, locked, unlocked, killed, back: {told}")


def windows():
    asked, picture = [], [(b"one",)]

    class Gdi:
        def monitors(self):
            return (MONITOR,)

        def pictures(self, monitors):
            asked.append(time.monotonic())
            return picture[0]

        def close(self):
            asked.append("closed")
    with mock.patch.object(screen, "Lock", lambda: contextlib.nullcontext(mock.Mock(on=False))):
        one = screen.Screen(lambda: screen._copying(Gdi()))
        one.want(True)
        told = [until(lambda: one.seen and one.seen.pictures == (b"one",))]
        time.sleep(2.5)
        told.append(one.seen.number == 1)
        asked.clear()
        time.sleep(1)
        often = len(asked)
        picture[0] = None
        told.append(until(lambda: one.seen is None, 1))
        picture[0] = (b"two",)
        told.append(until(lambda: one.seen and one.seen.number == 2, 1))
        one.close()
        told.append(until(lambda: asked[-1] == "closed", 1))
    check("windows", all(told) and often <= 6, f"seen, no new one, gone, back, closed: {told}; a still screen is asked {often} times a second")


def cells():
    stripes = flat()
    stripes[:, ::2] = WHITE
    light = native.cells(MONITOR, seen(stripes).pictures[0])
    refused = 0
    for monitor, picture in ((MONITOR, b"\0" * 12), (screen.Monitor(0, 0, 100, 100, 0, 0), seen(stripes).pictures[0])):
        try:
            native.cells(monitor, picture)
        except native.EngineError:
            refused += 1
    mean = float(light.mean())
    check("cells", light.shape == (45, 80, 3) and abs(mean - .5) < 1e-3 and refused == 2, f"{light.shape}, mean light {mean:.4f}; refused {refused} of 2")


def strip():
    at = around()
    got = behind().show(halves(), 0.)
    left, right = got[at[:, 0] < -50], got[at[:, 0] > 50]
    pure = (left == RED).all() and (right == BLUE).all()
    change = []
    for row in (at[:, 1] > HIGH - 21, at[:, 1] < 21):  # above and below
        order = np.argsort(at[row, 0])
        x, share = at[row, 0][order], pictures.linear(got[row] / 255.)[order]
        change.append(float(np.interp(0, share[:, 2] - share[:, 0], x)))
    corner = flat()
    corner[:16, -24:] = WHITE  # 60 x 40 mm
    lit = pictures.linear(behind().show(corner, 0.)[:, 0] / 255.)
    away = np.hypot(np.maximum(WIDE / 2 - 60 - at[:, 0], 0), np.maximum(HIGH - 40 - at[:, 1], 0))
    sides = flat()
    y, x = np.mgrid[0:ROWS, 0:COLUMNS]
    a, b = (x + .5) / COLUMNS, (y + .5) / ROWS
    for color, where in (((255, 255, 0), b < .1), ((255, 0, 255), b > .9), (RED, a < .1), (BLUE, a > .9)):
        sides[where & ((np.abs(a - .5) < .35) | (np.abs(b - .5) < .35))] = color
    four, middles = behind().show(sides, 0.), {(255, 255, 0): (0, 316), (255, 0, 255): (0, 20), RED: (-278, 168), BLUE: (278, 168)}
    there = [tuple(four[np.argmin(np.hypot(*(at - place).T))]) == color for color, place in middles.items()]
    turned = behind(ambient.Stand(250, 40, 90, 90, WIDE, HIGH, "strip")).show(sides, 0.)
    check("strip", pure and max(map(abs, change)) <= 17 and not lit[away > 90].any() and lit[away.argmin()] >= .5 and all(there) and (turned == four).all(),
          f"left red and right blue: {pure}; the change is {change[0]:.1f} and {change[1]:.1f} mm from the middle; corner window: nearest {lit[away.argmin()]:.2f}, "
          f"lit up to {away[lit > 0].max():.0f} mm; four sides {there}; turned the same: {(turned == four).all()}")


# (distance, color, what is on the screen, where across the LED at the top is, its light by hand). The LED sees the edge through a bell with sigma .1 x distance, at least 8 mm.
# Red left and blue right: 20 mm right of the middle at 400 mm blue is Phi(20 / 40) = .6915. 5 mm right of it at 50 mm the cells of
# 7.46 mm count, as they are as wide as the bell: exp(-(d / 8)^2 / 2) for the middles at 1.27, 6.19, 13.65, 21.12, 28.58 on the right is 1.9948, for those at 8.73, 16.19, 23.65, 31.12 on the
# left .6936: blue is .7420 (Phi(5 / 8) = .7340 without cells).
# White on a wall of #FFF3DA, whose light is (1, .8963, .7011): 1 / each is (1, 1.1157, 1.4263), sum 3.5420. Times 3 / 3.5420, for no more current than before: (.8470, .9450, 1.2081);
# more than 1 is not possible, so all over 1.2081: (.7011, .7822, 1). The wall makes (.7011, .7011, .7011) of it, white. Gray of .2140 (128 has .2159) needs nothing over 1: .8470 x .2159 = .1829, .2040, .2608
WALLS = ((400, 0xFFFFFF, "halves", 20, (.3085, 0, .6915)), (50, 0xFFFFFF, "halves", 5, (.2580, 0, .7420)), (150, 0xFFF3DA, "white", 0, (.7011, .7822, 1)), (150, 0xFFF3DA, "gray", 0, (.1829, .2040, .2608)))


def wall():
    from dataclasses import replace
    shown, off, told = {"halves": halves(), "white": flat(WHITE), "gray": flat((128,) * 3)}, [], []
    for far, color, what, x, want in WALLS:
        got = pictures.linear(behind(replace(STAND, wall=far, color=color), [(x, HIGH - 20)]).show(shown[what], 0.)[0] / 255.)
        off.append(float(np.abs(got - want).max()))
        told.append(f"{far} mm, #{color:06X}, {what}: " + " ".join(f"{v:.4f}" for v in got))
    rng, most = np.random.default_rng(1), 0.
    for color in (0xFFF3DA, 0xFF0000, 0x000000, 0x203040):
        light = rng.random((500, 3))
        given = ambient.tinted(light, 1, np.tile(pictures.linear(np.array([color >> 16, color >> 8 & 255, color & 255]) / 255), (500, 1)))
        most = max(most, float((given.sum(axis=1) / light.sum(axis=1)).max()), float(given.max()))
        told += [] if np.isfinite(given).all() else [f"#{color:06X} gives no numbers"]
    check("wall", max(off) <= .0055 and most <= 1.0001 and len(told) == len(WALLS), f"{'; '.join(told)}; at most {max(off):.4f} off; most light against a white wall, and of one color: {most:.4f}")


def others():
    beside, front = [(WIDE / 2 + 300, -300, 110 + HIGH / 2)], [(0, 0, 110)]
    sides = flat()
    sides[:, -60:] = RED  # 149 mm
    sides[-60:, 80:160] = GREEN
    right, below = (pictures.linear(Wall(at).show(sides, 0.)[0] / 255.) for at in (beside, front))
    stripe = flat()
    stripe[56:80] = WHITE  # 60 mm high, in the middle
    near, far = (pictures.linear(Wall([(WIDE / 2 + away, -300, 110 + HIGH / 2)]).show(stripe, 0.)[0, 0] / 255.) for away in (150, 600))
    from v4.core import convert, looks, settings
    data = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    alone, = ambient.placed(data, (MONITOR,), 0)
    with mock.patch.object(ambient.room, "now", lambda data: {"things": [{"kind": "monitor", "id": 7, "size": [610, 60, 380], "details": {"screen": 336}}]}), \
            mock.patch.object(ambient.room, "world", lambda now: {7: (500., -900., 760., 0.)}), mock.patch.object(ambient.room, "desk_at", lambda data: (100., -700., 750., 0.)):
        own, = ambient.placed(data, (MONITOR,), 0)
    data["desk"]["arrangements"][data["desk"]["current"]]["devices"].append(
        {"id": "led", "x": 10, "y": -200, "angle": 5, "screen": {"size": [597, 336], "z": 120, "wall": 90, "wall_color": 0xFFF3DA}})
    fixed, = ambient.placed(data, (MONITOR,), 0)
    from v4.core import desk
    stands = (alone[0] == ambient.Stand(0, 100 - desk.size(data["desk"])[1] / 2, 110, 0, 597, 336) and own[0] == ambient.Stand(400, -200, 10 + 380 - 336, 0, 610, 336)
              and fixed[0] == ambient.Stand(10, -200, 120, 5, 597, 336, "led", 90, 0xFFF3DA))
    # By hand, with a bell of .25 x the distance, cut at the edge of the picture: from 300 mm sigma is 75. Beside: of 149 mm at the edge, 1.99 sigma, .953 red comes. In front: green is
    # 99.5 mm to each side, 1.33 sigma, and 149 mm high: .816 x .953 = .778. The stripe of 60 mm: .8 sigma from 150 mm, .576; .2 sigma of the 1.12 to the edge from 600, .159 / .737 = .215
    want = (right[0], .953), (below[1], .778), (near, .576), (far, .215)
    check("others", all(abs(got - by_hand) < .01 for got, by_hand in want) and stands,
          "light and by hand: " + ", ".join(f"{got:.3f} {by_hand}" for got, by_hand in want) + f"; places of the monitor: {stands}")


def bars():
    film, odd, lamp = flat(RED), flat(RED), flat((0, 0, 0))
    film[:16], film[-16:] = BLACK, BLACK
    odd[:16] = BLACK
    lamp[60:70, 100:110] = WHITE
    one, now, at = behind(), 0., around()
    ends = (at[:, 1] > HIGH - 21) | (at[:, 1] < 21)

    def run(picture, seconds):
        nonlocal now
        frames = []
        for _ in range(round(seconds * 60)):
            now += 1 / 60
            frames.append(one.show(picture, now)[ends][:, 0])
        return np.array(frames)
    before, after = run(film, .5), run(film, 1.)
    told = [before[20:].max() < 30, after[-1].min() > 250]
    told.append(run(odd, .1).min() > 250 and run(film, .5).min() > 250)
    run(flat(), .5)
    told.append(run(film, .3)[-1].min() > 250)
    run(lamp, .5)
    told.append(run(film, .3)[-1].min() > 250)
    full = run(flat(RED), 1.5)
    told.append(full.min() > 250 and one.engine._watching[0].bars[0].now == (0, 0, 0, 0))
    check("bars", all(told), f"dark at first, then the film, an odd picture, after a black one, after a dark one with a lamp, without bars: {told}")


def calm():
    told, detail = [], []
    for smooth in (.3, 1.):
        one = behind(smooth=smooth)
        one.show(flat((40, 40, 40)), 0.)
        film = np.array([one.show(flat((220, 40, 200)), i / 60) for i in range(1, 60)])
        way = (film[..., 0] - 40) / 180
        told += [way[1].min() >= .9, (film[14:] == film[-1]).all(), film.max() <= 220 and (np.diff(film[..., 0], axis=0) >= 0).all() and film[-1, 0, 0] == 220]
        detail.append(f"calm {smooth}: {way[0].min():.2f} of the way after 1 picture, {way[1].min():.2f} after 2")
        rng = np.random.default_rng(2)
        for color in ((128,) * 3, (25, 25, 35)):
            one = behind(smooth=smooth)
            film = leds(np.array([one.show(np.clip(np.round(flat(color) + rng.normal(0, 6, (ROWS, COLUMNS, 3))), 0, 255), i / 60) for i in range(600)]))[60:]
            steps = np.abs(np.diff(film, axis=0)).max(axis=2)
            often = float((steps > 0).sum(axis=0).mean() / 9)
            told += [steps.max() <= 1, often < 2]
            detail.append(f"grain on {color}: steps of at most {steps.max()}, {often:.2f} a second")
    one, film = behind(), []
    for i in range(1200):
        film.append(one.show(flat((round(128 * (1 - i / 1200)),) * 3), i / 60)[0])
    drop = int(np.abs(np.diff(film, axis=0)).max())
    ends = next(i for i, frame in enumerate(film) if not frame.any())
    drop = int(np.abs(np.diff(film[:ends], axis=0)).max())
    told.append(drop <= 3)
    check("calm", all(told), f"{'; '.join(detail)}; a slow fade: steps of at most {drop} of 255 until it goes out from {film[ends - 1][0]}")


def dark():
    told, detail = [], []
    for start in ((25, 25, 35), (40, 40, 40)):
        for slow in (True, False):
            one, film = behind(), []
            for i in range(600):
                part = max(0, 1 - i / 480) if slow else float(i < 60)
                film.append(one.show(flat(tuple(round(v * part) for v in start)), i / 60)[0])
            film = leds(np.array(film))
            lit = film.any(axis=1)
            told.append((film[:, 0] == film[:, 1]).all() and film[lit].min() >= 1 and np.abs(np.diff(lit.astype(int))).sum() == 1 and not lit[-1])
            detail.append(f"{start} {'slowly' if slow else 'at once'}: last {tuple(film[lit][-1])}")
    edge = next(v for v in range(40) if behind().show(flat((v,) * 3), 0.).any())
    turns = []
    for low in range(max(0, edge - 8), edge + 2):
        one = behind()
        lit = [one.show(flat((low + i % 2,) * 3), i / 60).any() for i in range(240)]
        turns.append(int(np.abs(np.diff(np.array(lit, int))).sum()))
    glow = pictures.linear(behind(glow=1.).show(flat(), 0.)[0] / 255.)
    white = behind(glow=1.).show(flat(WHITE), 0.)[0]
    told += [max(turns) <= 1, np.abs(glow - .06).max() < .003, (white == 255).all(), not behind().show(flat(), 0.).any()]
    check("dark", all(told), f"{'; '.join(detail)}; goes on at {edge} of 255, wavering there turns it at most {max(turns)} times; glow {glow.round(3)}")


def flash():
    import engine_check
    found = []
    for color in (WHITE, RED):
        one = behind(smooth=0.)
        film = np.array([one.show(flat(color if i // 3 % 2 else BLACK), i / 60) for i in range(300)])
        found.append(int(np.max(engine_check.flashes(film, 60))))
    check("flash", max(found) <= 3 and film.any(), f"most in a second, white and red: {found}")


def service(name, **more):
    """service_check.py with made-up lights in a process of its own, or None if that is still to be started."""
    if "V4_CHECK" in os.environ:
        import service_check
        return service_check
    with tempfile.TemporaryDirectory(prefix="v4-screen-") as folder:
        for part in ("rt", "config", "hid"):
            (Path(folder) / part).mkdir(mode=0o700)
        done = subprocess.run([sys.executable, __file__, name], env={**os.environ, "V4_CHECK": folder, **more}, capture_output=True, text=True, timeout=150)
    for text in done.stdout.splitlines():
        if text.startswith(("PASS", "FAIL")):
            results.append(text.startswith("PASS"))
            print(text, flush=True)
    if done.returncode and "FAIL" not in done.stdout:
        check(name, False, done.stderr[-1500:])
    return None


def screened(saved, name="Beyond", **said):
    from v4.core import looks
    looks.add(saved, name, [{"pattern": "screen", **said}])
    looks.show(saved, name)


def says():
    if "V4_CHECK" not in os.environ:
        return service("says", V4_INSTANCE=f"screen-{os.getpid()}", QT_QPA_PLATFORM="offscreen")
    folder = Path(os.environ["V4_CHECK"])
    os.environ.update(HOME=str(folder), V4_DATA=str(folder / "data"), V4_SHARED=str(folder / "shared"), LOCALAPPDATA=str(folder / "local"), XDG_CONFIG_HOME=str(folder / "config"))
    from dataclasses import asdict
    from v4.core import ipc
    ipc.start_service = lambda: None
    from PySide6 import QtGui
    from v4.core import scene
    from v4.devices import catalog
    from v4.window import app
    catalog.connected = lambda: []
    QtGui.QAccessible.setActive(True)
    qt = app.application()
    view, bridge = app.window()
    live, rooms, shown = ipc.Live(), ipc.Live("scene"), [scene.BLACKWIDOW_V4]

    def spin(trouble, seconds=1.):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                          "devices": {}, "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind} for d in shown}, "colors": {}, "screen": trouble})
            rooms.publish({"devices": [asdict(d) for d in shown]})
            bridge.tick()
            qt.processEvents()
            time.sleep(.02)

    def told():
        """How many texts there are to read that have the reason."""
        found, waiting = 0, [QtGui.QAccessible.queryAccessibleInterface(view)]
        while waiting:
            face = waiting.pop()
            for child in map(face.child, range(face.childCount())):
                if child and child.isValid() and not child.state().invisible:
                    found += screen.WAYLAND in child.text(QtGui.QAccessible.Name)
                    waiting.append(child)
        return found
    view.show()
    counts, notes = {}, []
    for size in ((1440, 900), (820, 520)):
        view.resize(*size)
        bridge.show("Ice Blue")
        view.rootObject().setProperty("place", "profiles")
        spin("")
        counts[size] = [told()]
        with bridge.store.edit("The screen") as data:
            screened(data, f"Beyond {size[0]}")
        bridge._apply()
        spin(screen.WAYLAND)
        counts[size].append(told())
        if os.environ.get("V4_SHOTS"):
            view.grabWindow().save(f"{os.environ['V4_SHOTS']}/screen-says-{size[0]}.png")
        bridge.layer = bridge._look()["layers"][0]["id"]
        notes.append(bridge.chosen["note"] == screen.WAYLAND and bridge.chosen["trouble"])
        view.rootObject().setProperty("place", "studio")
        spin(screen.WAYLAND)
        counts[size].append(told())
        spin("")
        notes.append(bridge.chosen["note"] != screen.WAYLAND and not bridge.chosen["trouble"] and screen.WAYLAND not in bridge.status["text"])
    check("says", all(none == 0 and page >= 2 and studio >= 2 for none, page, studio in counts.values()) and all(notes),
          f"texts with the reason before, on the Profiles page and in the Studio: {counts}; in the settings, and gone again: {notes}")
    view.setSource("")
    return None


def reads():
    if not (c := service("reads")):
        return
    from v4.core import looks
    light, asked = c.Seen(line(112)), []

    def reader():
        while True:
            asked.append(1)
            time.sleep(.01)
            yield (MONITOR,), seen(flat((123, 45, 67))).pictures, time.monotonic()
    made, edit, run = c.serving(light)
    made.screen, idle, told = screen.Screen(reader), [0.], {}
    made.idle = lambda: idle[0]

    def count(name):
        run(.4)
        asked.clear()
        run(.6)
        told[name] = len(asked)
    count("White")
    edit(screened)
    count("Beyond")
    shown, frame = made.live.read(), light.frames[-1][1]
    edit(lambda saved: saved["app"].update(idle_minutes=1))
    idle[0] = 100.
    count("asleep")
    idle[0] = 0.
    edit(lambda saved: (looks.add(saved, "Later", [{"pattern": "sync", "colors": [255]}, {"pattern": "screen", "when": "idle", "after": 30}]), looks.show(saved, "Later"), saved["app"].update(idle_minutes=0)))
    count("waiting")
    edit(lambda saved: (looks.show(saved, "Beyond"), saved["showing"].update(off=True)))
    count("off")
    # A wall that changes while the screen stands still
    edit(lambda saved: saved["showing"].update(off=False))
    run(.5)
    stand, before = [STAND], light.frames[-1][1]
    from dataclasses import replace
    with mock.patch.object(ambient, "placed", lambda data, monitors, shows=0: [(stand[0], 0)]), mock.patch.object(ambient, "BEHIND", (-9e9, 9e9)), mock.patch.object(ambient, "AROUND", 9e9):
        edit(lambda saved: saved["app"].update(idle_minutes=2))
        run(.5)
        before = light.frames[-1][1]
        stand[0] = replace(STAND, color=0xFFF3DA)
        begin = time.monotonic()
        edit(lambda saved: saved["app"].update(idle_minutes=3) or saved["desk"]["arrangements"][saved["desk"]["current"]].update(width=1501))
        until(lambda: run(.01) or light.frames[-1][1] != before, 1)
        changed = time.monotonic() - begin
    made.release()
    check("reads", all(told[name] == 0 for name in ("White", "asleep", "waiting", "off")) and told["Beyond"] > 20 and shown["screen"] == "" and "pictures" not in str(shown) and any(frame),
          f"reads in .6 s: {told}")
    check("wall", changed < .2 and light.frames[-1][1] != before, f"another color of the wall shows after {1000 * changed:.0f} ms while the screen stands still")


def lag():
    from v4.devices import hub
    from v4.devices.base import Light
    age, step = [], 1 / 3000  # instead of 1 / 60

    class Slow(Light):
        device, fps = line(2), 100000

        def draw(self, frame):
            age.append(count - int.from_bytes(frame[:3], "big"))
            time.sleep(5 * step)

        def release(self):
            pass
    count, before = 0, hub._load
    hub._load = lambda: {"made up": lambda known, options: [] if "strip" in known else [Slow()]}
    try:
        one = hub.Hub({})
        until(lambda: "strip" in one.lights())
        start = time.monotonic()
        while count < 36000:
            count = max(count + 1, int((time.monotonic() - start) / step))
            one.draw({"strip": count.to_bytes(3, "big") * 2})
            time.sleep(step / 2)
        one.close()
    finally:
        hub._load = before
    first, last = np.array(age[20:len(age) // 10]), np.array(age[-len(age) // 10:])
    check("lag", np.percentile(last, 99) <= 10 and np.median(last) <= np.median(first) + 1 and len(age) > 1000,
          f"{len(age)} of {count} pictures were sent; age in pictures: median {np.median(first):.0f} at the beginning and {np.median(last):.0f} at the end, 99 of 100 up to {np.percentile(last, 99):.0f}")


def delay():
    if "V4_CHECK" not in os.environ:
        with display() as (name, _):
            return service("delay", POINTER_DISPLAY=name)
    c = service("delay")
    os.environ["DISPLAY"], painter = os.environ["POINTER_DISPLAY"], None
    painter = Painter()
    light = c.Seen(line(112), 60)
    made, edit, run = c.serving(light)
    edit(screened)
    painter.fill(0x204080)
    run(1.5)
    over = threading.Event()

    def serve():  # as Service.loop() does
        while not over.is_set():
            start = time.monotonic()
            pause = made.step()
            time.sleep(max(.001, pause - (time.monotonic() - start)))
    threading.Thread(target=serve, daemon=True).start()
    rng, took = random.Random(3), []
    for i in range(60):
        time.sleep(rng.uniform(.1, .2))
        before, start = light.frames[-1][1], time.monotonic()
        painter.fill((0xE0A020, 0x204080)[i % 2])
        until(lambda before=before: light.frames[-1][1] != before, 1)
        took.append(1000 * (next(at for at, frame in reversed(light.frames) if frame == before) and time.monotonic() - start))
    over.set()
    time.sleep(.1)
    made.release()
    took.sort()
    check("delay", took[30] < 50 and took[-1] < 120, f"ms from a change of the screen to the frame of a light: median {took[30]:.1f}, 9 of 10 under {took[53]:.1f}, worst {took[-1]:.1f}")
    return None


def cost():
    if "V4_CHECK" not in os.environ:
        with display() as (name, _):
            return service("cost", POINTER_DISPLAY=name)
    c = service("cost")
    os.environ["DISPLAY"] = os.environ["POINTER_DISPLAY"]
    done, over, painter = {}, threading.Event(), Painter()

    def film():
        for i in range(10 ** 9):
            if over.is_set():
                return
            painter.fill(0xFF0000 >> 8 * (i % 3), 37 * i % 1500, 23 * i % 800, 400, 280)
            time.sleep(1 / 30)
    threading.Thread(target=film, daemon=True).start()
    lights = [c.Seen(line(112, f"s{i}"), 60) for i in range(10)]
    for count in (1, 5, 10):
        made, edit, run = c.serving(*lights[:count])
        for name, change in (("one color", None), ("screen", screened)):
            edit(change or (lambda saved: c.looks.show(saved, "White")))
            run(1.)
            start, begin = time.process_time(), time.monotonic()
            run(3.)
            done[count, name] = 100 * (time.process_time() - start) / (time.monotonic() - begin)
        made.release()
    over.set()
    check("cost", done[10, "screen"] - done[10, "one color"] < 40, "% of one core, with one color and with the screen: " + ", ".join(
        f"{count} lights {done[count, 'one color']:.1f} and {done[count, 'screen']:.1f}" for count in (1, 5, 10)))
    return None


PARTS = {"read": read, "gone": gone, "windows": windows, "cells": cells, "strip": strip, "wall": wall, "others": others, "bars": bars, "calm": calm, "dark": dark, "flash": flash,
         "says": says, "reads": reads, "lag": lag, "delay": delay, "cost": cost}
NEEDS = dict.fromkeys(("read", "gone", "delay", "cost"), ("Xvfb", "xrandr"))

if __name__ == "__main__":
    for name in sys.argv[1:] or PARTS:
        missing = [tool for tool in NEEDS.get(name, ()) if not shutil.which(tool)]
        if name == "reads" and sys.platform == "win32":
            print(f"SKIP  {name:<8} service_check.py is for Linux only", flush=True)
        elif missing:
            print(f"SKIP  {name:<8} needs {', '.join(missing)}", flush=True)
        else:
            PARTS[name]()
    sys.exit(not all(results))
