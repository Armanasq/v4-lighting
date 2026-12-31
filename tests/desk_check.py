#!/usr/bin/env python3
"""Check of the desk as data (v4/core/desk.py): what is kept of a damaged file, and where devices stand. No window, no device.

    /usr/bin/python3 tests/desk_check.py

Pass criteria, written before the first run. Expected values are worked out by hand here and never
come from the app.
  hostile   NaN, infinite, huge, wrong types, duplicates and junk names never raise; the result has only
            finite numbers on the desk, passes through JSON and cleaning again unchanged, and the good
            entry beside the bad ones is kept as it was
  usual     a new arrangement is 1600 x 800 mm; one saved as 1400 x 700 keeps its size
  unknown   a device nobody knows is kept for later and not shown to the lights; unplugging keeps the place
  owner     the owner's devices, on a 1400 x 700 desk: mousepad 23 mm from the front edge, so its middle is
            y = 350 - 23 - 147 = 180; keyboard at (-140, 140) and mouse at (260, 180) wholly on it; the laptop
            behind it, not touching; a 600 mm strip straight behind the desk
  new       eight more devices each get a spot that touches nothing (mousepads aside), wholly on the desk
  strip     a 2412 mm strip, 12 mm wide, laid around a 1400 x 700 desk: the back takes 1412, so 500 are left for
            each side. Its lights at 250, 1206 and 2162 mm are at (-706, -106), (0, -356) and (706, -106).
            A 100 mm strip that turns left at 60 ends 40 mm further from the user. No bend, no length: unchanged
  room      a room from 2000 left to 3000 right and 500 behind to 2500 in front of the middle of a 1400 x 700 desk: a
            100 x 40 lamp put at (9999, 9999) stands at (2950, 2480), at (-9999, -9999) at (-1950, -480); let go 6 mm off
            the right wall it touches it; a new keyboard still goes on the desk; without a room 1 m around the desk
            counts as before; walls through the desk move out to its edge, walls of nonsense are dropped and reported
  aslant    walls 1000 mm from the middle of the desk, turned by 30 degrees: a lamp saved at (1732.05, 1000), 2000 mm straight toward the
            right wall, is read as at (866.03, 500), on that wall. One of 100 x 40 reaches (100 cos 30 + 40 sin 30) / 2 = 53.3 mm toward it,
            so it stands 946.7 mm from the middle, at (819.87, 473.35), before the file is read again and after
  blink     an identified device lights up at most 2 times in any second, and stops by itself
"""
import json, math, sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
from v4.core import desk, scene  # noqa: E402
from v4.core.scene import BLACKWIDOW_V4 as KEYBOARD, GOLIATHUS as PAD, Device, Led, edge  # noqa: E402

SMALL = Device("test:small", "Test bar", "other", 100, 40, 1, 1, (Led(0, 0, ((90, 20),)),))
MOUSE = Device("test:mouse", "Basilisk V3", "mouse", 75, 130, 1, 11, tuple(
    Led(0, i, (p,)) for i, p in enumerate([(37, 30), (37, 95), *((x, y) for x in (6, 69) for y in (45, 65, 85, 105)), (37, 124)])))
STRIP = Device("test:strip", "Light Strip", "strip", 600, 12, 1, 30, tuple(Led(0, i, ((10 + 20 * i, 6),)) for i in range(30)))
HEADSET = Device("test:headset", "Headset Stand", "headset", 120, 120, 1, 8, tuple(
    Led(0, i, ((60 + 48 * math.cos(i * math.pi / 4), 60 + 48 * math.sin(i * math.pi / 4)),)) for i in range(8)))
DOCK = Device("test:dock", "Mouse Dock", "other", 80, 80, 1, 4, tuple(
    Led(0, i, edge(80, 80, 16)[4 * i:4 * i + 5]) for i in range(4)))
LAPTOP = Device("1038:113a", "Laptop keyboard", "keyboard", 397, 330, 6, 17, tuple(
    Led(r, c, ((40 + 19 * c, 60 + 19 * r),)) for r in range(6) for c in range(17)))
BAR = Device("1038:1146", "Laptop light bar", "strip", 300, 8, 1, 6, tuple(Led(0, i, ((25 + 50 * i, 4),)) for i in range(6)))
M99 = Device("04d9:a31c", "MSI M99 Pro", "mouse", 70, 128, 1, 3, tuple(Led(0, i, (p,)) for i, p in enumerate([(35, 118), (35, 80), (35, 25)])))
LONG = Device("test:long", "Strip behind the desk", "strip", 2412, 12, 1, 3, tuple(Led(0, i, ((x, 6),)) for i, x in enumerate((250, 1206, 2162))))
OWNER = [KEYBOARD, PAD, LAPTOP, M99, BAR, LONG]
SIX = [KEYBOARD, PAD, MOUSE, STRIP, HEADSET, DOCK]
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def table_1400():
    """The desk that the numbers above are worked out for."""
    return desk.clean({"arrangements": {"My desk": {"width": 1400, "depth": 700}}, "current": "My desk"})[0]


def on_the_desk(data):
    """Whether data has only the documented fields, with finite numbers on the desk. Written apart from clean()."""
    if set(data) != {"unit", "snap", "current", "arrangements"} or data["unit"] not in ("cm", "mm", "in"):
        return False
    if type(data["snap"]) is not bool or data["current"] not in data["arrangements"]:
        return False
    for name, a in data["arrangements"].items():
        ids = [e["id"] for e in a["devices"]]
        if not (name.strip() and len(name) <= 40 and 300 <= a["width"] <= 5000 and 200 <= a["depth"] <= 3000 and len(ids) == len(set(ids))):
            return False
        for e in a["devices"]:
            numbers = [e[k] for k in ("x", "y", "angle")] + [e.get("length", 50)] + e.get("bends", []) + e.get("size", [])
            if not ({"id", "x", "y", "angle", "on"} <= set(e) <= {"id", "x", "y", "angle", "on", "length", "bends", "size"} and all(type(v) in (int, float) and math.isfinite(v) for v in numbers)
                    and abs(e["x"]) <= a["width"] / 2 + 1000 and abs(e["y"]) <= a["depth"] / 2 + 1000 and 0 <= e["angle"] < 360
                    and type(e["on"]) is bool and type(e["id"]) is str):
                return False
    return True


def data():
    good = {"id": "1532:0287", "x": -100.5, "y": 20, "angle": 90, "on": False}
    nan, inf = math.nan, math.inf
    junk = [None, True, 7, nan, inf, -inf, 1e308, 10 ** 400, "x", "", [], {}, [[]], {"a": 1}, "\ud800", b"x"]
    raws = [{"arrangements": {"A": {"devices": [good, {**good, "id": f"d{i}", key: j}]}}, "current": "A"}
            for i, j in enumerate(junk) for key in ("x", "y", "angle", "on", "id", "length", "bends", "size")]
    raws += [{"arrangements": {"A": {"devices": [good, {**good, "id": "d", "size": [j, 300]}]}}} for j in junk]
    raws += [{"arrangements": {"A": {"devices": [good, {**good, "id": LONG.id, "length": 900, "bends": [j, 5, -5, 1e5, *range(99)]}]}}} for j in junk]
    raws += [{"arrangements": {"A": {key: j, "devices": [good]}}, "current": "A"} for j in junk for key in ("width", "depth")]
    raws += [{"arrangements": {"A": {"devices": [good]}}, key: j} for j in junk for key in ("unit", "snap", "current")]
    raws += [{"arrangements": {"A": {"devices": [j, good, good, j]}}} for j in junk]
    crowd = len(raws)  # from here on the good entry is not expected
    raws += [*junk, *({"arrangements": j} for j in junk), *({"arrangements": {"A": j}} for j in junk),
             *({"arrangements": {"A": {"devices": j}}} for j in junk), {"arrangements": {j: {} for j in (" ", "\n", "x" * 999, 5, None)}},
             {"arrangements": {str(i): {} for i in range(999)}},
             {"arrangements": {"A": {"devices": [{**good, "id": str(i)} for i in range(999)]}}}]
    wrong = []
    for i, raw in enumerate(raws):
        try:
            result, problems = desk.clean(raw)
            again = json.loads(json.dumps(result, allow_nan=False))
            fine = on_the_desk(result) and again == result and desk.clean(again) == (result, [])
            fine = fine and (i >= crowd or good in result["arrangements"]["A"]["devices"])
            desk.places(result, SIX + OWNER[2:]), desk.size(result)
        except Exception as error:
            fine = repr(error)
        if fine is not True:
            wrong.append(f"{str(raw)[:80]}: {fine}")
    bad = {"arrangements": {"A": {"devices": [good, {**good, "id": "d", "x": nan}]}}}
    reported = desk.clean(bad)[1] and not desk.clean(None)[1] and not desk.clean({"arrangements": {"A": {"devices": [good]}}})[1]
    check("hostile", not wrong and reported, "; ".join(wrong[:3]) or f"{len(raws)} bad inputs survived, damage is reported")

    stranger = {"id": "nobody:knows", "x": 500, "y": 200, "angle": 45, "on": True}
    kept, _ = desk.clean({"arrangements": {"A": {"devices": [stranger, good]}}})
    alone = desk.places(kept, [PAD])
    check("unknown", kept["arrangements"]["A"]["devices"] == [stranger, good] and set(alone) == {PAD.id}
          and set(desk.places(kept, [PAD, KEYBOARD])) == {PAD.id}, "kept in place, only connected devices that are on get light")

    def box(device, place):
        """Left, top, right, bottom of a device that is not turned."""
        return (place.x - device.width / 2, place.y - device.height / 2, place.x + device.width / 2, place.y + device.height / 2)

    def touch(a, b):
        return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

    def inside(a, b):
        return a[0] >= b[0] and a[1] >= b[1] and a[2] <= b[2] and a[3] <= b[3]
    usual = [desk.size(data) for data in (desk.clean(None)[0], desk.clean({"arrangements": {"A": {}}, "current": "A"})[0], table_1400())]
    check("usual", usual == [(1600, 800), (1600, 800), (1400, 700)], f"{usual}")
    new = table_1400()
    table = (-700, -350, 700, 350)
    short = replace(LONG, width=600, leds=())
    own = desk.places(new, [KEYBOARD, PAD, LAPTOP, M99, short])
    at = {n: (p.x, p.y, p.angle) for n, (_, p) in own.items()}
    b = {n: box(d, p) for n, (d, p) in own.items()}
    check("owner", at[PAD.id] == (0, 180, 0) and at[KEYBOARD.id] == (-140, 140, 0) and at[M99.id] == (260, 180, 0)
          and inside(b[KEYBOARD.id], b[PAD.id]) and inside(b[M99.id], b[PAD.id]) and inside(b[LAPTOP.id], table)
          and b[LAPTOP.id][3] < b[PAD.id][1] and at[short.id] == (0, -356, 0), f"{at}")
    ten = SIX + [replace(MOUSE, id=f"m{i}") for i in range(4)]
    spots = {n: box(d, p) for n, (d, p) in desk.places(new, ten).items() if n not in (PAD.id, STRIP.id)}
    touching = [(m, n) for m in spots for n in spots if m < n and touch(spots[m], spots[n])]
    check("new", len(spots) == 8 and all(inside(a, table) for a in spots.values()) and not touching, f"touching {touching}")

    device, place = desk.places(new, [LONG])[LONG.id]
    lights = [points[0] for _, points in scene.on_desk(device, place)]
    off = max(math.dist(a, b) for a, b in zip(lights, [(-706, -106), (0, -356), (706, -106)]))
    ends = replace(LONG, width=100, leds=(Led(0, 0, ((0, 6), (100, 6))),))
    (start, end), = (points for _, points in scene.on_desk(desk.shaped(ends, {"bends": [-60]}), scene.Place()))
    turned = (end[0] - start[0], end[1] - start[1])
    check("strip", off < .01 and math.dist(turned, (60, -40)) < .01 and desk.shaped(LONG, {}) == LONG
          and desk.strip(LONG, {})[0] == LONG, f"lights {off:.3f} mm off, left turn ends at {turned}")

    typed = {"arrangements": {"A": {"devices": [{"id": PAD.id, "x": 100, "y": 50, "angle": 90, "on": True, "size": [900, 300]}]}}, "current": "A"}
    device, place = desk.places(desk.clean(typed)[0], [PAD])[PAD.id]  # turned, its 900 mm go from y -400 to 500
    points = [point for _, points in scene.on_desk(device, place) for point in points]
    ends = [f(point[i] for point in points) for f in (min, max) for i in (0, 1)]
    count = len(points)
    step = 2400 / count  # the points go around evenly, so the outermost are at most one step from a corner
    off = max(abs(a - b) for a, b in zip(ends, (-50, -400, 250, 500)))
    check("size", off <= step and (device.width, device.height) == (900, 300) and len(device.leds) == len(PAD.leds)
          and desk.shaped(PAD, {}) is PAD, f"{count} light points, the outermost {off:.1f} mm from the edge measured by hand")

    raw = {"width": 1400, "depth": 700, "room": [-2000, -500, 3000, 2500], "devices": [
        {"id": SMALL.id, "x": 9999, "y": 9999, "angle": 0, "on": True}]}
    home, trouble = desk.clean({"arrangements": {"A": raw}})
    now = home["arrangements"]["A"]
    far = desk.places(home, [SMALL])[SMALL.id][1]
    low = desk.settle(now, SMALL, -9999, -9999, 0)
    x, y, lines = desk.snapped(now, {SMALL.id: SMALL}, SMALL.id, 2944, 1500, 10)
    typed = desk.places(home, [SMALL, KEYBOARD])[KEYBOARD.id][1]
    walls = [desk.clean({"arrangements": {"A": {**raw, "room": r}}}) for r in ([0, 0, 0, 0], [-1e5, -1e5, 1e5, 1e5], "x", [1, 2, 3], [nan] * 4)]
    walls = [(d["arrangements"]["A"].get("room"), bool(p)) for d, p in walls]
    check("room", (far.x, far.y) == (2950, 2480) and (low["x"], low["y"]) == (-1950, -480) and (x, y) == (2950, 1500) and (0, 3000) in lines
          and (typed.x, typed.y) == (-140, 140) and not trouble and desk.clean(home) == (home, [])
          and walls == [([-700, -350, 700, 350], False), ([-10000, -10000, 10000, 10000], False), *[(None, True)] * 3],
          f"{far}, {low}, snapped {x, y, lines}, keyboard {typed}, {walls}")

    outside = {"width": 1400, "depth": 700, "room": [-1000, -1000, 1000, 1000], "turn": 30, "devices": [{"id": SMALL.id, "x": 1732.05, "y": 1000., "angle": 0, "on": True}]}
    read = desk.clean({"arrangements": {"My desk": outside}, "current": "My desk"})[0]["arrangements"]["My desk"]["devices"][0]
    stands = [desk.settle(outside, SMALL, one["x"], one["y"], 0) for one in (outside["devices"][0], read)]
    check("aslant", math.dist((read["x"], read["y"]), (866.03, 500)) < .02 and all(math.dist((one["x"], one["y"]), (819.87, 473.35)) < .02 for one in stands), f"{read['x'], read['y']}, stands at {stands}")

    lit = [bool(desk.blink(i / 100)) for i in range(2000)]
    starts = [i for i in range(1, 2000) if lit[i] and not lit[i - 1]]
    most = max(sum(s <= t < s + 100 for t in starts) for s in range(1900))
    check("blink", lit[0] and most <= 2 and starts and desk.blink(19) is None and desk.blink(-1) is None, f"at most {most} a second")


data()
print("Desk check:", "PASS" if all(results) else "FAIL")
sys.exit(not all(results))
