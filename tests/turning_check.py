#!/usr/bin/env python3
"""Turning a device on the Desk page with its round handle: the real window off screen, with made-up devices and real mouse and key events.
No service is started and no device is touched. About 40 seconds.

    python3 tests/turning_check.py          V4_SHOTS=/some/folder also saves screenshots

Pass criteria, written before the first run. The devices are a keyboard, a mousepad, a laptop, a strip in one piece of 1000 mm, a strip laid with two
corners and a lamp of 20 mm. Angles are worked out from the way of the pointer around the middle of a device: it goes 30 degrees around, so the device does.
  handle    each of the six, chosen alone, has the handle, inside the picture. A strip along an edge of the desk has none
  reach     with the middle of each in the four corners of the picture, the middles of its sides and its own middle, at 1440 x 900 and at 820 x 520, and for a
            keyboard that is larger than the picture, has its middle beside it, or lies under the mousepad: the handle is inside the picture, and a
            drag of it turns by 30 degrees within .1 and moves nothing
  start     pressed in its middle or 11 pixels to one side and let go: nothing changes. Taken at each of those places and pulled 40 degrees around: 40 more
            degrees within .1. Taken in the middle, the handle stays within 1 degree of the direction of the pointer
  fine      12.34 degrees around gives 12.3
  snap      with Snap on the angle goes in steps of 15: 7 gives 0, 8 gives 15, 23 gives 30. With Alt held 23 gives 23. With Snap off 23 gives 23, with Shift 30
  centre    360 degrees around in 72 moves: the middle stays within .01 mm at every one, for all six, and the angle is 0 again
  wall      a keyboard of 466 x 152 in the back right corner of where things may stand, at (1567, -1324) with a desk of 1600 x 800: turned by 90 degrees its
            middle has to come 233 from the back wall, to y -1167. Turned back within the same drag it is at (1567, -1324) again. The same with the arrow keys
  lights    turned by 90 degrees, a light that was (u, v) from the middle of its device is (-v, u) from it, for all six, within .01 mm, as the engine gets them
  undo      one drag of many moves is one step: Undo brings back the old angle, Redo the new one, and a fresh start reads it from the file
  live      while it is turned the angle stands beside the handle, "30°", and goes when it is let go
  keys      Tab goes from the device to the handle, Right and Up turn by 1 degree, Left and Down back, with Shift by 15, quick presses are one step, and a
            screen reader gets a slider named "Turn (its name), 17 degrees" whose value is 17
  click     after a click on the handle the arrow keys move the device as before, by 1 mm, and turn nothing
  help      the line at the bottom names the step of 15° and Alt while it is turned with Snap on, and Shift with Snap off
  escape    Escape during a drag leaves everything as it was
  both      a keyboard 300 mm left of a lamp, both chosen with the lamp last, turned by its handle by 90 degrees: the keyboard goes around the lamp, to 300 mm behind it
"""
import json
import math
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"turning-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QT_QPA_PLATFORM="offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

from dataclasses import asdict  # noqa: E402

from v4.core import desk, ipc, regions, scene, store  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

from PySide6 import QtCore, QtGui, QtTest  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.window import app, lamps  # noqa: E402

catalog.connected = lambda: []
lamps.Lamps._talk = lambda self, question, told: told.update({"lights": [], "families": {}})


def row(id, name, kind, width, height, count):
    return scene.Device(id, name, kind, width, height, 1, count, tuple(scene.Led(0, i, ((width * (i + .5) / count, height / 3),)) for i in range(count)))


KB, PAD = scene.BLACKWIDOW_V4, scene.GOLIATHUS
LAPTOP, STRIP, BENT, LAMP = row("t:laptop", "Laptop", "laptop", 400, 300, 4), row("t:strip", "Strip", "strip", 1000, 10, 10), \
    row("t:bent", "Corner strip", "strip", 1500, 10, 15), row("t:lamp", "Lamp", "other", 20, 20, 1)
ALL = KB, PAD, LAPTOP, STRIP, BENT, LAMP
PLACES = {KB.id: (-500, -100), PAD.id: (0, 250), LAPTOP.id: (500, -150), STRIP.id: (0, -300), BENT.id: (-100, 0), LAMP.id: (300, 100)}
bad = []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
live, rooms = ipc.Live(), ipc.Live("scene")
data = lambda: bridge.store.data  # noqa: E731
K = view.rootContext().contextProperty("K")


def spin(seconds=.3):
    end = time.monotonic() + seconds
    while True:
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                      "devices": {}, "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind} for d in ALL}, "colors": {}})
        rooms.publish({"devices": [asdict(d) for d in ALL]})
        bridge.tick()
        qt.processEvents()
        if time.monotonic() >= end:
            return
        time.sleep(.01)


def step():
    """One picture of the window: what the mouse wished is done."""
    bridge.tick()
    qt.processEvents()


def arrange(*changed, snap=False):
    """All six where PLACES has them, or as `changed` says."""
    entries = {d.id: {"id": d.id, "on": True, "x": PLACES[d.id][0], "y": PLACES[d.id][1], "angle": 0} for d in ALL}
    entries[BENT.id]["bends"] = [600, 900]
    for one in changed:
        entries[one["id"]].update(one)
    with bridge.store.edit("test") as fresh:
        fresh["desk"]["arrangements"]["My desk"]["devices"] = list(entries.values())
        fresh["desk"]["snap"] = snap
    K.select([], "only")
    bridge._apply()
    spin(.05)


def entry(id):
    return next(e for e in data()["desk"]["arrangements"]["My desk"]["devices"] if e["id"] == id)


def child(name):
    return view.rootObject().findChild(QtCore.QObject, name)


def page():
    return child("desk from above").parentItem().parentItem()


def stage():
    """The part of the page that shows the desk. A small window shows the page smaller, so points go through window() and back()."""
    return page().property("stage")


def window(point):
    return page().mapToScene(point)


def back(point):
    return page().mapFromScene(point)


def middle(id):
    """Where the middle of a device is in the window."""
    at = entry(id)
    return spot(at["x"], at["y"])


def spot(x, y):
    """Where this point of the desk is in the window."""
    part, mid, s = stage(), page().property("mid"), page().property("s")
    return window(QtCore.QPointF(part.x() + part.width() / 2 + (x - mid.x()) * s, part.y() + part.height() / 2 + (y - mid.y()) * s))


def show(id, at, s=None):
    """Move the picture so that the middle of this device is at `at` of the page."""
    part, here = stage(), entry(id)
    page().setProperty("fitted", "")
    if s:
        page().setProperty("s", float(s))
    s = page().property("s")
    page().setProperty("mid", QtCore.QPointF(here["x"] - (at.x() - part.center().x()) / s, here["y"] - (at.y() - part.center().y()) / s))
    spin(0)


def handle():
    """The middle of the handle in the window, or None."""
    item = child("turn handle")
    return item.mapToScene(QtCore.QPointF(item.width() / 2, item.height() / 2)) if item and item.property("visible") else None


stamp = 0


def mouse(kind, at, mods=QtCore.Qt.NoModifier, button=None):
    global stamp
    stamp += 1000  # never a double click
    button = QtCore.Qt.LeftButton if button is None else button
    event = QtGui.QMouseEvent(kind, at, at, at + QtCore.QPointF(view.position()), button if kind != QtCore.QEvent.MouseMove else QtCore.Qt.NoButton,
                              QtCore.Qt.NoButton if kind == QtCore.QEvent.MouseButtonRelease else button, mods)
    event.setTimestamp(stamp)
    QtCore.QCoreApplication.sendEvent(view, event)


def around(at, by, centre):
    """`at` after going `by` degrees around `centre`, clockwise as seen."""
    c, s, x, y = math.cos(math.radians(by)), math.sin(math.radians(by)), at.x() - centre.x(), at.y() - centre.y()
    return QtCore.QPointF(centre.x() + x * c - y * s, centre.y() + x * s + y * c)


def direction(at, centre):
    return math.degrees(math.atan2(at.x() - centre.x(), centre.y() - at.y()))


def turn(id, by, off=(0, 0), mods=QtCore.Qt.NoModifier, moves=3, hold=False, each=None):
    """Take the handle of the chosen device and go `by` degrees around its middle. Returns where the pointer ends, or None without a handle."""
    at, centre = handle(), middle(id)
    if at is None:
        return None
    at = at + QtCore.QPointF(*off)
    mouse(QtCore.QEvent.MouseMove, at, button=QtCore.Qt.NoButton)  # a mouse comes there before it is pressed
    mouse(QtCore.QEvent.MouseButtonPress, at)
    end = at
    for i in range(1, moves + 1) if by is not None else ():
        end = around(at, by * i / moves, centre)
        mouse(QtCore.QEvent.MouseMove, end, mods)
        step()
        if each:
            each(i)
    if not hold:
        release(end)
    return end


def release(at):
    mouse(QtCore.QEvent.MouseButtonRelease, at)
    step()


def choose(*ids):
    K.select(list(ids), "only")
    spin(0)


def texts():
    """What the window shows, as a screen reader gets it: (name, role, interface)."""
    found, waiting = [], [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for part in map(face.child, range(face.childCount())):
            if part and part.isValid() and not part.state().invisible:
                found.append((part.text(QtGui.QAccessible.Name), part.role(), part))
                waiting.append(part)
    return found


def said(*words):
    """The line of help at the bottom, if it has all these words."""
    line = child("help line")
    text = line.property("text") if line else ""
    return text if all(word in text for word in words) else ""


def shot(name):
    if os.environ.get("V4_SHOTS"):
        spin(.5)
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/turning-{name}.png")


def angle(id):
    return entry(id)["angle"]


def off_by(got, want):
    return abs((got - want + 180) % 360 - 180)


def handles():
    arrange()
    missing = []
    for d in ALL:
        choose(d.id)
        at = handle()
        if at is None or not stage().contains(back(at)):
            missing.append((d.name, at))
    choose(STRIP.id)
    K.along("desk")
    spin(.1)
    edged = handle()
    check("handle", not missing and edged is None, f"without one {missing}, on an edge {edged}")


def reach(size):
    view.resize(*size)
    spin(.5)
    arrange()
    part, wrong, count = stage(), [], 0
    xs, ys = (part.left() + 8, part.center().x(), part.right() - 8), (part.top() + 8, part.center().y(), part.bottom() - 8)
    cases = [(d, QtCore.QPointF(x, y), .2, f"{d.name} at {x:.0f},{y:.0f}") for d in ALL for x in xs for y in ys]
    cases += [(KB, part.center(), 3, "a keyboard larger than the picture"), (KB, QtCore.QPointF(part.left() - 40, part.center().y()), .5, "a keyboard with its middle beside")]

    def try_(d, at, s, what):
        arrange()
        choose(d.id)
        show(d.id, at, s)
        grip = handle()
        before = dict(entry(d.id))
        turn(d.id, 30)
        after = entry(d.id)
        if grip is None or not stage().contains(back(grip)) or off_by(after["angle"], 30) > .1 or (after["x"], after["y"]) != (before["x"], before["y"]):
            wrong.append(f"{what}: handle {grip and (round(grip.x()), round(grip.y()))}, {after['angle']}")
    for case in cases:
        try_(*case)
        count += 1
    arrange({"id": KB.id, "x": 0, "y": 250})  # below the mousepad, which is in front of it in the list
    with bridge.store.edit("test") as fresh:
        fresh["desk"]["arrangements"]["My desk"]["devices"].sort(key=lambda e: e["id"] != KB.id)
    bridge._apply()
    choose(KB.id)
    spin(.1)
    turn(KB.id, 30)
    if off_by(angle(KB.id), 30) > .1 or (entry(KB.id)["x"], entry(KB.id)["y"]) != (0, 250):
        wrong.append(f"a keyboard under the mousepad: {entry(KB.id)}")
    check("reach", not wrong, f"{count + 1} cases at {size[0]} x {size[1]}, {len(wrong)} wrong: {wrong[:8]}")


def start():
    wrong = []
    for d in (KB, LAMP, BENT):
        for off in ((0, 0), (11, 0), (-11, 0), (0, 11), (0, -11)):
            arrange({"id": d.id, "angle": 20})
            choose(d.id)
            turn(d.id, None, off)
            still = angle(d.id)
            end = turn(d.id, 40, off)
            if still != 20 or off_by(angle(d.id), 60) > .1:
                wrong.append((d.name, off, still, angle(d.id)))
            elif off == (0, 0) and abs((direction(handle(), middle(d.id)) - direction(end, middle(d.id)) + 180) % 360 - 180) > 1:
                wrong.append((d.name, "handle", direction(handle(), middle(d.id)), direction(end, middle(d.id))))
    check("start", not wrong, f"{wrong}")


def fine_snap():
    arrange()
    choose(KB.id)
    turn(KB.id, 12.34)
    check("fine", angle(KB.id) == 12.3, f"{angle(KB.id)}")
    got, want = [], []
    none, alt, shift = QtCore.Qt.NoModifier, QtCore.Qt.AltModifier, QtCore.Qt.ShiftModifier
    for snap, by, mods, right in ((True, 7, none, 0), (True, 8, none, 15), (True, 23, none, 30), (True, 23, alt, 23), (False, 23, none, 23), (False, 23, shift, 30)):
        arrange(snap=snap)
        choose(KB.id)
        turn(KB.id, by, mods=mods)
        got.append(angle(KB.id))
        want.append(right)
    check("snap", got == want, f"{got}, by hand {want}")


def centre():
    wrong = []
    for d in ALL:
        arrange()
        choose(d.id)
        first, far = (entry(d.id)["x"], entry(d.id)["y"]), []
        turn(d.id, 360, moves=72, each=lambda i: far.append(math.dist(first, (entry(d.id)["x"], entry(d.id)["y"]))))
        if max(far) > .01 or off_by(angle(d.id), 0) > .1:
            wrong.append((d.name, max(far), angle(d.id)))
    check("centre", not wrong, f"{wrong}")


def wall():
    arrange({"id": KB.id, "x": 1567, "y": -1324})
    choose(KB.id)
    show(KB.id, stage().center(), .2)
    seen = []
    end = turn(KB.id, 90, moves=6, hold=True)
    seen.append((entry(KB.id)["x"], entry(KB.id)["y"], angle(KB.id)))
    centre = spot(1567, -1324)  # back around the middle it began with: the keyboard itself has moved away from the wall
    for i in range(1, 7):
        mouse(QtCore.QEvent.MouseMove, around(end, -15 * i, centre))
        step()
    release(around(end, -90, centre))
    seen.append((entry(KB.id)["x"], entry(KB.id)["y"], angle(KB.id)))
    handle_item = child("turn handle")
    handle_item.forceActiveFocus()
    for key in [QtCore.Qt.Key_Right] * 6 + [QtCore.Qt.Key_Left] * 6:
        QtTest.QTest.keyClick(view, key, QtCore.Qt.ShiftModifier)
        step()
        if len(seen) == 2 and angle(KB.id) == 90:
            seen.append((entry(KB.id)["x"], entry(KB.id)["y"], angle(KB.id)))
    seen.append((entry(KB.id)["x"], entry(KB.id)["y"], angle(KB.id)))
    check("wall", seen == [(1567, -1167, 90), (1567, -1324, 0), (1567, -1167, 90), (1567, -1324, 0)], f"{seen}")


def lights():
    wrong = []
    for d in ALL:
        arrange()
        choose(d.id)

        def where():
            found = regions.standing(desk.places(data()["desk"], list(ALL), everything=True), {})[d.id]
            return [(points[0][0] - entry(d.id)["x"], points[0][1] - entry(d.id)["y"]) for _, _, points in found]
        was = where()
        turn(d.id, 90)
        now = where()
        off = max(math.dist(b, (-a[1], a[0])) for a, b in zip(was, now))
        if angle(d.id) != 90 or off > .01:
            wrong.append((d.name, angle(d.id), off))
    check("lights", not wrong, f"{wrong}")


def undo():
    arrange({"id": KB.id, "angle": 10})
    choose(KB.id)
    turn(KB.id, 30, moves=20)
    turned = angle(KB.id)
    bridge.undo()
    back = angle(KB.id)
    bridge.redo()
    again = angle(KB.id)
    fresh = store.Store()
    read = next(e for e in fresh.data["desk"]["arrangements"]["My desk"]["devices"] if e["id"] == KB.id)["angle"]
    written = json.loads(bridge.store.path.read_text(encoding="utf-8"))
    check("undo", (turned, back, again, read) == (40, 10, 40, 40) and written["desk"]["arrangements"]["My desk"]["devices"], f"{turned}, undone {back}, redone {again}, read {read}")


def live_keys():
    arrange(snap=False)
    choose(KB.id)
    shot("chosen")
    end = turn(KB.id, 30, hold=True)
    label = child("turn angle")
    during = bool(label and label.property("visible")), label and label.property("text")
    shift = said("Shift", "15°")
    shot("turning")
    release(end)
    spin(.1)
    gone = not child("turn angle").property("visible") if child("turn angle") else False
    arrange(snap=True)
    choose(KB.id)
    end = turn(KB.id, 30, hold=True)
    alt = said("Alt", "15°")
    release(end)
    check("live", during == (True, "30°") and gone, f"{during}, gone {gone}")
    check("help", shift and alt and shift != alt, f"{shift!r} and {alt!r}")

    arrange()
    choose(KB.id)
    view.requestActivate()
    called = bridge.name(KB.id)
    item = next((i for i in texts() if i[0].startswith(called + ", ")), None)
    held = []
    if item:  # the keyboard of the window on the device, then Tab until the handle has it
        QtTest.QTest.mouseClick(view, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, middle(KB.id).toPoint())
        step()
        for _ in range(8):
            QtTest.QTest.keyClick(view, QtCore.Qt.Key_Tab)
            step()
            held.append(view.activeFocusItem().objectName())
            if held[-1] == "turn handle":
                break
    got = []
    for key, mods in ((QtCore.Qt.Key_Right, QtCore.Qt.NoModifier), (QtCore.Qt.Key_Up, QtCore.Qt.NoModifier), (QtCore.Qt.Key_Left, QtCore.Qt.NoModifier),
                      (QtCore.Qt.Key_Down, QtCore.Qt.NoModifier), (QtCore.Qt.Key_Right, QtCore.Qt.ShiftModifier), (QtCore.Qt.Key_Right, QtCore.Qt.NoModifier),
                      (QtCore.Qt.Key_Right, QtCore.Qt.NoModifier)):
        QtTest.QTest.keyClick(view, key, mods)
        step()
        got.append(angle(KB.id))
    spin(.1)
    slider = next((face for name, role, face in texts() if name.startswith("Turn " + called)), None)
    name = slider and slider.text(QtGui.QAccessible.Name)
    role = slider and slider.role() == QtGui.QAccessible.Slider
    value = slider and slider.valueInterface() and slider.valueInterface().currentValue()
    bridge.undo()
    turn(KB.id, None)  # a click on the handle leaves the keys with the desk
    QtTest.QTest.keyClick(view, QtCore.Qt.Key_Right)
    step()
    moved = (entry(KB.id)["x"] - PLACES[KB.id][0], angle(KB.id))
    check("click", moved == (1, 0), f"after a click on the handle Right gives {moved[0]} mm and {moved[1]} degrees")
    check("keys", held[-1:] == ["turn handle"] and got == [1, 2, 1, 0, 15, 16, 17] and name == f"Turn {called}, 17 degrees" and role and value == 17 and angle(KB.id) == 0,
          f"Tab to {held[-1:]}, {got}, {name!r}, slider {role}, value {value}, undone to {angle(KB.id)}")


def escape_both():
    arrange()
    choose(KB.id)
    end = turn(KB.id, 30, hold=True)
    seen = angle(KB.id)
    QtTest.QTest.keyClick(view, QtCore.Qt.Key_Escape)
    step()
    mouse(QtCore.QEvent.MouseMove, end + QtCore.QPointF(20, 0))
    step()
    release(end)
    check("escape", seen == 30 and angle(KB.id) == 0, f"{seen}, then {angle(KB.id)}")
    arrange({"id": KB.id, "x": -300, "y": 0}, {"id": LAMP.id, "x": 0, "y": 0})
    choose(KB.id, LAMP.id)
    turn(LAMP.id, 90)
    kb, lamp = entry(KB.id), entry(LAMP.id)
    check("both", (kb["x"], kb["y"], kb["angle"], lamp["x"], lamp["y"], lamp["angle"]) == (0, -300, 90, 0, 0, 90), f"keyboard {kb}, lamp {lamp}")


try:
    view.show()
    view.resize(1440, 900)
    spin(.5)
    bridge.show("Ice Blue")
    view.rootObject().setProperty("place", "desk")
    spin(1)
    handles()
    start()
    fine_snap()
    centre()
    wall()
    lights()
    undo()
    live_keys()
    escape_both()
    reach((1440, 900))
    reach((820, 520))
    arrange()
    choose(BENT.id)
    shot("small-bent")
    end = turn(BENT.id, 30, hold=True)
    shot("small-turning")
    release(end)
    view.setSource(QtCore.QUrl())
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Turning check:", f"FAIL ({', '.join(bad)})" if bad else "PASS", flush=True)
os._exit(bool(bad))
