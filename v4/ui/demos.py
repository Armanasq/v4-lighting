"""Demos that press keys by themselves, so an effect that reacts to keys can be judged without typing."""
import itertools
import math
import random

from ..core import layout
from .window import MUTED

_SPOTS = {(row, column): (x + width / 2, row) for _, row, column, x, width, *_ in layout.KEYS}  # in key units
_LETTERS = {**{label.lower(): (row, column) for label, row, column, *_ in layout.KEYS if len(label) == 1 and column < 15},
            " ": (5, 7)}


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


class Demos:
    """Runs one demo at a time. It lives in the window, so it can't outlive it, and presses keys for the lights only."""
    def __init__(self, app):
        self.app, self.demo, self.timer = app, None, None
        self.rate = 5  # presses per second

    def controls(self, parent):
        """One row for the page of any style that reacts to keys."""
        app = self.app
        row = app.line(parent, 10)
        left, right = app.line(row), app.line(row)
        left.pack(side="left", fill="none")
        right.pack(side="right", fill="x", expand=True, padx=(app.px(40), 0))
        app.label(left, "Let it play by itself", 10, MUTED).pack(anchor="w")
        app.choices(left, [(None, "Off"), *((demo, text) for demo, (text, _) in DEMOS.items())], self.demo, self.play, 4)

        def rate(position):
            self.rate = round(1 + position * 19 / 10000)
            return f"{self.rate} per second ({self.rate * 12} words per minute)"
        app.slider(right, "Demo speed", round((self.rate - 1) * 10000 / 19), rate, top=0)

    def play(self, demo):
        """Start a demo, or stop with None. Leaving the page stops it too."""
        self.demo, self.page = demo, self.app.page
        self.keys = DEMOS[demo][1]() if demo else None
        if self.timer:
            self.app.root.after_cancel(self.timer)
        self.step()
        self.app.show(self.page)

    def step(self):
        self.timer = None
        if self.app.page != self.page:
            self.demo = None
        if self.demo:
            self.app.presses.send(next(self.keys))
            self.timer = self.app.root.after(round(1000 / self.rate), self.step)
