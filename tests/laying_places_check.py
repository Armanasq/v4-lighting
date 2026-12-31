#!/usr/bin/env python3
"""Check of the ready-made places for a strip, v4/core/places.py and room.lay(), and of those that the user made. No window, no device. About 15 seconds.

    python3 tests/laying_places_check.py [name ...]

Pass criteria, written before the first run. Expected values are worked out by hand, never by the app, within .02 mm. The room is 4000 x 3500 x 2500. The desk is 1200 x 600
and 740 high, its middle at (0, -1400). Places are said from the middle of its top, so a point (x, y, z) of the room is (x, y + 1400, z - 740).
  ceiling   100 from the walls and 100 below: 3800 + 3300 + 3800 + 3300 = 14200 mm. 142 lights are 100 apart. From the back left clockwise 0 is at (-1850, -250, 1660),
            38 at (1900, -200, 1660), 71 at (1850, 3050, 1660), 109 at (-1900, 3000, 1660), and they shine up. Three sides from the front right the other way begin "To the back"
  door      860 x 1985 on the right wall, 500 right of its middle, which is toward the user. 20 beside it: up 2005 from the floor, 900 across, 2005 down, 4910 in all. 491
            lights are 10 apart: 0 at (1995, 1450, -735), 200 at the corner (1995, 1450, 1265), 245 above the middle of the door (1995, 1900, 1265), 490 at (1995, 2350, -735). They
            shine left, into the room. A door that stands there in the room gives the same
  stairs    three steps of 260 x 180, 900 wide, that go up to the right along the back wall, their middle 240 left of that, so the first at -500: a piece 20 below the front of each step, 5 to 900
            from the wall, to and fro. 27 lights are 99.44 apart: 0 at (-500, -295.28, -580), 9 at (-240, 500.28, -400), 18 at (20, -295.28, -220). They shine left, to who comes up
  shelf     a shelf of the room, 800 x 280 x 2020 with 18 mm boards, 1000 left of the middle at the back wall: six boards 333.67 apart above its bottom. 60 lights, ten on each
            board, 76.4 apart, 20 behind its front: 0 at (-1343.8, -90, -406.33), 10 at the other end of the next (-656.2, -90, -72.67), 59 at (-1343.8, -90, 1262). They
            shine down. When the shelf moves by 100, all of them do
  bed       1600 x 2050 with its head at the left wall, its middle 500 in front of that of the room. Round it 50 inside and 250 above the floor: 1995 out, 1500 across, 1995 back,
            5490 in all. 549 lights: 0 at (-1990, 2650, -490), 199 at the corner (0, 2650, -490), 274 at the middle of its foot (0, 1900, -490). They shine down
  others    round the room at 2000: 14960 mm, and each side shines away from its wall. A line on the wall opposite from (-500, 1200) to (500, 1800) runs from x = 500 to -500, as seen
            from inside the room, and the middle one of three lights is at (0, 3145, 760). The front edge of the desk, upright with 100 free at both ends: ten lights from (-450, 305,
            -12.5). A hexagon of 600 has six sides of 300. A cabinet of 800 x 2000 x 400: 1940 up, 740 across, 1940 down, at its front, and it shines into it, back
  left over a strip of 10 m with 100 lights at the ceiling: 4200 of the way stay without one, it ends at x = -1000 on the front side, and light 99 is at (-950, 3050, 1660). One of
            20 m with 200 lights is 5800 too long: 150 and all after it are at the start again, the end of the way
  follows   the desk goes to (500, -1000), turned by 90: every light stays where it is in the room. The room gets 1000 wider: the strip at the ceiling is at x = +-2400. A strip that somebody
            moved by hand by 100 is no ready-made place any more, but stays in the room when the desk moves after that. Without a room the usual one is assumed
  moments   a ripple of 1000 mm/s from the middle of the desk's top reaches light 0 of the ceiling after 2498.1 ms, light 245 of the door after 3031.5 and light 9 of the stairs after
            684.0, as in laying_check.py: from one picture before to .013 s and two after
  own       a strip round the desk with one side upright, one behind a monitor, one in the room, one free with corners, each kept and given to a strip with another number of
            lights: its line is the same for one as long, and a place gives no strip another length: what was typed stays, and where nothing was typed nothing is. It passes through JSON and cleaning unchanged, in a file of version 2
  damaged   300 kinds of damage never raise, and what comes out is clean. A place of an unknown kind or with an answer out of its limits is dropped or gets the usual answer, and told
  words     every kind can be laid with nothing said, in a room of 2 x 2 x 2 m and in one of 20 x 20 x 6, inside the room and below 40 segments; no name of one place is that of another
"""
import copy
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
sys.dont_write_bytecode = True
ONLY, sys.argv[1:] = sys.argv[1:], []
from laying_check import STRIP, USER, bad, behind, check, looks_with, off, strip, where  # noqa: E402

from v4.core import desk, looks, places, room, scene, segments  # noqa: E402


def lying(count, place, length=None, id="t:place", things=(), **more):
    """All of looks.json with a strip at this place, and the strip."""
    data = looks_with({"id": id, "x": 0, "y": 0, "angle": 0, "on": True, **({"length": length} if length else {})}, things=list(things), at=(0, -1400), **more)
    data["rooms"]["rooms"]["R"].update(width=4000, depth=3500)
    data = looks.clean(data)[0]
    room.lay(data, entry(data, id), place)
    data, problems = looks.clean(json.loads(json.dumps(data)))
    assert not problems, problems
    return data, strip(count, 1000, id)


def entry(data, id="t:place"):
    return next(e for e in data["desk"]["arrangements"][data["desk"]["current"]]["devices"] if e["id"] == id)


def thing(kind, x, y, angle, **more):
    return {"id": kind, "kind": kind, "x": x, "y": y, "angle": angle, **more}


def aims(data, device):
    return {tuple(round(v, 6) + 0. for v in aim) for aim in room.spots(data, [device])[device.id].aims}


def told(data, device, hand, shines, way=None):
    wrong = off(where(data, device), hand)
    found = desk.fits(entry(data, device.id))["way"]
    wrong.update({} if way is None or abs(found - way) < .1 else {"way": found})
    return {**wrong, **({} if aims(data, device) == {shines} else {"shines": aims(data, device)})}


CEILING = {0: (-1850, -250, 1660), 38: (1900, -200, 1660), 71: (1850, 3050, 1660), 109: (-1900, 3000, 1660)}
DOOR, DOORWAY = {"kind": "door", "wall": "right", "across": 500}, {0: (1995, 1450, -735), 200: (1995, 1450, 1265), 245: (1995, 1900, 1265), 490: (1995, 2350, -735)}
STAIRS, STEPS = {"kind": "stairs", "across": -240, "steps": 3}, {0: (-500, -295.28, -580), 9: (-240, 500.28, -400), 18: (20, -295.28, -220)}


def ceiling():
    wrong = told(*lying(142, {"kind": "ceiling"}), CEILING, (0, 0, 1), 14200)
    data, _ = lying(142, three := {"kind": "ceiling", "start": "front right", "clockwise": False, "sides": 3})
    said = places.ways(*room.answered(data, three))
    wrong.update({} if said == {True: "To the left", False: "To the back"} and desk.fits(entry(data))["way"] == 10400 else {"three": said})
    check("ceiling", wrong, "14.2 m in a cove")


def door():
    wrong = told(*lying(491, DOOR), DOORWAY, (-1, 0, 0), 4910)
    wrong.update({("thing", key): at for key, at in told(*lying(491, {"kind": "door", "of": "door"}, things=[thing("door", 1980, 500, 90)]), DOORWAY, (-1, 0, 0), 4910).items()})
    check("door", wrong, "typed, and one of the room")


def stairs():
    check("stairs", told(*lying(27, STAIRS), STEPS, (-1, 0, 0), 3 * 895), "a piece on each step")


def shelf():
    hand, shelf_ = {0: (-1343.8, -90, -406.33), 10: (-656.2, -90, -72.67), 59: (-1343.8, -90, 1262)}, thing("shelf", -1000, -1610, 0)
    data, device = lying(60, {"kind": "shelf", "of": "shelf"}, things=[shelf_])
    wrong = told(data, device, hand, (0, 0, -1), 6 * 764)
    next(t for t in room.now(data)["things"] if t["id"] == "shelf")["x"] += 100
    data = looks.clean(data)[0]
    wrong.update({("moved", key): at for key, at in told(data, device, {i: (x + 100, y, z) for i, (x, y, z) in hand.items()}, (0, 0, -1)).items()})
    check("shelf", wrong, "six boards, and it moves with them")


def bed():
    hand = {0: (-1990, 2650, -490), 199: (0, 2650, -490), 274: (0, 1900, -490)}
    check("bed", told(*lying(549, {"kind": "bed", "of": "bed"}, things=[thing("bed", -975, 500, 270)]), hand, (0, 0, -1), 5490), "round three sides")


def others():
    data, device = lying(100, {"kind": "walls"})
    wrong = {} if aims(data, device) == {(0, 1, 0), (-1, 0, 0), (0, -1, 0), (1, 0, 0)} and desk.fits(entry(data))["way"] == 14960 else {"walls": aims(data, device)}
    for i, side in ((5, (0, 1, 0)), (30, (-1, 0, 0)), (60, (0, -1, 0)), (90, (1, 0, 0))):
        found = tuple(round(v, 6) for v in room.spots(data, [device])[device.id].aims[i])
        wrong.update({} if found == side else {("walls", i): found})
    wrong.update({("line", key): at for key, at in told(*lying(3, {"kind": "line", "wall": "front"}), {1: (0, 3145, 760)}, (0, -1, 0), math.hypot(1000, 600)).items()})
    wrong.update({("edge", key): at for key, at in told(*lying(10, {"kind": "edge", "side": "front", "on": "upright", "gap": 100}), {0: (-450, 305, -12.5), 9: (450, 305, -12.5)}, (0, 1, 0), 1000).items()})
    wrong.update({("shape", key): at for key, at in told(*lying(10, {"kind": "shape"}), {}, (0, 1, 0), 1800).items()})
    data, device = lying(100, {"kind": "cabinet", "wall": "back"})
    wrong.update({("cabinet", key): at for key, at in told(data, device, {}, (0, -1, 0), 1940 * 2 + 740).items()})
    wrong.update({} if {round(y, 2) for _, y, _ in where(data, device)} == {-1750 + 370 + 1400.} else {"front": where(data, device)[0]})
    check("others", wrong, "walls, line, edge, shape, cabinet")


def left_over():
    data, device = lying(100, {"kind": "ceiling"}, 10000)
    wrong, fits = off(where(data, device), {0: CEILING[0], 99: (-950, 3050, 1660)}), desk.fits(entry(data))
    x, y = room.turned(*fits["end"][:2], entry(data)["angle"])
    wrong.update({} if fits["off"] == 4200 and math.dist((x + entry(data)["x"], y + entry(data)["y"]), (-1000, 3050)) < .1 else {"short": fits})
    data, device = lying(200, {"kind": "ceiling"}, 20000)
    wrong.update(off(where(data, device), {150: (-1900, -250, 1660), 199: (-1900, -250, 1660)}))
    wrong.update({} if desk.fits(entry(data))["off"] == -5800 and entry(data)["length"] == 20000 else {"long": desk.fits(entry(data))})
    check("left over", wrong, "4200 mm too short, 5800 too long")


def follows():
    wrong = {}

    def seen(data, device):
        return [light[0] for light in room.spots(data, [device])[device.id].points]
    for by_hand in (False, True):
        data, device = lying(491, DOOR)
        if by_hand:
            entry(data)["x"] += 100
            data = looks.clean(data)[0]
        before = seen(data, device)
        next(t for t in room.now(data)["things"] if t["kind"] == "desk").update(x=500, y=-1000, angle=90)
        data, problems = looks.clean(data)
        far = max(math.dist(a, b) for a, b in zip(before, seen(data, device)))
        wrong.update({} if far < .03 and not problems and ("place" in entry(data)) is not by_hand else {("desk", by_hand): (far, problems, entry(data).get("place"))})
        wrong.update({} if looks.clean(data)[0] == data else {("again", by_hand): "changes when it is read again"})
    data, device = lying(142, {"kind": "ceiling"})
    room.now(data)["width"] = 5000
    wide = {round(abs(x)) for x, y, _ in seen(looks.clean(data)[0], device) if abs(y) < 1600}
    wrong.update({} if wide == {2400} else {"wider": wide})
    data = looks_with({"id": "t:place", "x": 0, "y": 0, "angle": 0, "on": True})
    room.lay(data, entry(data), {"kind": "ceiling"})
    data, problems = looks.clean(data)
    usual = room.starter(data["desk"])
    z = {round(at[2], 1) for at in where(data, device)}
    wrong.update({} if not problems and "place" in entry(data) and z == {usual["height"] - 100 - 740} else {"no room": (problems, z, entry(data))})
    check("follows", wrong, "the desk moves, the room grows, a hand moves it, and no room")


def moments():
    from points_check import RATE, film, player
    wrong, worst = {}, 0
    for place, count, hand in (({"kind": "ceiling"}, 142, CEILING), (DOOR, 491, DOORWAY), (STAIRS, 27, STEPS)):
        data, device = lying(count, place)
        looks.add(data, "Test", [{"pattern": "ripple", "speed": 1000., "room": 1, "crests": 1, "colors": [0xFFFFFF]}])
        looks.show(data, "Test")
        play = player(data, [scene.BLACKWIDOW_V4, device])
        seen = film(play, (0, 0), 4)[device.id]
        for i, at in hand.items():
            late = next(n for n, v in enumerate(seen[i]) if v != seen[i][0]) / RATE - math.hypot(*at) / 1000
            worst = max(worst, late, key=abs)
            wrong.update({} if -1 / RATE <= late <= .013 + 2 / RATE else {(place["kind"], i): late})
        play.close()
    known = [math.hypot(*at) for at in (CEILING[0], DOORWAY[245], STEPS[9])]
    wrong.update({} if all(abs(a - b) < .06 for a, b in zip(known, (2498.1, 3031.5, 684.0))) else {"hand": known})
    check("moments", wrong, f"the farthest off by {worst * 1000:.1f} ms")


def ways():
    """Some strips by name, as (data, device)."""
    free = {"id": "t:free", "x": 100, "y": 50, "angle": 30, "on": True, "length": 1700, "bends": [500, -900]}
    return {"desk": (looks_with(behind()), STRIP), "room": lying(142, {"kind": "ceiling"}), "free": (looks_with(free), strip(34, 1700, "t:free")),
            "monitor": (looks_with({"id": USER.id, "on": True, "angle": 0, **desk.behind_screen(desk.DEFAULT["arrangements"]["My desk"], USER, size=(597, 336))}), USER)}


def own():
    def lies(data, device):
        """Also of a strip that is flat on the desk, for which the engine gets no heights."""
        lifted = room.lifted(data, [device]).get(device.id)
        return [light[0][:3] for light in lifted] if lifted else [(*points[0], 0) for _, points in scene.on_desk(*desk.places(data["desk"], [device])[device.id])]
    wrong = {}
    for name, (data, device) in ways().items():
        kept, other = desk.way_of(entry(data, device.id)), strip(10 * len(device.leds), device.width, "t:other")
        data["places"] = {"Mine": kept}
        data, problems = looks.clean(json.loads(json.dumps(data)))
        wrong.update({} if not problems and data["places"]["Mine"] == kept and data["version"] == 2 else {(name, "kept"): problems or (kept, data["places"])})
        for typed in (None, 5000.):
            arrangement = data["desk"]["arrangements"][data["desk"]["current"]]
            arrangement["devices"] = [e for e in arrangement["devices"] if e["id"] != other.id]
            arrangement["devices"].append({"id": other.id, "x": 5, "y": 5, "angle": 0, "on": True, **({"length": typed} if typed else {})})
            desk.take_place(arrangement, other, entry(data, other.id), data["places"]["Mine"])
            again, problems = looks.clean(data)
            now = entry(again, other.id)
            wrong.update({} if not problems and now.get("length") == typed else {(name, typed): (problems, now)})
            if not typed:  # ten lights where one was: their middle is where that was
                first, second = lies(again, device), lies(again, other)
                gaps = [math.dist(a, [sum(axis) / 10 for axis in zip(*second[10 * i:10 * i + 10])]) for i, a in enumerate(first)]
                corners = sum(gap > .05 for gap in gaps)  # with one in it, the middle of ten is beside the line
                wrong.update({} if corners <= 5 and max(gaps) < 60 else {(name, "line"): (corners, max(gaps))})
    check("own", wrong, ", ".join(ways()))


def damaged():
    data, _ = lying(142, {"kind": "door", "wall": "left", "wide": 900, "sides": 3, "clockwise": False})
    data["places"] = {"Mine": desk.way_of(entry(data)), "Desk": desk.way_of(behind())}
    wrong, dice = {}, random.Random(2)
    junk = [None, 0, -1, 1e300, float("nan"), "x", [], {}, [[]], True, "back", [1, 2], {"kind": "door"}, {"kind": ["door"]}, 7.5, "ceiling"]
    for _ in range(300):
        raw = copy.deepcopy(data)
        holder = dice.choice([entry(raw), raw["places"], raw["places"]["Mine"], entry(raw)["place"]])
        key = dice.choice([k for k in holder if k not in ("id", "on")])
        while isinstance(holder[key], (dict, list)) and holder[key] and dice.random() < .7:
            holder = holder[key]
            key = dice.choice(list(holder)) if isinstance(holder, dict) else dice.randrange(len(holder))
        holder[key] = dice.choice(junk)
        cleaned, _ = looks.clean(raw)
        twice, problems = looks.clean(cleaned)
        if problems or twice != cleaned:
            wrong[str(key)] = holder[key], problems
        room.lifted(twice, [strip(5, 100, "t:place")])
    for raw, kept in (({"kind": "moon"}, None), ({"kind": "door", "wide": -5, "sides": 5, "clockwise": 1, "away": 30}, {"kind": "door", "away": 30}), ({"kind": "stairs", "steps": 2.5}, {"kind": "stairs"})):
        wrong.update({} if places.clean(raw) == (kept, False) else {str(raw): places.clean(raw)})
    check("damaged", wrong, "300 kinds")


def words():
    wrong = {}
    for size in ((2000, 2000, 2000), (20000, 20000, 6000)):
        for kind in places.KINDS:
            data = looks_with({"id": "t:place", "x": 0, "y": 0, "angle": 0, "on": True}, things=[], at=(0, 0))
            data["rooms"]["rooms"]["R"].update(zip(("width", "depth", "height"), size))
            data = looks.clean(data)[0]
            room.lay(data, entry(data), {"kind": kind})
            data, problems = looks.clean(data)
            spots = room.spots(data, [strip(50, 1000, "t:place")])["t:place"].points
            inside = all(abs(x) <= size[0] / 2 and abs(y) <= size[1] / 2 and 0 <= z <= size[2] for ((x, y, z),) in spots)
            found = entry(data).get("segments", ())
            wrong.update({} if inside and not problems and "place" in entry(data) and 0 < len(found) <= segments.MOST["segments"] else {(kind, size[0]): (inside, problems, entry(data))})
    names = [kind.label for kind in places.KINDS.values()]
    wrong.update({} if len(set(names)) == len(names) else {"names": names})
    check("words", wrong, f"{len(names)} places")


CHECKS = {"ceiling": ceiling, "door": door, "stairs": stairs, "shelf": shelf, "bed": bed, "others": others, "left over": left_over, "follows": follows, "moments": moments, "own": own,
          "damaged": damaged, "words": words}
if __name__ == "__main__":
    for name, run in CHECKS.items():
        if not ONLY or name in ONLY:
            run()
    print("Laying places check: " + ("FAIL: " + ", ".join(bad) if bad else "PASS"))
    sys.exit(bool(bad))
