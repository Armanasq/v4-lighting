#!/usr/bin/env python3
"""The list "Ambient" on the page Profiles, as somebody uses it: the real window off screen, no service and no device. About 20 seconds.

    python3 tests/kinds_window_check.py          V4_SHOTS=/some/folder also saves screenshots

Pass criteria, written before the first run:
  list    Profiles, Ambient has an entry for each of kinds.KINDS in their order. A screen reader gets its name and one sentence or two of at most 140 letters, and
          its text is not cut off in a window of 1440 x 900 nor of 820 x 520
  drawn   each has a picture of its own: no two are the same and none is black. Drawing all of them for the first time takes at most 4 seconds of the processor,
          and asking for the list again, as each change does, at most 20 ms
  on      one press on Movie shows Movie with the layers of kinds.py, and marks it
  back    from Ice Blue to Movie to Game: "Back to Ice Blue" is there, one press shows Ice Blue again, and the button is gone
  own     "Make it your own" gives "My Movie" in the same list, shown, and opens the Studio. A change of its effects and another name leave Movie as it was; Undo
          takes back the name, then the change, then the copy. A second one is called otherwise. A press on one of the user's own shows it
  all     a strip that has its own profile since it was added: a press on each of the twelve shows that kind on it too, and the window says "Uses all your lights". So does one of the
          user's own made from it. Undo of the first press takes one step, and with the next other profile the strip has its own back, layer for layer
  app     "Show it with an app" opens the part Apps of the settings, and a rule made there brings Game while its program is in front
  time    Ambient Focus with 41.2 minutes left says "Focus, 42 min left" on Profiles and on the page of a device, within the window and not cut off, at both sizes. "Pause" and "Start again" reach
          the service; paused it says so and offers "Go on"; at the end "Your time is over". The slider makes it 25 minutes, which Undo takes back, and in the Studio the setting says "50 min" and
          nothing of a speed. With Movie nothing of this is there
  dials   Movie shows "Ambient light" with Brightness, Speed and a slider for each place that has lights, whole and within the window of 1440 x 900, and no "Tempo", which does nothing there.
          Brightness and Speed at 100 % are kept in the profile and said by the window; one drag is one step of Undo, and two Undos bring Movie back layer for layer. Ice Blue has none of it
  music   "Music behind the monitor" lists its seven with a picture of a desk each, none black and no two the same. Four Sides has Brightness at 50 % and Speed, no Tempo, and its words lie apart
  quiet   Qt has nothing to say about any .qml file
"""
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"kinds-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QT_QPA_PLATFORM="offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

from dataclasses import asdict  # noqa: E402

from v4.core import ipc, looks, scene  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

from PySide6 import QtCore, QtGui  # noqa: E402

from v4.devices import catalog  # noqa: E402
from v4.engine import kinds  # noqa: E402
from v4.window import app, profiles  # noqa: E402

catalog.connected = lambda: []
bad, problems = [], []
QtCore.qInstallMessageHandler(lambda kind, where, text: problems.append(text) if kind != QtCore.QtMsgType.QtDebugMsg and ".qml" in text else None)


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


STRIP = scene.Device("wled:000000000001", "Strip", "strip", 5000, 10, 1, 100, tuple(scene.Led(0, i, (((i + .5) * 50, 5.),)) for i in range(100)))
shown = [scene.BLACKWIDOW_V4, STRIP]
QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
live, rooms = ipc.Live(), ipc.Live("scene")
P = view.rootContext().contextProperty("P")
data = lambda: bridge.store.data  # noqa: E731


day = {}   # what the service says about the day that shows


def spin(seconds=.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                      "devices": {}, "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind, "by": "chroma"} for d in shown}, "colors": {}, **day})
        rooms.publish({"devices": [asdict(d) for d in shown]})
        bridge.tick()
        qt.processEvents()
        time.sleep(.02)


def faces():
    """Everything that a screen reader finds in the window: [(name, description, what it is, the face)]"""
    found, waiting = [], [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                found.append((child.text(QtGui.QAccessible.Name), child.text(QtGui.QAccessible.Description), child.role(), child))
                waiting.append(child)
    return found


def press(name):
    """As a screen reader does. False: there is no such button."""
    for text, _, role, face in faces():
        if text == name and role in (QtGui.QAccessible.Button, QtGui.QAccessible.RadioButton, QtGui.QAccessible.PageTab):
            face.actionInterface().doAction(QtGui.QAccessibleActionInterface.pressAction())
            spin(.3)
            return True
    return False


def cut():
    """The sentences of tiles that are cut off or that stand outside of theirs."""
    found, waiting = [], [view.rootObject()]
    while waiting:
        item = waiting.pop()
        waiting += item.childItems()
        if item.isVisible() and item.property("truncated") and item.property("text") in {about for _, about, _ in kinds.KINDS}:
            found.append(item.property("text")[:40])
    return found


def shot(name):
    if os.environ.get("V4_SHOTS"):
        spin(.6)
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/ambient-{name}.png")


def current():
    return looks.find(data(), data()["showing"]["look"])


def place(name):
    view.rootObject().setProperty("place", name)
    spin()


def same(look, name):
    return profiles.plain(look["layers"]) == profiles.plain(next(make for one, _, make in kinds.KINDS if one == name)())


def pictures():
    """{name: its picture as bytes}, and the seconds of the processor to draw them for the first time."""
    begin, found = time.process_time(), {}
    for one in P.ambient:
        made = bridge.pictures.images[one["picture"]]
        image = made() if callable(made) else made
        found[one["name"]] = bytes(image.constBits())
    return found, time.process_time() - begin


def window():
    view.show()
    view.resize(1440, 900)
    bridge.show("Ice Blue")
    spin(1.)
    drawn, took = pictures()
    begin = time.process_time()
    for _ in range(10):
        P.ambient  # noqa: B018
    again = (time.process_time() - begin) / 10
    darkest = min(max(picture) for picture in drawn.values())
    check("drawn", len(set(drawn.values())) == len(kinds.KINDS) and darkest > 40 and took <= 4 and again <= .02, f"{len(set(drawn.values()))} pictures, {took:.1f} s for all, the list again {1000 * again:.1f} ms")

    place("profiles")
    found = press("Ambient")
    spin(1.)
    heard = {name: about for name, about, *_ in faces()}
    wrong = [name for name, about, _ in kinds.KINDS if heard.get(name) != about or not about.endswith(".") or len(about) > 140]
    order = [one["name"] for one in P.ambient] == [name for name, *_ in kinds.KINDS]
    off = cut()
    shot("wide")
    view.resize(820, 520)
    spin(.8)
    off += cut()
    shot("small")
    view.resize(1440, 900)
    spin(.5)
    check("list", found and order and not wrong and not off, f"{len(kinds.KINDS)} kinds; without its sentence: {wrong}; cut off: {off}")

    press("Movie")
    marked = [one["name"] for one in P.ambient if one["on"]]
    check("on", current()["name"] == "Movie" and same(current(), "Movie") and marked == ["Movie"], f"{current()['name']}, marked {marked}")
    shot("movie")
    press("Game")
    name, went = current()["name"], press("Back to Ice Blue")
    check("back", name == "Game" and went and current()["name"] == "Ice Blue" and not any(text.startswith("Back to") for text, *_ in faces()), f"{name}, then {current()['name']}")

    press("Movie")
    made = press("Make it your own")
    mine, studio = current(), view.rootObject().property("place")
    first = mine["name"], mine["category"], same(mine, "Movie"), studio
    shot("studio")
    view.rootContext().contextProperty("D").setOpacity(.2, "")  # the layer that the Studio has chosen: Darker: room
    spin(.2)
    changed = not same(current(), "Movie") and same(looks.find(data(), "Movie"), "Movie")
    P.rename("Evening Film")
    renamed = current()["name"]
    place("profiles")
    press("Ambient")
    spin(.8)
    listed = [one["name"] for one in P.ambient if one["own"]]
    shot("own")
    history = [entry["text"] for entry in json.loads(bridge.store.history.read_text(encoding="utf-8"))["done"][-3:]]
    bridge.undo()
    after = [current()["name"], same(current(), "Movie")]
    bridge.undo()
    after += [current()["name"], same(current(), "Movie")]
    bridge.undo()
    after += [current()["name"], looks.find(data(), "My Movie") is None]
    for _ in range(2):
        bridge.show("Movie")
        P.own()
    both = sorted(one["name"] for one in P.ambient if one["own"])
    bridge.show("Movie")
    spin(.3)
    pressed = press(both[0]) and current()["name"] == both[0]
    check("own", made and first == ("My Movie", looks.AMBIENT, True, "studio") and changed and renamed == "Evening Film" and listed == ["Evening Film"]
          and after == ["My Movie", False, "My Movie", True, "Movie", True] and len(set(both)) == 2 and pressed, f"{first}, {renamed}, undone {after}; {both}; {history}")

    bridge.show("Ice Blue")
    bridge.setMode(STRIP.id, "own")
    bridge.open(STRIP.id)
    bridge.putEffect("fire")
    bridge.open("")
    on_strip = lambda: bridge._shown()[STRIP.id][0]  # noqa: E731
    now = lambda: json.dumps([data()["devices"], data()["showing"]["look"], sorted(look["name"] for look in data()["looks"])], sort_keys=True)  # noqa: E731
    its, before = (on_strip()["name"], profiles.plain(on_strip()["layers"])), now()
    place("profiles")
    press("Ambient")
    P.take("Cinema")
    bridge.undo()
    undone, missed = now() == before, []
    for name, *_ in kinds.KINDS:
        press(name)
        missed += [name] * (on_strip()["name"] != name or not P.one["used"].startswith("Uses all your lights."))
    spin(.2)
    said = any("Uses all your lights" in text for text, *_ in faces())
    press("Movie"), P.own()
    made = on_strip()["name"]
    bridge.show("Ice Blue")
    back = (on_strip()["name"], profiles.plain(on_strip()["layers"]))
    check("all", undone and not missed and said and made.startswith("My Movie") and back == its, f"not on the strip: {missed}, undone {undone}, said {said}, own {made}, then {back[0]}")

    P.take("Game")
    spin(.3)
    went = press("Show it with an app")
    section = view.rootContext().contextProperty("O").property("section")
    shot("apps")
    at = view.rootObject().property("place")
    view.rootContext().contextProperty("O").setRule("somegame", "Game")
    place("profiles")
    P.back()
    spin(.3)
    there, else_ = (looks.shown(data(), ["1532:0287"], app)["1532:0287"][0]["name"] for app in ("SomeGame", "editor"))
    check("app", went and at == "settings" and section == "apps" and (there, else_) == ("Game", "Ice Blue"), f"{at}: {section}; with the game in front {there}, else {else_}")
    time_left()
    sliders()
    view.setSource(QtCore.QUrl())
    check("quiet", not problems, "; ".join(problems[:4]))


def words(starts):
    """The texts that begin so, that are seen whole and lie in the window."""
    found, waiting = [], [view.rootObject()]
    while waiting:
        item = waiting.pop()
        waiting += item.childItems()
        text = item.property("text")
        if item.isVisible() and isinstance(text, str) and text.startswith(starts) and not item.property("truncated"):
            at = item.mapRectToScene(QtCore.QRectF(0, 0, item.width(), item.height()))
            found += [text] * QtCore.QRectF(0, 0, view.width(), view.height()).contains(at)
    return found


def time_left():
    seen, asked = {}, []
    P.take("Ambient Focus")
    day["day"] = {"left": 41.2 * 60, "minutes": 50, "paused": False}
    for size in ((1440, 900), (820, 520)):
        view.resize(*size)
        place("profiles")
        seen[f"profiles {size[0]}"] = words("Focus, 42 min left")
        shot(f"focus-{size[0]}")
        bridge.open(scene.BLACKWIDOW_V4.id)
        spin(.6)
        seen[f"device {size[0]}"] = words("Focus, 42 min left")
        shot(f"focus-device-{size[0]}")
        bridge.open("")
    view.resize(1440, 900)
    place("profiles")
    for name in ("Pause", "Start again"):
        press(name)
        asked.append(json.loads(ipc.collect("wonder") or "{}"))
    day["day"]["paused"] = True
    spin(.2)
    seen["paused"] = words("Focus is paused, 42 min left")
    press("Go on")
    asked.append(json.loads(ipc.collect("wonder") or "{}"))
    day["day"] = {"left": 0., "minutes": 50, "paused": False}
    spin(.2)
    seen["over"] = words("Your time is over")
    shot("focus-over")
    left = view.rootContext().contextProperty("U")
    minutes = lambda: next(layer for layer in current()["layers"] if layer["pattern"] == "day").get("minutes", 50)  # noqa: E731
    left.setMinutes(25, "")
    set_ = [minutes()]
    bridge.undo()
    set_.append(minutes())
    bridge.layer = next(layer for layer in current()["layers"] if layer["pattern"] == "day")["id"]
    place("studio")
    seen["studio"] = words("50 min")
    speed = words("Speed")
    shot("focus-studio")
    place("profiles")
    P.take("Movie")
    spin(.2)
    gone = not words("Your time is over") and not words("Start again")
    check("time", all(seen.values()) and asked == [{"do": what, "pattern": "day"} for what in ("pause", "again", "go on")] and set_ == [25, 50] and not speed and gone,
          f"not seen: {[name for name, found in seen.items() if not found]}, asked {[one.get('do') for one in asked]}, minutes {set_}, speed {speed}, gone {gone}")


def sliders():
    view.resize(1440, 900)
    P.take("Movie")
    place("profiles")
    first, said = json.dumps(current()["layers"]), P.ambient_dials
    seen = {text: words(text) for text in ("Ambient light", "Brightness", "Speed")}
    tempo = words("Tempo")
    shot("dials-1440")
    view.resize(820, 520)
    shot("dials-820")
    view.resize(1440, 900)
    for what in ("light", "speed"):
        for percent in (70, 85, 100):
            P.turn(what, percent, f"drag {what}")
        spin(.2)
    full = P.ambient_dials
    shot("dials-full")
    bridge.undo(), bridge.undo()
    back = json.dumps(current()["layers"]) == first
    P.take("Ice Blue")
    spin(.2)
    other = P.ambient_dials["shows"] or words("Ambient light")
    mine, drawn = [one for one in P.ready if one["note"].startswith("Music behind the monitor")], []
    for one in mine:
        image = bridge.pictures.images[one["picture"]]
        drawn.append(bytes((image() if callable(image) else image).constBits()))
    P.take("Four Sides")
    spin(.2)
    now = P.ambient_dials
    check("music", len(mine) == len(set(drawn)) == 7 and min(max(one) for one in drawn if one) > 150 and now["light"] == 50 and now["paced"] and words("Off") and words("At once") and not words("Tempo"),
          f"{len(mine)} with {len(set(drawn))} pictures, {now}")
    check("dials", all(seen.values()) and not tempo and said["shows"] and full["light"] == full["speed"] == 100 and back and not other,
          f"seen {seen}, tempo {tempo}, first {said}, full {full}, back {back}, with another {other}")


try:
    window()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Ambient list check:", f"FAIL ({', '.join(bad)})" if bad else "PASS", flush=True)
os._exit(bool(bad))
