#!/usr/bin/env python3
"""Check of on, off and another look going through the room (v4/service/change.py), without devices or a window. About 15 seconds.

    python3 tests/change_check.py

Pass criteria, written before the first run. Times by hand: distance / 1000 mm/s from the middle of the keyboard, and 150 mm of soft edge,
so a light is half way over after distance + 75 mm. All within 15 ms.
  small     1200 x 600: keyboard at (-140, 100), a mousepad of 920 x 294 at (0, 140), and 72 lights of their own every 50 mm around the desk
            with their middle at the middle of the back, 5 mm outside. The mousepad's back edge is at y -7, 107 mm away. Lights 0, 35 and 48
            are at (-45, 305), (-25, -305) and (605, -285): 226, 421 and 839 mm
  large     1200 x 900: keyboard at (-140, 200), mousepad at (0, 200), edge at 53: 147 mm. 87 lights, of which 0, 43 and 56 are at (30, 455),
            (0, -455) and (605, -410): 306, 670 and 963 mm
            Both for on, off and from one look to another: until the front is there no light changes by one bit, and after distance + 150 mm
            each shows exactly what it would without this. Off ends with nothing but zeros. All is over within 1.2 s
  second    from white to red, and after 0.4 s to blue: no light jumps by more than the soft edge allows in one frame (1.5 / 150 of 255 per mm),
            what was reached turns blue, what was not goes from white to blue without red, and all end blue
  one       only the mousepad gets a look of its own: the keyboard's bytes stay as without it, and the mousepad's change starts at itself, at once
  setting   on, with 1000 mm/s, by default and in old files; junk is replaced and named; switched off, all changes in the same frame
  service   the real service and hub with made-up lights (a keyboard, the strip, a mouse that keeps its color): on, another look and off go
            through the room in .8 to 1.7 s; the last frame of keyboard and strip before they are let go is dark, and they are let go once;
            with the switch off they are let go within .3 s
  mesh      while the window asks for the mesh of the desk, the frame it reads has one color for each of its nodes, 1200 x 900 at 50 mm: 25 x 19 = 475,
            all red under a red look at full brightness, and half of that (128) at half. No light is sent anything it did not get before, the mesh
            is not among the devices, and it is gone within 3.5 s after the window's last word. Asked for while the look stands still, all nodes have its color
            within .3 s and no node is dark first, as the devices are lit already; under another look they go over from the desk outward with them. Under "off" there is none. Junk asks for nothing
  mouse     the mouse gets exactly the same different frames in the same order with the switch on and off
  time      one frame during a change takes under 1 ms more, for keyboard, mousepad and 87 lights. Before and after it nothing
"""
import math
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="v4-change-"))
os.environ.update(XDG_RUNTIME_DIR=str(TMP), XDG_CONFIG_HOME=str(TMP / "config"), LOCALAPPDATA=str(TMP / "config"))  # LOCALAPPDATA: the user's own files on Windows
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from v4.core import convert, desk, ipc, looks, scene, settings  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402
from v4.engine import player  # noqa: E402
from v4.service.change import Change  # noqa: E402

KB, PAD, SPEED = scene.BLACKWIDOW_V4.id, scene.GOLIATHUS.id, 1000.
WHITE, RED, BLUE = 0xFFFFFF, 0xFF0000, 0x0000FF
bad = []


def check(name, ok, detail):
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<8} {detail}", flush=True)


def strip(count):
    return Device("t:strip", "Strip", "strip", 50 * count, 10, 1, count, tuple(Led(0, i, ((25. + 50 * i, 5.),)) for i in range(count)))


def data(depth, keyboard, pad, lights):
    d = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    for name, color in (("White", WHITE), ("Red", RED), ("Blue", BLUE)):
        looks.add(d, name, [{"pattern": "sync", "colors": [color]}])
    now = d["desk"]["arrangements"]["My desk"]
    now.update(width=1200, depth=depth)
    now["devices"] = [{"id": KB, "on": True, "x": -140, "y": keyboard, "angle": 0}, {"id": PAD, "on": True, "x": 0, "y": pad, "angle": 0},
                      {"id": lights.id, "on": True, **desk.along(now, lights, lights.width, "desk")}]
    return d


class Desk:
    """What the service does with a player and a Change, by a clock of our own."""
    def __init__(self, d, devices):
        self.data, self.devices, self.change, self.now = d, devices, Change(), 100.
        self.player = player.Player()
        self.player.listen, self.player.afresh = lambda wanted: None, True

    def show(self, name):
        self.data["showing"].update({"off": True} if name == "" else {"off": False, "look": name})
        self.player.arrange(self.data, self.devices, {})

    def film(self, seconds, rate=250):
        """[(the frames as drawn, as they would be without this)]"""
        found = []
        for _ in range(round(seconds * rate)):
            plain = self.player.frames(self.now)
            shows = {id: look["name"] if look else "" for id, (look, _, _) in self.player.shown.items()}
            found.append((self.change.spread(plain, shows, self.now, self.player, SPEED, {}), plain))
            self.now += 1 / rate
        return found


def by_distance():
    for name, depth, keyboard, pad, count, hand in (("small", 600, 100, 140, 72, {PAD: {0: 107.}, "t:strip": {0: 226., 35: 421., 48: 839.}}),
                                                    ("large", 900, 200, 200, 87, {PAD: {0: 147.}, "t:strip": {0: 306., 43: 670., 56: 963.}})):
        lights = strip(count)
        place = Desk(data(depth, keyboard, pad, lights), [scene.BLACKWIDOW_V4, scene.GOLIATHUS, lights])
        place.show("")
        place.film(.1)
        fine, said = True, []
        for look, before, after in (("White", (0, 0, 0), (255, 255, 255)), ("Red", (255, 255, 255), (255, 0, 0)), ("", (255, 0, 0), (0, 0, 0))):
            place.show(look)
            film = place.film(1.3)
            channel, late = next(i for i in range(3) if before[i] != after[i]), []
            for id, cells in hand.items():
                for cell, mm in cells.items():
                    seen = [tuple(frame[id][3 * cell:3 * cell + 3]) for frame, _ in film]
                    half = next(i for i, c in enumerate(seen) if abs(c[channel] - before[channel]) >= 127.5) / 250
                    first = next(i for i, c in enumerate(seen) if c != before) / 250
                    done = next(i for i, c in enumerate(seen) if c == after) / 250
                    late.append(half - (mm + 75) / SPEED)
                    fine &= abs(late[-1]) <= .015 and first >= mm / SPEED - .004 and done <= (mm + 150) / SPEED + .015 and set(seen[round(done * 250):]) == {after}
            fine &= film[-1][0] == film[-1][1] and place.change.going == {} and all(frame == plain for frame, plain in film[300:])
            fine &= bool(look) or not any(any(frame) for frame in film[-1][0].values())
            said.append(f"{look or 'off'}: {', '.join(f'{1000 * v:+.0f}' for v in late)} ms")
        check(name, fine, "off the time by hand, " + "; ".join(said))


def second():
    lights = strip(87)
    place = Desk(data(900, 200, 200, lights), [scene.BLACKWIDOW_V4, scene.GOLIATHUS, lights])
    place.show("White")
    place.film(1.3)
    place.show("Red")
    film = place.film(.4)
    place.show("Blue")
    film += place.film(1.3)
    step = max(abs(x - y) for (a, _), (b, _) in zip(film, film[1:]) for id in a for x, y in zip(a[id], b[id]))
    far, near = ([tuple(frame[id][3 * cell:3 * cell + 3]) for frame, _ in film] for id, cell in (("t:strip", 56), (KB, 3 * 23 + 8)))
    known = {led.row * 23 + led.column for led in scene.BLACKWIDOW_V4.leds}
    end = film[-1][0]
    blue = set(end["t:strip"][::3]) == {0} and set(end["t:strip"][2::3]) == {255} and all(end[KB][3 * c:3 * c + 3] == b"\0\0\xff" for c in known)
    # From white to blue red and green fall together; on the way to red green alone would.
    check("second", step <= math.ceil(255 * 1.5 / 150 * 4) and all(r == g for r, g, _ in far) and (255, 0, 0) in near and blue,
          f"largest step {step} of 255 in 4 ms, the farthest light went {far[0]} to {far[-1]}, a near one was red: {(255, 0, 0) in near}")


def alone():
    lights = strip(87)
    place, same = (Desk(data(900, 200, 200, lights), [scene.BLACKWIDOW_V4, scene.GOLIATHUS, lights]) for _ in range(2))
    for d in (place, same):
        d.show("White")
        d.film(1.3)
    place.data["devices"][PAD] = {"mode": "own", "look": "Red", "brightness": 100}
    place.show("White"), same.show("White")
    a, b = place.film(.5), same.film(.5)
    pad = [tuple(frame[PAD]) for frame, _ in a]
    # the middle of the mousepad to its nearest edge: 147 mm
    half = next((i for i, c in enumerate(pad) if c[1] < 128), 999) / 250
    check("one", all(x[id] == y[id] for (x, _), (y, _) in zip(a, b) for id in (KB, "t:strip")) and pad[-1] == (255, 0, 0) and abs(half - .222) <= .015,
          f"mousepad half red after {1000 * half:.0f} ms (by hand 222), the others unchanged")


def setting():
    d = data(900, 200, 200, strip(87))
    right = d["change"] == {"spread": True, "speed": 1000}
    old = {key: value for key, value in d.items() if key != "change"}
    right &= looks.clean(old)[0]["change"] == {"spread": True, "speed": 1000} and looks.clean(old)[1] == []
    right &= looks.clean({**d, "change": {"spread": False, "speed": 2500., "later": 1}}) == ({**d, "change": {"spread": False, "speed": 2500., "later": 1}}, [])
    for junk, named in (({"speed": 0}, "change.speed"), ({"speed": "9"}, "change.speed"), ({"speed": math.inf}, "change.speed"), ({"spread": 1}, "change.spread"), (7, "change.")):
        clean, problems = looks.clean({**d, "change": junk})
        right &= clean["change"] == {"spread": True, "speed": 1000} and problems == [named]
    check("setting", right, str(d["change"]))


def mesh(service, edit, run, keyboard):
    import base64
    asks, live, gone = ipc.Live("mesh"), ipc.Live(), len(keyboard.gone)

    def seen():
        frame = live.read()
        return {**(frame.get("mesh") or {}), "devices": set(frame.get("colors", ()))}

    def whole(color):
        """The mesh once all of it has this color, or as it is after 3 s more: a slow computer is late."""
        for _ in range(60):
            if set(zip(*[iter(base64.b64decode(seen().get("colors", "")))] * 3)) == {color}:
                break
            asks.publish({"on": "desk", "stamp": time.monotonic()})
            run(.05)
        return seen()
    asks.publish({"on": "desk", "stamp": time.monotonic()})
    run(.1)
    off = "colors" in seen()
    edit(lambda saved: looks.show(saved, "Red"))
    asks.publish({"on": "desk", "stamp": time.monotonic()})
    run(2)
    red, sent = whole((255, 0, 0)), len(keyboard.frames)
    edit(lambda saved: saved["app"].update(brightness=50))
    asks.publish({"on": "desk", "stamp": time.monotonic()})
    run(.5)
    half = whole((128, 0, 0))
    edit(lambda saved: saved["app"].update(brightness=100))
    run(3.5)
    left, sent = "colors" in seen(), len(keyboard.frames) - sent
    asks.publish({"on": "desk", "stamp": time.monotonic()})
    run(.3)
    ready = b"\0\0\0" not in {base64.b64decode(seen().get("colors", "AAAA"))[i:i + 3] for i in range(0, 1425, 3)}
    edit(lambda saved: looks.show(saved, "Blue"))
    spreads = False
    for _ in range(40):  # 2 s: near nodes are blue while far ones are still red
        run(.05)
        now = base64.b64decode(seen().get("colors", ""))
        spreads |= {now[i:i + 3] for i in range(0, len(now), 3)} >= {b"\0\0\xff", b"\xff\0\0"}
    edit(lambda saved: looks.show(saved, "Red"))
    run(3.5)
    for junk in ({"on": "sky", "stamp": time.monotonic()}, {"on": ["desk"], "stamp": "now"}, {}):
        asks.publish(junk)
        run(.05)
        left |= "colors" in seen()
    colors = [set(base64.b64decode(one["colors"])[i::3] for i in range(3)) for one in (red, half)]
    check("mesh", not off and red["count"] == 475 and red["apart"] == 50 and len(base64.b64decode(red["colors"])) == 3 * 475 and colors == [
          {b"\xff" * 475, bytes(475)}, {b"\x80" * 475, bytes(475)}] and not left and scene.NET not in red["devices"] and ready and spreads and sent <= 2 and len(keyboard.gone) == gone,
          f"{red['count']} nodes, {red['apart']} mm; red {base64.b64decode(red['colors'])[:3]}, lit at once {ready}, then with the devices {spreads}, at half {base64.b64decode(half['colors'])[:3]}; under off: {off}, after the last word or junk: "
          f"{left}; new frames for the keyboard {sent} (its brightness went down and up), given back {len(keyboard.gone) - gone} times; "
          f"other colors in the mesh: {[len(set(zip(*[iter(base64.b64decode(one['colors']))] * 3))) - 1 for one in (red, half)]}")
    edit(lambda saved: looks.show(saved, "White"))
    run(.1)


def serving():
    from v4.devices import hub, shapes
    from v4.devices import untried
    from v4.devices.base import Light
    from v4.service import loop
    untried.PROC = TMP / "proc"  # a program of this computer that lights the same devices doesn't count
    settings.FOLDER = TMP / "app"
    settings.FOLDER.mkdir()
    loop.Store.__init__.__defaults__ = (settings.FOLDER,)

    class Seen(Light):
        feed = "maker"
        def __init__(self, device, steady=False):
            self.device, self.one_color, self.frames, self.gone = device, steady, [], []

        def draw(self, frame):
            if not self.frames or self.frames[-1][1] != frame:
                self.frames.append((time.monotonic(), frame))

        def release(self):
            self.gone.append((time.monotonic(), self.frames[-1][1] if self.frames else b""))
    loop.Player.listen = lambda self, wanted: None
    loop.inputs.idle_reader = lambda: lambda: 0.
    loop.focus.watch = lambda: (lambda: "", None)
    lights, told = strip(87), {}
    d = data(900, 200, 200, lights)
    for on in (True, False):
        keyboard, around, mouse = Seen(scene.BLACKWIDOW_V4), Seen(lights), Seen(shapes.matrix("04d9:a31c", "Mouse", "mouse", 1, 1), True)
        hub._load = lambda: {"made up": lambda known, options: [light for light in (keyboard, around, mouse) if light.device.id not in known]}
        service, window = loop.Service(), loop.Store()

        def edit(change):
            with window.edit("A change", chosen=True) as saved:
                change(saved)

        def run(seconds):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                time.sleep(max(.001, min(service.step(), .02)))

        def took(light, since):
            times = [at for at, _ in light.frames if at >= since]
            return times[-1] - since if times else 0.
        try:
            edit(lambda saved: (saved.update(looks=d["looks"], desk=d["desk"]), saved["change"].update(spread=on), looks.show(saved, "White")))
            run(.5)
            spans = []
            for act in (lambda: window.choose("off"), lambda: edit(lambda saved: looks.show(saved, "Red")), lambda: edit(lambda saved: looks.show(saved, "Blue")),
                        lambda: window.choose("off")):
                since = time.monotonic()
                act()
                run(2)
                spans.append(took(around, since) if service.hub else around.gone[-1][0] - since)
            told[on] = spans, [(len(light.gone), any(light.gone[-1][1])) for light in (keyboard, around)], [frame for _, frame in mouse.frames]
            if on:
                mesh(service, edit, run, keyboard)
        finally:
            service.release()
    (slow, dark, mouse), (fast, _, usual) = told[True], told[False]
    check("service", all(.8 <= s <= 1.7 for s in slow[1:]) and max(fast[0], fast[3]) <= .3 and dark == [(2, False)] * 2,
          f"off, on, look, off: {', '.join(f'{s:.2f}' for s in slow)} s, without {', '.join(f'{s:.2f}' for s in fast)} s; (let go, any light left) {dark}")
    check("mouse", mouse == usual and mouse, f"{len(mouse)} different frames with it, {len(usual)} without")


def timing():
    lights = strip(87)
    place = Desk(data(900, 200, 200, lights), [scene.BLACKWIDOW_V4, scene.GOLIATHUS, lights])
    place.show("White")
    frames = place.film(1.3)[-1][1]
    shows = {id: "White" for id in frames}

    def cost(change, now, times=60):
        took = []
        for i in range(times):
            begin = time.thread_time()
            change.spread(frames, shows, now + i / 60, place.player, SPEED, {})
            took.append(1000 * (time.thread_time() - begin))
        return sorted(took)[times // 2], took[0]
    during, first = cost(Change(), 1.)
    still, _ = cost(place.change, place.now)
    check("time", during < 1 and still < .02, f"{during:.2f} ms during a change, {first:.2f} at its first frame, {still:.3f} otherwise")


try:
    by_distance(), second(), alone(), setting(), timing(), serving()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Change check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
sys.exit(bool(bad))
