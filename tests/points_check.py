#!/usr/bin/env python3
"""Check of "Points and waves" on the Room page: where each light is for the engine, and when a wave gets there.

    /usr/bin/python3 tests/points_check.py [part ...]          V4_SHOTS=/some/folder also saves screenshots

Pass criteria, written before the first run.
  hand      the known answer. A desk 740 mm high whose middle is at x = 0, y = -1000, turned by 90 degrees; a bulb 900 mm to the right
            of that middle and 1200 mm above the top. The way there is the long side of a triangle of 3, 4 and 5 times 300: 1500 mm. A ripple
            of 1000 mm/s that starts in the middle of the desk gets there after 1.50 s. Both numbers are told exactly, and in the engine's
            frames, 200 a second, the bulb changes for the first time between 1.495 s and a quarter of a crest (52 mm, so 13 ms) and two frames later
  every     water, drop, ripple and shockwave, each at its usual settings and at twice the tempo, on the owner's five devices: a front has a thickness, so
            each light that is told a time reaches half of its strongest at that time, give or take what the front needs for its own thickness, or 20 ms.
            Where no time is told, a wave does not get within what is told
  apart     and between two lights of one device the difference is that of their distances / speed, within 10 ms and 5 %. For a front that slows
            down (shockwave) by the moments when it would be there: its soft edge runs 5 to 7 mm ahead at every light, which takes ever
            longer, so there the difference is taken between two moments up to 10 mm earlier each. (The first version took distance / speed
            for it too and failed; the edge measured at four lights, 73 to 99 mm away, showed this.)
  late      a light that is .1 s late gets them at the told time all the same, and is seen .1 s after it: nobody knows of a press before it comes.
            (The first version expected them .1 s earlier and failed: engine.h says that reactions can't come early.)
  modes     a device that mirrors the keyboard is told the time of the key H, one with a profile of its own its own speed, one whose
            profile doesn't answer presses no time
  presses   a press with a height comes through the shared memory as it was sent; one more than 20 m away does not
  window    real window, service and driver with simulated devices, Water of 500 mm/s: after a click on the button there are nodes for every light, at the
            place of core/room.py's own spots() within 1 mm on the desk's plane. A click on the bare desk: the page tells for each device the distance
            that is worked out here from the place of the click, within 5 mm, and distance / 500 within .01 s, and in the frames of the
            service the nearest light of each reaches half of its first crest at the told time within .1 s (30 frames a second, and
            the thickness; not half of its strongest, as the first version had it: on the mousepad the wave that comes back from
            the desk's edge is stronger, 109 to 74, and .27 s later). The front that is drawn is within 25 mm of speed x age at the moment of the frame
            (24 Dec 2026: since the first touch, the way to a device with one light ends where it touches it first: from a place on the mousepad
            that is to the nearest of its four sides, 42 mm and .08 s instead of 820 mm and 1.64 s to its middle. And a strip whose controller
            shows one color is 87 lights in the picture and not 1, so 234 lights are 234 - 1 + 87 = 320. The twin with that one color, scene.one(),
            has no node: there are exactly as many as those lights have places, 132 + 48 + 99 + 87 + 1 = 367.)
  strip     Start and End are at the first and the last light of the strip, the line between them goes through all of its places, a strip whose controller shows one color says "87 pieces, lit as one", and the mousepad
            "one light" and how many places
  time      with the view on, a wave running and 234, then 2000 lights: the main thread works at most 8 ms for a picture, as the median and in 95 of 100
In all of them: Qt and QML report no problem.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from v4.core import convert, desk, ipc, looks, room, scene, settings  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402
from v4.core.waves import Front  # noqa: E402
from v4.engine import native  # noqa: E402
from v4.engine.player import FOLLOWED, Player  # noqa: E402

RATE = 200
PLACES = tuple(((i + .5) * 50, 5.) for i in range(87))
STRIP = Device("t:strip", "Strip", "strip", 4350, 10, 1, 1, (Led(0, 0, PLACES),))
CHIPS = Device("t:chips", "Chips", "strip", 4350, 10, 1, 87, tuple(Led(0, i, (place,)) for i, place in enumerate(PLACES)))
BULB = Device("t:bulb", "Bulb", "other", 60, 60, 1, 1, (Led(0, 0, ((30, 30),)),))
OWNED = [scene.BLACKWIDOW_V4, scene.GOLIATHUS, scene.TITAN_KEYBOARD, STRIP, BULB]
# How long the front is, in mm: half a wave, half a crest, what a bell curve needs to its half, the soft edge
THICK = {"water": 95 / 2, "ripple": 52 / 2, "drop": 13.716 * 1.18, "shockwave": 19.05 * 1.6 * (.15 + 1.2 * .4)}
failed = []


def check(name, ok, detail):
    failed.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def saved(layers, bulb=(900, -1000, 1885), tempo=1., angle=90, depth=600):
    """looks.json with a profile of these layers and the desk in a room, whose bulb is at this place."""
    data = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    looks.add(data, "Test", layers)
    looks.show(data, "Test")
    looks.find(data, "Test")["tempo"] = tempo
    things = [{"id": "d", "kind": "desk", "x": 0, "y": -1000, "angle": angle},
              {"id": "b", "kind": "bulb", "device": BULB.id, "x": bulb[0], "y": bulb[1], "z": bulb[2]}]
    data["rooms"], problems = room.clean({"current": "R", "rooms": {"R": {"width": 5000, "depth": 6000, "height": 2700, "things": things}}}, data["desk"])
    assert not problems, problems
    return data


def player(data, devices, leads=None):
    found = Player()
    found.listen = lambda wanted: None  # not to the keyboard and sound of this computer
    found.arrange(data, devices, leads or {})
    found.frames(100 - 1 / RATE)  # the service draws all the time; what comes before its very first frame is lost
    return found


def film(play, touch, seconds):
    """{device id: [[the sum of its three channels in every frame] of each light]} after a press there."""
    play.touch(touch)
    frames = [play.frames(100 + i / RATE) for i in range(round(seconds * RATE))]
    return {id: [[sum(frame[id][3 * n:3 * n + 3]) for frame in frames]
                 for n in (led.row * device.columns + led.column for led in device.leds)] for id, (device, _) in play.places.items()}


def far_from(touch, told):
    """[mm from there to each light of a device, where it shows waves], from what the window is told. Worked out by trying a place every mm."""
    def dense(way):
        return [[p + (q - p) * n / steps for p, q in zip(a, b)] for a, b in zip(way, [*way[1:], way[-1]]) for steps in [max(1, math.ceil(math.dist(a, b)))] for n in range(steps)]
    return [min(math.dist(touch, p) for p in dense(told["way"]))] if told["way"] else [
        math.dist(touch, where[middle]) for where, middle in zip(told["points"], told["middles"])]


def hand():
    play = player(saved([{"pattern": "ripple", "speed": 1000., "room": 1, "crests": 1, "colors": [0xFFFFFF]}]), [scene.BLACKWIDOW_V4, BULB])
    told = play.geometry()[BULB.id]
    far = far_from((0, 0, 0), told)[0]
    arrives = Front(*told["front"]).arrives(far)
    light = film(play, (0, 0), 2)[BULB.id][0]
    first = next(i for i, v in enumerate(light) if v != light[0]) / RATE
    check("hand", abs(far - 1500) < .01 and abs(arrives - 1.5) < 1e-5 and 1.495 <= first <= 1.5 + .013 + 2 / RATE,
          f"{far:.3f} mm (by hand 1500), {arrives:.5f} s (1.50); the bulb changes after {first:.3f} s")


def every():
    """Also `apart`: the same films."""
    worst, wrong, apart_worst, apart_wrong, count, silent = {}, [], (0, 0), [], 0, 0
    touch = (100, 50)
    for pattern, thick in THICK.items():
        for tempo in (1., 2.):
            for more in ({}, {"room": 1}) if pattern != "water" else ({},):
                play = player(saved([{"pattern": pattern, **more}], tempo=tempo), OWNED)
                geometry = play.geometry()
                fronts = {id: Front(*told["front"]) for id, told in geometry.items()}
                far = {id: far_from((*touch, 0), told) for id, told in geometry.items()}
                longest = max(front.arrives(r) or 0 for id, front in fronts.items() for r in far[id])
                shown = film(play, touch, longest + .6)
                for id, front in fronts.items():
                    came = {}
                    for number, (r, light) in enumerate(zip(far[id], shown[id])):
                        strongest, arrives = max(light), front.arrives(r)
                        if arrives is None:
                            silent += 1
                            if r > front.reach + thick and strongest > 0:
                                wrong.append(f"{pattern} {id} {number}: {r:.0f} mm away, told never, shows {strongest}")
                            continue
                        if strongest < 24:  # of 765: too dark for a half to mean anything
                            silent += 1
                            continue
                        t = next(i for i, v in enumerate(light) if v >= strongest / 2) / RATE
                        came[number] = t
                        early, late = front.arrives(max(0, r - thick)), front.arrives(r + thick)
                        ok = early - .02 <= t and (late is None or t <= late + .02)
                        count += 1
                        key = f"{pattern} x{tempo:g}{' room' if more else ''}"
                        if abs(t - arrives) > abs(worst.get(key, 0)):
                            worst[key] = t - arrives
                        if not ok:
                            wrong.append(f"{key} {id} {number}: {r:.0f} mm, told {arrives:.3f}, half at {t:.3f} s of {strongest}")
                    if len(came) > 1:
                        a, b = min(came, key=far[id].__getitem__), max(came, key=far[id].__getitem__)
                        near, away, seen = far[id][a], far[id][b], came[b] - came[a]
                        wanted = front.arrives(away) - front.arrives(near)
                        least = front.arrives(away - 10) - front.arrives(near) if front.slows else wanted
                        off = max(seen - 1.05 * wanted, .95 * least - seen)
                        if off > apart_worst[0]:
                            apart_worst = off, wanted
                        if off > .01:
                            apart_wrong.append(f"{pattern} x{tempo:g} {id}: {seen:.3f} s, wanted {wanted:.3f}")
    check("every", not wrong and count > 500, f"{count} lights, {silent} told no time or too dark; farthest off "
          f"{', '.join(f'{k} {1000 * v:+.0f} ms' for k, v in worst.items())}; {len(wrong)} wrong {wrong[:6]}")
    check("apart", not apart_wrong, f"at most {1000 * apart_worst[0]:.0f} ms beyond 5 %; {len(apart_wrong)} wrong {apart_wrong[:6]}")


def late():
    data = saved([{"pattern": "ripple", "speed": 1000., "room": 1, "crests": 1, "colors": [0xFFFFFF]}])
    first = []
    for late in (0., .1):
        light = film(player(data, [scene.BLACKWIDOW_V4, BULB], {BULB.id: late}), (0, 0), 2)[BULB.id][0]
        first.append(next(i for i, v in enumerate(light) if v != light[0]) / RATE)
    check("late", first[0] == first[1], f"{first[1]:.3f} s, and {first[0]:.3f} without delay")


def modes():
    data = saved([{"pattern": "ripple", "speed": 1000., "room": 1}])
    looks.add(data, "Fast", [{"pattern": "ripple", "speed": 2000., "room": 1}])
    looks.add(data, "Deaf", [{"pattern": "gradient"}])
    looks.show(data, "Test")
    looks.set_device(data, scene.GOLIATHUS.id, mode="mirror")
    looks.set_device(data, STRIP.id, mode="own", look="Fast")
    looks.set_device(data, BULB.id, mode="own", look="Deaf")
    play = player(data, OWNED)
    told = play.geometry()
    h = play.keys_of(scene.BLACKWIDOW_V4)[FOLLOWED]
    pad = told[scene.GOLIATHUS.id]
    ok = (told[scene.BLACKWIDOW_V4.id]["from"] is None and pad["from"] == (*h, 0.)[:3] and pad["front"][0] == 1000.
          and told[STRIP.id]["front"][0] == 2000. and told[BULB.id]["front"] is None
          and pad["front"][1] == 150)  # no light in the air shows this profile, so "room" doesn't let it go on
    light = film(play, (h[0] + 100, h[1]), 1)[scene.GOLIATHUS.id][0]
    first = next(i for i, v in enumerate(light) if v != light[0]) / RATE
    check("modes", ok and .095 <= first <= .13, f"from {pad['from']} (H is {h}), changes {first:.3f} s after a press 100 mm from H; "
          f"{ {id: t['front'] for id, t in told.items()} }")


def presses():
    ipc._shared, kept = lambda name, size: bytearray(size), ipc._shared
    try:
        sender = ipc.Presses()
        taker = ipc.Presses()
        taker.memory = sender.memory
        for place in ((2, 5),), ((-450.4, 12), True), ((900, -20, 1200.), True), ((900, 0, 20001), True), ((3001, 0), True):
            sender.send(*place)
        taken = taker.take()
    finally:
        ipc._shared = kept
    check("presses", taken == ([(2, 5)], [(-450, 12), (900, -20, 1200)]), f"{taken}")


# With a window. The service is the real one, only what it sends to the devices is not sent

PANEL = Device("t:panel", "Panel", "other", 1750, 50, 1, 1766, tuple(Led(0, i, ((i + .5, 25.),)) for i in range(1766)))
SETS = {"owned": OWNED, "234": [scene.BLACKWIDOW_V4, scene.GOLIATHUS, CHIPS, BULB], "2000": [scene.BLACKWIDOW_V4, scene.GOLIATHUS, CHIPS, BULB, PANEL]}


def serve(which):
    from v4.service import loop

    class Hub:
        fps, devices, workers = 30, SETS[which], ("made up",)

        def __init__(self, _):
            pass
        status = lambda self: (True, "Connected", None)  # noqa: E731
        one_color = lambda self, id: False  # noqa: E731
        lead = lambda self, id: 0.  # noqa: E731
        facts = lambda self: {}  # noqa: E731
        again = lambda self: None  # noqa: E731

        def lights(self):
            return {d.id: {"name": d.name, "kind": d.kind, "by": "check", "state": "", "fps": 30, "map": "", "proof": "", "effect": "", "clock": None,
                           "steady": False, "fed": False, "battery": False} for d in self.devices}
        draw = lambda self, frames, meant: None  # noqa: E731
        dark = lambda self: {}  # noqa: E731
        close = lambda self: None  # noqa: E731
    loop.Hub = Hub
    kept, publish = open(ROOT / "frames.jsonl", "w"), ipc.Live.publish

    def keep(live, frame):
        """All frames, as the window doesn't get to see every one."""
        publish(live, frame)
        if "colors" in frame:
            kept.write(json.dumps([frame["stamp"], frame["colors"]]) + "\n")
            kept.flush()
    ipc.Live.publish = keep
    Player.listen = lambda self, wanted: None
    lock = ipc.single_instance("Controller")  # noqa: F841, so that the window can't start another one
    loop.Service().run()


def opened(which, layers, size=(1440, 900)):
    """The Room page with "Points and waves" on: (window, page, a function from a place in the room to one in the window)."""
    import numpy as np
    import smoke_test as smoke
    import window_check
    assert os.environ["V4_PRIVATE_BUS"] and ipc.RUNTIME.parent.parent == ROOT.parent, "never the user's own service"
    smoke.TMP, smoke.APP = ROOT.parent, ROOT
    data = saved(layers, bulb=(1200, -1400, 1885), angle=0)
    data["desk"]["arrangements"]["My desk"].update(width=1200, depth=900)
    data["rooms"]["rooms"]["R"]["things"][0]["y"] = -2000
    for strip in (STRIP, CHIPS):
        if strip in SETS[which]:
            data["desk"]["arrangements"]["My desk"]["devices"] = [{"id": strip.id, "on": True, **desk.around({"width": 1200, "depth": 900}, strip, 4350)}]
    (smoke.APP / "looks.json").write_text(json.dumps(data))
    window_check.display()
    native.build()  # the service would else compile it first, which is not what is timed here
    smoke.spawn(sys.executable, smoke.APP / "tests/points_check.py", "serve", which)
    live = ipc.Live()
    assert smoke.wait(live.read, 10), "the service shows nothing"
    w = window_check.Window(size)
    assert w.spin(8, lambda: w.bridge.scene_now and w.bridge.frame)
    w.click("Room", seconds=1.5)

    def items(item):
        for child in item.childItems():
            yield child
            yield from items(child)
    page = next(i for i in items(w.view.contentItem()) if i.metaObject().className().startswith("RoomPage"))
    wide = w.view.width() - 276 - 316

    def top():
        """Where the picture begins: 60 below the top of the page, which itself is lower while a notice is shown above it."""
        return 60 + page.mapToScene(w.core.QPointF(0, 0)).y()

    def seen(place):
        yaw, tilt = (math.radians(page.property(name)) for name in ("yaw", "tilt"))
        high = w.view.height() - top()
        right = np.array([math.cos(yaw), -math.sin(yaw), 0])
        back = np.array([math.sin(yaw) * math.cos(tilt), math.cos(yaw) * math.cos(tilt), math.sin(tilt)])
        middle = page.property("middle")
        way = np.array(place, float) - (np.array([middle.x(), middle.y(), middle.z()]) + back * page.property("away"))
        k, far = high / 2 / math.tan(math.radians(20)), -way @ back
        return 276 + wide / 2 + way @ right * k / far, top() + high / 2 - way @ np.cross(right, back) * k / far
    w.click("Points and waves", seconds=1)
    return w, page, seen


def window():
    from base64 import b64decode
    import numpy as np
    w, page, seen = opened("owned", [{"pattern": "water", "speed": 500.}])
    nodes = w.view.rootContext().contextProperty("N")
    corners = np.frombuffer(nodes.mesh.vertexData().data(), "f4").reshape(-1, 14)[::4]  # one corner of each node
    devices = [scene.pieces(device) for device in OWNED]  # as the service does: a light for each of the 87 places of the strip
    spots, first, off = room.spots(w.bridge.store.data, devices), w.bridge.first, []
    for device in devices:
        for i, points in enumerate(spots[device.id].points):
            at = corners[corners[:, 8] == first[device.id] + i]
            assert len(at) == len(points), device.name
            off += [min(math.hypot(node[0] - x, node[2] - y) for node in at) for x, y, _ in points]
    count = sum(len(device.leds) for device in devices)
    check("nodes", nodes.on and nodes.nodes == count == 320 and max(off) < 1 and len(corners) == len(off)
          and set(nodes.told["devices"]) == {device.id for device in devices}, f"{nodes.nodes} of {count} lights at {len(off)} places and no others, at most {max(off):.2f} mm beside those in the room")
    w.shot("points")

    touch = (-420., 330., 0.)  # on the bare desk
    place = touch[0], touch[1] - 2000, 740
    shown = []
    w.bridge.ticked.connect(lambda: w.bridge.frame and (not shown or shown[-1][0] != w.bridge.frame["stamp"]) and shown.append(
        (w.bridge.frame["stamp"], [(v.x(), v.y(), v.z(), v.w()) for v in nodes.fronts])))
    x, y = seen(place)
    w.test.mouseMove(w.view, w.core.QPoint(round(x), round(y)))
    w.spin(.1)
    w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(round(x), round(y)))
    w.spin(.8)
    w.shot("points-wave")
    w.spin(.7)
    w.shot("points-later")
    w.spin(3.5)
    (point, at), tags = nodes.touch, {tag["id"]: tag for tag in nodes.labels}
    check("click", math.dist(point, touch) < 10, f"the wave starts at {point}, clicked at {touch}")
    wrong, said = [], []
    frames = [json.loads(line) for line in open(ROOT / "frames.jsonl") if line.endswith("\n")]
    frames = [(stamp, colors) for stamp, colors in frames if stamp >= at]
    for device in devices:
        tag = tags[device.id]
        by_hand = [min(math.dist((point[0], point[1] - 2000, 740), (a, b, 740 if spots[device.id].flat else c)) for a, b, c in where) for where in spots[device.id].points]
        if device is scene.GOLIATHUS:  # one light along the whole rim, a box of this size: to its nearest side or corner
            _, place = desk.places(w.bridge.store.data["desk"], devices)[device.id]
            x, y = abs(point[0] - place.x) - device.width / 2, abs(point[1] - place.y) - device.height / 2
            by_hand = [-max(x, y) if max(x, y) < 0 else math.hypot(max(0, x), max(0, y))]
        far = min(by_hand)
        near = by_hand.index(far)
        led = device.leds[near]
        light = [sum(b64decode(colors[device.id])[3 * (led.row * device.columns + led.column):][:3]) for _, colors in frames]
        strongest = next((v for v, after in zip(light, light[1:]) if v > 30 and after < v), 0)
        half = next((stamp for (stamp, _), v in zip(frames, light) if v >= strongest / 2), 0) - at if strongest else math.inf
        said.append(f"{device.name} {tag['far']:.0f} mm {tag['time']:.2f} s, seen {half:.2f}")
        if abs(tag["far"] - far) > 5 or abs(tag["time"] - far / 500) > .01 or abs(half - tag["time"]) > .1:
            wrong.append(f"{device.name}: by hand {far:.1f} mm")
    check("window", not wrong, f"{'; '.join(said)}; {wrong}")
    fronts = [(stamp - at, front) for stamp, fronts in shown for front in fronts if front[3] > 0]
    off = [abs(front[3] - 500 * age) for age, front in fronts]
    beside = [math.dist((front[0], front[2], front[1]), (point[0], point[1] - 2000, 740)) for _, front in fronts]
    check("front", len(off) > 20 and max(off) < 25 and max(beside) < 1, f"{len(off)} pictures, at most {max(off or [0]):.1f} mm from 500 mm/s x age")

    x, y = seen((900, -2999, 1500))  # on the wall behind the desk
    w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(round(x), round(y)))
    w.spin(1)
    out = nodes._out(nodes.touch[0])
    check("wall", math.dist(out, (900, -3000, 1500)) < 15, f"a click on the wall starts one at {[round(v) for v in out]}")
    w.shot("points-wall")

    line = nodes.strips[0]
    whole = [p for (p,) in spots[STRIP.id].points]
    says = tags[STRIP.id]["more"]
    names = [name for name, *_ in w.controls()]
    parts = [(np.array(p["a"]), np.array(p["b"])) for p in line["pieces"]]
    beside = max(min(np.linalg.norm(p - a - (b - a) * np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)) for a, b in parts) for p in whole)
    chain = all(np.array_equal(a[1], b[0]) for a, b in zip(parts, parts[1:])) and np.array_equal(parts[0][0], line["start"]) and np.array_equal(parts[-1][1], line["end"])
    ok = beside < 2 and chain and math.dist(line["start"], whole[0]) < 1 and math.dist(line["end"], whole[-1]) < 1 and len(whole) == 87
    check("strip", ok and says == "87 pieces, lit as one" and tags[scene.GOLIATHUS.id]["more"].startswith("one light, ") and "Start of Strip" in names and "End of Strip" in names,
          f"starts at {[round(v) for v in line['start']]}, ends at {[round(v) for v in line['end']]}, {len(parts)} straight pieces at most {beside:.1f} mm beside its places, says {says!r}")
    w.click("Points and waves", seconds=.5)
    w.shot("points-off")
    w.quiet()


def timing(which):
    import gc
    import numpy as np
    w, page, seen = opened(which, [{"pattern": "water", "speed": 300.}])
    gc.collect(), gc.freeze()  # as v4/window/app.py does
    nodes, x, y = w.view.rootContext().contextProperty("N"), *seen((-420, -1670, 740))
    took, worked = [], []  # ms on the clock, and of the processor: the rest is waiting for other programs
    begin = time.monotonic()
    while time.monotonic() < begin + 6:
        if len(took) % 60 == 0:
            w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(round(x), round(y)))
            w.app.processEvents()
        start, own = time.perf_counter(), time.thread_time()
        w.bridge.tick()
        took.append(1000 * (time.perf_counter() - start)), worked.append(1000 * (time.thread_time() - own))
        w.app.processEvents()
        time.sleep(max(0, .033 - (time.perf_counter() - start)))
    w.shot(f"points-{which}")
    if os.environ.get("V4_PROFILE"):
        import cProfile
        import pstats
        for on in (True, False):
            nodes.show(on)
            w.spin(.5)
            w.test.mouseClick(w.view, w.core.Qt.LeftButton, w.core.Qt.NoModifier, w.core.QPoint(round(x), round(y)))
            seen_ = cProfile.Profile()
            for _ in range(60):
                seen_.enable()
                w.bridge.tick()
                seen_.disable()
                w.app.processEvents()
            print("ON" if on else "OFF")
            pstats.Stats(seen_).sort_stats("tottime").print_stats(14)
    check(f"time {which}", np.median(took) <= 8 and np.percentile(took, 95) <= 8,
          f"{nodes.nodes} nodes: {np.median(took):.1f} ms, 95 of 100 within {np.percentile(took, 95):.1f}, {len(took)} pictures; without waiting {np.median(worked):.1f} and {np.percentile(worked, 95):.1f}; load {os.getloadavg()[0]:.0f}")
    w.quiet()


def time_234():
    timing("234")


def time_2000():
    timing("2000")


PARTS = [hand, every, late, modes, presses]
SHOWN = window, time_234, time_2000

if __name__ == "__main__":
    asked = sys.argv[1:]
    if asked[:1] == ["serve"]:
        serve(asked[1])
    elif asked[:1] == ["inside"]:  # in the copy of the app that smoke_test.section() made, with folders of its own
        import smoke_test
        try:
            globals()[asked[1]]()
        finally:
            for process in reversed(smoke_test.processes):
                process.terminate()
        sys.stdout.flush()
        os._exit(not smoke_test.results or not all(smoke_test.results) or bool(failed))  # now, as Qt would call the display that is gone an error
    elif os.environ.get("V4_PRIVATE_BUS"):
        import smoke_test
        # Nothing of the app that was imported above may be used here: it knows the folders of the user's own service.
        setattr(smoke_test, asked[0], lambda: smoke_test.results.append(
            not smoke_test.subprocess.run([sys.executable, smoke_test.APP / "tests/points_check.py", "inside", asked[0]]).returncode))
        smoke_test.section(asked[0])
    else:
        import smoke_test
        for part in PARTS:
            if not asked or part.__name__ in asked:
                part()
        for name in [part.__name__ for part in SHOWN if not asked or part.__name__ in asked]:
            if sys.platform == "win32":
                print(f"SKIP  {name}: needs a private D-Bus and X display, as Linux has them")
                continue
            with smoke_test.sections(__file__, [name]) as running:  # one after the other, for the times
                _, process = next(iter(running))
                print(process.communicate(timeout=100)[0], end="", flush=True)
            failed.extend([name] if process.returncode else [])
        print("Points check:", "FAIL in " + ", ".join(failed) if failed else "PASS")
        sys.exit(bool(failed))
