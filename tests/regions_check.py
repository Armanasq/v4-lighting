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
  edited    a box of 200 x 100 around (100, 50), turned by 90 degrees, has its first corner at (150, -50). Made 300 wide with its left side
            held, which lies at the back at y = -50, it goes to y = 250, so its middle is (100, 100). An L made twice as wide has its points twice as far
            apart. Dragging the last corner of an unturned box, (0, 100), to (-100, 200) leaves the other three where they are and makes it
            300 x 200. A corner added after the first is at (100, 0), and it holds the same places as before; taken away again it is the box.
            Three corners are the least. (37, -81) snaps to (50, -100) on a net of 50 mm
  chosen    on 1200 x 600 at 50 mm: the nodes from (0, 0) to (100, 50) make a box from -25 to 125 and -25 to 75; a ring of 8 nodes
            around (0, 0) holds those 8 of all 325 and not the middle; two nodes apart make two regions, two that touch only by a corner
            two as well; 200 random choices of nodes give regions that hold exactly the chosen ones. In a room 3500 mm deep nodes lie 250 beside
            the middle: (0, 250, 500) and (500, 250, 1000) make a box of 1000 x 500 x 1000 around (250, 250), its lower side at 250
  coarse    a desk of 300 x 200 mm and a room of 1000 x 1000 x 1800 at the widest nets, 500 and 2000 mm: 200 is less than half of 500, so the desk
            has one row of two nodes, at its back edge, and the room one column of two, at its back left corner. The effects see every
            light at one of these nodes and nowhere else, and a region around both nodes of the desk holds its middle. A region around all nodes of
            a room of 20 x 20 x 8 m is made and holds the whole room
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


def edited():
    def near(a, b):
        return len(a) == len(b) and all(math.dist(p, q) < .02 for p, q in zip(a, b))
    turned, flat, corner = box(100, 50, 200, 100, 90), box(100, 50, 200, 100), [[-100, -100], [0, -100], [0, 0], [100, 0], [100, 100], [-100, 100]]
    before = copy.deepcopy(turned), copy.deepcopy(flat)
    wide, ell = regions.resized(turned, 300, 100, (-1, 0)), box(0, 0, 200, 200, shape="polygon", points=corner)
    double, pulled, more = regions.resized(ell, 400, 200), regions.put_corner(flat, 3, -100, 200), regions.add_corner(flat, 0)
    less = regions.drop_corner(more, 1)
    try:
        regions.drop_corner(regions.drop_corner(less, 0), 0)
        least = False
    except ValueError:
        least = True
    places = [(x, y) for x in range(-20, 230, 7) for y in range(-20, 130, 7)]
    found = {"corner": near(regions.outline(turned)[:1], [(150, -50)]), "held": near([(wide["x"], wide["y"])], [(100, 100)]) and wide["width"] == 300,
             "double": near(regions.outline(double), [(2 * x, y) for x, y in corner]),
             "pulled": near(regions.outline(pulled), [(0, 0), (200, 0), (200, 100), (-100, 200)]) and (pulled["width"], pulled["depth"]) == (300, 200),
             "added": near(regions.outline(more)[1:2], [(100, 0)]) and all(regions.holds(more, *p) == regions.holds(flat, *p) for p in places),
             "dropped": near(regions.outline(less), regions.outline(flat)), "least": least, "given ones untouched": (turned, flat) == before,
             "snapped": near([regions.snapped(data_of([{"pattern": "sync"}], {}), 37, -81)], [(50, -100)]),
             "valid": all(regions.valid(region) == region for region in (wide, double, pulled, more, less))}
    check("edited", all(found.values()), [name for name, good in found.items() if not good])


def chosen():
    data = data_of([{"pattern": "sync"}], {})
    every = [node[:3] for node in regions.mesh(data, {})[0]]

    def exact(nodes):
        parts = regions.chosen(data, nodes)
        return {node for node in every if any(regions.holds(part, *node) for part in parts)} == set(nodes)
    block = regions.chosen(data, [node for node in every if 0 <= node[0] <= 100 and 0 <= node[1] <= 50])
    ring = [node for node in every if max(abs(node[0]), abs(node[1])) == 50]
    rng = random.Random(7)
    found = {"block": len(block) == 1 and sorted(regions.outline(block[0])) == [(-25, -25), (-25, 75), (125, -25), (125, 75)],
             "ring": len(ring) == 8 and exact(ring) and len(regions.chosen(data, ring)) == 1,
             "apart": len(regions.chosen(data, [(0, 0, 0), (200, 0, 0)])) == 2, "corner": len(regions.chosen(data, [(0, 0, 0), (50, 50, 0)])) == 2,
             "random": all(exact(rng.sample(every, rng.randint(1, 160))) for _ in range(200)), "none": regions.chosen(data, []) == []}
    data["rooms"] = room.clean({"current": "R", "rooms": {"R": {"width": 4000, "depth": 3500, "height": 2500, "things": []}}}, data["desk"])[0]
    volume, = regions.chosen(data, [(0, 250, 500), (500, 250, 1000)], "room")
    found["room"] = [volume[key] for key in ("on", "x", "y", "z", "width", "depth", "height")] == ["room", 250, 250, 250, 1000, 500, 1000]
    check("chosen", all(found.values()), [name for name, good in found.items() if not good])


def coarse():
    def small(room_, mesh):
        return looks.clean({"looks": [{"name": "T", "layers": []}], "mesh": {**mesh, "effects": ["desk", "room"]}, "desk": {"arrangements": {"D": {"width": 300, "depth": 200, "devices": []}}},
                            "rooms": {"current": "R", "rooms": {"R": {**dict(zip(("width", "depth", "height"), room_)), "things": []}}}})[0]
    data = small((1000, 1000, 1800), {"desk": 500, "room": 2000})
    table, whole = ([node[:3] for node in regions.mesh(data, {}, on)[0]] for on in ("desk", "room"))
    put = regions.followed(data)
    seen = {put((x, y)) for x in range(-150, 151, 10) for y in range(-100, 101, 10)}
    high = {put((x, y, z, 1, 1))[:3] for x in (-400, 400) for y in (-400, 400) for z in (700, 1700)}
    part, = regions.chosen(data, table)
    big = small((20000, 20000, 8000), {"desk": 50, "room": 500})
    hall, = regions.chosen(big, [node[:3] for node in regions.mesh(big, {}, "room")[0]], "room")
    found = {"desk": table == [(-150, -100, 0), (150, -100, 0)], "room": whole == [(-500, -500, 0), (-500, -500, 1800)], "effects": seen == {node[:2] for node in table},
             "in the air": high == set(whole), "region": regions.holds(part, 0, 0), "hall": all(regions.holds(hall, x, y, z) for x in (-9999, 9999) for y in (-9999, 9999) for z in (1, 7999))}
    check("coarse", all(found.values()), [name for name, good in found.items() if not good])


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
    shapes(), places(), shown(), lasting(), edited(), chosen(), coarse(), kept()
    print("Regions check:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    sys.exit(bool(failed))
