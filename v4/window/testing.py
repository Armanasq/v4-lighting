"""The key test on the page of a keyboard, under the name `E`: which keys arrive, chatter, stuck keys, and whether every light works.

Only the presses that the system gives this window count, so nothing is counted while another window or a screen that asks for a password
has the keyboard. Kept are places and times, in memory, until the page closes. The lights are the service's work, see engine/keytest.py.
"""
import time
from types import SimpleNamespace

from PySide6.QtCore import Property, QEvent, QObject, Signal, Slot

from ..core import ipc, keys
from ..core.layout import KEY_AT, X11_KEYS
from . import keycaps

# Milliseconds from a key's release to its next press, below which both came from one press. Switch contacts settle
# within about 5 ms and worn ones can take a few times that. One finger taps at most about 10 times a second, which
# leaves some 50 ms between release and press. Measuring from the release also finds bounce at the end of a long hold.
CHATTER = 30
STUCK = 10  # seconds down before a key is called stuck; nobody holds one that long just to test it
LEAVE = 2   # seconds that Esc is held to stop: a short press of it is a test like any other
ESC, FN = (0, 1), (5, 12)
_LONG = {"Prt": "Print Screen", "Scr": "Scroll Lock", "Pau": "Pause", "Bksp": "Backspace", "Ins": "Insert", "Hm": "Home", "PgU": "Page Up",
         "PgD": "Page Down", "Del": "Delete", "Num": "Lock", "Caps": "Caps Lock", "Ent": "Enter", "Fn": "Right Win", "↑": "Up", "↓": "Down", "←": "Left", "→": "Right"}


def _name(short):
    if short.startswith("KP"):
        return "Num " + _LONG.get(short[2:], short[2:])
    side = {"L": "Left ", "R": "Right "}[short[0]] if short[1:] in ("Shift", "Ctrl", "Alt") else ""
    return side + (short[1:] if side else _LONG.get(short, short))


NAMES = {**{place: _name(short) for place, short in KEY_AT.items()}, X11_KEYS[94]: "Extra key"}  # 94: beside left Shift on ISO keyboards


def places(device):
    """{key as (row, column) of core/layout.py: its light}, of the keys that can arrive. Empty if nobody knows which light is which key."""
    if ipc.WINDOWS or device.kind != "keyboard":  # ponytail: X11's key codes only. Windows has others for the same keys, and nobody has tried the window there
        return {}
    at = {light: (led.row, led.column) for light, led in enumerate(device.leds)}
    if (device.rows, device.columns) == (1, 256):  # one column for each USB HID usage code
        at = {light: keycaps.USAGES.get(column) for light, (_, column) in at.items()}
    elif keycaps.ours(device):  # such a keyboard handles Fn itself
        at = {light: place for light, place in at.items() if place != FN}
    elif device.columns != keycaps.COLUMNS:
        return {}
    arrives = set(X11_KEYS.values())
    return {place: light for light, place in at.items() if place in arrives}


class Monitor:
    """What the presses so far say about each key."""
    def __init__(self):
        self.keys, self.last, self.most = {}, None, 0

    def key(self, place):
        return self.keys.setdefault(place, SimpleNamespace(
            presses=0, held=False, since=0, down=None, up=None, hold=0, longest=0, chatter=0, gap=CHATTER))

    def event(self, ms, place, down, now, other=""):
        """One press or release. `ms` is the system's clock for it, `now` is time.monotonic(), `other` names the
        keyboard if it was not this one: that proves nothing about this one's switch."""
        key = self.key(place)
        if down == key.held or (other and (down or key.down is not None)):
            return  # but when the key was down before the test began, take any keyboard's word that it is up
        key.held = down
        if down and key.up == ms:
            return  # X11 repeats a held key as up and down at the same time, and on a busy computer Qt doesn't always see that they belong together
        if not down:
            key.up = ms
            if key.down is not None:
                key.hold = (ms - key.down) & 0xFFFFFFFF  # the X server's clock starts over after 49 days
                key.longest = max(key.longest, key.hold)
            return
        gap = CHATTER if key.up is None else (ms - key.up) & 0xFFFFFFFF
        if gap < CHATTER:
            key.chatter, key.gap = key.chatter + 1, min(key.gap, gap)
        key.presses, key.down, key.since, self.last = key.presses + 1, ms, now, place
        self.most = max(self.most, len(self.held()))

    def sync(self, down, now):
        """Take over which keys are down without counting a press: at the start and after looking away."""
        for place in {*down, *self.held()}:
            key = self.key(place)
            if key.held != (place in down):
                key.held, key.since = place in down, now
            key.down = key.up = None

    def held(self):
        return [place for place, key in self.keys.items() if key.held]

    def stuck(self, now):
        return [place for place in self.held() if now - self.keys[place].since >= STUCK]


def _list(names, limit):
    return ", ".join(names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


def _names(found, limit=99):
    return _list([NAMES[place] for place in sorted(found)], limit)


def _times(count):
    return "once" if count == 1 else f"{count} times"


class Testing(QObject):
    changed = Signal()

    def __init__(self, bridge, view):
        super().__init__(bridge)
        self.bridge, self.view, self.request = bridge, view, ipc.Live("test")
        self.id, self.places, self.monitor, self.shown = "", {}, Monitor(), {}
        self.listening = self.active = False  # whether the keys are for the test, and whether they come here now
        self.queue, self.esc, self.lifted, self.point = [], None, (None, None), None
        self.raw, self.heard, self.other, self.apart = None, {}, "", False
        self.light = ""
        bridge.ticked.connect(self._tick)

    on = Property(bool, lambda self: bool(self.id), notify=changed)
    now = Property("QVariantMap", lambda self: self.shown, notify=changed)

    @Slot(str)
    def open(self, id):
        device = self.bridge.devices.get(id)
        if device and (found := places(device)):
            self.id, self.places = id, found
            self.view.installEventFilter(self)
            self.restart()

    @Slot()
    def close(self):
        if self.id:
            self.view.removeEventFilter(self)
            self.setLight("")
            self.id = ""
            self.stop()

    @Slot()
    def restart(self):
        self.monitor, self.point = Monitor(), None
        self.listen()

    @Slot()
    def listen(self):
        self.listening, self.active = True, False  # keys that are down now count as down before the start
        self._show()

    @Slot()
    def stop(self):
        self.listening = self.active = False
        self.queue, self.raw, self.heard, self.other, self.esc = [], None, {}, "", None
        self.monitor.sync((), time.monotonic())
        self._show()

    @Slot(int)
    def look(self, light):
        """Tell about this key, until one is pressed."""
        self.point = next((place for place, one in self.places.items() if one == light), None)
        self._show()

    @Slot(str)
    def setLight(self, name):
        """All lights of this keyboard in one color, or "" for the look again. Without word from here the service ends it by itself."""
        self.light = name
        self._ask()
        self._show()

    def _ask(self):
        self.request.publish({"show": self.light, "device": self.id, "stamp": time.monotonic()})

    def eventFilter(self, _, event):
        """While the keys are for the test they do nothing else in the window. After it neither do repeats: Esc is still down then."""
        kind = event.type()
        if kind == QEvent.ShortcutOverride and (self.listening or event.isAutoRepeat()):
            event.accept()  # so that no shortcut takes it
            return True
        if kind in (QEvent.KeyPress, QEvent.KeyRelease):
            if self.listening and not event.isAutoRepeat():
                self.queue.append((event.timestamp(), X11_KEYS.get(event.nativeScanCode()), kind == QEvent.KeyPress))
            return self.listening or event.isAutoRepeat()
        return False

    def _tick(self):
        if not self.id:
            return
        if self.bridge.device != self.id:
            self.close()
            return
        now, events, self.queue = time.monotonic(), self.queue, []
        here = self.listening and self.view.isActive()
        if here and not self.active:
            self._begin(now)
        else:
            self._take(events, now)
            if self.active and not here:
                self.raw, self.heard, self.esc = None, {}, None
                self.monitor.sync((), now)
        self.active = here
        if self.esc and now - self.esc >= LEAVE:
            self.stop()
        if self.light:
            self._ask()
        self._show()

    def _begin(self, now):
        try:
            self.raw = keys.raw_events()
            down = keys.key_reader()()
        except RuntimeError:  # Wayland tells nobody which keyboard it was
            self.raw, down = None, ()
        self.heard, self.other = {}, ""
        self.apart = bool(self._keyboards()[1])
        self.monitor.sync(self.places.keys() & set(down), now)

    def _keyboards(self):
        """({number of an input device: its name}, the numbers of those that are this keyboard)"""
        names, boards = self.raw[1]() if self.raw else {}, keys.boards()
        inside = self.bridge.devices[self.id].inside
        return names, {number for number, name in names.items() if (board := boards.get(name)) and (board == keys.INSIDE if inside else self.id.startswith(board))}

    def _take(self, events, now):
        """The raw events only say which keyboard an event of this window came from: they have the same time. Those of the last look are kept, as
        they may be here a little earlier."""
        before, self.heard = self.heard, {tuple(event): source for *event, source in self.raw[0]()} if self.raw else {}
        names, ours = self._keyboards() if events else ({}, set())
        self.apart = bool(ours) if events else self.apart
        for event in events:
            ms, place, down = event
            if place == ESC:  # from any keyboard, as this one may not have a working one
                if not down:
                    self.lifted, self.esc = (ms, self.esc), None
                else:  # up and down at the same time is a repeat, see Monitor.event(): it is held since before
                    self.esc = self.lifted[0] == ms and self.lifted[1] or now
            if place in self.places:
                source = self.heard.get(event, before.get(event))
                other = names.get(source, "one that is gone") if ours and source not in ours else ""
                self.monitor.event(ms, place, down, now, other)
                if down:
                    self.other, self.point = other, None

    def _show(self):
        shown = self._texts(time.monotonic()) if self.id else {}
        if shown != self.shown:
            self.shown = shown
            self.changed.emit()

    def _texts(self, now):
        monitor, frame = self.monitor, self.bridge.frame or {}
        came, stuck = {place for place, key in monitor.keys.items() if key.presses}, monitor.stuck(now)
        missing, place = self.places.keys() - came, self.point or monitor.last
        key = monitor.key(place) if place else None
        marks = [""] * len(self.bridge.devices[self.id].leds)
        for one, about in monitor.keys.items():
            marks[self.places[one]] = "stuck" if one in stuck else "down now" if about.held else "chatters" if about.chatter else "arrived" if about.presses else ""
        chatter = [f"{NAMES[one]} ({_times(about.chatter)}, {about.gap} ms)" for one, about in monitor.keys.items() if about.chatter]
        lit = self.bridge._lit().get(self.id)
        silent = [spot.name for spot in self.bridge.spots[self.id] if spot.cap and spot.light not in self.places.values()]
        return {
            "state": "listening" if self.active else "paused" if self.listening else "stopped", "marks": marks,
            "count": f"{len(came)} of {len(self.places)} keys arrived", "share": len(came) / len(self.places),
            "key": NAMES[place] if place else "", "about": "" if not place else "Not pressed yet" if not key.presses else f"Pressed {_times(key.presses)}, " + (
                "down now" if key.held else f"held {key.hold:,} ms, longest {key.longest:,} ms"),
            "held": f"Down now: {len(monitor.held())}. Most at once: {monitor.most}",
            "missing": "Every key arrived" if not missing else f"Not arrived yet: {_names(missing, 10)}. Your desktop may keep some keys for itself, such as Win" if len(missing) <= 20
                       else "Press every key once",
            "silent": f"Not part of this test: {_list(silent, 12)}" if silent else "",
            "chatter": "Chatter: " + _list(chatter, 4) if chatter else "No chatter so far", "chatters": bool(chatter),
            "stuck": f"Stuck, or held for over {STUCK} s: {_names(stuck, 4)}" if stuck else "No stuck keys", "sticks": bool(stuck),
            "source": f"Not counted, from another keyboard: {self.other[:32]}" if self.other else "Only this keyboard counts" if self.apart
                      else "Keys of every keyboard count. They can't be told apart here", "strange": bool(self.other),
            "light": self.light, "able": bool(lit and not lit["steady"]),
            "advice": "This keyboard is not lit now, so its lights can't be tested" if not lit else "This light takes only a few changes, so it has no such test" if lit["steady"]
                      else "All lights of this keyboard get one color at full brightness" if not self.light
                      else f"Every key should be {self.light} now. One that is dark or has another color has a light that does not work" if frame.get("testing")
                      else "Waiting for the lights"}
