"""The drums of a song live in the wall. Each has its own place there, comes out when it is struck and sinks back, and between beats it is dark.

    kick     swells out over a third of the wall, up to the lower corner of the monitor
    snare    answers on the other side and jumps over to the monitor: its light runs up that side of the ring
    hat      a few sparks, over the monitor and among the keys
    bass     a note that is held lies on the floor. It comes and goes slowly, so it need not be foreseen

Light comes about a tenth of a second after its sound if one waits for the sound: too late for eye and ear to take them for one thing. So nothing here waits. The beat of
native/music.c goes on by itself between two drums, and `Pattern` learns on which sixteenths of the last bars each drum fell. What a strip shows is worked out for the moment
at which it will be seen, `early` seconds from now. That holds only for music with a steady beat whose drums come back bar after bar. Where they do not, `trust` is low, and the
drums only show themselves half and softly after they were heard, which is late and does not pretend otherwise.

A drum that stops without warning is still foreseen once: the light strikes into the silence, and then it knows.
"""
import math
import random

import numpy as np

from ..core import pictures
from . import made

DRUMS = "kick", "snare", "hat"
BASS = 16                 # the lowest keys that native/music.c listens to, C2 to D#3
STEPS = 16                # of four beats
HEARD = .013              # seconds from a drum to its count as measured by tests/drummer_check.py
LEARNS, FORGETS = .45, .6  # how much of a strike counts at once, and what is left of it after a bar without
EXPECTED = .55            # this well known, a strike is foreseen
APART = {"kick": .42, "snare": .42, "hat": .62}   # seconds at least from one light of a drum to the next: under 2.4 a second
AHEAD = .042              # seconds that a strip is told earlier: on average half a picture of it passes until the next one, and a light that rises is noticed only when it is half up
TOGETHER = .34            # and from one to the next of two drums that are at the same place
RISES, FALLS = .035, {"kick": .20, "snare": .15, "hat": .13}
GONE = {d: RISES + 5.6 * falls + .25 for d, falls in FALLS.items()}   # and after so long there is nothing left of it, also where its front comes late
OPENS = .10               # and until its body is as wide as it gets
WIDE = {"kick": 190., "snare": 105.}   # mm to each side of its middle until half of the light is gone, at its largest
SPARK, SPARKS = 26., .09  # the same of a spark of the hat, and the part of the keys that spark at once
AIR = 4500.               # mm/s of the front that a drum throws over the desk, and up the ring
COMES, GOES = .15, .45    # seconds in which a held bass note is there, and gone
LIFT = 1.55               # so much brighter on the wall: in its true colors the light of a strip is weaker
HOPS = 32                 # beats until kick and snare change sides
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


def swell(after, falls):
    """How far a drum is out so many seconds after it was struck: at once, and back like a skin that is struck."""
    return 0. if after < 0 else max(0., min(1., after / RISES) * math.exp(-max(after - RISES, 0.) / falls) * 1.004 - .004)   # less than that is over


def swells(after, falls):
    """The same for many lights."""
    return np.where(after < 0, 0., np.maximum(0, np.minimum(1, after / RISES) * np.exp(-np.maximum(after - RISES, 0) / falls) * 1.004 - .004))


class Show(made.Base):
    def __init__(self, stage):
        self.pattern, self.last, self.late, self.fresh, self.held = Pattern(), None, {d: [] for d in DRUMS}, None, 0.
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        self.x, self.y, self.z = stage.spots.T
        self.ring, self.wall, self.floor, self.desk = (stage.on(where) for where in (made.RING, made.WALL, made.FLOOR, made.DESK))
        self.lamps = np.concatenate([self.ring, self.wall, self.floor])
        strips = len(self.ring) + len(self.wall)
        self.reach = .78 * (stage.width / 2 - 110.) if strips else 150.   # among the keys if there is nothing else
        self.side, self.top = (float(np.abs(self.x[self.ring]).max()), float(self.z[self.ring].max())) if len(self.ring) else (self.reach, 0.)
        self.low = float(self.z[self.ring].min()) if len(self.ring) else 0.
        self.over = (self.z > self.top - 30) & (np.abs(self.x) < .55 * self.side)   # that part of the ring is the hat's, so that no light of it gets two drums
        # by place, so that another keyboard on the desk changes nothing here
        self.luck = np.sin(self.x * 12.9898 + self.y * 78.233) * 43758.5453 % 1
        self.parts = [self._part(float(lead), np.flatnonzero(stage.early == lead)) for lead in np.unique(stage.early)]

    def _part(self, lead, at):
        """What does not change about the lights that are told so many seconds ahead: (lead, wall, ring, desk, the hat's part of the ring,
        {side: of the ring and of the desk, mm of way and part of the light left}, keys)."""
        shines, ways = self.stage.shines[at], {}
        wall, ring, desk, over = (at[one] for one in (shines == made.WALL, (shines == made.RING) & ~self.over[at], shines == made.DESK, (shines == made.RING) & self.over[at]))
        for side in (-1, 1):
            mine = ring[self.x[ring] * side > .3 * self.side]
            up = (self.z[mine] - self.low) + np.maximum(0, self.side - 20 - self.x[mine] * side)      # up its side of the ring and over the corner
            far = np.hypot(self.x[desk] - side * self.reach, self.y[desk] + self.stage.depth / 2)     # over the desk to the user, each on its own half
            ways[side] = mine, up, np.exp(-up / 700), far, 1.3 * (.5 + .5 * np.tanh(side * self.x[desk] / 50)) * np.exp(-far / 700)
        if not len(self.wall) and not len(self.ring):   # only keyboards: there the drums live among the keys
            return lead, desk, ring, desk[:0], over, {side: (*way[:3], way[3][:0], way[4][:0]) for side, way in ways.items()}, desk
        return lead, wall, ring, desk, over, ways, desk

    def tell(self, values, colors, tempo):
        super().tell(values, colors, tempo)
        self.paints = [pictures.linear(self.palette[min(i, len(self.palette) - 1)]) for i in range(4)]

    def music(self, now):
        self.fresh = now

    def places(self, beats):
        """x of kick and snare at this beat: across from each other. Every eight bars they change sides."""
        way = -1 if math.floor(beats / HOPS + 1e-6) % 2 == 0 else 1
        return {"kick": way * self.reach, "snare": -way * self.reach}

    def colors(self, now, locked):
        passed, self.last = min(max(now - self.last, 0.), .25) if self.last is not None else 0., now
        if self.fresh is not None:
            self.pattern.hear(now, self.fresh)
            for d in self.pattern.hits:
                if not self.late[d] or now - self.late[d][-1] >= APART[d]:
                    self.late[d] = [*self.late[d][-3:], now]
            note = float(np.clip(np.nan_to_num(np.array(self.fresh.key[:BASS])).max(), 0, 1)) if self.fresh.level >= .01 else 0.
            self.held += (note - self.held) * (1 - math.exp(-passed / (COMES if note > self.held else GOES)))
            self.held = max(0., self.held - .12 * passed * (note < self.held))   # so that it really ends
        light, size = np.zeros((len(self.x), 3)), self.values["scale"] / 100
        sure = float(np.clip((self.pattern.trust - .35) / .2, 0, 1))
        beats, pace = self.pattern.beats, self.pattern.tempo / 60
        meet = abs((beats + HOPS / 2) % HOPS - HOPS / 2) < 2   # about when they change sides one comes to where the other was
        beside = {"kick": ("snare",) * meet, "snare": ("kick",) * meet, "hat": ()}
        color = self.paints
        for part in self.parts:
            seen = now + part[0] + AHEAD * (part[0] > 0)
            for i, d in enumerate(DRUMS):
                strikes = [(w, s * sure, 1.) for w, s in self.pattern.near(d, now, seen, beside[d])] if sure else []
                strikes += [(w, .22 * (1 - sure), 3.) for w in self.late[d]] if sure < 1 else []   # only heard: late, so weak and slow
                for when, strength, slow in strikes:
                    after = (seen - when) / slow
                    if 0 <= after < GONE[d] and strength > .004:
                        if d == "hat":
                            self._sparks(light, part, when, after, strength, color[i])
                        else:
                            self._drum(light, part, d, self.places(beats + (when - now) * pace + .1)[d], after, strength, size, color[i])
        light[self.floor] += .75 * self.held * color[3]
        light = np.clip(light, 0, 1)
        light[self.lamps] *= LIFT
        out = self.sent(light)
        below = int(self.values["background"])
        out[:, :3] = np.maximum(out[:, :3], np.array((below >> 16 & 255, below >> 8 & 255, below & 255)) / 255)
        return out

    def _drum(self, light, part, d, x, after, strength, size, color):
        """A body that swells out of its place in the wall, and what it throws over the ring and the desk."""
        _, wall, ring, desk, _, ways, _ = part
        mine, up, up_left, far, far_left = ways[1 if x > 0 else -1]
        level, wide = strength * swell(after, FALLS[d]), WIDE[d] * size * (.4 + .6 * min(1., after / OPENS))
        on = np.concatenate([wall, ring]) if d == "kick" else wall
        if level > .004 and len(on):
            body = level * np.exp(((self.x[on] - x) ** 2 + np.maximum(self.z[on], 0) ** 2) * (-math.log(2) / wide ** 2))
            light[on] += np.outer(body, color) + np.outer((level * body) ** 2, (1 - color) * .5)   # struck hard its middle is nearly white
        if d == "snare" and len(mine):
            light[mine] += np.outer(strength * swells(after - up / AIR, FALLS[d]) * up_left, color)
        if len(desk) and after < RISES + .56 + self.stage.width / AIR:   # later the front has left the desk
            light[desk] += np.outer(strength * swells(after - far / AIR, .10) * far_left, color)

    def _sparks(self, light, part, when, after, strength, color):
        """Others each time, for the same moment the same."""
        level = strength * swell(after, FALLS["hat"])
        if level < .004:
            return
        luck, ring, keys = random.Random(int(abs(when) * 4)), part[4], part[6]
        places = [luck.uniform(-.5, .5) * self.side for _ in range(2)]
        if len(ring):
            light[ring] += np.outer(sum(np.exp(-((self.x[ring] - x) / SPARK) ** 2 * math.log(2)) for x in places), level * color)
        light[keys[(self.luck[keys] + luck.random()) % 1 < SPARKS]] += level * color
