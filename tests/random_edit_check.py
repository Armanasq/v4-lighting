#!/usr/bin/env python3
"""A user who does anything, in any order, on the pages Desk and Room: the real window off screen, with made-up devices, real mouse and key events, and what must hold
after every action. No service is started and no device is touched.

    python3 tests/random_edit_check.py                          the lists of actions that once went wrong, then 3 short runs, about 2 minutes
    python3 tests/random_edit_check.py --runs 40 --actions 80   longer, with new seeds from --from on, 2 at once
    python3 tests/random_edit_check.py --about place,undo --runs 20   only these kinds of actions, see User.ODDS
    python3 tests/random_edit_check.py --seed 17 --actions 80   that run again, action by action. --keep 3,7,9 does only these of its actions, --shrink looks for the
                                                                fewest that still go wrong. V4_SHOTS=/some/folder saves a picture where it went wrong

The set of each run is drawn from its seed: a keyboard, a mousepad, one to three strips of .2 to 9 m with 1 to 300 lights, in one piece, with corners, along an edge, behind a
monitor, at a ready-made place or in up to 5 segments, and one or two monitors in the room. Each action has random numbers of its own, so that leaving one out changes no other.

What must always hold, written before the first run. Lengths, angles and places are worked out here, not by the app's own code.
  quiet     nothing in the log, no complaint of QML, no exception
  saved     every number in looks.json is a number and within its limits, and what is there is shown within 1 m around the desk or the walls; an angle from 0 to below 360, a strip of 50 to 20000 mm, a device of 20 to
            3000, a monitor of 50 to 5000, corners in order and inside the strip. Reading the file again changes nothing in it and finds nothing wrong.
  line      the lights of a strip lie on its line, as many as it has, in equal steps of length / number. The line is walked here from its corners: right for a positive number, left for a
            negative one, with the middle of the box around the tape at its place. Along an edge every point is 5 mm outside the desk, 35 inside or 5 inside the walls. Segments add up to the length, or
            the page says by how much they do not, from one light to the next on, and 50 mm at most: nobody measures better
  drawn     what the page draws of a strip is that line, and what it draws of a device is where it is saved, all within .1 mm
  mouse     a drag moves only what was taken, by as much as the mouse in mm within half a pixel, or up to a wall (along one that stands aslant it slides, and that is not measured); with Snap at most 7 pixels aside. The same for a corner and for an end: what was
            under the mouse stays under it. What nobody has placed yet ("New: place me") may get out of the way. A turn is the way that the mouse went around the middle, within .1 degrees or in steps of 15
  let go    after an action nothing is held: the mouse moves without its button and nothing changes. No other button and no key can leave something behind
  escape    Escape during a drag leaves all as it was before, whatever the mouse does afterwards
  steps     one action is one step of Undo if it changed something, else none. At the end as many Undos as steps bring back exactly the first state, and as many Redos the last
  places    a strip that gets another place, a ready-made one or one of the user's own, keeps the length that was typed, and has none if none was. Laid at an own place just after that
            was saved from another strip behind a monitor, at a ready-made place or in segments, it has every corner where that one has it. A name that is taken or empty is refused in words, a
            place that is renamed or deleted moves no strip, and each of these is one step
  reach     after "Whole desk" the middle of every device that stands on the desk is in the picture, and the handle of the chosen one too
  time      a picture during a drag takes 33 ms at most, usually: that is the clock of the window. It is said, and only fails above 250, as other checks may run beside this one
"""
import argparse
import faulthandler
import json
import logging
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ask = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ask.add_argument("--runs", type=int, default=3)
ask.add_argument("--from", type=int, default=1, dest="first")
ask.add_argument("--actions", type=int, default=40)
ask.add_argument("--seed", type=int)
ask.add_argument("--keep", default="")
ask.add_argument("--shrink", action="store_true")
ask.add_argument("--known", action="store_true", help="only the lists of actions that once went wrong")
ask.add_argument("--loud", action="store_true")
ask.add_argument("--about", default="", help="only these kinds of actions, see User.ODDS: place,undo,room")
given = ask.parse_args()


def again(*more, seconds=560):
    """This check with other arguments in a process of its own: (whether it was fine, what it said)."""
    done = subprocess.run([sys.executable, __file__, *map(str, more)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=seconds, env={**os.environ, "V4_INSTANCE": f"random-{os.getpid()}-{random.random()}"})
    return done.returncode == 0, done.stdout


def runs():
    """Everything, two at once."""
    seeds, bad = range(given.first, given.first + given.runs), []
    jobs = [("known", ["--known"])] + [(f"seed {seed}", ["--seed", seed, "--actions", given.actions, "--about", given.about]) for seed in seeds]
    with ThreadPoolExecutor(2) as pool:
        for (name, _), (fine, said) in zip(jobs, pool.map(lambda job: again(*job[1]), jobs)):
            print(said.strip() if name == "known" or not fine else said.strip().splitlines()[-1], flush=True)
            bad += [] if fine else [name]
    print("Random edit check: " + ("FAIL: " + ", ".join(bad) if bad else "PASS"), flush=True)
    return bool(bad)


def shrink():
    """The fewest actions of a run that still break the same rule."""
    def broken(keep):
        said = again("--seed", given.seed, "--actions", given.actions, "--about", given.about, "--keep", ",".join(map(str, keep)))[1]
        return {line.split()[1] for line in said.splitlines() if line.startswith("BREACH")}, said
    keep = list(range(given.actions)) if not given.keep else list(map(int, given.keep.split(",")))
    want, said = broken(keep)
    if not want:
        print("nothing goes wrong")
        return 1
    last = max(int(line.split()[3].rstrip(":")) for line in said.splitlines() if line.startswith("BREACH"))
    keep, size = [i for i in keep if i <= last], 8
    while size:
        at = 0
        while at < len(keep):
            fewer = keep[:at] + keep[at + size:]
            found, now = broken(fewer) if fewer else (set(), "")
            if found & want:
                keep, said = fewer, now
            else:
                at += size
        size //= 2
    print(f"--seed {given.seed} --actions {given.actions} --keep {','.join(map(str, keep))}\n{said}")
    return 0


if given.shrink:
    sys.exit(shrink())
if given.seed is None and not given.known:
    sys.exit(runs())

# One run, in this process

faulthandler.enable()  # where it breaks down or hangs, if it does
faulthandler.dump_traceback_later(400, exit=True)
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"random-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QT_QPA_PLATFORM="offscreen", QSG_RENDER_LOOP="basic")
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

from base64 import b64encode  # noqa: E402
from dataclasses import asdict  # noqa: E402

from v4.core import desk, ipc, looks, scene  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

from PySide6 import QtCore, QtGui, QtTest  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.window import app, lamps  # noqa: E402

catalog.connected = catalog.places = lambda: []
lamps.Lamps._talk = lambda self, question, told: told.update({"lights": [], "families": {}})
Qt, Event, Point = QtCore.Qt, QtCore.QEvent, QtCore.QPointF
noise = []  # what the log, QML or Python complained about


class Listener(logging.Handler):
    def emit(self, record):
        noise.append(record.getMessage())


logging.getLogger().addHandler(Listener(logging.WARNING))
sys.excepthook = lambda *error: noise.append("".join(traceback.format_exception(*error))[-700:])
QtCore.qInstallMessageHandler(lambda kind, where, text: noise.append(text) if ".qml" in text else None)
QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
live, rooms = ipc.Live(), ipc.Live("scene")
K, Y, R, D = (view.rootContext().contextProperty(letter) for letter in "KYRD")
TAPE = 10.


def tape(id, name, count, length):
    return scene.Device(id, name, "strip", float(length), TAPE, 1, count, tuple(scene.Led(0, i, (((i + .5) * length / count, TAPE / 2),)) for i in range(count)))


plugged, everything = [], []


def spin(seconds=0.):
    end = time.monotonic() + seconds
    while True:
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE, "devices": {},
                      "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind, "by": ""} for d in plugged},
                      "colors": {d.id: b64encode(bytes(v for i in range(d.rows * d.columns) for v in ((255, 90, 30) if i * 8 < len(d.leds) else (40, 120, 255)))).decode() for d in plugged}})
        rooms.publish({"devices": [asdict(d) for d in plugged]})
        step()
        if time.monotonic() >= end:
            return
        time.sleep(.005)


def step():
    """One picture of the window: what the mouse wished is done."""
    bridge.tick()
    qt.processEvents()
    QtCore.QCoreApplication.sendPostedEvents(None, Event.DeferredDelete)  # a page that was left goes away, as it does in the loop of the app


# What there is

def data():
    return bridge.store.data


def board(of=None):
    of = of or data()
    return of["desk"]["arrangements"][of["desk"]["current"]]


def entry(id, of=None):
    """As the page has it: also of a device that nobody has placed yet."""
    return next((e for e in (board(of) if of else K.now)["devices"] if e["id"] == id), None)


def state(of=None):
    """All that is saved, without what counts the changes. 5 and 5.0 are the same, and so are 0 and -0."""
    whole = json.dumps({key: value if key != "showing" else {k: v for k, v in value.items() if k != "at"} for key, value in (of or data()).items() if key != "revision"})
    return json.dumps(json.loads(whole, parse_int=float, parse_float=lambda text: float(text) or 0.), sort_keys=True)


def differs(a, b, where=""):
    """The paths in which two states differ."""
    a, b = (json.loads(one) if isinstance(one, str) and not where else one for one in (a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return [path for key in {**a, **b} for path in differs(a.get(key, "(missing)"), b.get(key, "(missing)"), f"{where}.{key}")]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [path for i, (one, two) in enumerate(zip(a, b)) for path in differs(one, two, f"{where}.{i}")]
    return [] if a == b else [f"{where}: {json.dumps(a)[:200]} and {json.dumps(b)[:200]}"]


def steps():
    found = bridge.store.steps
    return len(found.get("done", ())), len(found.get("undone", ()))


def placed(id):
    return any(e["id"] == id for e in board()["devices"])


def last_step():
    done = bridge.store.steps.get("done")
    return json.loads(done[-1])["text"] if done else ""


def device(id):
    return next(d for d in everything if d.id == id)


# Geometry, worked out here

def turned(x, y, angle):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return x * c - y * s, x * s + y * c


def walk(long, bends):
    """The corners of a tape that starts at (0, 0) to the right and turns at these distances from its start: right, which is clockwise with y down, or left where negative."""
    x = y = at = 0.
    heading, found = 0, [(0., 0.)]
    for bend in [*bends, None]:
        to = long if bend is None else abs(bend)
        a, b = ((1, 0), (0, 1), (-1, 0), (0, -1))[heading % 4]
        x, y, at = x + a * (to - at), y + b * (to - at), to
        found.append((x, y))
        heading += 0 if bend is None else 1 if bend > 0 else -1
    return found


def boxed(points):
    """The middle of the box around a tape along these points: it is as wide as the tape on both sides, and at a corner it reaches half its width beyond."""
    xs, ys = [], []
    for i, ((a, b), (c, d)) in enumerate(zip(points, points[1:])):
        u, v = (c > a) - (c < a), (d > b) - (d < b)
        before, after = (0 if i == 0 else TAPE / 2), (0 if i == len(points) - 2 else TAPE / 2)
        xs += [a - u * before, c + u * after] if u else [a - TAPE / 2, a + TAPE / 2]
        ys += [b - v * before, d + v * after] if v else [b - TAPE / 2, b + TAPE / 2]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def lines(one, e):
    """The way of a strip on the desk as saved, [[(x, y, z), ...] for each piece of it], and how many mm its lights are spread over."""
    if "screen" in e:
        s = e["screen"]
        half, low, high = s["size"][0] / 2 - s["inset"], s["z"] + s["inset"], s["z"] + s["size"][1] - s["inset"]
        ring = [(-half, low), (-half, high), (half, high), (half, low)]
        first, way = ("bottom left", "top left", "top right", "bottom right").index(s["corner"]), 1 if s["clockwise"] else -1
        flat = [(*ring[(first + way * i) % 4], ) for i in range(s["sides"] + 1)]
        pieces = [[(x, 0., z) for x, z in flat]]
    elif "segments" in e:
        pieces = [[(*p[:2], p[2] if len(p) > 2 else 0.) for p in part["points"]] for part in e["segments"]]
    else:
        long = e.get("laid", e.get("length", one.width))
        points = walk(long, [b for b in e.get("bends", ()) if abs(b) < long])
        x, y = boxed(points)
        pieces = [[(a - x, b - y, 0.) for a, b in points]]
    whole = sum(math.dist(a, b) for piece in pieces for a, b in zip(piece, piece[1:]))
    spread = e.get("length", whole) if "screen" in e or "segments" in e else e["length"] if e.get("hangs") and "laid" in e and e.get("length", 0) > e["laid"] else whole
    return [[(*(p + q for p, q in zip((e["x"], e["y"]), turned(a, b, e["angle"]))), z) for a, b, z in piece] for piece in pieces], spread


def on_way(pieces, far):
    """The point so many mm along the way; what lies beyond is at its end."""
    for piece in pieces:
        for a, b in zip(piece, piece[1:]):
            long = math.dist(a, b)
            if far <= long and long:
                return tuple(p + (q - p) * far / long for p, q in zip(a, b))
            far -= long
    return pieces[-1][-1]


# What must always hold

class Breach(Exception):
    pass


LIMITS = {"width": (300, 5000), "depth": (200, 3000), "angle": (0, 359.995), "length": (50, 20000), "laid": (1, 20000), "tall": (0, 1000), "spread": (1, 360), "z": (-2000, 3000)}


def numbers(value, where=""):
    """[(path, number)] of all in a tree."""
    if isinstance(value, dict):
        return [found for key, one in value.items() for found in numbers(one, f"{where}.{key}")]
    if isinstance(value, list):
        return [found for i, one in enumerate(value) for found in numbers(one, f"{where}.{i}")]
    return [(where, value)] if type(value) in (int, float) else []


def saved():
    file = json.loads(bridge.store.path.read_text(encoding="utf-8"))
    if state(file) != state():
        return ["the window has other data than the file"]
    wrong = [f"{where} is {value}" for where, value in numbers({"desk": file["desk"], "rooms": file["rooms"], "places": file.get("places", {})}) if not math.isfinite(value) or abs(value) > 2 ** 24]
    clean, problems = looks.clean(json.loads(json.dumps(file)), None)
    if problems or state(clean) != state(file):
        wrong.append(f"read again it is something else: {problems or differs(state(file), state(clean))[:4]}")
    for name, one in file["desk"]["arrangements"].items():
        across, down = one["width"] / 2, one["depth"] / 2
        walls = one.get("room") or [-across - 1000, -down - 1000, across + 1000, down + 1000]
        far = math.hypot(max(map(abs, walls[::2])), max(map(abs, walls[1::2]))) if one.get("turn") else 0
        for key in ("width", "depth"):
            wrong += [] if LIMITS[key][0] <= one[key] <= LIMITS[key][1] else [f"{key} of the desk {one[key]}"]
        for e in one["devices"]:
            left, back, right, front = [-far, -far, far, far] if far else walls
            shown = entry(e["id"]) if name == file["desk"]["current"] and e["id"] in {d.id for d in plugged} else None
            e, follows = shown or e, not shown or "in" in e  # the page and the lights bring what is there between the walls. The file keeps the old place, for when the wall goes back
            wrong += [] if left - 40 <= e["x"] <= right + 40 and back - 40 <= e["y"] <= front + 40 or follows or "screen" in e and "on" in e["screen"] else [f"{name}: {e['id']} at {e['x']}, {e['y']}, outside of {walls}"]
            wrong += [f"{e['id']}: {key} {e[key]}" for key, (low, high) in LIMITS.items() if key in e and not low <= e[key] <= high]
            wrong += [f"{e['id']}: size {e['size']}"] if "size" in e and not all(20 <= v <= 3000 for v in e["size"]) else []
            bends = list(map(abs, e.get("bends", ())))
            wrong += [f"{e['id']}: corners {e['bends']}"] if bends != sorted(set(bends)) else []
            if "screen" in e:
                s = e["screen"]
                wrong += [f"{e['id']}: monitor {s}"] if not (all(50 <= v <= 5000 for v in s["size"]) and 0 <= s["inset"] < min(s["size"]) / 2 and 10 <= s["wall"] <= 1000) else []
    for name, one in file["rooms"]["rooms"].items():
        for t in one["things"]:
            wrong += [f"{name}: {t['name']} {t['size']}"] if not all(1 <= v <= 20000 for v in t["size"]) else []
            wrong += [f"{name}: {t['name']} at {t['x']}, {t['y']}"] if "on" not in t and (abs(t["x"]) > one["width"] / 2 + .1 or abs(t["y"]) > one["depth"] / 2 + .1) else []
    return wrong


def strips():
    """The rules "line" and "drawn"."""
    wrong, now = [], K.now
    shown, lit = {t["id"]: t for t in K.property("things")}, desk.places(data()["desk"], list(plugged), everything=True)
    for one in plugged:
        e, t = entry(one.id), shown.get(one.id)
        if not e or not t:
            wrong.append(f"{one.name} is not on the page")
            continue
        made, place = lit[one.id]
        leds = [points[0] for _, points in scene.on_desk(made, place)]
        if any(abs(a - b) > .02 for a, b in ((t["x"], e["x"]), (t["y"], e["y"]), (t["angle"], e["angle"]), (place.x, e["x"]), (place.y, e["y"]))):
            wrong.append(f"{one.name} is drawn at {t['x']}, {t['y']}, lit at {place} and saved at {e['x']}, {e['y']}")
        if one.kind != "strip":
            continue
        pieces, spread = lines(one, e)
        way = sum(math.dist(a, b) for piece in pieces for a, b in zip(piece, piece[1:]))
        said = any("lights" in part or "density" in part for part in e.get("segments", ()))
        if len(leds) != len(one.leds):
            wrong.append(f"{one.name} has {len(leds)} lights instead of {len(one.leds)}")
        if not said:
            # Where two segments meet, or a cable is between them, it may lie at either end
            off = max((min(math.dist(on_way(pieces, min(way, (i + .5) * spread / len(leds) + by))[:2], led) for by in (0, -.01, .01)), i) for i, led in enumerate(leds))
            if off[0] > .1:
                wrong.append(f"light {off[1]} of {one.name} is {off[0]:.1f} mm beside its place: {json.dumps(e)}")
        else:
            flat = [(a[:2], b[:2]) for piece in pieces for a, b in zip(piece, piece[1:])]
            off = max(min(beside(led, a, b) for a, b in flat) for led in leds)
            wrong += [f"a light of {one.name} is {off:.1f} mm beside its segments"] if off > .1 else []
        if "segments" in e and "length" in e and abs(way - e["length"]) > max(1, min(50, e["length"] / len(one.leds))) and way > 50 and K.property("ids") == [one.id] and not Y.property("now")["trouble"]:
            wrong.append(f"the segments of {one.name} add up to {way:.1f}, its length is {e['length']}")
        run = e.get("run")
        if run and run["at"][:3] == [e["x"], e["y"], e["angle"]] and not now.get("turn"):
            x, y = now["width"] / 2, now["depth"] / 2
            walls = (now.get("room") or [-x - 1000, -y - 1000, x + 1000, y + 1000]) if run["edge"] == "room" else [-x, -y, x, y]
            inside = [-5 if side in run.get("faces", ()) else {"desk": -5, "under": 35, "room": 5}[run["edge"]] for side in ("left", "back", "right", "front")]
            a, b, c, d = (wall + (gap if i < 2 else -gap) for i, (wall, gap) in enumerate(zip(walls, inside)))
            for u, v, _ in pieces[0]:
                gap = max(min(abs(u - a), abs(u - c), abs(v - b), abs(v - d)), a - u, u - c, b - v, v - d)
                if gap > .1:
                    wrong.append(f"{one.name} leaves its edge by {gap:.1f} mm at {u:.0f}, {v:.0f}: {json.dumps(e)}")
                    break
        drawn = [(e["x"] + a, e["y"] + b) for run in t["runs"] for a, b in (turned(*run["a"], e["angle"]), turned(*run["b"], e["angle"]))]
        flat = [(a[:2], b[:2]) for piece in pieces for a, b in zip(piece, piece[1:])]
        off = max((min(beside(p, a, b) for a, b in flat) for p in drawn), default=0)
        wrong += [f"{one.name} is drawn {off:.1f} mm beside its line"] if off > .1 else []
        if not said and spread >= way - .5 and drawn and math.dist(drawn[-1], pieces[-1][-1][:2]) + math.dist(drawn[0], pieces[0][0][:2]) > .2:
            wrong.append(f"{one.name} is drawn from {drawn[0]} to {drawn[-1]}, and lies from {pieces[0][0]} to {pieces[-1][-1]}")
    return wrong


def beside(p, a, b):
    long = math.dist(a, b) ** 2
    share = min(max(((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / long, 0), 1) if long else 0
    return math.dist(p, (a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share))


def held():
    return bool(K.held or K.wish or R.held or R.wish is not None)


# The mouse and the keys

stamp, took = 0, []


def mouse(kind, at, mods=Qt.NoModifier, button=Qt.LeftButton, down=None, quick=False):
    """`down`: the buttons that are down afterwards."""
    global stamp
    stamp += 20 if quick else 1000  # never a double click, if not meant so
    if down is None:
        down = button if kind in (Event.MouseButtonPress, Event.MouseMove) else Qt.NoButton
    event = QtGui.QMouseEvent(kind, at, at, at + Point(view.position()), Qt.NoButton if kind == Event.MouseMove else button, down, mods)
    event.setTimestamp(stamp)
    QtCore.QCoreApplication.sendEvent(view, event)


def hover(at):
    mouse(Event.MouseMove, at, down=Qt.NoButton)


def click(at, mods=Qt.NoModifier, quick=False):
    hover(at)
    mouse(Event.MouseButtonPress, at, mods, quick=quick)
    mouse(Event.MouseButtonRelease, at, mods, quick=quick)
    step()


def key(code, mods=Qt.NoModifier):
    QtTest.QTest.keyClick(view, code, mods)
    step()


def child(name):
    return view.rootObject().findChild(QtCore.QObject, name)


def page():
    """The page Desk, or None. The page of a strip has a desk too, in its picture."""
    table = child("desk from above")
    one = table and table.parentItem().parentItem()
    return one if one and one.property("stage") is not None else None


def spot(x, y):
    """Where this point of the desk is in the window."""
    one = page()
    part, mid, s = one.property("stage"), one.property("mid"), one.property("s")
    return one.mapToScene(Point(part.x() + part.width() / 2 + (x - mid.x()) * s, part.y() + part.height() / 2 + (y - mid.y()) * s))


def mm(at):
    """Which point of the desk is here in the window."""
    one = page()
    p, part, mid, s = one.mapFromScene(at), one.property("stage"), one.property("mid"), one.property("s")
    return (p.x() - part.x() - part.width() / 2) / s + mid.x(), (p.y() - part.y() - part.height() / 2) / s + mid.y()


def scale():
    """Pixels of the window for a mm."""
    return math.dist(*((p.x(), p.y()) for p in (spot(0, 0), spot(1000, 0)))) / 1000


def handle():
    item = child("turn handle")
    return item.mapToScene(Point(item.width() / 2, item.height() / 2)) if item and item.property("visible") else None


def controls():
    """[(name, role, rectangle in the window, interface)] of what is visible, as a screen reader gets it."""
    found, corner, waiting = [], view.mapToGlobal(QtCore.QPoint(0, 0)), [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for one in map(face.child, range(face.childCount())):
            if one and one.isValid() and not one.state().invisible:
                found.append((one.text(QtGui.QAccessible.Name), one.role(), one.rect().translated(-corner), one))
                waiting.append(one)
    return found


def go(where):
    bridge.open("")
    view.rootObject().setProperty("place", where)
    spin(.05)


# What the user does. Each gets random numbers of its own and says what it did

NEVER = "Choose a picture", "Add lights", "Close", "Quit", "Minimize", "Search", "Open", "Export", "Import"  # leads out of the window
GARBAGE = "", " ", "-5", "0", "-0", "1e5", "999999999", "99999", "12,5", "12.5", "30 mm", "12 in", "7cm", "abc", "٣٤", "1/2", "nan", "inf", "-inf", "1e400", "--3", "0,0001", "°", "5°", "100", "45", "90", "3.14159", "120", "250"


class User:
    def __init__(self, seed):
        self.seed, self.size, self.said = seed, (1440, 900), []

    def say(self, text):
        self.said.append(text)

    # On the desk

    def anywhere(self, rng):
        part = page().property("stage")
        return page().mapToScene(Point(part.x() + rng.uniform(.02, .98) * part.width(), part.y() + rng.uniform(.14, .86) * part.height()))

    def on(self, one, rng):
        """A point of this device in the window."""
        e = entry(one.id)
        if one.kind == "strip":
            pieces, _ = lines(one, e)
            way = sum(math.dist(a, b) for piece in pieces for a, b in zip(piece, piece[1:]))
            return spot(*on_way(pieces, rng.random() * way)[:2])
        wide, high = e.get("size", [one.width, one.height])
        x, y = turned(rng.uniform(-.45, .45) * wide, rng.uniform(-.45, .45) * high, e["angle"])
        return spot(e["x"] + x, e["y"] + y)

    def seen(self, at):
        part = page().property("stage")
        p = page().mapFromScene(at)
        return part.x() + 4 < p.x() < part.x() + part.width() - 4 and part.y() + 60 < p.y() < part.y() + part.height() - 60

    def grips(self):
        """[(what it is, where in the window)] of all that the page offers to be pulled."""
        found = [("handle", handle())] if handle() else []
        ids = K.property("ids")
        if len(ids) == 1 and device(ids[0]).kind == "strip" and ids[0] in {d.id for d in plugged}:
            one, now = K.property("one"), Y.property("now")
            if now["way"] == "segments":
                for i, part in enumerate(now["list"]):
                    p = part["points"]
                    found += [("segment", spot((p[0]["x"] + p[1]["x"]) / 2, (p[0]["y"] + p[1]["y"]) / 2))] + [("point", spot(q["x"], q["y"])) for q in p]
            elif not now["way"]:
                found += [(end, spot(one["ends"][end]["x"], one["ends"][end]["y"])) for end in ("start", "end")] + [("corner", spot(c["x"], c["y"])) for c in one["corners"]] * 3
        return [(what, at) for what, at in found if self.seen(at)]

    def do_choose(self, rng):
        one = rng.choice(plugged)
        at = self.on(one, rng)
        if not self.seen(at):
            return self.do_whole(rng)
        mods = Qt.ShiftModifier if rng.random() < .25 else Qt.NoModifier
        self.say(f"click {one.name}{' with Shift' if mods else ''}")
        click(at, mods)

    def do_grip(self, rng):
        grips = self.grips()
        if not grips:
            return self.do_choose(rng)
        kind = rng.choice(sorted({what for what, _ in grips}))
        self.pull(kind, rng.choice([at for what, at in grips if what == kind]), rng)

    def do_drag(self, rng):
        one = rng.choice(plugged)
        at = self.on(one, rng)
        if not self.seen(at):
            return self.do_whole(rng)
        self.pull(one.name, at, rng)

    def pull(self, what, at, rng):
        """Take what is here, somewhere else, and often something comes between."""
        at = at + Point(rng.uniform(-5, 5), rng.uniform(-5, 5)) if what != "handle" else at
        far = Point(at.x() + rng.uniform(-300, 300), at.y() + rng.uniform(-300, 300)) if rng.random() < .75 else Point(rng.uniform(-50, view.width() + 50), rng.uniform(-50, view.height() + 50))
        between = rng.choice(["", "", "", "", "", "escape", "escape", "button", "key", "undo", "size", "unplug", "page", "twice"])
        before, count, moves = state(), steps(), rng.randint(2, 9)
        cut = rng.randint(1, moves)
        self.say(f"pull {what} from {mm(at)[0]:.0f}, {mm(at)[1]:.0f} by {far.x() - at.x():.0f}, {far.y() - at.y():.0f} pixels{', between: ' + between if between else ''}")
        hover(at)
        step()
        was, s = json.loads(before), scale()
        entries = {d.id: json.loads(json.dumps(entry(d.id))) for d in plugged}
        mouse(Event.MouseButtonPress, at)
        step()
        chosen, tips = list(K.property("ids")), K.property("one")
        for i in range(1, moves + 1):
            mouse(Event.MouseMove, at + (far - at) * i / moves)
            if i % 3 == 0:
                mouse(Event.MouseMove, at + (far - at) * i / moves + Point(1, 0))
                mouse(Event.MouseMove, at + (far - at) * i / moves)
            start = time.monotonic()
            step()
            took.append(time.monotonic() - start)
            if i != cut or not between:
                continue
            if between == "escape":
                key(Qt.Key_Escape)
                if state() != before:
                    raise Breach("escape", "Escape during a drag did not bring back what was")
            elif between == "button":
                mouse(Event.MouseButtonPress, at + (far - at) * i / moves, button=Qt.RightButton, down=Qt.LeftButton | Qt.RightButton)
                step()
                mouse(Event.MouseButtonRelease, at + (far - at) * i / moves, button=Qt.RightButton, down=Qt.LeftButton)
            elif between == "key":
                which = rng.choice([Qt.Key_Left, Qt.Key_Down, Qt.Key_R, Qt.Key_BracketLeft, Qt.Key_Tab, Qt.Key_Delete, Qt.Key_A, Qt.Key_Return, Qt.Key_Space, Qt.Key_Plus, Qt.Key_0])
                self.say(f"  key {which.name}")
                key(which)
            elif between == "undo":  # takes back what this drag has done, like Escape. Before the mouse has moved enough to take anything, it is Undo as always
                between = "undo" if K.held else "undo before"
                key(Qt.Key_Z, Qt.ControlModifier)
                before, count = (before, count) if between == "undo" else (state(), steps())
            elif between == "size":
                self.do_size(rng)
            elif between == "unplug":
                self.do_plug(rng)
            elif between == "page":
                key(Qt.Key_Comma, Qt.ControlModifier)
                spin(.05)
            elif between == "twice":  # a press that comes without the release before it, as after another window was in front
                mouse(Event.MouseButtonPress, at + (far - at) * i / moves)
        mouse(Event.MouseButtonRelease, far)
        step()
        if page() is None:
            go("desk")
        if between in ("escape", "undo") and state() != before:
            raise Breach("escape", f"after {between} the mouse still changed something: {last_step()}, {differs(before, state())[:4]}")
        done = steps()[0] - count[0]
        if between != "twice" and done != (state() != before):
            raise Breach("steps", f"one drag is {done} steps: {[json.loads(one)['text'] for one in bridge.store.steps['done'][-3:]]}")
        if not between and done:
            self.follows(entries, was, chosen, tips, at, far, s)

    def follows(self, entries, was, chosen, tips, at, far, s):
        """That a drag did what the mouse did."""
        text, slack = last_step(), .5 / s + .06
        dx, dy = (far.x() - at.x()) / s, (far.y() - at.y()) / s
        for d in plugged:
            if d.id not in chosen and placed(d.id) and entry(d.id) != entries[d.id]:
                raise Breach("mouse", f"{d.name} was not taken and changed: {entries[d.id]}, {entry(d.id)}")
        snap = 7 / s * 1.001 if data()["desk"]["snap"] else 0
        id = chosen[-1]
        old, new = entries[id], entry(id)
        left, back, right, front = board().get("room") or [side * (board()[key] / 2 + 1000) for side in (-1, 1) for key in ("width", "depth")]
        if text.startswith("Move "):
            at_wall, turn = [False, False], board().get("turn", 0)
            for one in chosen:
                x, y = self.reach(one)
                e = entry(one)
                if turn:  # along walls that stand aslant one direction becomes both, so only that it is there is asked
                    a, b = turned(e["x"], e["y"], -turn)
                    aside = max(x, y) * 1.42 + 1
                    if a - aside < left or a + aside > right or b - aside < back or b + aside > front:
                        at_wall = [True, True]
                    continue
                at_wall = [at_wall[0] or e["x"] - x < left + .1 or e["x"] + x > right - .1, at_wall[1] or e["y"] - y < back + .1 or e["y"] + y > front - .1]
            for one in chosen:
                for axis, want, wall in (("x", dx, at_wall[0]), ("y", dy, at_wall[1])):
                    moved = entry(one)[axis] - entries[one][axis]
                    if abs(moved - want) > slack + snap and not (wall and (turn or abs(moved) <= abs(want) + slack + snap)):
                        raise Breach("mouse", f"{device(one).name} moved by {moved:.1f} mm in {axis} and the mouse by {want:.1f}")
        elif text.startswith(("Corner of", "Start of", "End of")) and "segments" not in old and (text.startswith("Corner") or "run" not in old):
            points = [p[:2] for p in lines(device(id), old)[0][0]]
            now = [p[:2] for p in lines(device(id), new)[0][0]]
            k = min(range(1, len(points) - 1), key=lambda i: math.dist(points[i], mm(at)), default=0) if text.startswith("Corner") else 0 if text.startswith("Start") else -1
            free = text.startswith("Corner") or len(points) == 2 or text.startswith("Start") and "laid" not in old
            wide = device(id).height * .71 + 1  # half of the strip itself, turned by any angle, all of which stays inside
            stopped = [any(p[i] < low + wide or p[i] > high - wide for p in now) for i, (low, high) in enumerate(((left, right), (back, front)))]
            aslant = board().get("turn", 0) and any(not (left + wide < a < right - wide and back + wide < b < front - wide) for a, b in (turned(*p, -board()["turn"]) for p in now))
            off = [0 if aslant or stopped[i] and abs(now[k][i] - points[k][i]) <= abs((dx, dy)[i]) + slack + snap else abs(now[k][i] - points[k][i] - (dx, dy)[i]) for i in (0, 1)]
            if free and len(points) == len(now) and max(off) > slack + snap and max(math.dist(p, q) for p, q in zip(points, now)) > 0 and min(math.dist(p, q) for p, q in zip(now, now[1:])) > 2:
                raise Breach("mouse", f"{text}, {[[round(at) for at in p] for p in now]}: it moved by {[round(now[k][i] - points[k][i], 1) for i in (0, 1)]} mm and the mouse by {dx:.1f}, {dy:.1f}")

    def reach(self, id):
        """Half the width and depth of the upright box around a device."""
        one, e = device(id), entry(id)
        w, h = e.get("size", [one.width, one.height])
        if one.kind == "strip":  # the box around it before it is turned
            points = [turned(p[0] - e["x"], p[1] - e["y"], -e["angle"]) for piece in lines(one, e)[0] for p in piece]
            w, h = (2 * max(abs(p[i]) for p in points) + TAPE for i in (0, 1))
        c, s = abs(math.cos(math.radians(e["angle"]))), abs(math.sin(math.radians(e["angle"])))
        return (w * c + h * s) / 2, (w * s + h * c) / 2

    def do_frame(self, rng):
        a, b = self.anywhere(rng), self.anywhere(rng)
        self.say("pull a frame")
        empty = not K.at(*mm(a), 8 / scale()) and not any(math.dist((a.x(), a.y()), (g.x(), g.y())) < 30 for _, g in self.grips())
        mouse(Event.MouseButtonPress, a)
        before = state()  # the press ends typing, and the field that had the keyboard saves its text
        for i in range(1, 4):
            mouse(Event.MouseMove, a + (b - a) * i / 3)
            step()
        mouse(Event.MouseButtonRelease, b)
        step()
        if empty and state() != before:
            raise Breach("mouse", f"a frame changed something: {last_step()}")

    def do_view(self, rng):
        a, before = self.anywhere(rng), state()
        if rng.random() < .6:
            by = rng.choice([-120, 120, 240, -240, 720])
            self.say(f"wheel {by}")
            QtCore.QCoreApplication.sendEvent(view, QtGui.QWheelEvent(a, a + Point(view.position()), QtCore.QPoint(), QtCore.QPoint(0, by), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
        else:
            b = self.anywhere(rng)
            self.say("shift the view with the right button")
            mouse(Event.MouseButtonPress, a, button=Qt.RightButton)
            for i in range(1, 4):
                mouse(Event.MouseMove, a + (b - a) * i / 3, button=Qt.RightButton)
            mouse(Event.MouseButtonRelease, b, button=Qt.RightButton)
        step()
        if state() != before:
            raise Breach("mouse", f"looking around changed something: {last_step()}")

    def do_whole(self, rng):
        self.say("Whole desk")
        page().setProperty("fitted", "desk")
        K.changed.emit()
        step()

    def do_burst(self, rng):
        at = self.on(rng.choice(plugged), rng) if rng.random() < .6 else self.anywhere(rng)
        count = rng.randint(2, 6)
        self.say(f"{count} quick clicks at {mm(at)[0]:.0f}, {mm(at)[1]:.0f}")
        for i in range(count):
            mouse(Event.MouseButtonPress if i % 2 == 0 else Event.MouseButtonDblClick, at, quick=True)
            mouse(Event.MouseButtonRelease, at, quick=True)
        step()

    # Keys

    def do_keys(self, rng):
        which = rng.choice([(Qt.Key_Left, 0), (Qt.Key_Right, 0), (Qt.Key_Up, 0), (Qt.Key_Down, 0), (Qt.Key_Right, 1), (Qt.Key_Down, 1), (Qt.Key_BracketLeft, 0), (Qt.Key_BracketRight, 0), (Qt.Key_R, 0), (Qt.Key_R, 1),
                            (Qt.Key_Tab, 0), (Qt.Key_Tab, 1), (Qt.Key_Space, 0), (Qt.Key_Return, 0), (Qt.Key_Escape, 0), (Qt.Key_Delete, 0), (Qt.Key_Plus, 0), (Qt.Key_Minus, 0), (Qt.Key_0, 0)])
        count = rng.randint(1, 5)
        self.say(f"key {which[0].name}{' with Shift' if which[1] else ''}, {count} times")
        for _ in range(count):
            key(which[0], Qt.ShiftModifier if which[1] else Qt.NoModifier)

    def do_undo(self, rng):
        count, redo = rng.randint(1, 4), rng.random() < .4
        self.say(f"{'redo' if redo else 'undo'} {count} times")
        for _ in range(count):
            key(Qt.Key_Z, Qt.ControlModifier | (Qt.ShiftModifier if redo else Qt.NoModifier))

    # The panel at the side

    def panel(self):
        """What is there to click or type in, in the list and in the panel, or in what lies over the page."""
        s = min(1, view.width() / 1100, view.height() / 700)
        side = QtCore.QRect(int(view.width() - 300 * s), int(80 * s), int(280 * s), int(view.height() - 100 * s))
        there = [c for c in controls() if c[0] and c[3].state().focusable and not any(c[0].startswith(word) for word in NEVER) and not c[3].state().disabled]
        over = [c for c in there if c[1] == QtGui.QAccessible.RadioButton and 300 * s < c[2].center().x() < view.width() - 310 * s and page() and K.property("ids") and c[2].height() > 60 * s]
        return over or [c for c in there if side.contains(c[2].center())]

    def do_scroll(self, rng):
        at, by = Point(view.width() - 100, view.height() * .6), rng.choice([-360, -720, -1440, 360, 1440])
        self.say(f"scroll the panel by {by}")
        QtCore.QCoreApplication.sendEvent(view, QtGui.QWheelEvent(at, at, QtCore.QPoint(), QtCore.QPoint(0, by), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
        spin(.05)

    def do_panel(self, rng):
        if rng.random() < .4:
            self.do_scroll(rng)
        found = [c for c in self.panel() if c[1] != QtGui.QAccessible.EditableText]
        if not found:
            return
        before, count = state(), steps()
        name, _, where, face = rng.choice(found)
        self.say(f"click {name!r}")
        click(Point(where.center()))
        spin(.05)
        done = steps()[0] - count[0]
        if steps()[1] == 0 and count[1] == 0 and done != (state() != before) and not name.startswith(("Undo", "Redo")):
            raise Breach("steps", f"a click on {name!r} is {done} steps: {[json.loads(one)['text'] for one in bridge.store.steps['done'][-3:]]}")

    def do_type(self, rng):
        if rng.random() < .3:
            self.do_scroll(rng)
        found = [c for c in self.panel() if c[1] == QtGui.QAccessible.EditableText]
        if not found:
            return
        name, _, where, face = rng.choice(found)
        text, how = rng.choice(GARBAGE) if rng.random() < .6 else f"{rng.uniform(-60, 200):.1f}", rng.choice(["Return", "Return", "Tab", "Escape", "elsewhere"])
        self.say(f"type {text!r} into {name!r}, then {how}")
        click(Point(where.center()))
        before, count = state(), steps()
        key(Qt.Key_A, Qt.ControlModifier)
        key(Qt.Key_Delete)
        for letter in text:
            if ord(letter) < 128:
                QtTest.QTest.keyClick(view, letter)
            else:
                QtCore.QCoreApplication.sendEvent(view, QtGui.QKeyEvent(Event.KeyPress, 0, Qt.NoModifier, letter))
        if how == "elsewhere":
            QtTest.QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QtCore.QPoint(view.width() - 8, 90))
        else:
            key(getattr(Qt, f"Key_{how}"))
        spin(.05)
        if how == "Escape" and state() != before:
            raise Breach("escape", f"Escape in {name!r} changed something")
        done = steps()[0] - count[0]
        if done != (state() != before):
            raise Breach("steps", f"typing into {name!r} is {done} steps: {[json.loads(one)['text'] for one in bridge.store.steps['done'][-3:]]}")

    # All around

    def do_place(self, rng):
        """Another place for a strip, by the slots of the page: the way there by mouse is in laying_window_check.py."""
        one = rng.choice([d for d in plugged if d.kind == "strip"] or [None])
        if one is None:
            return
        K.select([one.id], "only")
        card = rng.choice(list(Y.property("cards")))
        if rng.random() < .4:
            return self.do_mine(one, rng)
        self.say(f"{one.name}: place {card['label']!r}")
        self.once(lambda: Y.choosePlace(card["key"]), one)

    def once(self, what, *kept):
        """Something about places is one step, and these strips keep their length."""
        before, count, long = state(), steps(), [entry(one.id).get("length") for one in kept]
        what()
        step()
        if steps()[0] - count[0] != (state() != before):
            raise Breach("steps", f"a place is {steps()[0] - count[0]} steps")
        now = [entry(one.id).get("length") for one in kept]
        if now != long:
            raise Breach("places", f"another place made a strip of {long} mm one of {now}")

    def do_mine(self, one, rng):
        """The user's own places: saved, used for another strip, renamed and deleted."""
        own, name = list(data().get("places", {})), rng.choice(["Mine", "Behind the TV", " Mine ", "", "x" * 90, "Regal ü 書", "own:Mine"])
        what, others = rng.choice(["keep", "keep", "lay", "rename", "delete"]), [d for d in plugged if d.kind == "strip" and d is not one]
        self.say(f"{one.name}: {what} an own place {name!r}, there are {own}")
        lies = {d.id: {k: v for k, v in entry(d.id).items() if k != "past"} for d in plugged}
        if what == "keep":
            count, tidy = steps()[0], desk.tidy_name(name)
            self.once(lambda: Y.keepPlace(name), one)
            if (steps()[0] > count) != (tidy not in ("", *own)) or steps()[0] == count and not bridge.message:
                raise Breach("places", f"{name!r} beside {own}: {steps()[0] - count} steps, {bridge.message!r}")
            if steps()[0] > count and others:
                other = rng.choice(others)
                K.select([other.id], "only")
                self.say(f"  {other.name} there too")
                self.once(lambda: Y.choosePlace("own:" + tidy), other)
                a, b = lines(one, entry(one.id))[0], lines(other, entry(other.id))[0]
                if entry(one.id).keys() & {"screen", "segments"} and ([*map(len, a)] != [*map(len, b)] or any(math.dist(p, q) > .1 for m, n in zip(a, b) for p, q in zip(m, n))):
                    raise Breach("places", f"{one.name} lies along {a}, and {other.name} at the same place along {b}")
        elif own and what == "lay":
            self.once(lambda: Y.choosePlace("own:" + rng.choice(own)), one)
        elif own:
            which = rng.choice(own)
            self.once((lambda: Y.renamePlace(which, name)) if what == "rename" else lambda: Y.deletePlace(which))
            if {d.id: {k: v for k, v in entry(d.id).items() if k != "past"} for d in plugged} != lies:
                raise Breach("places", f"{what} {which!r} moved a strip")

    def do_corner(self, rng):
        if len(K.property("ids")) != 1 or Y.property("now")["way"] or device(K.property("ids")[0]).kind != "strip":
            return self.do_choose(rng)
        way, ends = K.property("one")["way"], K.property("one")["ends"]
        if ends["edge"] or not way or rng.random() < .5:
            if ends["edge"]:
                return self.do_grip(rng)
            self.say("add a corner")
            return K.addCorner()
        k, what = rng.randrange(len(way)), rng.choice(["flip", "remove", "start"])
        self.say(f"{what} corner {k + 1}")
        {"flip": K.flipCorner, "remove": K.removeCorner, "start": lambda k: K.startHere(k + 1)}[what](k)

    def do_size(self, rng):
        self.size = rng.choice([(1440, 900), (820, 520), (1100, 700), (1920, 1080), (700, 480), (1000, 1000)])
        self.say(f"the window is {self.size[0]} x {self.size[1]}")
        view.resize(*self.size)
        spin(.05)

    def do_plug(self, rng):
        gone = [d for d in everything if d not in plugged]
        if gone and (rng.random() < .7 or len(plugged) < 3):
            one = rng.choice(gone)
            plugged.append(one)
        else:
            one = rng.choice(plugged)
            plugged.remove(one)
        self.say(f"{'plug in' if one in plugged else 'unplug'} {one.name}")
        settle()

    def do_page(self, rng):
        where = rng.choice(["gear", "room", "studio", "profiles", "settings"])
        self.say(f"to the page {where} and back")
        go(where)
        go("desk")

    def do_own(self, rng):
        """The page of a strip, whose picture has the same things to pull."""
        one = rng.choice([d for d in plugged if d.kind == "strip"] or [None])
        if one is None:
            return
        bridge.open(one.id)
        spin(.05)
        self.say(f"the page of {one.name}, place and hardware:")
        for name, _, where, _ in controls():
            if name == "Place and hardware":
                click(Point(where.center()))
                spin(.05)
                break
        for _ in range(rng.randint(1, 3)):
            marks = [(name, Point(where.center())) for name, _, where, _ in controls() if name.startswith(("Start of the strip", "End of the strip", "Start here in the picture", "Corner ", "Segment ")) and 300 < where.x() < view.width() - 330 and where.width() < 60]
            if not marks:
                break
            (name, at), by, before, count = rng.choice(marks), Point(rng.uniform(-200, 200), rng.uniform(-200, 200)), state(), steps()
            between = rng.choice(["", "", "escape", "unplug"])
            self.say(f"  pull {name.split(',')[0]!r} by {by.x():.0f}, {by.y():.0f}{', between: ' + between if between else ''}")
            hover(at)
            mouse(Event.MouseButtonPress, at)
            for i in range(1, 6):
                mouse(Event.MouseMove, at + by * i / 5)
                step()
                if i == 3 and between == "escape":
                    key(Qt.Key_Escape)
                elif i == 3 and between:
                    self.do_plug(rng)
            mouse(Event.MouseButtonRelease, at + by)
            step()
            if between == "escape" and state() != before:
                raise Breach("escape", f"after Escape on the page of a strip something is not as before: {differs(before, state())[:4]}")
            if not between and steps()[0] - count[0] != (state() != before):
                raise Breach("steps", f"one drag on the page of a strip is {steps()[0] - count[0]} steps")
            if held():
                raise Breach("let-go", "something is still held on the page of a strip")
        go("desk")

    # In the room

    def do_room(self, rng):
        go("room")
        self.say("on the page Room:")
        for _ in range(rng.randint(2, 6)):
            self.in_room(rng)
            spin(.02)
            look(self, "room")
        go("desk")

    def in_room(self, rng):
        s, before, count = min(1, view.width() / 1100, view.height() / 700), state(), steps()
        inside = lambda: Point(rng.uniform(290 * s, view.width() - 330 * s), rng.uniform(130 * s, view.height() - 110 * s))  # noqa: E731
        what = rng.choice(["drag", "drag", "drag", "click", "key", "type", "panel", "add", "turn", "undo", "knob", "knob", "wheel"])
        things = R.property("things")
        if what == "click":
            at = inside()
            self.say(f"  click at {at.x():.0f}, {at.y():.0f}")
            click(at)
        elif what in ("drag", "knob"):
            at, far = inside(), inside()
            if what == "knob":
                R.select(rng.choice(things)["id"])
                step()
                knobs = [(name, where) for name, _, where, _ in controls() if name.startswith("Drag to change the")]
                if not knobs:
                    return
                name, where = rng.choice(knobs)
                at = Point(where.center())
                self.say(f"  {name} of {R.property('one')['name']}")
            between = rng.choice(["", "", "", "escape", "button", "undo", "key", "page"])
            self.say(f"  pull from {at.x():.0f}, {at.y():.0f} to {far.x():.0f}, {far.y():.0f}{', between: ' + between if between else ''}")
            hover(at)
            mouse(Event.MouseButtonPress, at)
            for i in range(1, 6):
                mouse(Event.MouseMove, at + (far - at) * i / 5)
                step()
                if i == 3 and between == "escape":
                    key(Qt.Key_Escape)
                    if state() != before:
                        raise Breach("escape", "Escape during a drag in the room did not bring back what was")
                elif i == 3 and between == "button":
                    mouse(Event.MouseButtonPress, at + (far - at) * i / 5, button=Qt.RightButton, down=Qt.LeftButton | Qt.RightButton)
                    mouse(Event.MouseButtonRelease, at + (far - at) * i / 5, button=Qt.RightButton, down=Qt.LeftButton)
                elif i == 3 and between == "undo":
                    key(Qt.Key_Z, Qt.ControlModifier)
                elif i == 3 and between == "key":
                    key(rng.choice([Qt.Key_Left, Qt.Key_Delete, Qt.Key_R, Qt.Key_PageUp]))
                elif i == 3 and between == "page":
                    key(Qt.Key_Comma, Qt.ControlModifier)
                    spin(.05)
            mouse(Event.MouseButtonRelease, far)
            step()
            if view.rootObject().property("place") != "room":
                go("room")
            if between == "escape" and state() != before:
                raise Breach("escape", f"after Escape the mouse still changed something in the room: {differs(before, state())[:4]}")
            if not between and steps()[0] - count[0] != (state() != before):
                raise Breach("steps", f"one drag in the room is {steps()[0] - count[0]} steps: {[json.loads(one)['text'] for one in bridge.store.steps['done'][-3:]]}")
        elif what == "key":
            which = rng.choice([Qt.Key_Left, Qt.Key_Up, Qt.Key_R, Qt.Key_BracketLeft, Qt.Key_PageUp, Qt.Key_PageDown, Qt.Key_Delete, Qt.Key_Escape, Qt.Key_Tab])
            self.say(f"  key {which.name}")
            key(which)
        elif what == "type":
            self.do_type(rng)
        elif what == "panel":
            self.do_panel(rng)
        elif what == "undo":
            self.do_undo(rng)
        elif what == "add":
            kind = rng.choice(["monitor", "wall strip", "door", "chair", "shelf", "bulb"])
            self.say(f"  add {kind}")
            R.add(kind)
        elif what == "turn" and things:
            R.select(rng.choice(things)["id"])
            self.say(f"  turn {R.property('one')['name']}")
            R.turn(rng.choice([-5, 5, 90, 13]))
        elif what == "wheel":
            QtCore.QCoreApplication.sendEvent(view, QtGui.QWheelEvent(inside(), inside(), QtCore.QPoint(), QtCore.QPoint(0, rng.choice([-240, 240])), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))

    ODDS = {"choose": 8, "grip": 26, "drag": 16, "frame": 2, "view": 4, "whole": 4, "burst": 3, "keys": 8, "undo": 6, "panel": 14, "type": 12, "place": 6, "corner": 8, "size": 3, "plug": 3, "page": 2, "own": 6, "room": 6}

    def act(self, number):
        rng = random.Random(f"{self.seed}:{number}")
        what = rng.choices(*zip(*((what, odds) for what, odds in self.ODDS.items() if not given.about or what in given.about.split(","))))[0]
        getattr(self, f"do_{what}")(rng)


def look(user, where="desk"):
    """Everything that must hold after an action."""
    if noise:
        raise Breach("quiet", " | ".join(noise[:3]))
    if held():
        raise Breach("let-go", f"something is still held: {K.start or R.held}")
    before = state()
    for x, y in ((.4, .4), (.55, .6)):
        hover(Point(view.width() * x, view.height() * y))
        step()
    if state() != before:
        raise Breach("let-go", f"the mouse moves without a button and something changes: {last_step()}")
    wrong = saved()
    if wrong:
        raise Breach("saved", "; ".join(wrong[:3]))
    wrong = strips()
    if wrong:
        raise Breach("line", "; ".join(wrong[:3]))
    if where == "desk" and page() is None:
        go("desk")
    if noise:
        raise Breach("quiet", " | ".join(noise[:3]))


def reach_all(user):
    """The rule "reach"."""
    if K.property("ids"):
        key(Qt.Key_Escape)
    user.do_whole(None)
    part = page().property("stage")
    for d in plugged:
        e = entry(d.id)
        t = next(t for t in K.property("things") if t["id"] == d.id)
        at = page().mapFromScene(spot(e["x"], e["y"]))
        if abs(e["x"]) - t["across"] <= board()["width"] / 2 and abs(e["y"]) - t["down"] <= board()["depth"] / 2 and not t["far"] and not part.contains(at):
            raise Breach("reach", f"{d.name} is at {at.x():.0f}, {at.y():.0f}, outside of the picture")


def settle():
    """Until the window knows what is plugged in."""
    for _ in range(1500):
        spin(.02)
        if set(K.known) == {d.id for d in plugged}:
            return
    raise Breach("quiet", f"after 30 seconds the window knows {sorted(K.known)}")


def set_up(rng):
    """The devices and where they are, from the seed."""
    everything.append(scene.BLACKWIDOW_V4)
    if rng.random() < .6:
        everything.append(scene.GOLIATHUS)
    for i in range(rng.randint(1, 3)):
        long = rng.choice([200, 500, 1000, 1700, 2500, 4350, 5000, 9000, round(rng.uniform(150, 9000))])
        everything.append(tape(f"t:{i}", f"{('First', 'Second', 'Third')[i]} strip", rng.choice([1, 2, 10, 30, 60, 87, 144, 300]), long))
    plugged.extend(everything)
    view.resize(1440, 900)
    view.show()
    view.requestActivate()
    spin(.5)
    bridge.show("Ice Blue")
    go("desk")
    settle()
    K.setSnap(rng.random() < .5)
    for _ in range(rng.randint(1, 2)):
        R.enter()
        R.add("monitor")
        R.leave()
    for d in everything:
        if d.kind != "strip":
            continue
        K.select([d.id], "only")
        way = rng.choice(["", "corners", "corners", "edge", "screen", "place", "segments"])
        if way == "corners":
            for _ in range(rng.randint(1, 3)):
                K.addCorner()
        elif way == "edge":
            K.along(rng.choice(["desk", "under", "room"]))
        elif way == "screen":
            Y.toScreen()
        elif way == "place":
            Y.choosePlace(rng.choice([c["key"] for c in Y.property("cards")]))
        elif way == "segments":
            Y.toSegments()
            for _ in range(rng.randint(0, 4)):
                rng.choice([Y.split, Y.add, Y.addPoint])()
        spin(.02)
    K.select([], "only")
    spin(.1)


def run(seed):
    rng, user, number = random.Random(seed), User(seed), -1
    keep = set(map(int, given.keep.split(","))) if given.keep else range(given.actions)
    try:
        set_up(rng)
        look(user)
        bridge.store.steps.update(done=[], undone=[])  # what follows can be undone, and not what was set up
        first, count = state(), 0
        for number in range(given.actions):
            if number not in keep:
                continue
            at = len(user.said)
            user.act(number)
            spin(.02)
            if given.loud:
                print(f"  {number:3} {'; '.join(user.said[at:])}   [{last_step()}]", flush=True)
            look(user)
            if number % 10 == 9:
                reach_all(user)
        last, made = state(), steps()
        while steps()[1]:  # what was undone and not done again belongs to neither
            bridge.redo()
        far = steps()[0]
        for _ in range(far - made[0]):
            bridge.undo()
        if state() != last:
            raise Breach("steps", f"Redo and Undo do not lead back to the last state: {differs(last, state())[:4]}")
        for _ in range(made[0] - count):
            bridge.undo()
        if state() != first:
            raise Breach("steps", f"{made[0] - count} Undos do not lead back to the first state: {differs(first, state())[:4]}")
        for _ in range(made[0] - count):
            bridge.redo()
        if state() != last:
            raise Breach("steps", f"the Redos do not lead to the last state: {differs(last, state())[:4]}")
        if noise:
            raise Breach("quiet", " | ".join(noise[:3]))
    except Breach as breach:
        rule, why = breach.args
    except Exception:
        rule, why = "quiet", traceback.format_exc()[-1500:]
    else:
        usual, most = (sorted(took)[len(took) // 2] * 1000, max(took) * 1000) if took else (0, 0)
        slow = usual > 250
        print(f"{'FAIL' if slow else 'PASS'}  seed {seed}: {len([n for n in range(given.actions) if n in keep])} actions, {made[0] - count} steps taken back and done again, {len(took)} pictures of drags, usually {usual:.0f} ms, at most {most:.0f}")
        return slow
    print(f"FAIL  seed {seed}: " + ", ".join(f"{d.name} {d.width / 1000:g} m {len(d.leds)}" if d.kind == "strip" else d.name for d in everything))
    print("\n".join(f"      {line}" for line in user.said[-14:]))
    print(f"BREACH {rule} at {max(number, 0)}: {why}", flush=True)
    if os.environ.get("V4_SHOTS"):
        spin(.4)
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/random-{seed}.png")
    return True


# What once went wrong, each as the fewest actions that showed it. The set is always the same: a keyboard, a strip of 1000 mm with 50 lights and one of 2500 mm with 100

SHORT, LONG = tape("t:short", "Short strip", 50, 1000), tape("t:long", "Long strip", 100, 2500)


def lay(id, **how):
    """This device lies so, and nothing else is said about it."""
    with bridge.store.edit("Lay it") as now:
        devices = board(now)["devices"]
        old = next(e for e in devices if e["id"] == id)
        devices[devices.index(old)] = {key: old[key] for key in ("id", "on", "brightness", "mode", "profile", "length") if key in old} | {"x": 0., "y": 0., "angle": 0.} | how
    bridge._apply()
    spin(.03)


def pull(at, x, y, between=None, let_go=True, moves=5):
    """Take what is at this point of the window and pull it by so many mm. `between` is called half-way."""
    far = at + Point(x, y) * scale()
    hover(at)
    step()
    mouse(Event.MouseButtonPress, at)
    for i in range(1, moves + 1):
        mouse(Event.MouseMove, at + (far - at) * i / moves)
        step()
        if between and i == moves // 2 + 1:
            between()
    if let_go:
        mouse(Event.MouseButtonRelease, far)
        step()


def at_corner(k, x=0, y=0):
    """The corner k of the chosen strip in the window, counted from 1, and so many pixels beside it."""
    id = K.property("ids")[0]
    return spot(*lines(device(id), entry(id))[0][0][k][:2]) + Point(x, y)


def find(start):
    """The control with this beginning of its name: (name, middle in the window)."""
    return next(((name, Point(where.center())) for name, _, where, _ in controls() if name.startswith(start)), None)


def until(found, seconds=10):
    """What comes a little later, on a busy computer."""
    end = time.monotonic() + seconds
    while (value := found()) is None and time.monotonic() < end:
        spin(.05)
    return value


def expect(what, found, want):
    if found != want if not isinstance(want, float) else abs(found - want) > .6 / scale() + .06:
        raise Breach("known", f"{what} is {found!r} instead of {want!r}")


def second_button():
    """Left down on the keyboard, pulled, right down, left up, right up: the keyboard hung at the mouse for ever."""
    at = spot(0, 200)
    pull(at, 100, 0, let_go=False)
    here = at + Point(100, 0) * scale()
    for kind, button, down in ((Event.MouseButtonPress, Qt.RightButton, Qt.LeftButton | Qt.RightButton), (Event.MouseButtonRelease, Qt.LeftButton, Qt.RightButton), (Event.MouseButtonRelease, Qt.RightButton, Qt.NoButton)):
        mouse(kind, here, button=button, down=down)
        step()
    expect("the keyboard, pulled by 100 mm,", entry(scene.BLACKWIDOW_V4.id)["x"], 100.)
    expect("what is held", held(), False)


def other_page():
    """Ctrl+, opens the settings while the keyboard is pulled: it was held for ever, and moved with the mouse as soon as the page Desk was back."""
    pull(spot(0, 200), 100, 0, lambda: (key(Qt.Key_Comma, Qt.ControlModifier), spin(.05)))
    expect("what is held", held(), False)


def unplugged():
    """The strip goes away while it is pulled: nothing may stay in the hand. This was fine before too, and stays here for the others."""
    def gone():
        plugged.remove(SHORT)
        for _ in range(100):
            spin(.02)
            if SHORT.id not in K.known:
                return
    lay(SHORT.id, y=-200.)
    pull(spot(-100, -200), 100, 0, gone)
    expect("what is held", held(), False)


def keys_between():
    """An arrow, R and Delete while something is pulled: each was a step of its own in the middle of the drag."""
    count = steps()[0]
    pull(spot(0, 200), 100, 0, lambda: [key(code) for code in (Qt.Key_Left, Qt.Key_R, Qt.Key_Delete)])
    expect("steps of the drag", steps()[0] - count, 1)
    expect("the angle of the keyboard", entry(scene.BLACKWIDOW_V4.id)["angle"], 0.)


def undo_between():
    """Ctrl+Z while something is pulled takes back that drag. It took back the pictures of it so far, and the mouse went on with a new step."""
    before, count = state(), steps()
    pull(spot(0, 200), 100, 0, lambda: key(Qt.Key_Z, Qt.ControlModifier))
    expect("that all is as before", state() == before, True)
    expect("the steps to undo and to redo", steps(), count)


def escape_forgets():
    """Escape while something is pulled left a step to redo: half of a drag that the user did not want."""
    before, count = state(), steps()
    pull(spot(0, 200), 100, 0, lambda: key(Qt.Key_Escape))
    expect("that all is as before", state() == before, True)
    expect("the steps to undo and to redo", steps(), count)


def corner_beside():
    """A corner after 400 of 1000 mm, taken 8 pixels beside its middle and pulled by 100 mm along the first part: it is after 500 then, and the last part has 500 left. It jumped to the mouse first."""
    lay(SHORT.id, y=-200., bends=[400.])
    K.select([SHORT.id], "only")
    step()
    start = lines(SHORT, entry(SHORT.id))[0][0][0]
    pull(at_corner(1, 8, -4), 100, 0)
    expect("the corner", entry(SHORT.id)["bends"][0], 500.)
    expect("the start of the strip", lines(SHORT, entry(SHORT.id))[0][0][0][0], start[0])


def corner_too_far():
    """The same corner pulled by 900 mm: the strip has only 1000, so the corner goes to 999. It stayed where it was, or stopped anywhere on the way."""
    lay(SHORT.id, x=-300., y=-200., bends=[400.])
    K.select([SHORT.id], "only")
    step()
    pull(at_corner(1), 900, 0, moves=2)
    expect("the corner", entry(SHORT.id)["bends"][0], 999.)


def corner_both_ways():
    """A strip of 2500 mm goes 400 to the right, 1600 toward the user and 500 back. Its first corner pulled 1000 to the right and 800 toward the user leaves 1400 and 800, which it has: the corners are at 1400 and
    2200. It went only 499 to the right, as far as was possible while the second part still had its 1600."""
    lay(LONG.id, x=-600., y=300., bends=[400., 2000.])
    K.select([LONG.id], "only")
    step()
    was = lines(LONG, entry(LONG.id))[0][0][0]
    expect("the strip before", lines(LONG, entry(LONG.id))[0][0][1:3], [(was[0] + 400, was[1], 0.), (was[0] + 400, was[1] + 1600, 0.)])
    pull(at_corner(1), 1000, 800)
    expect("the first corner", entry(LONG.id)["bends"][0], 1400.)
    expect("the second corner", entry(LONG.id)["bends"][1], 2200.)


def corner_of_an_edge():
    """A strip around the desk, 1600 x 800 mm, whose back left corner is pulled by 100 mm away: it is free then, the corner is where the mouse is, and the window says so. The corner could not be pulled at all."""
    K.select([LONG.id], "only")
    K.along("desk")
    spin(.05)
    expect("the edge", K.property("one")["ends"]["edge"], "desk")
    expect("a corner to pull", until(lambda: find("Start here in the picture: ")) is not None, True)
    count = steps()[0]
    rows = [c for c in K.property("one")["corners"] if c["rows"]]
    at, before = spot(rows[0]["x"], rows[0]["y"]), (rows[0]["x"], rows[0]["y"])
    by = 100 if before[0] < 0 else -100
    pull(at, by, 0)
    now = [p[:2] for p in lines(LONG, entry(LONG.id))[0][0]]
    expect("the edge", K.property("one")["ends"].get("edge") or "", "")
    expect("the corner, beside where the mouse is,", min(math.dist(p, (before[0] + by, before[1])) for p in now), 0.)
    expect("steps", steps()[0] - count, 1)
    expect("that the window says so", "does not follow the edge of the desk any more" in bridge.message, True)


def slip():
    """A strip on an edge pulled by 20 pixels stays there, and the line below says why."""
    K.select([LONG.id], "only")
    K.along("desk")
    spin(.05)
    before = state()
    (a, b), (c, d) = (p[:2] for p in lines(LONG, entry(LONG.id))[0][0][:2])
    pull(spot((a * 2 + c) / 3, (b * 2 + d) / 3), 20 / scale(), 0, let_go=False)
    said = child("help line").property("text")
    mouse(Event.MouseButtonRelease, spot(0, 0))
    step()
    expect("that all is as before", state() == before, True)
    expect("the line below", said, "Pull it farther to take it off its edge")


def end_in_scale():
    """The end of a strip pulled out beyond the desk: the picture of the whole desk was made smaller at every movement, so that the end ran away from the mouse."""
    lay(SHORT.id, x=200., y=-200.)
    K.select([SHORT.id], "only")
    step()
    was, seen = scale(), []
    pull(at_corner(-1), 600, 0, lambda: seen.append(scale()))
    expect("pixels for 1000 mm", round(seen[0] * 1000, 3), round(was * 1000, 3))


def corner_by_keys():
    """An arrow moves the corner that has the keyboard by 10 mm, Delete takes it away. In the picture it could not have the keyboard, and no way to remove a corner worked at all: also not the button in the list."""
    lay(SHORT.id, y=-200., bends=[400.])
    K.select([SHORT.id], "only")
    step()
    click(at_corner(1))
    key(Qt.Key_Right)
    expect("the corner", entry(SHORT.id)["bends"], [410.])
    key(Qt.Key_Right, Qt.ShiftModifier)
    expect("the corner", entry(SHORT.id)["bends"], [510.])
    key(Qt.Key_Delete)
    expect("the corners", entry(SHORT.id).get("bends", []), [])


def corner_on_its_page():
    """The corner in the picture of the page of the strip: it could only be looked at. The picture keeps its scale while it is pulled."""
    lay(SHORT.id, y=-200., bends=[400.])
    bridge.open(SHORT.id)
    spin(.1)
    click(until(lambda: find("Place and hardware"))[1])
    spin(.1)
    (_, at), (_, start) = until(lambda: find("Corner 1 in the picture")), find("Start of the strip")
    s = math.dist((at.x(), at.y()), (start.x(), start.y())) / 400
    mouse(Event.MouseButtonPress, at)
    for i in range(1, 6):
        mouse(Event.MouseMove, at + Point(20 * i * s, 0))
        step()
    mouse(Event.MouseButtonRelease, at + Point(100 * s, 0))
    step()
    bend = entry(SHORT.id)["bends"][0]
    if abs(bend - 500) > 2 / s:  # the middles of the controls are whole pixels
        raise Breach("known", f"the corner is after {bend} mm instead of 500")


def segments_and_length():
    """A strip of 2500 mm at a place and pulled from there keeps its length and has parts of another one: the page says so and offers their length."""
    K.select([LONG.id], "only")
    Y.toSegments()
    with bridge.store.edit("Another length") as now:
        next(e for e in board(now)["devices"] if e["id"] == LONG.id)["length"] = 3000.
    bridge._apply()
    spin(.05)
    expect("that the page says so", "500 mm longer than its segments" in Y.property("now")["trouble"].replace("50 cm", "500 mm"), True)


def start_of_segments():
    """Three segments, 800 to the right, 800 toward the user and back, whose last corner is then brought 43 pixels to the left of where the first one starts: just where the word Start is 16 pixels
    beside its corner, half of 54 wide. It read "S#rt" there, with the last corner on it. Below there is room for it."""
    lay(LONG.id, x=400., y=-200., bends=[800., 1600.])
    K.select([LONG.id], "only")
    Y.toSegments()
    step()
    points = [part["points"] for part in Y.property("now")["list"]]
    expect("the segments", len(points), 3)
    start = points[0][0]
    Y.grab(2, len(points[2]) - 1)
    Y.drag(start["x"] - 43 / scale(), start["y"], 0)
    K.drop()
    step()
    last = until(lambda: find(f"Corner {len(points[2])} of segment 3"))[1]
    expect("the last corner, pixels left of the start", find("Corner 1 of segment 1")[1].x() - last.x(), 43.)
    todo, plates = [view.contentItem()], []
    for item in todo:
        todo.extend(item.childItems())
        if item.isVisible() and item.property("text") == "Start" and item.parentItem().height() == 26:
            plates.append(item.parentItem().mapRectToScene(QtCore.QRectF(0, 0, item.parentItem().width(), 26)))
    expect("the words Start in the picture", len(plates), 1)
    expect("that the last corner, 14 pixels wide, is free of it", plates[0].intersects(QtCore.QRectF(last.x() - 7, last.y() - 7, 14, 14)), False)


def tab_while_pulling():
    """A segment from (0, -600) to (800, -600) pulled by 100, 50, with Tab pressed on the way: it is from (100, -550) to (900, -550), in one step. Tab went on to its first corner, and that took over
    what the mouse was pulling: it jumped to (100, 50), as if the way of the mouse was a place."""
    lay(LONG.id, x=400., y=-200., bends=[800., 1600.])
    K.select([LONG.id], "only")
    Y.toSegments()
    step()
    ends = lambda: [(point["x"], point["y"]) for point in Y.property("now")["list"][0]["points"]]  # noqa: E731
    (a, b), (c, d) = ends()
    count = steps()[0]
    pull(spot((a + c) / 2, (b + d) / 2), 100, 50, between=lambda: key(Qt.Key_Tab))
    for (x, y), (was_x, was_y) in zip(ends(), ((a, b), (c, d))):
        expect("a corner, across", x, was_x + 100.)
        expect("a corner, toward the user", y, was_y + 50.)
    expect("steps", steps()[0] - count, 1)


def gone_in_the_room():
    """Delete, an arrow and R while a thing is pulled in the room: the thing went away in the user's hand, and an exception with it."""
    go("room")
    R.add("chair")
    spin(.05)
    count, one = steps()[0], R.property("choice")
    _, at = until(lambda: find("Drag to change the"))
    mouse(Event.MouseButtonPress, at)
    for i in range(1, 6):
        mouse(Event.MouseMove, at + Point(6 * i, 0))
        step()
        if i == 3:
            for code in (Qt.Key_Left, Qt.Key_R, Qt.Key_Delete):
                key(code)
    mouse(Event.MouseButtonRelease, at + Point(30, 0))
    step()
    expect("what is chosen", R.property("choice"), one)
    expect("steps", steps()[0] - count <= 1, True)
    expect("what is held", held(), False)


def handle_in_the_room():
    """The handles in the room taken 8 pixels beside their middle, pulled away and back to where they were taken: nothing has changed. The desk turned to the mouse, or grew by what lay between."""
    go("room")
    R.select("desk")
    spin(.6)
    before = R.property("one")
    for what, by in (("angle", Point(60, 5)), ("width", Point(40, 10))):
        at = until(lambda: find(f"Drag to change the {what}"))[1] + Point(8, 6)
        mouse(Event.MouseButtonPress, at)
        for share in (.5, 1, .5, .1, 0):
            mouse(Event.MouseMove, at + by * share)
            step()
        mouse(Event.MouseButtonRelease, at)
        step()
        expect(f"the desk after its {what} was pulled there and back", (R.property("one")["angle"], R.property("one")["size"]), (before["angle"], before["size"]))


def handle_by_keys():
    """An arrow on the handle for the width of the desk makes it 10 mm wider, with Shift 100. A screen reader was offered a button there that did nothing."""
    go("room")
    R.select("desk")
    spin(.3)
    was = R.property("one")["size"][0]
    next(c for c in controls() if c[0] == "Drag to change the width")[3].object().forceActiveFocus()
    key(Qt.Key_Right)
    key(Qt.Key_Right, Qt.ShiftModifier)
    expect("the width of the desk", round(R.property("one")["size"][0] - was), 110)


def dropped_beside():
    """The keyboard dropped 320 mm left of the desk and 340 behind it: "Whole desk" left it under the list at the side."""
    lay(scene.BLACKWIDOW_V4.id, x=-1120., y=-740.)
    page().setProperty("fitted", "desk")
    K.changed.emit()
    step()
    part = page().property("stage")
    expect("that the keyboard is in the picture", part.contains(page().mapFromScene(spot(-1120 - 233, -740))), True)


def words_for_a_place():
    """A strip around the desk was "0, -18.5 cm, 270°" in the list: the middle and the angle of the box around it, which nobody typed."""
    K.select([LONG.id], "only")
    K.along("desk")
    spin(.05)
    thing = next(t for t in K.property("things") if t["id"] == LONG.id)
    expect("where it is", (thing["where"], thing["says"]), ("Around the desk", "Long strip, around the desk"))
    lay(LONG.id, y=-600.)
    new = tape("t:new", "New strip", 60, 4350)  # 4.35 m go around the edge by themselves, and "It is right there" is all that is said about it
    second = tape("t:second", "Second new strip", 60, 4350)  # beside the first one, as that has the edge
    everything.extend((new, second))
    plugged.extend((new, second))
    settle()
    K.select([new.id], "only")
    K.keep()
    step()
    where = {t["id"]: t["where"] for t in K.property("things")}
    for one in (new, second):
        plugged.remove(one)
        everything.remove(one)
    expect("where the new ones are", (where[new.id], where[second.id]), ("Around the desk", "Around the desk"))


def numbers_at_once():
    """A strip of 1000 mm in the middle of the desk ends at 50 cm. Moved by 10 mm: 51 cm. The page showed what was so before the last change, until something else changed."""
    lay(SHORT.id, y=-200.)
    K.select([SHORT.id], "only")
    step()
    expect("the end that the page shows", find("End of the strip")[0], "End of the strip, 50, -20 cm from the middle of the desk")
    K.nudge(10, 0)
    step()
    expect("the end that the page shows", find("End of the strip")[0], "End of the strip, 51, -20 cm from the middle of the desk")


def low_monitor():
    """A monitor in the room with a strip on its back, made 4 cm high: 5 cm is the least that a strip can be behind, so it becomes that. It got 4.6, and was another one when the file was read again."""
    go("room")
    R.add("monitor")
    spin(.05)
    K.select([SHORT.id], "only")
    Y.choosePlace("screen")
    R.setNumber("tall", "4")
    spin(.1)
    expect("the monitor and the strip", (R.property("one")["size"][2], entry(SHORT.id)["screen"]["size"][1]), (50, 50))


def smaller_room():
    """A strip at the right wall, the room made 2.5 m wide, the keyboard moved, and all undone. The strip was left outside, 65 cm behind the wall. The next change put it at the wall without saying so,
    and then Undo found another place than it knew: "There is nothing to go back to", and all steps were lost."""
    K.setRoom(True)
    lay(SHORT.id, x=1900., angle=90.)
    before, count = state(), steps()[0]
    go("room")
    R.setNumber("width", "250")
    lay(scene.BLACKWIDOW_V4.id, y=150.)
    expect("the strip, at the wall", round(entry(SHORT.id, data())["x"]), 1250)
    while steps()[0] > count and not bridge.message.startswith("There is nothing"):
        bridge.undo()
    expect("what is said", bridge.message.split(":")[0], "Undone")
    expect("that all is as before", state() == before, True)


def more_lights():
    """A strip that is made longer gets more lights, and the last frame of the service is still one with fewer: an error, and nothing in the window went on until the next frame."""
    live.publish({**live.read(), "stamp": time.monotonic(), "colors": {SHORT.id: b64encode(bytes(10 * 3)).decode()}})
    step()
    expect("errors", noise, [])


def room_twice():
    """Room, the page of a strip and Room again before the page that was left is deleted, as when somebody clicks on while the window is still busy; then away and back at leisure. Each page left something
    of itself behind in the light of the room, and the third one ended the program inside Qt Quick 3D."""
    go("room")
    for _ in range(3):
        bridge.open(SHORT.id)
        bridge.open("")
        until(lambda: R.open or None)
        spin(.1)
        expect("that the room is alive", (view.rootObject().property("place"), R.open, R.vacant), ("room", True, False))
        bridge.open(SHORT.id)
        until(lambda: R.vacant or None)
        expect("whether the room is gone", (R.open, R.vacant), (False, True))
        bridge.open("")
        spin(.1)


KNOWN = (second_button, other_page, unplugged, keys_between, undo_between, escape_forgets, corner_beside, corner_too_far, corner_both_ways, corner_of_an_edge, slip, end_in_scale, corner_by_keys, corner_on_its_page, segments_and_length,
         start_of_segments, tab_while_pulling, gone_in_the_room, handle_in_the_room, handle_by_keys, dropped_beside, words_for_a_place, numbers_at_once, low_monitor, smaller_room, more_lights, room_twice)


def known():
    """All of them, each from the same state. Which of them went wrong."""
    everything.extend([scene.BLACKWIDOW_V4, SHORT, LONG])
    plugged.extend(everything)
    view.resize(1440, 900)
    view.show()
    view.requestActivate()
    spin(.5)
    bridge.show("Ice Blue")
    go("desk")
    settle()
    K.setSnap(False)
    K.select([d.id for d in everything], "only")
    K.keep()
    lay(scene.BLACKWIDOW_V4.id, y=200.)
    lay(SHORT.id, y=-200.)
    lay(LONG.id, y=-600.)
    count, wrong = steps()[0], []
    for case in KNOWN:
        plugged[:] = everything
        while steps()[0] > count:
            bridge.undo()
        go("desk")
        bridge.store.steps.update(undone=[])
        bridge.say("")
        K.select([], "only")
        page().setProperty("fitted", "desk")
        spin(.05)
        try:
            case()
            look(None)
        except Breach as breach:
            wrong.append(f"FAIL  {case.__name__}: {breach.args[1]}")
        except Exception:
            wrong.append(f"FAIL  {case.__name__}: {traceback.format_exc()[-700:]}")
        noise.clear()
        K.cancel()
        R.cancel()
        mouse(Event.MouseButtonRelease, Point(5, 5))
        step()
        if wrong and os.environ.get("V4_SHOTS") and wrong[-1].startswith(f"FAIL  {case.__name__}"):
            view.grabWindow().save(f"{os.environ['V4_SHOTS']}/known-{case.__name__}.png")
    print("\n".join([*wrong, f"{'FAIL' if wrong else 'PASS'}  {len(KNOWN) - len(wrong)} of {len(KNOWN)} lists of actions that once went wrong are fine"]))
    return bool(wrong)


bad = False
try:
    bad = run(given.seed) if given.seed is not None else known()
finally:
    sys.stdout.flush()
    shutil.rmtree(TMP, ignore_errors=True)
os._exit(bool(bad))
