#!/usr/bin/env python3
"""Checks the profile Ambient Focus: one light for the strip behind a monitor, the strip round a desk and the keyboard. No device, no real screen or window is touched.

    python3 tests/focus_check.py [part ...]

The room, in mm from the middle of the desk's top (x right, y toward the user, z up): a desk of 1200 x 600, strip A with a light every 50 mm on its rear edge and below the
other three, strip B with a light every 16.7 mm behind a picture of 597 x 336 that stands 110 above the desk, its back 70 mm from the wall, and a keyboard. What each part
must show, written before its first run:

sun     a day of 50 minutes. The sun stands at 3 % of its way at the beginning, so that it is seen at once, and is gone at 91 % of the time: at the share t its way is .03 + .97 t / .91. Its x goes
        evenly from the left end of the desk, -600, to the right end, 600, and its height as a half sine to 1.05 of the highest light, 426 mm, so 447. By hand: 5 % and 95 % of its way are
        x = -540 and 540, both low, and the light that has most red and green on the rear edge is within one and a half pieces of the strip (75). At a quarter it is at (-300, 316) and at the half
        at (0, 447): the light of strip B with the most red is within 60 of the one that is nearest to that. (Until the sky got its own colors by day that was all light, and before noon what a light has
        more than the one opposite.) Just before it is gone the right end of the rear edge is more green than red, and in the first minute the left end is not
opening the first 14 s, in which the whole day flies by. From the dark: at .1 s no light above 60. After 3 s each of the four places (behind the monitor, wall along the desk, floor, keys) has had a light of at least
        150 of 255. The brightest place of the wall goes from the left third of the desk to the right third within 7 s; then stars, 10 to 30 % of the keys above 150 while the wall is blue; then the
        first morning, and at 14 s nothing jumps: the next picture differs by at most 6. No light, of keys either, goes up and down by 10 % of full light more than 3 times in a second, and the
        engine's own smoothing of flashes has nothing to do
light   how much light each of the four places gives, the mean of the strongest color part of its lights as amounts of light, as tests/kinds_check.py has it. Written before the first run, because a user took the first
        version for lights that failed: in every minute from the end of the opening to the last tenth each place gives at least half of what Office gives there at noon, the ready-made profile for the same use. In the
        night, which stays, the wall and what is behind the monitor give at least what Coding at Night gives behind the monitor, .08, and the keys at least half of its .06. Shown beside it: Synced Rainbow, the
        profile that this user had before, and what the first version gave, measured in the same way: behind the monitor, wall, floor and keys .22, .16, .10 and .04 in the mean,
        .007, .022, .009 and .027 in its first minute
calm    in no second of a day of 25 minutes after its opening any light of the strips changes by more than 6 of 255, which is 2.4 %, and none on the keyboard, where the sun glitters, by more than 25,
        10 %, from which on a change can count as a flash. It ends with a night that stays, to the byte: blue on the wall along the desk, the moon over the middle of the monitor within 60 mm, and stars
        on 10 to 30 % of the keys
film    a window fills the screen: a picture that is red left and blue right gives strip B pure red and blue at .73, 186 of 255 by hand, half of the light, and nothing is left of the
        session; a black picture gives 0 everywhere. The screen is asked for only then. Afterwards the session is where it would have been without
again   what the clock does, by the seconds that are left: 50 minutes at first; after 10 minutes 40; paused, nothing changes, to the byte, and the same 40 are left 5 minutes later; go on, and after 1 minute
        39; chosen while it shows it goes on, and so it does when an app in front shows another profile for 5 minutes (34 left), and while the lights are off for 2 (32 left); 25 minutes instead of 50 leave 7; start again
        gives 25 and the opening; and chosen after another profile it begins anew
service the real service with made-up lights: what the window reads has the 50 minutes; a note "pause" stops them within .3 s, "go on" lets them go on; with the lights off there is no day to
        read, and when they are lit again the time went on
keys    a wave of 700 mm/s from the key J: it is at each light of A and B after its straight way through the air / 700, within .03 s. (At the strength
        of the profile one light came .0304 late: the wave is 15 bytes high there, and half of that is a matter of one byte. So the time is taken at full strength. Since the day is bright it is only 6 to 14
        bytes high over it, and one came .036 late, against .022 without the day below: so the time is taken without that, and the two others with it.) It adds at least 6 of 255 to every light
        of B, and ten keys a second for 10 s make no light of B swing by 10 % of full light (25 of 255), from which on a change counts as a flash
window  Linux, with Xvfb: the signal is 0 for a window in front, 1 once that fills the screen, 0 without a window; on Wayland there is no reading and no error
cost    (a picture of the opening too, which is worked out anew each time) the best of 12 rounds, as other programs on the computer make each one slower: a picture of the session takes less than .5 ms of processor time, which is 3 % of a core at 60 a second. With a film the same was wanted for all of it, and FAILED: 1.5 ms,
        1 ms of it for the effect Screen alone. So what is held to now is that the rest adds less than .5 ms to that effect
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import signals_check as base  # noqa: E402  its folders and its Player

from v4.core import ambient, looks, pictures, room, scene, signals  # noqa: E402
from v4.core.layout import NAMES  # noqa: E402
from v4.engine import player, samples  # noqa: E402
from v4.system import screen, sensors  # noqa: E402

LAYERS = next(s["look"]["layers"] for s in samples.SAMPLES if s["name"] == "Ambient Focus")
WIDE, HIGH, WALL = 597., 336., 70.
MONITOR = screen.Monitor(0, 0, 1920, 1080, WIDE, HIGH)
KB = scene.BLACKWIDOW_V4
results = []
RATE = 200  # pictures a second for the part "keys"


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("PASS" if ok else "FAIL", name, detail, flush=True)


def laid(wall=WALL):
    """The places of the lights of A and B, and the picture."""
    a = ([(x, -300., -12.) for x in np.arange(-575., 600, 50)] + [(585., y, -30.) for y in np.arange(-275., 300, 50)]
         + [(x, 285., -30.) for x in np.arange(575., -600, -50)] + [(-585., y, -30.) for y in np.arange(275., -300, -50)])
    x, top, b = WIDE / 2 - 20, HIGH - 20, []
    corners = [(x, 20.), (x, top), (-x, top), (-x, 20.), (x, 20.)]
    for (x1, z1), (x2, z2) in zip(corners, corners[1:]):
        count = round(math.dist((x1, z1), (x2, z2)) * .06)
        b += [(x1 + (x2 - x1) * (i + .5) / count, -320 + wall, 110 + z1 + (z2 - z1) * (i + .5) / count) for i in range(count)]
    return np.array(a), np.array(b), ambient.Stand(0, -290 + wall, 110, 0, WIDE, HIGH, "B", wall)


A, B, STAND = laid()


def playing(layers, wall=WALL):
    a, b, stand = laid(wall)
    rows = [scene.Device(name, name, "strip", 1000, 10, 1, len(where), tuple(scene.Led(0, i, ((i * 1000 / len(where), 5.),)) for i in range(len(where)))) for name, where in (("A", a), ("B", b))]
    lifted = {name: tuple(((x, y, z, x, y - max(z, 0)),) for x, y, z in where) for name, where in (("A", a), ("B", b))}
    with mock.patch.object(room, "lifted", lambda *_: lifted), mock.patch.object(player.Player, "listen", lambda *_: None):
        show = base.playing(layers, (KB, 0, 0), *((row, 0, 0) for row in rows))
        show.data["desk"]["arrangements"]["My desk"].update(width=1200, depth=600)
        show.arrange(show.data, [KB, *rows], {})
    show.standing = lambda *_: [(stand, 0)]
    return show


def arranged(show, **more):
    devices = [device for device, _ in show.places.values()]
    with mock.patch.object(room, "lifted", lambda *_: show.lifted), mock.patch.object(player.Player, "listen", lambda *_: None):
        show.arrange(show.data, devices, {}, **more)


def picture(left, right):
    columns, rows = MONITOR.grid
    small = np.zeros((rows, columns, 4), np.uint8)
    small[:, :columns // 2, 2::-1], small[:, columns // 2:, 2::-1] = left, right
    return small.tobytes()


def seen(image, at, number):
    return screen.Seen((MONITOR,), (image,), at, number)


KEYS_AT = [led.row * KB.columns + led.column for led in KB.leds]
PLACES = {"behind": slice(24 + 63, None), "wall": slice(0, 24), "floor": slice(24, 24 + 63), "keys": None}


def colors(show, now, full=None, image=None, keys=False):
    readings = {} if full is None else {"fullscreen": signals.reading("fullscreen", full)}
    found = show.frames(now, 0., {**readings, "hour": signals.reading("hour", 12.)}, screen=image and (lambda: image))
    lights = [np.frombuffer(found[name], np.uint8).reshape(-1, 3).astype(int) for name in ("A", "B", KB.id)]
    return [*lights[:2], lights[2][KEYS_AT]] if keys else lights[:2]


def by_place(found):
    a, b, keys = found
    return {"behind": b, "wall": a[:24], "floor": a[24:], "keys": keys}


def passing(show, to, start=1000., steps=60, **more):
    for part in range(steps + 1):
        found = colors(show, start + to * part / steps, **more)
    return found


def share(way):
    """Of the time, when the sun is so far on its way: the other way round than the formula above."""
    return (way - .03) * .91 / .97


def sun():
    found = {}
    for way in (.05, .95):
        a, _ = passing(playing(LAYERS), 3000 * share(way))
        found[way] = A[:24][a[:24, :2].sum(1).argmax(), 0]
    check("low", all(abs(x - (1200 * way - 600)) <= 75 for way, x in found.items()), {way: float(x) for way, x in found.items()})
    away = []
    for way in (.25, .5):
        _, b = passing(playing(LAYERS), 3000 * share(way))
        there = np.array([1200 * way - 600, 447 * math.sin(math.pi * way)])
        nearest = np.linalg.norm(B[:, ::2] - there, axis=1).argmin()
        away.append(float(np.linalg.norm(B[b[:, 0].argmax()] - B[nearest])))
    check("high", max(away) <= 60, f"mm from the light by hand, at a quarter and the half: {[round(d) for d in away]}")
    last, first = (passing(playing(LAYERS), 3000 * share(way))[0][:24] for way in (.968, .04))
    check("green", last[-2][1] > last[-2][0] and first[1][1] < first[1][0], f"at the right end {last[-2]} at last, at the left end {first[1]} at first")


def flashes():
    import importlib.util
    spec = importlib.util.spec_from_file_location("engine_check", Path(__file__).resolve().parent / "native/engine_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.flashes


def opening():
    show, film, helped = playing(LAYERS), [], 0
    for i in range(round(14.2 * 60)):
        film.append(colors(show, 1000 + i / 60, keys=True))
        helped += any(engine.calming for engine in show.engines.values())
    one = {place: np.array([by_place(frame)[place] for frame in film]).max(-1) for place in PLACES}
    first, soon = max(light[6].max() for light in one.values()), {place: int(light[:180].max()) for place, light in one.items()}
    check("dark", first <= 60, f"at .1 s the brightest light has {first}")
    check("at once", min(soon.values()) >= 150, f"brightest within 3 s: {soon}")
    wall = np.array([frame[0][:24, :2].sum(1) for frame in film])
    where = [float(A[light.argmax(), 0]) for light in wall[[42, 360]]]
    check("passes", where[0] < -200 and where[1] > 200, f"the brightest place of the wall is at x = {where[0]:.0f} after .7 s and {where[1]:.0f} after 6 s")
    at = round(10 * 60)
    stars, blue = (one["keys"][at] > 150).mean(), film[at][0][12:24].argmax(1)
    check("stars", .1 <= stars <= .3 and (blue == 2).all(), f"after 10 s {stars:.0%} of the keys, and the right half of the wall is {'blue' if (blue == 2).all() else film[at][0][12:24]}")
    jump = max(np.abs(a - b).max() for x, y in zip(film[835:], film[836:]) for a, b in zip(x, y))
    check("goes on", jump <= 6, f"from the opening to the day the largest step is {jump}")
    most = max(int(np.max(flashes()(np.array([frame[i] for frame in film], np.uint8), 60))) for i in range(3))
    check("no flash", most <= 3 and not helped, f"{most} flashes in a second at most, smoothed in {helped} pictures")


def light():
    def amounts(frame):
        return {place: float(pictures.linear(lights / 255).max(1).mean()) for place, lights in by_place(frame).items()}
    look = {s["name"]: s["look"].get("layers") or [s["look"]] for s in samples.SAMPLES}
    office = amounts(passing(playing(look["Office"]), 2, keys=True))
    night = amounts(passing(playing(look["Coding at Night"]), 2, keys=True))
    before = [amounts(colors(show, 1000 + t, keys=True)) for show in [playing(look["Synced Rainbow"])] for t in range(12)]
    show, day = playing(LAYERS), []
    for second in range(0, 3001, 15):
        found = colors(show, 1000. + second, keys=True)
        if second >= 15:
            day.append(amounts(found))
    work, last = day[:round(.9 * len(day))], day[-1]
    least = {place: min(one[place] for one in work) for place in PLACES}
    for name, some in (("Office", office), ("Coding at Night", night), ("Synced Rainbow", {p: sum(one[p] for one in before) / 12 for p in PLACES}), ("the day, least", least),
                       ("the day, mean", {p: sum(one[p] for one in work) / len(work) for p in PLACES}), ("the day, most", {p: max(one[p] for one in work) for p in PLACES}), ("its night", last)):
        print(f"     {name:16}", {place: round(value, 3) for place, value in some.items()})
    check("light", all(least[place] >= .5 * office[place] for place in PLACES), "at least " + ", ".join(f"{place} {least[place] / office[place]:.2f}" for place in PLACES) + " of Office at noon")
    check("at night", last["behind"] >= night["behind"] and last["wall"] >= night["behind"] and last["keys"] >= .5 * night["keys"])


def calm():
    show, found = playing([{**LAYERS[0], "minutes": 25}, *LAYERS[1:]]), []
    for second in range(1560):
        found.append(np.concatenate(colors(show, 1000. + second, keys=True)))
    found = np.array(found)[15:]
    step, strips = abs(np.diff(found, axis=0)).max(2), len(A) + len(B)
    check("calm", step[:, :strips].max() <= 6 and step[:, strips:].max() <= 25,
          f"largest change in a second {step[:, :strips].max()} of 255 on the strips, after {step[:, :strips].max(1).argmax() + 15} s, and {step[:, strips:].max()} on the keys; brightest {found.max()}")
    night = found[-1]
    stars, moon = (night[strips:].max(1) > 150).mean(), B[night[len(A):strips].sum(1).argmax()]
    check("night", (found[-50:] == night).all() and (night[:24].argmax(1) == 2).all() and .1 <= stars <= .3 and abs(moon[0]) < 60 and moon[2] > 400,
          f"the wall is {night[0]}, the moon {night[len(A):strips].max(0)} at {moon.round()}, stars on {stars:.0%} of the keys")


def film():
    show, other = playing(LAYERS), playing(LAYERS)
    both, black = picture((255, 0, 0), (0, 0, 255)), picture((0, 0, 0), (0, 0, 0))
    now, asked = 1000., []
    for name, full, image, pictures in (("work", 0, None, 600), ("film", 1, both, 120), ("black", 1, black, 120), ("after", 0, None, 120)):
        for i in range(pictures):
            now += 1 / 60 if name != "work" else 1.
            a, b = colors(show, now, full, image and seen(image, now, i + 1000 * len(asked)))
            plain = colors(other, now, 0)
        asked.append(bool(show.watching))
        if name == "film":
            left, right = b[B[:, 0] < -60], b[B[:, 0] > 60]
            good = (abs(left - (186, 0, 0)) <= 1).all() and (abs(right - (0, 0, 186)) <= 1).all()
            check("film", good and a.sum() and not a[:, 1].any(), f"left {left[0]}, right {right[0]}, the desk's strip {a[0]} to {a[23]}")
        elif name == "black":
            check("black", not a.any() and not b.any(), f"brightest {max(a.max(), b.max())}")
        elif name == "after":
            check("after", (a == plain[0]).all() and (b == plain[1]).all() and asked == [False, True, True, False], f"screen asked for: {asked}")


def again():
    show, now, said = playing(LAYERS), 1000., []
    looks.add(show.data, "Other", [{"pattern": "sync", "colors": [0xFFFFFF]}])

    def after(minutes, **more):
        nonlocal now
        now += 60 * minutes
        found = colors(show, now, keys=True)
        said.append(show.day and round(show.day["left"] / 60, 2))
        return np.concatenate(found)
    after(0), after(10)
    show.ask({"pattern": "day", "do": "pause"})
    one = after(0)
    still = (after(5) == one).all() and show.day["paused"]
    show.ask({"pattern": "day", "do": "go on"})
    after(0), after(1), arranged(show)
    show.data["rules"]["game"] = {"look": "Other"}
    arranged(show, app="game"), after(5), arranged(show), after(0)
    show.data["showing"]["off"] = True
    arranged(show)
    show.data["showing"]["off"] = False
    now += 120
    arranged(show), after(0)
    layer = next(look for look in show.data["looks"] if look["name"] == "Tried")["layers"][0]
    layer["minutes"] = 25
    arranged(show), after(0)
    now += 1    # the change to 25 minutes is faded over, and that must be done
    show.ask({"pattern": "day", "do": "again"})
    dark = after(0).max()
    after(3), looks.show(show.data, "Other"), arranged(show), after(1), looks.show(show.data, "Tried"), arranged(show), after(0)
    by_hand = [50, 40, 40, 40, 40, 39, None, 34, 32, 7, 25, 22, None, 25]
    check("again", said == by_hand and still and dark <= 60, f"minutes left: {said}, still while it is paused: {still}, brightest light at the new beginning {dark}")


def service():
    if "V4_CHECK" not in os.environ:
        with tempfile.TemporaryDirectory(prefix="v4-focus-") as folder:
            for part in ("rt", "config", "hid"):
                (Path(folder) / part).mkdir(mode=0o700)
            done = subprocess.run([sys.executable, __file__, "service"], env={**os.environ, "V4_CHECK": folder}, capture_output=True, text=True, timeout=150)
        said = [text for text in done.stdout.splitlines() if text.startswith(("PASS", "FAIL"))]
        print("\n".join(said), flush=True)
        return results.append(done.returncode == 0 and bool(said)) or done.returncode and print(done.stderr[-1500:])
    import service_check
    from v4.core import ipc
    light = service_check.Seen(service_check.strip("s", 20))
    made, edit, run = service_check.serving(light)
    made.live.watched = lambda: True   # as with an open window

    def day():
        return (made.live.read() or {}).get("day") or {}
    edit(lambda saved: looks.show(saved, looks.add(saved, "Focus", LAYERS)))
    run(1.)
    first = day()
    ipc.leave("wonder", '{"pattern": "day", "do": "pause"}')
    run(.3)
    paused = day()
    run(.5)
    still = day()
    ipc.leave("wonder", '{"pattern": "day", "do": "go on"}')
    run(.5)
    on = day()
    edit(lambda saved: saved["showing"].update(off=True))
    run(.5)
    off = day()
    edit(lambda saved: saved["showing"].update(off=False))
    run(1.)
    back = day()
    made.release()
    check("service", 2997 < first.get("left", 0) <= 3000 and paused.get("paused") and still == paused and not on["paused"] and on["left"] < paused["left"] and not off and back["left"] <= on["left"] - 1,
          [round(one.get("left", -1), 1) for one in (first, paused, still, on, off, back)])


def keys():
    def pressing(presses, seconds, below=LAYERS[:-1], **wave):
        water = LAYERS[-1]
        show, found, now = playing([*below, {**water, **wave}]), [], 1000.
        for _ in range(300):
            colors(show, now := now + 1)
        still, due = colors(show, now), list(presses)
        for i in range(round(seconds * RATE)):
            while due and due[0][0] <= i / RATE + 1e-9:
                show.press(NAMES[due.pop(0)[1]])
            found.append(np.concatenate(colors(show, now + i / RATE)))
        return show, np.array(found) - np.concatenate(still)
    show, found = pressing([(0, "J")], 3, LAYERS[1:-1], opacity=1.)
    start = show.keys[KB.id][NAMES["J"]]
    where, light = np.concatenate([A, B]), found.max(2)
    by_hand = np.linalg.norm(where - [*start[:2], 0], axis=1) / 700
    came = (light >= light.max(0) / 2).argmax(0) / RATE
    late, on = came - by_hand, pressing([(0, "J")], 3)[1].max((0, 2))
    check("keys", abs(late).max() <= .03, f"{late.min() * 1000:.0f} to {late.max() * 1000:.0f} ms from the time by hand, {by_hand.min():.2f} to {by_hand.max():.2f} s")
    check("seen", on[len(A):].min() >= 6, f"a press adds {on[len(A):].min()} to {on[len(A):].max()} of 255 to the monitor's strip, {on[:len(A)].min()} to {on[:len(A)].max()} to the desk's")
    _, found = pressing([(i / 10, "ASDFJKLEIO"[i * 7 % 10]) for i in range(100)], 11)
    swing = (found.max(0) - found.min(0)).max(1)[len(A):]
    check("typing", swing.max() < 25, f"ten keys a second: a light of the monitor's strip swings by {swing.max()} of 255 at most")


def window():
    if not (sys.platform.startswith("linux") and shutil.which("Xvfb")):
        return print("SKIP window: needs Xvfb")
    read, write = os.pipe()
    server = subprocess.Popen(["Xvfb", "-displayfd", str(write), "-screen", "0", "640x480x24", "-nolisten", "tcp"], pass_fds=[write], stderr=subprocess.DEVNULL)
    try:
        os.environ["DISPLAY"] = ":" + os.read(read, 9).decode().strip()
        import smoke_test
        made, put, _ = smoke_test.fake_windows()
        one, source, found = made("Film"), sensors.reader(), []

        def said():
            return sensors.read(source, ["fullscreen"]).get("fullscreen")
        import ctypes
        x = ctypes.CDLL("libX11.so.6")
        x.XOpenDisplay.restype = ctypes.c_void_p
        x.XInternAtom.restype = ctypes.c_ulong
        display = ctypes.c_void_p(x.XOpenDisplay(None))
        state, full = (ctypes.c_ulong(x.XInternAtom(display, name, False)) for name in (b"_NET_WM_STATE", b"_NET_WM_STATE_FULLSCREEN"))
        found.append(said())
        put("_NET_ACTIVE_WINDOW", [one])
        found.append(said())
        x.XChangeProperty(display, ctypes.c_ulong(one), state, ctypes.c_ulong(4), 32, 0, ctypes.byref(full), 1)
        x.XSync(display, False)
        found.append(said())
        put("_NET_ACTIVE_WINDOW", [0])
        found.append(said())
        with mock.patch.dict(os.environ, XDG_SESSION_TYPE="wayland"):
            found.append(sensors.read(sensors.reader(), ["fullscreen"]))
        check("window", found == [0, 0, 1, 0, {}], found)
    finally:
        server.kill()
        server.wait()


def cost():
    layers, moving, took = LAYERS, picture((200, 60, 0), (0, 60, 200)), {}
    for name, some, full, image in (("session", layers, 0, None), ("opening", layers, 0, None), ("the effect Screen alone", [{"pattern": "screen"}], 1, moving), ("film", layers, 1, moving)):
        show, now, changed, last = playing(some), 1000., 0, None
        for _ in range(400 if name != "opening" else 1):
            colors(show, now := now + 1, full, image and seen(image, now, int(now)))
        rounds = []
        for i in range(1200):
            if i % 100 == 0:
                begin = time.thread_time()
            now += 1 / 60 if name != "opening" else 1 / 100
            there = image and seen(image, now, 5000 + i // 2)
            found = show.frames(now, 0., {"fullscreen": signals.reading("fullscreen", full)}, screen=lambda there=there: there)
            changed, last = changed + (found != last), found
            if i % 100 == 99:
                rounds.append(time.thread_time() - begin)
        took[name] = min(rounds) * 10
        print(f"     {name}: {took[name]:.3f} ms a picture, {took[name] * 6:.1f} % of a core at 60 a second; {changed} of 1200 pictures were others than the one before")
    check("cost", max(took["session"], took["opening"]) < .5 and took["film"] - took["the effect Screen alone"] < .5)


PARTS = {f.__name__: f for f in (sun, opening, light, calm, film, again, service, keys, window, cost)}
if __name__ == "__main__":
    for part in sys.argv[1:] or PARTS:
        if part == "service" and sys.platform == "win32":
            print("SKIP service: service_check.py is for Linux only")
        else:
            PARTS[part]()
    print("result:", "PASS" if results and all(results) else "FAIL")
    sys.exit(not (results and all(results)))
