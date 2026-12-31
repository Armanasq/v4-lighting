#!/usr/bin/env python3
"""The window for strips that do not lie in one piece at one height, off screen, with real clicks, drags and keys: the page of a strip and the Desk page. What
such a strip means for each light is in laying_check.py. No service is started and no device is touched. About a minute.

    python3 tests/laying_window_check.py          V4_SHOTS=/some/folder also saves screenshots

Pass criteria, written before the first run, worked out by hand. The desk is 1200 x 600, one strip is 4350 mm with 87 lights, the other 1700 mm with 102.
  common    a strip in one piece shows its starting point and its way as before, and none of the pages for a monitor or segments
  ready     one click on "Under the desk, upright behind" puts the side behind on the upright edge and the others below the desk; one Undo takes it back. Behind, Right, Front and
            Left turn that on and off for one side each
  screen    one click on "Behind a monitor": 27 inches, from the bottom right up, left, down, right. The picture says "Seen from the front" and the line goes from
            (278.5, 148) first up, then to the left (y down from the middle of the picture, 296 high). The way is 1706 mm, so 1700 are 6 mm too short, 0.6 cm, and the last
            light ends 272.5 right of the middle and 130 above the desk, 27.25 and 13 cm. With 1800 it is 94 too long. A button takes the way as the length and nothing is
            said any more; an inset of 30 instead of 20 makes the way 80 mm shorter. 80 mm to the wall and a
            wall of #C8B496 are saved, one step of Undo each. A click on the top left corner in the picture starts it there, and its first way is then down
  parts     "Divide into segments" makes one segment of each straight part, and no light moves by more than .05 mm. The rows can be chosen, moved, turned round, split and
            removed by keyboard and by mouse. Lights said by the user that do not add up to those of the controller are said in words. Of the
            3400 mm 460 are left over when half of a segment is gone, as the strip has not become shorter by that: said too, but not while the user says how many lights are on each
  drag      a corner of a segment pulled with the mouse goes as far as the mouse, within half a pixel of the picture, and does not jump to it first (it did until 31 Dec 2026), as one step of Undo; an arrow key moves it by 10 mm.
            The next segment, which began at this corner, still does. Snapped, a point near the back edge goes beside it, 5 mm outside. Escape during a drag leaves all as it was
  blink     the eye button asks for the lights of this segment alone, "id" and "44-65" on the next line; the service lights exactly these
  one       "One piece again" lays it along the desk
  places    "Choose another place" shows 18 cards while the walls are not shown. "Around the ceiling", one step: the usual room of 400 x 350 x 250 is assumed, which a note says. 100 from the
            walls the way is 14200 mm, so the strip of 4350 is 985 cm too short, and it starts 1900 left of the middle and 1650 behind it. "30" cm below the ceiling puts all lights at
            2500 - 300 - 740 = 1460 above the desk. A click on the corner "Front right" of the picture starts it there, at (1900, 1650), and clockwise is then to the left. "99999" is
            refused in words. The button takes 1420 cm as the length. A door that stands in the room answers its size and place itself, and "Size as typed" asks for them again. A wall
            strip of the room that is this light goes when a place is chosen, and one Undo brings both back
  loose     a strip behind the monitor "Big one" of the room that is moved by an arrow key or turned by a number says that it does not move with it any more, and Undo ties it again; so does
            one that is pulled from a door, all through the drag. Escape brings it back, and that is not said any more
  own       saved under a name with the keyboard, it is a card. The other strip lies there with every corner at the same place and keeps its 1700 mm. A second one of that name is refused in
            words; renamed and deleted with one step each, and Undo brings it back
  length    a strip of 1500 mm with 90 LEDs, as its light says that its user measured, and whose place on the desk says no length, as after "Later" or in a file of before: at each of the 18
            places, in segments and in one piece again it is 1500 mm, and its light is told nothing. Until commit bee98968 it was told 14200 at the ceiling, and 1706 at the monitor.
            Typed as 2000 the light is told so once, and Undo tells it 1500 again. The button takes the way as the length once: 1706 stays when the inset changes, which is said
  again     behind the monitor, 150 mm from a wall of #C8B496, 46 inside its edges and from the top left; then around the ceiling, 30 cm below it; and back to each: all of it as it was, where 70,
            white, 20 and bottom right came back until then. A side on the upright edge of the desk is there again as well
  said      the list of the Desk page says "Around the ceiling" and "Under the edge of the desk", as the cards do
  rings     in the picture of the monitor no corner has a ring to pull: the three others have a button in words, "Start here", at least 24 pixels high and inside the picture, and a real click
            on each starts it there. They cover neither each other nor the words Start and End
  mine      the whole way of a place of one's own with nothing but the keyboard: saving says under which name and where it is found, deleting says that Undo brings it back, while the pictures
            are still open the keyboard is on a card there after a rename and after a delete, also of the last one, and Ctrl+Z after Escape brings it back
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


FOCUS = QtGui.QAccessibleActionInterface.setFocusAction()     # "SetFocus" up to Qt 6.11, "Set Focus" after it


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


def exact(name):
    """Its middle in the window, not rounded to a pixel."""
    item = named(name).object()
    return item.mapToScene(QtCore.QPointF(item.width() / 2, item.height() / 2))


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


def K_now():
    return bridge.store.data["desk"]["arrangements"][bridge.store.data["desk"]["current"]]


def write(field, text):
    named(field).actionInterface().doAction(FOCUS)
    for letter in text:
        test.keyClick(view, letter)
    key(Qt.Key_Return)
    spin()


def undone():
    return len(json.loads(bridge.store.history.read_text(encoding="utf-8"))["done"])


def shot(name):
    if os.environ.get("V4_SHOTS"):
        spin(.5)
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/laying-{name}.png")


def unnamed(state):
    """What can have the keyboard and no name, and rows without words."""
    return [f"{state}: {face.role()} at {face.rect().x()}, {face.rect().y()}" for face in faces() if face.state().focusable and not face.text(QtGui.QAccessible.Name).strip()]


def turn_to(device):
    """The page of a strip, where it is laid."""
    bridge.open(device.id)
    spin()
    click("Place and hardware")


def place(name):
    click("Choose another place")
    click(name)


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
            if page == "device":
                click("Place and hardware")
            found += unnamed(f"{state}, {page}, {wide}")
            shot(f"{state}-{page}-{wide}")
    return found


def facts():
    """What is so wherever a strip lies, and what each place remembers."""
    id, told, wrong = SCREEN.id, [], []
    real, bridge.lamps.ask = bridge.lamps.ask, lambda **question: told.append(question)
    bridge.lamps.known[id] = {"id": id, "family": "banlanx", "name": "Screen strip", "kind": "strip", "count": 90, "length": 1500, "measured": True, "spacing": None, "supply": {"volts": 5}, "own": None}

    def forget(data):
        data.pop("rooms", None)
        now = data["desk"]["arrangements"][data["desk"]["current"]]
        now["devices"] = [e for e in now["devices"] if e["id"] != id] + [{"id": id, "x": 0, "y": 0, "angle": 0, "on": True}]
    bridge._edit("test", forget)
    turn_to(SCREEN)
    for card in [card["key"] for card in Y.property("cards") if not card["own"]]:
        Y.choosePlace(card)
        spin(.05)
        wrong += [] if entry(id).get("length") == 1500 and not told and Y.property("now")["card"]["key"] == card else [(card, entry(id).get("length"), told[:])]
        told.clear()
    for change in (Y.toSegments, Y.onePiece, Y.toScreen):
        change()
        spin(.05)
        wrong += [] if entry(id).get("length") == 1500 and not told else [(change, entry(id).get("length"), told[:])]
    K.setNumber("length", "200")
    spin()
    asked = [(one["id"], one["length"]) for one in told]
    bridge.lamps.known[id]["length"] = 2000
    told.clear(), bridge.undo()
    spin()
    wrong += [] if asked == [(id, 2000)] and [(one["id"], one["length"]) for one in told] == [(id, 1500)] else [("typed", asked, "undone", told[:])]
    bridge.lamps.known[id]["length"] = 1500
    Y.setScreen("wide", "59.7"), Y.setScreen("high", "33.6"), Y.setScreen("inset", "2")
    Y.fitLength(), Y.setScreen("inset", "3")
    wrong += [] if entry(id).get("length") == 1706 and "8 cm longer" in Y.property("now")["trouble"] else [("button", entry(id).get("length"), Y.property("now")["trouble"])]
    check("length", wrong, "1500 mm at 18 places")

    Y.setScreen("wall", "15"), Y.setWallColor("#ffC8B496", ""), Y.setScreen("inset", "4.6"), Y.setCorner("Top left")
    screen = entry(id)["screen"]
    Y.choosePlace("ceiling"), Y.answerPlace("below", "30")
    ceiling = entry(id)["place"]
    lists = [next(thing for thing in K.property("things") if thing["id"] == id)["where"]]
    Y.choosePlace("faces"), Y.choosePlace("under")
    lists.append(next(thing for thing in K.property("things") if thing["id"] == id)["where"])
    K.setTip("start", "Front left", True, "12")
    Y.setFace("right", True)
    under = entry(id)["run"]
    Y.choosePlace("screen")
    wrong = [] if entry(id)["screen"] == screen and (screen["wall"], screen["wall_color"], screen["inset"], screen["corner"]) == (150, 0xC8B496, 46, "top left") else [screen, entry(id)["screen"]]
    Y.choosePlace("ceiling")
    wrong += [] if entry(id)["place"] == ceiling == {"kind": "ceiling", "below": 300} else [ceiling, entry(id)["place"]]
    Y.choosePlace("under")
    wrong += [] if entry(id)["run"] == under and under["faces"] == ["right"] and under["start"] == ["front left", 120] else [under, entry(id)["run"]]
    check("again", wrong, "each place as it was left")
    check("said", [] if lists == ["Around the ceiling", "Under the edge of the desk"] else lists, ", ".join(lists))

    Y.choosePlace("screen")
    spin()
    wrong, where = [], QtCore.QRectF(0, 0, view.width(), view.height())
    for corner in ("Bottom left", "Bottom right", "Top right", "Top left"):
        texts, todo = {}, [view.contentItem()]
        for item in todo:
            todo.extend(child for child in item.childItems() if child.isVisible())
            if item.property("text") in ("Start here", "Start", "End"):
                box = item.parentItem()
                texts.setdefault(item.property("text"), []).append(box.mapRectToScene(QtCore.QRectF(0, 0, box.width(), box.height())))
        all_ = [(text, rect) for text, rects in texts.items() for rect in rects]
        wrong += [] if len(texts.get("Start here", ())) == 3 and all(rect.height() >= 24 and where.contains(rect) for rect in texts["Start here"]) else [(corner, all_)]
        wrong += [(corner, a, b) for i, a in enumerate(all_) for b in all_[i + 1:] if a[1].intersects(b[1])]
        shot(f"rings-{corner.replace(' ', '-').lower()}")
        button = next((face for face in faces() if face.text(QtGui.QAccessible.Name) == "Start in the picture: " + corner), None)
        if button:
            test.mouseClick(view, Qt.LeftButton, Qt.NoModifier, view.mapFromGlobal(button.rect().center()))
            spin()
        wrong += [] if entry(id)["screen"]["corner"] == corner.lower() else [(corner, entry(id)["screen"]["corner"])]
    check("rings", wrong, "three buttons in words")
    bridge.lamps.ask = real

    def focus():
        item = view.activeFocusItem()
        face = item and QtGui.QAccessible.queryAccessibleInterface(item)
        return face.text(QtGui.QAccessible.Name) if face else ""

    def type_(text, end=Qt.Key_Return):
        for letter in text:
            test.keyClick(view, letter)
        key(end)
        spin()

    def press(name):
        named(name).actionInterface().doAction(FOCUS)
        key(Qt.Key_Space)
        spin()
    bridge._edit("test", lambda data: data.update(places={}))
    wrong = []
    for name in ("Left wall", "Shelf two"):
        press("Save as my own place")
        type_(name)
        wrong += [] if name in bridge.message and "Change" in bridge.message and focus() == "Save as my own place" else [("save", bridge.message, focus())]
    press("Choose another place")
    press("Rename Left wall")
    key(Qt.Key_A, Qt.ControlModifier)
    type_("Right wall")
    wrong += [] if focus() == "Right wall" and list(bridge.store.data["places"]) == ["Right wall", "Shelf two"] else [("rename", focus(), list(bridge.store.data["places"]))]
    for name, then in (("Right wall", "Shelf two"), ("Shelf two", "Behind a monitor")):
        press("Delete " + name)
        wrong += [] if name not in bridge.store.data.get("places", {}) and name in bridge.message and "Undo" in bridge.message and focus() == then else [("delete", name, focus(), bridge.message)]
    key(Qt.Key_Escape)
    spin()
    wrong += [] if focus() == "Choose another place" else [("escape", focus())]
    key(Qt.Key_Z, Qt.ControlModifier)
    spin()
    wrong += [] if list(bridge.store.data.get("places", {})) == ["Shelf two"] else [("undo", list(bridge.store.data.get("places", {})))]
    check("mine", wrong, "with the keyboard alone")
    return []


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
    turn_to(DESK)
    calls = []

    K.along("under")
    spin()
    there = names()
    calls += pages("common")
    check("common", [name for name in ("Starting corner", "Start of the strip", "End of the strip", "Turn direction") if not any(n.startswith(name) for n in there)] +
          [n for n in there if n.startswith(("The strip behind", "Segment ", "Surface of", "Monitor"))] + [Y.property("now")["way"]], "as before")

    steps = undone()
    place("Under the desk, upright behind")
    wrong = [] if entry(DESK.id)["run"].get("faces") == ["back"] and undone() == steps + 1 else [entry(DESK.id), undone() - steps]
    calls += pages("ready")
    bridge.undo()
    spin()
    wrong += ["undo"] if entry(DESK.id)["run"].get("faces") else []  # [] is the answer that no side is upright
    place("Under the desk, upright behind")
    click("Left")
    wrong += [entry(DESK.id)["run"]] if entry(DESK.id)["run"]["faces"] != ["back", "left"] else []
    click("Left")
    wrong += [entry(DESK.id)["run"]] if entry(DESK.id)["run"]["faces"] != ["back"] else []
    check("ready", wrong, "the side behind on its edge, one step")

    turn_to(SCREEN)
    steps = undone()
    place("Behind a monitor")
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
    turn_to(SCREEN)
    K.setNumber("length", "180")
    spin()
    wrong += [] if "9.4 cm longer" in Y.property("now")["trouble"] else [Y.property("now")["trouble"]]
    click("Use 170.6")
    wrong += [] if entry(SCREEN.id)["length"] == 1706 and not Y.property("now")["trouble"] else [entry(SCREEN.id), Y.property("now")["trouble"]]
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

    turn_to(DESK)
    K.along("under")
    K.setNumber("length", "340")
    spin()
    before = spots(DESK)
    click("Divide into segments")
    off = max(math.dist(a, b) for a, b in zip(before, spots(DESK)))
    parts = lambda: Y.property("now")["list"]  # noqa: E731
    count = len(parts())
    wrong = ([] if off <= .05 and count in (4, 5) else [off, count])
    calls += pages("segments")
    turn_to(DESK)
    first = [(p["on"], p["long"]) for p in parts()]
    click("Segment 1, below", FOCUS)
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
    wrong += [] if "46 cm longer than its segments" in Y.property("now")["trouble"] and sum(p["lights"] for p in parts()) == 87 else ["Share"]
    check("parts", wrong, f"{count} segments")

    # On the page of the strip, the desk is drawn at `scale` pixels per mm in the middle of its stage
    K.setSnap(False)
    spin()
    steps, corner = undone(), parts()[1]["points"][1]
    name = "Corner 2 of segment 2"

    def pixels():
        """A mm in the picture, which is drawn anew once the mouse lets go: from the two corners that are farthest apart, as a pixel is much of a short one."""
        spots = [(exact(f"Corner {k + 1} of segment {i + 1}"), (p["x"], p["y"])) for i, part in enumerate(parts()) for k, p in enumerate(part["points"])]
        (a, p), (b, q) = max(((one, two) for one in spots for two in spots), key=lambda pair: math.dist(pair[0][1], pair[1][1]))
        return math.dist((a.x(), a.y()), (b.x(), b.y())) / math.dist(p, q)
    a, scale = middle(name), pixels()
    drag(a, a + QtCore.QPoint(-60, -40))
    after = parts()[1]["points"][1]
    wrong = [] if math.dist((after["x"], after["y"]), (corner["x"] - 60 / scale, corner["y"] - 40 / scale)) < .5 / scale and undone() == steps + 1 else [corner, after, scale, undone() - steps]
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
    turn_to(DESK)
    K.setNumber("length", "435")
    spin()
    click("Choose another place")
    labels = {card["label"] for card in Y.property("cards")}
    cards = [face.text(QtGui.QAccessible.Name) for face in faces() if face.role() == QtGui.QAccessible.RadioButton and face.text(QtGui.QAccessible.Name) in labels]
    wrong = [] if len(cards) == 18 else [cards]
    for wide, high in ((820, 520), (1440, 900)):
        view.resize(wide, high)
        spin(.3)
        calls += unnamed(f"cards, {wide}")
        shot(f"cards-{wide}")
    steps = undone()
    click("Around the ceiling")

    def at(key_):
        return next(field for field in Y.property("now")["fields"] if field["key"] == key_)

    def start():
        return next((corner["x"], corner["y"]) for corner in Y.property("now")["corners"] if corner["start"])

    def undo(count):
        """That so many steps were made since `steps`, and all of them taken back."""
        made = undone() - steps
        for _ in range(made):
            bridge.undo()
        spin()
        return [] if made == count else [f"{made} steps instead of {count}"]
    now = Y.property("now")
    wrong += [] if entry(DESK.id)["place"] == {"kind": "ceiling"} and "985 cm shorter" in now["trouble"] and "usual one" in now["note"] and start() == (-1900, -1650) else [entry(DESK.id), now["trouble"], now["note"], start()]
    calls += pages("ceiling")
    turn_to(DESK)
    write("Below the ceiling in cm", "30")
    heights = {round(z, 1) for part in desk.parted(K_now(), DESK, entry(DESK.id)) for _, _, z in part["points"]}
    wrong += [] if heights == {1460} else ["Below", heights]
    click("Start in the picture: Front right")
    wrong += [] if start() == (1900, 1650) and at("clockwise")["value"] == "To the left" else ["Corner", start(), at("clockwise")]
    write("Below the ceiling in cm", "99999")
    wrong += [] if "can be 0 cm to 500 cm" in bridge.message else ["Limit", bridge.message]
    click("Use 1420")
    wrong += [] if entry(DESK.id)["length"] == 14200 and not Y.property("now")["trouble"] else ["Use", entry(DESK.id)]
    wrong += undo(5)
    wrong += [] if "place" not in entry(DESK.id) and entry(DESK.id)["run"]["edge"] == "under" else ["undone", entry(DESK.id)]

    bridge._edit("test", lambda data: data.update(rooms={"current": "R", "rooms": {"R": {"width": 4000, "depth": 3500, "height": 2500, "things": [
        {"id": "d", "kind": "desk", "desk": data["desk"]["current"], "x": 0, "y": -1400, "angle": 0}, {"id": "door", "kind": "door", "name": "My door", "x": 1960, "y": 0, "angle": 90},
        {"id": "lamp", "kind": "wall strip", "name": "Wall strip", "device": DESK.id, "x": 0, "y": -1750, "z": 2000, "angle": 0}]}}}))
    spin()
    steps, claims = undone(), Y.property("now")["claims"]
    place("Around a door")
    things = [thing["id"] for thing in bridge.store.data["rooms"]["rooms"]["R"]["things"]]
    asked = [field["key"] for field in Y.property("now")["fields"]]
    wrong += [] if "Wall strip" in claims and things == ["d", "door"] and at("of")["value"] == "My door" and not {"wide", "high", "wall"} & set(asked) and not Y.property("now")["note"] else [claims, things, asked]
    calls += pages("door")
    turn_to(DESK)
    click("Which one: My door")
    click("Size as typed")
    asked = [field["key"] for field in Y.property("now")["fields"]]
    wrong += [] if {"of", "wide", "high", "wall"} <= set(asked) else ["Typed", asked]
    view.rootObject().setProperty("place", "desk"), bridge.open("")
    spin()
    wrong += undo(2)
    things = [thing["id"] for thing in bridge.store.data["rooms"]["rooms"]["R"]["things"]]
    wrong += [] if things == ["d", "door", "lamp"] else ["back", things]
    check("places", wrong, "ceiling and door, with what the room knows")

    bridge._edit("test", lambda data: data["rooms"]["rooms"]["R"]["things"].append({"id": "m", "kind": "monitor", "name": "Big one", "x": 0, "y": -1600, "z": 740, "angle": 0, "on": "d"}))
    turn_to(SCREEN)
    place("Behind a monitor")
    wrong, tied = [], entry(SCREEN.id)["screen"].get("on")
    steps = undone()
    K.nudge(10, 0)
    said = bridge.message
    spin()
    loose = entry(SCREEN.id)["screen"].get("on")
    bridge.undo()
    spin()
    wrong += [] if (tied, loose, entry(SCREEN.id)["screen"].get("on")) == ("m", None, "m") and said.startswith("Screen strip does not move with Big one any more. Undo") else [tied, loose, said]
    K.setNumber("angle", "10")
    wrong += [] if "does not move with Big one" in bridge.message else [bridge.message]
    bridge.undo()
    turn_to(DESK)
    place("Around a door")
    K.grab(), K.drag(-300, 0, 0)
    spin()
    said = bridge.message
    K.drag(-310, 0, 0)
    spin()
    wrong += [] if said == bridge.message and "is not at its place Around a door any more" in said and "place" not in entry(DESK.id) else [said, bridge.message]
    K.cancel()
    spin()
    wrong += [] if "place" in entry(DESK.id) and "any more" not in bridge.message else ["cancel", bridge.message]
    check("loose", wrong, "a strip taken from its monitor or place says so")

    turn_to(DESK)
    place("Stairs")
    steps = undone()

    def save(name):
        click("Save as my own place")
        for letter in name:
            test.keyClick(view, letter)
        key(Qt.Key_Return)
        spin()
    save("Up there")
    kept, wrong = desk.parted(K_now(), DESK, entry(DESK.id)), []
    save("Up there")
    wrong += [] if "already a place named Up there" in bridge.message and list(bridge.store.data["places"]) == ["Up there"] else ["twice", bridge.message, list(bridge.store.data["places"])]
    turn_to(SCREEN)
    typed = entry(SCREEN.id).get("length")
    K.setNumber("length", "170")
    spin()
    place("Up there")
    there = desk.parted(K_now(), SCREEN, entry(SCREEN.id))
    wrong += [] if [part["points"] for part in there] == [part["points"] for part in kept] and entry(SCREEN.id)["length"] == 1700 else [there, entry(SCREEN.id).get("length"), typed]
    click("Choose another place")
    click("Rename Up there")
    for letter in "Steps":
        test.keyClick(view, letter)
    key(Qt.Key_Return)
    spin()
    calls += unnamed("own cards")
    shot("own")
    wrong += [] if list(bridge.store.data["places"]) == ["Steps"] else ["Rename", list(bridge.store.data["places"])]
    click("Delete Steps")
    wrong += [] if not bridge.store.data.get("places") and entry(SCREEN.id).get("place") else ["Delete", bridge.store.data.get("places")]
    bridge.undo()
    spin()
    wrong += [] if list(bridge.store.data["places"]) == ["Steps"] else ["Undo"]
    key(Qt.Key_Escape)
    check("own", wrong, "saved, used, renamed, deleted")
    calls += facts()
    view.rootObject().setProperty("place", "room"), bridge.open("")
    spin()
    calls += unnamed("room")
    shot("room")
    check("names", calls + complaints, "every control has one, and QML is content")
    view.setSource(QtCore.QUrl())


window()
print("Laying window check: " + ("FAIL: " + ", ".join(bad) if bad else "PASS"), flush=True)
os._exit(bool(bad))
