#!/usr/bin/env python3
"""Check of the regions of the desk and the room (v4/core/regions.py) and of layers that show only there. No window, no device.

    python3 tests/regions_check.py

Pass criteria, written before the first run. Expected values are worked out by hand, never by the app.
  shapes    a box of 200 x 100 around (100, 50) holds (1, 1) and (199, 99) but not (-1, 50) or (100, 101). Turned by 90 degrees it
            goes from 50 to 150 across and from -50 to 150 toward the user: it holds (100, 149), not (160, 50). The ellipse in it
            holds (199, 50) but not the corner (195, 95). An L of 200 x 200 without its back right quarter holds (-50, -50), (-50, 50) and
            (50, 50) but not (50, -50); turned by 90 degrees clockwise the missing quarter is the front right one, so (50, 50) is out, (50, -50) in
  height    a region of the desk holds a strip 60 mm below its top and not a lamp 1 m above; a box of the room from 1000 to 1800 mm holds
            1400, not 900
  half      one light around a pad of 900 x 300: in a box over the left 60 % of it, not in one over the left 40 %
  room      a desk in a room at (500, -1000), its top at 740, turned by 90 degrees: 100 mm right of its middle is (500, -900, 740)
  shown     ten lights 50 mm apart, from -225 to 225: a white layer in a box from -100 to 100 lights those at -75, -25, 25 and 75 and
            no others. After the device moves 100 to the right, those at -100 + 25 ... so numbers 1 to 4 instead of 3 to 6. In an unknown
            region it lights none. Above a red layer the others stay red. Two regions that overlap, the later layer added: both colors there
  lasting   a mouse that keeps one color, 400 mm right of the middle: over a red layer in the box from -100 to 100 and a blue one everywhere
            it is blue. With the red one alone it is dark, and with the box around the mouse it is red
  mesh      1200 x 600 mm at 50 mm has 25 x 13 = 325 nodes, and the ten lights above are at 10 of them; a room of 4000 x 3500 x 2500 at
            500 mm has 9 x 8 x 6 = 432
  kept      damaged regions are dropped and reported, good ones stay, 1000 random ones never raise; a renamed one is renamed in every
            layer; a profile in a file has no regions, so that layer shows everywhere there; old files get no regions and the usual net
"""
import copy
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from v4.core import looks, regions, room, scene  # noqa: E402
from v4.engine.player import Player  # noqa: E402

failed = []


def check(name, good, detail=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:9} {detail}")
    if not good:
        failed.append(name)


def box(x, y, width, depth, angle=0, **more):
    return regions.valid({"on": "desk", "shape": "box", "x": x, "y": y, "width": width, "depth": depth, "angle": angle, **more})


def shapes():
    a, b, c = box(100, 50, 200, 100), box(100, 50, 200, 100, 90), box(100, 50, 200, 100, shape="ellipse")
    corner = [[-100, -100], [0, -100], [0, 0], [100, 0], [100, 100], [-100, 100]]
    d, e = (box(0, 0, 200, 200, angle, shape="polygon", points=corner) for angle in (0, 90))
    wrong = [(region["shape"], region["angle"], point) for region, inside, outside in (
        (a, [(1, 1), (199, 99)], [(-1, 50), (100, 101)]), (b, [(100, 149)], [(160, 50)]), (c, [(199, 50)], [(195, 95)]),
        (d, [(-50, -50), (-50, 50), (50, 50)], [(50, -50)]), (e, [(-50, -50), (-50, 50), (50, -50)], [(50, 50)]))
        for points, expected in ((inside, True), (outside, False)) for point in points if regions.holds(region, *point) != expected]
    check("shapes", not wrong, wrong)
    lamp = regions.valid({"on": "room", "shape": "box", "z": 1000, "height": 800})
    check("height", regions.holds(a, 50, 50, -60) and not regions.holds(a, 50, 50, 1000) and regions.holds(lamp, 0, 0, 1400)
          and not regions.holds(lamp, 0, 0, 900))


ROW = scene.Device("row", "Row", "keyboard", 500, 20, 1, 10, tuple(scene.Led(0, i, ((25. + 50 * i, 10.),)) for i in range(10)))


def data_of(layers, found, x=0., rooms=None):
    raw = {"looks": [{"name": "T", "layers": layers}], "regions": found, "showing": {"look": "T"},
           "desk": {"arrangements": {"D": {"width": 1200, "depth": 600, "devices": [{"id": "row", "x": x, "y": 0, "angle": 0, "on": True}]}}}}
    data, problems = looks.clean({**raw, **({"rooms": rooms} if rooms else {})})
    assert not problems, problems
    return data


def places():
    pad = {"pad": [(0, 0, [(x, y, 0.) for x, y in regions.scene.edge(900, 300, 240)])]}
    pad = {"pad": [(0, 0, [(x - 450, y - 150, 0.) for x, y, _ in pad["pad"][0][2]])]}
    parts = {"regions": {"most": box(-450 + 270, 0, 540, 320), "less": box(-450 + 180, 0, 360, 320)}}
    found = regions.lights(parts, pad)
    check("half", len(found["most"]) == 1 and found["less"] == [], found)
    data = data_of([{"pattern": "sync"}], {})
    data["rooms"], problems = room.clean({"current": "R", "rooms": {"R": {"width": 4000, "depth": 3500, "height": 2500, "things": [
        {"id": "desk", "kind": "desk", "name": "Desk", "x": 500, "y": -1000, "z": 0, "angle": 90, "size": [1200, 600, 740], "desk": "D"}]}}}, data["desk"])
    at = regions.in_room(data, (100, 0, 0))
    check("room", not problems and math.dist(at, (500, -900, 740)) < .01, [round(v, 2) for v in at])
    nodes, apart = regions.mesh(data, regions.standing({"row": (ROW, scene.Place(0, 0))}, {}))
    all_, wide = regions.mesh(data, {}, "room")
    check("mesh", (len(nodes), sum(node[3] for node in nodes), apart) == (325, 10, 50) and (len(all_), wide) == (432, 500),
          f"{len(nodes)} nodes on the desk, {sum(node[3] for node in nodes)} with a light, {len(all_)} in the room")


def shown():
    white, red = {"pattern": "sync", "colors": [0xFFFFFF]}, {"pattern": "sync", "colors": [0xFF0000]}
    zone = {"Zone": box(0, 0, 200, 100), "Right": box(100, 0, 200, 100)}

    def play(layers, x=0.):
        player = Player()
        player.arrange(data_of(layers, zone, x), [ROW], {"row": 0.})
        for i in range(30):
            frame = player.frames(1 + i / 30)["row"]
        return [tuple(frame[i:i + 3]) for i in range(0, 30, 3)]
    masked = {**white, "lights": [{"region": "Zone"}]}
    here, moved, gone = play([masked]), play([masked], 100), play([{**white, "lights": [{"region": "Elsewhere"}]}])
    lit = [[i for i, color in enumerate(colors) if any(color)] for colors in (here, moved, gone)]
    over = play([red, masked])
    both = play([{**red, "lights": [{"region": "Zone"}]}, {"pattern": "sync", "colors": [0x0000FF], "blend": "add", "lights": [{"region": "Right"}]}])
    check("shown", lit == [[3, 4, 5, 6], [1, 2, 3, 4], []] and over == [(255, 255, 255) if 3 <= i <= 6 else (255, 0, 0) for i in range(10)]
          and both == [(0, 0, 0)] * 3 + [(255, 0, 0)] * 2 + [(255, 0, 255)] * 2 + [(0, 0, 255)] * 2 + [(0, 0, 0)],
          f"lit {lit}, over red {over[2:4]}, overlapping {both}")


def lasting():
    mouse = scene.Device("mouse", "Mouse", "mouse", 60, 100, 1, 1, (scene.Led(0, 0, ((30., 50.),)),))
    red, blue = {"pattern": "sync", "colors": [0xFF0000], "lights": [{"region": "Zone"}]}, {"pattern": "sync", "colors": [0x0000FF]}

    def color(layers, x):
        data = data_of(layers, {"Zone": box(x, 0, 200, 200)})
        data["desk"]["arrangements"]["D"]["devices"].append({**data["desk"]["arrangements"]["D"]["devices"][0], "id": "mouse", "x": 400.})
        player = Player()
        player.arrange(data, [ROW, mouse], {"row": 0., "mouse": 0.})
        return player.lasting("mouse")[0]
    found = [color([red, blue], 0), color([red], 0), color([red, blue], 400)]
    check("lasting", found == [0x0000FF, 0, 0xFF0000], [f"{value:06x}" for value in found])


def kept():
    data = data_of([{"pattern": "sync", "lights": [{"region": "Zone"}]}], {"Zone": box(0, 0, 200, 100)})
    bad = {"No shape": {"on": "desk"}, "Huge": box(0, 0, 200, 100) | {"width": 1e9}, "Two points": box(0, 0, 9, 9) | {"shape": "polygon", "points": [[0, 0], [1, 1]]},
           "Not a number": box(0, 0, 9, 9) | {"x": math.nan}, "Text": "x"}
    again, problems = looks.clean({**copy.deepcopy(data), "regions": {**data["regions"], **bad}, "mesh": {"desk": 1, "room": 500}})
    rng, values = random.Random(3), (None, True, "x", -1, 0, 7.5, 1e12, math.inf, [], {}, [[0, 0], [9, 0], [0, 9]], "desk", "room", "box", "polygon")
    for _ in range(1000):
        found = {rng.choice(("a", "b", 5)): {key: rng.choice(values) for key in rng.sample(("on", "shape", "x", "y", "z", "width", "depth", "height", "angle", "points", "color", "shown"), 8)}}
        looks.clean({"looks": data["looks"], "regions": rng.choice((found, None, [], 3)), "mesh": rng.choice(values)}) if "a" in found or "b" in found else None
    file = looks.exported(data, ["T"])
    regions.rename(data, "Zone", "Keys")
    old = looks.clean({"looks": data["looks"]})[0]
    check("kept", list(again["regions"]) == ["Zone"] and again["mesh"] == {"desk": 50, "room": 500} and len(problems) == 6 and list(data["regions"]) == ["Keys"]
          and data["looks"][0]["layers"][0]["lights"] == [{"region": "Keys"}] and "lights" not in file["looks"][0]["layers"][0]
          and old["regions"] == {} and old["mesh"] == {"desk": 50, "room": 500}, problems)


if __name__ == "__main__":
    shapes(), places(), shown(), lasting(), kept()
    print("Regions check:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    sys.exit(bool(failed))
