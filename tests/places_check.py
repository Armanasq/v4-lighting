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
  hangs       below a desk of 1200 x 600, from the back left corner down and around to 40 mm from the front left one, so 3320 + 525 = 3845 mm.
              With "hangs" the lights stay 50 mm apart: chip 0 at (-565, -240), chip 5 at (-565, 10), chip 49 at 2475 mm, which is
              (280, -265), chip 76 at (-565, 240), and chips 77 to 86 all at the end, (-565, 260); 505 mm hang there. Without it, or
              with a typed length that is shorter than the way, all is as it was
  behind      a free strip from (0, 0) with right turns at 200 and 1000 mm and its end set at 1500; 600 is typed, and then the end is not known any
              more: it goes 200 right and 400 down to (200, 400), with one corner. An end set right at a corner, from 300 to 301 mm beside the
              one before in steps of .01, is found there. 20 m typed, the longest there is, and 100 mm between the ends outside the
              desk: five times 4240 more would be too long, so it goes around four times, 17060 mm, and ends at its end
  swap        begins at its other end and lies where it lay: chip i is where chip 86 - i was, for one or both ends set
  point       a point beside the edge means the nearest place on it, outside and at a corner too
  free        a free strip from (0, 0) to (300, 400) is 500 mm long, off by -100 from the typed 600, and points there; with a corner
              its ends slide along their own parts and the corner stays; no part gets shorter than 1 mm
  resize      the desk 100 mm wider: the start is still 300 mm from the corner, so 50 mm further left. Moved by hand it is free
  order       below the desk, from 300 mm left of the front right corner, clockwise. On 1200 x 900 it passes front left at 865 mm, back
              left at 865 + 830 = 1695, back right at 2825, front right at 3655; on 1200 x 600 at 865, 1395, 2525, 3055 and front left
              again at 4185. Started at its first corner it goes from (-565, 415) or (-565, 265) and passes the next ones at 830, 1960,
              2790, 3920 or 530, 1660, 2190, 3320 and 3320 + 530 = 3850. The third one first: from the back right corner the other way, 1130, 1960, 3090, 3920 or
              1130, 1660, 2790, 3320. The second one first: from the back left corner down, 830 or 530 to the front left one. The second
              and third swapped do not exist, and nothing changes. The start below the second: there, still clockwise. The end above the
              first: 865 mm from the start, typed length as before. A free strip 200 right, 300 down, 400 right from (-300, 0), with its
              second corner first: 300 right, 200 up, 400 right, so it ends at (400, -200); started at its first corner, (-100, 0), it goes
              300 down and 600 right to (500, 300), and at its second straight to (800, 300)
  old         along() gives the places it gave before there were ends, for 200 sizes and lengths (the old formula is copied
              here), and a desk saved then stays as it is, is recognized as lying on its edge, and can be set from there
  exact       clicks right on chips 0, 86, 33, 62 of the strip below the desk, from 300 mm right of the back left corner: the start to
              .02 mm, the direction, 4350 mm, 50 mm a chip and no misfit, clockwise and not, and for 1000 mm (chips 11.49 mm apart)
              and 8000 mm, twice around. Taken, every chip lies where it was, whatever length the light had assumed. A free
              straight strip from (-300, 100) to (100, 400) too: 500 mm
  scattered   1000 strips with four clicks that scatter by 20 mm: the start is off by 17.2 mm and the end by 16.2 (root mean square, as
              worked out in locate.py before it was written), within 10 %, the direction never wrong, fewer than 1 in 100 refused, and
              the start within what is promised in 93 to 98 of 100
  refused     one answer 400 mm off, places away from the edge, fewer than four, a strip of one color, a free one with corners. Clicks
              at random along the edge: at least 95 of 100 with four answers and 99 of 100 with five
  damaged     all of it passes through JSON and cleaning unchanged; 100 kinds of damage never raise and leave the strip where it is
"""
import copy
import json
import math
import random
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True
from v4.core import desk, locate, scene  # noqa: E402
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


def order():
    names = ["front left", "back left", "back right", "front right"]
    for depth, first, around, third, second in ((900, [865, 1695, 2825, 3655], [830, 1960, 2790, 3920], [1130, 1960, 3090, 3920], [830, 1960, 2790, 3920]),
                                                (600, [865, 1395, 2525, 3055, 4185], [530, 1660, 2190, 3320, 3850], [1130, 1660, 2790, 3320], [530, 1660, 2190, 3320, 3850])):
        now, y = table(depth=depth), depth / 2 - 35

        def new():
            return laid(now, "under", ["front right", 300])

        def goes(entry, at, start, corners, clockwise):
            passed, about = desk.way(now, STRIP, entry), desk.ends(now, STRIP, entry)
            assert near([c["mm"] for c in passed], at) and [c["corner"] for c in passed] == corners, passed
            assert near((about["start"]["x"], about["start"]["y"]), start) and (about["clockwise"], about["length"], about["edge"]) == (clockwise, 4350, "under"), about
        entry = new()
        goes(entry, first, (300, y), (names + names)[:len(first)], True)
        assert near([entry_["x"] for entry_ in desk.way(now, STRIP, entry)][:4], [-565, -565, 565, 565])
        desk.start_at(now, STRIP, entry, 0)
        goes(entry, around, (-565, y), (names[1:] + names)[:len(around)], True)
        entry = new()
        assert desk.reorder(now, STRIP, entry, 3, 1)
        goes(entry, third, (565, -y), ["back left", "front left", "front right", "back right"], False)
        entry = new()
        assert desk.reorder(now, STRIP, entry, 2, 0)
        goes(entry, second, (-565, -y), ["front left", "front right", "back right", "back left", "front left"][:len(second)], False)
        entry = new()
        assert not desk.reorder(now, STRIP, entry, 2, 3) and entry == new()
        assert desk.reorder(now, STRIP, entry, 0, 2)
        goes(entry, third, (-565, -y), names[2:] + names[:2], True)
        entry = new()
        assert desk.reorder(now, STRIP, entry, len(first) + 1, 1)
        about = desk.ends(now, STRIP, entry)
        assert (about["laid"], about["length"], about["end"]["corner"], about["end"]["mm"]) == (865, 4350, "front left", 0), about
    entry = {"id": STRIP.id, "x": 0, "y": 0, "angle": 0, "on": True, "length": 900, "bends": [200, -500]}
    desk.set_start(now, STRIP, entry, (-300, 0))

    def lies(entry, *places):
        about = desk.ends(now, STRIP, entry)
        assert near([about[tip][at] for tip in ("start", "end") for at in "xy"], [v for place in places for v in place]) and about["length"] == 900, about
    moved, one, two = (copy.deepcopy(entry) for _ in range(3))
    lies(entry, (-300, 0), (300, 300))
    assert desk.reorder(now, STRIP, moved, 2, 1) and moved["bends"] == [-300, 500]
    lies(moved, (-300, 0), (400, -200))
    desk.start_at(now, STRIP, one, 0)
    lies(one, (-100, 0), (500, 300))
    desk.start_at(now, STRIP, two, 1)
    lies(two, (-100, 300), (800, 300))
    assert desk.reorder(now, STRIP, entry, 0, 2)
    lies(entry, (300, 300), (-300, 0))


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
        line = desk.Edge(now, STRIP, what).sides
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


def clicks(now, entry, order, scatter=0., dice=random):
    at = chips(now, entry)
    return [(chip, tuple(v + dice.gauss(0, scatter) for v in at[chip])) for chip in order]


def asked(count):
    answers = []
    for _ in range(count):
        answers.append((locate.ask(STRIP, answers), None))
    return [chip for chip, _ in answers]


def exact():
    now = table()
    assert asked(4) == [0, 86, 33, 62], asked(4)
    for length in (4350, 1000, 8000):
        for way in (True, False):
            true = laid(now, "under", ["back left", 300], way, length)
            blank = {"id": STRIP.id, "on": True, **desk.along(now, STRIP, 4350, "under")}
            result = locate.found(now, STRIP, blank, clicks(now, true, asked(4)))
            assert result["clockwise"] == way and result["start"][0] == "back left" and near((result["start"][1], result["length"], result["pitch"], result["misfit"]),
                                                                                              (300, length, length / 87, 0), .06), result
            locate.take(now, STRIP, blank, result)
            assert max(math.dist(a, b) for a, b in zip(chips(now, blank), chips(now, true))) < .06, (length, way)
            assert "length" not in blank and desk.clean(saved(now, blank)) == (saved(now, blank), [])
    true = laid(now, "under", ["back left", 300], True, 3845)  # the same with the rest of a typed length hanging before
    blank = {"id": STRIP.id, "on": True, **desk.along(now, STRIP, 4350, "under"), "length": 4350}
    desk.set_end(now, STRIP, blank, ["front left", 40])
    blank["hangs"] = True
    locate.take(now, STRIP, blank, locate.found(now, STRIP, blank, clicks(now, true, asked(4))))
    off = max(math.dist(a, b) for a, b in zip(chips(now, blank), chips(now, true)))
    assert off < .06, f"{off:.0f} mm beside the clicks, as if a part still hung down"
    free = {"id": STRIP.id, "x": 0, "y": 0, "angle": 0, "on": True}
    u = [(25 + 50 * chip) / 4350 for chip in asked(4)]
    result = locate.found(now, STRIP, free, [(chip, (-300 + 400 * s, 100 + 300 * s)) for chip, s in zip(asked(4), u)])
    assert near((*result["start"], *result["end"], result["length"]), (-300, 100, 100, 400, 500)), result
    locate.take(now, STRIP, free, result)
    assert near(chips(now, free)[43], (-100, 250), .06), chips(now, free)[43]


def scattered():
    now, dice, off, refused, inside = table(), random.Random(5), [], 0, 0
    blank = {"id": STRIP.id, "on": True, **desk.along(now, STRIP, 4350, "under")}
    line = desk.Edge(now, STRIP, "under")
    for i in range(1000):
        way, begin = i % 2 == 0, dice.uniform(0, line.around)
        true = laid(now, "under", line.name(begin), way)
        try:
            result = locate.found(now, STRIP, blank, clicks(now, true, asked(4), 20, dice))
        except ValueError:
            refused += 1
            continue
        assert result["clockwise"] == way, (true, result)
        end = begin + 4350 * (1 if way else -1)
        errors = [(line.at(result[key]) - at + line.around / 2) % line.around - line.around / 2 for key, at in (("start", begin), ("end", end))]
        off.append(errors)
        inside += abs(errors[0]) <= result["within"]["start"]
    start, end = (math.sqrt(sum(e[k] ** 2 for e in off) / len(off)) for k in (0, 1))
    print(f"      start {start:.1f} mm off, end {end:.1f}, {inside / len(off):.1%} within what is promised, {refused} of 1000 refused")
    assert abs(start / 17.2 - 1) < .1 and abs(end / 16.2 - 1) < .1 and refused < 10 and .93 <= inside / len(off) <= .98


def refused():
    now, dice = table(), random.Random(6)
    entry = laid(now, "under", ["back left", 300])
    good, line = clicks(now, entry, asked(4)), desk.Edge(now, STRIP, "under")
    single = replace(STRIP, columns=1, leds=(Led(0, 0, tuple(led.points[0] for led in STRIP.leds)),))
    bent = {"id": STRIP.id, "x": 0, "y": 0, "angle": 0, "on": True, "bends": [500]}
    x = line.point(line.nearest(*good[2][1]) + 400)
    for device, one, answers in ((STRIP, entry, [*good[:2], (good[2][0], x), good[3]]), (STRIP, entry, [*good[:3], (62, (0, 0))]), (STRIP, entry, good[:3]),
                                 (STRIP, entry, [good[0]] * 5), (single, entry, good), (STRIP, bent, good)):
        try:
            assert not locate.found(now, device, one, answers), answers
        except ValueError as error:
            assert str(error)
    assert locate.ask(single, []) is None
    shares = {}
    for count in (4, 5):
        no = 0
        for _ in range(1000):
            try:
                locate.found(now, STRIP, entry, [(chip, line.point(dice.uniform(0, line.around))) for chip in asked(count)])
            except ValueError:
                no += 1
        shares[count] = no / 1000
    print(f"      clicks at random: refused {shares[4]:.1%} with four answers, {shares[5]:.1%} with five")
    assert shares[4] >= .95 and shares[5] >= .99, shares


def damaged():
    now = table()
    for end in (None, ["back left", 380]):
        entry = laid(now, "under", ["back right", 250])
        desk.set_end(now, STRIP, entry, end)
        data = saved(now, entry)
        assert desk.clean(json.loads(json.dumps(data))) == (data, [])
    junk = [None, True, 7, math.nan, math.inf, "x", "", [], {}, [[]], ["back left"], ["back left", math.nan], ["x", 5], [[], 5], 10 ** 400, "desk"]
    cases = [{**entry, key: j} for key in ("run", "laid") for j in junk]
    cases += [{**entry, "run": {**entry["run"], key: j}} for key in ("edge", "clockwise", "start", "end", "at", "about", "more") for j in junk]
    for case in cases:
        found, trouble = desk.clean(saved(now, case))
        again = desk.clean(json.loads(json.dumps(found, allow_nan=False)))
        assert again == (found, []), case
        kept = found["arrangements"]["A"]["devices"][0]
        chips(now, kept)
        if trouble and "laid" in kept:  # what was damaged is its edge
            assert near(chips(now, kept)[86], chips(now, entry)[86], .05), case


def hangs():
    now = table(1200, 600)
    entry = laid(now, "under", ["back left", 0], clockwise=False)
    desk.set_end(now, STRIP, entry, ["front left", 40])
    spread, entry["hangs"] = chips(now, entry), True
    about, at = desk.ends(now, STRIP, entry), chips(now, entry)
    assert (about["laid"], about["hangs"], about["off"]) == (3845, 505, 0), about
    for chip, place in ((0, (-565, -240)), (5, (-565, 10)), (49, (280, -265)), (76, (-565, 240)), *((n, (-565, 260)) for n in range(77, 87))):
        assert near(at[chip], place), (chip, at[chip])
    data = saved(now, entry)
    assert desk.clean(json.loads(json.dumps(data))) == (data, [])
    assert "hangs" not in desk.clean(saved(now, {**entry, "hangs": 1}))[0]["arrangements"]["A"]["devices"][0]
    desk.set_length(now, STRIP, entry, 3800)
    about = desk.ends(now, STRIP, entry)
    assert (about["hangs"], about["off"]) == (0, 45), about
    desk.set_length(now, STRIP, entry, 4350)
    del entry["hangs"]
    assert chips(now, entry) == spread and near(spread[0], (-565, -265 + 3845 / 87 / 2))


def behind():
    now = table()
    entry = {"id": STRIP.id, "x": 0, "y": 0, "angle": 0, "on": True, "length": 1500, "bends": [200, 1000]}
    desk.set_start(now, STRIP, entry, (0, 0))
    tip = desk.ends(now, STRIP, entry)["end"]
    desk.set_end(now, STRIP, entry, (tip["x"], tip["y"]))
    desk.set_length(now, STRIP, entry, 600)
    desk.set_end(now, STRIP, entry, None)
    about = desk.ends(now, STRIP, entry)
    assert near((about["start"]["x"], about["start"]["y"], about["end"]["x"], about["end"]["y"]), (0, 0, 200, 400)), about
    assert [(at["mm"], at["right"]) for at in desk.way(now, STRIP, entry)] == [(200, True)]
    before = chips(now, entry)
    desk.swap_ends(now, STRIP, entry)
    assert all(near(a, b, .05) for a, b in zip(chips(now, entry), before[::-1]))
    for mm in range(30000, 30101):
        entry = laid(now, "under", ["back left", mm / 100])
        desk.set_end(now, STRIP, entry, ["back right", 0])
        end = desk.ends(now, STRIP, entry)["end"]
        assert near((end["x"], end["y"]), (565, -415)), (mm, end)
    entry = laid(now, "desk", ["back left", 300], length=20000)
    desk.set_end(now, STRIP, entry, ["back left", 400])
    about = desk.ends(now, STRIP, entry)
    assert about["laid"] == 17060 and near((about["end"]["x"], about["end"]["y"]), (-200, -455)), about


if __name__ == "__main__":
    bad = 0
    for part in (clockwise, around, below, walls, ends, swap, point, free, resize, order, old, exact, scattered, refused, damaged, hangs, behind):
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
