#!/usr/bin/env python3
"""Two strips with the same controller, each lit on its own: the real window off screen, and the real driver with two simulated SP548E.
No service is started and no device is touched. About 15 seconds.

    python3 tests/twins_check.py          V4_SHOTS=/some/folder also saves screenshots

Pass criteria, written before the first run:
  names   both controllers call themselves SP548E. The one that was added first is "SP548E" and the other "SP548E 2" on the cards, on the Desk page, on the
          page of each and in what Undo says, whichever connects first. A name that the user gave stays as it is
  tell    the page of a device says at its top whom a change there also changes, by name, and has a button that makes this device blink: only its id is asked for
  own     the second on its own: an effect put on it changes its layers and not one of the first, and the other way round. Before that it shows what it showed
  whom    (written before the switch was there) on the page of the first strip, which goes with the desk beside the keyboard and the second, there is a switch between "Only this device"
          and "All 3 devices" above the effects, and each effect says to a screen reader which of the two it will do. At first a click on Moving Line, which is made for strips, changes
          only this strip: it is on its own with that effect, and no layer of the other two is another one. One Undo takes all of it back, all that is saved but the time since when the profile shows. The same click while the part "When idle" is open
          adds it there and leaves the base of this strip alone. Cycle changes all three, as
          before. Once "Only this device" is chosen Cycle does so only here, also after the page was left and opened again, and with "All 3 devices" Moving Line changes all three.
          On its own there is no switch, as there is nothing to choose, and on the page of the keyboard it stands on all
  shared  the profile "... (strip)" of the first, given to the second as well, is a copy: a change of one leaves the other
  joined  a profile given to both at once is one for both, as before
  whole   with the second on its own, a ready-made profile that is made for all lights ("Beyond the Screen") shows on both and on the keyboard, and the panel beside the
          profiles says "Uses all your lights". The next other profile gives the second its own back, layer for layer, and one Undo after the first takes everything
          back to what it was. The same with one that was taken before profiles could say that. A copy of it does the same, a light that is set on its own while it
          shows leaves it, and stays out of a copy. An ordinary ready-made profile leaves the second alone
  added   a strip that is added beside one of the same name starts on its own, with the layers that show at that moment, and one Undo puts it with the desk. The
          first of its name does not, nor one that the user had set up before, nor a lamp
  wire    (red 255, 0, 0 for the first and blue 0, 0, 255 for the second, then the other way round, in pieces) each controller gets only its own color. The dark piece at the end of a table, see banlanx.runs(), counts for nothing
"""
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"twins-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), LOCALAPPDATA=str(TMP / "local"), XDG_CONFIG_HOME=str(TMP / "config"), QT_QPA_PLATFORM="offscreen")
if sys.platform == "win32":
    os.environ.setdefault("QT_QUICK_BACKEND", "software")
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"))

from dataclasses import asdict  # noqa: E402

from v4.core import ipc, looks, scene  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

from PySide6 import QtCore, QtGui  # noqa: E402

from v4.devices import catalog, power  # noqa: E402
from v4.devices.network import banlanx, bluetooth, light, store  # noqa: E402
from v4.window import app, lamps  # noqa: E402

FIRST, SECOND, LAMP = "banlanx:ffff00000001", "banlanx:000000000002", "wled:000000000003"  # the second comes first in any order of ids
catalog.connected = lambda: []
bad = []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


def entry(id, name="SP548E", kind="strip"):
    return {"id": id, "family": id.partition(":")[0], "name": name, "count": 1, "length": 5000, "address": "Bluetooth", "own": None, "kind": kind, "supply": None}


added = [entry(FIRST), entry(SECOND)]
answer = {"lights": added, "families": {family: {"name": family, "hint": "", "needs": [], "effects": []} for family in ("banlanx", "wled")}}
lamps.Lamps._talk = lambda self, question, told: told.update(answer, **({"added": question["address"]} if question["do"] == "add" else {}))
strip = [light.place({"id": id, "family": "banlanx", "name": "SP548E", "count": 1, "zone": 100, "length": 5000, "pieces": True}) for id in (SECOND, FIRST)]
shown = [scene.BLACKWIDOW_V4, *strip]

QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
live, rooms = ipc.Live(), ipc.Live("scene")
data = lambda: bridge.store.data  # noqa: E731


def spin(seconds=.4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                      "devices": {}, "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind} for d in shown}, "colors": {}})
        rooms.publish({"devices": [asdict(d) for d in shown]})
        bridge.tick()
        qt.processEvents()
        time.sleep(.02)


def texts():
    found, waiting = [], [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                found.append(child.text(QtGui.QAccessible.Name))
                waiting.append(child)
    return found


def shot(name):
    if os.environ.get("V4_SHOTS"):
        spin(.6)
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/twins-{name}.png")


def layers(id):
    return [layer["pattern"] for layer in bridge._shown()[id][0]["layers"]]


def window():
    view.show()
    view.resize(1440, 900)
    bridge.show("Ice Blue")
    end = time.monotonic() + 30  # on a busy computer the devices and the answer of the helper come later. The check is what they are called then
    while not (bridge.lamps.known and {FIRST, SECOND} <= {d["id"] for d in bridge.devicesFound}) and time.monotonic() < end:
        spin(.1)
    spin(.5)
    cards = {d["id"]: d["name"] for d in bridge.devicesFound}
    shot("gear")
    view.rootObject().setProperty("place", "desk")
    spin()
    desk = texts()
    view.rootObject().setProperty("place", "gear")
    bridge.open(SECOND)
    spin()
    page = texts()
    shot("page")
    bridge.setDeviceBrightness(SECOND, 90, "")
    undo = json.loads(bridge.store.history.read_text(encoding="utf-8"))["done"][-1]["text"]
    bridge.rename(FIRST, "Shelf")
    named = bridge.name(FIRST), bridge.name(SECOND)
    bridge.rename(FIRST, "")
    check("names", (cards[FIRST], cards[SECOND]) == ("SP548E", "SP548E 2") and any("SP548E 2" in t for t in desk) and "Rename SP548E 2" in page and named == ("Shelf", "SP548E 2") and undo == "Brightness of SP548E 2",
          f"cards {cards[FIRST]!r}, {cards[SECOND]!r}; one renamed: {named}; {undo!r}")

    whom = next((t for t in page if t.startswith("Changes here also show on ")), "")
    ipc.collect("identify")
    blink = next((t for t in page if t.startswith("Blink")), "")
    if blink:
        view.rootContext().contextProperty("K").identify(SECOND)
    check("tell", whom and "SP548E" in whom and "SP548E 2" not in whom and "BlackWidow" in whom and ipc.collect("identify") == SECOND, f"{whom!r}, {blink!r}")

    before = layers(FIRST), layers(SECOND)
    bridge.setMode(SECOND, "own")
    same = layers(SECOND) == before[1]
    bridge.open(SECOND)
    bridge.putEffect("fire")
    spin(.2)
    alone = layers(FIRST), layers(SECOND)
    says = [t for t in texts() if t.startswith("Changes here")]
    bridge.open(FIRST)
    bridge.putEffect("wave")
    other = layers(FIRST), layers(SECOND)
    check("own", same and alone[0] == before[0] and "fire" in alone[1] and "wave" in other[0] and other[1] == alone[1] and says == ["Changes here stay on this device"], f"{alone}, then {other}; {says}")

    whom_()

    bridge.setMode(FIRST, "own")
    copy = data()["devices"][FIRST]["look"]
    bridge.setProfileOf(SECOND, copy)
    bridge.open(SECOND)
    bridge.putEffect("plasma")
    spin(.2)
    check("shared", " (strip)" in copy and data()["devices"][SECOND]["look"] != copy and "plasma" in layers(SECOND) and "plasma" not in layers(FIRST), f"{layers(FIRST)} and {layers(SECOND)}")

    bridge.give_profile([FIRST, SECOND], "Ember")
    check("joined", data()["devices"][FIRST]["look"] == data()["devices"][SECOND]["look"] != "Ember")

    whole(view.rootContext().contextProperty("P"))

    adding = view.rootContext().contextProperty("A")

    def add(id, name="SP548E", kind="strip"):
        """Its button is pressed on the Add page: what looks.json says of it then."""
        added[:] = [one for one in added if one["id"] != id] + [entry(id, name, kind)]
        spin(.2)
        adding.fill(id.partition(":")[0], id, 0)
        adding.add(id, {})
        end = time.monotonic() + 30  # on a busy computer the answer comes later. The check is what follows from it
        while adding.net["busy"] and time.monotonic() < end:
            spin(.05)
        spin(.2)
        return dict(data()["devices"].get(id, {}))
    with bridge.store.edit("Start") as fresh:
        fresh["devices"].clear()
    now = [layer["pattern"] for layer in looks.find(data(), "Ice Blue")["layers"]]
    added[:] = []
    spin(.2)
    first, second = add(FIRST), add(SECOND)
    copied = [layer["pattern"] for layer in (looks.find(data(), second.get("look", "")) or {"layers": []})["layers"]]
    bridge.undo()
    undone = data()["devices"].get(SECOND, {}).get("mode", "flow")
    bridge.setDeviceBrightness(SECOND, 50, "")
    again = add(SECOND)
    lamp = add(LAMP, "Lamp", "other"), add(LAMP[:-1] + "4", "Lamp", "other")
    check("added", first.get("mode", "flow") == "flow" and second.get("mode") == "own" and copied == now and undone == "flow" and again == {"mode": "flow", "look": "", "brightness": 50} and lamp == ({}, {}),
          f"first {first}, second {second} {copied}, undone {undone}, set up before {again}, lamps {lamp}")
    view.setSource(QtCore.QUrl())


def pressed(name):
    """As a screen reader presses it. Returns what it says of it."""
    waiting = [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        if face.text(QtGui.QAccessible.Name) == name and face.actionInterface() and "Press" in face.actionInterface().actionNames():
            said = face.text(QtGui.QAccessible.Description)
            face.actionInterface().doAction("Press")
            spin(.3)
            return said
        waiting += [c for c in map(face.child, range(face.childCount())) if c and c.isValid() and not c.state().invisible]
    raise LookupError(name)


def stands():
    """Which of the two the switch is on, None without a switch."""
    waiting = [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        if face.text(QtGui.QAccessible.Name).startswith("Effects ") and face.state().checked:
            return face.text(QtGui.QAccessible.Name)
        waiting += [c for c in map(face.child, range(face.childCount())) if c and c.isValid() and not c.state().invisible]


def whom_():
    ids, kept = (scene.BLACKWIDOW_V4.id, FIRST, SECOND), [bridge.store.data["devices"].get(id, {}).get("mode", "flow") for id in (FIRST, SECOND)]
    bridge.setMode(FIRST, "flow"), bridge.setMode(SECOND, "flow")
    now, all_ = lambda: [layers(id) for id in ids], lambda: [data()["looks"], {**data()["showing"], "at": 0}, data()["devices"]]  # noqa: E731
    only, every, wrong = "Effects only for this device", "Effects for all 3 devices", []

    def expect(what, good, got=""):
        wrong.extend([] if good else [f"{what}: {got}"])
    bridge.open(FIRST)
    spin()
    before, saved = now(), json.dumps(all_(), sort_keys=True)
    expect("at first", stands() == only, stands())
    said = pressed("Moving Line")
    after = now()
    expect("a line only here", "Only for this device" in said and after[0] == before[0] and after[2] == before[2] and "line" in after[1] and data()["devices"][FIRST]["mode"] == "own", (said, after))
    expect("no switch on its own", stands() is None, stands())
    shot("whom")
    bridge.undo()
    spin()
    expect("one Undo", json.dumps(all_(), sort_keys=True) == saved, now())
    bridge.chooseRole("idle")
    spin()
    pressed("Moving Line")
    idle = [layer["pattern"] for layer in looks.find(data(), data()["devices"][FIRST]["look"])["layers"] if layer.get("when") == "idle"]
    expect("a line for when nobody is there", idle == ["line"] and layers(FIRST)[0] == before[1][0] and now()[0] == before[0], (idle, now()))
    bridge.undo()
    bridge.chooseRole("base")
    spin()
    said = pressed("Cycle")
    expect("a cycle on all", "For all 3 devices" in said and all("cycle" in one for one in now()) and data()["devices"][FIRST]["mode"] == "flow", (said, now()))
    bridge.undo()
    pressed(only)
    bridge.open("")
    spin(.2)
    bridge.open(FIRST)
    spin()
    expect("remembered", stands() == only, stands())
    said, was = pressed("Cycle"), now()
    expect("a cycle only here", "Only for this device" in said and "cycle" in was[1] and was[0] == before[0] and was[2] == before[2], (said, was))
    bridge.undo()
    spin()
    pressed(every)
    said = pressed("Moving Line")
    expect("a line on all", "For all 3 devices" in said and all("line" in one for one in now()), (said, now()))
    bridge.undo()
    bridge.open(scene.BLACKWIDOW_V4.id)
    spin()
    expect("the keyboard", stands() == every, stands())
    bridge.open("")
    check("whom", not wrong, wrong or f"{before[0]} on the others through all of it")
    bridge.setMode(FIRST, kept[0]), bridge.setMode(SECOND, kept[1])


def whole(P):
    bridge.show("Ice Blue")
    bridge.setMode(FIRST, "flow"), bridge.setMode(SECOND, "own")
    bridge.open(SECOND)
    bridge.putEffect("fire")
    spin(.2)
    everywhere = lambda: {bridge._shown()[id][0]["name"] for id in (scene.BLACKWIDOW_V4.id, FIRST, SECOND)}  # noqa: E731
    now = lambda: json.dumps([data()[key] for key in ("looks", "showing", "devices")], sort_keys=True)  # noqa: E731
    mine, before = bridge._shown()[SECOND][0]["name"], now()
    P.take("Beyond the Screen")
    spin(.2)
    taken, said = everywhere(), P.one["used"]
    bridge.show("Ice Blue")
    back = bridge._shown()[SECOND][0]["name"], layers(SECOND), bridge._shown()[FIRST][0]["name"]
    bridge.undo(), bridge.undo()
    undone = json.loads(now())
    undone[1]["at"] = json.loads(before)[1]["at"]  # when somebody last chose something by hand is no setting
    P.take("Beyond the Screen")
    P.copy()
    copied = everywhere()
    bridge.setMode(SECOND, "own")
    left = everywhere()
    P.copy()
    still = bridge._shown()[SECOND][0]["name"], P.one["used"][:20]
    bridge.show("Ice Blue")
    with bridge.store.edit("As version 0.1.0 has it") as old:
        looks.find(old, "Beyond the Screen").pop("whole_desk")
    P.take("Beyond the Screen")
    older = everywhere()
    P.take("Mint Gradient")
    plain = bridge._shown()[SECOND][0]["name"], P.one["used"]
    bridge.show("Ice Blue")
    check("whole", taken == {"Beyond the Screen"} and said.startswith("Uses all your lights.") and back == (mine, ["fire"], "Ice Blue") and undone == json.loads(before)
          and copied == {"Beyond the Screen 2"} and left == {"Beyond the Screen 2", mine} and still == (mine, "Uses all your lights") and older == {"Beyond the Screen"} and plain == (mine, ""),
          f"{taken}, back {back}, undone {undone == json.loads(before)}, a copy {copied}, one leaves {left}, copied again {still}, an older one {older}, an ordinary one {plain}")


class Strip:
    """A controller, answering as in tests/strip_same_check.py."""
    def __init__(self):
        self.got, self.end, self.connected = [], None, False

    def parts(self):
        now = bytes((1, 6, 0, 1, 0, 0, 7, 1, 1, 200, 255, 9, 8, 7, 0, 0, 10, 10, 1, 16, 0, 255, 0, 0, 0, 255, 0, 14, 150, 9, 8, 7)) + bytes(52)
        data = b"\1" + b"".join(bytes((kind, 0, len(chunk))) + chunk for kind, chunk in ((1, b"\0\x28V3.0.19 \6\3\3\0\1\0\1"), (3, now)))
        pieces = [data[i:i + 14] for i in range(0, len(data), 14)]
        return [bytes((0x53, 2, 0, len(pieces), i, len(piece))) + piece for i, piece in enumerate(pieces)]


def wire():
    """Both lit by the real driver at the same time, down to the calls to BlueZ."""
    power.STRIP, power.PLUG = 100, 10 ** 6
    address = {FIRST: "AA:BB:CC:00:00:01", SECOND: "AA:BB:CC:00:00:02"}
    there = {f"/org/bluez/hci0/dev_{id[-1]}": Strip() for id in address}

    def call(path, interface, method, values="()", timeout=5., want_fd=False):
        if method == "GetManagedObjects":
            objects = {"/org/bluez/hci0": {bluetooth.ADAPTER: {"Powered": True}}}
            for (id, where), (at, one) in zip(address.items(), there.items()):
                objects[at] = {bluetooth.DEVICE: {"Address": where, "Name": "SP548E", "RSSI": -50, "Connected": one.connected, "ServicesResolved": one.connected, "ManufacturerData": {20563: bytes((0x63, 0x10))}}}
                objects[at + "/char0001"] = {bluetooth.CHARACTERISTIC: {"UUID": bluetooth.UUID.format("ffe1"), "Flags": ["write", "notify"]}}
            return [objects]
        one = there.get(path.partition("/char")[0])
        if method in ("Connect", "Disconnect"):
            one.connected = method == "Connect"
        elif method == "AcquireNotify":
            one.end, ours = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            return [ours.detach(), 512]
        elif method == "WriteValue":
            sent = bytes(map(int, re.findall(r"byte (\d+)", values)))
            if sent[1] == 2:
                for part in one.parts():
                    one.end.send(part)
            elif sent[1] == 0x63:
                one.got.append(sent[7:])
        return []
    bluetooth._call = call
    lit = [banlanx.Light({"id": id, "family": "banlanx", "address": where, "port": 0, "name": "SP548E", "count": 1, "zone": 100, "pieces": True, "length": 5000, "volts": 12, "amps": 5, "watts": 1,
                          "plug": False, "gentle": True, "firmware": "V3.0.19", "facts": []}) for id, where in address.items()]
    told = []
    for colors in ((255, 0, 0), (0, 0, 255)), ((0, 0, 255), (255, 0, 0)):
        for one in there.values():
            one.got.clear()
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            for one, color in zip(lit, colors):
                one.look = {"pattern": "", "colors": (), "seconds": 6., "level": 1.}
                one.draw(bytes(color) * (one.device.rows * one.device.columns))
            time.sleep(.02)
        told.append([{tuple(v > 0 for v in table[i + 1:i + 4]) for table in one.got[1:] for i in range(0, len(table) - 3, 4) if table[i] and any(table[i + 1:i + 4])} for one in there.values()])
    for one in lit:
        one.release()
    red, blue = {(True, False, False)}, {(False, False, True)}
    check("wire", told == [[red, blue], [blue, red]], f"{told}, {[len(one.got) for one in there.values()]} messages")


try:
    window()
    if sys.platform != "win32":  # there is no Bluetooth light on Windows
        store.lights = lambda: []
        wire()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Twins check:", f"FAIL ({', '.join(bad)})" if bad else "PASS", flush=True)
os._exit(bool(bad))
