#!/usr/bin/env python3
"""Check of the key test on the page of a keyboard (v4/window/testing.py, qml/KeyTestPage.qml) and of the presses made on screen, in sections.

    /usr/bin/python3 tests/tester_check.py [section ...]          V4_SHOTS=/some/folder also saves screenshots

It uses the real window, service and driver with real X key and mouse events (XTEST, as xdotool does) on private displays, and simulated
devices. It does not show that a worn switch or a dead LED is found on a real keyboard, nor how Wayland behaves. Needs what window_check.py
needs, plus libXtst, xmodmap and xinput. The page at three window sizes is in window_check.py, tester_sizes.

Pass criteria, written before the first run. The key names come from the X server's own key map, not from this repo:
keys
  names     the server's name of each of the 104 key codes is the one that the page has for it
  each      each of the 103 keys of the BlackWidow V4 that can arrive lights its own key in the picture and no other while it is down, with its
            name on the page, and stays marked. The count ends at "103 of 103"; code 134, no key of this keyboard, changes nothing
faults
  rollover  6 keys held: 6 down now; 3 let go: 3 down now, still 6 at most
  chatter   back 8 ms after release: chatter, with a gap between the least and the most it can have been; after 60 ms: none
  repeats   the repeats of a held key, up and down at the same time, are neither presses nor chatter, and Esc counts as held through them
  stuck     a key held past the limit is named as stuck, not before, and no longer once it is up
  repeat    a key held for 1 s (the server repeats it) is 1 press, held for between the least and the most it can have been (1 s)
  words     a screen reader hears "H key, chatters" for the one with chatter and "L key, arrived" for the one without
ways
  controls  Tab, Space, Enter, Alt, arrows, F10, Ctrl+Z, Ctrl+Up and a short Esc change no page, focus or setting; the page says how to stop
  out       Esc held for 1.5 s goes on. Held for 2 s, and for .7 s more, in which it repeats: the test has stopped, the page is still there, and keys
            are not counted. Then Tab and Space reach "Green" and light it, "Go on" counts again, and after another long Esc a short one leads back
            to the page of the keyboard, where Tab moves again and Ctrl+Down takes the brightness from 100 to 90 %
again
  closed    opening the page 80 times leaves no connection behind (this X server allows 64), and a key still arrives
privacy
  other     keys typed while another window has the focus are not counted, and the page says it is paused; after that it goes on
  grab      nor are those typed while another program holds the keyboard, as a screen that asks for a password does. (The X server reports them all
            the same to who asks for raw events, so those are never counted by themselves.)
  nothing   no name, place or time of a key is in any file of the app or its runtime folder afterwards: these are the same, but for the live picture
boards
  others    with a second keyboard on the X server that the system lists as this one: its H counts, the other one's does not and is named;
            without it every key counts and the page says so
  wayland   in a Wayland session, where no list of keyboards can be had, the page counts presses in its own window, without repeats
  laptop    the 99 keys of the Titan are 97 without Fn and Power. Code 43, H, is the light of USB usage 0x0B
  unknown   a keyboard whose lights nobody can tell apart by key has no button for the test
lights
  led       at 50 % brightness and with the lights off: Red is FF0000 on all 132 lights (110 keys, 4 media keys, 2 bars of 9, docs/HARDWARE.md), while
            the mousepad keeps its look, 00365A, or is dark with the lights off. Then the look is back, or both devices are given back
  steady    from each click on a color to the next nothing changes in the bytes: no light goes on and off
  leaves    another page chosen during the test ends it; a light that wears out with each change has no such test, and the page says so
  killed    the window is killed (SIGKILL) during it: over within 1.5 s
presses   (made on screen, without the key test)
  channel   10,000 presses from another process, read while they come and only afterwards: all, in order
  bounded   40,000 unread presses: no wait, no growth, the newest 16,384 arrive
  garbage   random bytes over all of it, 200 times: no error, only real keys and points on the desk, and the next
            press arrives; a point outside the desk is never sent. The light test counts also if the window asked for it since the step of
            the service began (4 ms later)
  half      a message that is just being written is read again, and is not taken for none
  ring      a click on H, F5 or Num 5: the first lit frame of the real service is brightest at that key
  silent    clicks send no key event to the system
  typed     the same for these three keys pressed on the keyboard itself
"""
import ctypes, ctypes.util, hashlib, os, random, re, signal, subprocess, sys, time
from pathlib import Path

import smoke_test as smoke
import window_check as wc
from smoke_test import check, wait

MOST = 55  # seconds for one section
SECTIONS = ("keys", "faults", "ways", "again", "privacy", "boards", "lights", "presses")
KEYBOARD, ESC = "1532:0287", 9
RED, HALF = (255, 0, 0), wc.HALF


class Hands:
    """Presses real keys of the private display."""
    def __init__(self):
        from v4.core import keys
        self.x, self.display = keys.x11()
        self.x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.test = ctypes.CDLL(ctypes.util.find_library("Xtst"))
        self.test.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]

    def key(self, code, down):
        """Returns the milliseconds before and after it. The X server gave the event its time between them."""
        before = time.monotonic() * 1000
        self.test.XTestFakeKeyEvent(self.display, code, down, 0)
        self.x.XSync(self.display, 0)
        return before, time.monotonic() * 1000

    def tap(self, code, seconds=.015):
        for down in (True, False):
            self.key(code, down)
            time.sleep(seconds)

    def held(self, code, w):
        """Hold a key for a second. Returns the least and the most milliseconds that it can have been."""
        down, _, up = self.key(code, True), w.spin(1), self.key(code, False)
        w.spin(.2)
        return between(down, up)

    def twice(self, code, gap):
        """Two presses. Returns the least and the most milliseconds that can have been between them."""
        self.key(code, True), time.sleep(.05)
        up, _, down = self.key(code, False), time.sleep(gap), self.key(code, True)
        time.sleep(.05), self.key(code, False)
        return between(up, down)


def between(one, other):
    return other[0] - one[1] - 1, other[1] - one[0] + 1  # the X server counts whole milliseconds


def begin(page=True, *more):
    """The window on the page of the keyboard, with the key test open."""
    lights = wc.Bytes()
    wc.display(1440, 900, *more)
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = wc.Window()
    w.spin(12, lambda: lights.all("keyboard", wc.ICE) and w.bridge.frame and w.bridge.frame["ready"])
    w.click("Open BlackWidow V4", seconds=.6)
    w.E = next(c for c in w.bridge.children() if type(c).__name__ == "Testing")
    if page:
        w.click("Device settings"), w.click("Test the keys", seconds=.4)
    return lights, w, Hands()


def says(w, part):
    return any(part in name for name, *_ in w.controls())


def server_names():
    """What the X server calls each key code: {43: "h", ...}."""
    text = subprocess.run(["xmodmap", "-pke"], capture_output=True, text=True, check=True).stdout
    return {int(code): name for code, name in re.findall(r"keycode +(\d+) = (\S+)", text)}


SAME = dict(Escape="Esc", grave="`", minus="-", equal="=", bracketleft="[", bracketright="]", backslash="\\", semicolon=";",
            apostrophe="'", comma=",", period=".", slash="/", Return="Enter", space="Space", BackSpace="Backspace",
            Caps_Lock="Caps Lock", Print="Print Screen", Scroll_Lock="Scroll Lock", Prior="Page Up", Next="Page Down",
            Shift_L="Left Shift", Shift_R="Right Shift", Control_L="Left Ctrl", Control_R="Right Ctrl", Alt_L="Left Alt",
            Alt_R="Right Alt", Super_L="Win", Super_R="Right Win", Num_Lock="Num Lock", KP_Divide="Num /", KP_Multiply="Num *",
            KP_Subtract="Num -", KP_Add="Num +", KP_Enter="Num Enter", KP_Home="Num 7", KP_Up="Num 8", KP_Prior="Num 9",
            KP_Left="Num 4", KP_Begin="Num 5", KP_Right="Num 6", KP_End="Num 1", KP_Down="Num 2", KP_Next="Num 3",
            KP_Insert="Num 0", KP_Delete="Num .")


def named(server, code):
    return SAME.get(server.get(code), str(server.get(code)).capitalize())


def keys():
    lights, w, hands = begin()
    from v4.core import layout
    from v4.window import testing
    E, server = w.E, server_names()
    codes = {key[6]: key[1:3] for key in layout.KEYS if key[6]}
    wrong = [f"{code} is {named(server, code)}, not {testing.NAMES[place]}" for code, place in codes.items() if named(server, code) != testing.NAMES[place]]
    check("names", len(codes) == 104 and not wrong, f"{len(codes)} codes. {'; '.join(wrong)}")

    spots = {s["light"]: s for s in w.bridge.spotsOfPage}
    area = w.rect("Lights of BlackWidow V4")
    mm = area.width() / w.bridge.devices[KEYBOARD].width

    def lit():
        """The lights whose key is filled in the picture, by its pixels: a little inside its lower edge, below the letter."""
        image = w.view.grabWindow()
        found = set()
        for light in E.places.values():
            s = spots[light]
            color = image.pixelColor(round(area.x() + (s["x"] + s["w"] / 2) * mm), round(area.y() + (s["y"] + s["h"] - 3.2) * mm))
            if min(color.red(), color.green()) > 120:
                found.add(light)
        return found
    bad, before = [], lit()
    for number, (code, place) in enumerate(codes.items()):
        if code == 134:
            continue
        light = E.places[place]
        hands.key(code, True)
        shown = w.spin(1, lambda: E.now["marks"][light] == "down now") and w.spin(.6, lambda: lit() == {light})
        name = E.now["key"]
        if number in (0, 60):
            w.shot(f"tester-down-{number}")
        hands.key(code, False)
        if not (w.spin(1, lambda: E.now["marks"][light] == "arrived") and shown and name == testing.NAMES[place]):
            bad.append(f"{testing.NAMES[place]} ({shown}, {name}, {E.now['marks'][light]})")
    counted, last = E.now["count"], E.now["key"]
    hands.tap(134), w.spin(.2)
    check("each", not before and not bad and counted == "103 of 103 keys arrived" and says(w, counted) and (E.now["count"], E.now["key"]) == (counted, last)
          and sum(m == "arrived" for m in E.now["marks"]) == 103 and says(w, "Every key arrived"), f"{counted}. {'; '.join(bad)}")
    w.shot("tester-all")
    w.quiet()


def faults():
    lights, w, hands = begin()
    from v4.window import testing
    E, six = w.E, [38, 39, 40, 41, 44, 45]
    for code in six:
        hands.key(code, True)
    w.spin(.2)
    down = E.now["held"]
    w.shot("tester-six")
    for code in six[:3]:
        hands.key(code, False)
    w.spin(.2)
    after = E.now["held"]
    for code in six[3:]:
        hands.key(code, False)
    w.spin(.2)
    check("rollover", down == "Down now: 6. Most at once: 6" and after == "Down now: 3. Most at once: 6" and says(w, "Down now: 0. Most at once: 6"), f"{down} | {after}")

    for _ in range(5):  # on a busy computer it can become too long for chatter
        w.click("Start again")
        least, most = hands.twice(43, .008)
        if most < testing.CHATTER:
            break
    w.spin(2, lambda: E.now["chatters"])
    first, said = E.monitor.keys[3, 7], E.now["chatter"]
    inside = first.chatter == 1 and first.presses == 2 and least <= first.gap <= most
    hands.twice(46, .060)
    w.spin(2, lambda: (3, 10) in E.monitor.keys and E.monitor.keys[3, 10].presses == 2)
    other = E.monitor.keys[3, 10]
    check("chatter", inside and said == f"Chatter: H (once, {first.gap} ms)" and says(w, said) and other.presses == 2 and not other.chatter,
          f"{said}; the test measured {least:.1f} to {most:.1f} ms; L: {other.chatter}")
    check("words", w.spin(2, lambda: says(w, "H key, chatters") and says(w, "L key, arrived")), [name for name, *_ in w.controls() if name.startswith(("H key", "L key"))])
    w.shot("tester-chatter")

    testing.STUCK = 1.5
    light = E.places[4, 6]
    hands.key(55, True)
    early = w.spin(1.2, lambda: "V" in E.now["stuck"])
    found = w.spin(1, lambda: "over 1.5 s: V" in E.now["stuck"])
    shown = E.now["marks"][light]
    w.shot("tester-stuck")
    hands.key(55, False)
    gone = w.spin(1, lambda: E.now["stuck"] == "No stuck keys" and E.now["marks"][light] == "arrived")
    testing.STUCK = 10
    check("stuck", not early and found and shown == "stuck" and gone, f"early {early}, found {found}, gone {gone}; {vars(E.monitor.key((4, 6)))}, {E.now['marks'][light]!r}, listening {E.active}")

    one = testing.Monitor()  # held from 1000 to 3000 ms: X11 repeats it as up and down at one time. Up and down 1 ms apart is chatter
    for ms, down in ((1000, True), (1660, False), (1660, True), (1700, False), (1700, True), (3000, False)):
        one.event(ms, (4, 6), down, ms / 1000)
    held = vars(one.key((4, 6))).copy()
    one.event(3001, (4, 6), True, 3.001)
    E._take([(1000, testing.ESC, True)], 10.), E._take([(1660, testing.ESC, False), (1660, testing.ESC, True)], 10.66)
    since = E.esc
    E._take([(1700, testing.ESC, False)], 10.7)
    check("repeats", (held["presses"], held["chatter"], held["hold"], held["since"]) == (1, 0, 2000, 1.) and one.key((4, 6)).chatter == 1 and since == 10. and E.esc is None,
          f"held once: {held}; Esc down since {since}, then {E.esc}")

    least, most = hands.held(56, w)
    key = E.monitor.keys[4, 7]
    check("repeat", key.presses == 1 and least <= key.hold <= most and says(w, f"Pressed once, held {key.hold:,} ms"), f"{key.presses} press, {key.hold} ms, measured {least:.0f} to {most:.0f}")
    w.quiet()


def ways():
    lights, w, hands = begin(True, "-maxclients", 64)
    E, path = w.E, smoke.APP / "looks.json"

    def focus():
        return [name for name, _, _, face in w.controls() if face.state().focused]
    saved, had = path.read_bytes(), focus()
    for code in (23, 65, 23, 23, 65, 36, 64, 116, 114, 113, 111, 108, 67, 76, 9):  # Tab, Space, Enter, Alt, arrows, F1, F10, Esc
        hands.tap(code), w.spin(.03)
    for code in (52, 111):  # with Ctrl: Z and Up, which are shortcuts of the window
        hands.key(37, True), hands.tap(code), hands.key(37, False), w.spin(.05)
    w.spin(.3)
    check("controls", E.on and w.bridge.device == KEYBOARD and focus() == had and path.read_bytes() == saved and not E.light and says(w, "hold Esc for 2 seconds"),
          f"on {E.on}, focus {had} then {focus()}, unchanged {path.read_bytes() == saved}")

    hands.key(ESC, True), w.spin(1.5), hands.key(ESC, False), w.spin(.2)
    short = E.now["state"]
    hands.key(ESC, True), w.spin(2.7), hands.key(ESC, False), w.spin(.3)
    stopped = E.now["state"], E.on, w.bridge.device
    count = E.now["count"]
    hands.tap(43), w.spin(.2)
    ignored = E.now["count"] == count
    w.shot("tester-stopped")
    reached = w.reach("Green")
    hands.tap(65), w.spin(.2)
    green = w.spin(3, lambda: lights.all("keyboard", (0, 255, 0)))
    w.reach("Off", back=True)
    hands.tap(65)
    w.reach("Go on", back=True)
    hands.tap(65), w.spin(.3)
    hands.tap(43), w.spin(.2)
    again = E.now["state"] == "listening" and E.monitor.keys[3, 7].presses == 1
    hands.key(ESC, True), w.spin(2.3), hands.key(ESC, False), w.spin(.2)
    hands.tap(ESC), w.spin(.4)
    back = not E.on and w.bridge.device == KEYBOARD and says(w, "Test the keys")
    before = focus()
    hands.tap(23), w.spin(.2)
    moved = focus() != before
    hands.key(37, True), hands.tap(116), hands.key(37, False)
    dimmer = w.spin(2, lambda: w.bridge.brightness == 90)
    check("out", short == "listening" and stopped == ("stopped", True, KEYBOARD) and ignored and reached and green and again and back and moved and dimmer,
          f"after 1.5 s {short}, after 2.7 s {stopped}, ignored {ignored}, Green by keyboard {reached and green}, goes on {again}, back {back}, focus moved {moved}, Ctrl+Down {dimmer}")

    w.quiet()


def again():
    lights, w, hands = begin(True, "-maxclients", 64)
    E = w.E
    for _ in range(80):
        E.open(KEYBOARD), w.bridge.tick()
        E.close(), w.bridge.tick()
    E.open(KEYBOARD), w.spin(.3)
    hands.tap(43), w.spin(.2)
    check("closed", E.now["count"] == "1 of 103 keys arrived", E.now["count"])
    w.quiet()


def privacy():
    lights, w, hands = begin()
    from v4.core import ipc
    E = w.E

    def files():
        """What is in the files of the app, its settings and its runtime folder, but for the live picture of the lights."""
        found = {}
        for folder in (smoke.APP, ipc.RUNTIME, Path(os.environ["XDG_CONFIG_HOME"])):
            for path in folder.rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts and path.name not in ("live", "sent"):
                    found[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        return found
    w.spin(1)
    before = files()
    other = w.gui.QWindow()
    other.setGeometry(900, 700, 80, 80)
    other.show(), other.requestActivate()
    paused = w.spin(3, lambda: E.now["state"] == "paused")
    hands.tap(43), w.spin(.2)
    ignored, said = E.now["count"], says(w, "Paused")
    w.shot("tester-paused")
    other.close(), w.view.requestActivate(), w.spin(1, lambda: E.now["state"] == "listening")
    hands.tap(43), w.spin(.2)
    check("other", paused and said and ignored == "0 of 103 keys arrived" and E.now["count"] == "1 of 103 keys arrived", f"paused {paused}, meanwhile {ignored}, then {E.now['count']}")

    from v4.core import keys as reader
    raw, _ = reader.raw_events()
    x, display = reader.x11()
    x.XGrabKeyboard.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
    x.XUngrabKeyboard.argtypes, x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_ulong], [ctypes.c_void_p, ctypes.c_int]
    refused = x.XGrabKeyboard(display, x.XDefaultRootWindow(display), 0, 1, 1, 0)
    hands.tap(44), hands.tap(45), w.spin(.3)
    counted, reported = E.now["count"], len(raw())
    x.XUngrabKeyboard(display, 0), x.XSync(display, 0)
    w.spin(1, lambda: E.now["state"] == "listening")
    hands.tap(46), w.spin(.2)
    check("grab", not refused and reported == 4 and counted == "1 of 103 keys arrived" and E.now["count"] == "2 of 103 keys arrived" and E.now["key"] == "L",
          f"{reported} raw events, counted {counted}, after it {E.now['count']}")
    after = files()
    changed = [name for name in after if before.get(name) != after[name]]
    check("nothing", len(before) > 100 and not changed, f"{len(before)} files, changed: {changed}")
    w.quiet()


def boards():
    lights, w, hands = begin()
    from v4.core import keys as reader, scene
    E = w.E
    hands.tap(43), w.spin(.2)
    alone = "every keyboard count" in E.now["source"] and E.now["count"] == "1 of 103 keys arrived"
    subprocess.run(["xinput", "create-master", "Razer BlackWidow V4"], check=True)
    number = subprocess.run(["xinput", "list", "--id-only", "Razer BlackWidow V4 pointer"], check=True, capture_output=True).stdout
    razer, xi = Hands(), ctypes.CDLL(ctypes.util.find_library("Xi"))
    xi.XISetClientPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int]
    xi.XISetClientPointer(razer.display, 0, int(number))  # its presses now come from the new keyboard
    # Two real keyboards share one focus. This one has its own, which is nowhere yet
    xi.XISetFocus.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong]
    master = subprocess.run(["xinput", "list", "--id-only", "Razer BlackWidow V4 keyboard"], check=True, capture_output=True).stdout
    xi.XISetFocus(razer.display, int(master), w.view.winId(), 0), razer.x.XSync(razer.display, 0)
    listed = reader.boards
    reader.boards = lambda: {"Razer BlackWidow V4 XTEST keyboard": KEYBOARD, "Virtual core XTEST keyboard": reader.INSIDE}  # as /proc lists real ones
    w.click("Start again")
    hands.tap(43), w.spin(.2)
    ignored, said = E.now["count"], E.now["source"]
    w.shot("tester-other")
    razer.tap(43), razer.tap(44), hands.tap(44), w.spin(.2)
    counted = E.now["count"] == "2 of 103 keys arrived" and E.monitor.keys[3, 8].presses == 1
    razer.tap(43), w.spin(.2)
    check("others", alone and ignored == "0 of 103 keys arrived" and "from another keyboard: Virtual core XTEST keyboard" in said and counted
          and E.now["source"].startswith("Only this keyboard counts"), f"alone {alone}, other {ignored}: {said}, both {counted}, {E.now['source']}")
    reader.boards = listed

    os.environ["XDG_SESSION_TYPE"], found = "wayland", reader.raw_events
    reader.raw_events = lambda: None
    from v4.window.testing import CHATTER
    for _ in range(5):  # as in "chatter"
        w.click("Start again"), w.spin(.2)
        held = hands.held(43, w)
        hands.tap(23), w.spin(.2)
        least, most = hands.twice(44, .008)
        if most < CHATTER:
            break
    w.spin(2, lambda: E.now["chatters"])
    h, j = E.monitor.keys.get((3, 7)), E.monitor.keys.get((3, 8))
    check("wayland", h and h.presses == 1 and held[0] <= h.hold <= held[1] and (2, 1) in E.monitor.keys and j and j.chatter == 1 and least <= j.gap <= most
          and "every keyboard count" in E.now["source"], f"H {h and h.presses} press of {h and h.hold} ms, measured {held[0]:.0f} to {held[1]:.0f}, J chatter {j and j.gap} ms, measured {least:.1f} to {most:.1f}")
    os.environ["XDG_SESSION_TYPE"], reader.raw_events = "x11", found

    nobody = scene.Device("feed:1", "Test keyboard", "keyboard", 300, 100, 1, 10, tuple(scene.Led(0, i, ((30. * i + 15, 50.),)) for i in range(10)))
    w.bridge.rooms.read = lambda: None
    w.bridge.live_devices = [*w.bridge.live_devices, scene.TITAN_KEYBOARD, nobody]
    w.bridge._scene()
    w.click("Gear", seconds=.5)
    left = not E.on
    w.bridge.open(scene.TITAN_KEYBOARD.id), w.spin(.5)
    w.click("Device settings"), w.click("Test the keys", seconds=.4)
    hands.tap(43), w.spin(.2)
    marked = [led.column for led, mark in zip(scene.TITAN_KEYBOARD.leds, E.now["marks"]) if mark]
    w.shot("tester-laptop")
    check("laptop", left and E.now["count"] == "1 of 97 keys arrived" and marked == [0x0B], f"{E.now['count']}, light {marked}, {E.now['silent']}")
    w.bridge.open("feed:1"), w.spin(.5)
    check("unknown", not E.on and w.bridge.device == "feed:1" and not says(w, "Test the keys") and not says(w, "Device settings"), f"on {E.on}")
    w.quiet()


def lights():
    given, w, hands = begin()
    E, pad = w.E, "pad"
    w.bridge.setBrightness(50, "")

    def shows(color, seconds=3., rest=None):
        return w.spin(seconds, lambda: given.all("keyboard", color) and given.all(pad, rest or color))
    dim = shows(HALF)
    w.click("Red")
    red, got = shows(RED, rest=HALF), given.frame("keyboard")  # its keys are one column further right there
    count = sum(got.get((led.row, led.column + (led.row < 6))) == RED for led in w.bridge.devices[KEYBOARD].leds)
    w.shot("tester-red")
    told = says(w, "Every key should be red now")

    def colors():
        """Every color that any light of the keyboard has got, in the order in which they came."""
        rows = [r[13:] for r in smoke.reports(given.folders["keyboard"]) if r[6:8] == b"\x0f\3"]
        found = [{bytes(row[3 * c:3 * c + 3]) for c in range(1, 23)} for row in rows]
        return [one for i, one in enumerate(found) if not i or one != found[i - 1]]
    (given.folders["keyboard"] / "sent").write_bytes(b"")
    w.spin(1.5)
    w.click("Blue"), w.spin(1.5)
    went = colors()
    w.click("Off")
    back = shows(HALF)
    check("steady", went == [{bytes(RED)}, {bytes((0, 0, 255))}], f"{went}")
    w.click("Turn the lights off")
    off = w.spin(3, given.released)
    w.click("Red")
    released = shows(RED, 8, (0, 0, 0))
    w.click("Off")
    again = w.spin(3, given.released)
    check("led", dim and red and count == 132 and told and back and off and released and again,
          f"{count} lights, red {red}, told {told}, back {back}, while off {released}, given back {off} and again {again}")
    w.click("Turn the lights on")
    shows(HALF, 8)
    w.click("Red")
    on = shows(RED, rest=HALF)
    w.click("Desk", seconds=.1)
    left = shows(HALF, 1.5) and not E.on
    look = w.bridge._lit
    w.bridge._lit = lambda: {id: {**light, "steady": True} for id, light in look().items()}
    w.bridge.open(KEYBOARD), w.spin(.5)
    w.click("Device settings"), w.click("Test the keys", seconds=.4)
    none = says(w, "few changes") and "Red" not in [name for name, *_ in w.controls()]
    w.shot("tester-steady")
    w.bridge._lit = look
    check("leaves", on and left and none, f"red {on}, over on the Desk page {left}, none for a light that wears out {none}")

    from v4.core import ipc
    live = ipc.Live()
    window = smoke.spawn(sys.executable, __file__, "child", env={**os.environ, "V4_APP": str(smoke.APP)})
    began = w.spin(12, lambda: (live.read() or {}).get("testing"))
    time.sleep(1.5)
    held = live.read()["testing"] and given.all("keyboard", RED)
    window.send_signal(signal.SIGKILL)
    start = time.monotonic()
    over = wait(lambda: given.all("keyboard", HALF), 1.5)
    check("killed", began and held and over, f"held {held}, over after {time.monotonic() - start:.2f} s")
    w.quiet()


def child(what=""):
    """A process of its own: a window with the light test, to be killed, or with "send" one that only fills the channel."""
    sys.path.insert(0, str(smoke.APP))
    if what == "send":
        from v4.core import ipc
        from v4.core.layout import KEYS
        places, presses = [key[1:3] for key in KEYS], ipc.Presses()
        for i in range(10000):
            presses.send(places[i * 7 % 110])
        return
    w = wc.Window()
    w.spin(8, lambda: w.bridge.frame and w.bridge.frame["ready"])
    w.click("Open BlackWidow V4", seconds=.5)
    w.click("Device settings"), w.click("Test the keys", seconds=.3)
    w.click("Red")
    w.spin(60)


def presses():
    given, w, hands = begin(page=False)
    from v4.core import ipc, keys as reader, layout
    from v4.engine import keytest
    from v4.window import testing
    path = ipc.RUNTIME / "presses"
    places = [key[1:3] for key in layout.KEYS]
    expected = [places[i * 7 % 110] for i in range(10000)]
    late_reader, late, got = ipc.Presses(), ipc.Presses(), []
    process = smoke.spawn(sys.executable, __file__, "child", "send", env={**os.environ, "V4_APP": str(smoke.APP)})
    while process.poll() is None:
        got += late_reader.take()[0]
        time.sleep(.0005)
    got += late_reader.take()[0]
    check("channel", process.returncode == 0 and got == expected and late.take() == (expected, []), f"{len(got)} of {len(expected)} in order")

    writer, size, start = ipc.Presses(), path.stat().st_size, time.monotonic()
    many = [places[i * 13 % 110] for i in range(40000)]
    for place in many:
        writer.send(place)
    took = time.monotonic() - start
    check("bounded", late.take()[0] == many[-16384:] and path.stat().st_size == size and took < 2, f"40,000 sent in {took * 1000:.0f} ms, {size:,} bytes before and after")

    lost = strange = 0
    for i in range(200):
        junk = random.Random(i).randbytes(size if i % 2 else 8)
        late.memory[:len(junk)] = junk
        taken, points = late.take()
        strange += sum(place not in places for place in taken) + sum(max(map(abs, point)) > (ipc.Presses.AWAY if len(point) == 3 else 3000) for point in points)
        fresh = ipc.Presses()  # a service that starts now
        writer.send((3, 7)), writer.send((99999, 0), on_desk=True), writer.send((7, 7))
        lost += late.take()[0][-1:] != [(3, 7)]
        writer.send((-1234.4, 56), on_desk=True)
        lost += fresh.take()[1][-1:] != [(-1234, 56)]
        strange += late.take() != ([], [(-1234, 56)])
    test = ipc.Live("test")
    for junk in (b"\xff\xfe\x00", b"[" * 16000, b"[1]\0", b'{"show":"red","device":"x","stamp":"x","version":7}\0'):
        test.memory[:len(junk)] = junk
        strange += keytest.testing(test.read(), 1.)
    for junk in (None, 7, [], {}, {"show": []}, {"show": "red", "stamp": 1}, *({"show": "red", "device": "x", "stamp": 1, **more} for more in (
            {"device": 7}, {"device": None},
            {"show": {}}, {"show": ""}, {"show": "walk"}, {"stamp": "x"}, {"stamp": float("nan")}, {"stamp": 5}, {"stamp": -1e300}))):
        strange += keytest.testing(junk, 1.)
    check("garbage", not lost and not strange and all(keytest.testing({"show": "red", "device": "x", "stamp": stamp}, 1.) for stamp in (.1, 1, 1.004)), f"{lost} lost, {strange} strange")

    class Half:
        """The shared memory as one finds it who first looks while a message is being written."""
        def __init__(self, memory):
            self.memory, self.looks, self.find = memory, 0, memory.find

        def __getitem__(self, part):
            self.looks += 1
            return self.memory[part][:-9] if self.looks == 1 else self.memory[part]
    test.publish({"show": "red", "device": "x", "stamp": 1})
    service = ipc.Live("test")
    whole, service.memory = service.memory, Half(service.memory)
    check("half", (service.read() or {}).get("show") == "red" and service.memory.looks == 2, f"read {service.memory.looks} times")
    del late_reader, late, writer, fresh, test, service, whole

    w.bridge.presses = ipc.Presses()  # the junk above counts from elsewhere
    w.click("Profile " + w.bridge.current)
    w.click("Water Drop", seconds=.5)
    raw, _ = reader.raw_events()

    def dark():
        colors = given.frame("keyboard")
        return bool(colors) and set(colors.values()) == {(0, 0, 0)}

    def brightest(act):
        """The brightest key of the first frame with light after this."""
        w.spin(5, dark)
        colors = given.first(act, w.spin)
        row, column = max((place for place in colors if place[0] < 6), key=lambda place: sum(colors[place]), default=(9, 9))
        return row, column - 1
    found = {name: testing.NAMES.get(brightest(lambda: w.click(name + " key", seconds=0))) for name in ("H", "F5", "KP5")}
    check("ring", found == {"H": "H", "F5": "F5", "KP5": "Num 5"}, f"clicked and brightest: {found}")
    check("silent", raw() == [], "no key events")
    typed = [testing.NAMES.get(brightest(lambda: hands.tap(code))) for code in (43, 71, 84)]
    check("typed", typed == ["H", "F5", "Num 5"], f"{typed}")
    w.quiet()


def main(names):
    start, failed = time.monotonic(), []
    with smoke.sections(__file__, names or SECTIONS, 2) as running:
        for name, process in running:
            try:
                said = process.communicate(timeout=MOST + 20)[0]
            except subprocess.TimeoutExpired:  # what it started is still there and holds the line
                os.killpg(process.pid, signal.SIGKILL)
                said = process.communicate()[0]
            print(f"{name}\n{said}", flush=True)
            if process.returncode:
                failed.append(name)
    print(f"Tester check, {time.monotonic() - start:.0f} s:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    return bool(failed)


if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        smoke.APP = Path(os.environ["V4_APP"])
        child(*sys.argv[2:])
    elif os.environ.get("V4_PRIVATE_BUS"):
        signal.signal(signal.SIGALRM, lambda *_: sys.exit(f"FAIL  no result within {MOST} s"))  # and clean up
        signal.alarm(MOST)
        setattr(smoke, sys.argv[1], globals()[sys.argv[1]])
        try:
            smoke.section(sys.argv[1])
        except SystemExit as end:
            print(end.code if isinstance(end.code, str) else "", end="", flush=True)
            os._exit(1 if end.code else 0)  # now, as Qt would call the display that is gone already an error
    else:
        sys.exit(main(sys.argv[1:]))
