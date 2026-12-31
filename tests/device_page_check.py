#!/usr/bin/env python3
"""The page of one device as a person sees it: drawn with its real shaders on a simulated screen, clicked with a real mouse, read back from the picture. No service is
started and no device is touched. Linux only, as the light round a device is drawn by shaders, which need a screen. About three minutes.

    python3 tests/device_page_check.py [part ...]     V4_SHOTS=/some/folder also saves pictures

Pass criteria, written before the page was rebuilt. "Both sizes" are 1440 x 900 and 820 x 520. "All kinds" are a strip that lies free, along the desk, in segments and behind a
monitor, each with its light and with its place and hardware open; a controller with one color; a keyboard, a laptop, a mat and a mouse.
  contrast  every light is white, the brightest that there is. Then no text of the page has less than 4.5 to 1 (WCAG 2.2, 1.4.3) against what is really behind it: the text is
            taken away, the picture is read, and 99 of 100 pixels behind each text count (the last one may be the line round a button). Text of what is switched off is
            not measured, as WCAG has it. The measure itself is tried first: white on black gives 21, #767676 on white 4.54, both published by the W3C
  apart     with a device name of 40 letters, the most the page takes, at both sizes and with all kinds: no two texts lie over each other, no button lies over another one, no text is cut off
  clicks    the ten things done most on the page of a strip, with a real mouse, from the moment the page is open, and read back from what is saved. Never more clicks than on the page
            before, where this same part counted: another pattern 1, a ready set of colors 1, another color in the effect 2, speed 1, brightness 1, one plain color on all of it 1,
            a pattern from sound 2, a color on one piece 2, a profile of its own 1, a pattern for when nobody is there 2
  kept      every control that the page before had is still there by name, the renamed ones by their new name: see OLD and RENAMED
  length    100 lights on 5 cm are 2000 on each metre, which nobody makes. The page says so where the length is typed and on its first view, names the unit, and offers 166.7 cm, as
            60 a metre are the most usual. One click takes it. With 187 cm, 53 a metre, nothing is said
  keyboard  Tab reaches every control of the page, in its light and in both halves of its place, and each has a name. In the picture the arrow keys choose one light after the other
  large     what the page is about is large: the frame round the lit strip takes at least a third of the page's middle in width and in height at 1440 x 900, along the desk and
            behind a monitor. A laptop opened straight from the page of a strip is as large as one opened from the list of all devices
  sight     the parts "Base", "When you type" and "When idle", and the switch to what is set once, are in the window at both sizes for every kind of device without scrolling;
            at 1440 x 900 speed and strength of the effect are too
  quick     a length typed while the page is open is in the picture within a second, half of the time (the median of 5; .14 s on a busy computer. Before the small pictures
            of the effects shared one answer of the desk it was 3.5 s)
  quiet     Qt and QML report nothing during all of this
"""
import atexit
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from base64 import b64encode
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"page-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), XDG_CONFIG_HOME=str(TMP / "config"))
r, w = os.pipe()
screen = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "1920x1080x24", "-nolisten", "tcp"], pass_fds=[w], stderr=subprocess.DEVNULL)
atexit.register(screen.kill)
os.environ.update(DISPLAY=":" + os.read(r, 16).decode().strip(), QT_QPA_PLATFORM="xcb", LIBGL_ALWAYS_SOFTWARE="1", NO_AT_BRIDGE="1", QSG_RENDER_LOOP="basic")
os.environ.pop("WAYLAND_DISPLAY", None)

from dataclasses import asdict  # noqa: E402

from v4.core import ipc, scene  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

import numpy as np  # noqa: E402
from PySide6 import QtCore, QtGui, QtTest  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.devices.network import light  # noqa: E402
from v4.window import app, lamps  # noqa: E402

catalog.connected = lambda: []
SIZES = (1440, 900), (820, 520)
LONG = "Light strip behind the big left monitor"  # 39 letters
STRIP, ONE, LAPTOP, KEYBOARD, MAT, MOUSE = "banlanx:ffff00000001", "elk:000000000002", scene.TITAN_KEYBOARD.id, scene.BLACKWIDOW_V4.id, scene.GOLIATHUS.id, "feed:1"
KINDS = {"keyboard": KEYBOARD, "laptop": LAPTOP, "mat": MAT, "mouse": MOUSE, "one": ONE}
BEFORE = {"pattern": 1, "palette": 1, "color": 2, "speed": 1, "brightness": 1, "plain": 1, "sound": 2, "piece": 2, "own": 1, "idle": 2}  # counted by this check on the page before


def found(id, name, kind="strip", **more):
    return {"id": id, "family": id.partition(":")[0], "name": name, "count": 1, "length": 5000, "address": "Bluetooth", "own": None, "kind": kind, "supply": None, "spacing": None, "measured": True,
            "near": False, "density": 0, **more}


told = {"lights": [found(STRIP, "SP548E", length=1870, supply={"volts": 5, "amps": 1.5, "watts": 12, "plug": False}), found(ONE, "ELK-BLEDOM", kind="other")],
        "families": {f: {"name": f, "hint": "", "needs": [], "effects": ["Rainbow flow", "Rainbow stars"] if f == "banlanx" else []} for f in ("banlanx", "elk")}}
lamps.Lamps._talk = lambda self, question, answer: answer.update(told)
mouse = scene.Device(MOUSE, "Test mouse", "mouse", 68, 120, 1, 2, (scene.Led(0, 0, ((34., 85.),)), scene.Led(0, 1, ((34., 30.),))))
shown = [scene.BLACKWIDOW_V4, scene.GOLIATHUS, scene.TITAN_KEYBOARD, mouse, light.place({"id": STRIP, "family": "banlanx", "name": "SP548E", "count": 1, "zone": 100, "length": 5000, "pieces": True}),
         light.place({"id": ONE, "family": "elk", "name": "ELK-BLEDOM", "count": 1, "length": 5000})]
bad, complaints, Qt, test, Role = [], [], QtCore.Qt, QtTest.QTest, QtGui.QAccessible.Role
QtCore.qInstallMessageHandler(lambda kind, where, text: complaints.append(text) if ".qml" in text else None)
QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
live, rooms = ipc.Live(), ipc.Live("scene")
K, Y = (view.rootContext().contextProperty(letter) for letter in "KY")
parts = sys.argv[1:]
COLORS = {d.id: b64encode(b"\xff" * (3 * d.rows * d.columns)).decode() for d in shown}


def check(name, wrong, said=""):
    """`wrong` is a list of what is not as it should be."""
    wrong = [w for w in wrong if w]
    print(f"{'FAIL' if wrong else 'PASS'}  {name:9} {len(wrong)} {str(wrong)[:1500] if wrong else said}", flush=True)
    bad.extend([name] if wrong else [])


def beat():
    live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                  "devices": {}, "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind} for d in shown}, "colors": COLORS})
    rooms.publish({"devices": [asdict(d) for d in shown]})
    bridge.tick()


def spin(seconds=.3, until=lambda: False):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not until():
        beat()
        qt.processEvents()
        time.sleep(.01)


def items(of=None):
    """Everything in the window that can be seen, without what is switched off or invisible."""
    for child in (of or view.contentItem()).childItems():
        if child.isVisible() and child.opacity() > .01:
            yield child
            yield from items(child)


def seen(item, inner=None):
    """Where an item, or a part of it, is in the window, less what the edges around it cut off."""
    rect = item.mapRectToScene(inner or QtCore.QRectF(0, 0, item.width(), item.height())).intersected(QtCore.QRectF(0, 0, view.width(), view.height()))
    above = item.parentItem()
    while above:
        if above.clip():
            rect = rect.intersected(above.mapRectToScene(QtCore.QRectF(0, 0, above.width(), above.height())))
        above = above.parentItem()
    return rect


def texts():
    """[(item, where its letters are)] of every text that is seen by at least two thirds."""
    result = []
    for item in items():
        if item.inherits("QQuickText") and (item.property("text") or "").strip():
            whole = item.mapRectToScene(item.boundingRect())
            part = seen(item, item.boundingRect())
            if whole.width() * whole.height() > 0 and part.width() * part.height() > .66 * whole.width() * whole.height():
                result.append((item, part))
    return result


def faces():
    waiting = [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                yield child
                waiting.append(child)


def called(face):
    return face.text(QtGui.QAccessible.Name)


def controls():
    """[(name, item)] of everything that can have the keyboard or be pressed."""
    return [(called(f), f.object()) for f in faces() if f.object() and (f.state().focusable or f.role() in (Role.Button, Role.CheckBox, Role.RadioButton, Role.Slider)) and not f.state().disabled]


def named(name):
    hit = [item for text, item in controls() if text == name or text.startswith(name + ", ")] or [item for text, item in controls() if text.startswith(name)]
    if not hit:
        raise LookupError(name, sorted({text for text, _ in controls()}))
    return next((item for item in hit if seen(item).width() * seen(item).height() > 60), hit[0])


def press(at):
    point = QtCore.QPoint(round(at.x()), round(at.y()))
    test.mouseMove(view, point)
    spin(.08)
    test.mouseClick(view, Qt.LeftButton, Qt.NoModifier, point)
    spin(.35)


def click(name, across=.5):
    """A click with the mouse on what of it can be seen. Nothing is scrolled: what is not in the window cannot be hit."""
    item = named(name)
    part = seen(item)
    if part.width() < 4 or part.height() < 4:
        raise LookupError(name, "is not in the window")
    press(QtCore.QPointF(part.x() + across * part.width(), part.center().y()))


def activate(name):
    """As a screen reader does it, so also where one has to scroll first."""
    face = next(f for f in faces() if called(f) == name)
    face.actionInterface().doAction("Press")
    spin(.3)


def settled():
    """The texts once nothing on the page moves any more: a note that comes in pushes the others down."""
    last = before = []
    for _ in range(40):
        now = texts()
        where = [(part.x(), part.y(), item.property("text")) for item, part in now]
        if where == before:
            return now
        last, before = before, where
        spin(.25)
    raise RuntimeError("the page never rests", [a for a, b in zip(where, last) if a != b][:4])


def picture():
    image = view.grabWindow().convertToFormat(QtGui.QImage.Format_RGB888)
    return np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[:, :image.width() * 3].reshape(image.height(), -1, 3).copy(), image.width() / view.width()


def shot(name):
    if os.environ.get("V4_SHOTS"):
        beat()
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/{name}.png")


def ratio(ink, behind):
    """The contrast of a color to each of many others, all 0 to 255, by WCAG 2.2."""
    def bright(c):
        c = np.asarray(c, float) / 255
        return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) @ (.2126, .7152, .0722)
    a, b = bright(ink), bright(behind)
    return (np.maximum(a, b) + .05) / (np.minimum(a, b) + .05)


def page():
    """The page of the device. Before it had `placing` it was known by its `shelf`."""
    return next((i for i in items() if i.property("shelf") is not None and i.property("page") is not None), None)


def halves():
    """The parts of the page, each open in its turn: the light, and for a strip both halves of its place and hardware, for others the settings of the device."""
    yield "light"
    if any(name == "Place and hardware" for name, _ in controls()):
        for label in ("Where it lies", "Strip and supply"):
            activate("Place and hardware")
            activate(label)
            yield label
        activate("Light")
    elif any(name == "Device settings" for name, _ in controls()):
        activate("Device settings")
        yield "settings"
        activate("Light")


def lay(how):
    K.select([STRIP], "only")
    if how == "screen":
        Y.toScreen()
    elif how == "place":
        Y.choosePlace("window")
    else:
        K.along("under")
        K.setNumber("length", "187" if how == "free" else "435")
        if how == "segments":
            Y.toSegments()
        elif how == "free":
            K.setNumber("y", "0")
    spin(.4)


def opened(name):
    """Open the page of one kind, from the list of all devices."""
    bridge.open("")
    spin(.2)
    bridge.open(KINDS.get(name, STRIP))
    spin(.6)
    if name not in KINDS:
        lay(name)


def states(each=("free", "desk", "segments", "screen", "place", *KINDS)):
    for name in each:
        opened(name)
        for half in halves():
            yield f"{name}, {half}" if half != "light" or name not in KINDS else name


def contrast():
    known = float(ratio((255, 255, 255), (0, 0, 0))), float(ratio((0x76,) * 3, (255, 255, 255)))
    wrong, least, count = ["" if abs(known[0] - 21) < .01 and abs(known[1] - 4.54) < .01 else f"the measure gives {known}"], (99, ""), 0
    for size in SIZES:
        view.resize(*size)
        for state in states():
            all_ = [(item, part) for item, part in settled() if item.isEnabled()]
            inks = []
            for item, _ in all_:
                strength, above = item.property("color").alphaF(), item
                while above:
                    strength, above = strength * above.opacity(), above.parentItem()
                inks.append(strength)
            was = [item.opacity() for item, _ in all_]
            for item, _ in all_:
                item.setOpacity(0)
            pixels, scale = picture()
            for (item, _), opacity in zip(all_, was):
                item.setOpacity(opacity)
            shot(f"contrast-{size[0]}-{state}")
            for (item, part), strength in zip(all_, inks):
                behind = pixels[round(part.top() * scale):round(part.bottom() * scale), round(part.left() * scale):round(part.right() * scale)].reshape(-1, 3).astype(float)
                color = item.property("color")
                ink = np.array([color.red(), color.green(), color.blue()], float) * strength + behind * (1 - strength)
                got = float(np.percentile([ratio(i, b) for i, b in zip(ink[::7], behind[::7])] if strength < .99 else ratio(ink[0], behind), 1))
                count += 1
                least = min(least, (got, f"{item.property('text')[:50]!r} in {state} at {size[0]}"))
                if got < 4.5:
                    wrong.append(f"{got:.2f} {item.property('text')[:50]!r} in {state} at {size[0]}")
    check("contrast", list(dict.fromkeys(wrong)), f"{count} texts, the least is {least[0]:.2f} for {least[1]}")


def crossing(a, b, most=3):
    both = a.intersected(b)
    return both.width() > most and both.height() > most


def under(item, other):
    while item:
        if item == other:
            return True
        item = item.parentItem()
    return False


def apart():
    wrong = []
    bridge.rename(STRIP, LONG)
    for size in SIZES:
        view.resize(*size)
        for state in states():
            where = f"in {state} at {size[0]}"
            shot(f"apart-{size[0]}-{state}")
            words = settled()
            for i, (item, part) in enumerate(words):
                if item.property("truncated"):
                    wrong.append(f"cut off: {item.property('text')[:60]!r} {where}")
                whole = item.mapRectToScene(item.boundingRect())
                if part.width() < whole.width() - 1.5:
                    wrong.append(f"runs out at the side: {item.property('text')[:60]!r} {where}")
                wrong.extend(f"{item.property('text')[:40]!r} over {other.property('text')[:40]!r} {where}" for other, there in words[i + 1:] if crossing(part, there))
            buttons = [(name, item, seen(item)) for name, item in controls() if not name.startswith(("Light ", "Choose lights", "Start", "End", "Corner", "Drag")) and not any(part in name for part in ("from the top", "the middle, turned", "Nodes of the mesh")) and item.isVisible()]  # a layer is a button behind its own small ones, a keyboard lies on its mat, and the nodes are the whole picture
            wrong.extend(f"button {a!r} over {b!r} {where}" for i, (a, one, p) in enumerate(buttons) for b, two, q in buttons[i + 1:] if crossing(p, q) and not under(one, two) and not under(two, one))
    bridge.rename(STRIP, "")
    check("apart", list(dict.fromkeys(wrong)), "nothing lies over anything else and nothing is cut off, at both sizes")


def tiles():
    """The effects that can be seen without scrolling, in their order."""
    return [name for name, item in controls() if item.metaObject().className().startswith("Tile") and seen(item).height() > 30]


def layer():
    return bridge._look() and next((one for one in bridge._look()["layers"] if one["id"] == bridge.layer), {}) or {}


def hue():
    """A place in the row of hues of the open picker, which is 19 above its field for a number."""
    field = seen(named("Color as a number"))
    return QtCore.QPointF(field.x() + .6 * field.width(), field.y() - 19)


def clicks():
    painted = lambda: json.dumps(bridge.page["painted"]) + json.dumps(bridge._look(), default=str)  # noqa: E731
    routes = {  # what is clicked, one after the other, and what must be another one then
        "pattern": ([lambda: next(name for name in tiles() if name not in ("One color", "Together"))], lambda: layer().get("pattern")),
        "palette": (["Ice colors"], lambda: layer().get("colors")),
        "color": (["Color 2", hue], lambda: layer().get("colors")),
        "speed": ([("Speed", .8)], lambda: layer().get("seconds")),
        "brightness": ([("Brightness of SP548E", .3)], lambda: bridge.page["brightness"]),
        "plain": (["Red on the selected lights"], painted),
        "sound": (["From sound", lambda: tiles()[0]], lambda: layer().get("pattern")),
        "piece": ([lambda: seen(named("Light 30")).center(), "Green on the selected lights"], lambda: "#00ff00" in painted().lower() and 0 < len(bridge.page["selection"]) < 10),
        "own": (["On its own"], lambda: bridge.page["mode"]),
        "idle": (["When idle", lambda: tiles()[0]], lambda: len([one for one in bridge._look()["layers"] if one.get("when") == "idle"])),
    }
    wrong, counted = [], {}
    for size in SIZES:
        view.resize(*size)
        for name, (steps, what) in routes.items():
            opened("desk")
            was = what()
            try:
                for step in steps:
                    step = step() if callable(step) else step
                    press(step) if isinstance(step, QtCore.QPointF) else click(*step) if isinstance(step, tuple) else click(step)
                if what() == was:
                    wrong.append(f"{name} at {size[0]}: {len(steps)} clicks change nothing of {str(was)[:80]}")
            except (LookupError, IndexError) as trouble:
                wrong.append(f"{name} at {size[0]}: {str(trouble)[:80]}")
            shot(f"clicks-{size[0]}-{name}")
            counted[name] = len(steps)
            bridge.setMode(STRIP, "flow")
            bridge.show("Synced Rainbow")
            bridge.resetLook()
            spin(.2)
    wrong.extend(f"{name}: {counted[name]} clicks, before {BEFORE[name]}" for name in BEFORE if counted[name] > BEFORE[name])
    check("clicks", wrong, f"{counted}, no more than before, at both sizes without scrolling")


def plain(name):
    """The name of a control without what changes: numbers, colors, the present value."""
    return re.sub(r"[\d.]+", "#", re.split(r", |: ", name)[0])


def kept():
    view.resize(*SIZES[0])
    wrong, now = [], {}
    for state in states():
        there = now.setdefault(state.partition(",")[0], set())
        there |= {plain(name) for name, _ in controls()}
        for more in ("More settings", "Change", "Choose another place"):  # what opens on the page and over it
            if any(name == more for name, _ in controls()):
                activate(more)
                there |= {plain(name) for name, _ in controls()}
                QtTest.QTest.keyClick(view, QtCore.Qt.Key_Escape)
                spin()
    if "write" in parts:  # the lists below come from the page before
        print(json.dumps({k: sorted(v) for k, v in now.items()}))
    for kind, names in OLD.items():
        names = set((COMMON + " | " + names).split(" | ")) - (set() if kind in ("keyboard", "laptop") else GONE)
        wrong.extend(f"{name!r} of {kind}" for name in sorted(names) if RENAMED.get(name, name) not in now[kind])
    supply = bridge.lamps.known[STRIP]["supply"]  # the help for the watts of one metre is there at 12 V and 24 V. At 5 V the app counts the LEDs instead, on purpose
    for volts in (12, 5):
        supply["volts"] = volts
        bridge.lamps.changed.emit()
        opened("desk")
        for more in ("Place and hardware", "Strip and supply", "Change"):
            activate(more)
        wrong += [] if (volts == 12) == any("the watts for one metre" in name for name, _ in controls()) else [f"the help for the watts at {volts} V"]
    check("kept", wrong, f"{sum(len(names.split(' | ')) for names in OLD.values())} controls in {len(OLD)} kinds")


def length():
    view.resize(*SIZES[0])
    wrong = []
    opened("desk")
    said = lambda: [name for name in map(called, faces()) if "cannot be" in name]  # noqa: E731
    K.setNumber("length", "5")
    spin()
    first = said()
    shot("length-first")
    if not first or "100 lights on 5 cm" not in first[0] or "166.7 cm" not in first[0]:
        wrong.append(f"the first view says {first}")
    try:
        activate("Place and hardware")
        activate("Strip and supply")
        field, notes = seen(named("Length of the strip in cm")), [seen(item) for item, _ in texts() if "cannot be" in item.property("text")]
        shot("length-typed")
        if not any(0 <= note.y() - field.bottom() < 40 and abs(note.x() - field.x()) < 200 for note in notes):
            wrong.append(f"beside the field at {field} there is {notes}")
        activate("Use 166.7 cm")
        if abs(K.one["length"] - 1667) > 5 or said():
            wrong.append(f"after the click it is {K.one['length']} mm and says {said()}")
        K.setNumber("length", "187")
        spin()
        if said():
            wrong.append(f"at 187 cm it says {said()}")
    except (LookupError, StopIteration) as trouble:
        wrong.append(repr(trouble)[:200])
    check("length", wrong, first)


def keyboard():
    wrong, count = [], 0
    for size in SIZES:
        view.resize(*size)
        for state in states(("desk", "segments", "screen", "one", "keyboard")):
            there, met = {}, set()
            for name, item in controls():
                if item.property("activeFocusOnTab") and item.isEnabled():
                    there[name] = item
            named("All gear").forceActiveFocus(Qt.TabFocusReason)
            for _ in range(140):
                now = view.activeFocusItem()
                if now in met:
                    break
                met.add(now)
                test.keyClick(view, Qt.Key_Tab)
                beat()
                qt.processEvents()
            wrong.extend(f"Tab never comes to {name!r} in {state} at {size[0]}" for name, item in there.items() if item not in met)
            wrong.extend(f"no name: {item} in {state}" for name, item in controls() if not name)
            count += len(there)
    opened("desk")
    test.keyClick(view, Qt.Key_Tab)
    try:
        named("Choose lights").forceActiveFocus(Qt.TabFocusReason)
        chosen = []
        for key in (Qt.Key_Right, Qt.Key_Right, Qt.Key_Left):
            test.keyClick(view, key)
            spin(.1)
            chosen.append(list(bridge.page["selection"]))
        if chosen != [[0], [1], [0]]:
            wrong.append(f"right, right, left chose {chosen}")
    except LookupError as trouble:
        wrong.append(repr(trouble)[:80])
    check("keyboard", list(dict.fromkeys(wrong)), f"{count} controls reached by Tab, and one light after the other by arrows")


def large():
    view.resize(*SIZES[0])
    wrong, sizes = [], {}
    for kind in ("desk", "screen"):
        opened(kind)
        found_ = [seen(item) for name, item in controls() if name.startswith("Light ")] or [QtCore.QRectF()]
        # what is lit, for the page before drew its lights apart from where they lie: there the picture of the desk counts
        if page().property("placing") is None:
            found_ = [seen(item) for item in items() if item.objectName() == "desk from above"] or [QtCore.QRectF()]
        lights = found_[0]
        for one in found_[1:]:
            lights = lights.united(one)
        room, high = 832, 900 - 60 - 40
        sizes[kind] = round(lights.width()), round(lights.height())
        if lights.width() < room / 3 or lights.height() < high * .37 / 3 * 1.2:
            wrong.append(f"{kind}: the lights take {sizes[kind]} of {room} x {high}")
    def laptop():
        return seen(next(item for name, item in controls() if name.startswith("Q"))).width() if False else round(next(i for i in items() if i.property("number") is not None and i.property("glow") and i.property("mm")).property("mm"), 3)
    opened("laptop")
    alone = laptop()
    opened("desk")
    bridge.open(LAPTOP)
    spin(.6)
    if laptop() != alone:
        wrong.append(f"a laptop after a strip is drawn at {laptop()} pixels a mm, else at {alone}")
    check("large", wrong, f"{sizes}, a laptop at {alone} pixels a mm both ways")


def sight():
    wrong = []
    for size in SIZES:
        view.resize(*size)
        for name in ("desk", "screen", *KINDS):
            opened(name)
            once = "Place and hardware" if name not in KINDS else "Device settings" if name in ("keyboard", "laptop") else None
            for part in ("Base", "When you type", "When idle", *([once] if once else []), *(("Speed", "Strength") if size == SIZES[0] and name != "one" else ())):
                item = next((item for called, item in controls() if called == part or called.startswith(part + ",")), None)
                whole = item and item.mapRectToScene(QtCore.QRectF(0, 0, item.width(), item.height()))
                if not item or seen(item).width() * seen(item).height() < .98 * whole.width() * whole.height():
                    wrong.append(f"{part!r} of {name} at {size[0]}")
            shot(f"sight-{size[0]}-{name}")
    check("sight", wrong, "at both sizes")


def quick():
    view.resize(*SIZES[0])
    opened("desk")
    spent = []
    for i in range(5):
        beat()
        start = time.perf_counter()
        K.setNumber("length", str(430 + i))
        qt.processEvents()
        spent.append(time.perf_counter() - start)
    check("quick", [f"{sorted(spent)[2]:.2f} s"] if sorted(spent)[2] > 1 else [], f"{sorted(spent)[2]:.2f} s")


COMMON = (  # of every kind
    "# more palettes | Add a color | Add light | All gear | All profiles | Ball and Wall | Base | Blink | Breathing | Brighter wins | Brightness of all lights | "
    "By itself | Car | Checkers | Chemical Waves | City | Code Rain | Color # | Comets | Cover | Cycle | Desk | Drift | Falling Blocks | Fire | Fire colors | Fireflies | "
    "Football | From a picture | From sound | From the mouse | Gear | Gradient | Heartbeat | Helix | Hide Together | Hungry Snake | Ice colors | Jungle | Key Map | "
    "Lagoon colors | Lava Lamp | Lavender Field colors | Lightning Generator | Marbles | Mosaic | Neon colors | Next profile | Northern Lights | Ocean | On its own | "
    "One color | Picture | Plasma | Previous profile | Radar | Rain | Rain on Water | Rainbow colors | Rings | Room | Scanner | Settings | "
    "Signal that decides whether it shows | Signal that it follows | Snake | Soft add | Speed | Spiral | Starlight | Steps | Street | Strength | Sunset colors | Swell | "
    "Synth City colors | Table Tennis | Thunderstorm | Tint | Together | Traffic | Turn the lights off | Undo | Warm White colors | Wave | When idle | "
    "When it changes by itself | When you type | Wipe | With the desk | Zones")
ANY = (  # of every strip
    "# V | All | Amperes of the supply in A | Any color | Around the desk | Behind a monitor | Blue on the selected lights | Brightness of SP#E | Change | "
    "Cyan on the selected lights | Done | Follows the profile | Green on the selected lights | I don't know | "
    "Length of the strip in cm | Light off on the selected lights | Magenta on the selected lights | Mirrors | No | Orange on the selected lights | Own effect | "
    "Red on the selected lights | Rename SP#E | Same color | Take a strip off its reel before it is lit# | "
    "The app dims the strip to what you enter# That helps against a supply that is too small | Under it | Under its edge | What is known about SP#E | "
    "What the strip takes in W per metre | White on the selected lights | Yellow on the selected lights | Yes")
OLD = {  # what the page before had, written down by this part in it with "write"
    "free": ANY + " | " + ("Back left corner | Behind | End | End of the strip | Front | Front left corner | Divide into segments | Left | Right | Start | Start here | Start here in the picture | "
        "Start of the strip | Starting corner | Turn direction | First along the front | First along the right side"),
    "desk": ANY + " | " + ("Back left corner | Back right corner | Behind | End | End of the strip | Feed it from both ends# | Front | Front left corner | Front right corner | Divide into segments | "
        "Left | Right | Start | Start here | Start here in the picture | Start of the strip | Starting corner | Turn direction | First along the front | First along the right side"),
    "segments": ANY + " | " + ("Add | Add a corner | Blink this segment white for # seconds | Corner # of segment # | Feed it from both ends# | Height of segment # above the desk in cm | "
        "Later on the data line | Length of segment # in cm | Lights on segment # | Lights per metre on segment # | One piece again | Remove this segment | Segment # | "
        "Segment # shines | Split | Surface of segment # | Turn its direction"),
    "screen": ANY + " | " + ("Color of the wall | Diagonal of the screen in inch | Distance from the strip to the wall in cm | Four sides | Height of the screen in cm | Left | "
        "Lower edge of the screen above the desk in cm | Monitor | Start in the picture | Starting corner | Strip | Three sides | Up | Width of the screen in cm"),
    "keyboard": ("# key | ' key | - key | / key | ; key | = key | A key | All | Any color | Arrows | B key | Bksp key | Blue on the selected lights | "
        "Brightness of BlackWidow V# | C key | Caps key | Cyan on the selected lights | D key | Del key | E key | End key | Enter key | Esc key | F key | F keys | "
        "F# key | Fn key | G key | Green on the selected lights | H key | Hm key | I key | Ins key | J key | K key | KP# key | KP* key | KP+ key | KP- key | KP/ key | "
        "KPEnt key | KPNum key | L key | LAlt key | LCtrl key | LShift key | Light off on the selected lights | M key | M# key | Magenta on the selected lights | "
        "Media key # key | Menu key | N key | Number pad | O key | Orange on the selected lights | P key | Pau key | PgD key | PgU key | Prt key | Q key | R key | RAlt key | "
        "RCtrl key | RShift key | Red on the selected lights | Rename BlackWidow V# | S key | Same color | Scr key | Side light # | Space key | T key | Tab key | "
        "Test the keys | U key | V key | W A S D | W key | What is known about BlackWidow V# | White on the selected lights | Win key | X key | Y key | "
        "Yellow on the selected lights | Z key | [ key | \\ key | ] key | ` key | ← key | ↑ key | → key | ↓ key"),
    "laptop": ("# key | ' key | * key | + key | - key | / key | ; key | = key | A key | All | Alt key | AltGr key | Any color | B key | Bksp key | Blue on the selected lights | "
        "Brightness of SteelSeries KLC | C key | Caps key | Ctrl key | Cyan on the selected lights | D key | Del key | E key | Enter key | Esc key | F key | F# key | "
        "Fn key | G key | Green on the selected lights | H key | I key | Ins key | J key | K key | L key | Light off on the selected lights | M key | "
        "Magenta on the selected lights | Mirrors | N key | Num key | O key | Orange on the selected lights | P key | Power key | PrtSc key | Q key | R key | "
        "Red on the selected lights | Rename SteelSeries KLC | S key | Same color | Shift key | Space key | T key | Tab key | Test the keys | U key | V key | W key | "
        "What is known about SteelSeries KLC | White on the selected lights | Win key | X key | Y key | Yellow on the selected lights | Z key | [ key | \\ key | ] key | "
        "` key | ← key | ↑ key | → key | ↓ key"),
    "mat": ("Brightness of Goliathus Extended Chroma | Light | Mirrors | Rename Goliathus Extended Chroma | What is known about Goliathus Extended Chroma"),
    "mouse": ("All | Any color | Blue on the selected lights | Brightness of Test mouse | Cyan on the selected lights | Green on the selected lights | "
        "Light off on the selected lights | Magenta on the selected lights | Mirrors | Orange on the selected lights | Red on the selected lights | Rename Test mouse | "
        "Same color | What is known about Test mouse | White on the selected lights | Yellow on the selected lights"),
    "one": ("Brightness of ELK-BLEDOM | Light | Mirrors | Rename ELK-BLEDOM | What is known about ELK-BLEDOM"),
}
RENAMED = {"Own effect": "Built-in effect",  # beside "On its own" the two sounded alike
           "Under its edge": "Under the edge of the desk", "Under it": "Under the desk"}  # they are among the pictures of all places
GONE = {"Key Map"}  # a pattern for keys, gone where there are none

if __name__ == "__main__":
    view.show()
    spin(20, lambda: bridge.lamps.known and STRIP in {d["id"] for d in bridge.devicesFound})
    bridge.show("Synced Rainbow")
    for part in (contrast, apart, clicks, kept, length, keyboard, large, sight, quick):
        if not parts or part.__name__ in parts:
            part()
    check("quiet", complaints, "nothing from Qt")
    raise SystemExit(bool(bad))
