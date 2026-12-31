#!/usr/bin/env python3
"""What somebody meets who uses the app for the first time: a strip is added, a second one, a device goes away, no sound. The real window off screen and the
real list of network lights in a folder of its own, with made-up devices. No service is started and no device is touched. About a minute.

    python3 tests/first_use_check.py [part ...]          V4_SHOTS=/some/folder also saves screenshots

Pass criteria, written before the first run:
first    the first strip that is added goes with the desk, also when the window asks before any service has lit it: it has no entry in looks.json. The message
         calls it SP548E, not banlanx:..., and says that it shows the profile of the desk. The second one starts with a profile of its own, the message says so, and so does
         the third. When all strips there are on their own, a new one goes with the desk. The name of the first is no matter: it is "Shelf" by then
late     the answer about a new light counts at once also while other questions wait, and what the user chose meanwhile stays as chosen
only     a strip that is the only light: it is on the Gear page within 1 s, not after the 10 s that a missing device is waited for
back     the list of added lights has the names that the user gave. The one removed can be put back: same place in the list, same name, same length and supply
again    a search found one light that is there and one that is not. "Added" is said of the first one only; after Remove it can be added again, and
         after "Put it back" it is added. One that is added now, removed and added once more goes the same way
popup    7 strips wait for an answer about their supply. At 1440 x 900 and at 820 x 520 the list behind the profile ends inside the window, and
         the last "Tell it" can be reached with Tab: then it is whole inside the window
names    two keyboards of one model are "BlackWidow V4" and "BlackWidow V4 2", also on the page of each. A name that another device has gets " 2", with a message
gone     a keyboard, the second of its model and a mouse pad are pulled, each with its page open: within 4 s the window says "BlackWidow V4 2 is not connected any more", the page is closed, and
         no property of the window fails meanwhile. The same if it was the only device (the service then sends the two usual ones, and the BlackWidow is one of them), and if the page
         Gear is open. Two that go together are in one sentence, and one that comes back leaves it. Nothing is said if the system still lists the device (its page stays for 10 s, as it may only start again), while all
         lights are switched off, and for a strip that the user removes
dark     Bluetooth is off: at 1440 x 900 the bar has the words "Bluetooth is off", the whole text names both strips by their names in the app
single   profiles made for one device are not among those that the list at the top offers, nor in Next and Previous (as many steps as there are others lead back to the
         first), nor in the menu of the tray. On the page Profiles they come last, with "Only for SP548E 2". With a star one is offered again
silent   a profile that follows sound, 5 s without sound: the card and the bar say so. Two texts: nothing is heard, or sound can't be read. With sound the words go at once. A profile
         with an effect that moves by itself below it never says so
studio   an effect that reaches every device which shows the profile, while one is on its own, says "On all 2 that use this profile"; without any effect it says where to pick one.
         "rain" in the search finds effects of several groups, each with rain in its name, its words or its group; "qqq" says that there is none; Escape brings all back
desk     three strips that nobody has placed lie in paths of their own: 4 cm from one to the next, and the panel says so: one around the desk, the others 4 and 8 cm outside. One that is
         moved by hand lies free. 999999 cm for a place ends at a wall, and a message says where
room     a second monitor: nothing of it is where the first is. Width 0 gives 6.1 cm and 999999 gives 400 cm, the walls' length (a monitor is 61 cm wide: a tenth, and ten times are
         610), each with a message that says these two numbers
walls    999999 and -999999 typed as each of the three numbers for the place of that monitor, 61 cm wide, in a room 4 m wide and 3.5 m deep: it stays in the room, and each time a message says
         from where to where it can be: 200 less half of 61, so 169.5 cm to the right. The field shows one of the two ends then. A number inside changes the place without a word
amps     what is wrong with the amperes is said, and goes away once they are right
wonders  each of the nine wonders, put on: the right column says in words what it waits for ("music" for the two that need it, "typing" for the small being, "until you begin"),
         whole inside the window at 1440 x 900 and at 820 x 520 without scrolling. An ordinary profile says nothing of the kind. Every card on this shelf has its sentence
begin    The Color Nobody Sent has "Begin the minute" there, and nothing else has it. A click opens its dark page, and closing that leaves the profile as it is
days     The Desk Dreams has the switch "Remember my days" there, off at first and off after the profile was chosen. One click turns the one setting on, so that the switch on the page Settings is on too; undo turns both off.
         The words at the switch say what is kept: colors, keys, music, 14 days, only on this computer
tab      the buttons over the Gear page get the focus in the order in which they are read, from left to right. Every "With the others again" has the name of its device
"""
import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"first-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QT_QPA_PLATFORM="offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

from dataclasses import asdict, replace  # noqa: E402

from v4.core import ipc, looks, scene, secrets  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

from PySide6 import QtCore, QtGui, QtTest  # noqa: E402

from v4.devices import catalog, detect  # noqa: E402
from v4.devices.network import discovery, light, manage, store  # noqa: E402
from v4.devices.network.__main__ import answer as helper  # noqa: E402
from v4.window import app, bridge as module, lamps  # noqa: E402

assert Path(secrets.folder()).is_relative_to(TMP), secrets.folder()
IDS = [f"banlanx:{n:012x}" for n in (15, 9, 12, 3, 7, 2, 11)]  # not in the order in which they are added
KEYBOARD, TWIN = scene.BLACKWIDOW_V4, replace(scene.BLACKWIDOW_V4, id=scene.BLACKWIDOW_V4.id + "#2")
catalog.connected = catalog.places = detect.search = lambda: []  # never what hangs on this computer
bad, problems = [], []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


def talk(self, question, told):
    """The helper process, in this one. Adding a light would call it over Bluetooth: here it is written down as it would be after that."""
    if question["do"] == "add":
        store.put({"id": question["address"], "family": "banlanx", "name": "SP548E", "count": 1, "length": 5000, "zone": 100, "pieces": True, "port": 0,
                   "address": f"AA:BB:CC:00:00:{int(question['address'][-2:], 16):02X}"})
        told.update(helper(json.dumps({"do": "lights"})), added=question["address"])
    else:
        told.update(helper(json.dumps(question)))


lamps.Lamps._talk = talk
QtCore.qInstallMessageHandler(lambda kind, where, text: problems.append(text) if "rror" in text else None)
QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
live, rooms = ipc.Live(), ipc.Live("scene")
there, states, more = [], {}, {}  # the devices of the made-up service, {id: state} of those that are not Lit, and what else is in its frame
K, A, R, S, P = (view.rootContext().contextProperty(letter) for letter in "KARSP")
data = lambda: bridge.store.data  # noqa: E731


def strip(id):
    return light.place({"id": id, "family": "banlanx", "name": "SP548E", "count": 1, "zone": 100, "length": 5000, "pieces": True})


def spin(seconds=.3, until=None):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not (until and until()):
        lights = {d.id: {"name": d.name, "state": states.get(d.id, "Lit"), "kind": d.kind, "by": "network" if d.id.startswith("banlanx") else ""} for d in there}
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                      "devices": {}, "lights": lights, "colors": {}, **more})
        rooms.publish({"devices": [asdict(d) for d in there or (scene.BLACKWIDOW_V4, scene.GOLIATHUS)]})  # as the service does while nothing is connected
        bridge.tick()
        qt.processEvents()
        time.sleep(.01)
    return bool(until and until())


def controls():
    """[(name, rectangle, interface)] of what is visible, as a screen reader gets it."""
    found, corner, waiting = [], view.mapToGlobal(QtCore.QPoint(0, 0)), [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                found.append((child.text(QtGui.QAccessible.Name), child.rect().translated(-corner), child))
                waiting.append(child)
    return found


def names():
    return [name for name, _, _ in controls()]


def click(name):
    at = next(rect.center() for text, rect, _ in controls() if text == name)
    QtTest.QTest.mouseMove(view, at)
    spin(.05)
    QtTest.QTest.mouseClick(view, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, at)
    spin(.4)


def write(name, text):
    click(name)
    QtTest.QTest.keyClick(view, QtCore.Qt.Key_A, QtCore.Qt.ControlModifier)
    for letter in text:
        QtTest.QTest.keyClick(view, letter)
    spin(.4)


def go(place):
    view.rootObject().setProperty("place", place)
    bridge.open("")
    spin(.4)


def shot(name):
    if os.environ.get("V4_SHOTS"):
        spin(.6)
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/first-{name}.png")


def size(wide, high):
    view.resize(wide, high)
    spin(.5)


def add(id, lit=True):
    """Its button is pressed on the Add page, and the service lights it afterwards. What the window says then."""
    A.fill("banlanx", id, 0)
    A.add(id, {})
    spin(3, lambda: not A.net["busy"])
    said = bridge.message
    if lit:
        there.append(strip(id))
    spin(.3)
    return said


def settle():
    """Until the window has taken over which devices there are. It waits 10 s for one that is missing, in case it is only starting again."""
    away, module.AWAY = module.AWAY, .2
    spin(5, lambda: {d.id for d in bridge.there} == {d.id for d in there})
    module.AWAY = away
    spin(.5)


def clear(*devices):
    """A new user: no light added, nothing said about any, and these devices plugged in."""
    for one in store.lights():
        helper(json.dumps({"do": "remove", "id": one["id"]}))
    with bridge.store.edit("Start") as fresh:
        fresh["devices"].clear()
        fresh["looks"][:] = [look for look in fresh["looks"] if "(" not in look["name"]]
        fresh["showing"]["look"] = "Ice Blue"
    there[:] = devices
    states.clear()
    more.clear()
    bridge.lamps.ask(do="lights")
    spin(5, lambda: not (bridge.lamps.known or bridge.lamps.questions or bridge.lamps.asking))
    settle()
    bridge.lights.clear()  # those that were there before were not pulled
    bridge.gone.clear()
    bridge.say("")


def mode(id):
    return data()["devices"].get(id, {}).get("mode", "flow")


def first():
    clear(KEYBOARD)
    said = [add(IDS[0], lit=False)]
    one = dict(data()["devices"])
    there.append(strip(IDS[0]))
    spin()
    bridge.rename(IDS[0], "Shelf")
    said += [add(id) for id in IDS[1:3]]
    modes = [mode(id) for id in IDS[:3]]
    bridge.setMode(IDS[0], "own")
    said.append(add(IDS[3]))
    check("first", not one and "called SP548E and shows the profile of the desk" in said[0] and "banlanx" not in " ".join(said) and modes == ["flow", "own", "own"]
          and "called SP548E 2 and has a profile of its own" in said[1] and "called SP548E 3 and has" in said[2] and mode(IDS[3]) == "flow" and "shows the profile of the desk" in said[3], f"{one}, {modes}, {mode(IDS[3])}; {said}")


def late():
    clear(KEYBOARD)
    add(IDS[0])
    known = bridge.lamps.known
    old = known[IDS[0]]
    known[IDS[0]] = {**old, "length": 1234}  # what the user has just typed, on its way to the helper
    done = []
    bridge.lamps.answered.connect(lambda question, told: done.append((IDS[1] in bridge.lamps.known, (bridge.lamps.known.get(IDS[0]) or {}).get("length"))) if question["do"] == "add" else None)
    A.fill("banlanx", IDS[1], 0)
    A.add(IDS[1], {})
    spin(.1, lambda: bridge.lamps.asking)
    bridge.lamps.ask(do="lights")
    spin(3, lambda: done)
    check("late", done == [(True, 1234)], f"(known, length typed) when the answer came: {done}")


def only():
    clear()
    spin(1)
    began = time.monotonic()
    add(IDS[0])
    came = spin(1, lambda: [d["id"] for d in bridge.devicesFound] == [IDS[0]])
    go("gear")
    shot("only")
    check("only", came and "Open SP548E" in " ".join(names()), f"{[d['name'] for d in bridge.devicesFound]} after {time.monotonic() - began:.1f} s")


def back():
    clear(KEYBOARD)
    for id in IDS[:3]:
        add(id)
    bridge.rename(IDS[1], "Shelf")
    bridge.lamps.feed(IDS[1], {"volts": 12.0, "amps": 5.0})
    spin(.5)
    before = store.lights()
    A.enter()
    go("adding")
    listed = [one["name"] for one in A.net["added"]]
    A.remove(IDS[1])
    spin(3, lambda: not A.net["busy"])
    spin(.3)
    gone = [one["name"] for one in A.net["added"]]
    shot("removed")
    offered = "Put it back" in names()
    if offered:
        click("Put it back")
        spin(3, lambda: not A.net["busy"])
    after = store.lights()
    check("back", listed == ["SP548E", "Shelf", "SP548E 3"] and "Shelf" not in gone and len(gone) == 2 and offered and after == before and [one["name"] for one in A.net["added"]] == listed,
          f"{listed}, without {gone}, then {[one['name'] for one in A.net['added']]}; {[(one['id'][-2:], one.get('length'), one.get('amps')) for one in after]}")


def again():
    clear(KEYBOARD)
    add(IDS[0])
    A.enter()
    go("adding")
    near = [(module, module.nearby) for module in manage.FAMILIES.values() if hasattr(module, "nearby")]
    before, said = (discovery.search, store.ident), []

    def look(do, id):
        do()
        spin(5, lambda: not A.net["busy"])
        spin(.3)
        said.append(([one["added"] for one in A.net["found"]], sum(name == "Add SP548E" for name in names()), id in bridge.lamps.known))

    def fresh():
        A.fill("banlanx", IDS[1], 0)
        A.add(IDS[1], {})
    try:
        for module, _ in near:
            module.nearby = lambda seconds, own=module is manage.FAMILIES["banlanx"]: [{"serial": id, "address": id, "name": "SP548E"} for id in IDS[:2]] if own else []
        discovery.search, store.ident = lambda families: [], lambda family, serial: serial
        look(A.search, IDS[0])
        shot("found")
        look(lambda: A.remove(IDS[0]), IDS[0])
        shot("found-removed")
        look(A.putBack, IDS[0])
        look(fresh, IDS[1])
        look(lambda: A.remove(IDS[1]), IDS[1])
        look(fresh, IDS[1])
    finally:
        for module, nearby in near:
            module.nearby = nearby
        discovery.search, store.ident = before
    said = [(sorted(added), buttons, known) for added, buttons, known in said]
    check("again", said == [([False, True], 1, True), ([False, False], 2, False), ([False, True], 1, True), ([True, True], 0, True), ([False, True], 1, False), ([True, True], 0, True)],
          f"(added, buttons to add, known) after search, remove, put back, add, remove, add: {said}")


def popup():
    clear(KEYBOARD)
    for id in IDS:
        add(id)
    with bridge.store.edit("With the desk") as fresh:
        fresh["devices"].clear()
    told = {"power": "Dimmed: tell which power supply it has"}
    more["lights"] = {d.id: {"name": d.name, "state": "Lit", "kind": d.kind, **(told if d.kind == "strip" else {})} for d in there}
    result = []
    for wide, high in ((1440, 900), (820, 520)):
        size(wide, high)
        go("gear")
        click("Profile Ice Blue")
        shot(f"popup-{wide}")
        rows = [r for name, r, _ in controls() if "Tell it" == name or name.startswith("Tell what feeds")]
        for _ in range(20):  # the wheel does the same, but this platform of Qt has none
            QtTest.QTest.keyClick(view, QtCore.Qt.Key_Tab)
            spin(.05)
            if any(face.state().focused and "SP548E 7" in name for name, _, face in controls()):
                break
        spin(.3)
        last = [(name, r) for name, r, _ in controls() if name.startswith("Tell ")]
        shot(f"popup-{wide}-end")
        result.append((len(rows), last[-1][1].bottom() if last else None, high, "SP548E 7" in last[-1][0] if last else False))
        QtTest.QTest.keyClick(view, QtCore.Qt.Key_Escape)
        spin(.3)
    size(1440, 900)
    check("popup", all(rows and end and end < high and whose for rows, end, high, whose in result), f"(rows, end of the last one, height of the window, it is of the last strip): {result}")


def named():
    clear(KEYBOARD, TWIN)
    both = bridge.name(KEYBOARD.id), bridge.name(TWIN.id)
    bridge.open(TWIN.id)
    spin()
    page = bridge.page["sharing"]
    add(IDS[0])
    bridge.rename(IDS[0], "BlackWidow V4")
    said = bridge.message
    taken = bridge.name(IDS[0])
    bridge.rename(IDS[0], "Shelf")
    free = bridge.name(IDS[0])
    check("names", both == ("BlackWidow V4", "BlackWidow V4 2") and page == ["BlackWidow V4"] and taken == "BlackWidow V4 3" and taken in said and free == "Shelf",
          f"{both}, {page!r}; {taken!r}: {said!r}; {free!r}")


def gone():
    pad, away, wrong = scene.GOLIATHUS, " is not connected any more", []

    def pull(*devices, page="", seconds=4.):
        """What the window says once these are gone, and on which page it is then."""
        go("gear")
        bridge.open(page)
        spin(.5)
        for device in devices:
            there.remove(device)
        spin(seconds, lambda: bridge.message)
        spin(.3)
        return bridge.message, bridge.device

    def expect(what, came, wanted):
        wrong.extend([] if came == wanted else [f"{what}: {came}"])
    clear(KEYBOARD, TWIN, pad)
    problems[:] = []
    for device, name in ((TWIN, "BlackWidow V4 2"), (pad, "Goliathus Extended Chroma"), (KEYBOARD, "BlackWidow V4")):
        expect(f"page of {name}", pull(device, page=device.id), (name + away, ""))
        shot("gone-" + name[-1])
        there.append(device)
        spin()
        expect(f"{name} is back", bridge.message, "")
    expect("two on Gear", pull(TWIN, pad), ("BlackWidow V4 2 and Goliathus Extended Chroma are not connected any more", ""))
    there.append(pad)
    spin()
    expect("one is back", bridge.message, "BlackWidow V4 2" + away)
    there.remove(pad)
    clear(KEYBOARD)
    expect("the only one", pull(KEYBOARD, page=KEYBOARD.id), ("BlackWidow V4" + away, ""))
    clear(KEYBOARD, pad)
    known, bridge.known = bridge.known, [catalog.describe(KEYBOARD.id, "1-1", "BlackWidow V4", kind="keyboard")]
    expect("still listed", pull(KEYBOARD, page=KEYBOARD.id), ("", KEYBOARD.id))
    bridge.known = known
    clear(KEYBOARD, pad)
    bridge.togglePower()
    expect("all switched off", pull(KEYBOARD, pad, page=KEYBOARD.id), ("", KEYBOARD.id))
    bridge.togglePower()
    clear(KEYBOARD)
    add(IDS[0])
    A.remove(IDS[0])
    spin(3, lambda: not A.net["busy"])
    del there[1:]
    module.AWAY = .2
    spin(3)
    module.AWAY = 10
    wrong += [f"removed strip: {bridge.message}"] * ("connected" in bridge.message)
    check("gone", not wrong and not problems, f"{wrong}, {problems[:2]}")


def dark():
    clear(KEYBOARD)
    for id in IDS[:2]:
        add(id)
    bridge.rename(IDS[0], "Shelf")
    states.update(dict.fromkeys(IDS[:2], "Bluetooth is off on this computer"))
    go("gear")
    spin(.5)
    text, seen = bridge.status["text"], [item.property("text") for item in items(view.contentItem()) if item.isVisible() and item.property("text") and item.width() > 60]
    shot("bluetooth")
    check("dark", "Bluetooth is off" in seen or text in seen, f"{[t for t in seen if 'luetooth' in t][:3]}")
    check("dark", text.endswith("to light Shelf, SP548E 2"), text)


def items(item):
    for child in item.childItems():
        yield child
        yield from items(child)


def single():
    from v4.service import tray
    clear(KEYBOARD)
    for id in IDS[:3]:
        add(id)
    copies = [data()["devices"][id]["look"] for id in IDS[1:3]]
    every = [look["name"] for look in data()["looks"]]
    offered = [p["name"] for p in bridge.profiles if not p.get("single")]
    seen = []
    for _ in range(len(every) - 2):
        bridge.step(1)
        spin(.05)
        seen.append(bridge.current)
    menu = [name for name, _ in tray.state(data()).looks]
    mine = P.mine
    last = [(one["name"], one["note"]) for one in mine[-2:]]
    with bridge.store.edit("A star") as fresh:
        looks.find(fresh, copies[0])["favorite"] = True
    spin()
    star = copies[0] in [p["name"] for p in bridge.profiles if not p.get("single")]
    check("single", not {*copies} & {*offered, *seen, *menu} and len(offered) == len(every) - 2 and seen[-1] == "Ice Blue" and len({*seen}) == len(every) - 2 and star
          and {one[0] for one in last} == {*copies} and "Only for SP548E 2" in [one[1] for one in last], f"{copies} not in {len(offered)} offered, {len({*seen})} steps, {len(menu)} in the menu; last {last}; with a star {star}")


def silent():
    module.SILENT = 1  # else 5 s, five times
    clear(KEYBOARD)
    P.take("Bass Pulse")
    none = {"bands": [0.] * 110, "peak": None}
    waits = lambda: next(d.get("waits", "") for d in bridge.devicesFound)  # noqa: E731
    more.update(none, hears=True)
    spin(.5)
    early = waits()
    spin(1.2)
    heard, bar = waits(), bridge.status["text"]
    go("gear")
    shot("silent")
    shown = heard and heard in names()
    more.update(hears=False)
    spin(.2)
    broken = waits()
    more.update(peak=.5, hears=True)
    spin(.2)
    loud = waits()
    more.update(none)
    bridge.show("Ice Blue")
    spin(1.5)
    other = waits()
    check("silent", early == loud == other == "" and heard == "It follows sound, and none is heard now" and shown and "none is heard now" in bar and "can't be read" in broken,
          f"{early!r}, {heard!r}, {broken!r}, {loud!r}, {other!r}; {bar!r}")


def studio():
    clear(KEYBOARD, scene.GOLIATHUS)
    add(IDS[0])
    bridge.setMode(IDS[0], "own")
    spin()
    where = [one["where"] for one in S.layers]
    size(1440, 900)
    go("studio")
    found, none = [], False
    if "Search for an effect" in names():
        write("Search for an effect", "rain")
        shot("effects")
        known = {e["label"]: e for e in bridge.effects}
        found = [known[name] for name in names() if name in known]
        write("Search for an effect", "qqq")
        none = "No effect has these words" in names()
        QtTest.QTest.keyClick(view, QtCore.Qt.Key_Escape)
        spin(.3)
        none = none and "Fire" in names()
    bridge._edit("Empty", lambda fresh: looks.find(fresh, "Ice Blue")["layers"].clear())
    spin()
    seen = [item.property("text") for item in items(view.contentItem()) if item.isVisible() and str(item.property("text")).startswith("This profile has no effects")]
    check("studio", where == ["On all 2 that use this profile"] and len({e["group"] for e in found}) > 1 and all("rain" in (e["label"] + e["about"] + e["group"]).lower() for e in found) and none and "below your devices" in "".join(seen),
          f"{where}, {[e['label'] for e in found]}, nothing found: {none}; {seen}")


def on_desk():
    clear(KEYBOARD)
    for id in IDS[:3]:
        add(id)
    go("desk")
    shot("desk")
    wide = sorted(next(t["width"] for t in K.things if t["id"] == id) for id in IDS[:3])
    ways = []

    def runs():
        spin(.3)
        ways.extend(name[9:] for name in names() if name.startswith("It runs: "))
    for id in IDS[:3]:
        K.select([id], "only")
        runs()
        shot(f"desk-{id[-2:]}")
    K.nudge(30, 0)
    runs()
    K.select([KEYBOARD.id], "only")
    bridge.say("")
    K.setNumber("x", "999999")
    said, x = bridge.message, K.one["texts"]["x"]
    check("desk", sorted(ways[:3]) + ways[3:] == ["Around the desk", "Around the desk, 4 cm outside", "Around the desk, 8 cm outside", "Lies free"] and [round(b - a) for a, b in zip(wide, wide[1:])] == [80, 80] and f"no further than {x} cm" in said, f"widths {wide} mm; {said!r}, x {x}; {ways}")


def in_room():
    clear(KEYBOARD)
    go("room")
    R.add("monitor")
    R.add("monitor")
    spin(.5)
    one, two = (thing for thing in data()["rooms"]["rooms"][data()["rooms"]["current"]]["things"] if thing["kind"] == "monitor")
    apart = abs(one["x"] - two["x"]) >= (one["size"][0] + two["size"][0]) / 2
    shot("monitors")
    said = []
    for value in ("0", "999999"):
        bridge.say("")
        R.setNumber("wide", value)
        said.append((bridge.message, next(thing["size"][0] for thing in data()["rooms"]["rooms"][data()["rooms"]["current"]]["things"] if thing["id"] == two["id"])))
    check("room", apart and [round(wide, 1) for _, wide in said] == [61, 4000] and all("6.1 to 400 cm" in text for text, _ in said), f"at {one['x']:.0f} and {two['x']:.0f} mm, {one['size'][0]} wide; {said}")


def walls():
    clear(KEYBOARD)
    go("room")
    R.add("monitor")
    spin(.5)
    now = data()["rooms"]["rooms"][data()["rooms"]["current"]]
    said, right = [], (now["width"], now["depth"]) == (4000, 3500)
    for key in "xyz":
        for value in ("-999999", "999999"):
            bridge.say("")
            R.setNumber(key, value)
            spin(.2)
            said.append((bridge.message, R.one["texts"][key]))
        shot(f"walls-{key}")
        low, high = (text for _, text in said[-2:])
        right = right and low != high and all(f"can be {low} to {high} cm " in text for text, _ in said[-2:])
    bridge.say("")
    R.setNumber("x", "12")
    check("walls", right and [text for _, text in said[:2]] == ["-169.5", "169.5"] and (bridge.message, R.one["texts"]["x"]) == ("", "12"), f"{said}; {bridge.message!r} {R.one['texts']['x']}")


def amps():
    clear(KEYBOARD)
    add(IDS[0])
    bridge.setFeed(IDS[0], "amps", "none")
    wrong = bridge.message
    bridge.setFeed(IDS[0], "amps", "5")
    spin(.5)
    check("amps", wrong and not bridge.message, f"{wrong!r}, then {bridge.message!r}")


WAITED = {"Sea on the Wall": "keys", "Sea by Moonlight": "keys", "Drums in the Wall": "music", "The Color Nobody Sent": "until you begin", "What the Music Leaves": "song", "Somewhere Else": "until you type",
          "The Sealed Letter": "Type or move", "Someone Small": "Stop typing", "The Desk Dreams": "in the evening"}


def shelf(name="Wonders"):
    go("profiles")
    page = next(item for item in items(view.contentItem()) if item.metaObject().className().startswith("ProfilesPage"))
    page.setProperty("shelf", name)
    spin(1)
    return page


def beside(words):
    """The texts of the right column with these words that lie whole inside the window, as a screen reader gets them."""
    edge = view.width() * .6  # of the window: at 820 x 520 the page is drawn smaller
    return [text for text, rect, _ in controls() if words in text and rect.x() > edge and rect.y() > 60 and rect.bottom() < view.height()]


def wonders():
    clear(KEYBOARD)
    page, wrong, wordless = shelf(), [], []
    for one in (sample for sample in P.ready if sample["category"] == "Wonders"):
        card = next((item for item in items(page) if item.property("name") == one["name"] and item.property("says") is not None), None)
        if not card or card.property("says") != one["about"] or not one["about"]:
            wordless.append(one["name"])
        P.take(one["name"])
        for wide, high in ((1440, 900), (820, 520)):
            size(wide, high)
            if len(said := [text for text in beside(WAITED[one["name"]]) if text != one["about"] and len(text) < 120]) != 1:
                wrong.append((one["name"], wide, said))
        shot("wonder-" + one["name"].split()[-1])
        size(1440, 900)
    bridge.show("Ice Blue")
    spin()
    plain = [text for words in WAITED.values() for text in beside(words)] + beside("Begin the minute") + beside("Remember my days")
    check("wonders", len(WAITED) == 9 and not wrong and not wordless and not plain, f"not said: {wrong}; cards without a sentence: {wordless}; at Ice Blue: {plain}")


def begin():
    clear(KEYBOARD)
    shelf()
    have = []
    for name in WAITED:
        P.take(name)
        spin()
        have += [name] * len(beside("Begin the minute"))
    P.take("The Color Nobody Sent")
    size(820, 520)
    dark = lambda: [window for window in qt.topLevelWindows() if window.title() == "The Color Nobody Sent" and window.isVisible()]  # noqa: E731
    before = dark()
    layers = json.dumps(looks.find(data(), bridge.current)["layers"])
    if have:
        click("Begin the minute")
    opened = dark()
    for window in opened:
        QtTest.QTest.keyClick(window, QtCore.Qt.Key_Escape)
    spin()
    check("begin", have == ["The Color Nobody Sent"] and not before and len(opened) == 1 and not dark() and json.dumps(looks.find(data(), bridge.current)["layers"]) == layers,
          f"the button is at {have}; pages open: {len(before)}, {len(opened)}, {len(dark())}")


def days():
    clear(KEYBOARD)
    shelf()
    kept = lambda: data()["app"].get("remember") is True  # noqa: E731
    switch = lambda: next((face.state().checked for text, _, face in controls() if text == "Remember my days"), None)  # noqa: E731
    P.take("The Desk Dreams")
    size(820, 520)
    seen = [(kept(), switch())]
    words = " ".join(beside("14 days"))
    if switch() is not None:
        click("Remember my days")
    seen.append((kept(), switch()))
    size(1440, 900)
    go("settings")
    other = [item.property("checked") for item in items(view.contentItem()) if item.property("say") == "Let the lights remember your days"]
    go("profiles")
    bridge.undo()
    spin()
    seen.append((kept(), switch()))
    check("days", seen == [(False, False), (True, True), (False, False)] and other == [True] and all(word in words for word in ("colors", "keys", "music", "only on this computer")), f"{seen}; in Settings {other}; {words!r}")


def tab():
    clear(KEYBOARD)
    for id in IDS[:3]:
        add(id)
    size(1440, 900)
    go("gear")
    order = []
    for _ in range(40):
        QtTest.QTest.keyClick(view, QtCore.Qt.Key_Tab)
        spin(.03)
        order += [name for name, _, face in controls() if face.state().focused]
    order = [name for name in dict.fromkeys(order) if name in ("Cooling", "Calibration", "Add lights", "Search again")]
    places = {name: (rect.y(), rect.x()) for name, rect, _ in controls()}
    others = [name for name in names() if "ith the others again" in name]
    check("tab", "Add lights" in order and order == sorted(order, key=places.get) and others == ["SP548E 2, with the others again", "SP548E 3, with the others again"], f"{order}; {others}")


PARTS = {"first": first, "late": late, "only": only, "back": back, "again": again, "popup": popup, "names": named, "gone": gone, "dark": dark, "single": single, "silent": silent, "studio": studio,
         "desk": on_desk, "room": in_room, "walls": walls, "amps": amps, "wonders": wonders, "begin": begin, "days": days, "tab": tab}
try:
    view.show()
    view.requestActivate()
    size(1440, 900)
    for name in sys.argv[1:] or PARTS:
        try:
            PARTS[name]()
        except Exception as error:  # the others can still say what they find
            traceback.print_exc()
            check(name, False, f"{type(error).__name__}: {error}")
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("First use check:", f"FAIL ({', '.join(dict.fromkeys(bad))})" if bad else "PASS", flush=True)
os._exit(bool(bad))
