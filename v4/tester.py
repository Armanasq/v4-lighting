"""Keyboard simulator and key tester: press keys on screen, check real keys and find dead LEDs.

The service uses testing() and led_frame() from here and must run without a window, so the parts that need Tk
import it when they are built."""
import itertools
import json
import math
import random
import sys
import time
from dataclasses import replace
from types import SimpleNamespace

from . import ipc, layout, scene, settings

# Milliseconds from a key's release to its next press, below which both came from one press. Switch contacts settle
# within about 5 ms and worn ones can take a few times that. One finger taps at most about 10 times a second, which
# leaves some 50 ms between release and press. Measuring from the release also finds bounce at the end of a long hold.
CHATTER = 30
STUCK = 10  # seconds down before a key is called stuck; nobody holds one that long just to test it
LEASE = 1  # seconds the LED test goes on without word from the window
WALK = .2  # seconds per LED in the one-by-one test
LEDS = {"red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 0, 255), "white": (255, 255, 255), "walk": None, "single": None}

# The frame has more lights than the table has keys. Nobody has written down where those are, so the page asks.
UNKNOWN = [(row, column) for row in range(scene.BLACKWIDOW_V4.rows) for column in range(scene.BLACKWIDOW_V4.columns)
           if (row, column) not in {key[1:3] for key in layout.KEYS}]
ANSWERS = ("nothing lit", "a key", "left edge", "right edge", "front edge", "wheel or media key")
LIGHTS = settings.FOLDER / "lights.json"

_LONG = {"Prt": "Print Screen", "Scr": "Scroll Lock", "Pau": "Pause", "Bksp": "Backspace", "Ins": "Insert",
         "Hm": "Home", "PgU": "Page Up", "PgD": "Page Down", "Del": "Delete", "Num": "Num Lock", "Caps": "Caps Lock",
         "Ent": "Enter", "": "Space", "↑": "Up", "↓": "Down", "←": "Left", "→": "Right"}


def _name(label, column):
    label = _LONG.get(label, label)
    if label in ("Shift", "Ctrl", "Alt"):
        return f"{'Left' if column < 8 else 'Right'} {label}"
    return f"Num {label}" if column >= 18 and label != "Num Lock" else label


NAMES = {(row, column): _name(label, column) for label, row, column, *_ in layout.KEYS}
CODES = {key[1:3]: key[5 if sys.platform == "win32" else 6] for key in layout.KEYS}
# Fn has a code in the table (another keyboard's right Windows key), but this keyboard handles it itself.
TESTABLE = {place for place, code in CODES.items() if code and NAMES[place] != "Fn"}
_KEYS = [key[1:3] for key in sorted(layout.KEYS, key=lambda key: (key[1], key[3]))]  # row by row, left to right
_LETTERS = {**{label.lower(): (row, column) for label, row, column, *_ in layout.KEYS if len(label) == 1 and column < 15},
            " ": (5, 7)}


# The LED test, shown by the service

def testing(request, now):
    """True while the window asks for an LED test. A window that closed or crashed stops asking."""
    try:
        return (request["show"] in LEDS and 0 <= now - request["stamp"] < LEASE and 0 <= now - request["start"] < 1e6
                and (request["show"] != "single" or isinstance(request["light"], list)))
    except (TypeError, KeyError):
        return False  # nothing there, or damaged


def led_frame(request, now, rows, columns):
    """The keyboard grid and the mousepad color for a request that is testing()."""
    color, black = LEDS[request["show"]], (0, 0, 0)
    if color:
        return [[color] * columns] * rows, color
    white, seconds = LEDS["white"], now - request["start"]
    if request["show"] == "single":  # it blinks, to tell it from lights that are always on
        on = tuple(request["light"]) if seconds % 1 < .7 else "none"
    else:
        others = [(r, c) for r in range(rows) for c in range(columns) if (r, c) not in NAMES]
        order = [*_KEYS, *others, None]  # None is the mousepad
        on = order[int(seconds / WALK) % len(order)]
    return [[white if (r, c) == on else black for c in range(columns)] for r in range(rows)], black if on else white


# What the user saw of the unknown lights

def load_lights():
    """The answers so far: {(row, column): answer}. Empty if there is no file or it is damaged."""
    try:
        saved = json.loads(LIGHTS.read_text(encoding="utf-8"))
        return {place: saved["%d.%d" % place] for place in UNKNOWN if saved.get("%d.%d" % place) in ANSWERS}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def save_lights(answers):
    settings.write(LIGHTS, json.dumps({"%d.%d" % place: answers[place] for place in sorted(answers)}, indent=0))


def describe(answers):
    """The answers as text to send to somebody."""
    lines = [f"{scene.BLACKWIDOW_V4.name}: lights that are not in the key table, as row.column from 0"]
    for answer in (*ANSWERS, None):
        places = ["%d.%d" % place for place in UNKNOWN if answers.get(place) == answer]
        if places:
            lines.append(f"{answer or 'not answered'} ({len(places)}): {' '.join(places)}")
    return "\n".join(lines)


# The simulator

def nearest_key(point, place=scene.DESK[scene.BLACKWIDOW_V4.id]):
    """The key closest to a desk point, for effects that only know keys."""
    led, _ = min(scene.on_desk(scene.BLACKWIDOW_V4, place), key=lambda pair: math.dist(pair[1][0], point))
    return led.row, led.column


def _typing():
    return itertools.cycle(_LETTERS[letter] for letter in "the quick brown fox jumps over the lazy dog  ")


def _wave():
    """Left to right in a sine curve, always the key nearest to it."""
    spots = {(row, column): (x + width / 2, row) for _, row, column, x, width, *_ in layout.KEYS}
    path = [min(spots, key=lambda p: math.dist(spots[p], (x, 2.5 + 2.5 * math.sin(x / 2)))) for x in range(1, 24)]
    return itertools.cycle([place for place, _ in itertools.groupby(path)])


def _random():
    while True:
        yield random.choice(_KEYS)


DEMOS = {"typing": ("Typing", _typing), "wave": ("Wave", _wave), "random": ("Random", _random)}


class Simulator:
    """Mouse and demo presses on the on-screen keyboard. They go to the lights only, never to another app."""
    def __init__(self, app):
        self.app, self.presses = app, ipc.Presses()
        self.places = {item: place for items in (app.keys, app.legends) for place, item in items.items()}
        self.held = self.point = self.demo = self.timer = None
        self.place = scene.DESK[scene.BLACKWIDOW_V4.id]  # where the keyboard lies; change it when the user moves it
        self.rate = 5  # demo presses per second
        app.preview.bind("<Button-1>", self.press, add="+")
        app.preview.bind("<B1-Motion>", self.drag, add="+")
        app.preview.bind("<ButtonRelease-1>", lambda _: self.hold(None), add="+")

    def at(self, x, y):
        """The key drawn at this point of the preview, or None."""
        return next((self.places[i] for i in self.app.preview.find_overlapping(x, y, x, y) if i in self.places), None)

    def desk(self, x, y):
        """The desk position, in mm, of a point of the preview."""
        at = {(led.row, led.column): led.points[0] for led in scene.BLACKWIDOW_V4.leds}
        h, j = (self.app.preview.coords(self.app.legends[key]) for key in ((3, 7), (3, 8)))
        mm = (at[3, 8][0] - at[3, 7][0]) / (j[0] - h[0])
        point = at[3, 7][0] + (x - h[0]) * mm, at[3, 7][1] + (y - h[1]) * mm
        spot = replace(scene.BLACKWIDOW_V4, leds=(scene.Led(0, 0, (point,)),))
        return scene.on_desk(spot, self.place)[0][1][0]

    def hold(self, place):
        """Press a key, or let go with None. The held key has a light edge."""
        for key in {self.held, place} - {None}:
            self.app.painted.pop(key, None)  # draw its edge again
        self.held = place
        if place:
            self.presses.send(place)

    def press(self, event):
        if not self.app.tester:
            self.point = event.x, event.y
            self.hold(self.at(*self.point))
            if not self.held:  # beside the keys: the mousepad or the desk
                self.presses.send(self.desk(*self.point), on_desk=True)

    def drag(self, event):
        """Follow the line since the last event, so a fast sweep doesn't jump over keys."""
        if self.app.tester or not self.point:
            return
        (x, y), self.point = self.point, (event.x, event.y)
        steps = max(1, round(math.dist((x, y), self.point) / self.app.px(8)))
        for i in range(1, steps + 1):
            place = self.at(x + (event.x - x) * i / steps, y + (event.y - y) * i / steps)
            if place != self.held:
                self.hold(place)

    def controls(self, parent):
        """The demo row, for the page of any style that answers to key presses."""
        from .gui import MUTED
        app = self.app
        row = app.line(parent, 10)
        left, right = app.line(row), app.line(row)
        left.pack(side="left", fill="none")
        right.pack(side="right", fill="x", expand=True, padx=(app.px(40), 0))
        app.label(left, "Click or drag over the keys above, type, or let it play:", 10, MUTED).pack(anchor="w")
        app.choices(left, [(None, "Off"), *((demo, text) for demo, (text, _) in DEMOS.items())], self.demo, self.play, 4)

        def rate(position):
            self.rate = round(1 + position * 19 / 10000)
            return f"{self.rate} per second ({self.rate * 12} words per minute)"
        app.slider(right, "Demo speed", round((self.rate - 1) * 10000 / 19), rate, top=0)

    def play(self, demo):
        """Start a demo, or stop with None. It runs in the window, so it can't outlive it."""
        self.demo, self.page = demo, self.app.page
        self.keys = DEMOS[demo][1]() if demo else None
        if self.timer:
            self.app.root.after_cancel(self.timer)
        self.hold(None)
        self.step()
        self.app.show(self.page)

    def step(self):
        self.timer = None
        if self.demo and self.app.page != self.page:
            self.demo = None
            self.hold(None)
        if self.demo:
            self.hold(next(self.keys))
            self.timer = self.app.root.after(round(1000 / self.rate), self.step)


# The key tester

class Monitor:
    """What the presses so far say about each key. Positions and times only, gone when the page closes."""
    def __init__(self):
        self.keys, self.last, self.most = {}, None, 0

    def key(self, place):
        return self.keys.setdefault(place, SimpleNamespace(
            presses=0, held=False, since=0, down=None, up=None, hold=0, longest=0, chatter=0, gap=CHATTER))

    def event(self, ms, place, down, now):
        """One press or release. `ms` is the system's clock for it, `now` is time.monotonic()."""
        key = self.key(place)
        if down == key.held:
            return
        key.held = down
        if not down:
            key.up = ms
            if key.down is not None:
                key.hold = (ms - key.down) & 0xFFFFFFFF  # the X server's clock starts over after 49 days
                key.longest = max(key.longest, key.hold)
            return
        gap = CHATTER if key.up is None else (ms - key.up) & 0xFFFFFFFF
        if gap == 0:
            return  # auto-repeat, which Tk reports as a release and press in the same millisecond
        if gap < CHATTER:
            key.chatter, key.gap = key.chatter + 1, min(key.gap, gap)
        key.presses, key.down, key.since, self.last = key.presses + 1, ms, now, place
        self.most = max(self.most, len(self.held()))

    def sync(self, places, now):
        """Take over which keys are down without counting a press: at the start and after looking away."""
        for place in {*places, *self.held()}:
            key = self.key(place)
            if key.held != (place in places):
                key.held, key.since = place in places, now
            key.down = key.up = None

    def held(self):
        return [place for place, key in self.keys.items() if key.held]

    def stuck(self, now):
        return [place for place in self.held() if now - self.keys[place].since >= STUCK]

    def tested(self):
        return {place for place, key in self.keys.items() if key.presses} & TESTABLE


def _names(places):
    return ", ".join(NAMES[place] for place in sorted(places, key=_KEYS.index))


class Page:
    """The key tester page. It reads keys only while it is open and its window has the focus."""
    TESTED, HELD, FAULT = 0x2C6350, 0x5EE6A8, 0xFFC46B

    def __init__(self, app):
        from . import gui, inputs
        self.app, self.gui, self.request = app, gui, ipc.Live("test")
        self.led, self.start, self.events, self.active, self.queue = None, 0, None, False, []
        self.answers, self.light, self.size = None, UNKNOWN[0], (scene.BLACKWIDOW_V4.rows, scene.BLACKWIDOW_V4.columns)
        self.monitor = Monitor()
        # The keyboard focus goes to a frame without any of Tk's own key bindings, so no key works the window.
        self.catcher = gui.tk.Frame(app.body, bg=gui.BG)
        self.catcher.place(x=0, y=0, width=1, height=1)
        self.catcher.bindtags((str(self.catcher),))
        self.catcher.bind("<Destroy>", lambda _: self.close())
        try:
            self.events = inputs.KeyEvents()
            limit = ("The system times every press to 1 ms, so all chatter that leaves the keyboard shows."
                     if self.events.exact else "The system is asked every 5 ms, so chatter under about 10 ms can be missed.")
        except RuntimeError:  # Wayland. Tk still gets the presses meant for this window
            limit = "On Wayland, keys that the desktop keeps for itself, such as Win, can't be seen."
            for kind in ("<KeyPress>", "<KeyRelease>"):
                self.catcher.bind(kind, lambda e, down=kind == "<KeyPress>": self.queue.append(
                    (e.time, layout.X11_KEYS.get(e.keycode), down)))
        self.build(limit)
        self.catcher.focus_set()
        self.tick()

    def build(self, limit):
        app, gui, px = self.app, self.gui, self.app.px
        card = app.card("Keys")
        app.button(card, "Start again", self.restart, size=9).place(relx=1, y=0, anchor="ne")
        self.count = app.label(card, "", 16, gui.ACCENT, True)
        self.count.pack(anchor="w")
        trough = gui.tk.Frame(card, bg=gui.RAISED, height=px(6))
        trough.pack(fill="x", pady=(px(4), px(10)))
        self.bar = gui.tk.Frame(trough, bg=gui.ACCENT)
        self.name = app.label(card, "", 12, bold=True)
        self.name.pack(anchor="w")
        self.detail = app.label(card, "", 10, gui.MUTED)
        self.detail.pack(anchor="w")
        self.rollover = app.label(card, "", 10)
        self.rollover.pack(anchor="w", pady=(px(8), 0))

        card = app.card("Faults", column=1)
        self.chatter = app.label(card, "", 10, wraplength=px(400))
        self.chatter.pack(anchor="w")
        self.stuck = app.label(card, "", 10, wraplength=px(400))
        self.stuck.pack(anchor="w", pady=(px(4), px(8)))
        app.label(card, f"Chatter is one press that arrives as two: the key is back within {CHATTER} ms of its release, faster "
                  f"than a finger. {limit}", 9, gui.MUTED, wraplength=px(400)).pack(anchor="w")

        card = self.untested = app.card("Not tested yet", span=2, row=1)
        self.missing = app.label(card, "", 10, wraplength=px(860))
        self.missing.pack(anchor="w")
        silent = "M1 to M6 and Fn work inside the keyboard and never reach the computer, so they can't be tested here."
        if sys.platform == "win32":
            silent += " Windows does not tell Num Enter from Enter."
        app.label(card, silent + " In Gaming Mode (Fn+F10) the keyboard also keeps Win and Menu to itself.", 9, gui.MUTED,
                  wraplength=px(860)).pack(anchor="w", pady=(px(6), 0))

        self.lights = app.card("Lights", span=2, row=2)
        self.choice = None
        self.show_led(None)

    def show_led(self, led):
        """Start an LED test, or end it with None."""
        self.led, self.start = led, time.monotonic()
        self.clear()
        self.untested.grid()
        self.app.choices(self.choice, [(None, "Off"), *((led, led.capitalize()) for led in ("red", "green", "blue", "white")),
                                       ("walk", "One by one"), ("single", "Unknown lights...")], led,
                         lambda led: self.ask_about() if led == "single" else self.show_led(led))
        self.add_hint()
        self.ask()

    def clear(self):
        if self.choice:
            self.choice.destroy()
        self.choice = self.app.line(self.lights)

    def add_hint(self):
        self.hint = self.app.label(self.choice, "", 10, self.gui.MUTED, wraplength=self.app.px(860))
        self.hint.pack(anchor="w", pady=(self.app.px(8), 0))

    def ask(self):
        """Ask the service for the LED test again, or end it. Without this it ends by itself."""
        self.request.publish({"show": self.led, "start": self.start, "stamp": time.monotonic(), "light": self.light})

    # The walk through the unknown lights

    def ask_about(self, light=None):
        """Blink one unknown light and ask where it is: this one, or the next without an answer."""
        if self.answers is None:
            self.answers = load_lights()
        self.places = [place for place in UNKNOWN if place[0] < self.size[0] and place[1] < self.size[1]]
        light = light or next((place for place in self.places if place not in self.answers), None)
        if light is None:
            self.result()
            return
        self.led, self.light, self.start = "single", light, time.monotonic()
        self.clear()
        self.untested.grid_remove()
        app, index = self.app, self.places.index(light)
        app.label(self.choice, f"Light {index + 1} of {len(self.places)}: number {light[0]}.{light[1]} is blinking. "
                  "Where do you see it?", 11, bold=True).pack(anchor="w", pady=(0, app.px(8)))
        app.choices(self.choice, [(answer, answer.capitalize()) for answer in ANSWERS], self.answers.get(light), self.answer)
        self.replies = self.choice.winfo_children()[-1].winfo_children()
        app.choices(self.choice, [(-1, "Back"), (1, "Skip"), (0, "Stop")], None, self.move, 12)
        back, skip, _ = self.choice.winfo_children()[-1].winfo_children()
        back.config(state="normal" if index else "disabled")
        self.add_hint()
        self.ask()

    def answer(self, answer):
        if time.monotonic() - self.start < .3:
            return  # the second half of a double click; nobody has seen this light yet
        self.answers[self.light] = answer
        try:
            save_lights(self.answers)
        except OSError as error:
            self.app.note(f"Could not save the answer: {error.strerror}", self.gui.WARN)
        self.next(self.places[self.places.index(self.light):])

    def move(self, step):
        index = self.places.index(self.light) + step
        if step < 0:
            self.ask_about(self.places[index])
        elif step:
            self.next(self.places[index:])
        else:
            self.result()

    def next(self, places):
        light = next((place for place in places if place not in self.answers), None)
        self.ask_about(light) if light else self.result()

    def result(self):
        """The answers as text to copy."""
        app, gui, text = self.app, self.gui, describe(self.answers)
        self.led = None
        self.ask()
        self.clear()
        self.untested.grid_remove()
        box = gui.tk.Text(self.choice, height=9, wrap="word", font=(gui.FONT, 9), bg=gui.RAISED, fg=gui.TEXT, bd=0,
                          padx=app.px(8), pady=app.px(6), highlightthickness=0, selectbackground=gui.ACCENT,
                          selectforeground=gui.DARK, inactiveselectbackground=gui.ACCENT)
        box.insert("1.0", text)
        box.config(state="disabled")
        box.pack(fill="x")

        def copy():
            app.root.clipboard_clear()
            app.root.clipboard_append(text)
            app.note("Copied")

        def again():
            if not self.answers or gui.messagebox.askyesno("Start over", "Forget all answers and start with the first light?",
                                                           parent=app.root):
                self.answers = {}
                self.ask_about()
        left = [place for place in self.places if place not in self.answers]
        row = app.line(self.choice, 10)
        for title, command in (("Copy", copy), *([("Continue", self.ask_about)] if left else []), ("Start over", again),
                               ("Close", lambda: self.show_led(None))):
            app.button(row, title, command, title == "Copy").pack(side="left", padx=(0, app.px(6)))
        self.add_hint()

    def restart(self):
        self.monitor = Monitor()
        self.active = False  # keys that are down now count as down before the start

    def close(self):
        self.led = None
        self.ask()
        if self.events:
            self.events.close()

    def tick(self):
        """Read the keys and show them. While another window has the focus nothing is read."""
        if not self.catcher.winfo_exists():
            return
        now, focus = time.monotonic(), self.app.root.focus_get()
        events, self.queue = self.events.take() if self.events else self.queue, []
        if focus not in (None, self.catcher):
            self.catcher.focus_set()  # after a click on something that takes the focus
        if focus and not self.active:
            self.monitor.sync(self.events.held() if self.events else (), now)
        elif self.active:  # once more after the focus left: these came before that
            for ms, place, down in events:
                if place in TESTABLE:
                    self.monitor.event(ms, place, down, now)
            if not focus:
                self.monitor.sync((), now)
        self.active = bool(focus)
        if self.led:
            self.ask()
        self.show(now)
        self.catcher.after(33, self.tick)

    def show(self, now):
        gui, monitor = self.gui, self.monitor
        tested, held, stuck = monitor.tested(), monitor.held(), monitor.stuck(now)
        self.count.config(text=f"{len(tested)} of {len(TESTABLE)} tested")
        self.bar.place(relwidth=len(tested) / len(TESTABLE), relheight=1)
        preview = self.app.preview
        x, y = preview.winfo_pointerxy()
        place = self.app.simulator.at(x - preview.winfo_rootx(), y - preview.winfo_rooty()) or monitor.last
        if not self.active:
            self.name.config(text="Paused", fg=gui.WARN)
            self.detail.config(text="Click this window to go on. Keys for other windows are not read.")
        elif place is None:
            self.name.config(text="Press any key", fg=gui.TEXT)
            self.detail.config(text="Point at a key above to see its results. Use the mouse to leave.")
        else:
            key = monitor.key(place)
            self.name.config(text=f"{NAMES[place]}   code {CODES[place]}" if place in TESTABLE else NAMES[place], fg=gui.TEXT)
            self.detail.config(text="The keyboard does not report this key." if place not in TESTABLE
                               else "Not pressed yet" if not key.presses
                               else f"Pressed {key.presses} time{'s' * (key.presses > 1)}, "
                               + ("down now" if key.held else f"held {key.hold:,} ms, longest {key.longest:,} ms"))
        self.rollover.config(text=f"Down now: {len(held)}     Most at once: {monitor.most}")

        chatter = [f"{NAMES[place]} ({key.chatter}x, {key.gap} ms)" for place, key in monitor.keys.items() if key.chatter]
        self.chatter.config(text="Chatter: " + ", ".join(chatter[:6]) + (f" and {len(chatter) - 6} more" * (len(chatter) > 6))
                            if chatter else "No chatter so far", fg=gui.WARN if chatter else gui.TEXT)
        self.stuck.config(text=f"Down for over {STUCK} s: {_names(stuck)}. Stuck, unless you are holding it." if stuck
                          else "No stuck keys", fg=gui.WARN if stuck else gui.TEXT)
        missing = TESTABLE - tested
        self.missing.config(text="Every key works." if not missing else _names(missing) if len(missing) <= 40
                            else "Press every key once. The keys that worked turn green above.")
        self.hint.config(text=self.advice())
        if not self.led:
            for place in self.app.keys:
                self.app.paint(place, None)

    def advice(self):
        if self.led is None and not self.untested.winfo_manager():
            return f"{len(self.answers)} of {len(self.places)} lights answered. Saved in {LIGHTS}"
        if not self.led:
            return "Shows one color on the whole keyboard and mousepad, to find LEDs that are dead or miss a color."
        frame = self.app.live.read() or {}
        self.size = frame.get("size", self.size)
        if self.led == "single":
            for reply in self.replies:
                reply.config(state="normal" if frame.get("ready") else "disabled")
            return ("Look at the keyboard from above, from the front and from both sides. The light goes on and off."
                    if frame.get("ready") else "The lights are not connected, so there is nothing to see yet.")
        if not frame.get("ready"):
            return "The lights are not connected, so this shows on screen only."
        if self.led != "walk":
            return f"Every key and the mousepad should be {self.led}. A key that is dark or has another color has a bad LED."
        on = next((NAMES[place] for place in NAMES if frame["keys"][place[0]][place[1]]), None)
        return f"Now: {on}" if on else "Now: mousepad" if any(frame["pad"]) else (
            "Now: positions beside the keys, such as the light bar. Some of them have no LED.")

    def color(self, place, value):
        """What the on-screen keyboard shows for a key instead of `value`, the color of its light."""
        if self.led:
            return value
        if place not in TESTABLE:
            return 0
        key = self.monitor.keys.get(place)
        if not key:
            return None
        return (self.FAULT if key.chatter or place in self.monitor.stuck(time.monotonic()) else
                self.HELD if key.held else self.TESTED if key.presses else None)
