"""Presses made on screen: by clicking the keyboard in the window, or by a demo that runs by itself."""
import itertools
import math
import random
from dataclasses import replace

from ..core import ipc, layout, scene
from .window import MUTED

_LETTERS = {**{label.lower(): (row, column) for label, row, column, *_ in layout.KEYS if len(label) == 1 and column < 15},
            " ": (5, 7)}
_SPOTS = {(row, column): (x + width / 2, row) for _, row, column, x, width, *_ in layout.KEYS}  # in key units


def _typing():
    return itertools.cycle(_LETTERS[letter] for letter in "the quick brown fox jumps over the lazy dog  ")


def _wave():
    """Left to right in a sine curve, always the key nearest to it."""
    path = [min(_SPOTS, key=lambda p: math.dist(_SPOTS[p], (x, 2.5 + 2.5 * math.sin(x / 2)))) for x in range(1, 24)]
    return itertools.cycle([place for place, _ in itertools.groupby(path)])


def _random():
    while True:
        yield random.choice(list(_SPOTS))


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
