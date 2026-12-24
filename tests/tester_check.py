#!/usr/bin/env python3
"""Check of the keyboard simulator and key tester (v4/ui/pages/tester.py, v4/ui/simulator.py), in three sections that run at the same time.

    /usr/bin/python3 tests/tester_check.py          V4_SHOTS=/some/folder also saves screenshots

It uses the real window, service and driver with real X key and mouse events (XTEST, as xdotool does) on private
displays, and simulated devices. It does not show that a worn switch or a dead LED is found on real hardware, and it
does not run on Windows. Needs what the window section of smoke_test.py needs, plus libXtst, xmodmap, xinput and cc.

Pass criteria, written before the first run. The key names come from the X server's own key map, not from this repo:
keys
  sources   all 104 key codes, tapped for 15 ms one after another: exact events and 5 ms polling both report
            every press and release, in order, at the position with the server's name for that code
  each      on the page, each of the 103 testable codes lights its own key and no other while down, then stays
            marked; the count ends at "103 of 103"; code 134, which is no key of this keyboard, changes nothing
  rollover  6 keys held: 6 down now; 3 let go: 3 down now, still 6 at most
  chatter   back 8 ms after release: chatter, with the gap the test itself measured (+-2 ms); after 60 ms: none
  stuck     a key held past the limit is named as stuck, not before, and no longer once it is up
  repeat    a key held for 1 s (the server repeats it) is 1 press, held for 1 s +-50 ms
  controls  Tab, Space, Enter, Alt and arrows change no page, button or focus; a click on a tab leaves
  privacy   keys typed while another window has the focus are not counted, and the page says it is paused
  wayland   with a Wayland session the page still counts presses in its own window, without repeats
  closed    opening the page 80 times leaves no connection behind (this X server allows 64)
  others    with a second keyboard on the X server that has this one's name: its H counts, the other one's does not
            and is named; without it every key counts and the page says so
lights
  channel   10,000 presses from another process, read while they come and only afterwards: all, in order
  bounded   40,000 unread presses: no wait, no growth, the newest 16,384 arrive
  garbage   random bytes over all of it, 200 times: no error, only real keys and points on the desk, and the next
            press arrives; a point outside the desk is never sent
  ring      a click on H, F5 or Num 5: the first lit frame of the real service is brightest at that key
  desk      a click on the mousepad below Space arrives as the desk point that scene.py's sizes give by hand
            (+-3 mm), and the light starts at a key of the bottom row
  drag      a sweep from Q to P in two mouse events presses all ten keys once, in order
  silent    clicks, sweeps and demos send no key event to the system
  demos     typing spells its sentence, the wave goes left to right, 20 per second is 20 +-10%
  walk      for 8x23 and 6x22 LEDs: one LED at a time, every LED once, the mousepad last
  led       red at 50% brightness and with the lights released: FF0000 everywhere, then the style is back
  unknown   there are 74 (8 x 23 - 110): two runs of 9, asked as one question each, then 56 one by one. In the bytes at
            the keyboard a run is 6.0 to 6.8 in this order, never two at a time, and a single light is alone. Answer,
            Back, Skip, Stop and a double click do what they say; a run that is somewhere else joins the second
            part; file and text hold the answers; a new page goes on where it stopped; a damaged file starts empty
  killed    the window is killed (SIGKILL) during the LED test: over within 1.5 s; during a demo: no press more
large and keys
  fits      at 96 and 192 dpi nothing on the page or the Water Drop page is cut off, in every state
"""
import ctypes, ctypes.util, json, os, random, re, shutil, signal, subprocess, sys, tempfile, time
from pathlib import Path

import smoke_test as smoke
from smoke_test import check, wait

SECTIONS = ("keys", "lights", "large")

# What gui.py and service.py need, applied to a private copy while they don't have it. Remove after merging.
HOOKS = {"ui/window.py": [
    ("        self.graph = self.info = self.fix = self.working = None\n",
     "        self.graph = self.info = self.fix = self.working = self.tester = None\n"),
    ('''        tab("off", "Release lights", lambda: self.choose("off")).pack(side="bottom", fill="x", pady=(0, px(4)))
''', '''        tab("off", "Release lights", lambda: self.choose("off")).pack(side="bottom", fill="x", pady=(0, px(4)))
        tab("tester", "Key tester", lambda: self.page == "tester" or self.show("tester")).pack(
            side="bottom", fill="x", pady=(0, px(4)))
'''),
    ('''        from .pages.devices import Devices  # here, because it uses the colors above
        self.devices = Devices(self)
        self.build()
''', '''        from .pages.devices import Devices  # here, because they use the colors above
        from .simulator import Simulator
        self.devices = Devices(self)
        self.build()
        self.simulator = Simulator(self)
'''),
    ('''        if page not in ("settings", "devices"):
            self.shown = page
''', '''        if page not in ("settings", "devices", "tester"):
            self.shown = page
'''),
    ("        self.graph = self.info = None\n",
     "        self.graph = self.info = self.tester = None\n"),
    ('''            "settings": ("Settings", "These apply to every style."),
''', '''            "settings": ("Settings", "These apply to every style."),
            "tester": ("Key tester", "Press the real keys and watch them light up. While this page is open they don't work this window."),
'''),
    ('''            self.devices.page()
        elif page != "off":
''', '''            self.devices.page()
        elif page == "tester":
            from .pages.tester import Page
            self.tester = Page(self)
        elif page != "off":
'''),
    ('''        self.speed(card, p, "Ripple speed", "seconds to cross", 30)
''', '''        self.speed(card, p, "Ripple speed", "seconds to cross", 30)
        self.simulator.controls(card)
'''),
    ('''        self.preview.config(cursor="hand2" if active else "")
''', '''        self.preview.config(cursor="hand2" if active or self.page == "drop" else "")
'''),
    ('''    def paint(self, place, value):
        if self.painted.get(place) == value:
''', '''    def paint(self, place, value):
        if self.tester:
            value = self.tester.color(place, value)
        if self.painted.get(place, -1) == value:  # None is a color too: unlit
'''),
    ("outline=TEXT if place == self.followed else color)",
     "outline=TEXT if place in (self.followed, self.simulator.held) else color)"),
], "service/loop.py": [
    ("from ..engine.effects import Engine\n",
     "from ..engine import keytest\nfrom ..engine.effects import Engine\n"),
    ('''        self.idle = inputs.idle_reader()
''', '''        self.presses, self.test = ipc.Presses(), ipc.Live("test")  # presses made on screen, and the LED test
        self.idle = inputs.idle_reader()
'''),
    ('''        frame = {"style": self.style, "stamp": now, "asleep": self.asleep, "devices": self.devices}
        if self.style == "off":
''', '''        keys, points = self.presses.take()  # always emptied, so no old press shows up later
        if hasattr(self.engine.source, "pressed"):
            self.engine.source.pressed.extend(keys + [keytest.nearest_key(point) for point in points])
        frame = {"style": self.style, "stamp": now, "asleep": self.asleep, "devices": self.devices}
        request = self.test.read()
        testing = keytest.testing(request, now)
        if self.style == "off" and not testing:
'''),
    ('''        grid, pad = self.engine.frame(self.data, now, self.output.lead if self.output else 0)
        level = 0 if self.asleep else self.data["app"]["brightness"] / 100
''', '''        if testing:  # full brightness, whatever the settings say
            grid, pad = keytest.led_frame(request, now, self.engine.rows, self.engine.columns)
            frame.update(style="test", asleep=False, size=[self.engine.rows, self.engine.columns])
        else:
            grid, pad = self.engine.frame(self.data, now, self.output.lead if self.output else 0)
        level = 1 if testing else 0 if self.asleep else self.data["app"]["brightness"] / 100
'''),
]}


def prepare():
    """Bring the private copy of the app into the state after the merge, and import from it."""
    for name, hooks in HOOKS.items():
        path = smoke.APP / "v4" / name
        text = path.read_text()
        if "tester" not in text and "keytest" not in text:
            for old, new in hooks:
                if text.count(old) != 1:
                    sys.exit(f"FAIL  {name} has changed, this hook no longer fits:\n{old}")
                text = text.replace(old, new)
            path.write_text(text)
    sys.path.insert(0, str(smoke.APP))


def display(dpi=96):
    r, w = os.pipe()
    smoke.spawn("Xvfb", "-displayfd", w, "-screen", "0", f"{1250 * dpi // 96}x{960 * dpi // 96}x24", "-dpi", dpi, "-maxclients", 64,
                pass_fds=[w], stderr=subprocess.DEVNULL)
    os.environ["DISPLAY"] = ":" + os.read(r, 16).decode().strip()


class Hands:
    """Presses real keys and moves the real pointer of the private display."""
    def __init__(self):
        from v4.core import keys
        self.x, self.display = keys.x11()
        self.x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.test = ctypes.CDLL(ctypes.util.find_library("Xtst"))
        self.test.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        self.test.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        self.test.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]

    def key(self, code, down):
        self.test.XTestFakeKeyEvent(self.display, code, down, 0)
        self.x.XSync(self.display, 0)

    def tap(self, code, seconds=.015):
        for down in (True, False):
            self.key(code, down)
            time.sleep(seconds)

    def button(self, down):
        self.test.XTestFakeButtonEvent(self.display, 1, down, 0)
        self.x.XSync(self.display, 0)

    def point(self, x, y):
        self.test.XTestFakeMotionEvent(self.display, -1, round(x), round(y), 0)
        self.x.XSync(self.display, 0)


class Host:
    """The app's window in this process."""
    def __init__(self):
        import tkinter as tk
        from v4.ui import window
        self.root = tk.Tk(className="V4-lighting")
        self.ui = window.App(self.root)
        self.errors = []
        self.root.report_callback_exception = lambda *e: self.errors.append(repr(e[1]))
        self.root.geometry("+0+0")
        self.spin()
        self.root.focus_force()  # there is no window manager to do it

    def spin(self, condition=lambda: False, seconds=.25):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not condition():
            self.root.update()
            time.sleep(.002)
        return condition()

    def on_screen(self, place):
        view = self.ui.preview
        x, y = view.coords(self.ui.legends[place])
        return view.winfo_rootx() + x, view.winfo_rooty() + y

    def fill(self, place):
        return self.ui.preview.itemcget(self.ui.keys[place], "fill")

    def widgets(self, widget=None):
        for child in (widget or self.ui.body).winfo_children():
            yield child
            yield from self.widgets(child)

    def press(self, text):
        """Use the button with this text. Looks at the page only, so it can't confuse it with a tab."""
        next(w for w in self.widgets() if w.winfo_class() == "Button" and w["text"] == text).invoke()

    def cut(self, name):
        """What doesn't fit: the rows in the body, or a widget in its parent."""
        self.spin(seconds=.15)
        if folder := os.environ.get("V4_SHOTS"):
            subprocess.run(["import", "-window", "root", f"{folder}/{name}.png"])
        body = self.ui.body
        need = sum(body.grid_bbox(0, row)[3] for row in range(body.grid_size()[1]))
        return [f"{name} needs {need} of {body.winfo_height()}"] * (need > body.winfo_height()) + [
            f"{name}: {w['text'][:40]!r} is cut off" for w in self.widgets()
            if w.winfo_ismapped() and w.winfo_class() in ("Label", "Button")
            and (w.winfo_width() < w.winfo_reqwidth() or w.winfo_height() < w.winfo_reqheight())]


def fits(host, size):
    """Every state of the two pages, with the longest texts they can show."""
    from v4.ui.pages import tester
    ui, problems, now = host.ui, [], time.monotonic()
    ui.choose("drop")
    ui.simulator.play("wave")
    host.spin(seconds=1)
    problems += host.cut(f"{size}-drop")
    ui.simulator.play(None)
    ui.show("tester")
    problems += host.cut(f"{size}-start")
    page, longest = ui.tester, sorted(tester.TESTABLE, key=lambda p: -len(tester.NAMES[p]))

    def press(places, chatter=()):
        page.restart()
        host.spin(lambda: page.active, 2)
        for place in places:
            for ms, down in ((1000, True), (1090, False), *(((1098, True), (1190, False)) if place in chatter else ())):
                page.monitor.event(ms, place, down, now)
    press(longest[30:], longest[30:39])
    for place in longest[50:56]:
        page.monitor.event(2000, place, True, now - 20)
    page.monitor.event(2001, longest[60], True, time.monotonic())
    page.other = "AT Translated Set 2 keyboard"
    problems += host.cut(f"{size}-faults")
    press(tester.TESTABLE)
    page.show_led("walk")
    host.spin(seconds=1.2)
    problems += host.cut(f"{size}-walk")
    page.survey(tester.RUNS)
    host.spin(seconds=.3)
    problems += host.cut(f"{size}-run")
    page.answers = {**dict.fromkeys(tester.RUNS, "somewhere else"),
                    **{(place,): tester.ANSWERS[i % 6] for i, place in enumerate(tester.UNKNOWN[:-3])}}
    page.survey(tester._others(page.answers))
    host.spin(seconds=.3)
    problems += host.cut(f"{size}-single")
    page.result()
    problems += host.cut(f"{size}-result")
    page.show_led(None)
    host.spin(seconds=.3)
    problems += host.cut(f"{size}-done")
    check("fits", not problems and not host.errors, f"{size} dpi. " + "; ".join(problems + host.errors))


def server_names():
    """What the X server calls each key code: {43: "h", ...}."""
    text = subprocess.run(["xmodmap", "-pke"], capture_output=True, text=True, check=True).stdout
    return {int(code): name for code, name in re.findall(r"keycode +(\d+) = (\S+)", text)}


SAME = dict(Escape="Esc", grave="`", minus="-", equal="=", bracketleft="[", bracketright="]", backslash="\\", semicolon=";",
            apostrophe="'", comma=",", period=".", slash="/", Return="Enter", space="Space", BackSpace="Backspace",
            Caps_Lock="Caps Lock", Print="Print Screen", Scroll_Lock="Scroll Lock", Prior="Page Up", Next="Page Down",
            Shift_L="Left Shift", Shift_R="Right Shift", Control_L="Left Ctrl", Control_R="Right Ctrl", Alt_L="Left Alt",
            Alt_R="Right Alt", Super_L="Win", Super_R="Fn", Num_Lock="Num Lock", KP_Divide="Num /", KP_Multiply="Num *",
            KP_Subtract="Num -", KP_Add="Num +", KP_Enter="Num Enter", KP_Home="Num 7", KP_Up="Num 8", KP_Prior="Num 9",
            KP_Left="Num 4", KP_Begin="Num 5", KP_Right="Num 6", KP_End="Num 1", KP_Down="Num 2", KP_Next="Num 3",
            KP_Insert="Num 0", KP_Delete="Num .")


def keys():
    display()
    prepare()
    from v4.core import keys as reader, layout
    from v4.ui.pages import tester
    hands, server = Hands(), server_names()
    codes = {key[6]: key[1:3] for key in layout.KEYS if key[6]}
    wrong = [f"{code} is {server.get(code)}, not {tester.NAMES[place]}" for code, place in codes.items()
             if SAME.get(server.get(code), str(server.get(code)).capitalize()) != tester.NAMES[place]]

    find, exact = ctypes.util.find_library, reader.KeyEvents()
    ctypes.util.find_library = lambda name: None if name == "Xi" else find(name)
    polled = reader.KeyEvents()
    ctypes.util.find_library = find
    kinds = exact.exact, polled.exact
    time.sleep(.05)
    for code in codes:
        hands.tap(code)
    time.sleep(.05)
    expected = [(place, down) for place in codes.values() for down in (True, False)]
    got = [[event[1:3] for event in source.take()] for source in (exact, polled)]
    exact.close(), polled.close()
    check("sources", not wrong and kinds == (True, False) and got == [expected, expected],
          f"{len(codes)} codes, exact {len(got[0])} and polled {len(got[1])} of {len(expected)} events. {'; '.join(wrong)}")

    host = Host()
    ui, spin = host.ui, host.spin
    ui.choose("ice")
    ui.show("tester")
    page = ui.tester
    spin()
    held, tested, untested = "#5ee6a8", "#2c6350", "#232a35"
    bad = []
    for code, place in codes.items():
        if tester.NAMES[place] == "Fn":
            continue
        before = {p: host.fill(p) for p in ui.keys if p != place}
        hands.key(code, True)
        shown = spin(lambda: host.fill(place) == held, 1) and before == {p: host.fill(p) for p in before}
        named = page.name["text"] == f"{tester.NAMES[place]}   code {code}"
        hands.key(code, False)
        if not (spin(lambda: host.fill(place) == tested, 1) and shown and named):
            bad.append(f"{tester.NAMES[place]} ({shown}, {named}, {host.fill(place)})")
    counted = page.count["text"]
    last = page.monitor.last
    hands.tap(134), spin()
    check("each", not bad and counted == "103 of 103 tested" and page.monitor.last == last and host.fill((5, 12)) == "#000000",
          f"{counted}. {'; '.join(bad)}")

    page.restart(), spin()
    six = [38, 39, 40, 41, 44, 45]
    for code in six:
        hands.key(code, True)
    spin()
    down = page.rollover["text"]
    for code in six[:3]:
        hands.key(code, False)
    spin()
    after = page.rollover["text"]
    for code in six[3:]:
        hands.key(code, False)
    spin()
    check("rollover", down == "Down now: 6     Most at once: 6" and after == "Down now: 3     Most at once: 6", f"{down} | {after}")

    def double(code, gap):
        hands.key(code, True), time.sleep(.05), hands.key(code, False)
        start = time.monotonic()
        time.sleep(gap)
        hands.key(code, True)
        real = (time.monotonic() - start) * 1000
        time.sleep(.05), hands.key(code, False), spin()
        return real
    real = double(43, .008)
    first = page.monitor.keys[3, 7]
    inside = first.chatter == 1 and first.presses == 2 and abs(first.gap - real) <= 2
    named = page.chatter["text"]
    double(46, .060)
    other = page.monitor.keys[3, 10]
    check("chatter", inside and named == f"Chatter: H (1x, {first.gap} ms)" and host.fill((3, 7)) == "#ffc46b"
          and other.presses == 2 and not other.chatter, f"{named}; the test measured {real:.1f} ms; L: {other.chatter}")

    tester.STUCK = 1.5
    hands.key(55, True)
    early = spin(lambda: "V" in page.stuck["text"], 1.2)
    found = spin(lambda: "over 1.5 s: V." in page.stuck["text"], 1)
    shown = host.fill((4, 6))
    hands.key(55, False)
    gone = spin(lambda: page.stuck["text"] == "No stuck keys", 1)
    tester.STUCK = 10
    check("stuck", not early and found and shown == "#ffc46b" and gone, f"early {early}, found {found}, gone {gone}")

    hands.key(56, True), spin(seconds=1), hands.key(56, False), spin()
    key = page.monitor.keys[4, 7]
    check("repeat", key.presses == 1 and abs(key.hold - 1000) <= 50, f"{key.presses} press, {key.hold} ms")

    saved = (smoke.APP / "profiles.json").read_text(), (smoke.APP / "style.txt").read_text()
    for code in (23, 65, 23, 23, 65, 36, 64, 116, 114, 113, 111, 108, 67, 76):  # Tab, Space, Enter, Alt, arrows, F10
        hands.tap(code), spin(seconds=.03)
    still = ui.page == "tester" and ui.tester is page and page.led is None and host.root.focus_get() == page.catcher
    unchanged = saved == ((smoke.APP / "profiles.json").read_text(), (smoke.APP / "style.txt").read_text())
    hands.point(ui.tabs["settings"].winfo_rootx() + 20, ui.tabs["settings"].winfo_rooty() + 10), spin()
    hands.button(True), spin(), hands.button(False), spin()
    left = ui.page == "settings" and page.events._raw is None
    check("controls", still and unchanged and left, f"stayed {still}, settings unchanged {unchanged}, left by mouse {left}")

    ui.show("tester")
    page = ui.tester
    spin(lambda: page.active, 1)
    other = smoke.spawn(sys.executable, "-c", "import tkinter as t; r = t.Tk(); r.geometry('+900+700'); r.update(); "
                        "r.focus_force(); r.after(1500, r.destroy); r.mainloop()")
    paused = spin(lambda: page.name["text"] == "Paused", 3)
    spin(seconds=.2)
    hands.tap(43), spin()
    ignored = not page.monitor.tested() and host.fill((3, 7)) == untested
    other.wait(5)
    host.root.focus_force(), spin(lambda: page.active, 1), hands.tap(43), spin()
    check("privacy", paused and ignored and page.monitor.tested() == {(3, 7)}, f"paused {paused}, ignored {ignored}, goes on after")

    os.environ["XDG_SESSION_TYPE"] = "wayland"
    ui.show("tester")
    page = ui.tester
    spin()
    hands.key(43, True), spin(seconds=1), hands.key(43, False), spin()
    hands.tap(23), spin()
    real = double(44, .008)
    h, j = page.monitor.keys.get((3, 7)), page.monitor.keys.get((3, 8))
    ok = page.events is None and h and h.presses == 1 and abs(h.hold - 1000) <= 50 and (2, 1) in page.monitor.tested()
    check("wayland", ok and j and j.chatter == 1 and abs(j.gap - real) <= 2 and host.root.focus_get() == page.catcher,
          f"H {h and h.presses} press of {h and h.hold} ms, J chatter {j and j.gap} ms, measured {real:.1f}")
    os.environ["XDG_SESSION_TYPE"] = "x11"

    for _ in range(80):
        ui.show("tester")
    spin(lambda: ui.tester.active, 1), hands.tap(43), spin()
    check("closed", len(ui.tester.monitor.tested()) == 1 and not host.errors, "; ".join(host.errors) or "still reads keys")

    page = ui.tester
    alone = "every keyboard count" in page.source["text"] and page.monitor.tested() == {(3, 7)}
    subprocess.run(["xinput", "create-master", "Razer BlackWidow V4"], check=True)
    number = subprocess.run(["xinput", "list", "--id-only", "Razer BlackWidow V4 pointer"], check=True, capture_output=True).stdout
    razer, xi = Hands(), ctypes.CDLL(ctypes.util.find_library("Xi"))
    xi.XISetClientPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int]
    xi.XISetClientPointer(razer.display, 0, int(number))  # its presses now come from the new keyboard
    page.restart(), spin(), hands.tap(43), spin()
    ignored, said = not page.monitor.tested(), page.source["text"]
    razer.tap(43), razer.tap(44), hands.tap(44), spin()
    counted = page.monitor.tested() == {(3, 7), (3, 8)} and page.monitor.keys[3, 8].presses == 1
    razer.tap(43), spin()
    check("others", alone and ignored and "another keyboard: Virtual core XTEST keyboard" in said and counted
          and page.source["text"].startswith("Only this keyboard counts"), f"alone {alone}, other ignored {ignored}: {said}")
    fits(host, 96)
    ui.close()


def large():
    display(192)
    prepare()
    host = Host()
    fits(host, 192)
    host.ui.close()


def child(what):
    """A window in a process of its own, to be killed. `send` only fills the channel."""
    sys.path.insert(0, str(smoke.APP))
    from v4.core import ipc
    from v4.engine import keytest
    if what == "send":
        presses = ipc.Presses()
        for i in range(10000):
            presses.send(keytest._KEYS[i * 7 % 110])
        return
    host = Host()
    if what == "led":
        host.ui.show("tester")
        host.ui.tester.show_led("walk")
    else:
        host.ui.choose("drop")
        host.ui.simulator.rate = 20
        host.ui.simulator.play("typing")
    host.root.mainloop()


def lights():
    display()
    prepare()
    from v4.core import ipc, keys, settings
    from v4.engine import keytest
    from v4.ui.pages import tester
    path = ipc.RUNTIME / "presses"
    expected = [keytest._KEYS[i * 7 % 110] for i in range(10000)]

    def start(what):
        return smoke.spawn(sys.executable, __file__, "child", what, env={**os.environ, "V4_APP": str(smoke.APP)})
    reader, late, got = ipc.Presses(), ipc.Presses(), []
    process = start("send")
    while process.poll() is None:
        got += reader.take()[0]
        time.sleep(.0005)
    got += reader.take()[0]
    check("channel", process.returncode == 0 and got == expected and late.take() == (expected, []),
          f"{len(got)} of {len(expected)} in order")

    writer, size, begin = ipc.Presses(), path.stat().st_size, time.monotonic()
    many = [keytest._KEYS[i * 13 % 110] for i in range(40000)]
    for place in many:
        writer.send(place)
    took = time.monotonic() - begin
    check("bounded", late.take()[0] == many[-16384:] and path.stat().st_size == size and took < 2,
          f"40,000 sent in {took * 1000:.0f} ms, {size:,} bytes before and after")

    lost = strange = 0
    for i in range(200):
        junk = random.Random(i).randbytes(size if i % 2 else 8)
        late.memory[:len(junk)] = junk
        taken, points = late.take()
        strange += sum(place not in tester.NAMES for place in taken) + sum(max(map(abs, point)) > 3000 for point in points)
        fresh = ipc.Presses()  # a service that starts now
        writer.send((3, 7)), writer.send((99999, 0), on_desk=True), writer.send((7, 7))
        lost += late.take()[0][-1:] != [(3, 7)]
        writer.send((-1234.4, 56), on_desk=True)
        lost += fresh.take()[1][-1:] != [(-1234, 56)]
        strange += late.take() != ([], [(-1234, 56)])
    test = ipc.Live("test")
    for junk in (b"\xff\xfe\x00", b"[" * 16000, b"[1]\0", b'{"show":"red","stamp":"x","start":1,"version":1}\0'):
        test.memory[:len(junk)] = junk
        strange += keytest.testing(test.read(), 1.)
    for junk in (None, 7, [], {}, {"show": []}, *({"show": "red", "stamp": 1, "start": 1, **more} for more in (
            {"show": {}}, {"stamp": "x"}, {"stamp": float("nan")}, {"start": -1e300}, {"show": "lights"}, {"show": "lights", "lights": 3}))):
        strange += keytest.testing(junk, 1.)
    check("garbage", not lost and not strange, f"{lost} lost, {strange} strange")

    ok = []
    for rows, columns in ((8, 23), (6, 22)):
        seen = []
        for i in range(rows * columns + 1):
            grid, pad = keytest.led_frame({"show": "walk", "start": 0}, (i + .5) * keytest.WALK, rows, columns)
            on = [(r, c) for r in range(rows) for c in range(columns) if grid[r][c] != (0, 0, 0)]
            seen += on or ["pad"] * (pad == (255, 255, 255))
            ok.append(len(on) + (pad != (0, 0, 0)) == 1)
        ok.append(len(set(seen)) == rows * columns + 1 and seen[-1] == "pad" and seen[:2] == [(0, 0), (0, 1)])
    check("walk", all(ok), "8x23 and 6x22")

    settings.select("drop")
    hands, live, watcher = Hands(), ipc.Live(), keys.KeyEvents()
    keyboard = smoke.fake_lights()["keyboard"]
    host = Host()
    ui, spin = host.ui, host.spin
    connected = spin(lambda: (frame := live.read()) and frame.get("ready"), 10)

    def dark():
        return (frame := live.read()) and not any(map(any, frame["keys"]))

    def click(x, y):
        """Click there and return the brightest key of the first frame with light."""
        spin(dark, 4)
        hands.point(x, y), spin(seconds=.05), hands.button(True)
        spin(lambda: dark() is False, 2)
        frame = live.read()["keys"]
        hands.button(False), spin(seconds=.05)
        return max(tester.NAMES, key=lambda p: sum(frame[p[0]][p[1]] >> s & 255 for s in (0, 8, 16)))
    found = {name: tester.NAMES[click(*host.on_screen(place))] for name, place in
             (("H", (3, 7)), ("F5", (0, 7)), ("Num 5", (3, 19)))}
    check("ring", connected and all(k == v for k, v in found.items()), f"clicked {list(found)}, rings at {list(found.values())}")

    # One key (35 px, 19.05 mm) below the middle of Space. By hand: the key block of 23.75 x 6.25 keys is centered on the
    # keyboard, whose middle lies at (-140, -40). Space is 6.25 wide and starts 1.25 + 3 * 1.25 = 5 keys from the left.
    x, y = host.on_screen((5, 7))
    right, down = -140 + (5 + 3.125 - 23.75 / 2) * 19.05, -40 + (5.75 + 1 - 6.25 / 2) * 19.05
    reader.take()
    spot = click(x, y + ui.px(35))
    _, points = reader.take()
    near = len(points) == 1 and abs(points[0][0] - right) <= 3 and abs(points[0][1] - down) <= 3
    check("desk", near and spot[0] == 5, f"point {points}, by hand ({right:.0f}, {down:.0f}), light starts at {tester.NAMES[spot]}")

    row = [(2, column) for column in range(2, 12)]
    hands.point(*host.on_screen(row[0])), spin(seconds=.05), hands.button(True), spin(seconds=.05)
    hands.point(*host.on_screen(row[-1])), spin(seconds=.05), hands.button(False), spin(seconds=.05)
    swept = reader.take()
    check("drag", swept == (row, []) and ui.simulator.held is None, " ".join(tester.NAMES[p] for p in swept[0]))

    results = []
    ui.simulator.rate = 20
    for demo in ("typing", "wave"):
        reader.take(), ui.simulator.play(demo)
        spin(seconds=2.3)
        results.append(reader.take()[0])
    ui.simulator.play("random")
    spin(seconds=.5)
    ui.choose("ice")  # leaving the page ends a demo
    spin(seconds=.1), reader.take(), spin(seconds=.3)
    ended = reader.take() == ([], []) and ui.simulator.demo is None
    said = "".join(tester.NAMES[p].lower().replace("space", " ") for p in results[0])
    xs = [next(k[3] for k in tester.layout.KEYS if k[1:3] == p) for p in results[1]]
    back = sum(b < a - 2 for a, b in zip(xs, xs[1:]))
    check("demos", said == "the quick brown fox jumps over the lazy dog  the quick"[:len(said)]
          and all(41 <= len(r) <= 51 for r in results) and 1 <= back <= 2 and ended,
          f"typed {said!r}, wave of {len(xs)} keys, started over {back} times, ended {ended}")
    check("silent", watcher.take() == [], "no key events")
    watcher.close()

    ui.set(ui.data["app"], "brightness", 50)
    ui.choose("ice")

    def everywhere(color, style):
        frame = live.read()
        return (frame and frame["style"] == style and {frame["keys"][r][c] for r, c in tester.NAMES} == {color}
                and frame["pad"] == [color >> 16, color >> 8 & 255, color & 255])
    dim = spin(lambda: everywhere(0x00365A, "ice"), 2)
    ui.show("tester")
    host.press("Red")
    red = spin(lambda: everywhere(0xFF0000, "test"), 1) and spin(lambda: host.fill((3, 7)) == "#ff0000", 1)
    host.press("Off")
    back = spin(lambda: everywhere(0x00365A, "ice"), 1)
    ui.choose("off"), ui.show("tester")
    host.press("Green")
    released = spin(lambda: everywhere(0x00FF00, "test"), 3)
    ui.show("settings")  # leaving the page ends the test
    off = spin(lambda: live.read()["style"] == "off", .5)
    check("led", dim and red and back and released and off, f"red {red}, back {back}, while released {released}, released again {off}")

    def sent():
        """The lights that are on in the last picture the keyboard got: {(row, column): color}."""
        rows = {r[10]: r[13:82] for r in smoke.reports(keyboard)[-60:] if r[6:8] == b"\x0f\3"}
        return {(r, c): bytes(data[c * 3:c * 3 + 3]) for r, data in rows.items() for c in range(23) if any(data[c * 3:c * 3 + 3])}
    ui.choose("ice"), ui.show("tester")
    page, done = ui.tester, {"count": len(tester.UNKNOWN) == 74}
    host.press("Unknown lights...")
    spin(lambda: page.replies[0]["state"] == "normal", 5)
    order = []

    def look():
        now = sent()
        if order[-1:] != [now]:
            order.append(now)
    spin(look, 3.5)
    white = b"\xff\xff\xff"
    run = [now for now in order if b"\x00\x36\x5a" not in now.values()]  # without the Ice Blue from before
    done["run"] = run[:10] == [*({(6, column): white} for column in range(9)), {}]
    host.press("Left edge, back to front")
    host.press("Nothing lit")  # the second half of a double click
    second = page.question == tester.RUNS[1]
    host.press("Back")
    done["back"] = second and page.question == tester.RUNS[0]
    spin(seconds=.35), host.press("Left edge, front to back"), spin(seconds=.35)
    host.press("Somewhere else")
    done["second part"] = page.led is None and bool(host.press("Ask about the other 65 lights") or page.led)
    singles = [(place,) for place in tester.UNKNOWN[:4]]
    done["single"] = page.question == singles[0] and spin(lambda: sent() == {tester.UNKNOWN[0]: white}, 1.5)
    spin(seconds=.35), host.press("Nothing lit")
    done["skip"] = page.question == singles[1] and bool(host.press("Skip") or page.question == singles[2])
    spin(seconds=.35), host.press("Wheel or media key")
    host.press("Stop"), spin(seconds=.1)
    text = next(w for w in host.widgets() if w.winfo_class() == "Text").get("1.0", "end").strip()
    host.press("Copy")
    names = ["%d.%d" % place for (place,) in singles]
    done["text"] = host.root.clipboard_get() == text and text.splitlines()[1:5] == [
        "6.0 to 6.8: left edge, front to back", "7.0 to 7.8: somewhere else", f"nothing lit (1): {names[0]}",
        f"wheel or media key (1): {names[2]}"] and f"not answered (63): {names[1]} {names[3]} " in text
    done["file"] = json.loads((smoke.APP / "lights.json").read_text()) == {
        "6": "left edge, front to back", "7": "somewhere else", names[0]: "nothing lit", names[2]: "wheel or media key"}
    done["stop"] = spin(lambda: everywhere(0x00365A, "ice"), 1)
    ui.show("settings"), ui.show("tester")
    ui.tester.survey(tester.RUNS)
    ui.tester.survey(tester._others(ui.tester.answers))
    done["goes on"] = ui.tester.question == singles[1]
    (smoke.APP / "lights.json").write_text('["damaged')
    done["damaged file"] = tester.load_lights() == {}
    check("unknown", all(done.values()), "failed: " + ", ".join(k for k, ok in done.items() if not ok) if not all(done.values())
          else f"run of 9 and light {names[0]} alone in the driver's bytes")
    errors = host.errors
    ui.close()

    settings.select("ice")
    window = start("led")
    began = wait(lambda: (live.read() or {}).get("style") == "test", 8)
    time.sleep(1.5)
    held = live.read()["style"] == "test"
    window.send_signal(signal.SIGKILL)
    begin = time.monotonic()
    over = wait(lambda: everywhere(0x00365A, "ice"), 1.5)
    took = time.monotonic() - begin
    window = start("demo")
    reader.take()
    ran = wait(lambda: len(reader.take()[0]) > 0, 8)
    window.send_signal(signal.SIGKILL), window.wait()
    reader.take()
    fell = wait(dark, 3)
    check("killed", began and held and over and ran and fell and reader.take() == ([], []) and not errors,
          f"LED test over after {took:.2f} s, demo dark {fell}. {'; '.join(errors)}")


def main():
    # A bus that can't start services: otherwise it could launch the installed OpenRazer daemon on the real keyboard.
    bus = Path(tempfile.mkdtemp(prefix="v4tester-")) / "bus.conf"
    bus.write_text('<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen><policy context="default">'
                   '<allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/>'
                   '</policy></busconfig>')
    running = [(name, subprocess.Popen(["dbus-run-session", f"--config-file={bus}", "--", sys.executable, __file__, name],
                                       text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)) for name in SECTIONS]
    failed, begin = [], time.monotonic()
    for name, process in running:
        print(f"{name}\n{process.communicate()[0]}")
        if process.returncode:
            failed.append(name)
    shutil.rmtree(bus.parent)
    print(f"Tester check, {time.monotonic() - begin:.0f} s:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    return bool(failed)


if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        smoke.APP = Path(os.environ["V4_APP"])
        child(sys.argv[2])
    elif len(sys.argv) > 1:
        signal.signal(signal.SIGALRM, lambda *_: sys.exit("FAIL  no result within 55 s"))  # and clean up
        signal.alarm(55)
        setattr(smoke, sys.argv[1], globals()[sys.argv[1]])
        smoke.section(sys.argv[1])
    else:
        sys.exit(main())
