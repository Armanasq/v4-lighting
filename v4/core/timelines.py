"""Timelines: how a layer of a look changes by itself, once or over and over, while something holds or when something happens.

A layer in looks.json can have, see looks.py:
  "timeline": {"begin": 1, "middle": 4, "end": .5,       seconds of each part, 0 if missing. At a look's tempo, like its patterns
               "frames": {"opacity": [{"at": 0, "value": 0, "curve": "soft"}, {"at": 1, "value": 1}], "color 1": [...], "scale": [...]},
               "once": true, "leave": "end", "event": {"key": "W"}, "toggle": true, "again": "copy"}
  frames  what the layer has at moments since its beginning, for "opacity", any parameter of its pattern, or "color 1" to "color 64" of its colors.
          "curve", one of CURVES, is the way to the next one. Before the first and after the last it stays as it is there
  once    the middle comes once. Missing: over and over
  leave   "finish": when it has to go, the round of the middle that runs is finished, and then the end comes. "end": the end comes at once. Missing: finish
  event   it starts when that happens: {"key": a name of core/layout.py, or "" for any}, or {"name": what a program sends}. Missing: when the layer shows
  toggle  the next event lets it go, and until then the middle comes over and over. Missing: each event plays all parts once
  again   what an event does that comes before it is over: "restart", "copy" (a second one on top, at most COPIES) or "ignore". Missing: restart
While "only" of the layer (core/signals.py) does not hold, nothing starts, and what plays has to go.

What a newer version adds is kept and changes nothing. No clock here: whoever plays it says how many seconds went by.
"""
import itertools
import sys

from .color import gradient

PARTS = "begin", "middle", "end"
CURVES = {"line": lambda t: t, "soft": lambda t: t * t * (3 - 2 * t), "slow start": lambda t: t * t, "slow end": lambda t: t * (2 - t), "hold": lambda t: 0.}
LEAVE, AGAIN = ("finish", "end"), ("restart", "copy", "ignore")
LONGEST = 3600.  # seconds of one part
FRAMES = 64      # moments of one value, and as many values
COPIES = 4       # of one layer at the same time. The engine has room for 16 layers in all
_numbers = itertools.count(1)


def _number(value, low=-sys.float_info.max, high=sys.float_info.max):
    return type(value) in (int, float) and low <= value <= high  # false for NaN too


def is_color(name):
    """Whether the value of this name is a color."""
    return name == "background" or place(name) is not None


def place(name):
    """Which color of the layer "color 3" is, from 0, or None."""
    word, _, number = name.partition(" ")
    return int(number) - 1 if word == "color" and number.isascii() and number.isdigit() and 1 <= int(number[:3]) <= 64 and len(number) < 3 else None


def fits(name, value):
    """Whether the value of this name can be this."""
    return type(value) is int and 0 <= value <= 0xFFFFFF if is_color(name) else _number(value)


def valid(line):
    """Whether this can be played. What a later version may add is no fault."""
    def moments(name, found):
        return (isinstance(name, str) and isinstance(found, list) and 1 <= len(found) <= FRAMES and all(
            isinstance(one, dict) and _number(one.get("at"), 0, 3 * LONGEST) and isinstance(one.get("curve", ""), str) and fits(name, one.get("value")) for one in found)
            and all(a["at"] <= b["at"] for a, b in zip(found, found[1:])))
    if not isinstance(line, dict) or not all(_number(line.get(part, 0), 0, LONGEST) for part in PARTS) or not sum(line.get(part, 0) for part in PARTS):
        return False
    frames, event = line.get("frames", {}), line.get("event", {})
    return (isinstance(frames, dict) and len(frames) <= FRAMES and all(moments(*one) for one in frames.items())
            and isinstance(event, dict) and all(isinstance(event.get(key, ""), str) for key in ("key", "name"))
            and all(type(line.get(key, False)) is bool for key in ("once", "toggle")) and all(isinstance(line.get(key, ""), str) for key in ("leave", "again")))


def between(a, b, share, color):
    if color:
        return int.from_bytes(bytes(gradient([a, b], share)), "big")
    return a + (b - a) * share


def value(found, at, color):
    """What the moments `found` say `at` seconds after the beginning."""
    after = next((i for i, one in enumerate(found) if one["at"] > at), len(found))
    if not 0 < after < len(found):
        return found[min(after, len(found) - 1)]["value"]
    a, b = found[after - 1], found[after]
    return between(a["value"], b["value"], CURVES.get(a.get("curve"), CURVES["line"])((at - a["at"]) / (b["at"] - a["at"])), color)


def put(layer, values, pattern):
    """The layer with these {name: value}. What its pattern, as engine/native.py describes it, does not have is left out."""
    layer, colors = dict(layer), None
    for name, one in values.items():
        number = place(name)
        if number is not None:
            colors = colors or list(layer.get("colors") or pattern.colors)
            colors += colors[-1:] * (number + 1 - len(colors))
            colors[number] = one
        elif name == "opacity" or name in pattern.parameters:
            layer[name] = one
    return {**layer, "colors": colors} if colors else layer


def moment(line, at):
    """{name: value} `at` seconds after the beginning."""
    return {name: value(found, at, is_color(name)) for name, found in line.get("frames", {}).items()}


class Run:
    """A timeline as it plays, and its copies on top: `plays` has [number, seconds since its beginning, whether the middle comes again] of each."""
    def __init__(self):
        self.plays, self.held = [], False
        self.share, self.bars = 1., {}  # for engine/player.py: how full its signal was last, and the lights of a bar

    def _start(self, stays):
        self.plays.append([next(_numbers), 0., stays])

    def _leave(self, line):
        ends = line.get("begin", 0) + line.get("middle", 0)
        for play in self.plays:
            play[2] = False
            if line.get("leave") == "end":
                play[1] = max(play[1], ends)

    def step(self, line, passed, holds, events):
        """`passed` seconds later: `holds` says whether the layer may show, and `events` how often its event came. Two in one picture start one play."""
        begin, middle, end = (line.get(part, 0) for part in PARTS)
        for play in self.plays:
            play[1] += passed
            if play[2] and play[1] >= begin + middle:
                play[1] = begin + ((play[1] - begin) % middle if middle else 0)
        self.plays = [play for play in self.plays if play[1] < begin + middle + end or play[2]]
        came, self.held = holds and not self.held, holds
        if "event" not in line:
            stays = not line.get("once")
            if not holds:
                self._leave(line)
            elif came:
                if self.plays and self.plays[-1][1] < begin + middle:  # it was only about to go
                    self.plays[-1][2] = stays
                else:
                    self.plays = []
                    self._start(stays)
        elif not holds:
            self._leave(line)
        elif line.get("toggle"):
            for _ in range(events % 2):
                if any(play[2] for play in self.plays):
                    self._leave(line)
                else:
                    self.plays = []
                    self._start(True)
        elif events:
            if line.get("again") == "copy":
                self._start(False)
                self.plays = self.plays[-COPIES:]
            elif line.get("again") != "ignore" or not self.plays:
                self.plays = []
                self._start(False)
        self.plays = [play for play in self.plays if play[1] < begin + middle + end or play[2]]
