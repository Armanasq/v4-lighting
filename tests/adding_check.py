#!/usr/bin/env python3
"""Check of the page Add lights against what the made-up devices really get: the real window, the real service and the real drivers, with
devices of tests/families in front of the system's calls. One section at a time.

    /usr/bin/python3 tests/adding_check.py [section ...]    V4_SHOTS=/some/folder also saves screenshots

In every section 1038:1146 and three devices that the user never agrees to are plugged in as well. Every report that a device gets is
kept with its time.

Pass criteria, written before the first run:
consent (in every section, at its end)
  others    1038:1146 and the devices that nobody agreed to got nothing at all
  agreed    what the user tried got something only while its switch was on, and at most 3 s longer, which is handing it back
tried
  silent    opening the page, each device on it and searching again sends nothing
  lights    "Try" lights it, and after 4 s the page asks "Do you see the colors?"
  undo      Undo after that: dark and handed back as the maker's sources say, and no question
  yes       after Yes no question; one Undo takes back only that: still lit, and the question is there again
  no        after No: handed back, the switch is off
  dark      with the lights switched off the page says of none that it is lit, asks nothing, and nothing is sent
  back      switched on again: lit, and the question comes again
  unplug    unplugged: within 8 s, without a search by hand, the page no longer says that it is connected
  replug    plugged in again: lit without a click, as the user had agreed
  reason    while it is away the page gives no reason that is about another device
  anew      the window opened anew, and the service started anew: still lit, and the question is there, as nobody answered it
pairs  (two mats of one model, and two different keyboards of small series with one number, as such makers share numbers)
  named     the page has an entry for each keyboard, by its own name
  own       what "untried" would name each of the two has its own name
  this      "Try Alpha" writes the name of Alpha and lights Alpha, and Zeta gets nothing
  twins     after "Try" for one mat the page says that there are two, or the second mat gets nothing
  asks      if both are lit, the question comes as it does for one
  gone      the device that is open is unplugged and searched again: the switch in the middle is not suddenly that of another device
hub  (a hub that can't say how many lights hang on it, while the mat is lit)
  typed     a number typed before "Try": the hub gets nothing, and the mat is not handed back for it
  asks      "Try" without a number: the page says that the numbers have to be entered, and nothing is sent
  lights    the number typed: lit within 4 s and not after half a minute, and the mat goes on
  wrong     letters, a minus and too many lights: the page says what is allowed, the file and the light stay as they are
  zero      0: dark, handed back, and the page says again that the numbers have to be entered
  undo      Undo: the number before, and lit again
nonsense  (looks.json written by hand, a case each)
  window    no exception in the window, and the page still lists the mat
  service   the service goes on, without a traceback in its log
  switch    a click on "Try" lights the mat all the same
network  (a WLED on this computer that takes a second to answer, through the real helper)
  cancel    "Set it up" and then "Cancel" while it is asked: it is not added, and no color goes to it
  bridge    the same with a bridge: its lights are not offered any more, as nobody could add them then
  other     "Set it up", "Cancel" and the form of a Hue bridge opened: the answer about the WLED does not close or fill that form
  address   192.168.1.300, a name, 8.8.8.8 and nothing: a sentence what is allowed, the form stays with what was typed
  closed    an address where nothing answers: a sentence, the form stays
  add       without Cancel: its setup is there, and no color goes out before that is done; then added and lit, and one more Undo does not take back what the user did before that, or says what it does
  token     a refused address does not cost the token that was pasted
rear  (1038:1146, so that its silence in the other sections says something)
  waits     "untried" by hand with its number and its name, and "rear" as a text: nothing is sent
  control   "rear": true by hand, the one way there is, and not on this page: now this made-up device does get reports. Without the board
            of that laptop it gets none, and then this is not judged
left  (a mouse and a keyboard with QMK's usage and Vial's mark whose numbers are in products/shared.json: owners lost control of such ones)
  alone     both are listed, and "untried" by hand with their numbers and names: nothing is sent, and there is no switch to try them
  says      the page and the devices page say in one sentence that V4 Lighting leaves it alone and why, not that there is no driver yet
inside  (a listed graphics card in made-up files, on a computer without the program for its light)
  listed    the page names the card, says that it is no USB device and that its driver was never tried, and what can happen
  asks      after "Try": "Needs your permission once.", and the button that installs the program, which nobody presses here
"""
import contextlib
import faulthandler
import json
import os
import re
import signal
import subprocess
import sys
import time
import traceback

import families_check as families
import smoke_test as smoke
import window_check as wc
from smoke_test import check

SECTIONS = "tried", "pairs", "hub", "nonsense", "network", "rear", "left", "inside"
MAT, PAD, ALC, KLC, MADE = "1b1c:1b9b", "1b1c:1b3b", "1038:1146", "1038:113a", "feed:0001"  # MADE: a keyboard of a small series, with VIA
HUB = "16d5:1f11"  # one output, and it can't say how many lights hang on it
QUESTION = "Do you see the colors?"


class Desk:
    """What hangs on the computer, and what each got: `agreed` is {name: [[from, to], ...]}, when the user's switch was on, in ns."""
    def __init__(self):
        sys.path.insert(0, str(smoke.APP))  # before a file in families/ loads v4: from this folder it would write its settings here
        source = smoke.HERE / "tests/support/fake_hid.c"
        subprocess.run(["cc", "-Wall", "-Werror", "-shared", "-fPIC", "-o", smoke.TMP / "fake.so", source, "-ldl"], check=True)
        os.environ["LD_PRELOAD"] = str(smoke.TMP / "fake.so")
        self.hid, self.usb, self.entries, self.agreed = smoke.TMP / "hid", smoke.TMP / "sys-usb", {}, {}
        self.hid.mkdir(), self.usb.mkdir(), (smoke.TMP / "away").mkdir()
        own = re.search(r"DESCRIPTOR\[\] = \{(.*?)\};", (smoke.HERE / "v4/native/steelseries.c").read_text(), re.S)[1]
        own = bytes(int(value, 16) for value in re.findall(r"0x([0-9a-fA-F]{1,2})\b", re.sub(r"/\*.*?\*/", "", own, flags=re.S)))
        self.plug("alc", ALC, "SteelSeries ALC", "corsair_mm800", descriptor=own, release="0108")
        self.plug("klc", KLC, "SteelSeries KLC", "corsair_mm800", descriptor=own, release="0113")
        self.plug("pad", PAD, "MM800", like="corsair_mm800"), self.plug("made", MADE, "Never asked", like="via")

    def plug(self, name, number, called, like, **more):
        f, port = families.told(like), len(self.entries) + 1
        entry = self.entries[name] = families.device(self.hid, f, number, name=f"hidraw{70 + port}", **more)
        event = (entry / "device/uevent")
        event.write_text(event.read_text().replace("HID_NAME=Test", f"HID_NAME={called}"))
        part = self.usb / f"1-{port}/1-{port}:1.0"
        report = part / f"0003:{number.upper()}.0001"
        report.mkdir(parents=True)
        for path, text in ((part.parent / "idVendor", number[:4]), (part.parent / "idProduct", number[5:]), (part.parent / "product", called), (part.parent / "bcdDevice", more.get("release", f.RELEASE)),
                           (part / "bInterfaceNumber", f"{f.INTERFACE:02}"), (part / "bInterfaceClass", "03"), (part / "bInterfaceProtocol", "00")):
            path.write_text(text + "\n")
        (report / "report_descriptor").write_bytes(more.get("descriptor", f.DESCRIPTOR))
        self.agreed[name] = []

    def unplug(self, name):
        entry = self.entries[name]
        (entry / "gone").touch()
        self.entries[name] = entry.rename(smoke.TMP / "away" / entry.name)
        port = f"1-{int(entry.name[6:]) - 70}"
        (self.usb / port).rename(smoke.TMP / "away" / port)

    def replug(self, name):
        entry = self.entries[name]
        port = f"1-{int(entry.name[6:]) - 70}"
        (smoke.TMP / "away" / port).rename(self.usb / port)
        (entry / "gone").unlink()
        self.entries[name] = entry.rename(self.hid / entry.name)

    def got(self, name, since=0):
        """[(way, report, when in ns)] of what came after that moment."""
        path, found, at = self.entries[name] / "sent", [], 0
        data = path.read_bytes() if path.exists() else b""
        while at + 17 <= len(data):
            when, size = (int.from_bytes(data[at + 1 + 8 * i:at + 9 + 8 * i], "little") for i in (0, 1))
            found.append((chr(data[at]), data[at + 17:at + 17 + size], when))
            at += 17 + size
        return [one for one in found if one[2] >= since]

    def allow(self, name):
        self.agreed[name].append([time.monotonic_ns(), None])

    def forbid(self, name):
        self.agreed[name][-1][1] = time.monotonic_ns()

    def judge(self):
        never = {name: len(self.got(name)) for name, times in self.agreed.items() if not times}
        check("others", "alc" in never and not any(never.values()), f"reports to those that nobody agreed to: {never}")
        wrong, right = [], {}
        for name, times in self.agreed.items():
            if times:
                all_ = self.got(name)
                outside = [when for *_, when in all_ if not any(begin <= when and (end is None or when <= end + 3e9) for begin, end in times)]
                right[name] = len(all_)
                wrong += [(name, len(outside))] * bool(outside)
        if right:
            check("agreed", not wrong and all(right.values()), f"reports {right}, outside of the agreement {wrong}")


class Page:
    """The window at this page."""
    def __init__(self, desk):
        from v4.devices import catalog, untried
        untried.PROC = smoke.TMP / "away"  # an OpenRGB of whoever runs this is not looked for in this process
        catalog.USB, catalog.HID, real, self.errors = desk.usb, smoke.TMP / "none", (catalog.connected, catalog.places), []
        sys.excepthook = lambda kind, error, trace: self.errors.append(repr(error)) or len(self.errors) < 3 and traceback.print_exception(kind, error, trace)
        self.w, self.desk, self.real, self.catalog = None, desk, real, catalog
        self.begin()

    def begin(self):
        if self.w:  # the old one is only hidden, as closing the last one ends the program
            from v4.window import app
            self.w.view.hide()
            self.w.view, self.w.bridge = app.window()
            self.w.view.resize(1440, 900), self.w.view.show(), self.w.view.requestActivate()
            self.w.spin(1)
        else:
            self.w = wc.Window()
        self.catalog.connected, self.catalog.places = self.real
        self.look()

    def look(self):
        """Search, as the button does, and wait for the service."""
        b = self.w.bridge
        self.w.spin(20, lambda: b.frame and not b.searching)
        b.search()
        self.w.spin(10, lambda: not b.searching)
        self.w.spin(.5)

    def words(self):
        return [text for text, *_ in self.w.controls() if text] + [text for i in wc.texts(self.w.view.contentItem()) if isinstance(text := i.property("text"), str) and text]

    def heard(self, text):
        return any(text in one for one in self.words())

    def one(self, id):
        """What the page knows about a device."""
        return next((one for one in self.w.view.rootContext().contextProperty("A").property("waiting") if one["id"] == id), None)

    def undo(self):
        self.w.click(f"Undo: {self.w.bridge.undoText}")

    def lit(self, name, seconds=8, number=MAT):
        """Whether the window shows it as lit and it gets something."""
        return self.w.spin(seconds, lambda: any(one["state"] == "Lit" for id, one in self.w.bridge._lit().items() if id.partition("#")[0] == number) and self.desk.got(name))

    def text(self):
        """What the middle of the page says, without the list at the left."""
        return self.w.bridge.message, [text for i in wc.texts(self.w.view.contentItem()) if isinstance(text := i.property("text"), str) and text and i.mapToScene(self.w.core.QPointF(0, 0)).x() > 330]

    def quiet(self):
        check("errors", not self.errors, "; ".join(dict.fromkeys(self.errors))[:500] or "no exception in the window")
        self.w.problems = [one for one in self.w.problems if "Traceback" not in one]
        check("messages", not self.w.problems, "; ".join(dict.fromkeys(self.w.problems))[:600] or "none from Qt")


def saved():
    path = smoke.APP / "looks.json"
    return json.loads(path.read_text()) if path.exists() else {}


def tried():
    f, desk = families.told("corsair_mm700"), Desk()
    desk.plug("mat", MAT, "MM700", like="corsair_mm700")
    wc.display()
    p = Page(desk)
    w = p.w
    w.click("Add lights")
    for one in [one["name"] for one in w.view.rootContext().contextProperty("A").property("waiting")]:
        w.click(one)
    w.click("Search again", seconds=1)
    w.click("Network and Bluetooth")
    w.spin(2)
    got = {name: len(desk.got(name)) for name in desk.entries}
    check("silent", not any(got.values()) and not saved().get("lights"), f"{got}, looks.json: {saved().get('lights')}")
    name = p.one(MAT)["name"]
    w.click(name)
    w.shot("tried-before")
    desk.allow("mat")
    w.click("Try " + name)
    lit = p.lit("mat")
    asks = w.spin(7, lambda: p.heard(QUESTION))
    w.shot("tried-asks")
    check("lights", lit and asks and saved()["lights"] == {"untried": {"on": [MAT]}}, f"lit {lit}, asks {asks}, {len(desk.got('mat'))} reports")

    def given_back(since):
        return [one[:2] for one in desk.got("mat", since)][-len(f.CLOSING):] == f.CLOSING
    begin = time.monotonic_ns()
    p.undo()
    desk.forbid("mat")
    back = w.spin(4, lambda: given_back(begin))
    w.spin(3.5)
    still, line = len(desk.got("mat", desk.agreed["mat"][-1][1] + 3_000_000_000)), p.one(MAT)["line"]
    check("undo", back and not still and not p.heard(QUESTION) and line == "Its driver was never tried", f"given back {back}, {still} reports after that, {line!r}")

    desk.allow("mat")
    w.click("Try " + name)
    p.lit("mat"), w.spin(7, lambda: p.heard(QUESTION))
    w.click("Yes")
    w.spin(1)
    gone, seen, line = not p.heard(QUESTION), saved().get("seen"), p.one(MAT)["line"]
    w.shot("tried-yes")
    p.undo()
    again = w.spin(2, lambda: p.heard(QUESTION))
    check("yes", gone and seen == [MAT] and again and p.lit("mat", 1) and not saved().get("seen"), f"no question {gone}, seen {seen}, line {line!r}; after Undo asked again {again}, {saved().get('seen')}")

    begin = time.monotonic_ns()
    w.click("No")
    desk.forbid("mat")
    back = w.spin(4, lambda: given_back(begin))
    w.spin(3.5)
    check("no", back and p.one(MAT)["trying"] is False and saved()["lights"]["untried"]["on"] == [], f"given back {back}, {p.one(MAT)['line']!r}, message {w.bridge.message!r}")

    desk.allow("mat")
    w.click("Try " + name)
    p.lit("mat"), w.spin(7, lambda: p.heard(QUESTION))
    w.click("Turn the lights off")
    desk.forbid("mat")
    w.spin(3)
    off, asks = p.one(MAT), p.heard(QUESTION)
    w.shot("tried-off")
    check("dark", not off["lit"] and "Lit" not in off["line"] and not asks, f"{off['line']!r}, why {off['why']!r}, used {[way['used'] for way in off['ways']]}, asks {asks}")
    desk.allow("mat")
    w.click("Turn the lights on")
    lit = p.lit("mat")
    check("back", lit and w.spin(7, lambda: p.heard(QUESTION)), f"lit {lit}")

    desk.unplug("mat")
    gone = w.spin(8, lambda: p.one(MAT) is None or "connected" not in p.one(MAT)["why"] and "trying" not in p.one(MAT)["line"])
    one = p.one(MAT) or {}
    w.shot("tried-unplugged")
    check("unplug", gone, f"line {one.get('line')!r}, why {one.get('why')!r}")
    check("reason", "MM800" not in one.get("why", ""), f"{one.get('why')!r}")
    desk.replug("mat")
    begin = time.monotonic_ns()
    lit = w.spin(12, lambda: len(desk.got("mat", begin)) > 5)
    check("replug", lit, f"{len(desk.got('mat', begin))} reports")

    p.begin()
    w.click("Add lights")
    w.click(name)
    window = p.lit("mat"), w.spin(7, lambda: p.heard(QUESTION))
    smoke.run("--quit")
    w.spin(2)
    smoke.app("--service")
    begin = time.monotonic_ns()
    lit = w.spin(15, lambda: len(desk.got("mat", begin)) > 5)
    asks = w.spin(7, lambda: p.heard(QUESTION))
    check("anew", all(window) and lit and asks, f"window: lit, asks {window}; service: lit {lit}, asks {asks}, {w.bridge.status['text']!r}")
    desk.judge()
    p.quiet()


def pairs():
    desk = Desk()
    for name in ("mat", "mat2"):
        desk.plug(name, MAT, "MM700", like="corsair_mm700")
    desk.plug("zeta", "feed:0002", "Zeta", like="via"), desk.plug("alpha", "feed:0002", "Alpha", like="via")
    wc.display()
    p = Page(desk)
    w = p.w
    w.click("Add lights")
    names = [one["name"] for one in w.view.rootContext().contextProperty("A").property("waiting")]
    w.shot("pairs")
    check("named", {"Zeta", "Alpha"} <= {*names}, f"{names}")
    own = {c.name: p.catalog.agreed(c) for c in w.bridge.known if c.id == "feed:0002"}
    check("own", own == {name: "feed:0002 " + name for name in ("Alpha", "Zeta")}, f"{own}")
    shown = next(one for one in names if one in ("Zeta", "Alpha"))
    w.click(shown)
    desk.allow(shown.lower())
    w.click("Try " + shown)
    w.spin(25, lambda: desk.got("zeta") or desk.got("alpha"))  # several drivers may have to be built first
    w.spin(3)
    on, got = saved()["lights"]["untried"]["on"], {name: len(desk.got(name)) for name in ("zeta", "alpha")}
    w.shot("pairs-named")
    check("this", on == ["feed:0002 " + shown] and got[shown.lower()] and sum(map(bool, got.values())) == 1, f"tried {shown}: {on}, reports {got}, lit {[*w.bridge._lit()]}")
    w.click("Try " + shown)
    desk.forbid(shown.lower())
    w.click("MM700")
    desk.allow("mat")
    before = {*p.words()}
    w.click("Try MM700")
    lit, asks = p.lit("mat"), w.spin(8, lambda: p.heard(QUESTION))
    w.shot("pairs-twins")
    second, says = len(desk.got("mat2")), [text for text in p.words() if text not in before]
    listed = [one["name"] for one in w.view.rootContext().contextProperty("A").property("waiting") if one["id"].partition("#")[0] == MAT]
    told = len(listed) > 1 or [text for text in p.words() if re.search(r"\b(two|both)\b", text.lower())]
    check("twins", lit and (not second or told), f"second mat {second} reports, listed as {listed}, new on the page {says[:6]}")
    check("asks", asks, f"{[*w.bridge._lit().values()][:1]}")
    if any(re.search(r"\b(two|both)\b", text.lower()) for text in before):  # said before the switch was moved, so moving it was the agreement for both
        desk.agreed["mat2"] = [[*desk.agreed["mat"][0]]]
    desk.unplug("mat"), desk.unplug("mat2")
    w.spin(1)
    w.spin(20, lambda: "Search again" in p.words())  # it says "Searching" while the window looks by itself, as it does once something is unplugged
    w.click("Search again", seconds=2)
    switches = [text for text, *_ in w.controls() if text.startswith(("Try ", "Light "))]
    w.shot("pairs-gone")
    check("gone", not [one for one in switches if "MM700" not in one], f"in the middle now: {switches}")
    desk.judge()
    p.quiet()


def hub():
    f, desk = families.told("nollie@1"), Desk()
    desk.plug("mat", MAT, "MM700", like="corsair_mm700")
    desk.plug("hub", HUB, "Nollie", like="nollie@1")
    closing = families.told("corsair_mm700").CLOSING
    wc.display()
    p = Page(desk)
    w = p.w

    def count():
        return saved().get("lights", {}).get("hid", {}).get("outputs", {}).get(HUB)
    w.click("Add lights")
    w.click("MM700")
    desk.allow("mat")
    w.click("Try MM700")
    p.lit("mat")
    name = p.one(HUB)["name"]
    w.click(name)
    begin = time.monotonic_ns()
    w.write("Output 1 in lights", "30")
    w.spin(3)
    ended = sum(one[:2] == closing[-1] for one in desk.got("mat", begin))
    check("typed", count() == [30] and not desk.got("hub") and not ended, f"{count()}, hub {len(desk.got('hub'))}, the mat was handed back {ended} times")
    p.undo()
    empty = count()
    desk.allow("hub")
    w.click("Try " + name)
    asks = w.spin(6, lambda: p.heard("Enter how many lights"))
    w.spin(4)
    stays, one = p.heard("Enter how many lights"), p.one(HUB)
    w.shot("hub-asks")
    check("asks", asks and stays and not desk.got("hub"), f"numbers {empty}, says {asks}, still {stays}, line {one['line']!r}, why {one['why']!r}, status {w.bridge.status['text']!r}")

    begin = time.monotonic_ns()
    w.write("Output 1 in lights", "30")
    lit = p.lit("hub", 4, HUB)
    took = (time.monotonic_ns() - begin) / 1e9
    ended = sum(one[:2] == closing[-1] for one in desk.got("mat", begin))
    w.shot("hub-lit")
    check("lights", lit and not ended, f"lit {lit} after {took:.1f} s, the mat was handed back {ended} times")
    says, most = {}, p.one(HUB)["most"]
    for text in ("abc", "-5", str(most + 1)):
        w.write("Output 1 in lights", text)
        says[text] = p.text()[0]
        w.bridge.say("")
    check("wrong", count() == [30] and all(f"0 to {most}" in said for said in says.values()) and p.lit("hub", 1, HUB), f"{count()}, {says}")
    begin = time.monotonic_ns()
    w.write("Output 1 in lights", "0")
    dark = w.spin(6, lambda: not any(id == HUB for id in w.bridge._lit()))
    asks = w.spin(4, lambda: p.heard("Enter how many lights"))
    black = [one[:2] for one in desk.got("hub", begin)][-len(f.CLOSING):][-1:] == f.CLOSING[-1:]
    check("zero", dark and asks and black, f"numbers {count()}, dark {dark}, handed back {black}, says {asks}, why {p.one(HUB)['why']!r}")
    p.undo()
    check("undo", count() == [30] and p.lit("hub", 6, HUB), f"{count()}")
    desk.judge()
    p.quiet()


NONSENSE = {
    "lights a list": {"lights": []}, "lights a number": {"lights": 5}, "lights a text": {"lights": "all"}, "lights null": {"lights": None},
    "untried a list": {"lights": {"untried": [MAT]}}, "untried a number": {"lights": {"untried": 5}}, "on a text": {"lights": {"untried": {"on": MAT}}},
    "on mixed": {"lights": {"untried": {"on": [5, None, [1], {"a": 1}, ALC, ALC + " SteelSeries ALC", "x" * 9999, ""]}}}, "on an object": {"lights": {"untried": {"on": {MAT: True}}}},
    "hid a list": {"lights": {"hid": []}}, "hid a number": {"lights": {"hid": 5}}, "outputs a number": {"lights": {"hid": {"outputs": 5}}},
    "output a number": {"lights": {"hid": {"outputs": {HUB: 5}}}}, "output texts": {"lights": {"hid": {"outputs": {HUB: ["a", None]}}}}, "output huge": {"lights": {"hid": {"outputs": {HUB: [1e9, True, -1]}}}},
    "steelseries a number": {"lights": {"steelseries": 5}}, "rear a text": {"lights": {"steelseries": {"rear": "yes"}}}, "rear a number": {"lights": {"steelseries": {"rear": 1}}},
    "serial a number": {"lights": {"serial": 5}}, "strips of numbers": {"lights": {"serial": {"strips": [5, {}]}}},
    "seen a number": {"seen": 5}, "seen a text": {"seen": MAT}, "seen mixed": {"seen": [5, [1], {"a": 1}, None]},
}


def nonsense():
    desk = Desk()
    desk.plug("mat", MAT, "MM700", like="corsair_mm700")
    desk.plug("hub", HUB, "Nollie", like="nollie@1")
    wc.display()
    p = Page(desk)
    w = p.w
    w.bridge.setBrightness(90, "")
    w.spin(1)
    plain = saved()
    log = smoke.APP / "status.log"
    wrong = {"window": {}, "service": {}, "switch": {}}
    w.click("Add lights")
    for case, change in NONSENSE.items():
        (smoke.APP / "looks.json").write_text(json.dumps({**plain, "lights": {}, "seen": [], **change, "revision": saved().get("revision", 0) + 1}))
        w.spin(1.5)
        if p.errors or not p.one(MAT):
            wrong["window"][case] = p.errors[0] if p.errors else "the mat is not listed"
        p.errors.clear()
        begin = time.monotonic_ns()
        desk.allow("mat")
        try:
            w.click("MM700")
            w.click("Try MM700")
            if not w.spin(5, lambda: len(desk.got("mat", begin)) > 3):
                wrong["switch"][case] = p.errors[0] if p.errors else f"not lit, {w.bridge.message!r}, {json.dumps(saved().get('lights'))[:80]}"
        except LookupError as error:
            wrong["switch"][case] = str(error)[:60]
        p.errors.clear()
        begin = time.monotonic_ns()
        desk.forbid("mat")
        (smoke.APP / "looks.json").write_text(json.dumps({**plain, "lights": {}, "revision": saved().get("revision", 0) + 1}))
        w.spin(1)
        told = log.read_text() if log.exists() else ""
        if "Traceback" in told or not w.bridge.frame:
            wrong["service"][case] = (told.strip() or "no picture any more")[-150:]
            log.write_text("")
    for what, cases in wrong.items():
        check(what, not cases, f"{len(NONSENSE)} files, wrong {len(cases)}: {cases}")
    desk.judge()
    p.quiet()


def network():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import socket
    import threading
    desk, udp, got, asked = Desk(), socket.socket(socket.AF_INET, socket.SOCK_DGRAM), [], []
    udp.bind(("127.0.0.1", 0))

    class Wled(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(time.monotonic())
            time.sleep(.8)
            body = json.dumps({"mac": "020000000001", "ver": "0.15.1", "name": "Shelf", "udpport": udp.getsockname()[1], "live": True, "leds": {"count": 30}}).encode()
            self.send_response(200), self.send_header("Content-Type", "application/json"), self.send_header("Content-Length", str(len(body))), self.end_headers()
            with contextlib.suppress(OSError):  # nobody waits for it any more
                self.wfile.write(body)

        def log_message(self, *_):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Wled)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def listen():
        while True:
            got.append((time.monotonic(), udp.recv(2048)))
    threading.Thread(target=listen, daemon=True).start()
    wc.display()
    p = Page(desk)
    w, port = p.w, server.server_port
    adding = w.view.rootContext().contextProperty("A")
    w.bridge.setBrightness(90, "")
    w.click("Add lights")
    w.click("Network and Bluetooth", seconds=1)
    w.spin(5, lambda: w.bridge.lamps.families)

    def files():
        return [entry["id"] for path in smoke.TMP.rglob("network.json") for entry in json.loads(path.read_text()).get("lights", [])]
    adding.fill("wled", "127.0.0.1", port)  # as the button beside a light that the search has found
    w.spin(.3)
    w.click("Set it up")
    w.spin(3, lambda: asked)
    w.click("Cancel")
    w.shot("network-cancelled")
    w.spin(9)
    w.shot("network-after")
    check("cancel", not w.bridge.lamps.known and not got, f"asked {len(asked)} times, added {len(w.bridge.lamps.known)}, {len(got)} packets with colors, the window says {w.bridge.message!r}")
    for id in [*w.bridge.lamps.known]:
        adding.remove(id)
        w.spin(12, lambda: not w.bridge.lamps.known and not adding.property("net")["busy"])

    adding.fill("wled", "127.0.0.1", port)
    w.spin(.3)
    asked.clear()
    w.click("Set it up")
    w.spin(3, lambda: asked)
    w.click("Cancel")
    adding.fill("hue", "", 0)
    w.spin(9)
    form = adding.property("net")["form"]
    check("other", form.get("family") == "hue", f"the form is now {form.get('family')!r}, the window says {w.bridge.message!r}")
    for id in [*w.bridge.lamps.known]:
        adding.remove(id)
        w.spin(12, lambda: not w.bridge.lamps.known and not adding.property("net")["busy"])

    talk = w.bridge.lamps._talk

    def bridge(question, answer):
        talk({"do": "lights"}, answer)
        time.sleep(1)
        answer.update(choose=[{"id": "hue:1", "name": "Ceiling", "added": False}])
    w.bridge.lamps._talk = bridge
    adding.fillNothing()
    adding.fill("hue", "127.0.0.1", port)
    w.spin(.3)
    w.click("I have pressed the button")
    w.click("Cancel")
    w.spin(5, lambda: not adding.property("net")["busy"])
    w.spin(.3)
    w.shot("network-bridge")
    offers = p.heard("Which of its lights?")
    if offers:
        w.click("Add Ceiling"), w.click("Add the chosen ones")
    w.bridge.lamps._talk = talk
    check("bridge", not offers and not p.errors, f"offered {offers}, choosing one: {p.errors}")
    p.errors.clear()
    adding.busy = ""
    adding.fillNothing()

    says = {}
    for text in ("192.168.1.300", "wled.local", "8.8.8.8", ""):
        adding.fillNothing()
        adding.fill("wled", "", 0)
        w.spin(.3)
        w.bridge.say("")
        w.write("Address", text) if text else None
        w.click("Set it up")
        w.spin(5, lambda: w.bridge.message)
        shown = next((face.text(w.gui.QAccessible.Value) for name, _, _, face in w.controls() if name.startswith("Address")), None)
        says[text] = w.bridge.message, adding.property("net")["form"].get("family"), shown
    w.shot("network-wrong")
    check("address", all("address" in said and form == "wled" and shown == text for text, (said, form, shown) in says.items()), f"{says}")
    free = socket.socket()
    free.bind(("127.0.0.1", 0))
    adding.fill("wled", "127.0.0.1", free.getsockname()[1])
    w.spin(.3)
    w.bridge.say("")
    w.click("Set it up")
    w.spin(8, lambda: w.bridge.message)
    check("closed", "reached" in w.bridge.message and adding.property("net")["form"].get("family") == "wled", f"{w.bridge.message!r}")

    adding.fill("homeassistant", "", 0)
    w.spin(.3)
    w.write("Token", "abc")
    w.write("Address", "192.168.1.300")
    w.click("Show its lights")
    w.spin(5, lambda: "address" in w.bridge.message)
    token = next((len(face.text(w.gui.QAccessible.Value)) for name, _, _, face in w.controls() if name.startswith("Token")), None)
    check("token", token == 3, f"{w.bridge.message!r}, {token} letters are left of 3")

    adding.fill("wled", "127.0.0.1", port)
    w.spin(.3)
    w.click("Set it up")
    w.spin(9, lambda: adding.property("setup"))
    w.spin(1)
    early = bool(w.bridge.lamps.known or got)  # as it is now: both go on
    w.describe("50")
    w.spin(9, lambda: w.bridge.lamps.known)
    lit = w.spin(12, lambda: got)
    text = w.bridge.undoText
    p.undo()
    w.spin(1)
    check("add", not early and lit and (w.bridge.brightness == 90 or "Brightness" in text), f"early {early}, lit {lit}, added {len(w.bridge.lamps.known)}, {len(got)} packets; Undo was {text!r}, brightness {w.bridge.brightness}")
    free.close()
    desk.judge()
    p.quiet()


def rear():
    desk = Desk()
    wc.display()
    p = Page(desk)
    p.w.bridge.setBrightness(90, "")
    p.w.spin(1)
    plain = saved()

    def write(lights):
        (smoke.APP / "looks.json").write_text(json.dumps({**plain, "lights": lights, "revision": saved()["revision"] + 1}))
    write({"untried": {"on": [ALC, ALC + " SteelSeries ALC"]}, "steelseries": {"rear": "true"}})
    p.w.spin(8)
    p.w.click("Add lights")
    p.w.click(p.one(ALC)["name"])
    p.w.shot("rear")
    switches = [text for text, *_ in p.w.controls() if text.startswith(("Try ", "Light "))]
    check("waits", not desk.got("alc") and not switches, f"{len(desk.got('alc'))} reports, switches {switches}, {p.one(ALC)['line']!r}, {p.one(ALC)['why']!r}")
    desk.judge()
    write({"steelseries": {"rear": True}})
    p.w.spin(15, lambda: desk.got("alc"))
    from v4.devices.backends import steelseries
    board = steelseries.BOARD.read_text().strip() if steelseries.BOARD.exists() else ""
    if board in steelseries.BOARDS:
        check("control", desk.got("alc"), f"{len(desk.got('alc'))} reports")
    p.quiet()


def left():
    desk = Desk()
    boards = {"mouse": ("03f0:0f8f", "Pulsefire Haste", "hyperx-surge"), "board": ("258a:0059", "RK61 Board", "vialrgb")}
    for name, (number, called, like) in boards.items():
        desk.plug(name, number, called, like=like)
    wc.display()
    p = Page(desk)
    p.w.bridge.setBrightness(90, "")
    p.w.spin(8, lambda: "revision" in saved())
    lights = {"untried": {"on": [one for number, called, _ in boards.values() for one in (number, f"{number} {called}")]}}
    (smoke.APP / "looks.json").write_text(json.dumps({**saved(), "lights": lights, "revision": saved()["revision"] + 1}))
    p.w.spin(8)
    p.w.click("Add lights")
    switches, said = [], []
    for name, (number, called, _) in boards.items():
        p.w.click(p.one(number)["name"])
        p.w.shot("left-" + name)
        switches += [text for text, *_ in p.w.controls() if text.startswith(("Try ", "Light "))]
        said.append((p.one(number)["why"], p.one(number)["line"], p.heard("leaves it alone: "), p.heard("driver for it yet") or p.heard("light it yet"), p.w.bridge._why_not(number)))
    check("alone", not any(desk.got(name) for name in boards) and not switches, f"{[len(desk.got(name)) for name in boards]} reports, switches {switches}")
    check("says", all(why.startswith("V4 Lighting leaves it alone: ") and why == again and why.count(". ") == 0 and line == "Stays off" and shown and not yet
                      for why, line, shown, yet, again in said), said)
    desk.judge()
    p.quiet()


def inside():
    cards = smoke.TMP / "cards"
    card = cards / "0000:01:00.0"
    card.mkdir(parents=True)
    for name, number in {"vendor": "10de", "device": "1c81", "subsystem_vendor": "1043", "subsystem_device": "85d8"}.items():
        (card / name).write_text(f"0x{number}\n")
    os.environ["V4_PCI"] = str(cards)  # for this process and the service
    desk, id = Desk(), "1043:85d8"
    wc.display()
    p = Page(desk)
    p.w.click("Add lights")
    p.w.click(p.one(id)["name"])
    p.w.spin(1)
    p.w.shot("inside")
    one = p.one(id)
    check("listed", one["about"] == "Graphics card" and one["line"] == "Its driver was never tried" and p.heard("Nobody here has this card") and not one["fix"], one)
    p.w.click(next(text for text, *_ in p.w.controls() if text.startswith("Try ")))
    p.w.spin(12, lambda: p.one(id)["fix"])
    p.w.shot("inside-asks")
    one = p.one(id)
    check("asks", one["fix"] == "bus" and one["why"] == "Needs your permission once." and p.heard("Allow access"), one)
    desk.judge()
    p.quiet()


def main(names):
    begun, failed = time.monotonic(), []
    with smoke.sections(__file__, names or SECTIONS, 1) as running:
        for name, process in running:
            said = process.communicate(timeout=300)[0]
            print(f"{name}\n{said}" + (f"ended with {process.returncode}" if process.returncode else ""), flush=True)
            if process.returncode:
                failed.append(name)
    print(f"{time.monotonic() - begun:.0f} s:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    return bool(failed)


if __name__ == "__main__":
    if not os.environ.get("V4_PRIVATE_BUS"):  # never on the user's own bus
        sys.exit(main(sys.argv[1:]))
    signal.signal(signal.SIGALRM, lambda *_: sys.exit("FAIL  no result within 240 s"))
    signal.alarm(240)
    faulthandler.dump_traceback_later(250, exit=True)
    setattr(smoke, sys.argv[1], globals()[sys.argv[1]])
    try:
        smoke.section(sys.argv[1])
    except SystemExit as end:
        print(end.code if isinstance(end.code, str) else "", end="", flush=True)
        os._exit(1 if end.code else 0)
