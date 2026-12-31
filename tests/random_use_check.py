#!/usr/bin/env python3
"""A user who does anything, in any order, everywhere but on the pages Desk and Room (these have random_edit_check.py): the real window and the real service with a made-up keyboard and
mousepad, and up to three made-up WLED strips, in a network that has no way out. Linux only.

    python3 tests/random_use_check.py                          the lists of actions that once went wrong, then 2 short runs
    python3 tests/random_use_check.py --runs 20 --actions 80   longer, with the seeds from --from on (without the lists if that is not 1), 2 at once
    python3 tests/random_use_check.py --seed 17 --actions 80   that run again, action by action. With --shrink it looks for the fewest of them that still go wrong
    python3 tests/random_use_check.py --replay list.json ...   the actions of files, as a run prints them. V4_SHOTS=/some/folder saves a picture where it went wrong

It takes one of the controls that the window shows now, as a screen reader gets them, and uses it with real mouse and key events: a click, a drag, text of every kind, Tab, Space, Enter, arrows
and Escape. In between it changes the page, undoes, changes the size of the window, unplugs lights, takes the sound of the computer away and lets another program choose a profile. It leaves out only what would leave the made-up
world: quitting, a minute of a wonder (a window of its own that lies over this one), the system's own windows for files, the problem report (it reads this computer), and what would search over Bluetooth. Links and passwords go to stand-ins.

What must always hold, written before the first run:
  quiet     no complaint of QML or Qt, no exception, no traceback in the log
  saved     looks.json can be read by core/looks.py, nothing in it is wrong, and reading changes nothing
  steps     one action is at most one step of Undo, and nothing changes without one. Each Undo brings back exactly what was before, down to the first, and each Redo what was after
  wire      once a picture stands still each light gets what the window shows for it, within 2 of 255; nothing but its own lighting while the lights are off, and black at a brightness of 0
  apart     where the page of a device says "Changes here stay on this device" nothing that is done there changes what another one shows, and else only those it names
  escape    what opens over the page closes with at most two Escapes (the first may end typing)
  focus     whoever uses a control by keyboard still has the keyboard on something that can be seen, on the same page. What has the keyboard is not outside the window or cut off (WCAG 2.4.3, 2.4.11)
  time      an action needs less than a second of work of the window, as device_page_check.py asks: other programs running beside it count little. What is usual is said
  named     every control has a name and a role (WCAG 4.1.2), is 24 x 24 px or larger (2.5.8; not single lights, whose size is that of the drawing) and lies inside the window, or can be scrolled to
  seen      what gets the keyboard looks different then (2.4.7)
  contrast  text has 4.5:1 against what is behind it, from 24 px or 18.7 px bold on 3:1 (1.4.3), measured on the picture. Not what can't be used now
  says      a list written by hand can also ask whether something can be read
  whole     text that is cut off can be read whole somewhere: in a tip or in what a screen reader gets
"""
import argparse
import faulthandler
import json
import logging
import os
import random
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import smoke_test as smoke
import window_check as wc

HERE, INSIDE = Path(__file__).resolve(), "V4_RANDOM_NET"
KEYBOARD, PAD = "1532:0287", "1532:0c02"
STRIPS = ("Shelf", 60), ("Shelf", 30), ("Window", 144)  # two that call themselves the same, as two of one kind do
SIZES = (820, 520), (1100, 700), (1440, 900), (1920, 1080), (1000, 1000)
WORDS = ("", " ", "0", "-5", "50", "100", "12,5", "999999999", "1e9", "NaN", "0.001", "W" * 300, "W" * 40, "Ice Blue", "ice blue", "next", "off", "پروفایل من", "デスク ライト", "😀👩‍👩‍👧‍👦", "\u202egnp.exe", "<b>x</b><img src=x>",
         "%s {0} \\n", "#12", "#GGGGGG", "00ff00", "Shelf", "3.5 cm", "\ta\tb ", "é" * 41)
LEFT_OUT = re.compile("^(Quit V4 Lighting|Begin the minute|Export|Import|From a picture|Choose a picture.*|Another picture.*|Open folder|Copy report|.*a file.*|Desk|Room|Back to the (desk|room)|Test the keys)$|(SteelSeries|Razer Synapse|MSI)")
LIGHT = re.compile(r" key(, .*)?$|^(Side light|Light)( \d.*)?$")
BLUETOOTH = "banlanx", "elk", "sp6xx"
MOST = 1000  # milliseconds of work for one action
# What once went wrong, as the fewest actions that showed it. A control of a list that is not there any more fails too: then the list needs a new way to it
KNOWN = {
    # The left side said "Changes here stay on this device", while the effect was one with the mousepad's: an id hid the property of the same name
    "who else changes": {"strips": 0, "actions": [["click", "Open BlackWidow V4"], ["click", "One color"], ["says", "Goliathus Extended Chroma", True]]},
    # 9.8 s of work, and 21 s for the second: every little picture of an effect asked anew where all 144 lights lie
    "a long strip": {"strips": 3, "added": 3, "size": [1440, 900], "actions": [["click", "Open Window"], ["click", "On its own"], ["click", "When idle"], ["click", "When you type"]]},
    # The list closed, and nothing showed any more where the keyboard was
    "the keyboard after a list": {"strips": 0, "actions": [["keys", "Profile", 0, ["Space"]], ["key", "Escape"], ["keys", "Profile", 0, ["Return"]], ["key", "Down"], ["key", "Return"],
                                                           ["click", "Open BlackWidow V4"], ["click", "One color"], ["keys", "Color 1", 0, ["Space"]], ["key", "Escape"]]},
    # Return did nothing and said nothing
    "a color that is none": {"strips": 0, "actions": [["click", "Open BlackWidow V4"], ["click", "One color"], ["click", "Color 1"], ["type", "Color as a number", 0, "#12", "Return"], ["says", "Three or six digits", True],
                                                      ["type", "Color as a number", 0, "0F0", "Return"], ["says", "Three or six digits", False]]},
    # The list of its profile said "Off", which is no profile, and one could not see which one it has
    "a profile of its own while the lights are off": {"strips": 0, "actions": [["click", "BlackWidow V4 with the desk"], ["click", "Turn the lights off"], ["click", "Open BlackWidow V4"], ["says", "Synced Rainbow (keyboard)", True]]},
    # "Search again", said the page, and had no such button. "Nothing to do", said a high empty panel beside an empty list
    "nothing connected": {"strips": 0, "without": [0, 1], "actions": [["click", "Add lights"], ["click", "Search again"], ["click", "All gear"], ["click", "Calibration"], ["says", "Nothing is due", False], ["says", "light looks late", False], ["says", "Copy all as text", False]]},
    # The button hid itself for the question, and Tab began at the top of the window again
    "a light removed by keyboard": {"strips": 2, "added": 2, "actions": [["click", "Add lights"], ["keys", "Remove Shelf", 0, ["Return"]], ["keys", "Keep it", 0, ["Return"]], ["keys", "Remove Shelf", 0, ["Return"]], ["keys", "Remove it", 0, ["Return"]], ["wait", 3], ["held"]]},
    # Cancel went away together with what it stood in, and kept the keyboard unseen
    "a form given up by keyboard": {"strips": 0, "actions": [["click", "Add lights"], ["click", "TP-Link Kasa"], ["keys", "Cancel", 0, ["Return"]], ["wait", 1], ["held"]]},
    # The same with a button that is only there as long as something is changed
    "a screen saver as it was, by keyboard": {"strips": 0, "size": [1440, 900], "actions": [["click", "Screen saver"], ["wait", 3], ["click", "Colors Emerald"], ["keys", "As it was", 0, ["Return"]], ["wait", 1], ["held"]]},
    # The card grew, and what had the keyboard in it was pushed out of sight
    "a profile of its own by keyboard": {"strips": 3, "added": 3, "size": [1440, 900], "actions": [["keys", "Window with the desk", 0, ["Return"]], ["wait", 1], ["held"]]},
    # The words about it were cut off, and nothing said the rest
    "a long description": {"strips": 0, "size": [1000, 1000], "actions": [["click", "Open Goliathus Extended Chroma"], ["click", "From the mouse"], ["click", "Embers"]]},
    # The button had a picture that was not there
    "more palettes": {"strips": 0, "actions": [["click", "Open BlackWidow V4"], ["click", "One color"], ["click", "25 more palettes"], ["click", "Fewer palettes"]]},
    # The page was left while a color was to be taken from the window: the next click anywhere was taken for the color, for a button that was gone
    "taking a color and leaving": {"strips": 0, "actions": [["click", "Open BlackWidow V4"], ["click", "Any color"], ["click", "Take from the window"], ["key", "Ctrl+,"], ["click", "Turn the lights off"], ["says", "Click the color", False]]},
    # All of the pictures were made within the click: 1.2 to 2.2 s without an answer
    "ambient light": {"strips": 0, "size": [1440, 900], "actions": [["click", "All profiles, and ready-made ones"], ["click", "Ambient"], ["wait", 2], ["shot", "ambient"]]},
    # A color that is chosen has a white ring, and had the same with the keyboard on it. A note in the top bar only had a line one pixel thicker
    "the keyboard on a chosen color": {"strips": 2, "added": 2, "actions": [["click", "Open Shelf"], ["click", "Magenta on the selected lights"], ["size", 1000, 1000], ["keys", "Magenta on the selected lights", 0, ["Space"]], ["held"], ["shot", "chosen"]]},
    # What a button does lay over the button above it, and only leaving the button took it away (WCAG 1.4.13)
    "a tip over something else": {"strips": 0, "actions": [["click", "All profiles, and ready-made ones"], ["keys", "Favorite", 0, []], ["wait", 1], ["says", "Favorites come first", True], ["key", "Escape"], ["wait", 0.5], ["says", "Favorites come first", False], ["says", "Showing now", True], ["held"],
                                                           ["key", "Escape"], ["wait", 0.5], ["says", "Showing now", False]]},
    # The shaders of twelve small pictures were made within the click: 13 s without a graphics card
    "the screen savers": {"strips": 0, "size": [1440, 900], "actions": [["click", "Screen saver"], ["wait", 20], ["shot", "savers"], ["says", "Moves through your keys", True]]},
    # A strip on the desk was taken for keys, and the fireflies looked for them: the page had errors instead of pictures
    "screen savers without a keyboard": {"strips": 1, "added": 1, "without": [0], "size": [1440, 900], "actions": [["click", "Screen saver"], ["wait", 5]]},
    # No fault: it has its own light then, as after turning them off, and is sent nothing
    "a light that comes while the lights are off": {"strips": 0, "actions": [["plug", 1], ["wait", 3], ["click", "Turn the lights off"], ["wait", 2], ["plug", 1], ["wait", 6]]},
    # No fault, but only here it is certain that a sound was heard before it went
    "the sound goes away": {"strips": 0, "actions": [["click", "Open BlackWidow V4"], ["click", "From sound"], ["click", "Flame Tube"], ["sound"], ["wait", 5], ["sound"], ["wait", 3], ["sound"], ["wait", 3], ["key", "Ctrl+Z"]]},
}


def plain(number):
    return float(number) + 0.  # -0.0 is 0.0


class Strip:
    """WLED, as far as the app talks to it: its answer to /json/info, colors as WLED's "UDP realtime" describes them, and that they end by themselves."""
    def __init__(self, number):
        (self.name, self.count), self.address, self.mac, self.web = STRIPS[number], f"127.{os.getpid() >> 8 & 255}.{os.getpid() & 255}.{11 + number}", f"0a0b0c0d0e0{number}", None
        self.frame, self.at = None, 0.
        self.plug(True)

    def plug(self, on):
        if on == bool(self.web):
            return
        if not on:
            self.web.shutdown(), self.web.server_close(), self.udp.close()
            self.web = self.frame = None
            return
        strip = self

        class Answer(BaseHTTPRequestHandler):
            def do_GET(self):
                text = json.dumps({"ver": "0.15.0", "name": strip.name, "mac": strip.mac, "udpport": 21324, "leds": {"count": strip.count, "maxpwr": 0}, "live": time.monotonic() - strip.at < 3}).encode()
                self.send_response(200), self.send_header("Content-Length", str(len(text))), self.end_headers()
                self.wfile.write(text)

            def log_message(self, *_):
                pass
        self.web, self.udp = ThreadingHTTPServer((self.address, 80), Answer), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind((self.address, 21324))
        threading.Thread(target=self.web.serve_forever, args=(.05,), daemon=True).start()
        threading.Thread(target=self.listen, args=(self.udp,), daemon=True).start()

    def listen(self, udp):
        while True:
            try:
                data = udp.recv(2048)
            except OSError:
                return
            if data[:1] == b"\4":  # DNRGB, from the first light on
                self.frame, self.at = data[4:], time.monotonic()
            elif data[:2] == b"\2\0":
                self.frame, self.at = None, 0.


class Breach(Exception):
    pass


class User:
    def __init__(self, seed, strips=None, added=None, size=None, without=(), called="", goes_on=False, **_):
        """`strips`, how many of them were `added` before, `size` and `without`, the numbers of lights that are not there at first, are drawn from the seed unless a list of actions says them."""
        self.random, self.called = random.Random(seed), called or os.environ["V4_RUN"]
        self.goes_on = goes_on  # for a list that is there for its pictures
        self.lights, self.done, self.used, self.audited, self.waits, self.checked = wc.Bytes(), [], Counter(), set(), [], Counter()
        self.strips = [Strip(n) for n in range(strips if strips is not None else self.random.choice((0, 1, 2, 3)))]
        self.gone, self.came, self.by_key, self.typing, self.fixed = set(), {}, False, False, False
        for number in without:
            self.plug(number)
        os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = "unix:path=/nonexistent"  # no Bluetooth, no logind, no battery of this computer
        os.environ["PULSE_SERVER"], self.player = f"unix:{smoke.TMP / 'pulse'}", None
        wc.display()
        sys.path.insert(0, str(smoke.APP))
        from v4.core import looks
        from v4.devices.network import manage
        from v4.system import setup
        from v4.window import lamps
        from v4.window import settings as page
        self.looks = looks
        for strip in self.strips[:added]:
            manage.add("wled", strip.address)
        setup.run = lambda jobs: (False, "Nobody typed the password.")
        page.QDesktopServices = type("Links", (), {"openUrl": staticmethod(lambda url: True)})
        talk, strips = lamps.Lamps._talk, self.strips

        def careful(lamps_, question, answer):
            if question["do"] == "search":
                talk(lamps_, {"do": "lights"}, answer)
                known = {light["id"] for light in answer.get("lights", ())}
                from v4.devices.network import store
                answer.update(problem="", found=[{"family": "wled", "kind": "WLED", "name": s.name, "address": s.address, "port": 80, "added": store.ident("wled", s.mac) in known} for s in strips if s.web])
            elif question.get("family") in BLUETOOTH:
                answer["error"] = "No answer over Bluetooth. Is it switched on, near this computer and not connected to a phone?"
            else:
                talk(lamps_, question, answer)
        lamps.Lamps._talk = careful
        self.w = wc.Window(tuple(size or self.random.choice(SIZES)))
        sys.excepthook = lambda kind, error, trace: self.w.problems.append(f"{kind.__name__}: {error} at " + "; ".join(f"{Path(f.filename).name}:{f.lineno}" for f in __import__("traceback").extract_tb(trace)[-3:]))
        self.heard = []
        handler = logging.Handler(logging.WARNING)
        handler.emit = lambda record: self.heard.append(record.getMessage())
        logging.getLogger().addHandler(handler)
        w = self.w
        w.spin(30, lambda: w.bridge.frame and w.bridge.frame["ready"] and w.bridge.scene_now and not w.bridge.searching and len(w.bridge._lit()) == 2 + len(self.strips[:added]) - len(self.gone))
        w.spin(1)
        self.states = {self.depth(): self.content()}
        self.first = self.depth()
        self.undone = {}

    # What there is

    def steps(self):
        self.w.bridge.store.waiting()
        return self.w.bridge.store.steps

    def depth(self):
        return len(self.steps()["done"])

    def content(self):
        """All that is saved but what is no part of a step: the count of saves and when a profile was chosen."""
        data = json.loads((smoke.APP / "looks.json").read_text(encoding="utf-8"), parse_float=plain)
        data["revision"] = 0
        data["showing"].pop("at", None)
        return json.dumps(data, sort_keys=True, ensure_ascii=False)

    def popups(self, tips=False):
        """What lies open over the page, without the tips, or only these."""
        over = [i for i in self.w.view.contentItem().childItems() if i.metaObject().className().startswith("QQuickOverlay")]
        return [p for o in over for p in o.childItems() if p.isVisible() and p.parent() and p.parent().inherits("QQuickPopup") and p.parent().inherits("QQuickToolTip") == tips]

    def left(self, item, rect):
        """What can be seen of a rectangle: not what the lists around it cut off."""
        core = self.w.core
        rect = core.QRect(rect).intersected(core.QRect(0, 0, self.w.view.width(), self.w.view.height()))
        while item := item.parentItem():
            if item.clip():
                corner, far = item.mapToScene(core.QPointF()), item.mapToScene(core.QPointF(item.width(), item.height()))
                rect = rect.intersected(core.QRect(corner.toPoint(), far.toPoint()))
        return rect

    def controls(self):
        """[(name, role, rectangle, what is left of it, interface)] of what can be used now, those of an open list only if there is one."""
        roles, found = self.w.gui.QAccessible, []
        usable = roles.Button, roles.CheckBox, roles.RadioButton, roles.Slider, roles.EditableText, roles.Dial, roles.List, roles.ListItem, roles.Graphic
        for name, role, rect, face in self.w.controls():
            state = face.state()
            if role in usable and state.focusable and not state.disabled and face.object():
                found.append((name, role, rect, self.left(face.object(), rect), face))
        return found

    @staticmethod
    def plain(name):
        """The name without what changes: the step behind "Undo", the color behind a swatch."""
        name = re.sub(r"^(Yours|Ready-made), \d+$", r"\1", name)
        return re.sub(r"^((Undo|Do again|Profile|Previous profile|Next profile)\b).*", r"\1", re.sub(r", #[0-9a-f]{6}$", "", name))

    def find(self, name, number):
        same = [one for one in self.controls() if self.plain(one[0]) == name]
        return same[min(number, len(same) - 1)] if same else None

    # Doing it

    def choose(self):
        """One action, drawn from what is there now, as a list that can be done again."""
        r, w = self.random, self.w
        kind = r.random()
        if self.popups() and kind < .2:
            return ["key", "Escape"]
        if kind < .03:
            return ["size", *r.choice(SIZES)]
        if kind < .06:
            return ["plug", r.randrange(2 + len(self.strips))]
        if kind < .065:
            return ["sound"]
        if kind < .075:
            return ["elsewhere", r.choice([look["name"] for look in w.bridge.store.data["looks"]])]
        if kind < .13:
            return ["key", r.choice(("Ctrl+Z", "Ctrl+Z", "Ctrl+Y", "Ctrl+Shift+Z", "Ctrl+Up", "Ctrl+Down", "Ctrl+,", "Ctrl+A", "Ctrl+F"))]
        if kind < .18:
            return ["key", r.choice(("Escape", "Escape", "Tab", "Tab", "Backtab", "Return", "Space", "Delete", "Down", "Up", "Left", "Right", "Home", "End", "PageDown"))]
        if kind < .22:
            return ["wheel", round(r.random(), 2), round(r.random(), 2), r.choice((-480, -120, 120, 480))]
        there = [one for one in self.controls() if one[0] and not LEFT_OUT.search(one[0]) and min(one[3].width(), one[3].height()) >= 8]
        over = self.popups()
        if over:
            inside = [one for one in there if any(p.isAncestorOf(one[4].object()) for p in over)]
            there = inside or there
        if not there:
            return ["key", "Escape"]
        names = [self.plain(one[0]) for one in there]
        kinds = [re.sub(r"\d+", "", name) if " key" not in name else "key" for name in names]  # not mostly keys, on a page with a hundred of them
        at = r.choices(range(len(there)), [1 / (1 + self.used[k]) / Counter(kinds)[k] for k in kinds])[0]
        self.used[kinds[at]] += 1
        name, number, role = names[at], names[:at].count(names[at]), there[at][1]
        roles, how = w.gui.QAccessible, r.random()
        if role == roles.EditableText:
            return ["type", name, number, r.choice(WORDS), r.choice(("Return", "Tab", "Escape", "away", "none"))]
        if role in (roles.Slider, roles.Dial):
            return ["drag", name, number, *(round(r.random(), 2) for _ in range(3))] if how < .6 else ["keys", name, number, r.choices(("Left", "Right", "Up", "Down"), k=r.randint(1, 4))]
        if role in (roles.List, roles.Graphic):
            return ["drag", name, number, *(round(r.random(), 2) for _ in range(3))] if how < .4 else ["click", name, number, round(r.random(), 2), round(r.random(), 2), r.choice(("", "", "Ctrl", "Shift"))]
        if how < .3:
            return ["keys", name, number, [r.choice(("Space", "Return"))]]
        return ["click", name, number, .5, .5, ""] if how < .95 else ["twice", name, number]

    def key(self, name):
        core, parts = self.w.core.Qt, name.split("+")
        held = core.NoModifier
        for part in parts[:-1]:
            held |= getattr(core, part.replace("Ctrl", "Control") + "Modifier")
        self.w.test.keyClick(self.w.view, core.Key_Comma if parts[-1] == "," else getattr(core, "Key_" + parts[-1]), held)

    def do(self, action):
        """Do it. Returns False if what it is about is not there."""
        w, (kind, *more) = self.w, action
        test, core = w.test, w.core
        if kind == "key":
            return self.key(more[0]) or True
        if kind == "size":
            return w.view.resize(*more) or True
        if kind == "elsewhere":
            if self.looks.find(w.bridge.store.data, more[0]):
                subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", more[0]], check=True, stdout=subprocess.DEVNULL)
            return True
        if kind == "plug":
            return self.plug(more[0])
        if kind == "sound":
            return self.sound()
        if kind == "says":  # of a list written by hand: whether this can be read now
            w.spin(.4)
            shown = [str(i.property("text")) for i in wc.texts(w.view.contentItem()) if i.property("text") and i.property("truncated") is not None]  # not what a tip would say
            if any(more[0] in text for text in shown) != more[1]:
                raise Breach("says", f"{more[0]!r} is {'not ' * more[1]}to be read")
            return True
        if kind == "held":  # of a list written by hand: something has the keyboard and shows it
            held = self.focused()
            if not held or w.view.activeFocusItem().property("visualFocus") is False:
                raise Breach("focus", f"{held and held[0]!r} has the keyboard, and nothing shows it")
            return True
        if kind == "wait":
            return w.spin(more[0]) or True
        if kind == "shot":  # of a list written by hand
            return w.spin(.4) or self.shot(more[0]) or True
        if kind == "wheel":
            at = core.QPointF(more[0] * w.view.width(), more[1] * w.view.height())
            w.app.sendEvent(w.view, w.gui.QWheelEvent(at, w.view.mapToGlobal(at), core.QPoint(), core.QPoint(0, more[2]), core.Qt.NoButton, core.Qt.NoModifier, core.Qt.NoScrollPhase, False))
            return True
        more += [0] * (len(more) < 2)
        w.spin(5, lambda: self.find(more[0], more[1])) if self.fixed else None  # this computer has other things to do too
        found = self.find(more[0], more[1])
        if not found:
            return False
        name, role, _, rect, face = found
        if self.fixed and min(rect.width(), rect.height()) < 20:  # a list written by hand scrolls to it
            around = face.object()
            while around and not around.inherits("QQuickFlickable"):
                around = around.parentItem()
            if around:
                most = max(0, around.property("contentHeight") - around.height())
                around.setProperty("contentY", min(most, max(0, face.object().mapToItem(around.property("contentItem"), core.QPointF()).y() - 40)))
                w.spin(.3)
                name, role, _, rect, face = self.find(more[0], more[1])
        if kind == "keys":
            w.view.rootObject().forceActiveFocus()  # what was clicked has it already, and would not hear that it now comes by Tab
            face.object().forceActiveFocus(core.Qt.TabFocusReason)
            w.spin(.05)
            for key in more[2]:
                self.key(key)
            return True
        if min(rect.width(), rect.height()) < 2:
            return False

        def at(x, y=.5):
            return core.QPoint(round(rect.x() + 1 + x * (rect.width() - 3)), round(rect.y() + 1 + y * (rect.height() - 3)))
        if kind == "drag":
            test.mouseMove(w.view, at(more[2]))
            test.mousePress(w.view, core.Qt.LeftButton, core.Qt.NoModifier, at(more[2]))
            for i in range(1, 6):
                test.mouseMove(w.view, at(more[2] + (more[3] - more[2]) * i / 5, .5 + (more[4] - .5) * i / 5))
                w.spin(.02)
            test.mouseRelease(w.view, core.Qt.LeftButton, core.Qt.NoModifier, at(more[3], more[4]))
            return True
        x, y, held = more[2:5] if kind == "click" and more[2:] else (.5, .5, "")
        if kind == "type":
            x = .2
        modifier = {"": core.Qt.NoModifier, "Ctrl": core.Qt.ControlModifier, "Shift": core.Qt.ShiftModifier}[held]
        test.mouseMove(w.view, at(x, y))
        test.mouseClick(w.view, core.Qt.LeftButton, modifier, at(x, y))
        if kind == "twice":
            test.mouseClick(w.view, core.Qt.LeftButton, modifier, at(x, y))
        if kind == "type":
            w.spin(.05)
            self.key("Ctrl+A")
            if more[2]:
                event = w.gui.QInputMethodEvent()
                event.setCommitString(more[2])
                if w.view.activeFocusItem():
                    w.app.sendEvent(w.view.activeFocusItem(), event)
            else:
                self.key("Delete")
            if more[3] == "away":
                test.mouseClick(w.view, core.Qt.LeftButton, core.Qt.NoModifier, core.QPoint(4, w.view.height() - 4))
            elif more[3] != "none":
                self.key(more[3])
        return True

    def plug(self, number):
        """Take a light away, or bring it back."""
        there = number in self.gone
        self.gone ^= {number}
        if number > 1:
            if number - 2 >= len(self.strips):
                return False
            self.strips[number - 2].plug(there)
            return True
        folder = self.lights.folders[("keyboard", "pad")[number]]
        aside = smoke.TMP / f"aside-{number}"
        if there:
            (aside / "gone").unlink(missing_ok=True)
            aside.rename(folder)
            self.came[folder] = len(smoke.reports(folder))
        else:
            (folder / "gone").touch()
            folder.rename(aside)
        return True

    def sound(self):
        """The computer's sound goes away, or comes with a tone that goes on."""
        if self.player:
            self.player.kill(), self.player.wait()
            self.player = None
            return True
        door = smoke.TMP / "pulse"
        door.unlink(missing_ok=True)
        self.player = smoke.spawn("pulseaudio", "-n", "--daemonize=no", "--exit-idle-time=-1", "--load=module-null-sink", "--load=module-sine frequency=220",
                                  f"--load=module-native-protocol-unix socket={door} auth-anonymous=1", stderr=subprocess.DEVNULL)
        if not self.w.spin(10, door.exists):
            raise Breach("check", "no sound server")
        return True

    # What must hold

    def shows(self):
        """{id: what it shows, as far as it is chosen}"""
        bridge, result = self.w.bridge, {}
        for id, (look, _, brightness) in bridge._shown(on=True).items():
            device = bridge.devices[id]
            result[id] = brightness, [{k: v for k, v in layer.items() if k not in ("id", "lights", "label")} | {"on_": [int(n) for n in bridge.covered(layer, device).nonzero()[0]]}
                                      for layer in (look or {"layers": []})["layers"] if bridge.covered(layer, device).any()]
        return result

    def where(self):
        root = self.w.view.rootObject()
        return root.property("place"), self.w.bridge.page.get("id", "")

    def focused(self):
        """(name, what is left of it) of what has the keyboard, or None if nothing that can be used has it."""
        item = self.w.view.activeFocusItem()
        if not item or item == self.w.view.rootObject() or not item.isVisible() or not item.isEnabled():
            return None
        for name, _, rect, face in self.w.controls():
            if face.object() == item:
                return name, self.left(item, rect), rect
        return None

    def act(self, action):
        w, bridge = self.w, self.w.bridge
        before, depth, place, saw = self.content(), self.depth(), self.where(), self.shows()
        claims = [name for name in (t for t, *_ in w.controls()) if name.startswith("Changes here")] if place[1] else []
        over, held = len(self.popups()), w.view.activeFocusItem()
        shown = bool(held and held.property("visualFocus"))
        found = self.find(*action[1:3]) if len(action) > 2 and isinstance(action[2], int) and action[0] not in ("size",) else None
        above = found and found[2].y() < 60 * w.view.width() / max(w.view.width(), 1100) or bool([p for p in self.popups() if p.parent().property("y") == 48])
        started = time.thread_time()
        if not self.do(action):
            return False
        w.app.processEvents()
        worked = 1000 * (time.thread_time() - started) if action[0] in ("key", "click") else 0
        self.waits.append(worked)
        w.spin(.3)
        name = json.dumps(action, ensure_ascii=False)
        self.quiet(name)
        if worked > MOST:
            raise Breach("time", f"{worked:.0f} ms of work for {name}")
        after, now, steps = self.content(), self.depth(), self.steps()
        problems = self.looks.clean(json.loads((smoke.APP / "looks.json").read_text(encoding="utf-8"), parse_float=plain))
        again = dict(problems[0], revision=0, showing={k: v for k, v in problems[0]["showing"].items() if k != "at"})
        if problems[1] or json.dumps(again, sort_keys=True, ensure_ascii=False) != after:
            raise Breach("saved", f"after {name}: {problems[1] or 'reading it changes it'}")
        self.count(action, name, before, after, depth, now, steps)
        # who else changed
        if claims and place == self.where() and not above and action[0] in ("click", "drag", "keys", "twice", "type"):
            sharing = [name for id in saw for name in [bridge.name(id)] if any(name in text for text in claims)] if all(re.search(" also (change|show) ", t) for t in claims) else []
            fresh = self.shows()
            others = [bridge.name(id) for id in saw if id != place[1] and id in fresh and fresh[id] != saw[id] and bridge.name(id) not in sharing and id in bridge._lit()]
            self.checked["apart"] += 1
            told = [int(n) for text in claims for n in re.findall(r"(\d+) other devices", text)]  # more than two are counted
            if others and len(others) > max(told, default=0):
                raise Breach("apart", f"{claims}, and {name} changed {others}")
        # the keyboard
        if len(self.popups()) > over:
            self.by_key = action[0] == "keys" or action[0] == "key" and shown
        elif len(self.popups()) < over and action[0] == "key" and self.by_key and place == self.where():
            held = w.view.activeFocusItem()
            self.checked["back"] += 1
            if not held or held.property("visualFocus") is False:
                raise Breach("focus", f"{name} closed a list that was opened by keyboard, and nothing shows that it has the keyboard now")
        if action[0] == "keys" or action[0] == "key" and action[1] in ("Return", "Space", "Tab", "Backtab", "Delete"):
            held = self.focused()
            if place == self.where() and (action[0] == "keys" or action[1] in ("Tab", "Backtab")):
                self.checked["focus"] += 1
                if not held and w.view.activeFocusItem() is not None and w.view.activeFocusItem() != w.view.rootObject() and w.view.activeFocusItem().isVisible():
                    pass  # such as a list that scrolls
                elif not held:
                    w.spin(.6)
                    if not self.focused():
                        raise Breach("focus", f"nothing has the keyboard after {name}")
                if held and min(held[1].width(), held[1].height()) < min(12, held[2].height()):
                    w.spin(.4)
                    held = self.focused()
                    if held and min(held[1].width(), held[1].height()) < min(12, held[2].height()):
                        raise Breach("focus", f"{held[0]!r} has the keyboard after {name} and can't be seen: {held[2].getRect()} in {w.view.width()}x{w.view.height()}")
        return True

    def quiet(self, name):
        if self.w.problems:
            raise Breach("quiet", f"after {name}: " + "; ".join(dict.fromkeys(self.w.problems))[:500])
        log = smoke.APP / "status.log"
        text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
        if "Traceback" in text:
            raise Breach("quiet", f"after {name}, the log: {text[text.index('Traceback') - 200:][-900:]}")

    def count(self, action, name, before, after, depth, now, steps):
        if action[0] == "elsewhere":  # another process: its step is one like any other
            pass
        more, self.typing = self.typing, action[0] == "type" and action[4] == "none"  # what is still being typed is done with the next action, as a step of its own
        if now > depth + (3 if action[0] == "twice" else 1) + more and action[0] not in ("keys",):
            raise Breach("steps", f"{name} made {now - depth} steps: {[json.loads(s)['text'] for s in steps['done'][depth:]]}")
        if now == depth and before != after:
            last = json.loads(steps["done"][-1]) if steps["done"] else {}
            if not last.get("drag"):
                changed = [key for key in json.loads(after) if json.loads(before).get(key) != json.loads(after)[key]]
                raise Breach("steps", f"{name} changed {changed} without a step to undo")
        if before != after:
            for old in [n for n in self.states if n > now]:
                if not steps["undone"]:
                    del self.states[old]
            if now in self.states and now < depth and self.states[now] != after:
                raise Breach("steps", f"{name} went back to {now} steps, but not to what was there: {self.differ(self.states[now], after)}")
            if now > depth and steps["undone"] and self.states.get(now) not in (None, after):
                raise Breach("steps", f"{name} did a step again, but it gave something else: {self.differ(self.states[now], after)}")
            if now >= depth and not steps["undone"] and now > depth:
                for n in range(depth + 1, now):
                    self.states.pop(n, None)
            self.states[now] = after

    @staticmethod
    def differ(one, other):
        at = next((i for i, (a, b) in enumerate(zip(one, other)) if a != b), 0)
        texts, one, other = (one[max(at - 60, 0):at + 30], other[max(at - 60, 0):at + 30]), json.loads(one), json.loads(other)
        return f"{texts}" if one == other else "; ".join(f"{key}: {json.dumps(one.get(key), ensure_ascii=False)[:150]} / {json.dumps(other.get(key), ensure_ascii=False)[:150]}" for key in one.keys() | other.keys() if one.get(key) != other.get(key))[:600]

    def wire(self, late=False):
        """What the lights get is what the window shows, once it stands still."""
        import numpy as np
        w, bridge = self.w, self.w.bridge
        told = {KEYBOARD: "keyboard", PAD: "pad"}
        strips = {}
        from v4.devices.network import store
        for strip in self.strips:
            strips[store.ident("wled", strip.mac)] = strip

        def shown():
            return (np.clip(bridge.colors[0], 0, 1) * 255).round().astype(int)
        w.spin(.6)
        one = shown()
        w.spin(.4)
        if one.shape != shown().shape or np.abs(one - shown()).max() > 0 or not bridge.frame:
            return
        lit = {id: light for id, light in bridge.frame["lights"].items() if light["state"] == "Lit"}
        w.spin(1.2)  # a light that shows the same is told once a second
        if one.shape != shown().shape or np.abs(one - shown()).max() > 0 or not bridge.frame:
            return
        for id, device in bridge.devices.items():
            if id not in lit and not bridge.off:
                continue
            if id in told:
                if ("keyboard", "pad").index(told[id]) in self.gone:
                    continue
                if bridge.off:
                    folder = self.lights.folders[told[id]]
                    if self.came.get(folder) == len(smoke.reports(folder)):  # plugged in while the lights are off: it has its own light, and was sent nothing
                        continue
                    last = smoke.reports(folder)[-1]
                    if not (last[6:8] == b"\x0f\2" and last[10] == 3) and not w.spin(3, lambda: not bridge.off):
                        last = smoke.reports(self.lights.folders[told[id]])[-1]
                        if not (last[6:8] == b"\x0f\2" and last[10] == 3) and bridge.off:
                            raise Breach("wire", f"the lights are off, and {bridge.name(id)} still gets colors")
                    continue
                frame = self.lights.frame(told[id])
                got = [frame.get((led.row, led.column + (id == KEYBOARD and led.row < 6)), "unread") for led in device.leds]  # its keys are one further right, see device_rows()
            elif id in strips:
                strip = strips[id]
                if bridge.off:
                    if strip.web and strip.frame is not None and not w.spin(3, lambda: strip.frame is None or not bridge.off):
                        raise Breach("wire", f"the lights are off, and {bridge.name(id)} still gets colors")
                    continue
                if not strip.web or strip.frame is None or lit[id].get("power"):  # dimmed, as nobody said what feeds it
                    continue
                got = [tuple(strip.frame[3 * n:3 * n + 3]) for n in range(len(device.leds))]
            else:
                continue
            at = bridge.first[id]
            want = [tuple(int(v) for v in row) for row in one[at:at + len(device.leds)]]
            far = [n for n, (a, b) in enumerate(zip(want, got)) if b != "unread" and max(abs(x - y) for x, y in zip(a, b)) > 2]
            self.checked["wire"] += 1
            if far and not late:  # this computer has other things to do too
                w.spin(2)
                return self.wire(True)
            if far:
                raise Breach("wire", f"{bridge.name(id)}: light {far[0]} of {len(far)} is {want[far[0]]} in the window and gets {got[far[0]]}. State {lit[id]}, brightness {bridge.brightness}")
            if bridge.brightness == 0 and any(any(b) for b in got):
                raise Breach("wire", f"the brightness is 0, and {bridge.name(id)} is lit")

    def escape(self):
        """What is open over the page goes with Escape."""
        over = self.popups()
        if over:
            self.checked["escape"] += 1
            for _ in range(2 * len(over)):
                self.key("Escape")
                self.w.spin(.35)
                if len(self.popups()) < len(over):
                    break
            else:
                raise Breach("escape", f"{over[-1].parent().metaObject().className()} stays open after {2 * len(over)} times Escape")
            item = self.w.view.activeFocusItem()
            if not item or not item.isVisible():
                raise Breach("focus", "nothing has the keyboard after Escape closed what was open")

    def picture(self):
        import numpy as np
        image = self.w.view.grabWindow().convertToFormat(self.w.gui.QImage.Format_RGB888)
        return np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[:, :image.width() * 3].reshape(image.height(), -1, 3).copy()

    def audit(self):
        """What a page looks like and says of itself, once for each page, part of a page, list and size."""
        from PySide6.QtQml import QQmlExpression, qmlContext
        w = self.w
        all_ = self.controls()
        over = self.popups()
        sign = self.where()[0], w.bridge.page.get("kind"), w.view.width(), tuple(sorted({re.sub(r"\d+|: .*|, .*", "", self.plain(n)) for n, *_ in all_ if " key" not in n}))[:40], len(over)
        if sign in self.audited:
            return
        self.audited.add(sign)
        w.test.mouseMove(w.view, w.core.QPoint(2, w.view.height() - 2))  # what the mouse is on looks as if it had the keyboard
        w.spin(.3)  # what fades in
        all_, over, bad = self.controls(), self.popups(), []
        scale = min(1, w.view.width() / 1100, w.view.height() / 700)
        for name, role, rect, left, face in all_:
            if not name:
                bad.append(("named", f"a control without a name at {rect.getRect()}, {face.object().metaObject().className()}"))
            if min(rect.width(), rect.height()) < 23.5 * scale and not LIGHT.search(name):  # a small window shows all of it smaller, and the user chose that
                bad.append(("named", f"{name!r} is {rect.width()}x{rect.height()}"))
            if left.isEmpty() and not self.scrolls(face.object()):
                bad.append(("named", f"{name!r} at {rect.getRect()} can't be seen or scrolled to"))
        seen = self.picture()
        texts = [i for i in wc.texts(w.view.contentItem()) if i.property("truncated") is not None and i.property("text")]
        said = [t for t, *_ in w.controls() if t]
        for item in texts:
            text = str(item.property("text"))
            inked = min(item.width(), item.property("contentWidth"))  # what is beside it lies on something else
            side = {2: 1, 4: .5}.get(QQmlExpression(qmlContext(item), item, "horizontalAlignment + 0").evaluate()[0], 0) * (item.width() - inked)
            corner, far = item.mapToScene(w.core.QPointF(side, 0)), item.mapToScene(w.core.QPointF(side + inked, item.height()))
            rect = self.left(item, w.core.QRect(corner.toPoint(), far.toPoint()))
            if rect.width() < 6 or rect.height() < 8 or over and not any(p.isAncestorOf(item) for p in over):
                continue
            if item.property("truncated") and not any(text in t for t in said) and not self.tipped(item, text):
                bad.append(("whole", f"{text!r} is cut off"))
            if self.shut(item):
                continue
            over_ = [*self.popups(True), *(t.parentItem() for t in texts if t.property("text").startswith("Click the color to take."))]
            if any(not p.isAncestorOf(item) and p.mapRectToScene(p.boundingRect()).toRect().intersects(rect) for p in over_):  # a tip or what says how to take a color lies over it, and goes with Escape
                continue
            ratio = self.contrast(seen, item, rect)
            if ratio and ratio < 4.4:  # what fades, moves or was not drawn yet is looked at again
                w.spin(.6)
                moved = item.mapToScene(w.core.QPointF(side, 0)) - corner
                ratio = self.contrast(self.picture(), item, rect.translated(moved.toPoint()))
            size, strong = (item.property("font").pixelSize() or 15), item.property("font").weight() >= 600
            need = 3 if size >= 24 or strong and size >= 18.7 else 4.5
            if ratio and ratio < need - .1:
                bad.append(("contrast", f"{text[:60]!r} at {rect.getRect()}: {ratio:.2f}, needs {need}"))
        pick = [one for one in all_ if min(one[3].width(), one[3].height()) >= 12 and one[0] and one[4].object().activeFocusOnTab() and not LIGHT.search(one[0])]  # single lights are chosen in a list
        for name, role, rect, left, face in self.random.sample(pick, min(3, len(pick))) if not over else ():
            held, ring = w.view.activeFocusItem(), w.view.activeFocusItem() and w.view.activeFocusItem().property("visualFocus")
            w.view.rootObject().forceActiveFocus()  # one that was clicked has the keyboard already, without a sign of it
            if not face.object() or not face.object().isVisible():  # a name that is being typed: it is done then
                continue
            for pause in (.12, .6):  # where the picture moves and is drawn slowly, it is looked at again
                if not face.object() or not face.object().isVisible():  # it went meanwhile
                    break
                face.object().forceActiveFocus(w.core.Qt.TabFocusReason)
                w.spin(pause)
                with_, rect = self.picture(), next((self.left(face.object(), now) for *_, now, other in w.controls() if other.object() == face.object()), left)
                w.view.rootObject().forceActiveFocus()
                w.spin(pause)
                without = self.picture()
                x, y, right, bottom = max(0, rect.x() - 12), max(0, rect.y() - 12), rect.right() + 13, rect.bottom() + 13  # the ring may be around all of its row
                if with_.shape != without.shape or (abs(with_[y:bottom, x:right].astype(int) - without[y:bottom, x:right]).max(2) > 40).sum() >= 2 * min(24, rect.width()):
                    break
            else:
                bad.append(("seen", f"{name!r} looks the same with the keyboard on it"))
            if held:
                held.forceActiveFocus(w.core.Qt.TabFocusReason if ring else w.core.Qt.OtherFocusReason)
            self.checked["seen"] += 1
        self.checked["audit"] += 1
        if bad:
            fresh = [one for one in dict.fromkeys(bad) if self.ident(one) not in self.reported]
            self.reported |= {self.ident(one) for one in fresh}
            for rule, text in fresh:
                self.note(rule, f"on {self.where()} {w.view.width()}x{w.view.height()}: {text}")

    reported, notes = set(), []

    @staticmethod
    def ident(one):
        return one[0], re.sub(r"\d+", "#", one[1].split(" at ")[0])

    def note(self, rule, text):
        """A fault that does not stop the run."""
        User.notes.append((rule, text))
        print(f"BREACH  {rule:9} {text}", flush=True)
        self.shot(f"{rule}-{len(User.notes)}")

    def shot(self, name):
        self.w.shot(f"{self.called}-{name}")

    def scrolls(self, item):
        while item := item.parentItem():
            if item.inherits("QQuickFlickable"):
                return True
        return False

    def tipped(self, item, text):
        """Whether a tip beside it or around it says all of it."""
        for _ in range(4):
            for child in [item, *item.childItems()]:
                if child.property("wanted") is not None and child.property("text") and text in str(child.property("text")):
                    return True
            item = item.parentItem()
            if not item:
                return False
        return False

    @staticmethod
    def shut(item):
        """Shown faint, as it can't be used now."""
        faint = 1.
        while item:
            if not item.isEnabled():
                return True
            faint *= item.opacity()
            item = item.parentItem()
        return faint < .9

    @staticmethod
    def contrast(seen, item, rect):
        import numpy as np
        part = seen[rect.y():rect.bottom() + 1, rect.x():rect.right() + 1].reshape(-1, 3) / 255.
        if len(part) < 60:
            return None
        linear = np.where(part <= .04045, part / 12.92, ((part + .055) / 1.055) ** 2.4) @ (.2126, .7152, .0722)
        behind = np.median(linear)
        color = item.property("color")
        ink = np.array([color.redF(), color.greenF(), color.blueF()])
        front = np.where(ink <= .04045, ink / 12.92, ((ink + .055) / 1.055) ** 2.4) @ (.2126, .7152, .0722)
        extreme = np.percentile(linear, 99.5) if front > behind else np.percentile(linear, .5)
        found = max(front if color.alphaF() > .98 else extreme, behind) + .05, min(front if color.alphaF() > .98 else extreme, behind) + .05
        return found[0] / found[1]

    def back(self):
        """As many times Undo as there were steps, and Redo again."""
        w = self.w
        self.escape()
        last, now = self.content(), self.depth()
        w.bridge.open("")
        while self.depth() > self.first:
            depth = self.depth()
            w.bridge.undo()
            w.spin(.03)
            if self.depth() != depth - 1:
                raise Breach("steps", f"Undo at {depth} steps leaves {self.depth()}: {w.bridge.message!r}")
            if self.states.get(depth - 1) not in (None, self.content()):
                raise Breach("steps", f"Undo to {depth - 1} steps does not bring back what was: {self.differ(self.states[depth - 1], self.content())}")
        while self.depth() < now:
            w.bridge.redo()
            w.spin(.03)
            if self.states.get(self.depth()) not in (None, self.content()):
                raise Breach("steps", f"Redo to {self.depth()} steps gives something else: {self.differ(self.states[self.depth()], self.content())}")
        if self.content() != last:
            raise Breach("steps", f"all steps done again give something else: {self.differ(last, self.content())}")
        self.checked["undo all"] += 1
        self.quiet("undoing all")

    def run(self, actions=None, count=0):
        """These actions, or as many of its own. Returns the breach that ended it, or None."""
        todo = list(actions or [])
        loud, fixed = os.environ.get("V4_LOUD"), actions is not None
        self.fixed = fixed
        try:
            self.audit()
            for number in range(len(todo) if fixed else count):
                action = todo[number] if fixed else self.choose()
                self.done.append(action)
                if loud:
                    print(f"  {number} {json.dumps(action, ensure_ascii=False)} on {self.where()}", flush=True)
                try:
                    if self.act(action) is False and fixed:
                        if os.environ["V4_RUN"].startswith("known"):
                            raise Breach("check", f"{json.dumps(action, ensure_ascii=False)}: not there")
                        print(f"SKIPPED {json.dumps(action, ensure_ascii=False)}: not there", flush=True)
                except Breach as breach:
                    if not self.goes_on:
                        raise
                    self.note(*breach.args)
                    self.w.problems.clear()
                self.audit()
                if fixed or self.random.random() < .15:
                    if not fixed or number == len(todo) - 1:
                        self.wire()
                if not fixed and self.random.random() < .1:
                    self.escape()
            self.back()
        except Breach as breach:
            self.shot(f"{breach.args[0]}")
            return breach.args
        except Exception as error:  # of this check
            import traceback
            traceback.print_exc()
            return "check", repr(error)
        return None


def one_run():
    """In a process of its own: V4_RUN says what."""
    what, number, count = os.environ["V4_RUN"].split("-")
    replay = json.loads(Path(os.environ["V4_REPLAY"].split(os.pathsep)[int(number)]).read_text()) if what == "replay" else KNOWN[[*KNOWN][int(number)]] if what == "known" else None
    seed = replay.get("seed", 1) if replay else int(number)
    User.reported, User.notes = set(), []
    user = User(**{"seed": seed, **(replay or {})})
    ended = user.run(replay and replay["actions"], int(count))
    if ended:
        print(f"BREACH  {ended[0]:9} {ended[1]}", flush=True)
    faults = [*User.notes, *([ended] if ended else [])]
    waits = sorted(user.waits)
    print(f"{'known ' + repr([*KNOWN][int(number)]) if what == 'known' else 'seed ' + str(seed)}: {len(user.done)} actions, {len(user.strips)} strips, {dict(user.checked)}, "
          f"work of the window for one: {waits[len(waits) // 2] if waits else 0:.0f} ms usually, {waits[-1] if waits else 0:.0f} at most", flush=True)
    if faults:
        print("ACTIONS " + json.dumps({"seed": seed, "actions": user.done}, ensure_ascii=False), flush=True)
    smoke.check("run", not faults, "; ".join(dict.fromkeys(rule for rule, _ in faults)) or "all rules hold")


def again(run, file="", seconds=560):
    """One run, on a bus of its own: (whether all went well, what it said)."""
    os.environ["V4_REPLAY"] = file
    with smoke.sections(__file__, [run], 1) as running:
        for _, process in running:
            try:
                said = process.communicate(timeout=seconds)[0]
            except subprocess.TimeoutExpired:
                return False, "BREACH  check     no end"
            return process.returncode == 0, said


def shrink(seed, count):
    """The fewest actions of a run that still break the same rule."""
    fine, said = again(f"replay-0-{count}", given.replay[0]) if given.replay else again(f"seed-{seed}-{count}")
    print(said)
    if fine:
        return
    whole = json.loads(next(line for line in said.splitlines() if line.startswith("ACTIONS ")).removeprefix("ACTIONS "))
    rule = [line for line in said.splitlines() if line.startswith("BREACH")][-1].split()[1]
    left, size, file = whole["actions"], max(1, len(whole["actions"]) // 2), smoke.HERE / f".random-{os.getpid()}.json"
    try:
        while size:
            at = 0
            while at < len(left):
                less = left[:at] + left[at + size:]
                file.write_text(json.dumps({**whole, "actions": less}, ensure_ascii=False))
                fine, said = again(f"replay-0-{len(less)}", str(file))
                if any(line.startswith("BREACH") and line.split()[1] == rule for line in said.splitlines()):
                    left = less
                    print(f"{len(left)} left", flush=True)
                else:
                    at += size
            size //= 2
    finally:
        file.unlink(missing_ok=True)
    print("SHORTEST " + json.dumps({**whole, "actions": left}, ensure_ascii=False))


def main():
    runs = [f"known-{n}-0" for n in range(len(KNOWN))] if given.seed is None and not given.replay and given.first == 1 else []
    runs += [f"replay-{n}-0" for n in range(len(given.replay))] if given.replay else [f"seed-{given.seed}-{given.actions}"] if given.seed is not None else [f"seed-{n}-{given.actions}" for n in range(given.first, given.first + given.runs)]
    if given.replay:
        os.environ["V4_REPLAY"] = os.pathsep.join(given.replay)
    if given.shrink:
        return shrink(given.seed, given.actions)
    bad = []
    with smoke.sections(__file__, runs, 2) as running:
        for name, process in running:
            try:
                said = process.communicate(timeout=560)[0]
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                said = process.communicate()[0] + "no end\n"
            print(said if process.returncode or given.loud else "\n".join(said.strip().splitlines()[-2:]), flush=True)
            bad += [name] * bool(process.returncode)
    print("Random use check: " + ("FAIL: " + ", ".join(bad) if bad else "PASS"), flush=True)
    return bool(bad)


if __name__ == "__main__":
    if os.environ.get("V4_PRIVATE_BUS"):
        name = sys.argv[1]
        os.environ["V4_RUN"] = name
        signal.signal(signal.SIGALRM, lambda *_: sys.exit("BREACH  check     no result within 540 s"))
        signal.alarm(540)
        faulthandler.dump_traceback_later(550, exit=True)
        setattr(smoke, name, one_run)
        try:
            smoke.section(name)
        except SystemExit as end:
            print(end.code if isinstance(end.code, str) else "", end="", flush=True)
            os._exit(1 if end.code else 0)
    if INSIDE not in os.environ:  # a network with nothing in it but this computer's own address, so nothing real can be reached
        sys.exit(subprocess.run(["unshare", "-rn", "--kill-child", sys.executable, *sys.argv], env={**os.environ, INSIDE: "1", "V4_OUTER_NET": os.environ.get("V4_OUTER_NET") or os.readlink("/proc/self/ns/net")}).returncode)
    if [name for _, name in socket.if_nameindex()] != ["lo"]:
        sys.exit("This is not an empty network of its own, so nothing is started")
    subprocess.run(["ip", "link", "set", "lo", "up"], check=True)
    ask = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ask.add_argument("--runs", type=int, default=2)
    ask.add_argument("--from", type=int, default=1, dest="first")
    ask.add_argument("--actions", type=int, default=30)
    ask.add_argument("--seed", type=int)
    ask.add_argument("--replay", nargs="+", default=[])
    ask.add_argument("--shrink", action="store_true")
    ask.add_argument("--loud", action="store_true", help="say every action")
    given = ask.parse_args()
    if given.loud:
        os.environ["V4_LOUD"] = "1"
    sys.exit(main())
