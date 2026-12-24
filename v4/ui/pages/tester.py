"""The key tester page: which keys work, chatter, stuck keys, dead LEDs, and where the unknown lights are."""
import json
import sys
import time
import tkinter as tk
from tkinter import messagebox
from types import SimpleNamespace

from ...core import ipc, keys, layout, scene, settings
from ..window import ACCENT, BG, DARK, FONT, MUTED, RAISED, TEXT, WARN

# Milliseconds from a key's release to its next press, below which both came from one press. Switch contacts settle
# within about 5 ms and worn ones can take a few times that. One finger taps at most about 10 times a second, which
# leaves some 50 ms between release and press. Measuring from the release also finds bounce at the end of a long hold.
CHATTER = 30
STUCK = 10  # seconds down before a key is called stuck; nobody holds one that long just to test it
# The frame has more lights than the table has keys, and nobody has written down where they are, so the page asks.
# OpenRGB names columns 0 to 8 of rows 6 and 7 the left and right underglow: one question each. Then the rest, one by one.
UNKNOWN = [(row, column) for row in range(scene.BLACKWIDOW_V4.rows) for column in range(scene.BLACKWIDOW_V4.columns)
           if (row, column) not in {key[1:3] for key in layout.KEYS}]
RUNS = [tuple((row, column) for column in range(9)) for row in (6, 7)]
RUN_ANSWERS = ("left edge, front to back", "left edge, back to front", "nothing lit",
               "right edge, front to back", "right edge, back to front", "somewhere else")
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


# What the user saw of the unknown lights. A question is a tuple of places: one of RUNS or a single light

def _id(question):
    return str(question[0][0]) if len(question) > 1 else "%d.%d" % question[0]


def _replies(question):
    return RUN_ANSWERS if len(question) > 1 else ANSWERS


def _others(answers):
    """The questions of the second part: every light the first part did not settle."""
    settled = {place for run in RUNS if answers.get(run) != "somewhere else" for place in run}
    return [(place,) for place in UNKNOWN if place not in settled]


def load_lights():
    """The answers so far: {question: answer}. Empty if there is no file or it is damaged."""
    try:
        saved = json.loads(LIGHTS.read_text(encoding="utf-8"))
        return {question: saved[_id(question)] for question in [*RUNS, *((place,) for place in UNKNOWN)]
                if saved.get(_id(question)) in _replies(question)}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def save_lights(answers):
    settings.write(LIGHTS, json.dumps({_id(question): answers[question] for question in sorted(answers)}, indent=0))


def describe(answers):
    """The answers as text to send to somebody."""
    lines = [f"{scene.BLACKWIDOW_V4.name}, lights that are not in the key table, as row.column from 0"]
    lines += [f"{run[0][0]}.0 to {run[0][0]}.8: {answers.get(run, 'not answered')}" for run in RUNS]
    for answer in (*ANSWERS, None):
        places = [_id(question) for question in _others(answers) if answers.get(question) == answer]
        if places:
            lines.append(f"{answer or 'not answered'} ({len(places)}): {' '.join(places)}")
    return "\n".join(lines)


class Monitor:
    """What the presses so far say about each key. Positions and times only, gone when the page closes."""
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
            return  # but when the key was down before the page opened, take any keyboard's word that it is up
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


def _list(names, limit):
    return ", ".join(names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


def _names(places, limit=99):
    return _list([NAMES[place] for place in sorted(places, key=list(NAMES).index)], limit)


class Page:
    """The key tester page. It reads keys only while it is open and its window has the focus."""
    TESTED, HELD, FAULT = 0x2C6350, 0x5EE6A8, 0xFFC46B

    def __init__(self, app):
        self.app, self.request = app, ipc.Live("test")
        self.led, self.start, self.events, self.active, self.queue = None, 0, None, False, []
        self.other = ""  # the keyboard of the last press, if it was not this one
        self.asking = False  # whether the page shows the questions about unknown lights or their result
        self.answers, self.question, self.size = None, (), (scene.BLACKWIDOW_V4.rows, scene.BLACKWIDOW_V4.columns)
        self.monitor = Monitor()
        # The keyboard focus goes to a frame without any of Tk's own key bindings, so no key works the window.
        self.catcher = tk.Frame(app.body, bg=BG)
        self.catcher.place(x=0, y=0, width=1, height=1)
        self.catcher.bindtags((str(self.catcher),))
        self.catcher.bind("<Destroy>", lambda _: self.close())
        try:
            self.events = keys.KeyEvents()
            limit = ("The system times every press to 1 ms, so all chatter that leaves the keyboard shows."
                     if self.events.exact else "The system is asked every 5 ms, so chatter under about 10 ms can be missed.")
        except RuntimeError:  # Wayland. Tk still gets the presses meant for this window
            limit = "On Wayland, keys that the desktop keeps for itself, such as Win, can't be seen."
            for kind in ("<KeyPress>", "<KeyRelease>"):
                self.catcher.bind(kind, lambda e, down=kind == "<KeyPress>": self.queue.append(
                    (e.time, layout.X11_KEYS.get(e.keycode), down, "")))
        self.build(limit)
        self.catcher.focus_set()
        self.catcher.after_idle(self.tick)  # when the window knows about this page

    def build(self, limit):
        app, px = self.app, self.app.px
        card = app.card("Keys")
        self.cards = [card]  # what makes room for the questions about unknown lights
        app.button(card, "Start again", self.restart, size=9).place(relx=1, y=0, anchor="ne")
        self.count = app.label(card, "", 16, ACCENT, True)
        self.count.pack(anchor="w")
        trough = tk.Frame(card, bg=RAISED, height=px(6))
        trough.pack(fill="x", pady=(px(4), px(10)))
        self.bar = tk.Frame(trough, bg=ACCENT)
        row = app.line(card)
        self.name = app.label(row, "", 12, bold=True)
        self.name.pack(side="left")
        self.rollover = app.label(row, "", 10)
        self.rollover.pack(side="right")
        self.detail = app.label(card, "", 10, MUTED)
        self.detail.pack(anchor="w")
        self.source = app.label(card, "", 9, wraplength=px(400))
        self.source.pack(anchor="w", pady=(px(8), 0))

        card = app.card("Faults", column=1)
        self.cards.append(card)
        self.chatter = app.label(card, "", 10, wraplength=px(400))
        self.chatter.pack(anchor="w")
        self.stuck = app.label(card, "", 10, wraplength=px(400))
        self.stuck.pack(anchor="w", pady=(px(4), px(8)))
        app.label(card, f"Chatter is one press that arrives as two: the key is back within {CHATTER} ms of its release, faster "
                  f"than a finger. {limit}", 9, MUTED, wraplength=px(400)).pack(anchor="w")

        card = app.card("Not tested yet", span=2, row=1)
        self.cards.append(card)
        self.missing = app.label(card, "", 10, wraplength=px(860))
        self.missing.pack(anchor="w")
        silent = "M1 to M6 and Fn work inside the keyboard and never reach the computer, so they can't be tested here."
        if sys.platform == "win32":
            silent += " Windows does not tell Num Enter from Enter."
        app.label(card, silent + " In Gaming Mode (Fn+F10) the keyboard also keeps Win and Menu to itself.", 9, MUTED,
                  wraplength=px(860)).pack(anchor="w", pady=(px(6), 0))

        self.lights = app.card("Lights", span=2, row=2)
        self.choice = None
        self.show_led(None)

    def show_led(self, led):
        """Start an LED test, or end it with None."""
        self.led, self.start = led, time.monotonic()
        self.clear(asking=False)
        self.app.choices(self.choice, [(None, "Off"), *((led, led.capitalize()) for led in ("red", "green", "blue", "white")),
                                       ("walk", "One by one"), ("lights", "Unknown lights...")], led,
                         lambda led: self.survey(RUNS) if led == "lights" else self.show_led(led))
        self.add_hint()
        self.ask()

    def clear(self, asking):
        self.asking = asking
        for card in self.cards:
            card.grid_remove() if asking else card.grid()
        if self.choice:
            self.choice.destroy()
        self.choice = self.app.line(self.lights)

    def add_hint(self):
        self.hint = self.app.label(self.choice, "", 10, MUTED, wraplength=self.app.px(860))
        self.hint.pack(anchor="w", pady=(self.app.px(8), 0))

    def ask(self):
        """Ask the service for the LED test again, or end it. Without this it ends by itself."""
        self.request.publish({"show": self.led, "start": self.start, "stamp": time.monotonic(), "lights": self.question})

    # The walk through the unknown lights

    def survey(self, questions):
        """Ask the questions that have no answer yet, as far as the driver reaches these lights."""
        if self.answers is None:
            self.answers = load_lights()
        self.questions = [q for q in questions if q[-1][0] < self.size[0] and q[-1][1] < self.size[1]]
        self.next(self.questions)

    def next(self, questions):
        question = next((q for q in questions if q not in self.answers), None)
        self.pose(question) if question else self.result()

    def pose(self, question):
        app, index, replies = self.app, self.questions.index(question), _replies(question)
        self.led, self.question, self.start = "lights", question, time.monotonic()
        self.clear(asking=True)
        app.label(self.choice, f"Question {index + 1} of {len(self.questions)}.  " + (
            f"Nine lights go on one after another (row {question[0][0]}). Where, and which way?" if len(question) > 1
            else f"One light is blinking (number {_id(question)}). Where do you see it?"), 11, bold=True).pack(anchor="w")
        self.replies = []
        for part in (replies[:3], replies[3:]) if len(question) > 1 else (replies,):
            app.choices(self.choice, [(reply, reply.capitalize()) for reply in part], self.answers.get(question), self.answer, 8)
            self.replies += self.choice.winfo_children()[-1].winfo_children()
        app.choices(self.choice, [(-1, "Back"), (1, "Skip"), (0, "Stop")], None, self.move, 14)
        back, *_ = self.choice.winfo_children()[-1].winfo_children()
        back.config(state="normal" if index else "disabled")
        self.add_hint()
        self.ask()

    def answer(self, answer):
        if time.monotonic() - self.start < .3:
            return  # the second half of a double click; nobody has seen this light yet
        self.answers[self.question] = answer
        try:
            save_lights(self.answers)
        except OSError as error:
            self.app.note(f"Could not save the answer: {error.strerror}", WARN)
        self.move(1)

    def move(self, step):
        """Back to the question before, on to the next open one, or stop with 0."""
        index = self.questions.index(self.question) + step
        if step < 0:
            self.pose(self.questions[index])
        elif step:
            self.next(self.questions[index:])
        else:
            self.result()

    def result(self):
        """The answers as text to copy."""
        app, text = self.app, describe(self.answers)
        self.led = None
        self.ask()
        self.clear(asking=True)
        box = tk.Text(self.choice, height=13, wrap="word", font=(FONT, 9), bg=RAISED, fg=TEXT, bd=0,
                          padx=app.px(8), pady=app.px(6), highlightthickness=0, selectbackground=ACCENT,
                          selectforeground=DARK, inactiveselectbackground=ACCENT)
        box.insert("1.0", text)
        box.config(state="disabled")
        box.pack(fill="x")

        def copy():
            app.root.clipboard_clear()
            app.root.clipboard_append(text)
            app.note("Copied")

        def again():
            if messagebox.askyesno("Start over", "Forget all answers and start with the first question?", parent=app.root):
                self.answers = {}
                self.survey(RUNS)
        others = _others(self.answers)
        open_runs, open_others = ([q for q in part if q not in self.answers] for part in (RUNS, others))
        row = app.line(self.choice, 10)
        for shown, title, command in (
                (True, "Copy", copy), (open_runs, "Continue", lambda: self.survey(RUNS)),
                (open_others and not open_runs, f"Ask about the other {len(open_others)} lights", lambda: self.survey(others)),
                (self.answers, "Start over", again), (True, "Close", lambda: self.show_led(None))):
            if shown:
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
            for ms, place, down, other in events:
                if place in TESTABLE:
                    self.monitor.event(ms, place, down, now, other)
                    if down:
                        self.other = other
            if not focus:
                self.monitor.sync((), now)
        self.active = bool(focus)
        if self.led:
            self.ask()
        self.show(now)
        self.catcher.after(33, self.tick)

    def show(self, now):
        monitor = self.monitor
        tested, held, stuck = monitor.tested(), monitor.held(), monitor.stuck(now)
        self.count.config(text=f"{len(tested)} of {len(TESTABLE)} tested")
        self.bar.place(relwidth=len(tested) / len(TESTABLE), relheight=1)
        preview = self.app.preview
        x, y = preview.winfo_pointerxy()
        place = self.app.simulator.at(x - preview.winfo_rootx(), y - preview.winfo_rooty()) or monitor.last
        if not self.active:
            self.name.config(text="Paused", fg=WARN)
            self.detail.config(text="Click this window to go on. Keys for other windows are not read.")
        elif place is None:
            self.name.config(text="Press any key", fg=TEXT)
            self.detail.config(text="Point at a key above to see its results. Use the mouse to leave.")
        else:
            key = monitor.key(place)
            self.name.config(text=f"{NAMES[place]}   code {CODES[place]}" if place in TESTABLE else NAMES[place], fg=TEXT)
            self.detail.config(text="The keyboard does not report this key." if place not in TESTABLE
                               else "Not pressed yet" if not key.presses
                               else f"Pressed {key.presses} time{'s' * (key.presses > 1)}, "
                               + ("down now" if key.held else f"held {key.hold:,} ms, longest {key.longest:,} ms"))
        self.rollover.config(text=f"Down now: {len(held)}     Most at once: {monitor.most}")

        self.source.config(fg=WARN if self.other else MUTED, text=(
            f"Not counted, it came from another keyboard: {self.other[:40]}" if self.other
            else "Only this keyboard counts, not the laptop's own." if self.events and self.events.apart
            else "Keys of every keyboard count, also the laptop's own. They can't be told apart here."))

        chatter = [f"{NAMES[place]} ({key.chatter}x, {key.gap} ms)" for place, key in monitor.keys.items() if key.chatter]
        self.chatter.config(text="Chatter: " + _list(chatter, 4) if chatter else "No chatter so far", fg=WARN if chatter else TEXT)
        self.stuck.config(text=f"Down for over {STUCK} s: {_names(stuck, 4)}. Stuck, unless you hold it." if stuck
                          else "No stuck keys", fg=WARN if stuck else TEXT)
        missing = TESTABLE - tested
        self.missing.config(text="Every key works." if not missing else _names(missing) if len(missing) <= 30
                            else "Press every key once. The keys that worked turn green above.")
        self.hint.config(text=self.advice())
        if not self.led:
            for place in self.app.keys:
                self.app.paint(place, None)

    def advice(self):
        if self.asking and not self.led:
            return f"Saved in {LIGHTS}" if self.answers else "Nothing answered yet."
        if not self.led:
            return "Shows one color on the whole keyboard and mousepad, to find LEDs that are dead or miss a color."
        frame = self.app.live.read() or {}
        if frame.get("ready"):
            self.size = frame.get("size", self.size)
        if self.led == "lights":
            for reply in self.replies:
                reply.config(state="normal" if frame.get("ready") and frame["style"] == "test" else "disabled")
            return ("Look from above, from the front and from both sides. The front is the side near you. It repeats until "
                    "you answer." if frame.get("ready") else "The lights are not connected, so there is nothing to see yet.")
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
