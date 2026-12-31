#!/usr/bin/env python3
"""A strip is set up before it is lit: the real window off screen, the real functions of the helper and the real driver with two simulated SP548E.
No service is started and no device is touched. About two minutes. Linux only, as the Bluetooth lights are.

    python3 tests/setup_strip_check.py          V4_SHOTS=/some/folder also saves screenshots

Pass criteria, written before the page was. The main case is a strip behind a 27 inch monitor: WS2812B, 60 LEDs per metre, on a supply of 5 V and 5 A, once
around from the bottom right corner, up first. The numbers are worked out by hand:
  nothing  after "Add" the setup is there, and no color was sent, nothing is saved and looks.json is as it was. After "Cancel" too, and the draft is gone
  told     what the controller says has "From" its source, and no answer is filled in: length, LEDs, chip, volts, amperes, plug and place are empty
  asks     "Add it" with an answer missing: it goes to the first gap, one sentence for each in turn: place, monitor, length, LEDs, chip, volts, amperes. Still nothing is sent or saved.
           (The first form of this and some others read the sentence at the top of the page and let the amperes be empty. Now it stands at its field, and empty amperes are asked for.)
  guess    nobody types a length behind a monitor: 27 inch and 16:9 is 597.7 x 336.2 mm, once around 1868 mm, 112 LEDs at 60 per metre. Corrected to 104 LEDs it is
           1733 mm, so the strip runs (1867.8 - 1733.3) / 8 = 17 mm inside the edge. A connected monitor that tells its size can be chosen instead. Not behind it any more: empty again
  doubt    a real case of 31 December: 100 lights, 5 V, 1.5 A, 12 W per metre, and 50 mm typed for 1.87 m. Behind the 27 inch monitor the page says at once that 100 lights on it
           cannot be, offers 1867.8 mm as a button, in the unit of the desk, and neither page nor helper adds it. 100 on 50 mm elsewhere: 1.67 m, as 60 per metre are the most usual; 288 on 20 mm: 100 times as
           much, 2 m with 144 per metre. 60 per metre on 50 mm: asked, but not refused. The desk strip, 720 LEDs but 20 chips per metre, is not asked. A strip saved like that before:
           its page asks the same and one click on the button corrects it, and full white of 6000 mA + 100 is dimmed to the 1200 that 1.5 A may give, as if it had no length
  last     "Light the last LED" with 112: 111 dark ones and one white. With 104: 103 and one. Then it gets back what it showed before. After it the draft is still a draft
  wall     at the start what segments.py has as usual and white, and only behind a monitor; 0, 5 mm, a word and nothing are refused with the limits; later the device's page changes both, one
           Undo for each, and 0 there becomes the least that is possible, which is said. That page has each of the two once
  clash    WS2812B on 12 V and on 24 V: refused by the page, by setup() and by a file written by hand; a serial strip the same. Not lit by any of them
  white    112 LEDs take 112 x 60 mA + 112 mA dark = 6.8 A. Of 5 A it may give 4 A, and 3 A while the small plug may carry it: (3000 - 112) / 6720 = 43 %, step 109
           of 255. Fed directly: (4000 - 112) / 6720 = 58 %, step 147. 5 W per metre typed by hand, less than its LEDs take, changes none of it. 2 m on 5 V 2 A,
           not over the plug: (1600 - 120) / 7200, step 52 of 255, which is 20 %
  saved    112 LEDs at 60 per metre are 1867 mm; the entry has exactly these answers and is the same when the file is read again; the driver made from it sends white as 109 of 255 at most. (Its step of the
           picture is higher, as its curve comes after that: the first form of this criterion took the step itself.)
  two      the desk strip on its own controller, 12 V 5 A, keeps its entry to the last byte while the other is set up and changed, and its limit: 4.35 m x 10 W /
           12 V = 3625 mA for white. The other way round as well
  place    it lies as desk.behind_screen() has it: from the bottom right seen from the front up, left, down and right to its start, at the edge, shining to the wall.
           One Undo takes it off the desk, and what the helper has saved stays
  moved    laid around the ceiling on its page, then below the desk with its back side upright, then behind the monitor again: each time its length is the one that was set up, the light
           at its controller has as many LEDs, and what is said about the monitor is there again. (On 31 December 2026 the ceiling made 1420 cm and 852 lights of 150 and 90)
  arrow    the picture of the way has an arrow in the middle of its first side: behind the monitor, from the bottom right and up first, that is on the right side, wider at its foot
           than at its tip, which points up. The other three sides have none
  ready    any ready-made place can be chosen from its picture: a line on a wall from 500 mm left of the middle, 1200 high, to 500 right, 1800 high, is
           sqrt(1000^2 + 600^2) = 1166.2 mm, so of 4350 mm 3183.8 are left. A height of 12000 becomes 10000 and is said. It is saved as that place, drawn, and one undo takes it back.
           A place that its user saved can be chosen too, and lays the strip the same way. One that is not there, or is deleted after it was chosen, is said by its name, and nothing is saved
  beyond   once it is set up behind a monitor, a button puts "Beyond the Screen" on this strip and on no other light, as one step. Before the click nothing changed. After "Not now", for
           a strip elsewhere and for one that shows an effect of the screen already, nothing is offered
  under    "Under the desk, upright behind", the way of a real desk strip: the side behind is on the upright edge, its middle 5 mm outside of it, the other three sides below the desk, 35 mm
           inside. The names of the places are those of core/places.py
  earlier  a strip that was added before the app asked: "Set up" on its card and on its page, each opens the setup of that strip, with its place kept. One that is described has neither
  typed    that strip as its user had filled it in, 12 V, 15 A and 5 W per metre: its page asks about both numbers, each with a button. "Yes, 15 A" is kept until the amperes change, and
           with 5 A and no watts nothing is asked. The numbers are in power_check.py. The page of the setup asks the same once the LEDs are known
The strips of a user who had them before the app asked, as version 0.1.0 saved them (second review of 31 December). Each of these seven parts failed before it was repaired:
  upright  a strip of 4.35 m "under the desk", 87 lights, with no word about its sides: card and page say in one sentence that the light on the wall needs to know where it is. Nothing moved until a
           click. "Under the desk, upright behind" is one step: start, direction and length stay, and where the 87 were all counted as shining at the floor, those of the side behind now count as
           lighting the wall: between two of 1400 / 50 = 28 lights, less two or three at a corner, and all 28. "All of it is below" moves nothing and is not asked again. A strip that nobody
           has described and that lies as a line on the desk has the sentence and "Set up" too
  less     beside "Yes, 15 A" there is "It is less", on the page and in the setup: it changes nothing and brings the keyboard to the amperes. After "Yes" no text says that the supply can give that
  guessed  1.87 m for 5 V with 112 lights and no word about LEDs per metre: 1.87 x 144 = 269 LEDs, x 61 mA = 16.4 A. The page says that 144 are counted until someone says how many there are.
           With 60 per metre that is gone, 6.8 A, and in both cases the limit stays the 3000 mA of the small plug
  far      the strip that is upright behind the desk is asked for the wall too, in the setup and on its page, once on each, with Undo; "All of it is below" is not. 80 mm changes no weight of any
           light. 300 mm makes a spot of 30 mm instead of 8, so a light that saw the picture through a bell of s mm now has sqrt(s^2 + 30^2 - 8^2); by hand for the first one behind. A beige wall
           changes the color of the lights behind only. The files of before have none of it, and with 9 mm, NaN, or no color it is dropped
  keyboard "Cancel" with Return, on "Add by its address" and in the setup: the keyboard is at a control that shows it. With the mouse nothing gets a ring
  longer   1870 mm behind a 27 inch monitor at its very edge, 1867.8 around: 2.2 mm are less than the 16.7 from one LED to the next, so nothing is said. With 1890 mm it is
  dropped  1.58 W per metre on 5 V do not count. After "Save" they are gone, "Saved" says so, nothing is asked any more, and the current that it may take, and does, is the same as before
The setup in three steps (second user test of 31 December: a form of 2700 px, two "Add it", no "I don't know", errors one at a time after "Add it", m beside cm, and 11 to 17 presses of Tab
to go on after each step). These parts failed before:
  steps    "Where it lies", "Its length and LEDs", "Its power supply". Behind a monitor and upright behind the desk each fits the window without scrolling at 1440 x 900 and at 820 x 520, where only
           the last may be longer. "Add it" is there once: on the last step, and not beside "Search now". "Next" with something missing stays and says what, at the field
  beside   a number that can't be is said below its field as soon as that is left, with Tab and with a click elsewhere, less than 40 px under it, and goes when it is right. An empty length too
  unknown  "I don't know" at the LEDs, the chip, the volts and the amperes. The page says what counts then. By hand for 1868 mm: 144 per metre are 269 LEDs x 61 mA = 16.4 A; the amperes of a
           strip whose supply nobody knows are the 0.85 A x 80 % = 680 mA of before; at 12 V a metre counts 21 W. For each of the 16 ways not to know them, for a strip on 5 V and one on 12 V, the
           real current of white is never more than with all four known. With all four unknown it is saved, read again the same, and lit. "I don't know" is taken back by an answer
  unit     with the unit cm and with inches no text of the three steps has another unit of length than that one, but for the inches across a monitor
  hand     by keyboard only: "Set it up" leads to the name, "Next" to the length, "Next" to the volts, "Add it" to the button for the wall. Each shows that it has the keyboard, and "Add lights"
           leads to "Search now". A field with an error has it after "Next". With the mouse nothing gets a ring
  order    a strip that takes green first, on a controller that does not know: the test shows green, red, blue. After that answer red goes out as (0, 255, 0) and
           the second test shows red, green, blue. For each of the 6 orders of a strip and each of the 6 that a test can have, one answer leads to the right colors
  later    "Set up" shows all answers again; another length is saved, in the helper's file and on the desk, and its place stays
  refused  texts, NaN, lists, 0 and too much for each answer, and a draft written by hand: a sentence, nothing is saved
  lamp     a lamp is added with one click, as before
  serial   a strip on a serial port: described first, with nothing in looks.json; then its entry has the answers, and it lies where it was said to
  page     each control has a name for a screen reader, at 1440x900 and 820x520 nothing is wider than its place, and the last button can be reached
"""
import copy
import json
import math
import os
import re
import shutil
import socket
import sys
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
TMP = Path(tempfile.mkdtemp())
os.environ.setdefault("V4_INSTANCE", f"setup-{os.getpid()}")  # its own locks and memory: never those of the running app
os.environ.update(V4_DATA=str(TMP / "data"), V4_SHARED=str(TMP / "shared"), XDG_CONFIG_HOME=str(TMP / "config"), XDG_RUNTIME_DIR=str(TMP / "run"), QT_QPA_PLATFORM="offscreen")
(TMP / "run").mkdir(mode=0o700)

from v4.core import desk, ipc, places, segments  # noqa: E402

ipc.start_service = lambda: None  # a service of a check would still drive the real devices

import numpy as np  # noqa: E402
from PySide6 import QtCore, QtGui  # noqa: E402

from v4.core import ambient, room, scene  # noqa: E402
from v4.engine import made, native  # noqa: E402

from v4.devices import catalog, power  # noqa: E402
from v4.devices.backends import serial  # noqa: E402
from v4.devices.base import ORDERS, ordered  # noqa: E402
from v4.devices.network import FAMILIES, banlanx, bluetooth, light, make, manage, store  # noqa: E402
from v4.window import app, lamps, plan  # noqa: E402

catalog.connected = lambda: []
bad = []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


class Strip:
    """A controller, answering as in tests/strip_same_check.py."""
    def __init__(self):
        self.got, self.sent, self.end, self.connected = [], [], None, False

    def parts(self):
        now = bytes((1, 6, 0, 1, 0, 0, 7, 1, 1, 200, 255, 9, 8, 7, 0, 0, 10, 10, 1, 16, 0, 255, 0, 0, 0, 255, 0, 14, 150, 9, 8, 7)) + bytes(52)
        data = b"\1" + b"".join(bytes((kind, 0, len(chunk))) + chunk for kind, chunk in ((1, b"\0\x28V3.0.19 \6\3\3\0\1\0\1"), (3, now)))
        pieces = [data[i:i + 14] for i in range(0, len(data), 14)]
        return [bytes((0x53, 2, 0, len(pieces), i, len(piece))) + piece for i, piece in enumerate(pieces)]

    def colors(self):
        """Which of its three bytes were not 0, one after the other, as (True, False, False): the pictures of one color only."""
        found = []
        for table in self.got:
            lit = {tuple(v > 0 for v in table[i + 1:i + 4]) for i in range(0, len(table) - 3, 4) if table[i] and any(table[i + 1:i + 4])}
            if len(lit) == 1 and [*lit][-1:] != found[-1:]:
                found += lit
        return found


there = {f"/org/bluez/hci0/dev_{n}": Strip() for n in (1, 2)}
DESK, SCREEN = there.values()


def call(path, interface, method, values="()", timeout=5., want_fd=False):
    if method == "GetManagedObjects":
        objects = {"/org/bluez/hci0": {bluetooth.ADAPTER: {"Powered": True}}}
        for number, (at, one) in enumerate(there.items(), 1):
            objects[at] = {bluetooth.DEVICE: {"Address": f"AA:BB:CC:00:00:0{number}", "Name": "SP548E", "RSSI": -50, "Connected": one.connected, "ServicesResolved": one.connected,
                                              "ManufacturerData": {20563: bytes((0x63, 0x10))}}}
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
        one.sent.append(sent[1])
        if sent[1] == 2:
            for part in one.parts():
                one.end.send(part)
        elif sent[1] == 0x63:
            one.got.append(sent[7:])
    return []


bluetooth._call = call


def talk(self, question, told):
    """The helper's own functions, without its process."""
    from v4.devices.network.__main__ import ACTIONS
    question = {key: value for key, value in question.items() if key != "without"}
    try:
        told.update(json.loads(json.dumps(ACTIONS[question.pop("do")](**question))))
    except (OSError, ValueError, TypeError) as error:
        told["error"] = str(error)


lamps.Lamps._talk = talk
QtGui.QAccessible.setActive(True)
qt = app.application()
view, bridge = app.window()
A = view.rootContext().contextProperty("A")
live, rooms, shown = ipc.Live(), ipc.Live("scene"), []
data = lambda: bridge.store.data  # noqa: E731
draft = lambda: (ipc.RUNTIME / manage.DRAFT).exists()  # noqa: E731


def spin(seconds=.3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        live.publish({"stamp": time.monotonic(), "asleep": False, "ready": True, "follows": None, "status": "", "code": bridge.code, "folder": str(app.settings.FOLDER), "release": ipc.RELEASE,
                      "devices": {}, "lights": {d.id: {"name": d.name, "state": "Lit", "kind": d.kind} for d in shown}, "colors": {}})
        rooms.publish({"devices": [asdict(d) for d in shown]})
        bridge.tick()
        qt.processEvents()
        time.sleep(.01)


def done(seconds=12):
    """Until the helper has answered all."""
    end = time.monotonic() + seconds
    spin(.05)
    while (A.busy or bridge.lamps.asking or bridge.lamps.questions) and time.monotonic() < end:
        spin(.05)
    spin(.1)


def faces():
    found, waiting = [], [QtGui.QAccessible.queryAccessibleInterface(view)]
    while waiting:
        face = waiting.pop(0)
        for child in map(face.child, range(face.childCount())):
            if child and child.isValid() and not child.state().invisible:
                found.append(child)
                waiting.append(child)
    return found


def items(item):
    yield item
    for child in item.childItems():
        yield from items(child)


def typed_in(item):
    return item.metaObject().indexOfProperty("echoMode") >= 0


def table():
    """What scrolls in the setup."""
    return next(item for item in items(view.rootObject()) if item.isVisible() and item.property("half") and item.property("contentHeight") is not None)


def shot(name):
    if os.environ.get("V4_SHOTS"):
        spin(.6)
        view.grabWindow().save(f"{os.environ['V4_SHOTS']}/setup-{name}.png")


def tell(**answers):
    for key, text in answers.items():
        A.tell({"runs_in": "in"}.get(key, key), text)


def press(number):
    """ "Add" beside a light that the search has found."""
    A.fill("banlanx", banlanx.nearby(0)[number - 1]["address"], 0)
    A.add(A.net["form"]["address"], {})
    done()


def entries():
    return {entry["id"]: entry for entry in store.lights()}


def wrong_():
    """What the page says is wrong: at the fields, or at the top."""
    return "; ".join(A.setup.get("errors", {}).values()) or (bridge.message if bridge.messageIsTrouble else "")


WORKED = {"lies": "screen", "screen": "27", "chipset": "WS2812B", "leds": "60", "volts": "5", "amps": "5"}


def first():
    """From "Add" to the strip on the desk."""
    before = json.dumps(data(), sort_keys=True)
    press(2)
    asked = bool(A.setup), {*SCREEN.sent}, entries(), json.dumps(data(), sort_keys=True) == before, draft()
    shot("empty")
    one = A.setup
    A.fillNothing()
    done()
    gone = bool(A.setup), {*SCREEN.sent}, entries(), json.dumps(data(), sort_keys=True) == before, draft()
    check("nothing", asked == (True, {2}, {}, True, True) and gone == (False, {2}, {}, True, False), f"asked {asked}, cancelled {gone}")
    sources = {fact["name"]: fact["source"] for fact in one["facts"]}
    empty = {key: one[key] for key in ("length", "leds", "chip", "chipset", "lies", "white", "sums")}
    check("told", all(sources.values()) and "Firmware" in sources and "Color order" in sources and not {"Length"} & {*sources} and one["asks"] == ["leds", "chipset", "supply", "order"] and not any(one["feeds"][key] for key in ("volts", "amps", "watts", "plug"))
          and empty == {"length": "", "leds": "", "chip": "", "chipset": plan.UNKNOWN, "lies": "?", "white": "", "sums": ""}, f"{sources}, {empty}, {one['feeds']}")

    press(2)
    said = []
    for answer in ({}, {"lies": ""}, {"lies": "screen"}, {"screen": "27"}, {"leds": "60"}, {"chip": "1"}, {"volts": "5"}):
        tell(**answer)
        A.finish()
        said.append((A.setup["look"], A.setup["errors"].get(A.setup["look"]), A.setup["step"]))
    check("asks", [one[::2] for one in said] == [("lies", 0), ("length", 1), ("screen", 0), ("leds", 1), ("chip", 1), ("volts", 2), ("amps", 2)] and all(one[1] for one in said) and not entries() and {*SCREEN.sent} == {2}, f"{said}")

    long = [(A.setup[key], A.setup["guessed"]) for key in ("length", "count")]
    tell(count="104")
    fewer = A.setup["length"], A.setup["guessed"], round(A.plan.laid(now())[1]["screen"]["inset"], 1)
    A.fillNothing()
    done()
    press(2)
    plan.monitors = lambda data: [("Wide, 34 inch", {"size": [800, 340]})]
    tell(lies="screen", monitor="Wide, 34 inch")
    wide = A.setup["length"], A.setup["monitor"]
    tell(lies="desk")
    check("guess", long == [("1868", True), ("112", True)] and fewer == ("1733.3", False, 16.8) and wide == ("2280", "Wide, 34 inch") and A.setup["length"] == "", f"{long}, 104 LEDs: {fewer}, {wide}, elsewhere {A.setup['length']!r}")
    tell(lies="screen", screen="27", leds="60")
    doubts()
    kept = A.setup["step"]
    for name, run in (("steps", three), ("beside", beside), ("unknown", unknown), ("unit", unit)):
        try:
            run()
        except Exception as error:
            check(name, False, f"{type(error).__name__}: {error}")
    A.fillNothing()
    done()
    press(2)
    tell(lies="screen", screen="27", leds="60")
    A.go(kept)

    warned = []
    for volts in "12", "24":
        tell(chipset="WS2812B", volts=volts)
        warned.append((A.setup["clash"], A.finish() or wrong_(), A.showColors() or bridge.message))
    shot("clash")
    id = A.setup["id"]
    answers = {"length": 1868, "density": 60, "spacing": 1000 / 60, "chipset": "WS2812B", "amps": 5}
    helper = [refused(manage.setup, id, True, **answers, volts=volts) for volts in (12, 24)] + [refused(manage.test, id, **answers, volts=12)]
    by_hand = refused(store.clean, {**json.loads((ipc.RUNTIME / manage.DRAFT).read_text()), **answers, "volts": 12})
    wire = refused(serial.checked, {"port": "serial:0123456789ab", "protocol": "adalight", "speed": 115200, "count": 112, "chipset": "WS2812B", "volts": 12, "amps": 5})
    texts = [text for three in warned for text in three] + helper + [wire]
    check("clash", all("destroy" in text for text in [*texts, by_hand]) and not entries() and {*SCREEN.sent} == {2}, f"{texts[0]!r}, {len(texts)} times")

    tell(**WORKED)
    lines = [A.setup["white"]]
    for more in {"plug": "yes"}, {"watts": "5"}, {"plug": "no"}, {"length": "2000", "amps": "2"}:
        tell(**more)
        lines.append(A.setup["white"])
    tell(watts="", plug="", length="", **WORKED)
    steps = [power.Supply({"volts": 5, **said, "length": 1866}, count, power.STRIP).fits(b"\xff" * 3) for said, count in
             (({"amps": 5}, 112), ({"amps": 5, "watts": 5}, 112), ({"amps": 5, "plug": False}, 112), ({"amps": 2, "plug": False}, 120))]
    check("white", ["43 %" in line for line in lines] == [True] * 3 + [False] * 2 and all("6.8 A" in line for line in lines[:4]) and "58 %" in lines[3] and "20 %" in lines[4] and steps == [109, 109, 147, 52], f"{lines[0]!r}, {lines[3:]}, {steps}")

    last(id)
    order(id)
    walls = [A.setup["wall"], A.setup["wallColor"]]
    for text in "0", "5", "far", "":
        A.tell("wall", text)
        walls.append((A.setup["wall"], A.setup["errors"].get("wall")))
    tell(wall="200", wall_color="#ffeedd")
    walls += [A.setup["wall"], A.setup["wallColor"]]
    tell(wall=str(segments.WALL), wall_color="#FFFFFF")
    spin(.2)
    way, corners = A.setup["way"], A.setup["corners"]
    A.go(0)
    shot("full")
    arrow()
    page()
    A.finish()
    done()
    entry = entries().get(id, {})
    saved = {key: entry.get(key) for key in ("length", "density", "spacing", "chipset", "order", "volts", "amps", "watts", "plug", "zone")}
    lamp = make(entry)
    step = lamp.supply.fits(b"\xff" * 3)
    check("saved", saved == {"length": 1867, "density": 60, "spacing": 1000 / 60, "chipset": "WS2812B", "order": "GRB", "volts": 5, "amps": 5, "watts": None, "plug": None, "zone": 112} and store.clean(entry) == entry and not draft()
          and lamp.supply.curve[step] <= 109 < lamp.supply.curve[step + 1] and not A.setup, f"{saved}, step {step}, white goes out as {lamp.supply.curve[step]}")

    lies = lying(id)
    path = [(x, z) for x, _, z in segments.behind(lies["screen"])["points"]]
    said = bridge.message
    bridge.undo()
    done()
    after = lying(id)
    bridge.redo()
    (x0, z0), (x1, z1), (x2, z2), (x3, z3), end = path
    check("place", x0 == x1 > 0 > x2 == x3 and z0 == z3 < z1 == z2 and end == (x0, z0) and abs(x0 - x2 - 597.7) < .5 and abs(z1 - z0 - 336.2) < .5 and "up" in way and "Bottom right" in corners and lies["length"] == 1866.67 and "banlanx" not in said
          and lies["screen"]["wall"] == segments.WALL and lies["screen"]["wall_color"] == 0xFFFFFF and abs(desk.measured(lies) - 112 / .06) < .1 and not after and entries()[id] == entry and lying(id) == lies, f"{way!r}, {path}, undone {after}")
    wall(id, walls)
    return id


def fresh(**answers):
    A.fillNothing()
    done()
    press(2)
    tell(**answers)
    spin(.3)


def holds():
    """(the name of what has the keyboard, whether it shows that)."""
    item = view.activeFocusItem()
    face = QtGui.QAccessible.queryAccessibleInterface(item) if item else None
    ring = bool(item) and item.isVisible() and (item.property("visualFocus") if item.property("visualFocus") is not None else typed_in(item) or item.property("activeFocusOnTab"))
    return face.text(QtGui.QAccessible.Name) if face else "", bool(ring)


def key(code, text=""):
    for kind in QtCore.QEvent.KeyPress, QtCore.QEvent.KeyRelease:
        qt.sendEvent(view, QtGui.QKeyEvent(kind, code, QtCore.Qt.NoModifier, text))
    spin(.25)


def three():
    fresh()
    first_, trouble, adds = click("Next") and (A.setup["step"], A.setup["errors"]), [], []
    for lies in "screen", "faces":
        fresh(**{**WORKED, "lies": lies}, length="1868")
        for size, step in ((size, step) for size in ((1440, 900), (820, 520)) for step in range(3)):
            view.resize(*size)
            A.go(step)
            spin(.4)
            flick = table()
            over = flick.property("contentHeight") - flick.property("height")
            shot(f"step-{lies}-{size[0]}-{step + 1}")
            if over > 0:
                trouble.append((lies, size[0], step + 1, round(over)))
            adds.append(len([face for face in faces() if face.text(QtGui.QAccessible.Name) == "Add it"]))
    view.resize(1440, 900)
    check("steps", first_ and first_[0] == 0 and [*first_[1]] == ["lies"] and not [one for one in trouble if one[1:3] != (820, 3)] and adds == [0, 0, 1] * 4, f"Next with nothing said {first_}, longer than the window {trouble}, Add it {adds}")


def beside():
    fresh(lies="screen", screen="27", chipset="WS2812B", volts="5")
    found = {}
    for step, name, wrongs, right in ((0, "Size of the monitor in inches", ("5",), "27"), (0, "Distance to the wall in mm", ("5",), "70"), (1, "Length of the strip in mm", ("7", ""), "1868"), (1, "LEDs per metre", ("0",), "60"),
                                      (1, "One chip lights in LEDs", ("5000",), "1"), (2, "Amperes of the supply in A", ("500", ""), "5")):
        A.go(step)
        if name.startswith("Length"):
            A.tell("lies", "")  # behind a monitor an empty one is that around it again
        spin(.3)
        for how in "Tab", "click":
            for text in wrongs:
                box = next(item for item in items(view.rootObject()) if item.isVisible() and typed_in(item) and QtGui.QAccessible.queryAccessibleInterface(item).text(QtGui.QAccessible.Name) == name)
                box.forceActiveFocus()
                box.setProperty("text", text)
                if how == "Tab":
                    key(QtCore.Qt.Key_Tab)
                    spin(.25)
                else:
                    view.rootObject().forceActiveFocus(QtCore.Qt.MouseFocusReason)
                    spin(.25)
                says = [face for face in faces() if face.role() == QtGui.QAccessible.AlertMessage and face.text(QtGui.QAccessible.Name).startswith("Enter ")]
                foot = box.mapToScene(QtCore.QPointF(0, box.height())).y() + view.y()
                found[name, how, text] = [round(face.rect().top() - foot) for face in says]
        tell_ = {"Size": "screen", "Dist": "wall", "Leng": "length", "LEDs": "leds", "One ": "chip", "Ampe": "amps"}[name[:4]]
        if tell_ == "amps":
            shot("beside")
        A.tell(tell_, right)
        spin(.2)
        found[name, "right", right] = [0] * (1 + len([face for face in faces() if face.role() == QtGui.QAccessible.AlertMessage]))
    odd = {one: at for one, at in found.items() if len(at) != 1 or not -2 <= at[0] < 40}
    check("beside", len(found) == 22 and not odd, f"{len(found)} answers, not right: {odd}")


def unknown():
    fresh(lies="screen", screen="27", chipset="WS2812B", length="1868")
    counts, buttons = [], []
    for answers in {"leds": "?", "chip": "?", "volts": "5", "amps": "5"}, {"leds": "60", "chip": "1", "amps": "?"}, {"volts": "?"}, {"volts": "12", "leds": "?", "chip": "?", "amps": "5"}, {"leds": "?", "volts": "?", "amps": "?"}:
        if answers.get("volts") == "12":
            tell(chipset=plan.UNKNOWN)
        tell(**answers)
        spin(.2)
        counts.append(A.setup["white"])
    for step in 1, 2:
        A.go(step)
        spin(.3)
        buttons += [(face.text(QtGui.QAccessible.Name), bool(face.state().checked)) for face in faces() if "I don't know" in face.text(QtGui.QAccessible.Name)]
        shot(f"unknown-{step + 1}")
    names = [name for name, _ in buttons]
    # what really flows: 60 LEDs a metre of 20 mA for each color on 5 V, and chips of 50 mm with 720 LEDs a metre at 10 W on 12 V
    more, tried = [], 0
    for volts, real, true in (("5", 112 * 60, {"length": "1868", "leds": "60", "chip": "1", "chipset": "WS2812B", "amps": "5"}), ("12", 4.35 * 10 / 12 * 1000, {"length": "4350", "leds": "720", "chip": "50", "runs_in": "size", "chipset": "", "amps": "5"})):
        flows = {}
        for mask in range(16):
            one = plan.Plan(bridge, {"id": "x", "name": "x", "facts": [], "asks": ["leds", "chipset", "supply", "order"], "count": 1, "length": 1000}, True)
            for key_, text in {"lies": "", "in": true.get("runs_in", "leds"), "volts": volts, **{key_: text for key_, text in true.items() if key_ != "runs_in"}}.items():
                one.tell(key_, text)
            for at, key_ in enumerate(power.GUESSED):
                if mask >> at & 1:
                    one.tell(key_, "?")
            fed = one.fed()
            flows[mask] = real * fed.fits(b"\xff" * 3) / 255
            tried += 1
        more += [(volts, mask, round(flow), round(flows[0])) for mask, flow in flows.items() if flow > flows[0] + 1]
    tell(amps="5")
    back = "amps" not in A.setup["unsure"]
    tell(amps="?", lies="")
    id = A.setup["id"]
    A.finish()
    done()
    entry = entries().get(id, {})
    lamp_ = make(entry) if entry else None
    lit = lamp_ and lamp_.supply.fits(b"\xff" * 3)
    kept_ = store.clean(json.loads(json.dumps(entry))) == entry if entry else False
    A.change(id)
    spin(.2)
    again = {*A.setup["unsure"]}
    A.fillNothing()
    A.remove(id)
    done()
    check("unknown", "16.4 A" in counts[0] and "144 LEDs on each metre are counted" in counts[0] and "0.85 A are taken" in counts[1] and "strip for 5 V" in counts[2] and "21 W for each metre" in counts[3] and all(counts)
          and len({*names}) >= 4 and not more and back and {*entry.get("guess", ())} == {*power.GUESSED} == again and kept_ and lit and lamp_.supply.may == 680 and bridge.lamps.known.get(id) is None,
          f"{counts}, {buttons}, {tried} ways, more than known: {more}, saved {entry.get('guess')}, white at step {lit}, again {again}")


def unit():
    odd, right = [], 0
    for name in "cm", "in":
        with bridge.store.edit("Unit") as change:
            change["desk"]["unit"] = name
        for lies in "screen", "faces":
            fresh(**{**WORKED, "lies": lies}, length="50")
            for step in range(3):
                bridge.say("")
                A.plan.step = step
                A.changed.emit()
                spin(.2)
                for text in {face.text(QtGui.QAccessible.Name) for face in faces()} - {"Size of the monitor in inches"}:
                    units = {*re.findall(r"\d ?(mm|cm|m|in)\b", text), *re.findall(r" in (mm|cm|m|in|inches)$", text)}
                    odd += [(name, step, text)] if units - {name} else []
                    right += name in units
    with bridge.store.edit("Unit") as change:
        change["desk"]["unit"] = "mm"
    check("unit", not odd and right >= 8, f"{right} texts have it, wrong {odd}")


def hand():
    """Without the mouse."""
    window, went = view.rootObject(), []

    def on(text):
        """Return on this button."""
        button = next(item for item in items(window) if item.property("text") == text and item.isVisible())
        button.forceActiveFocus(QtCore.Qt.TabFocusReason)
        spin(.1)
        key(QtCore.Qt.Key_Return, "\r")
        done()
        went.append((text, *holds()))
    window.setProperty("place", "gear")
    spin(.5)
    on("Add lights")
    for reason in QtCore.Qt.TabFocusReason, QtCore.Qt.MouseFocusReason:
        A.fill("banlanx", banlanx.nearby(0)[1]["address"], 0)
        spin(.4)
        if reason == QtCore.Qt.TabFocusReason:
            on("Set it up")
            tell(lies="screen", screen="27")
            on("Next")
            on("Next")  # the LEDs are missing
            tell(leds="60", chip="1")
            on("Next")
            tell(volts="5", amps="5")
            on("Add it")
        else:
            A.add(A.net["form"]["address"], {})
            done()
            tell(lies="screen", screen="27", leds="60", chip="1", volts="5", amps="5")
            for step in 1, 2:
                button = next(item for item in items(window) if item.property("text") == "Next" and item.isVisible())
                button.forceActiveFocus(reason)
                click("Next")
                went.append((step, *holds()))
        A.lightWall(False)
        A.fillNothing()
        id = next((one for one in entries()), None)
        if id:
            A.remove(id)
            done()
    shows = [name for _, name, ring in went if ring]
    check("hand", [name for _, name, _ in went[:6]] == ["Search now", "Name", "Length of the strip in mm", "LEDs per metre", "5 V", "Switch on Beyond the Screen"] and len(shows) == 6 and not any(ring for *_, ring in went[6:]), f"{went}")


def arrow():
    """How wide the line is, in points across it, a little before and after the middle of each side, in the way it runs."""
    view.resize(1440, 2000)  # all of it at once
    spin(.6)
    drawn = next(item for item in items(view.rootObject()) if item.property("line") is not None and item.property("box") is not None)
    picture, dots = view.grabWindow(), view.devicePixelRatio()
    lamp_, found = QtGui.QColor("#FFDF9E"), []
    view.resize(1440, 900)
    spin(.3)
    left, top, right, low = A.setup["box"]
    line = A.setup["line"]
    xs, ys = [left, right, *(p[0] for p in line)], [top, low, *(p[1] for p in line)]
    by = min((drawn.width() - 32) / (max(xs) - min(xs)), (drawn.height() - 32) / (max(ys) - min(ys)))
    at = [(drawn.width() / 2 + (x - (min(xs) + max(xs)) / 2) * by, drawn.height() / 2 + (y - (min(ys) + max(ys)) / 2) * by) for x, y in line]
    for (ax, ay), (bx, by_) in zip(at, at[1:]):
        long = math.dist((ax, ay), (bx, by_))
        u, v = (bx - ax) / long, (by_ - ay) / long
        for ahead in (-6, 4):  # there its two sides are 16.2 and 7.2 apart
            x, y = (ax + bx) / 2 + u * ahead, (ay + by_) / 2 + v * ahead
            spots = [drawn.mapToScene(QtCore.QPointF(x - v * k / 2, y + u * k / 2)) for k in range(-30, 31)]
            colors = [picture.pixelColor(round(spot.x() * dots), round(spot.y() * dots)) for spot in spots]
            found.append(sum(abs(color.red() - lamp_.red()) + abs(color.green() - lamp_.green()) + abs(color.blue() - lamp_.blue()) < 90 for color in colors) / 2)
    check("arrow", found[0] > 12 and 4 < found[1] < found[0] and max(found[2:]) <= 5 and at[0][0] == at[1][0] > at[2][0] and at[1][1] < at[0][1], f"{found} points wide")


def beyond(id):
    def saved():  # without how often it was saved, and since when the profile shows: each step and its undo set these anew
        now_ = json.loads(json.dumps(data()))
        now_.pop("revision"), now_["showing"].pop("at")
        return now_
    def showing():
        return {one: [layer["pattern"] for layer in look["layers"]] for one, (look, *_) in bridge._shown().items() if look}
    offered, before, others = dict(A.beyond), saved(), showing()
    names = [face.text(QtGui.QAccessible.Name) for face in faces()]
    shot("beyond")
    view.resize(820, 520)
    shot("beyond-820")
    view.resize(1440, 900)
    spin()
    button = next((face for face in faces() if face.text(QtGui.QAccessible.Name) == "Switch on Beyond the Screen"), None)
    untouched = saved() == before
    if button:
        button.actionInterface().doAction(QtGui.QAccessibleActionInterface.pressAction())
    spin()
    after = showing()
    kept = A.beyond, data()["devices"][id]["mode"], [look["name"] for look in data()["looks"] if look["name"].startswith("Beyond")]
    A.change(id)
    A.finish()
    done()
    again = dict(A.beyond)
    bridge.undo()
    back = saved() == before
    A.change(id)
    A.finish()
    done()
    A.lightWall(False)
    no = dict(A.beyond), saved() == before
    check("beyond", offered.get("id") == id and "Not now" in names and untouched and after == {**others, id: ["screen"]} and others.get(id) != ["screen"] and kept == ({}, "own", ["Beyond the Screen (strip)"]) and not again and back and no == ({}, True),
          f"{[key for key in before if saved()[key] != before[key]]}, {offered}, {others} -> {after}, {kept}, again {again}, undone {back}, not now {no}")


def refused(what, *values, **more):
    try:
        what(*values, **more)
    except ValueError as error:
        return str(error)
    return ""


def lying(id):
    return plan.lying(data(), id) or {}


def now():
    return data()["desk"]["arrangements"][data()["desk"]["current"]]


def doubts():
    """In the window, on the draft, and by hand; then all is as it was."""
    A.fillNothing()
    done()
    press(2)
    tell(lies="screen", screen="27", length="50", per="all", leds="100", chip="1", volts="5", amps="1.5", plug="yes")
    A.go(1)
    spin()
    one = A.setup["doubt"], [face.text(QtGui.QAccessible.Name) for face in faces() if face.text(QtGui.QAccessible.Name).startswith("Use ")]
    shot("doubt")
    A.finish()
    no = wrong_(), refused(manage.setup, A.setup["id"], True, length=50, density=2000, spacing=1, volts=5), entries()
    A.tell("length", one[0]["length"])
    right = A.setup["length"], A.setup["doubt"], A.plan.missing()
    tell(per="metre", leds="60", length="50")
    short = A.setup["doubt"].get("say"), A.plan.missing()
    tell(volts="12", length="4350", leds="720", runs_in="size", chip="50", lies="")
    desk_strip = A.setup["doubt"], A.plan.missing()
    numbers = [power.likely(*values) for values in ((50, 100, 1867.8), (50, 100), (20, 288), (1870, 112, 1867.8))]
    its = power.Supply({"volts": 5, "amps": 1.5, "watts": 12, "plug": True, "length": 50}, 100, power.STRIP)
    step = its.fits(b"\xff" * 3)
    saved = make({"id": "banlanx:000000000031", "family": "banlanx", "address": "AA:BB:CC:00:00:09", "port": 0, "name": "SP548E", "count": 1, "zone": 100, "pieces": True, "length": 50, "volts": 5, "amps": 1.5, "watts": 12, "plug": True,
                  "facts": [["Length", "0.05 m", "entered by you"]]}).supply
    its_white = saved.draws(b"\xff" * 3), saved.draws(b"\xff" * 3, saved.fits(b"\xff" * 3))
    A.fillNothing()
    done()
    press(2)
    tell(lies="screen", screen="27", leds="60")
    check("doubt", one[0]["text"] == "100 lights on 50 mm cannot be. Is it 1867.8 mm?" and one[1] == ["Use 1867.8 mm"] and no[0] == one[0]["text"] and "can't be" in no[1] and not no[2] and right == ("1867.8", {}, "") and short == ("1867.8 mm", "") and desk_strip == ({}, "")
          and numbers[0] == 1867.8 and round(numbers[1]) == 1667 and numbers[2:] == [2000, None] and step == 46 and its.draws(b"\xff" * 3, step) <= 1200 and its_white[0] == 6100 and its_white[1] <= 1200, f"{one}, {no[:2]}, {right}, 60 per metre {short}, {desk_strip}, {numbers}, step {step}, as saved {its_white} mA")


def last(id):
    """What goes out, chip by chip: how many dark ones, then how many lit ones."""
    found = []
    for count in "104", "112":
        tell(count=count)
        SCREEN.got.clear()
        A.showLast()
        done(15)
        tables = {tuple(table) for table in SCREEN.got if any(table)}
        for table in tables:
            pieces = [table[i:i + 4] for i in range(len(table) % 4, len(table) - 3, 4)]
            lit = [k for k, piece in enumerate(pieces) if any(piece[1:]) and tuple(piece[1:]) != (9, 8, 7)]  # that is its own picture, see parts()
            if lit:
                found.append((sum(piece[0] for piece in pieces[:lit[0]]), pieces[lit[0]][0], len(lit)))
    check("last", found == [(103, 1, 1), (111, 1, 1)] and draft() and not entries().get(id), f"{found}, {bridge.message!r}")


def wall(id, walls):
    shown.append(light.place(entries()[id]))
    bridge.open(id)
    spin(.5)
    bridge.open(id)
    spin(.5)
    K, Y = (view.rootContext().contextProperty(name) for name in "KY")  # as StripScreen.qml on that page does
    before = Y.now["texts"]["wall"], Y.now["wall"]
    next(face for face in faces() if face.text(QtGui.QAccessible.Name) == "Place and hardware").actionInterface().doAction(QtGui.QAccessibleActionInterface.pressAction())
    spin(.5)
    names = [face.text(QtGui.QAccessible.Name) for face in faces()]
    shot("device")
    old = entries()[id]
    bridge._edit("As on 31 December", lambda data: plan.lying(data, id).update(length=50.))
    spin(.5)
    wrong_ = bridge._feeds(id)["doubt"]
    button = next((face for face in faces() if face.text(QtGui.QAccessible.Name) == "Use 1867.8 mm"), None)
    shot("device-doubt")
    if button:
        button.actionInterface().doAction(QtGui.QAccessibleActionInterface.pressAction())
    done()
    long = lying(id).get("length"), bridge._feeds(id)["doubt"]
    check("doubt", wrong_.get("text") == "112 lights on 50 mm cannot be. Is it 1867.8 mm?" and button and long[0] and abs(long[0] - 1867.8) < 1 and not long[1], f"on its page: {wrong_}, after the button {long}")
    bridge.undo(), bridge.undo()
    done()
    if entries()[id] != old:
        store.put(old)
    K.select([id], "only")
    lies, entry, been = lying(id), entries()[id], []
    for place in "ceiling", "faces", "screen":
        Y.choosePlace(place)
        spin(.3)
        done()
        been.append((desk.key_of(lying(id)), round(lying(id)["length"], 2), entries()[id]["length"], entries()[id]["zone"]))
    check("moved", been == [(place, 1866.67, 1867, 112) for place in ("ceiling", "faces", "screen")] and lying(id)["screen"] == lies["screen"] and entries()[id] == entry, f"{been}")
    for _ in been:
        bridge.undo()
    Y.setScreen("wall", "200")
    Y.setWallColor("#FFEEDD", "")
    changed = lying(id)["screen"]["wall"], lying(id)["screen"]["wall_color"], (Y.now["texts"]["wall"], Y.now["wall"])
    bridge.undo()
    once = lying(id)["screen"]["wall"], lying(id)["screen"]["wall_color"]
    bridge.undo()
    twice = lying(id)["screen"]["wall"], lying(id)["screen"]["wall_color"]
    bridge.say("")
    Y.setScreen("wall", "0")
    no = bridge.message, lying(id)["screen"]["wall"]
    bridge.undo()
    bridge.open("")
    spin()
    A.open("network")
    usual = str(segments.WALL)
    check("wall", walls[:2] == [usual, "#FFFFFF"] and all(one[0] == usual and one[1] for one in walls[2:6]) and walls[6:] == ["200", "#FFEEDD"] and before == (usual, "#FFFFFF") and sum(name.startswith("Distance") and "to the wall" in name for name in names) == 1
          and sum(name.lower().startswith(("color of the wall", "wall color")) for name in names) == 1 and changed == (200, 0xFFEEDD, ("200", "#FFEEDD")) and once == (200, 0xFFFFFF) and twice == (segments.WALL, 0xFFFFFF) and "10 to 1000" in no[0] and no[1] == segments.WALLS[0], f"{walls}, page {before}, {changed}, undone {once}, {twice}, {no}")


def order(id):
    """The strip itself takes green, red, blue, so its first byte lights green. The controller hands the bytes on as they come."""
    wiring, sees = "GRB", []
    for _ in range(2):
        SCREEN.got.clear()
        A.showColors()
        done()
        seen = [wiring[lit.index(True)] for lit in SCREEN.colors() if sum(lit) == 1][:3]
        sees.append("".join(seen))
        A.tell("seen", next(text for text, order in plan.ORDERS.items() if order == "".join(seen)))
        trouble = bridge.message if bridge.messageIsTrouble else ""
    sent = SCREEN.colors()[:1]
    wrong = []
    for strip in ORDERS:
        for tested in ORDERS:
            one = plan.Plan(bridge, {"id": "x", "name": "x", "facts": [], "asks": ["order"]}, True)
            one.tested = tested
            seen = "".join(strip[ordered(color, tested).index(255)] for color in (b"\xff\0\0", b"\0\xff\0", b"\0\0\xff"))
            one.tell("seen", next(text for text, order in plan.ORDERS.items() if order == seen))
            if any(strip[ordered(color, one.order).index(255)] != name for color, name in ((b"\xff\0\0", "R"), (b"\0\xff\0", "G"), (b"\0\0\xff", "B"))):
                wrong.append((strip, tested, seen, one.order))
    check("order", sees == ["GRB", "RGB"] and sent == [(False, True, False)] and A.setup["order"] == "GRB" and not wrong and not trouble and not entries().get(id) and {*SCREEN.sent} <= {2, *range(0x50, 0x55), 0x63},
          f"seen {sees}, red goes out as {sent}, wrong {wrong}, {trouble!r}, messages {sorted(map(hex, {*SCREEN.sent}))}")


def ready(id):
    def press_(name):
        face = next((face for face in faces() if face.text(QtGui.QAccessible.Name) == name), None)
        if face:
            face.actionInterface().doAction(QtGui.QAccessibleActionInterface.pressAction())
            spin(.6)
        return bool(face)
    K, Y = (view.rootContext().contextProperty(name) for name in "KY")
    before = copy.deepcopy(lying(id))
    A.change(id)
    spin(.5)
    opened = press_("More places") and press_("A line on a wall")
    lies = A.setup["lies"], [one["label"] for one in A.setup["places"]][-1]
    tell(**{"at:from_z": "12000"})
    high = wrong_(), [one["value"] for one in A.setup["fields"] if one["key"] == "from_z"]
    tell(**{"at:from_x": "-500", "at:from_z": "1200", "at:to_x": "500", "at:to_z": "1800"})
    needs = A.setup["needs"]
    shot("ready")
    view.resize(820, 520)
    shot("ready-820")
    view.resize(1440, 900)
    names = [face.text(QtGui.QAccessible.Name) for face in faces()]
    A.finish()
    done()
    laid = copy.deepcopy(lying(id))
    A.change(id)
    again = A.setup["lies"], len(A.setup["line"])
    A.open("network")
    shown[:] = [light.place(one) for one in entries().values()]  # the stand-in for the service lights this strip too from here on: before that the pages know nothing of it
    spin(1)
    K.select([id], "only")
    kept = Y.keepPlace("Mine")
    bridge.undo(), bridge.undo()
    back = lying(id) == before
    bridge.redo(), bridge.redo()
    A.change(id)
    tell(lies="desk")
    tell(lies="own:Mine")
    A.finish()
    done()
    own = copy.deepcopy(lying(id))
    A.change(id)
    tell(lies="own:Nowhere")
    said = [(wrong_(), A.setup["lies"])]
    tell(lies="own:Mine")
    Y.deletePlace("Mine")
    A.finish()
    done()
    said.append((wrong_(), lying(id) == own))
    A.open("network")
    bridge.undo()
    for _ in range(3):
        if lying(id) != before or data().get("places"):
            bridge.undo()
    way = desk.fits(laid)["way"]
    check("ready", opened and lies == ("line", "A line on a wall") and "0 mm to 10000 mm" in high[0] and high[1] == ["10000"] and "1166.2 mm" in needs and "3183.8 mm longer" in needs and (pictured := any("A line on a wall, 1166.2 mm" in name for name in names))
          and laid["place"] == {"kind": "line", "from_x": -500, "from_z": 1200, "to_x": 500, "to_z": 1800} and laid["length"] == 4350 and abs(way - 1166.2) < .1 and again[0] == "keep" and kept and back and own == laid and lying(id) == before
          and said == [("There is no place named Nowhere any more. Choose another one", "keep"), ("There is no place named Mine any more. Choose another one", True)],
          f"{opened}, {lies}, {high}, {needs!r}, {laid.get('place')}, {laid.get('length')} mm, pictured {pictured}, way {way:.1f}, opened again {again}, undone {back}, kept {kept}, own {own == laid}, not there {said}, at the end {lying(id) == before}")


def two(id):
    """The strip around the desk on the first controller, with a supply of its own."""
    press(1)
    desk_id = A.setup["id"]
    tell(length="4350", leds="720", runs_in="size", chip="50", volts="12", amps="5", watts="10", plug="no", lies="faces", corner="Back right")
    before = json.dumps(entries()[id], sort_keys=True)
    A.finish()
    done()
    same = json.dumps(entries()[id], sort_keys=True) == before
    kept = json.dumps(entries()[desk_id], sort_keys=True)
    lies, offered = lying(desk_id), dict(A.beyond)
    parts = {part["on"]: part["points"] for part in desk.parted(now(), light.place(entries()[desk_id]), lies)}
    behind_, front = parts.get("back", [[0, 0]] * 2), max((point for points in parts.values() for point in points), key=lambda point: point[1])
    labels = {one["name"]: one["label"] for one in A.Plan(bridge, bridge.lamps.known[desk_id], False).shown("")["places"]}
    check("under", [*lies["run"]["faces"]] == ["back"] and {*parts} <= {"back", "under"} and all(abs(-point[1] - now()["depth"] / 2 - 5) < .1 for point in behind_) and abs(now()["depth"] / 2 - front[1] - 35) < .1 and not offered
          and {key: labels[key] for key in places.DESK} == {key: places.NAMES[key] for key in places.DESK}, f"{lies['run']}, {parts}, {labels}")
    A.change(id)
    tell(amps="2", plug="no")
    A.finish()
    done()
    bridge.setFeed(id, "amps", "5")
    done()
    bridge.setFeed(id, "volts", "12")
    trouble = bridge.message
    done()
    found = {number: {key: entry.get(key) for key in ("volts", "amps", "watts", "plug")} for number, entry in entries().items()}
    white = make(entries()[desk_id]).supply.draws(b"\xff" * 3)
    check("two", found[desk_id] == {"volts": 12, "amps": 5, "watts": 10, "plug": False} and found[id] == {"volts": 5, "amps": 5, "watts": None, "plug": False}
          and "destroy" in trouble and abs(white - 3625) < 1 and same and json.dumps(entries()[desk_id], sort_keys=True) == kept, f"{found}, white of the desk strip {white:.0f} mA, 12 V for the other: {trouble!r}")
    return desk_id


def earlier(id, desk_id):
    """The desk strip as 0.1.0 saved it."""
    def named(word):
        return [face for face in faces() if face.text(QtGui.QAccessible.Name).startswith(word)]
    entry = {key: value for key, value in entries()[desk_id].items() if key not in ("density", "spacing", "chipset", "order", "plug")}
    store.put({**entry, "zone": 87, "length": 4350, "amps": 15, "watts": 5, "plug": False})
    bridge.lamps.ask(do="lights")
    done()
    shown[:] = [light.place(one) for one in entries().values()]
    window, name, found = view.rootObject(), bridge.name(desk_id), []
    for place in "card", "page":
        window.setProperty("place", "gear")
        bridge.open(desk_id if place == "page" else "")
        spin(1)
        buttons = named("Set up ")
        shot(f"earlier-{place}")
        found.append([button.text(QtGui.QAccessible.Name) for button in buttons])
        if buttons:
            buttons[0].actionInterface().doAction(QtGui.QAccessibleActionInterface.pressAction())
        spin(.5)
        found.append((window.property("place"), A.setup.get("id") == desk_id, A.setup.get("lies"), bool(named("Save"))))
        A.fillNothing()
    saw = lambda: [one["key"] for one in bridge._feeds(desk_id)["odd"]]  # noqa: E731
    asked, in_setup = [saw()], ""
    A.describe(desk_id)
    tell(leds="720", runs_in="size", chip="50")
    A.go(2)
    spin(.5)
    in_setup = [face.text(QtGui.QAccessible.Name) for face in named("Yes, 15 A") + named("Leave it empty")]
    shot("typed")
    A.fillNothing()
    for key, text in (("sure", "yes"), ("amps", "5"), ("watts", "")):
        bridge.setFeed(desk_id, key, text)
        done()
        asked.append((saw(), entries()[desk_id].get("sure")))
    check("typed", asked == [["amps", "watts"], (["watts"], 15), (["watts"], None), ([], None)] and in_setup == ["Yes, 15 A", "Leave it empty"], f"{asked}, {in_setup}")
    bridge.open(id)
    spin(.5)
    other = named("Set up ")
    bridge.open("")
    window.setProperty("place", "adding")
    spin()
    check("earlier", found == [[f"Set up {name}"], ("adding", True, "keep", True)] * 2 and not other, f"{found}, on the page of the other {len(other)}")


def named(start):
    """What is on the page whose name starts like that."""
    return [face for face in faces() if face.text(QtGui.QAccessible.Name).startswith(start)]


def click(start):
    """Press it as a screen reader does. False if there is none."""
    found = named(start)
    if found:
        found[0].actionInterface().doAction(QtGui.QAccessibleActionInterface.pressAction())
    spin(.4)
    return bool(found)


def said(words):
    return [face.text(QtGui.QAccessible.Name) for face in faces() if words in face.text(QtGui.QAccessible.Name)]


def part(name, run, *given):
    try:
        run(*given)
    except Exception as error:
        check(name, False, f"{type(error).__name__}: {error}")
    A.fillNothing()
    bridge.open("")
    view.rootObject().setProperty("place", "gear")
    spin(.2)


def as_before(id, desk_id):
    """Both strips as 0.1.0 saved them: described no further than that version could."""
    old = entries()
    store.put({**{key: value for key, value in old[desk_id].items() if key not in ("density", "chipset", "order", "sure")}, "zone": 87, "spacing": 50, "length": 4350, "volts": 12, "amps": 15, "watts": 5, "plug": False})
    store.put({**{key: value for key, value in old[id].items() if key not in ("density", "spacing", "chipset", "order", "plug", "sure")}, "zone": 112, "length": 1870, "volts": 5, "amps": 5, "watts": 1.58})
    bridge.lamps.ask(do="lights")
    done()
    shown[:] = [light.place(one) for one in entries().values()]
    spin(.3)
    with bridge.store.edit("As before") as change:
        now_ = change["desk"]["arrangements"][change["desk"]["current"]]
        now_["devices"] = [e for e in now_["devices"] if e["id"] not in (id, desk_id)]
        for one, entry in ((desk_id, {"length": 4350.}), (id, {"length": 1870., "y": 100.})):
            entry = {"id": one, "x": 0., "y": 0., "angle": 0, "on": True, **entry}
            if one == desk_id:
                desk.lay(now_, next(d for d in shown if d.id == one), entry, {"edge": "under", "clockwise": True, "start": ["back right", 0]})
            now_["devices"].append(entry)
    view.rootObject().setProperty("place", "gear")
    spin(.5)


def where(id):
    """How many of its lights count as shining at the wall and at the floor, for the wonders."""
    device = next(d for d in shown if d.id == id)
    up, both = room.lifted(data(), [device]), desk.places(data()["desk"], [device])[id]
    spots = np.array([np.mean([(*point, 0.)[:3] for point in points], axis=0) for points in (up.get(id) or [points for _, points in scene.on_desk(*both)])])
    if id not in up:
        spots[:, 2] = -40  # below the desk
    shines = made.Stage(["strip"] * len(spots), [id] * len(spots), spots, np.zeros(len(spots)), now()["width"], now()["depth"]).shines
    return int((shines == made.WALL).sum()), int((shines == made.FLOOR).sum())


def upright(id, desk_id):
    asks, old, before, found = "light on the wall needs to know where this strip is", copy.deepcopy(lying(desk_id)), json.dumps(data()["desk"], sort_keys=True), []
    for place, one in (("card", ""), ("page", desk_id), ("page", id)):
        bridge.open(one)
        spin(.5)
        shot(f"before-{place}-{'desk' if one == desk_id else 'monitor'}")
        found.append((len(said(asks)), len([face for face in named("Set up ") if face.text(QtGui.QAccessible.Name) == f"Set up {bridge.name(one or id)}"]), len(named("Under the desk, upright behind") + named("Upright behind the desk")), len(named("All of it is below"))))
    still, first_, run = json.dumps(data()["desk"], sort_keys=True) == before, where(desk_id), old["run"]
    bridge.open("")
    spin(.4)
    click("Under the desk, upright behind")
    turned, second, gone = lying(desk_id), where(desk_id), not named("Under the desk, upright behind")
    bridge.undo()
    spin(.3)
    back = json.dumps(data()["desk"], sort_keys=True) == before
    click("All of it is below")
    below, third, quiet = lying(desk_id), where(desk_id), not named("All of it is below") and "upright" not in " ".join(said(asks))
    same = below == {**old, "run": {**run, "faces": []}}
    again = desk.clean(json.loads(json.dumps(data()["desk"]))) == (data()["desk"], [])
    bridge.undo()
    spin(.3)
    good = found == [(2, 1, 1, 1), (1, 1, 1, 1), (1, 1, 0, 0)] and still and gone and back and quiet and same and again
    check("upright", good and first_ == (0, 87) == third and 26 <= second[0] <= 29 and sum(second) == 87 and turned["run"]["faces"] == ["back"] and (turned["run"]["start"], turned["run"]["clockwise"], turned["length"]) == (run["start"], run["clockwise"], 4350),
          f"{found}, wall and floor {first_}, {second}, all below {third}, untouched {still}, undone {back}, not again {gone, quiet}, all else the same {same}, read again {again}")


def less(id, desk_id):
    found = []
    for at in "page", "setup":
        bridge.open("")
        if at == "page":
            bridge.open(desk_id)
            spin(.5)
            click("Place and hardware"), click("Strip and supply")
        else:
            view.rootObject().setProperty("place", "adding")
            A.describe(desk_id)
            tell(leds="720", runs_in="size", chip="50")
            A.go(2)
        spin(.5)
        kept = json.dumps(entries(), sort_keys=True), json.dumps(A.setup.get("feeds", {}), sort_keys=True)
        shot(f"less-{at}")
        both = bool(named("Yes, 15 A")), click("It is less")
        found.append((*both, holds()[0], (json.dumps(entries(), sort_keys=True), json.dumps(A.setup.get("feeds", {}), sort_keys=True)) == kept))
        A.fillNothing()
    before = entries()[desk_id]
    store.put({**before, "watts": 10, "sure": 15})
    full = light.supply(entries()[desk_id]).tells()
    store.put(before)
    check("less", found == [(True, True, "Amperes of the supply in A", True)] * 2 and "can give" not in full and "supply gives" not in full and "15" not in full.replace("you entered 15 A", ""), f"{found}, {full!r}")


def guessed(id, desk_id):
    old = {key: value for key, value in entries()[id].items() if key != "watts"}
    one, two_ = light.supply(old), light.supply({**old, "density": 60})
    bridge.open(id)
    spin(.5)
    view.rootObject().setProperty("asked", id)
    page_ = bridge._feeds(id)["tells"]
    words = "144 LEDs on each metre are counted until you say how many there are"
    check("guessed", "16.4 A" in one.tells() and words in one.tells() and words in page_ and "144" not in two_.tells() and "6.8 A" in two_.tells() and one.may == two_.may == 3000 and "how many LEDs" in light.supply({**old, "plug": False}).asks, f"{one.tells()!r}, {two_.tells()!r}, {one.asks!r}")


def far(id, desk_id):
    device = next(d for d in shown if d.id == desk_id)
    window, field, color = view.rootObject(), "Distance to the wall in mm", "Wall color"
    window.setProperty("place", "adding")
    A.describe(desk_id)
    tell(leds="720", runs_in="size", chip="50", volts="12", amps="5", watts="", plug="no", lies="under", corner="Back right")
    spin(.4)
    none = len(named(field))
    tell(lies="faces")
    spin(.4)
    asked = len(named(field)), A.setup["wall"]
    shot("far-setup")
    A.finish()
    done()
    plain_ = lying(desk_id)
    bridge.open(desk_id)
    spin(.4)
    click("Place and hardware")
    table = view.rootContext().contextProperty("Y")
    on_page = len(named(field)), len(named(color))
    shot("far-page")

    def tables():
        """{light: (color of its wall, what it takes of the picture)} as the service has them, for a picture of 160 x 90 cells."""
        engine = native.Engine([device], {desk_id: desk.places(data()["desk"], [device])[desk_id][1]}, room=room.lifted(data(), [device]))
        placed = ambient.placed(data(), (Monitor(),), 0)
        found = {}
        for _, numbers, one in native.Watching(engine, (0, .1, .3, 1., 0., 0., .5)).arrange(placed, {0: (160, 90)}, {0: (0., 0., 1., 1.)}):
            for k, number in enumerate(numbers):
                weight = np.zeros(160 * 90)
                weight[one.cell[one.first[k]:one.first[k + 1]]] = one.weight[one.first[k]:one.first[k + 1]]
                found[number] = one.back[k].copy(), weight.reshape(90, 160), engine.points[desk_id][number], placed[0][0]
        return found

    def width(one):
        """How wide it looks along the picture, in mm, for one far from its ends."""
        across, x = one[1].sum(0), (np.arange(160) + .5) / 160 * one[3].width
        return math.sqrt((across * x ** 2).sum() - (across * x).sum() ** 2)
    first_ = tables()
    table.setWall("wall", "80", "")
    near = tables()
    table.setWall("wall", "300", "")
    wide = tables()
    table.setWall("wall_color", "#C8A070", "")
    beige = tables()
    kept, steps = lying(desk_id).get("wall"), []
    view.rootObject().setProperty("place", "adding")
    A.describe(desk_id)
    again = A.setup["wall"], A.setup["wallColor"]
    A.fillNothing()
    for _ in range(3):
        bridge.undo()
        steps.append(lying(desk_id).get("wall"))
    behind_ = [n for n, one in first_.items() if one[2][0][1] <= -now()["depth"] / 2 + 1]
    middle = min(behind_, key=lambda n: abs(np.mean([p[0] for p in first_[n][2]])))
    away = math.sqrt(100 ** 2 + (110 + segments.BOARD / 2) ** 2)  # to the picture: 100 mm in front of the back of the desk, 110 above it, as nobody has said where it stands
    by_hand = [.25 * away, math.sqrt((.25 * away) ** 2 + 30 ** 2 - 8 ** 2)]
    # a light of several points sees through several bells side by side
    spread = np.std([p[0] for p in first_[middle][2]])
    seen = [math.sqrt(width(one[middle]) ** 2 - spread ** 2) for one in (first_, wide)]
    same = all((first_[n][1] == near[n][1]).all() and (first_[n][0] == near[n][0]).all() for n in first_)
    others = all((first_[n][1] == wide[n][1]).all() and (beige[n][0] == 1).all() for n in first_ if n not in behind_)
    wanted = [((c / 255 + .055) / 1.055) ** 2.4 for c in (200, 160, 112)]
    tint = all(np.allclose(beige[n][0], wanted, atol=1e-6) for n in behind_)
    bad_ = []
    for wall_ in [9, 0], [math.nan, 0], [80], [80, None], [80, 1 << 24], "x", [80, 1.5]:
        raw = copy.deepcopy(data()["desk"])
        next(e for e in raw["arrangements"][raw["current"]]["devices"] if e["id"] == desk_id)["wall"] = wall_
        clean, trouble = desk.clean(raw)
        bad_ += [] if trouble and clean == data()["desk"] else [wall_]
    check("far", none == 0 and asked == (1, "70") and "wall" not in plain_ and on_page == (1, 1) and len(behind_) >= 26 and same and others and tint and all(abs(a - b) < 1 for a, b in zip(seen, by_hand)) and kept == [300, 0xC8A070]
          and again == ("300", "#C8A070") and steps == [[300, 0xFFFFFF], [80, 0xFFFFFF], None] and not bad_,
          f"below {none}, asked {asked}, on its page {on_page}, {len(behind_)} lights behind see through {[round(at, 1) for at in seen]} mm, by hand {[round(at, 1) for at in by_hand]}, 80 mm same {same}, others same {others}, beige {tint}, {again}, undone {steps}, kept wrongly {bad_}")


class Monitor:
    wide, high, width, height = 597.7, 336.2, 2560, 1440


def keyboard(id, desk_id):
    window, found = view.rootObject(), []
    for reason in QtCore.Qt.TabFocusReason, QtCore.Qt.MouseFocusReason:
        for at in "address", "setup":
            window.setProperty("place", "adding")
            A.open("network")
            if at == "address":
                A.fill("banlanx", "", 0)
            else:
                A.describe(desk_id)
            spin(.5)
            cancel = next(item for item in items(window) if item.property("text") == "Cancel" and item.isVisible())
            cancel.forceActiveFocus(reason)
            spin(.1)
            for kind in QtCore.QEvent.KeyPress, QtCore.QEvent.KeyRelease:
                qt.sendEvent(view, QtGui.QKeyEvent(kind, QtCore.Qt.Key_Return, QtCore.Qt.NoModifier, "\r"))
            spin(.4)
            item = view.activeFocusItem()
            closed = not A.setup and not A.net["form"]
            found.append((closed, bool(item and item.property("visualFocus") and item.isVisible())))
    check("keyboard", found == [(True, True)] * 2 + [(True, False)] * 2, f"closed, and who has the keyboard shows it: {found}")


def longer(id, desk_id):
    table, bench = (view.rootContext().contextProperty(name) for name in "YK")
    bench.select([id], "only")
    table.choosePlace("screen")
    table.setScreen("inset", "0")
    found = []
    for length in "1870", "1890":
        bench.setNumber("length", length)
        spin(.1)
        found.append(table.now["trouble"])
    for _ in range(4):
        bridge.undo()
    check("longer", found[0] == "" and found[1].startswith("The strip is 22.") and "longer" in found[1], f"{found}")


def dropped(id, desk_id):
    view.rootObject().setProperty("place", "adding")
    old = entries()[id]
    A.describe(id)
    tell(chipset="WS2812B", leds="60", lies="screen", screen="27")
    tell(length="1867")
    spin(.3)
    asked = [one["key"] for one in A.setup["feeds"]["odd"]]
    A.finish()
    message = bridge.message
    done()
    message, new = bridge.message or message, entries()[id]
    with_ = light.supply({**new, "watts": 1.58})
    without = light.supply(new)
    white_ = b"\xff" * 336
    red = b"\xff\0\0" * 112
    same = (with_.may, with_.full, with_.fits(white_), with_.draws(red)) == (without.may, without.full, without.fits(white_), without.draws(red))
    shot("dropped")
    check("dropped", old["watts"] == 1.58 and asked == ["watts"] and "watts" not in new and "1.58 W" in message and message.startswith("Saved.") and not bridge._feeds(id)["odd"] and same and without.fits(white_) == 109, f"asked {asked}, {message!r}, may {without.may}, white {without.fits(white_)}, same {same}")


def later(id):
    A.change(id)
    one, before = A.setup, lying(id)
    told = {key: one[key] for key in ("length", "leds", "chip", "chipset", "order", "lies", "corner", "clockwise", "screen")}
    shot("again")
    tell(count="104")
    A.showLast()
    first = bridge.message
    A.finish()
    done()
    after = lying(id)
    check("later", told == {"length": "1866.7", "leds": "60", "chip": "1", "chipset": "WS2812B", "order": "GRB", "lies": "screen", "corner": "Bottom right", "clockwise": "no", "screen": "27"} and one["feeds"]["volts"] == "5" and entries()[id]["length"] == 1733
          and entries()[id]["zone"] == 104 and abs(after["screen"]["inset"] - 16.8) < .1 and {**after["screen"], "inset": 0} == {**before["screen"], "inset": 0} and not A.setup and "Save" in first and bridge.message == "Saved.",
          f"{told}, now {entries()[id]['length']} mm and {after['screen']}, {first!r}, {bridge.message!r}")


def wrong(id):
    good, told, kept = {"length": 1866, "density": 60, "spacing": 10, "volts": 5}, [], json.dumps([*entries().values()], sort_keys=True)
    for key, values in {"length": (None, "a", math.nan, [1], 0, 49, 20001, True), "density": ("a", math.inf, 0, 2001, {}), "spacing": (None, 0, 1001, "1"), "chipset": (1, "WS9999", ["WS2812B"]), "order": ("RGR", 5, "rgb", ["RGB"]),
                        "volts": (None, 9, "5", True, [5]), "amps": (0, 101, "5"), "watts": (0, 101), "plug": ("yes", 1)}.items():
        told += [(key, value) for value in values if not refused(manage.setup, id, **{**good, key: value})]
    drafts = []
    for text in "", "[]", "null", "{", '{"id": 5}', json.dumps({"id": id, "family": "banlanx", "count": "a"}), "[" * 100000:
        ipc.leave(manage.DRAFT, text)
        drafts.append(refused(manage.setup, id, True, **good) != "" and refused(manage.setup, None, True, **good) != "")
    manage.cancel()
    check("refused", not told and all(drafts) and json.dumps([*entries().values()], sort_keys=True) == kept, f"taken: {told}, drafts {drafts}")


def lamp():
    entry = {"id": "wiz:000000000009", "family": "wiz", "address": "127.0.0.1", "port": 38899, "count": 1, "name": "Lamp", "length": 60, "facts": []}
    kept, FAMILIES["wiz"].lights = FAMILIES["wiz"].lights, lambda address, port, **_: [entry]
    A.fill("wiz", "127.0.0.1", 0)
    A.add("127.0.0.1", {})
    done()
    FAMILIES["wiz"].lights = kept
    check("lamp", entry["id"] in entries() and not A.setup and not draft(), bridge.message)


def port():
    """Without a port: what looks.json gets, and what the driver would make of it."""
    free = {"ports": [{"id": "serial:0123456789ab", "name": "Board", "light": "serial:0a1b2c3d4e5f", "numbered": True, "by": "", "busy": False}], "speeds": [115200], "protocols": []}
    catalog.serial = lambda *_, **__: free
    A.open("serial")
    A.ports = free
    before = json.dumps(data(), sort_keys=True)
    A.describeStrip("serial:0123456789ab", "adalight", "115200", "112", "Shelf", False)
    spin()
    described = A.setup.get("name"), A.setup.get("asks"), json.dumps(data(), sort_keys=True) == before
    shot("serial")
    tell(length="1866", chipset="WS2812B", volts="12", amps="5", lies="desk", corner="Front left")
    A.finish()
    clash = wrong_(), json.dumps(data(), sort_keys=True) == before
    tell(volts="5")
    white = A.setup["white"]
    A.finish()
    spin()
    strip = (data().get("lights", {}).get("serial", {}).get("strips") or [{}])[-1]
    lies = lying(strip.get("id"))
    supply = power.Supply(dict(serial.checked(strip)[-1]), strip["count"], power.USB) if strip.get("id") else None
    A.changeStrip(0)
    tell(length="1500")
    A.finish()
    spin()
    again = data()["lights"]["serial"]["strips"][0]
    bridge.undo(), bridge.undo()
    left = (data().get("lights", {}).get("serial", {}).get("strips") or []), lying(strip.get("id"))
    check("serial", described == ("Shelf", ["chipset", "supply", "order"], True) and "destroy" in clash[0] and clash[1] and "43 %" in white and {key: strip.get(key) for key in ("length", "chipset", "volts", "amps", "name")} == {"length": 1866, "chipset": "WS2812B", "volts": 5, "amps": 5, "name": "Shelf"}
          and lies.get("run", {}).get("edge") == "desk" and supply.fits(b"\xff" * 3) == 109 and again == {**strip, "length": 1500} and left == ([], {}), f"{described}, {clash[0]!r}, {strip}, on the desk {bool(lies)}, undone {left}")


FIRST, SECOND, THIRD = (("Behind a monitor", "Name", "Distance to the wall in mm", "Next"), ("LED chip: WS2812B", "Length of the strip in mm", "Next", "Back"),
                        ("Add it", "Show the three colors", "Light the last LED", "Amperes of the supply in A", "Back"))


def page():
    trouble = []
    for size, step in ((size, step) for size in ((1440, 900), (820, 520)) for step in range(3)):
        view.resize(*size)
        A.go(step)
        spin(.6)
        found = faces()
        roles = QtGui.QAccessible
        controls = [face for face in found if face.role() in (roles.Button, roles.EditableText, roles.RadioButton, roles.CheckBox, roles.ComboBox)]
        trouble += [f"no name: {face.role()} at {face.rect()}" for face in controls if not face.text(roles.Name).strip()]
        trouble += [f"{face.text(roles.Name)!r} is cut at {size}" for face in found if face.rect().right() > view.x() + size[0] + 1 and face.rect().width()]
        names = {face.text(roles.Name) for face in controls}
        trouble += [f"{name!r} is missing" for name in ("Cancel", *(FIRST, SECOND, THIRD)[step]) if name not in names]
        shot(f"page-{size[0]}-{step + 1}")
        flick = table()
        flick.setProperty("contentY", max(0, flick.property("contentHeight") - flick.property("height")))
        spin(.3)
        end = next(face for face in faces() if face.text(roles.Name) == ("Next", "Next", "Add it")[step]).rect()
        if not view.y() <= end.top() < end.bottom() <= view.y() + size[1]:
            trouble.append(f"The button to go on is out of sight at {size}: {end}")
    view.resize(1440, 900)
    spin(.3)
    check("page", not trouble, f"{len(controls)} controls, {trouble}")


try:
    view.show()
    view.requestActivate()
    view.resize(1440, 900)
    view.rootObject().setProperty("place", "adding")
    with bridge.store.edit("Millimetres") as start:
        start["desk"]["unit"] = "mm"
    A.open("network")
    spin(1)
    done()
    kept = copy.deepcopy(data())
    try:
        hand()
    except Exception as error:
        check("hand", False, f"{type(error).__name__}: {error}")
    with bridge.store.edit("As it was") as change:
        change.update(kept)
    A.open("network")
    SCREEN.sent.clear()
    strip = first()
    beyond(strip)
    first_ = two(strip)
    ready(first_)
    later(strip)
    earlier(strip, first_)
    kept = entries(), copy.deepcopy(data())
    as_before(strip, first_)
    for name, run in (("upright", upright), ("less", less), ("guessed", guessed), ("far", far), ("keyboard", keyboard), ("longer", longer), ("dropped", dropped)):
        part(name, run, strip, first_)
    for entry in kept[0].values():
        store.put(entry)
    with bridge.store.edit("As it was") as change:
        change.update(kept[1])
    bridge.lamps.ask(do="lights")
    done()
    wrong(strip)
    lamp()
    port()
    view.setSource(QtCore.QUrl())
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Setup check:", f"FAIL ({', '.join(bad)})" if bad else "PASS", flush=True)
os._exit(bool(bad))
