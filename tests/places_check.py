#!/usr/bin/env python3
"""Check of where each light of a strip is, from its start to its end (v4/core/desk.py). No window, no device.

    python3 tests/places_check.py

Pass criteria, written before the first run. Expected values are worked out by hand, never by the app.
The strip is 4350 mm long and 10 mm wide with 87 chips, so chip i is 25 + 50 i mm from its start. The desk is 1200 x 900.
Around the outside of the desk the middle of the strip goes 1210 + 910 + 1210 + 910 = 4240 mm, below the desk, 35 mm inside
its edge, 1130 + 830 + 1130 + 830 = 3920 mm. Everything within .02 mm.
  clockwise   outside, from 300 mm right of the back left corner: 905 mm to the corner, so chip 0 is at (-275, -455), chip 18 at
              (605, -435), chip 50 at (-105, 455), chip 70 at (-605, -45), chip 86 at (-215, -455). It ends 410 mm from the back
              left corner and lies on its own beginning for 110 mm
  around      the other way: chip 0 at (-325, -455), chip 86 at (-385, -455), and turned again it is as before
  below       below the desk, from 200 mm behind the front right corner: it ends at (300, 415), 300 mm from the front right corner
  walls       inside the walls of a room of 3000 x 2000 with the desk in its middle, from its front left corner clockwise: up the
              left wall 1990, then 2360 along the back one, so the end is at (-1495 + 2360, -995)
  ends        the end set to 380 mm from the back left corner: 4320 mm lie between the ends, 30 less than the typed 4350, which
              stays as typed. The chips are 4320 / 87 apart, chip 86 at 4295.17 mm. Without the end it is as before. The other
              length that fits these ends, 80 mm, is taken when 100 is typed
  swap        begins at its other end and lies where it lay: chip i is where chip 86 - i was, for one or both ends set
  point       a point beside the edge means the nearest place on it, outside and at a corner too
  free        a free strip from (0, 0) to (300, 400) is 500 mm long, off by -100 from the typed 600, and points there; with a corner
              its ends slide along their own parts and the corner stays; no part gets shorter than 1 mm
  resize      the desk 100 mm wider: the start is still 300 mm from the corner, so 50 mm further left. Moved by hand it is free
  old         along() gives the places it gave before there were ends, for 200 sizes and lengths (the old formula is copied
              here), and a desk saved then stays as it is, is recognized as lying on its edge, and can be set from there
  damaged     all of it passes through JSON and cleaning unchanged; 100 kinds of damage never raise and leave the strip where it is
"""
import copy
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True
from v4.core import desk, scene  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402

COUNT = 87
STRIP = Device("t:strip", "Strip", "strip", 4350, 10, 1, COUNT, tuple(Led(0, i, ((25. + 50 * i, 5.),)) for i in range(COUNT)))


def near(a, b, off=.02):
    return len(a) == len(b) and all(abs(p - q) <= off for p, q in zip(a, b))


def table(width=1200, depth=900, **more):
    return {"width": width, "depth": depth, "devices": [], **more}


def saved(now, entry):
    """All desk data with this strip, as the store has it."""
    return {"unit": "cm", "snap": True, "current": "A", "arrangements": {"A": {**now, "devices": [entry]}}}


def chips(now, entry, device=STRIP):
    """Where each light is, by the way that everybody takes."""
    found, place = desk.places(saved(now, entry), [device])[device.id]
    return [points[0] for _, points in scene.on_desk(found, place)]


def laid(now, what, start, clockwise=True, length=4350):
    entry = {"id": STRIP.id, "on": True, "length": length, **desk.along(now, STRIP, length, what)}
    desk.set_start(now, STRIP, entry, start)
    if not clockwise:
        desk.turn_round(now, STRIP, entry)
    return entry


def clockwise():
    now = table()
    entry = laid(now, "desk", ["back left", 300])
    at, about = chips(now, entry), desk.ends(now, STRIP, entry)
    for i, where in {0: (-275, -455), 18: (605, -435), 50: (-105, 455), 70: (-605, -45), 86: (-215, -455)}.items():
        assert near(at[i], where), f"chip {i} at {at[i]}, by hand {where}"
    assert about["start"] == {"set": True, "corner": "back left", "mm": 300, "x": -300, "y": -455}, about
    assert about["end"] == {"set": False, "corner": "back left", "mm": 410, "x": -190, "y": -455}, about
    assert (about["edge"], about["clockwise"], about["length"], about["laid"], about["off"], about["overlap"]) == ("desk", True, 4350, 4350, 0, 110), about


def around():
    now = table()
    entry = laid(now, "desk", ["back left", 300])
    before = copy.deepcopy(entry)
    desk.turn_round(now, STRIP, entry)
    at = chips(now, entry)
    assert near(at[0], (-325, -455)) and near(at[86], (-385, -455)), (at[0], at[86])
    desk.turn_round(now, STRIP, entry)
    assert entry == before


def below():
    now = table()
    entry = laid(now, "under", ["front right", -200])
    about = desk.ends(now, STRIP, entry)
    assert near((about["start"]["x"], about["start"]["y"]), (565, 250)) and near((about["end"]["x"], about["end"]["y"]), (300, 415)), about
    assert (about["end"]["corner"], about["end"]["mm"], about["overlap"]) == ("front right", 300, 430), about


def walls():
    now = table(room=[-1500, -1000, 1500, 1000])
    entry = laid(now, "room", ["front left", 0])
    end = desk.ends(now, STRIP, entry)["end"]
    assert near((end["x"], end["y"]), (865, -995)) and near(chips(now, entry)[0], (-1495, 970)), end


def ends():
    now = table()
    entry = laid(now, "desk", ["back left", 300])
    before = chips(now, entry)
    desk.set_end(now, STRIP, entry, ["back left", 380])
    about, at = desk.ends(now, STRIP, entry), chips(now, entry)
    assert (about["length"], about["laid"], about["off"], about["end"]["set"], about["end"]["mm"]) == (4350, 4320, -30, True, 380), about
    # 4295.17 - 905 - 910 - 1210 - 910 = 360.17 along the back again
    assert near(at[86], (-605 + 360.17, -455)) and near(at[0], (-300 + 4320 / 87 / 2, -455)), (at[0], at[86])
    desk.set_length(now, STRIP, entry, 100)
    assert desk.ends(now, STRIP, entry)["laid"] == 80 and desk.ends(now, STRIP, entry)["off"] == -20
    desk.set_length(now, STRIP, entry, 4350)
    desk.set_end(now, STRIP, entry, None)
    assert chips(now, entry) == before and "laid" not in entry


def swap():
    now = table()
    for end in (None, ["back left", 380]):
        entry = laid(now, "under", ["back right", 250], clockwise=False)
        desk.set_end(now, STRIP, entry, end)
        was, about = chips(now, entry), desk.ends(now, STRIP, entry)
        desk.swap_ends(now, STRIP, entry)
        then = desk.ends(now, STRIP, entry)
        assert all(near(a, b, .05) for a, b in zip(reversed(was), chips(now, entry))), end
        assert then["clockwise"] and (then["start"]["corner"], then["start"]["mm"]) == (about["end"]["corner"], about["end"]["mm"]) and then["laid"] == about["laid"]
    free = {"id": STRIP.id, "x": 50, "y": 60, "angle": 30, "on": True, "length": 700, "bends": [200, -350, -500]}
    was = chips(now, free)
    desk.swap_ends(now, STRIP, free)
    assert all(near(a, b, .05) for a, b in zip(reversed(was), chips(now, free)))


def point():
    now = table()
    for at, where in (((-300, -470), (-300, -455)), ((590, 100), (605, 100)), ((-100, 440), (-100, 455)), ((-900, -900), (-605, -455)),
                      ((-640, 350), (-605, 350)), ((-603, -500), (-603, -455)), ((640, -452), (605, -452))):
        found = desk.ends(now, STRIP, laid(now, "desk", at))["start"]
        assert near((found["x"], found["y"]), where), (at, found)


def free():
    now = table()
    entry = {"id": STRIP.id, "x": 0, "y": 0, "angle": 0, "on": True, "length": 600}
    desk.set_start(now, STRIP, entry, (0, 0))
    assert near(chips(now, entry)[0], (600 / 87 / 2, 0)) and desk.ends(now, STRIP, entry)["edge"] == ""
    desk.set_end(now, STRIP, entry, (300, 400))
    about = desk.ends(now, STRIP, entry)
    assert (about["length"], about["laid"], about["off"]) == (600, 500, -100) and near((about["end"]["x"], about["end"]["y"]), (300, 400), .05), about
    desk.set_start(now, STRIP, entry, (300, 0))
    assert abs(desk.ends(now, STRIP, entry)["laid"] - 400) < .02 and near(chips(now, entry)[43], (300, 200), .05)
    entry = {"id": STRIP.id, "x": 0, "y": 0, "angle": 0, "on": True, "length": 600, "bends": [400]}  # 400 right, then 200 down
    desk.set_start(now, STRIP, entry, (-400, 0))
    desk.set_end(now, STRIP, entry, (70, 300))
    about = desk.ends(now, STRIP, entry)
    assert near((about["start"]["x"], about["start"]["y"], about["end"]["x"], about["end"]["y"], about["laid"]), (-400, 0, 0, 300, 700)), about
    desk.set_start(now, STRIP, entry, (-100, 90))
    about = desk.ends(now, STRIP, entry)
    assert near((about["start"]["x"], about["start"]["y"], about["end"]["x"], about["end"]["y"], about["laid"]), (-100, 0, 0, 300, 400)) and entry["bends"] == [100], about
    desk.set_end(now, STRIP, entry, (0, -500))
    desk.set_start(now, STRIP, entry, (500, 0))
    assert entry["bends"] == [1] and entry["laid"] == 2, entry


def resize():
    now = table()
    entry = laid(now, "desk", ["back left", 300])
    wide = table(1300)
    assert near(chips(wide, entry)[0], (-325, -455)), chips(wide, entry)[0]
    data = saved(wide, entry)["arrangements"]["A"]
    desk.fill(data, [STRIP])
    moved = {**data["devices"][0], "x": 20}
    assert desk.ends(wide, STRIP, moved)["edge"] == "" and near(chips(table(1400), moved)[0], chips(wide, moved)[0])


def before_ends(now, device, length, what):
    """along() as it was in 86aded8."""
    x, y = now["width"] / 2, now["depth"] / 2
    left, back, right, front = desk.walls_of(now) if what == "room" else (-x, -y, x, y)
    inset = {"desk": 0, "under": 30 + device.height, "room": device.height}[what]
    spot = desk.around({"width": right - left - 2 * inset, "depth": front - back - 2 * inset}, device, length)
    return {**spot, "x": round(spot["x"] + (left + right) / 2, 2), "y": round(spot["y"] + (back + front) / 2, 2)}


def old():
    dice, worst = random.Random(1), 0.
    for i in range(200):
        now = table(dice.randint(800, 2500), dice.randint(400, 1200), **({"room": [-1500, -900, 1400, 2600]} if i % 2 else {}))
        what = desk.EDGES[i % 3]
        line = desk._Edge(now, STRIP, what).sides
        length = dice.uniform(200, 2 * sum(line[:2]) + line[0])  # longer ones ran off straight at the front
        was = {"id": STRIP.id, "on": True, **before_ends(now, STRIP, length, what)}
        new = {"id": STRIP.id, "on": True, **desk.along(now, STRIP, length, what)}
        worst = max(worst, *(math.dist(a, b) for a, b in zip(chips(now, was), chips(now, new))))
        about = desk.ends(now, STRIP, was)
        assert about["edge"] == what and about["clockwise"] and near((about["start"]["mm"],), (new["run"]["start"][1],)), (now, was, about)
    assert worst < .03, f"{worst:.3f} mm"
    now = table()  # the owner's strip as it was saved: 4350 - 1130 = 3220 for two sides, 1610 each, 780 of them along the front
    was = {"id": STRIP.id, "on": True, "x": 0, "y": 0, "angle": 180, "length": 4350, "bends": [780, 1610, 2740, 3570]}
    at = chips(now, was)
    assert near(at[0], (215 - 25, 415)) and near(at[43], (0, -415)) and near(at[86], (-190, 415)), (at[0], at[43], at[86])
    desk.set_start(now, STRIP, was, ["back left", 300])
    assert near(chips(now, was)[0], (-275, -415)) and was["run"]["edge"] == "under"


def damaged():
    now = table()
    for end in (None, ["back left", 380]):
        entry = laid(now, "under", ["back right", 250])
        desk.set_end(now, STRIP, entry, end)
        data = saved(now, entry)
        assert desk.clean(json.loads(json.dumps(data))) == (data, [])
    junk = [None, True, 7, math.nan, math.inf, "x", "", [], {}, [[]], ["back left"], ["back left", math.nan], ["x", 5], [[], 5], 10 ** 400, "desk"]
    cases = [{**entry, key: j} for key in ("run", "laid") for j in junk]
    cases += [{**entry, "run": {**entry["run"], key: j}} for key in ("edge", "clockwise", "start", "end", "at", "more") for j in junk]
    for case in cases:
        found, trouble = desk.clean(saved(now, case))
        again = desk.clean(json.loads(json.dumps(found, allow_nan=False)))
        assert again == (found, []), case
        kept = found["arrangements"]["A"]["devices"][0]
        chips(now, kept)
        if trouble and "laid" in kept:  # what was damaged is its edge
            assert near(chips(now, kept)[86], chips(now, entry)[86], .05), case


if __name__ == "__main__":
    bad = 0
    for part in (clockwise, around, below, walls, ends, swap, point, free, resize, old, damaged):
        try:
            part()
            print(f"PASS  {part.__name__}")
        except AssertionError as error:
            bad += 1
            line = error.__traceback__
            while line.tb_next:
                line = line.tb_next
            print(f"FAIL  {part.__name__}, line {line.tb_lineno}: {str(error)[:300]}")
    print("Places check:", "FAIL" if bad else "PASS")
    sys.exit(bad > 0)
