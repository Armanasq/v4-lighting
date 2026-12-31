#!/usr/bin/env python3
"""Check of strips that do not lie in one piece at one height: on the upright edge of the desk and below it, behind a monitor, and in several
segments (v4/core/desk.py, segments.py, room.py). No window, no device. About 10 seconds.

    python3 tests/laying_check.py [name ...]

Pass criteria, written before the first run. Expected values are worked out by hand, never by the app. Within .02 mm where nothing else is said.
The desk is 1200 x 600 with a top of 25 mm, 740 high in the room. The strip is 10 mm wide and 4350 long with 87 lights, so light i is 25 + 50 i mm
from its start. z is measured from the top of the desk.
  same      500 strips in one piece, with bends, set ends and what hangs, and 1000 along an edge, come out as before there were surfaces, to a millionth
            of a mm (a digest that the code of commit 8afb2db gave, rounded since 31 December 2026, as Windows has other last digits)
  desk      the user's desk: on the upright edge behind, below the desk on the other three sides. The line runs at y = -305 behind (5 outside), and 35 inside
            the others, x = 565, y = 265 and x = -565, so its sides are 1130, 570, 1130 and 570, 3400 around. Behind it is in the middle of the
            edge, z = -12.5, and shines back; below it hangs 20 under the top, z = -45, and shines down. Clockwise from the back left corner:
            light 0 (-540, -305), 22 (560, -305), 23 (565, -260), 33 (565, 240), 34 (540, 265), 56 (-560, 265), 57 (-565, 220), 67 (-565, -280), and
            68 begins its second round at (-540, -305) on the back edge again. The other way: 0 (-565, -280), 11 (-560, 265), 34 (565, 240), 45 (560, -305)
            and that one is behind. With its end at the same corner and the rest hanging, lights 68 to 86 are all at (-565, -305), 45 below
  ends      there, "mm" are those of a tape along the desk: a start 100 mm from the back left corner is at x = -500, a strip of 1000 mm from there ends at
            x = 500, 1100 from the back left corner, so 100 before the back right one. Taking the side off its edge gives the strip below the desk of before,
            whose empty "faces" say that its user said so
  user      the user's strip behind a monitor of 27 inches: 60 LEDs a metre, each with a chip of its own, and as seen from the front it starts at the bottom right,
            goes up, left, down, and right to its start. The picture is 597 x 336 mm with its lower edge 110 above the desk, the strip 20 inside its edges and
            200 behind the middle of the desk: x = +-278.5, z = 130 to 426, so 296 up, 557 left, 296 down, 557 right: 1706 around. 102 LEDs are
            1700 mm, 16.67 apart: LED 0 (278.5, 138.33), 17 (278.5, 421.67), 18 (266.17, 426), 51 (-278.5, 420.67), 101 (264.17, 130), all at y = -200, and
            they shine back. The way is 6 mm longer than the strip, whose end is at (272.5, 130). Typed as 1800 mm with 108 LEDs it is 94 too long: LED 102 (1708.3
            mm) and all after it are at the end of the way, (278.5, 130)
  monitor   the same screen, three sides from the bottom left clockwise, 1149 mm. With 30 lights they are 38.3 apart: 0 at (-278.5, 149.15), 7 at 417.25, 8 at
            (-248.95, 426), 15 at (19.15, 426), 22 at (278.5, 417.25), 29 at 149.15. Turned by 90 at (100, 50) its left side is at (100, -228.5) and it shines right.
            27 inches are 597.7 x 336.2 mm (16:9, as the sheet of such a monitor says)
  room      the monitor of the room, 610 x 350 with 45 mm of thickness, 150 behind the middle of the desk: the strip is on its back, y = -177.5 and z = 110
            to 460, and 740 more in the room. Moved by 100, the strip moves by 100, also when the desk is turned; moved by hand it stays and is on its own
  segments  below the back edge 1100 mm from left to right, on the right side 500 mm from front to back, and on the left side 500 mm the other way than it was
            drawn, with 42 lights: 22, 10 and 10, 50 apart. 0 (-525, -265, -45), 11 (25, -265, -45), 21 (525, -265, -45), 22 (605, 225, -12.5), 27 (605, -25),
            31 (605, -225), 32 (-605, 225, -12.5), 37 (-605, -25), 41 (-605, -225), and they shine down, right and left
  angle     from (0, 0) to (300, 300) with 6 lights: light k at 25 + 50 k in x and y. From the top of the desk 600 down: at z = -50, -150 ... -550
  gap       300 mm, 200 mm of cable, 300 mm, with 12 lights: x = 25, 75 ... 275, then 525 ... 775
  counts    each light is on exactly one segment. Said by the user, 22 and 10 of 42 with a third that says nothing: it gets 10. 30 and 10: two are too many for them
            and lie at the end of the last; 30 and 20: the last eight of the second do not exist. 20 on each metre of 500 mm are 10
  split     a strip in one piece turned into segments at its corners leaves each light where it was, within .05, with bends, below the desk and with a side on its edge
  wave      a ripple of 1000 mm/s from the middle of the desk's top: every light of the desk strip (22 is 637.8 mm away), of the one behind the monitor (18: 540.7)
            and of the segments changes first in the picture that its distance says, with 200 a second: from one before to .013 s and two pictures after,
            as points_check.py has it. With and without a room
  light     in the room no emitter has lights that shine different ways, each light is in exactly one, and the lumens add up to those of the strip
  wall      70 mm to a white wall, 0xFFFFFF, where nobody said, also in a file without the two. 80 mm and 0xC8B496 are kept. A distance of 0, below it, over
            1000, None, text or NaN is 70 again, and a color of -1, 0x1000000, text, a list or True is white, and both are told as a problem
  length    how long a strip is and how many lights it has is said about the strip, never about its place. One of 1500 mm goes around the desk, below it, behind
            a monitor whose way is 1706, in two segments of 1000, to each ready-made place and to one of the user's own that was saved from a strip of 4350, in
            200 random orders: it is 1500 after each, and fits() says by how much the way is longer: 206 behind the monitor, 500 in the segments. One whose length
            nobody said has none anywhere, and its lights are spread over the way. (Up to commit bee98968 it went behind a monitor and lost its length there,
            and was as long as its segments)
  past      a strip 150 mm from a wall of 0xC8B496, 46 inside the edges of a monitor of 34 inches, three sides from the top left, clockwise, that goes to the ceiling
            200 below it from the front left corner, and then below the desk with its start 300 from the front right corner the other way: what it said about
            each place is there after saving and reading, and laid there again it says the same. The wall stays 150 and 0xC8B496 at each of them. Damaged, what is
            kept of a place is left out and told as a problem, and the strip stays
  damaged   what is saved passes through JSON and cleaning unchanged. 300 kinds of damage never raise, what comes out is clean, and the good strip beside it stays. A
            file with such a strip has version 2, which version 0.1.0 shows and refuses to save, and version 1 again without it
"""
import copy
import dataclasses
import hashlib
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
sys.dont_write_bytecode = True
from v4.core import convert, desk, looks, places, room, scene, segments, settings  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402

ONLY, bad = sys.argv[1:], []
SAME = "93434b2aff6b4b28"


def check(name, wrong, said=""):
    """`wrong` is empty if all is well."""
    print(f"{'FAIL' if wrong else 'PASS'}  {name:9} {str(wrong)[:600] if wrong else said}", flush=True)
    bad.extend([name] if wrong else [])


def strip(count, length, id="t:strip"):
    return Device(id, "Strip", "strip", length, 10., 1, count, tuple(Led(0, i, (((i + .5) * length / count, 5.),)) for i in range(count)))


STRIP, NOW = strip(87, 4350), {"width": 1200, "depth": 600, "devices": []}
USER = strip(102, 1700, "t:screen")


def looks_with(*entries, things=None, width=1200, depth=600, at=(0, -1300), angle=0):
    """All of looks.json with these strips on the desk, and with a room if there are `things`."""
    data = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    data["desk"] = {"unit": "cm", "snap": True, "current": "A", "arrangements": {"A": {"width": width, "depth": depth, "devices": list(entries)}}}
    if things is not None:
        board = {"id": "desk", "kind": "desk", "desk": "A", "x": at[0], "y": at[1], "angle": angle, "size": [width, depth, 740]}
        data["rooms"] = {"current": "R", "rooms": {"R": {"width": 6000, "depth": 6000, "height": 2500, "things": [board, *things]}}}
    data, problems = looks.clean(data)
    assert not problems, problems
    return data


def where(data, device):
    """[(x, y, z)] of the lights as the engine gets them, from the middle of the desk's top."""
    return [light[0][:3] for light in room.lifted(data, [device])[device.id]]


def off(found, hand, by=.02):
    """What is not where it was worked out."""
    return {i: (tuple(round(v, 2) for v in found[i]), at) for i, at in hand.items() if any(abs(p - q) > by for p, q in zip(found[i], at))}


def tidy(thing):
    """Each number to a millionth of a mm: what comes after that is not the same in the C libraries of Linux and Windows."""
    if isinstance(thing, float):
        return round(thing, 6) + 0.
    if dataclasses.is_dataclass(thing):
        thing = dataclasses.asdict(thing)
    if isinstance(thing, dict):
        return {key: tidy(value) for key, value in thing.items()}
    return type(thing)(map(tidy, thing)) if type(thing) in (list, tuple) else thing


def same():
    dice, said = random.Random(5), hashlib.sha256()
    for _ in range(500):
        count, width = dice.choice((1, 42, 87)), dice.uniform(300, 8000)
        points = [((i + .5) * width / 87, 5.) for i in range(87)]
        leds = (Led(0, 0, tuple(points)),) if count == 1 else tuple(Led(0, i, ((width * (i + .5) / count, 5.),)) for i in range(count))
        entry = {"id": "t:strip", "x": 0, "y": 0, "angle": 0, "on": True, "length": round(dice.uniform(300, 8000), 2),
                 "bends": [round(dice.uniform(-6000, 6000), 2) for _ in range(dice.randrange(6))]}
        if dice.random() < .3:
            entry.update(laid=round(dice.uniform(100, 8000), 2), hangs=dice.random() < .5)
        device = Device("t:strip", "Strip", "strip", width, 10., 1, count, leds)
        said.update(repr(tidy(desk.strip(device, entry))).encode())
        now = {"width": round(dice.uniform(300, 5000), 2), "depth": round(dice.uniform(200, 3000), 2), "devices": []}
        for what in ("desk", "under"):
            laid = {"id": "t:strip", "on": True, "length": entry["length"], **desk.along(now, device, entry["length"], what)}
            desk.set_start(now, device, laid, [dice.choice(desk.CORNERS), round(dice.uniform(-900, 900), 2)])
            if dice.random() < .5:
                desk.set_end(now, device, laid, [dice.choice(desk.CORNERS), round(dice.uniform(-900, 900), 2)])
            if dice.random() < .5:
                desk.turn_round(now, device, laid)
            said.update(repr(tidy((laid, {k: v for k, v in desk.ends(now, device, laid).items() if k != "faces"}, desk.way(now, device, laid)))).encode())
    found = said.hexdigest()[:16]
    check("same", found if found != SAME else "", "1500 strips, " + found)


def behind(length=4350, clockwise=True, start=("back left", 0), device=STRIP, faces=("back",)):
    """The user's desk strip."""
    entry = {"id": device.id, "on": True, "length": length, **desk.along(NOW, device, length, "under")}
    desk.set_faces(NOW, device, entry, faces)
    if not clockwise:
        desk.turn_round(NOW, device, entry)
    desk.set_start(NOW, device, entry, list(start))
    return entry


def ways(device, entry):
    return [aim for aim, _ in desk.raised(device, entry)]


def desk_():
    up, low = -12.5, -45
    entry = behind()
    found = where(looks_with(entry), STRIP)
    wrong = off(found, {0: (-540, -305, up), 22: (560, -305, up), 23: (565, -260, low), 33: (565, 240, low), 34: (540, 265, low), 56: (-560, 265, low), 57: (-565, 220, low),
                        67: (-565, -280, low), 68: (-540, -305, up)})
    aims = ways(STRIP, entry)
    wrong.update({} if aims == ["back"] * 23 + ["down"] * 45 + ["back"] * 19 else {"aims": aims})
    other = behind(clockwise=False)
    wrong.update(off(where(looks_with(other), STRIP), {0: (-565, -280, low), 11: (-560, 265, low), 34: (565, 240, low), 45: (560, -305, up)}))
    wrong.update({} if ways(STRIP, other)[44:46] == ["down", "back"] else {"other": ways(STRIP, other)})
    desk.set_end(NOW, STRIP, entry, ["back left", 0])
    entry["hangs"] = True
    hung = where(looks_with(entry), STRIP)
    wrong.update(off(hung, {0: (-540, -305, up), 67: (-565, -280, low), **{i: (-565, -305, low) for i in range(68, 87)}}))
    high = [light[0] for light in room.spots(looks_with(behind(), things=[]), [STRIP])[STRIP.id].points]
    wrong.update(off(high, {0: (-540, -1605, 727.5), 23: (565, -1560, 695)}))
    check("desk", wrong, "87 lights around, both ways, hanging, and in the room at 727.5 and 695 mm")


def ends():
    one, wrong = strip(20, 1000), []
    entry = behind(1000, start=("back left", 100), device=one)
    said = desk.ends(NOW, one, entry)
    wrong += [] if (said["start"]["x"], said["end"]["x"], said["end"]["corner"], said["end"]["mm"], said["edge"], said["faces"]) == (-500, 500, "back right", -100, "under", ["back"]) else [said]
    wrong += [] if (said["start"]["y"], said["end"]["y"]) == (-305, -305) else [said]
    desk.set_faces(NOW, one, entry, [])
    plain = {"id": one.id, "on": True, "length": 1000, **desk.along(NOW, one, 1000, "under")}
    desk.set_start(NOW, one, plain, ["back left", 100])
    wrong += [] if entry == {**plain, "run": {**plain["run"], "faces": []}} else [entry, plain]
    check("ends", wrong, "100 to 1100 mm along the back edge")


def screen(device, **more):
    return {"id": device.id, "on": True, **desk.behind_screen(NOW, device, size=(597, 336), y=-200, **more)}


def user():
    y, entry = -200, screen(USER, length=1700)
    wrong = off(where(looks_with(entry), USER), {0: (278.5, y, 138.33), 17: (278.5, y, 421.67), 18: (266.17, y, 426), 51: (-278.5, y, 420.67), 101: (264.17, y, 130)})
    wrong.update({} if set(ways(USER, entry)) == {"back"} else {"aims": ways(USER, entry)})
    said = desk.around_screen(entry)
    wrong.update({} if said == {"way": 1706, "off": 6, "end": (272.5, 130)} else {"said": said})
    more = strip(108, 1800)
    entry = screen(more, length=1800)
    wrong.update(off(where(looks_with(entry), more), {0: (278.5, y, 138.33), 102: (278.5, y, 130), 107: (278.5, y, 130)}))
    said = desk.around_screen(entry)
    wrong.update({} if said == {"way": 1706, "off": -94, "end": (278.5, 130)} else {"longer": said})
    check("user", wrong, "from the bottom right up, left, down and right, 102 LEDs, 6 mm short of a round")


def monitor():
    thirty, y, usual = strip(30, 1149), -200, {"corner": "bottom left", "clockwise": True, "sides": 3}
    entry = screen(thirty, **usual)
    wrong = off(where(looks_with(entry), thirty), {0: (-278.5, y, 149.15), 7: (-278.5, y, 417.25), 8: (-248.95, y, 426), 15: (19.15, y, 426), 22: (278.5, y, 417.25), 29: (278.5, y, 149.15)})
    turned = {**screen(thirty, **usual), "x": 100, "y": 50, "angle": 90}
    wrong.update(off(where(looks_with(turned), thirty), {0: (100, -228.5, 149.15)}))
    aim = room.spots(looks_with(turned, things=[]), [thirty])[thirty.id].aims[0]
    wrong.update({} if math.dist(aim, (1, 0, 0)) < 1e-6 else {"turned": aim})
    size = desk.behind_screen(NOW, thirty)["screen"]["size"]
    wrong.update({} if math.dist(size, (597.7, 336.2)) < .1 else {"27 inches": size})
    check("monitor", wrong, "three sides, turned, and 27 inches")


def room_():
    thirty, wrong = strip(30, 1190), {}
    stands, low = {"id": "m", "kind": "monitor", "name": "Screen", "on": "desk", "x": 0, "y": -150, "z": 0}, 130 + 1190 / 60
    for angle in (0, 90):
        data = looks_with(things=[stands], angle=angle)
        one, = room.screens(data)
        wrong.update({} if one == {"on": "m", "name": "Screen", "size": [610, 350], "x": 0, "y": -177.5, "z": 110, "angle": 0} else {"screen": one})
        entry = {"id": thirty.id, "on": True, **desk.behind_screen(NOW, thirty, **{key: value for key, value in one.items() if key != "name"}, corner="bottom left", clockwise=True, sides=3)}
        data = looks_with(entry, things=[stands], angle=angle)
        # 610 - 40 wide and 350 - 40 high: 310 up, 570 across, 310 down, 1190 for 30 lights
        wrong.update(off(where(data, thirty), {0: (-285, -177.5, low), 29: (285, -177.5, low)}))
        high = room.spots(data, [thirty])[thirty.id].points[0][0][2]
        wrong.update({} if abs(high - 740 - low) < .02 else {"high": high})
        data["rooms"]["rooms"]["R"]["things"][1]["x"] = 100
        data = looks.clean(data)[0]
        wrong.update(off(where(data, thirty), {0: (-185, -177.5, low)}))
        data["desk"]["arrangements"]["A"]["devices"][0]["x"] = 300
        data = looks.clean(data)[0]
        data["rooms"]["rooms"]["R"]["things"][1]["x"] = 0
        data = looks.clean(data)[0]
        wrong.update(off(where(data, thirty), {0: (15, -177.5, low)}))
        wrong.update({"on": "still"} if "on" in data["desk"]["arrangements"]["A"]["devices"][0]["screen"] else {})
    check("room", wrong, "on the back of the monitor, follows it, and lets go when it is moved by hand")


def in_segments(device, *parts, **more):
    entry = {"id": device.id, "x": 0, "y": 0, "angle": 0, "on": True, **more}
    desk.part(entry, list(parts))
    return entry


UNDER = {"points": [[-550, -265], [550, -265]], "on": "under"}
RIGHT = {"points": [[605, 250], [605, -250]], "on": "right"}
LEFT = {"points": [[-605, 250], [-605, -250]], "on": "left"}
HAND = {0: (-525, -265, -45), 11: (25, -265, -45), 21: (525, -265, -45), 22: (605, 225, -12.5), 27: (605, -25, -12.5), 31: (605, -225, -12.5),
        32: (-605, 225, -12.5), 37: (-605, -25, -12.5), 41: (-605, -225, -12.5)}


def segments_():
    wrong, one = {}, strip(42, 2100)
    for angle in (0, 30):  # the angle that the whole strip had before changes nothing
        entry = in_segments(one, UNDER, RIGHT, LEFT, angle=angle)
        wrong.update(off(where(looks_with(entry), one), HAND))
        wrong.update({} if ways(one, entry) == ["down"] * 22 + ["right"] * 10 + ["left"] * 10 and "length" not in entry and abs(desk.fits(entry)["way"] - 2100) < .05 and entry["angle"] == angle else {"aims": (ways(one, entry), entry)})
    wrong.update({} if segments.numbers(one, entry["segments"]) == [(0, 22), (22, 32), (32, 42)] else {"numbers": segments.numbers(one, entry["segments"])})
    entry = {**in_segments(one, UNDER, RIGHT, LEFT), "angle": 90}  # turned as a whole: around the middle of the box, which is (0, -7.5)
    wrong.update(off(where(looks_with(entry), one), {0: (257.5, -532.5, -45)}))
    check("segments", wrong, "22, 10 and 10 lights on three sides of the desk")


def angle():
    six, wrong = strip(6, 424.26), {}
    data = looks_with(in_segments(six, {"points": [[0, 0], [300, 300]], "on": "top"}))
    found, place = desk.places(data["desk"], [six])[six.id]
    wrong.update(off([points[0] for _, points in scene.on_desk(found, place)], {k: (25 + 50 * k,) * 2 for k in range(6)}))
    wrong.update({"lifted": "it lies flat"} if room.lifted(data, [six]) else {})
    down = looks_with(in_segments(six, {"points": [[500, 0, 0], [500, 0, -600]], "on": "free", "aim": "all"}))
    wrong.update(off(where(down, six), {k: (500, 0, -50 - 100 * k) for k in range(6)}))
    check("angle", wrong, "45 degrees, and straight down")


def gap():
    one = strip(12, 600)
    data = looks_with(in_segments(one, {"points": [[0, 0], [300, 0]], "on": "top"}, {"points": [[500, 0], [800, 0]], "on": "top"}))
    found, place = desk.places(data["desk"], [one])[one.id]
    points = [points[0] for _, points in scene.on_desk(found, place)]
    check("gap", off(points, {i: (x, 0) for i, x in enumerate([25, 75, 125, 175, 225, 275, 525, 575, 625, 675, 725, 775])}), "no light on the cable")


def counts():
    wrong, one = {}, strip(42, 2100)

    def numbers(*lights):
        entry = in_segments(one, *({**part, **more} for part, more in zip((UNDER, RIGHT, LEFT), lights)))
        found = segments.numbers(one, entry["segments"])
        return [b - a for a, b in found], sum(b - a for a, b in found), segments.bounds(one, entry["segments"])[-1], where(looks_with(entry), one)
    found = numbers({"lights": 22}, {"lights": 10}, {})
    wrong.update({} if found[:3] == ([22, 10, 10], 42, 42) else {"rest": found[:3]})
    found = numbers({"lights": 30}, {"lights": 10})
    wrong.update({} if found[:3] == ([30, 10], 40, 40) else {"few": found[:3]})
    wrong.update(off(found[3], {0: (-550 + 1100 / 60, -265, -45), 40: (605, -250, -12.5), 41: (605, -250, -12.5)}))
    found = numbers({"lights": 30}, {"lights": 20})
    wrong.update({} if found[:3] == ([30, 12], 42, 50) else {"many": found[:3]})
    wrong.update(off(found[3], {30: (605, 237.5, -12.5), 41: (605, -37.5, -12.5)}))  # 25 apart
    found = numbers({}, {"density": 20}, {"density": 20})
    wrong.update({} if found[0] == [22, 10, 10] else {"density": found[0]})
    single = Device("t:strip", "Strip", "strip", 2100, 10., 1, 1, (Led(0, 0, tuple((25. + 50 * i, 5.) for i in range(42))),))  # one color for all of it: its points lie as the lights would
    light, = room.lifted(looks_with(in_segments(single, UNDER, RIGHT, LEFT)), [single])[single.id]
    wrong.update(off([point[:3] for point in light], HAND))
    pieces = scene.pieces(single)
    wrong.update(off(where(looks_with(in_segments(pieces, {**UNDER, "lights": 110}, {**RIGHT, "lights": 50}, {**LEFT, "lights": 50})), pieces), HAND))
    dice = random.Random(3)
    for _ in range(300):
        parts = [{"points": [[dice.uniform(-600, 600) for _ in range(size)] for size in [dice.choice((2, 2, 3))] for _ in range(dice.randint(2, 6))], "on": dice.choice(segments.SURFACES),
                  **dice.choice(({}, {}, {"lights": dice.randrange(60)}, {"density": dice.uniform(1, 100)}))} for _ in range(dice.randint(1, 8))]
        ranges = segments.numbers(one, parts)
        listed = [n for a, b in ranges for n in range(a, b)]
        if listed != list(range(len(listed))) or len(listed) > 42 or len(segments.lights(one, parts)) != 42:
            wrong["random"] = ranges
    check("counts", wrong, "each light on one segment, for 300 more at random")


def split():
    wrong, dice = {}, random.Random(4)
    for number in range(200):
        entry = {"id": STRIP.id, "x": 40, "y": 10, "angle": dice.choice((0, 30, 90)), "on": True, "length": 2000, "bends": [round(dice.uniform(100, 1900) * dice.choice((1, -1)), 2) for _ in range(3)]}
        if number % 4:
            entry = behind(start=(dice.choice(desk.CORNERS), dice.randint(0, 500)), clockwise=dice.random() < .5, length=dice.randint(1000, 3000), faces=("back",) if number % 4 == 1 else ())
        if number % 4 == 3:
            entry = {"id": STRIP.id, "on": True, "length": 3000, **desk.along(NOW, STRIP, 3000, "desk")}

        def lies(entry):
            shape, place = desk.shaped(STRIP, entry), scene.Place(entry["x"], entry["y"], entry["angle"])
            return [points[0] for _, points in scene.on_desk(shape, place)], [aim for aim, _ in desk.raised(STRIP, entry) or ()]
        before, aims = lies(entry)
        desk.part(entry, desk.parted(NOW, STRIP, entry))
        after, then = lies(entry)
        wrong.update(off(after, dict(enumerate(before)), .05))
        wrong.update({"aims": (aims, then)} if aims and aims != then else {})
    check("split", wrong, "200 strips lie as before")


def wave():
    from points_check import RATE, film, player
    one, wrong, worst, count = strip(42, 2100, "t:parts"), {}, 0, 0
    hands = {STRIP.id: {0: (-540, -305, -12.5), 22: (560, -305, -12.5), 23: (565, -260, -45), 33: (565, 240, -45), 56: (-560, 265, -45), 67: (-565, -280, -45)},
             USER.id: {0: (278.5, -200, 138.33), 17: (278.5, -200, 421.67), 18: (266.17, -200, 426), 51: (-278.5, -200, 420.67), 101: (264.17, -200, 130)}, one.id: HAND}
    by_hand = math.hypot(560, 305, 12.5), math.hypot(266.17, 200, 426)
    wrong.update({} if abs(by_hand[0] - 637.8) < .05 and abs(by_hand[1] - 540.7) < .05 else {"hand": by_hand})
    for things in (None, []):
        data = looks_with(behind(), screen(USER, length=1700), in_segments(one, UNDER, RIGHT, LEFT), things=things)
        looks.add(data, "Test", [{"pattern": "ripple", "speed": 1000., "room": 1, "crests": 1, "colors": [0xFFFFFF]}])
        looks.show(data, "Test")
        play = player(data, [scene.BLACKWIDOW_V4, STRIP, USER, one])
        for id, seen in film(play, (0, 0), 1).items():
            for i, place in hands.get(id, {}).items():
                late = next(n for n, v in enumerate(seen[i]) if v != seen[i][0]) / RATE - math.hypot(*place) / 1000
                worst, count = max(worst, late, key=abs), count + 1
                if not -1 / RATE <= late <= .013 + 2 / RATE:
                    wrong[id, i, things is None] = late
        play.close()
    check("wave", wrong, f"{count} lights with and without a room, the farthest off by {worst * 1000:.1f} ms")


def light():
    one, wrong = strip(42, 2100, "t:parts"), {}
    data = looks_with(behind(), screen(USER, length=1700), in_segments(one, UNDER, RIGHT, LEFT), things=[])
    devices = [STRIP, USER, one]
    spots, emitters = room.spots(data, devices), room.emitters(data, devices)
    for device in devices:
        own = [e for e in emitters if e.device == device.id]
        aims = spots[device.id].aims
        if sorted(i for e in own for i in e.lights) != list(range(len(device.leds))) or abs(sum(e.lumens for e in own) - spots[device.id].lumens) > .01 \
                or any(aims[i] != e.aim for e in own for i in e.lights):
            wrong[device.id] = own[:2]
    check("light", wrong, f"{len(emitters)} emitters for 231 lights")


def wall():
    entry, wrong = {"id": "t:screen", "x": 0, "y": 0, "angle": 0, "on": True, "length": 5000}, {}
    desk.take_way(entry, desk.behind_screen(NOW, USER, size=(597, 336), wall=80, wall_color=0xC8B496))

    def read(**values):
        data = looks_with(copy.deepcopy(entry))
        screen = data["desk"]["arrangements"]["A"]["devices"][0]["screen"]
        screen.update(values)
        for key in [key for key, value in values.items() if value == "missing"]:
            del screen[key]
        cleaned, problems = looks.clean(data)
        found = cleaned["desk"]["arrangements"]["A"]["devices"][0]
        return found["screen"]["wall"], found["screen"]["wall_color"], bool(problems)
    wrong.update({} if read() == (80, 0xC8B496, False) else {"kept": read()})
    wrong.update({} if read(wall="missing", wall_color="missing") == (70, 0xFFFFFF, False) else {"old file": read(wall="missing", wall_color="missing")})
    wrong.update({repr(value): read(wall=value) for value in (0, -5, 1001, None, "80", float("nan")) if read(wall=value) != (70, 0xC8B496, True)})
    wrong.update({repr(value): read(wall_color=value) for value in (-1, 0x1000000, "white", [1, 2, 3], True) if read(wall_color=value) != (80, 0xFFFFFF, True)})
    check("wall", wrong, "70 mm and white where nobody said it right")


def places_of(device):
    """{name: a call that lays the strip there}, each as the window does it: `data` is all of looks.json, and `entry` the one of the strip."""
    own = desk.way_of({**behind(length=4350), "length": 4350})
    found = {what: lambda data, e, now, what=what: e.update(desk.along(now, device, e.get("length", device.width), what)) for what in desk.EDGES[:2]}
    found = {what: lambda data, e, now, lay=lay: ([e.pop(key, None) for key in desk.WAY], lay(data, e, now)) for what, lay in found.items()}
    return {**found, "monitor": lambda data, e, now: desk.take_way(e, desk.behind_screen(now, device, size=(597, 336))),
            "segments": lambda data, e, now: desk.part(e, [UNDER | {"points": [[-500, -265], [500, -265]]}, UNDER | {"points": [[-500, 265], [500, 265]]}]),
            "own": lambda data, e, now: desk.take_place(now, device, e, own),
            **{kind: lambda data, e, now, kind=kind: room.lay(data, e, {"kind": kind}) for kind in places.KINDS}}


def length():
    one, wrong, dice, seen = strip(90, 1500), {}, random.Random(5), set()
    ways, extra = places_of(one), {"monitor": 206, "segments": 500}
    for number in range(200):
        typed = {} if number % 4 == 3 else {"length": 1500}
        data = looks_with({"id": one.id, "x": 0, "y": 0, "angle": 0, "on": True, **typed}, things=[] if number % 2 else None)
        now = data["desk"]["arrangements"]["A"]
        entry, been = now["devices"][0], []
        for name in dice.sample([*ways], 5):
            before = copy.deepcopy(entry)
            ways[name](data, entry, now)
            desk.remember(before, entry)
            been.append(name)
            seen.add(name)
            fits = desk.fits(entry)["off"] if desk.parts(entry) else None
            if entry.get("length") != typed.get("length") or name in extra and abs(fits - (extra[name] if typed else 0)) > .02:
                wrong[number, str(been)] = entry.get("length"), fits
        again, problems = looks.clean(json.loads(json.dumps(data)))
        if problems or again["desk"]["arrangements"]["A"]["devices"][0].get("length") != typed.get("length"):
            wrong[number, "saved"] = problems
    wrong.update({} if seen == {*ways} else {"never": {*ways} - seen})
    check("length", wrong, f"1500 mm at {len(ways)} places")


def past():
    one, wrong = strip(90, 1500), {}
    data = looks_with({"id": one.id, "x": 0, "y": 0, "angle": 0, "on": True, "length": 1500}, things=[])
    entry = data["desk"]["arrangements"]["A"]["devices"][0]

    def go(lay):
        nonlocal data, entry
        before = copy.deepcopy(entry)
        lay(data["desk"]["arrangements"]["A"])
        desk.remember(before, entry)
        said, problems = looks.clean(json.loads(json.dumps(data)))
        found = said["desk"]["arrangements"]["A"]["devices"]  # of the rest, the arrangement gets the walls of its room only here
        wrong.update({} if not problems and found == [entry] else {len(wrong): (problems, found, entry)})
        data, entry = said, said["desk"]["arrangements"]["A"]["devices"][0]
    size, ceiling = segments.screen(34, 21, 9), {"kind": "ceiling", "below": 200, "start": "front left"}
    go(lambda now: desk.take_way(entry, desk.behind_screen(now, one, size=size, y=-250, inset=46, corner="top left", clockwise=True, sides=3, wall=150, wall_color=0xC8B496)))
    screen = copy.deepcopy(entry["screen"])
    go(lambda now: room.lay(data, entry, ceiling))
    wrong.update({} if entry["past"].keys() == {"screen"} and entry["wall"] == [150, 0xC8B496] else {"first": entry})
    go(lambda now: ([entry.pop(key, None) for key in desk.WAY], desk.lay(now, one, entry, {"edge": "under", "clockwise": False, "start": ["front right", 300]})))
    kept = entry["past"]
    wrong.update({} if kept.keys() == {"screen", "ceiling"} and kept["screen"]["screen"] == screen and kept["screen"]["y"] == -250 and kept["ceiling"]["place"] == ceiling and entry["wall"] == [150, 0xC8B496]
                 and not any("length" in way for way in kept.values()) else {"kept": entry})
    go(lambda now: desk.take_place(now, one, entry, entry["past"]["screen"]))
    wrong.update({} if entry["screen"] == screen and entry["length"] == 1500 else {"back": entry})
    go(lambda now: desk.take_place(now, one, entry, entry["past"]["under"]))
    wrong.update({} if entry["run"]["start"] == ["front right", 300] and not entry["run"]["clockwise"] else {"under": entry})
    for junk in (None, 5, "x", [], {"screen": 5}, {"moon": kept["screen"]}, {"ceiling": kept["screen"]}, {"screen": {**kept["screen"], "x": "a"}}, {"screen": {**kept["screen"], "past": kept}}):
        raw = copy.deepcopy(data)
        raw["desk"]["arrangements"]["A"]["devices"][0]["past"] = junk
        said, problems = looks.clean(raw)
        found = said["desk"]["arrangements"]["A"]["devices"][0]
        wrong.update({} if bool(problems) == (junk is not None) and found["run"] == entry["run"] and looks.clean(copy.deepcopy(said)) == (said, []) else {str(junk)[:60]: (problems, found)})
    check("past", wrong, "each place keeps what was said about it")


def damaged():
    one, wrong = strip(42, 2100), {}
    good = [behind(), {**screen(STRIP), "id": "b"}, {**in_segments(one, UNDER, RIGHT, {**LEFT, "aim": "all", "density": 20.5}), "id": "c"}]
    data = looks_with(*good)
    again, problems = looks.clean(json.loads(json.dumps(data)))
    wrong.update({} if again == data and not problems else {"again": problems})
    kept = data["desk"]["arrangements"]["A"]["devices"]
    wrong.update({} if kept == good else {"changed": [(a, b) for a, b in zip(kept, good) if a != b]})
    wrong.update({} if data["version"] == 2 == looks.VERSION else {"version": data["version"]})
    wrong.update({} if looks_with()["version"] == 1 else {"plain": looks_with()["version"]})
    dice, junk = random.Random(1), [None, 0, -1, 1e300, float("nan"), "x", [], {}, [[]], True, "back", [1, 2], [[1, 2], [3, "4"]], 7.5]
    for _ in range(300):
        raw = copy.deepcopy(data)
        entries = raw["desk"]["arrangements"]["A"]["devices"]
        holder = entries[dice.randrange(1, 3)]
        key = dice.choice([k for k in holder if k not in ("id", "x", "y", "on")])
        while isinstance(holder[key], (dict, list)) and holder[key] and dice.random() < .8:
            holder = holder[key]
            key = dice.choice(list(holder)) if isinstance(holder, dict) else dice.randrange(len(holder))
        holder[key] = dice.choice(junk)
        cleaned, _ = looks.clean(raw)
        twice, problems = looks.clean(cleaned)
        now = twice["desk"]["arrangements"]["A"]["devices"]
        if problems or twice != cleaned or now[0] != kept[0] or len(now) != 3:
            wrong["damage"] = key, holder[key], problems
        for entry in now:
            desk.shaped(one, entry), desk.raised(one, entry), room.lifted(twice, [strip(42, 2100, entry["id"])])
    check("damaged", wrong, "300 kinds")


CHECKS = {"same": same, "desk": desk_, "ends": ends, "user": user, "monitor": monitor, "room": room_, "segments": segments_, "angle": angle, "gap": gap, "counts": counts,
          "split": split, "wave": wave, "light": light, "wall": wall, "length": length, "past": past, "damaged": damaged}
if __name__ == "__main__":
    for name, run in CHECKS.items():
        if not ONLY or name in ONLY:
            run()
    print("FAIL: " + ", ".join(bad) if bad else "ok")
    sys.exit(bool(bad))
