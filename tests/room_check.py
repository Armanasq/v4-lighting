#!/usr/bin/env python3
"""Checks the data of the room, v4/core/room.py. No window, no device.

    python3 tests/room_check.py

Pass criteria, written before the first run. Expected values are worked out by hand.
  hostile   NaN, huge, wrong types, junk names, circles of things that stand on each other, doubles: never raises, the
            result cleans again unchanged and without complaint, passes through JSON, and good things beside them stay
  nothing   without a room there are no spots and no emitters, and clean looks.json data only gains an empty "rooms"
  turned    a 1200 x 900 desk, 740 high, in the room at (1000, -500), turned by 90: a light 400 right of and 100 behind the
            middle of the arrangement is at (1000 + 100, -500 + 400): right of the desk points toward the user, its back to
            the right. A bulb on a table on the desk moves along when the desk moves by (30, 40), and so does its height
  put       a thing taken from the desk to the floor and back stays where it was put, to .02 mm; removing the desk leaves
            what stood on it in place, on the floor; a thing cannot stand on what it carries
  walls     a TV let go near the right wall of a 4000 wide room hangs on it, x = 2000 - 60 / 2, looking left (angle 90)
  grown     a desk of 1200 x 800 stands 50 from the back wall of a 3500 deep room, y = -1300. On the Desk page it becomes 1600 deep: it
            stands at that wall, y = -1750 + 800. 1000 wide instead: a PC that stood 550 to the right on it stands on its edge, 500
  along     a strip of 4350 mm, 10 wide, "along the walls" of the desk page lies 5 mm inside the walls of this room, of 4000 x 3500: every light
            at x = +-1995 or y = +-1745. So too with the desk at (300, -200), turned by 90 or by 30, in a room of 20 x 20 m, and when the room or
            the desk has changed since. For a desk of 1600 x 800 at (0, -1300) the walls are at -2000, -450, 2000 and 3050 from its middle, and at
            (1000, -500), turned by 90, at -1250, -1000, 2250 and 3000: its right is toward the user, its back to the right.
            Without a room, and for a desk that is not in it, the walls stay as typed
  outside   a lamp 1900 to the right of the middle of a desk in the middle of a room of 4000 x 3500: the room becomes 2500 wide, and it is at 1250, on the
            wall. A desk turned by 30 in one of 4000 x 4000: a lamp 3000 from its middle, straight behind the right wall, comes to 2000 in the
            same direction, from (2598.08, -1500) to (1732.05, -1000). Cleaned again all stays, or Undo would not find what it knows
  below     over the desk: the desk, 740. Over a pc on it: the pc, 740 + 460. Beside it: the floor
  strip     the owner's: 4350 mm around the lower edge of a 1200 x 900 desk hangs 45 mm below its top, shines down, its
            points stay within 20 mm of the edge, and its light comes from straight pieces of at most 200 mm that
            together are as long as the line through its points and as bright as it. (Until lights became lines: from 43 or 44 of its
            points.) 2, 3 or 5 lights along 1000 mm of a wall reach over all of it and overlap nowhere (first written as 100 mm
            each, but a strip fills its path), a single one is a point
  under     laid 35 mm inside the edge, below the desk, the same strip hangs 45 mm below its top too and shines down
  path      a strip 1000 mm to the right and then 500 up: its light at 3/4 of its length, 1125 mm, is 125 mm up the wall
  parts     every kind stays within its size and starts at its bottom, also when its details are far too large for it; the
            desk's board is 25 mm thick, or 40 if the user says so, and then the strip under it hangs 15 mm lower;
            put at z = -100 it is there and still shines down
  lifted    room of 4000 x 3500, desk in the middle of the back wall at y = -1300, so that wall is 450 behind the desk's middle. A light 1000
            above the desk's top is in the picture at -450 - 1000 = -1450, on any wall: 500 to the right on the back wall at 500; on
            the right wall 1000 from the back one at 2000 + 1000 = 3000, and on the left one at -3000; behind the user, 1000 to
            the right, at 2000 + 3500 + 1000 = 6500. One that stands free halfway to the middle of the right wall is at 2000 + 1750.
            With the desk at the left wall, turned by 270, that wall is the one behind it. The strip under the desk is drawn where it is,
            a light 200 above the desk 200 farther back, and what lies flat is not in it
  emitters  each light is in exactly one emitter; the lumens of a device add up to its own; what the user set is not assumed
"""
import copy
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from v4.core import desk, looks, room, scene  # noqa: E402
from v4.core.scene import BLACKWIDOW_V4, DEVICES, Device, Led  # noqa: E402

LAMP = Device("t:lamp", "Lamp", "other", 100, 100, 1, 1, (Led(0, 0, ((50, 50),)),))
STRIP = Device("t:strip", "Strip", "strip", 4350, 10, 1, 1, (Led(0, 0, tuple(((i + .5) * 50, 5.) for i in range(87))),))
BENT = Device("t:bent", "Bent", "strip", 1500, 10, 1, 4, tuple(Led(0, i, ((375. * i, 5.),)) for i in range(4)))


def near(a, b, off=.02):
    return all(abs(p - q) <= off for p, q in zip(a, b, strict=True))


def data(things=(), devices=(), **more):
    desks, _ = desk.clean({"arrangements": {"My desk": {"width": 1200, "depth": 900, "devices": list(devices)}}})
    rooms, problems = room.clean({"current": "R", "rooms": {"R": {"things": list(things), **more}}}, desks)
    assert not problems, problems
    return {"desk": desks, "rooms": rooms}


def at(d, id):
    return room.world(room.now(d))[id]


def hostile():
    nan = float("nan")
    junk = [None, 1, "x", [], {}, float("inf"), -1e300, {"a": nan}, [nan] * 4, True, {"id": []}, 10 ** 400]
    desks = desk.clean(None)[0]
    good = {"id": "ok", "kind": "table", "x": 5}
    cases = [*junk, *({"rooms": j} for j in junk), *({"rooms": {"R": j}, "current": j} for j in junk)]
    for key in ("width", "surfaces", "things", "lumens"):
        cases += [{"rooms": {"R": {key: j}}} for j in junk]
    for key in ("id", "kind", "name", "x", "z", "angle", "size", "details", "color", "on", "device", "aim", "spread", "desk", "path"):
        cases += [{"rooms": {"R": {"things": [good, {"id": "b", "kind": kind, key: j}]}}} for j in junk for kind in ("desk", "wall strip")]
    circle = [{"id": a, "kind": "table", "on": b} for a, b in ("ab", "bc", "ca", "dd", "ex")]
    cases += [{"rooms": {"R": {"things": [good, good, *circle]}}}, {"rooms": {"R": {"things": [good, *({"id": a, "kind": "bulb", "device": "x"} for a in "ab")]}}}]
    for case in cases:
        found, _ = room.clean(case, desks)
        again, problems = room.clean(json.loads(json.dumps(found, allow_nan=False)), desks)
        assert again == found and not problems, (case, problems)
        for one in found["rooms"].values():
            room.world(one), room.solids(one), room.emitters({"desk": desks, "rooms": {"current": "R", "rooms": {"R": one}}}, [BLACKWIDOW_V4])
        if "things" in str(case) and "'ok'" in str(case):
            assert found["rooms"]["R"]["things"][0]["x"] == 5, case
    _, problems = room.clean({"rooms": {"R": {"things": circle}}}, desks)
    assert len(problems) == 3, problems  # one break for the circle of three, one for itself, one for what is gone


def nothing():
    raw = {"looks": [{"name": "A", "layers": [{"pattern": "wave"}]}]}
    found, problems = looks.clean(raw)
    assert found["rooms"] == {"current": "", "rooms": {}} and not problems
    assert room.now(found) is None and not room.spots(found, [LAMP]) and not room.emitters(found, [LAMP])
    found["rooms"] = {"current": "R", "rooms": {"R": room.starter(found["desk"])}}
    again, problems = looks.clean(copy.deepcopy(found))
    assert again == found and not problems


def turned():
    d = data([{"id": "d", "kind": "desk", "x": 1000, "y": -500, "angle": 90}, {"id": "t", "kind": "table", "on": "d"},
              {"id": "b", "kind": "bulb", "on": "t", "x": 10, "device": "t:bulb"}], [{"id": "t:lamp", "x": 400, "y": -100}])
    bulb = Device(**{**vars(LAMP), "id": "t:bulb"})
    spots = room.spots(d, [LAMP, bulb])
    assert near(spots["t:lamp"].points[0][0], (1100, -100, 740 + room.TALL["other"])) and spots["t:lamp"].flat
    before = spots["t:bulb"].points[0][0]
    assert near(before, (1000, -490, 740 + 450 + 55)) and not spots["t:bulb"].flat, before
    room.put(room.now(d), "d", 1030, -460, 0, 90)
    assert near(room.spots(d, [LAMP, bulb])["t:bulb"].points[0][0], [a + b for a, b in zip(before, (30, 40, 0))])


def put():
    d = data([{"id": "d", "kind": "desk", "x": 100, "angle": 37}, {"id": "p", "kind": "pc"}, {"id": "b", "kind": "bulb"}])
    r = room.now(d)
    room.put(r, "p", 250, 60, 0, 10, "d")
    assert near(at(d, "p"), (250, 60, 740, 10)) and near(at(d, "d"), (100, 0, 0, 37))
    room.put(r, "b", 260, 70, 0, 0, "p")
    room.put(r, "d", 0, 0, 0, 0, "b")  # impossible
    assert "on" not in next(t for t in r["things"] if t["id"] == "d")
    was = at(d, "p")
    room.remove(r, "d")
    assert near(at(d, "p"), (*was[:2], 0, was[3])) and near(at(d, "b")[2:3], (460,))


def walls():
    d = data([{"id": "tv", "kind": "tv"}])
    room.put(room.now(d), "tv", 1700, 200, 900, 0)
    assert near(at(d, "tv"), (1970, 200, 900, 90)), at(d, "tv")
    room.put(room.now(d), "tv", 0, 9999, 9999, 0)
    assert near(at(d, "tv"), (0, 1720, 2500 - 700, 180)), at(d, "tv")


def grown():
    d = data([{"id": "desk", "kind": "desk", "x": 0, "y": -1300}, {"id": "pc", "kind": "pc", "on": "desk", "x": 550, "y": 0, "angle": 30}])
    for size, back, x in ((dict(depth=1600), -950, 550), (dict(width=1000, depth=800), -1300, 500)):
        now = copy.deepcopy(d)
        now["desk"]["arrangements"]["My desk"].update(size)
        rooms, problems = room.clean(now["rooms"], now["desk"])
        there = {"rooms": rooms}
        assert not problems and near(at(there, "desk"), (0, back, 0, 0)), at(there, "desk")
        assert near(at(there, "pc"), (x, back, 740, 30)), at(there, "pc")
        assert room.clean(copy.deepcopy(rooms), now["desk"]) == (rooms, [])


def along():
    strip = Device("t:row", "Row", "strip", 4350, 10, 1, 87, tuple(Led(0, i, ((25. + 50 * i, 5.),)) for i in range(87)))
    table = {"width": 1600, "depth": 800, "devices": []}

    def raw(**board):
        lies = {**table, "devices": [{"id": strip.id, "on": True, **desk.along(table, strip, 4350, "room")}]}
        return {"looks": [{"name": "A", "layers": []}], "desk": {"current": "D", "arrangements": {"D": lies, "Other": {**table, "room": [-900, -600, 1000, 700]}}},
                "rooms": {"current": "R", "rooms": {"R": {"things": [{"id": "d", "kind": "desk", "desk": "D", "x": 0, "y": -1300, **board}]}}}}

    def beside(found, wide=4000, deep=3500):
        """The farthest that a light is from the middle line, 5 mm inside the walls."""
        found = looks.clean(found)[0]
        points = [p for light in room.spots(found, [strip])[strip.id].points for p in light]
        assert len(points) == 87
        return max(abs(max(abs(x) - wide / 2, abs(y) - deep / 2) + 5) for x, y, _ in points)
    for name, board in {"usual": {}, "moved": {"x": 300, "y": -200}, "turned": {"x": 1000, "y": -500, "angle": 90}, "aslant": {"x": 300, "y": -200, "angle": 30}}.items():
        found, problems = looks.clean(raw(**board))
        assert not problems and beside(found) < .1, (name, problems, beside(found))
        assert looks.clean(json.loads(json.dumps(found))) == (found, []), name
        now = found["desk"]["arrangements"]
        assert now["Other"]["room"] == [-900, -600, 1000, 700]
        if name in ("usual", "turned"):
            assert now["D"]["room"] == ([-2000, -450, 2000, 3050] if name == "usual" else [-1250, -1000, 2250, 3000]), now["D"]["room"]
        for wide, deep in ((20000, 20000), (2500, 2000), (6000, 3500)):  # one after the other, as the user drags a wall
            found["rooms"]["rooms"]["R"].update(width=wide, depth=deep)
            found, problems = looks.clean(found)
            assert not problems and beside(found, wide, deep) < .1, (name, wide, deep, problems, beside(found, wide, deep))
    alone = raw()
    del alone["rooms"]
    alone["desk"]["arrangements"]["D"]["room"] = [-1500, -700, 1600, 900]
    assert looks.clean(alone)[0]["desk"]["arrangements"]["D"]["room"] == [-1500, -700, 1600, 900]


def outside():
    def after(x, y, angle, wide, deep):
        found = looks.clean({"looks": [{"name": "A", "layers": []}], "desk": {"current": "D", "arrangements": {"D": {
            "width": 1600, "depth": 800, "room": [-5000, -5000, 5000, 5000], "devices": [{"id": "t:lamp", "on": True, "x": x, "y": y, "angle": 0}]}}},
            "rooms": {"current": "R", "rooms": {"R": {"width": wide, "depth": deep, "things": [{"id": "d", "kind": "desk", "desk": "D", "x": 0, "y": 0, "angle": angle}]}}}})[0]
        assert looks.clean(json.loads(json.dumps(found))) == (found, [])
        lamp = found["desk"]["arrangements"]["D"]["devices"][0]
        return lamp["x"], lamp["y"]
    assert after(1900, 0, 0, 4000, 3500) == (1900, 0) and after(1900, 0, 0, 2500, 3500) == (1250, 0)
    assert near(after(2598.08, -1500, 30, 4000, 4000), (1732.05, -1000), .02), after(2598.08, -1500, 30, 4000, 4000)
    d = looks.clean({"looks": [{"name": "A", "layers": []}], "desk": {"current": "D", "arrangements": {"D": {"width": 1600, "depth": 800, "devices": [{"id": "t:row", "on": True, "x": 0, "y": 0}]}}},
                     "rooms": {"current": "R", "rooms": {"R": {"width": 4000, "depth": 3500, "things": [{"id": "d", "kind": "desk", "desk": "D", "x": 0, "y": -1300}]}}}})[0]
    room.lay(d, d["desk"]["arrangements"]["D"]["devices"][0], {"kind": "wall"})
    d["rooms"]["rooms"]["R"]["depth"] = 1712
    found = looks.clean(d)[0]
    strip = found["desk"]["arrangements"]["D"]["devices"][0]
    assert "place" in strip and near([strip["y"]], [-395], .1) and looks.clean(json.loads(json.dumps(found))) == (found, []), strip


def below():
    d = data([{"id": "d", "kind": "desk"}, {"id": "p", "kind": "pc", "on": "d", "x": 300}, {"id": "b", "kind": "bulb"}])
    r = room.now(d)
    assert room.below(r, "b", -300, 0) == ("d", 740) and room.below(r, "b", 300, 0) == ("p", 1200) and room.below(r, "b", 700, 0) == (None, 0)
    assert room.below(r, "d", 300, 0) == (None, 0), "a desk cannot stand on what it carries"


def strip():
    now = {"width": 1200, "depth": 900}
    d = data([{"id": "d", "kind": "desk"}], [{"id": "t:strip", "on": True, **desk.around(now, STRIP, 4350)}])
    assert room._pieces([((1., 2., 3.), (1., 2., 3.))], 100.) == [(1., 2., 3., 1., 0., 0., 0.)], "a light whose places all fall together is one point"
    spot, emitters = room.spots(d, [STRIP])["t:strip"], room.emitters(d, [STRIP])
    points = spot.points[0]
    assert len(points) == 87 and all(near(p[2:], (740 - 45,)) for p in points) and spot.aim == (0, 0, -1) and spot.spread == 120
    assert all(abs(max(abs(x) - 600, abs(y) - 450)) <= 20 for x, y, _ in points), max(points)
    ways = [math.dist(a, b) for a, b in zip(points, [*points[1:], points[0]])]
    for shown in STRIP, scene.pieces(STRIP):  # as one light, or as 87 on the same line
        emitters = room.emitters(d, [shown])
        pieces = [(math.hypot(*p[4:]) * 2, p[3] * e.lumens) for e in emitters for p in e.points]
        assert max(long for long, _ in pieces) < 201 and len(pieces) <= 90, len(pieces)
        assert math.isclose(sum(long for long, _ in pieces), sum(ways)) and math.isclose(sum(light for _, light in pieces), spot.lumens)
    for count in 1, 2, 3, 5:  # lights in a row on a wall are a line and no ring
        row = Device("t:row", "Row", "strip", 100 * count, 10, 1, count, tuple(Led(0, i, ((100. * i, 5.),)) for i in range(count)))
        found = room.emitters(data([{"id": "s", "kind": "wall strip", "device": "t:row", "x": 0, "y": -1744, "z": 1000, "path": [[0, 0, 0], [1000, 0, 0]]}]), [row])
        ends = [p[0] + side * p[4] for e in found for p in e.points for side in (-1, 1)]
        long = 0 if count == 1 else 1000  # the path is as long as the strip
        assert math.isclose(max(ends) - min(ends), long) and math.isclose(sum(2 * math.hypot(*p[4:]) for e in found for p in e.points), long), (count, found)
    assert math.isclose(spot.lumens, 4.35 * room.LUMENS["strip"]) and not spot.flat


def under():
    d = data([{"id": "d", "kind": "desk"}], [{"id": "t:strip", "on": True, **desk.along({"width": 1200, "depth": 900}, STRIP, 4350, "under")}])
    spot = room.spots(d, [STRIP])["t:strip"]
    assert all(near(p[2:], (695,)) and abs(max(abs(p[0]) - 565, abs(p[1]) - 415)) < .02 for p in spot.points[0]), spot.points[0][0]
    assert spot.aim == (0, 0, -1) and not spot.flat


def path():
    d = data([{"id": "s", "kind": "wall strip", "device": "t:bent", "x": 0, "y": -1744, "z": 1000, "path": [[0, 0, 0], [1000, 0, 0], [1000, 0, 500]]}])
    spot = room.spots(d, [BENT])["t:bent"]
    assert near(spot.points[3][0], (1000, -1744, 1125)) and near(spot.points[1][0], (375, -1744, 1000)) and near(spot.aim, (0, 1, 0)), spot.points
    assert math.isclose(spot.lumens, 1.5 * room.LUMENS["strip"])


def parts():
    d = data([{"id": kind, "kind": kind} for kind in room.KINDS])
    things, solids = {t["id"]: t for t in room.now(d)["things"]}, room.solids(room.now(d))
    for kind, thing in things.items():
        mine = [s for s in solids if s.thing == kind]
        assert bool(mine) == (kind != "wall strip"), kind
        for s in mine:
            assert min(s.size) > 0 and all(abs(m) + v / 2 <= full / 2 + 1e-6 for m, v, full in zip(s.middle, s.size, thing["size"][:2])), kind
            assert s.middle[2] - s.size[2] / 2 >= -1e-6 and s.middle[2] + s.size[2] / 2 <= thing["size"][2] + 1e-6, kind
        assert not mine or min(s.middle[2] - s.size[2] / 2 for s in mine) < .1 * thing["size"][2], kind
    board = next(s for s in solids if s.thing == "desk")
    assert near(board.size, (1200, 900, 25)) and near(board.middle, (0, 0, 727.5))
    for kind in room.KINDS.values():
        for details in ({name: d.most for name, d in kind.details.items()}, {name: d.least for name, d in kind.details.items()}):
            for part in kind.shape((100, 90, 80), details):
                assert all(-50.01 <= v <= 50.01 for v in part.low[:2] + part.high[:2]) and 0 <= part.low[2] < part.high[2] <= 80, kind
    now = {"width": 1200, "depth": 900}
    thick = data([{"id": "d", "kind": "desk", "details": {"top": 40}}], [{"id": "t:strip", **desk.around(now, STRIP, 4350)}])
    assert room.solids(room.now(thick))[0].size[2] == 40 and near(room.spots(thick, [STRIP])["t:strip"].points[0][0][2:], (740 - 60,))
    low = data([{"id": "d", "kind": "desk"}], [{"id": "t:strip", **desk.around(now, STRIP, 4350), "z": -100}])
    low = room.spots(low, [STRIP])["t:strip"]
    assert near(low.points[0][0][2:], (640,)) and low.aim == (0, 0, -1), low.aim


def lifted():
    def first(x, y, z, seat=(0, -1300, 0)):
        d = data([{"id": "d", "kind": "desk", "x": seat[0], "y": seat[1], "angle": seat[2]},
                  {"id": "s", "kind": "wall strip", "device": "t:bent", "x": x, "y": y, "z": z, "path": [[0, 0, 0], [1, 0, 0]]}],
                 [{"id": "t:lamp", "x": 100, "y": 50, "z": 200 - room.TALL["other"]}, {"id": "t:strip", **desk.around({"width": 1200, "depth": 900}, STRIP, 4350)}],
                 width=4000, depth=3500, height=2500)
        return room.lifted(d, [BLACKWIDOW_V4, BENT, LAMP, STRIP])
    for place, wanted in {(500, -1750, 1740): (500, -450, 1000, 500, -1450), (2000, -750, 1740): (2000, 550, 1000, 3000, -1450),
                          (-2000, -750, 1740): (-2000, 550, 1000, -3000, -1450), (1000, 1750, 740): (1000, 3050, 0, 6500, -450),
                          (1000, 0, 740): (1000, 1300, 0, 3750, -450), (-2000, 500, 1740, (-1300, 0, 270)): (-500, -700, 1000, -500, -1700)}.items():
        found = first(*place)
        assert near(found["t:bent"][0][0], wanted, 1.01), f"{place}: {found['t:bent'][0][0]}, by hand {wanted}"
    x, y, z, across, along = found["t:strip"][0][0]
    assert BLACKWIDOW_V4.id not in found and z < 0 and (x, y) == (across, along) and len(found["t:strip"][0]) == 87
    assert near(found["t:lamp"][0][0], (100, 50, 200, 100, -150)), found["t:lamp"]


def emitters():
    devices = [*DEVICES.values(), LAMP, STRIP]
    d = data([{"id": "d", "kind": "desk"}, {"id": "b", "kind": "bulb", "device": "t:lamp"}], lumens={BLACKWIDOW_V4.id: 90})
    found = room.emitters(d, devices)
    for device in devices:
        mine = [e for e in found if e.device == device.id]
        assert sorted(i for e in mine for i in e.lights) == list(range(len(device.leds))), device.id
        total = 90 if device is BLACKWIDOW_V4 else 800 if device is LAMP else room.spots(d, devices)[device.id].lumens
        assert math.isclose(sum(e.lumens for e in mine), total) and all(e.assumed == (device is not BLACKWIDOW_V4) for e in mine), device.id


if __name__ == "__main__":
    bad = 0
    for part in (hostile, nothing, turned, put, walls, grown, along, outside, below, strip, under, path, parts, lifted, emitters):
        try:
            part()
            print(f"PASS  {part.__name__}")
        except AssertionError as error:
            bad += 1
            line = error.__traceback__
            while line.tb_next:
                line = line.tb_next
            print(f"FAIL  {part.__name__}, line {line.tb_lineno}: {str(error)[:300]}")
    print("Room check:", "FAIL" if bad else "PASS")
    sys.exit(bad > 0)
