"""The drums of a song live in the wall. Each has its own place there, comes out when it is struck and sinks back, and between beats it is dark.

Light comes about a tenth of a second after its sound if one waits for the sound: too late for eye and ear to take them for one thing. So nothing here waits. The beat of
native/music.c goes on by itself between two drums, and `Pattern` learns on which sixteenths of the last bars each drum fell. What a strip shows is worked out for the moment
at which it will be seen, `early` seconds from now. That holds only for music with a steady beat whose drums come back bar after bar. Where they do not, `trust` is low, and the
drums only show themselves half and softly after they were heard, which is late and does not pretend otherwise.

A drum that stops without warning is still foreseen once: the light strikes into the silence, and then it knows.
"""
import math

import numpy as np

from ..core import pictures
from . import made

DRUMS = "kick", "snare", "hat"
STEPS = 16                # of four beats
HEARD = .013              # seconds from a drum to its count as measured by tests/drummer_check.py
LEARNS, FORGETS = .45, .6  # how much of a strike counts at once, and what is left of it after a bar without
EXPECTED = .55            # this well known, a strike is foreseen
APART = {"kick": .42, "snare": .42, "hat": .62}   # seconds at least from one light of a drum to the next: under 2.4 a second
AHEAD = .03               # seconds that a strip is told earlier: on average half a picture of it passes until the next one, and a light that rises is noticed on the way up
TOGETHER = .34            # and from one to the next of two drums that are at the same place
RISES, FALLS = .035, {"kick": .20, "snare": .15, "hat": .11}
WIDE = {"kick": 88., "snare": 62., "hat": 46.}    # mm to each side of its middle until half of the light is gone, at its largest
AIR = 2400.               # mm/s of the front that a drum throws over the desk
WALK = 32                 # beats from one end of the wall to the other
SILENT = .16              # seconds without any sound after which nothing more is foreseen but what was already on its way


class Pattern:
    """Where in the bar each drum falls, and when it will."""
    def __init__(self):
        self.beats, self.tempo, self.last, self.trust = 0., 0., None, 0.
        self.known, self.off = {d: np.zeros(STEPS) for d in DRUMS}, {d: np.zeros(STEPS) for d in DRUMS}
        self.counts, self.struck, self.passed = None, {d: np.zeros(STEPS, bool) for d in DRUMS}, 0
        self.hits, self.silent, self.sent = [], 0., {d: [] for d in DRUMS}

    def hear(self, now, m):
        """Take in what music.c says at this moment."""
        gone = min(max(now - self.last, 0.), .25) if self.last is not None else 0.
        self.last, self.hits = now, []
        steady = 30 <= m.tempo <= 400 and 0 <= m.beat <= 1 and 0 <= m.sure <= 1   # and no damaged number
        self.silent = 0. if m.level >= .01 else self.silent + gone
        if steady:
            if abs(self.tempo - m.tempo) > .08 * m.tempo:
                self._forget()
            self.tempo = m.tempo
        self.beats += gone * self.tempo / 60
        if steady:
            off = (m.beat - self.beats + .5) % 1 - .5
            self.beats += off if abs(off) > .3 else off * min(1., 6 * gone)
        counts = {d: getattr(m, d + "s") for d in DRUMS}
        for d in DRUMS if self.counts and self.tempo else ():
            if counts[d] != self.counts[d]:
                self._strike(d, self.beats - HEARD * self.tempo / 60)
        if self.counts:
            self.hits = [d for d in DRUMS if counts[d] != self.counts[d]]
        self.counts = counts
        # A step counts as missed only when its drum could have been heard
        step = math.floor((self.beats - .20) * STEPS / 4)
        while self.passed < step and self.tempo:
            self.passed += 1
            i = self.passed % STEPS
            for d in DRUMS:
                if not self.struck[d][i]:
                    self.known[d][i] *= FORGETS
                self.struck[d][(i + STEPS // 2) % STEPS] = False
        firm = [v for d in DRUMS[:2] for v in self.known[d] if v > .2]
        self.trust = min(1., m.sure * 1.6) * (float(np.mean(firm)) if firm else 0.) if self.tempo and steady else 0.

    def _forget(self):
        for d in DRUMS:
            self.known[d][:], self.off[d][:], self.struck[d][:] = 0, 0, False
        self.passed = math.floor(self.beats * STEPS / 4)

    def _strike(self, d, at):
        step = round(at * STEPS / 4)
        i = step % STEPS
        self.struck[d][i] = True
        self.off[d][i] += .3 * (at * STEPS / 4 - step - self.off[d][i])
        self.known[d][i] += LEARNS * (1 - self.known[d][i])

    def near(self, d, now, seen, beside=()):
        """[(when, strength)] of the strikes of this drum from a second before `seen` to `seen`, as foreseen at `now`. Those already sent stay as they are.
        `beside`: drums that are at the same place now, so that they and this one together must not flash too often."""
        if self.tempo and (self.silent < SILENT):
            at = self.beats + (seen - now) * self.tempo / 60   # in beats, at the moment when it will be seen
            for step in range(math.floor(at * STEPS / 4) - 1, math.floor(at * STEPS / 4) + 2):
                i, there = step % STEPS, (step + self.off[d][step % STEPS]) * 4 / STEPS
                when = seen - (at - there) * 60 / self.tempo
                if self.known[d][i] >= EXPECTED and when <= seen + .5 / 60 and when > seen - .09 and all(abs(when - w) >= APART[d] for w, _ in self.sent[d]) and all(abs(when - w) >= TOGETHER for b in beside for w, _ in self.sent[b]):
                    self.sent[d].append((when, float(self.known[d][i])))
        self.sent[d] = [(w, s) for w, s in self.sent[d] if w > seen - 1.5]
        return self.sent[d]


def swells(after, falls):
    """How far a drum is out so many seconds after it was struck: at once, and back like a skin that is struck."""
    return np.where(after < 0, 0., np.minimum(1, after / RISES) * np.exp(-np.maximum(after - RISES, 0) / falls))


class Show(made.Base):
    def __init__(self, stage):
        self.pattern, self.now, self.late, self.fresh = Pattern(), None, {d: [] for d in DRUMS}, None
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        self.x, self.y, self.z = stage.spots.T
        self.ring, self.wall, self.floor, self.desk = (stage.on(where) for where in (made.RING, made.WALL, made.FLOOR, made.DESK))
        self.reach = stage.width / 2 - 110.
        self.leads = np.unique(stage.early)

    def music(self, now):
        self.fresh = now

    def places(self, beats):
        """(x, z) of each drum. Kick and snare walk along the wall in opposite ways, the hat goes to and fro above the monitor."""
        turn = math.cos(math.pi * beats / WALK)
        top = self.z[self.ring].max() if len(self.ring) else 0.
        side = self.x[self.ring].max() if len(self.ring) else self.reach
        return {"kick": (-self.reach * turn, 0.), "snare": (self.reach * turn, 0.), "hat": (.8 * side * math.sin(math.pi * beats / WALK * 2), top)}

    def colors(self, now, locked):
        if self.fresh is not None:
            self.pattern.hear(now, self.fresh)
            for d in self.pattern.hits:
                if not self.late[d] or now - self.late[d][-1] >= APART[d]:
                    self.late[d] = [*self.late[d][-3:], now]
        light, size = np.zeros((len(self.x), 3)), self.values["scale"] / 100
        sure = float(np.clip((self.pattern.trust - .35) / .2, 0, 1))
        places = self.places(self.pattern.beats)
        meet = abs(places["kick"][0] - places["snare"][0]) < 3 * size * WIDE["kick"]
        beside = {"kick": ("snare",) * meet, "snare": ("kick",) * meet, "hat": ()}
        color = {d: pictures.linear(self.palette[min(i, len(self.palette) - 1)]) for i, d in enumerate(DRUMS)}
        for lead in self.leads:
            seen, at = now + lead + AHEAD * (lead > 0), np.flatnonzero(self.stage.early == lead)
            for d in DRUMS:
                foreseen = self.pattern.near(d, now, seen, beside[d]) if sure else []
                self._drum(light, at, d, places[d], seen, foreseen, sure, size, color[d])
        out = self.sent(np.clip(light, 0, 1))
        below = int(self.values["background"])
        out[:, :3] = np.maximum(out[:, :3], np.array((below >> 16 & 255, below >> 8 & 255, below & 255)) / 255)
        return out

    def _drum(self, light, at, d, place, seen, foreseen, sure, size, color):
        x, z = place
        on = at[self.stage.shines[at] == (made.RING if d == "hat" and len(self.ring) else made.WALL)]
        if not len(self.ring) and not len(self.wall):
            on = at      # only keyboards: there the drums live among the keys
        desk = at[self.stage.shines[at] == made.DESK]
        out = sum((s * swells(seen - w, FALLS[d]) for w, s in foreseen), 0.) * sure
        soft = sum((swells((seen - w) / 3, FALLS[d]) for w in self.late[d]), 0.) * (1 - sure) * .22
        for level in (min(1., out), min(.3, soft)):
            if level < .004:
                continue
            wide = WIDE[d] * size * (.55 + .45 * level)
            away = np.abs(self.x[on] - x) if d != "hat" or not len(self.ring) else np.hypot(self.x[on] - x, self.z[on] - z)
            body = level * np.exp(-(away / wide) ** 2 * math.log(2))
            hot = (level * body) ** 2
            light[on] += color * body[:, None] + hot[:, None] * (1 - color) * .55   # struck hard its middle is nearly white
        # What it throws over the desk: a front that comes from its place in the wall to the user
        if len(desk) and len(self.wall):
            far = np.hypot(self.x[desk] - x, self.y[desk] + self.stage.depth / 2)
            strength = {"kick": .8, "snare": .55, "hat": .0}[d]
            for w, s in foreseen:
                light[desk] += (strength * s * sure * swells(seen - w - far / AIR, .07) * np.exp(-far / 520))[:, None] * color
        if d == "kick" and out > .01:
            floor = at[self.stage.shines[at] == made.FLOOR]
            light[floor] += (.5 * out * float(self.fresh.energy > .55 if self.fresh is not None else 0)) * color
