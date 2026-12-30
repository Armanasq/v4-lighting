#!/usr/bin/env python3
"""The window for strips that do not lie in one piece at one height, off screen, with real clicks, drags and keys: the page of a strip and the Desk page. What
such a strip means for each light is in laying_check.py. No service is started and no device is touched. About a minute.

    python3 tests/laying_window_check.py          V4_SHOTS=/some/folder also saves screenshots

Pass criteria, written before the first run, worked out by hand. The desk is 1200 x 600, one strip is 4350 mm with 87 lights, the other 1700 mm with 102.
  common    a strip in one piece shows its starting point and its way as before, and none of the pages for a monitor or segments
  ready     one click on "Under it, upright behind" puts the side behind on the upright edge and the others below the desk; one Undo takes it back. Behind, Right, Front and
            Left turn that on and off for one side each
  screen    one click on "Behind a monitor": 27 inches, from the bottom right up, left, down, right. The picture says "Seen from the front" and the line goes from
            (278.5, 148) first up, then to the left (y down from the middle of the picture, 296 high). The way is 1706 mm, so 1700 are 6 mm too short, 0.6 cm, and the last
            light ends 272.5 right of the middle and 130 above the desk, 27.25 and 13 cm. With 1800 it is 94 too long. A button takes the way as the length and nothing is
            said any more. In the common case nothing is typed: the way is the length, also after its inset changed from 20 to 30, which is 80 mm less. 80 mm to the wall and a
            wall of #C8B496 are saved, one step of Undo each. A click on the top left corner in the picture starts it there, and its first way is then down
  parts     "In segments" makes one segment of each straight part, and no light moves by more than .05 mm. The rows can be chosen, moved, turned round, split and
            removed by keyboard and by mouse. Lights said by the user that do not add up to those of the controller are said in words
  drag      a corner of a segment pulled with the mouse ends where the mouse does, within 1 mm of the picture's pixels, as one step of Undo; an arrow key moves it by 10 mm.
            The next segment, which began at this corner, still does. Snapped, a point near the back edge goes beside it, 5 mm outside. Escape during a drag leaves all as it was
  blink     the eye button asks for the lights of this segment alone, "id" and "44-65" on the next line; the service lights exactly these
  one       "One piece again" lays it along the desk
  names     every control that can have the keyboard has a name, in each of these states, at 1440 x 900 and at 820 x 520, and nothing in QML complains
"""
import json
import math
import os
import sys
import tempfile
import time
from base64 import b64encode
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"laying-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QSG_RENDER_LOOP="basic")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # the light itself is only drawn on a real screen or a simulated one, as xvfb is
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

from dataclasses import asdict  # noqa: E402

from v4.core import desk, ipc, scene  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

from PySide6 import QtCore, QtGui, QtTest  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.window import app  # noqa: E402

catalog.connected = lambda: []
bad, complaints = [], []


def strip(id, name, count, length):
    return scene.Device(id, name, "strip", length, 10., 1, count, tuple(scene.Led(0, i, (((i + .5) * length / count, 5.),)) for i in range(count)))


DESK, SCREEN = strip("t:desk", "Desk strip", 87, 4350.), strip("t:screen", "Screen strip", 102, 1700.)
shown, Qt, test = [DESK, SCREEN], QtCore.Qt, QtTest.QTest
QtCore.qInstallMessageHandler(lambda kind, where, text: complaints.append(text) if ".qml" in text else None)
QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
live, rooms = ipc.Live(), ipc.Live("scene")
K, Y = (view.rootContext().contextProperty(letter) for letter in "KY")


def check(name, wrong, said=""):
    """`wrong` is a list of what is not as it should be."""
    wrong = [w for w in wrong if w]
    print(f"{'FAIL' if wrong else 'PASS'}  {name:8} {str(wrong)[:900] if wrong else said}", flush=True)
    bad.extend([name] if wrong else [])


def spin(seconds=.3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                      "devices": {}, "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind} for d in shown},
                      "colors": {d.id: b64encode(bytes(v for i in range(len(d.leds)) for v in ((255, 90, 30) if i < 6 else (40, 120, 255) if i * 2 < len(d.leds) else (30, 220, 120)))).decode() for d in shown}})
        rooms.publish({"devices": [asdict(d) for d in shown]})
        bridge.tick()
        qt.processEvents()
        time.sleep(.01)


def faces():
    waiting = [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                yield child
                waiting.append(child)


def names():
    return [face.text(QtGui.QAccessible.Name) for face in faces()]


def named(name):
    """The last control whose name begins with this."""
    found = [face for face in faces() if face.text(QtGui.QAccessible.Name).startswith(name)]
    if not found:
        raise LookupError(name, [n for n in names() if n][-60:])
    return found[-1]


def middle(name):
    return view.mapFromGlobal(named(name).rect().center())


def click(name, what="Press"):
    """As a screen reader does it, so also where one has to scroll first."""
    named(name).actionInterface().doAction(what)
    spin()


def key(code, how=Qt.NoModifier):
    test.keyClick(view, code, how)
    spin(.15)


def drag(a, b, release=True):
    test.mousePress(view, Qt.LeftButton, Qt.NoModifier, a)
    for i in range(1, 9):
        test.mouseMove(view, a + (b - a) * i / 8)
        spin(.04)
    if release:
        test.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, b)
        spin()


def entry(id):
    now = bridge.store.data["desk"]["arrangements"][bridge.store.data["desk"]["current"]]
    return next(e for e in now["devices"] if e["id"] == id)


def spots(device):
    return [points[0] for _, points in scene.on_desk(*desk.places(bridge.store.data["desk"], [device])[device.id])]


def undone():
    return len(json.loads(bridge.store.history.read_text(encoding="utf-8"))["done"])


def shot(name):
    if os.environ.get("V4_SHOTS"):
        spin(.5)
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/laying-{name}.png")


def unnamed(state):
    """What can have the keyboard and no name, and rows without words."""
    return [f"{state}: {face.role()} at {face.rect().x()}, {face.rect().y()}" for face in faces() if face.state().focusable and not face.text(QtGui.QAccessible.Name).strip()]


def pages(state):
    """All of this state at both sizes, on both pages."""
    found, which = [], K.property("ids")[-1]
    for wide, high in ((820, 520), (1440, 900)):
        view.resize(wide, high)
        for page in ("desk", "device"):
            bridge.open(which) if page == "device" else (bridge.open(""), view.rootObject().setProperty("place", "desk"))
            spin(.4)
            K.select([which], "only")
            spin(.2)
            found += unnamed(f"{state}, {page}, {wide}")
            shot(f"{state}-{page}-{wide}")
    return found


def window():
    view.show()
    view.resize(1440, 900)
    bridge.show("Ice Blue")
    spin(1.)
    for key_, value in (("width", "120"), ("depth", "60")):
        K.setNumber(key_, value)
    for device in shown:
        K.select([device.id], "only")
        K.setNumber("length", str(device.width / 10))
    bridge.open(DESK.id)
    spin(1.)
    calls = []

    K.along("under")
    spin()
    there = names()
    calls += pages("common")
    check("common", [name for name in ("Starting corner", "Start of the strip", "End of the strip", "Turn direction") if not any(n.startswith(name) for n in there)] +
          [n for n in there if n.startswith(("The strip behind", "Segment ", "Surface of", "Monitor"))] + [Y.property("now")["way"]], "as before")

    steps = undone()
    click("Under it, upright behind")
    wrong = [] if entry(DESK.id)["run"].get("faces") == ["back"] and undone() == steps + 1 else [entry(DESK.id), undone() - steps]
    calls += pages("ready")
    bridge.undo()
    spin()
    wrong += ["undo"] if "faces" in entry(DESK.id)["run"] else []
    click("Under it, upright behind")
    click("Left")
    wrong += [entry(DESK.id)["run"]] if entry(DESK.id)["run"]["faces"] != ["back", "left"] else []
    click("Left")
    wrong += [entry(DESK.id)["run"]] if entry(DESK.id)["run"]["faces"] != ["back"] else []
    check("ready", wrong, "the side behind on its edge, one step")

    bridge.open(SCREEN.id)
    spin()
    steps = undone()
    click("Behind a monitor")
    screen, now = entry(SCREEN.id)["screen"], Y.property("now")
    runs = now["view"]["runs"]
    wrong = [] if (screen["corner"], screen["clockwise"], screen["sides"], undone()) == ("bottom right", False, 4, steps + 1) else [screen, undone() - steps]
    Y.setScreen("wide", "59.7"), Y.setScreen("high", "33.6"), K.setNumber("length", "170")
    spin()
    now = Y.property("now")
    runs = now["view"]["runs"]
    wrong += [] if [[round(v, 1) for v in run["b"]] for run in runs] == [[278.5, -148], [-278.5, -148], [-278.5, 148], [272.5, 148]] and runs[0]["a"] == [278.5, 148] else [runs]
    wrong += [] if all(part in now["trouble"] for part in ("0.6 cm shorter", "27.25 cm right", "13 cm above")) else [now["trouble"]]
    wrong += [] if "Seen from the front" in names() or any("seen from the front" in n for n in names()) else ["the picture does not say so"]
    calls += pages("screen")
    bridge.open(SCREEN.id)
    spin()
    K.setNumber("length", "180")
    spin()
    wrong += [] if "9.4 cm longer" in Y.property("now")["trouble"] else [Y.property("now")["trouble"]]
    click("Use 170.6")
    wrong += [] if "length" not in entry(SCREEN.id) and not Y.property("now")["trouble"] else [entry(SCREEN.id), Y.property("now")["trouble"]]
    ways = [Y.property("now")["wayText"]]
    Y.setScreen("inset", "3")
    ways.append(Y.property("now")["wayText"])
    bridge.undo()
    wrong += [] if ways == ["170.6 cm", "162.6 cm"] else [ways]
    steps = undone()
    Y.setScreen("wall", "8")
    Y.setWallColor("#ffC8B496", "")
    spin()
    wrong += [] if (entry(SCREEN.id)["screen"]["wall"], entry(SCREEN.id)["screen"]["wall_color"], undone()) == (80, 0xC8B496, steps + 2) else [entry(SCREEN.id), undone() - steps]
    bridge.undo(), bridge.undo()
    wrong += [] if (entry(SCREEN.id)["screen"]["wall"], entry(SCREEN.id)["screen"]["wall_color"]) == (70, 0xFFFFFF) else [entry(SCREEN.id)]
    click("Start in the picture: Top left")
    now = Y.property("now")
    wrong += [] if entry(SCREEN.id)["screen"]["corner"] == "top left" and now["goes"][1]["label"] == "Down" and now["view"]["runs"][0]["b"][1] > 0 > now["view"]["runs"][0]["a"][1] else [entry(SCREEN.id), now["goes"]]
    check("screen", wrong, "27 inches, 6 mm short, 94 mm over, and from another corner")

    bridge.open(DESK.id)
    spin()
    K.along("under")
    K.setNumber("length", "340")
    spin()
    before = spots(DESK)
    click("In segments")
    off = max(math.dist(a, b) for a, b in zip(before, spots(DESK)))
    parts = lambda: Y.property("now")["list"]  # noqa: E731
    count = len(parts())
    wrong = ([] if off <= .05 and count in (4, 5) else [off, count])
    calls += pages("segments")
    bridge.open(DESK.id)
    spin()
    first = [(p["on"], p["long"]) for p in parts()]
    click("Segment 1, below", "SetFocus")
    key(Qt.Key_Down)
    wrong += [] if [(p["on"], p["long"]) for p in parts()][:2] == [first[1], first[0]] and Y.property("now")["row"] == 1 else ["Down", parts()[:2]]
    key(Qt.Key_Up)
    wrong += [] if [(p["on"], p["long"]) for p in parts()] == first else ["Up"]
    ends = parts()[0]["points"]
    click("Turn its direction")
    wrong += [] if [p["x"] for p in parts()[0]["points"]] == [p["x"] for p in ends][::-1] else ["Direction"]
    click("Split")
    wrong += [] if len(parts()) == count + 1 and abs(parts()[0]["points"][-1]["x"] - (ends[0]["x"] + ends[-1]["x"]) / 2) < .05 else ["Split", parts()[:2]]
    click("Remove this segment")
    wrong += [] if len(parts()) == count else ["Remove"]
    Y.setNumber("lights", "80")
    spin()
    trouble = Y.property("now")["trouble"]
    wrong += [] if not trouble else ["80 of 87 fit, as the others share what is left", trouble]
    Y.setNumber("lights", "90")
    spin()
    wrong += [] if "3 lights more" in Y.property("now")["trouble"] else [Y.property("now")["trouble"]]
    click("Share the lights by length")
    wrong += [] if not Y.property("now")["trouble"] and sum(p["lights"] for p in parts()) == 87 else ["Share"]
    check("parts", wrong, f"{count} segments")

    # On the page of the strip, the desk is drawn at `scale` pixels per mm in the middle of its stage
    K.setSnap(False)
    spin()
    steps, corner = undone(), parts()[1]["points"][1]
    name = "Corner 2 of segment 2"

    def pixels():
        """A mm in the picture, which is drawn anew once the mouse lets go."""
        a, b = middle(name), middle("Corner 1 of segment 2")
        return math.dist((a.x(), a.y()), (b.x(), b.y())) / math.dist(*((p["x"], p["y"]) for p in parts()[1]["points"][:2]))
    a, scale = middle(name), pixels()
    drag(a, a + QtCore.QPoint(-60, -40))
    after = parts()[1]["points"][1]
    wrong = [] if math.dist((after["x"], after["y"]), (corner["x"] - 60 / scale, corner["y"] - 40 / scale)) < 1.5 / scale and undone() == steps + 1 else [corner, after, scale, undone() - steps]
    wrong += [] if [parts()[2]["points"][0][k] for k in "xy"] == [after["x"], after["y"]] else ["apart", parts()[2]["points"][0]]
    key(Qt.Key_Right)
    moved = parts()[1]["points"][1]
    wrong += [] if abs(moved["x"] - after["x"] - 10) < .02 and moved["y"] == after["y"] else ["key", after, moved]
    Y.setOn("Somewhere else")
    K.setSnap(True)
    spin()
    a, scale = middle(name), pixels()
    goal = a + QtCore.QPoint(0, round((-300 - parts()[1]["points"][1]["y"]) * scale) - 3)
    drag(a, goal, release=False)
    guide = K.property("guides")
    test.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, goal)
    spin()
    wrong += [] if abs(parts()[1]["points"][1]["y"] + 305) < .02 and [1, -305.] in [list(g) for g in guide] else ["snap", parts()[1]["points"][1], guide]
    kept = json.dumps(entry(DESK.id), sort_keys=True)
    drag(middle(name), QtCore.QPoint(400, 400), release=False)
    away = json.dumps(entry(DESK.id), sort_keys=True) != kept
    K.cancel()
    spin()
    test.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, QtCore.QPoint(400, 400))
    spin()
    wrong += [] if away and json.dumps(entry(DESK.id), sort_keys=True) == kept else ["cancel", away]
    bridge.undo()
    check("drag", wrong, f"at {scale:.3f} pixels per mm")

    ipc.collect("identify")
    click("Segment 3")
    one = Y.property("now")["one"]
    click("Blink this segment")
    note = ipc.collect("identify")
    check("blink", [] if note == f"{DESK.id}\n{one['from']}-{one['to'] - 1}" and one["lights"] == one["to"] - one["from"] else [note, one["from"], one["to"]], repr(note))

    click("One piece again")
    check("one", [] if "segments" not in entry(DESK.id) and entry(DESK.id)["run"]["edge"] == "under" else [entry(DESK.id)], "along the desk")
    check("names", calls + complaints, "every control has one, and QML is content")
    view.setSource(QtCore.QUrl())


window()
print("Laying window check: " + ("FAIL: " + ", ".join(bad) if bad else "PASS"), flush=True)
os._exit(bool(bad))
