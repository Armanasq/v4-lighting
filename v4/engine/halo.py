"""Music on the ring of light that a strip behind a monitor throws on the wall, and from there over the other strips and the desk.

A picture made for a desk is one color on such a ring or nothing at all: measured, see docs/dev/SPATIAL_MUSIC.md. So these are laid out around it. Everything is worked out for AROUND places
of a ring that is always there, from the middle of its lower side clockwise, and a strip shows the places where its lights are, however many it has.

    spectrum   bass below, treble above, the left side of the sound on the left and the right one on the right
    level      light climbs up both sides, each as high as its side of the sound is loud
    orbit      two lights go round, once in four beats, and are below on the beat
    sides      the kick is the lower side, the snare the left and right one, hats spark on the upper one
    harmony    each of the twelve notes has its place, in the order of fifths with C on top, so that a chord is a figure that turns with the song

All other lights show what the lower side of the ring in front of them showed a moment ago, later and weaker the farther away they are: what happens on the wall runs out over the desk.
"""
import math

import numpy as np

from . import made, spatial
from .drummer import DRUMS, LIFT, swells

SPECTRUM, LEVEL, ORBIT, SIDES, HARMONY = range(5)
ALONE, STRIPS, ALL = range(3)
AROUND, KEPT = 120, 96                 # places of the ring; and pictures of it that are remembered, 1 / 60 s each
HALF, LOW, HIGH = 280., 130., 420.     # mm: a monitor of 27 inches, if there is no strip behind one
REACH = 900.                           # mm over which what runs out falls to a third
FELL = 1.1                             # of its height that a level falls in a second
RANGE = 1.3                            # tens of decibels from the foot of a level to its top


class Show(spatial.Show):
    def __init__(self, stage):
        self.quick, self.heights, self.tip, self.loudest, self.notes = np.zeros((2, spatial.RANGES)), np.zeros(2), np.zeros(2), 0., np.zeros(12)
        self.film, self.at, self.turned = np.zeros((KEPT, AROUND, 3), np.float32), None, 0.
        super().__init__(stage)

    def arrange(self, stage):
        self.out = stage
        x, y, z = stage.spots.T
        ring = stage.shines == made.RING
        left, right, low, high = (x[ring].min(), x[ring].max(), z[ring].min(), z[ring].max()) if ring.sum() > 3 else (-HALF, HALF, LOW, HIGH)
        wide, tall = max(right - left, 1.), max(high - low, 1.)
        self.across, self.tall = wide, tall
        # the places: from the middle below to the left, up, over the top to the right and back
        way = (np.arange(AROUND) + .5) / AROUND * 2 * (wide + tall)
        corners = np.cumsum([0, wide / 2, tall, wide, tall, wide / 2])
        middle, behind = (left + right) / 2, -stage.depth / 2
        px = np.interp(way, corners, [middle, left, left, right, right, middle])
        pz = np.interp(way, corners, [low, low, high, high, low, low])
        lead = float(np.median(stage.early[ring])) if ring.any() else float(stage.early.max(initial=0))
        super().arrange(made.Stage(["strip"] * AROUND, ["ring"] * AROUND, np.stack([px, np.full(AROUND, behind), pz], 1), np.full(AROUND, lead), stage.width, stage.depth))
        self.half_of = np.where(np.arange(AROUND) < AROUND / 2, 0, 1)            # left, right as one sits before it
        turn = (np.arange(AROUND) + .5) / AROUND
        self.round_, self.climb = turn, np.minimum(turn, 1 - turn) * 2          # 0 in the middle below, 1 in the middle above
        self.below, self.above, self.beside = (pz <= low + 1), (pz >= high - 1), (pz > low + 1) & (pz < high - 1)
        # which place each real light shows, and how long after
        to = np.hypot(np.subtract.outer(x, px), np.subtract.outer(z, pz))
        self.place, self.far = to.argmin(axis=1), np.zeros(len(x))
        others = ~ring
        foot = np.flatnonzero(self.below)
        self.place[others] = foot[np.abs(np.subtract.outer(np.clip(x[others], left, right), px[foot])).argmin(axis=1)]
        aside = np.maximum(np.maximum(left - x, x - right), 0)
        self.far[others] = (np.hypot(aside, y - behind) + np.where(stage.shines == made.DESK, 0, np.abs(np.minimum(z, 0))))[others]
        self.ring, self.lead = ring, lead
        self.weak = np.where(ring, 1, .8 * np.exp(-self.far / REACH))

    def tell(self, values, colors, tempo):
        super().tell({"scale": 100., "held": 1., **values}, colors, tempo)

    def _hear(self, now, passed):
        """What these need beyond spatial.Show."""
        m, calm = self.fresh, self.values["smooth"]
        both = made.clip(np.nan_to_num(np.stack([np.frombuffer(m.left), np.frombuffer(m.right)])), 0, 1)
        aim = made.clip(1 - (.5 * (self.peak + self.peak.max()) - both) / .30, 0, 1) ** 2.2 * (both > .05)
        self.quick += (aim - self.quick) * (1 - np.exp(-passed / np.where(aim > self.quick, .015 + .3 * calm ** 2, .10 + .9 * calm ** 2)))
        power = ((spatial.LOUDNESS * 10 ** (spatial.DEEP / 2 * both)) ** 2).sum(axis=1)
        self.loudest = max(float(power.max()), self.loudest * math.exp(-passed / 12), 30.)
        high = made.clip(1 + np.log10(np.maximum(power / self.loudest, 1e-9)) / RANGE, 0, 1) * (m.level >= .01)
        falls = FELL * (1.6 - 1.3 * calm) * passed
        self.heights = np.maximum(self.heights + (high - self.heights) * (1 - math.exp(-passed / (.02 + .2 * calm))) * (high > self.heights), 0) - falls * (high < self.heights)
        self.heights = np.maximum(self.heights, np.minimum(high, self.heights + falls))
        self.tip = np.maximum(self.tip - .45 * passed, self.heights)
        notes = made.clip(np.nan_to_num(np.frombuffer(m.chroma)), 0, 1) ** 2 * (m.level >= .01)
        self.notes += (notes - self.notes) * (1 - np.exp(-passed / np.where(notes > self.notes, .05 + .3 * calm, .25 + .8 * calm)))
        steady = self.pattern.tempo > 0 and m.sure > .3
        self.turned = self.turned + passed * (self.pattern.tempo / 240 if steady else .12 + .25 * m.energy) * (1 - self.idle)
        if steady:   # drawn to the beat, so that a light is below when it falls. Never by a jump
            off = (self.pattern.beats / 4 - self.turned + .125) % .25 - .125
            self.turned += off * min(1., 3 * passed)

    def _struck(self, seen):
        """{drum: (places,)}: how far each drum is out, on each place, as strikes run up from the middle below."""
        found = {}
        for d in DRUMS:
            found[d] = np.zeros(AROUND)
            for when, strength, side in self._strikes(d, seen - self.lead, seen):
                after = seen - when
                if 0 <= after < 1.6:
                    late = 0 if self.values["scene"] == SIDES else self.climb * (self.across + self.tall) / 3500
                    one = strength * swells(after - late, spatial.FALL[d]) * self._share(d, when, seen)
                    if d == "snare" and self.values["scene"] == SIDES:
                        one = one * np.clip(1 + (2 * self.half_of - 1) * side * self.values["sides"] * 1.6, .1, 1)
                    if d == "hat":
                        one = one * ((self.luck + math.sin(int(when * 4)) * 43758.5453) % 1 < .3)
                    found[d] += one
        return found

    def _around(self, part):
        """The colors as a ring, at these places from 0 to 1."""
        return self.loop[(part % 1 * 96).astype(int) % 96]

    def _picture(self, seen):
        """(places, 3): the light of the ring."""
        scene, struck, amount = int(self.values["scene"]), self._struck(seen), self.values["struck"]
        turn = math.atan2(self.key[1], self.key[0]) / (2 * math.pi)
        kick = (struck["kick"] + .7 * struck["snare"]) * np.exp(-self.climb * 1.6)
        if scene == LEVEL:
            high, tip = self.heights[self.half_of], self.tip[self.half_of]
            lit = made.step(-.05, .05, high - self.climb)
            light = (.10 + .30 * lit * (.4 + .6 * self.climb / np.maximum(high, .05)))[:, None] * lit[:, None] * self._around(.75 * self.climb)
            light += (.8 * np.exp(-((self.climb - tip) / .035) ** 2) * (tip > .03))[:, None] * (.5 + .5 * self._around(.75 * self.climb))
            return light + .5 * amount * kick[:, None] * self.struck["kick"]
        if scene == ORBIT:
            light = np.zeros((AROUND, 3))
            place = self.turned + self.lead * (self.pattern.tempo / 240 if self.pattern.tempo else .2)
            for n in range(2):
                behind = (place + n / 2 - self.round_) % 1
                light += ((1 - self.idle) * .9 * np.where(behind < .5, np.exp(-behind / (.05 + .10 * self.heights.mean())) * made.step(0, .012, behind), 0))[:, None] * self._around(np.full(1, turn + n / 2))
            return light + .4 * amount * kick[:, None] * self.struck["kick"]
        if scene == SIDES:
            glow = .10 * float(self.level.max()) * self._around(turn + .3 * self.climb)
            light = glow + 1.0 * amount * (struck["kick"] * self.below)[:, None] * self.loop[0]
            light += 1.2 * amount * (struck["snare"] * self.beside)[:, None] * self.loop[56]
            return light + 1.2 * amount * (struck["hat"] * self.above)[:, None] * (.4 + .6 * self.loop[32])
        if scene == HARMONY:
            away = (np.subtract.outer(self.round_, (np.arange(12) * 7 % 12) / 12 + .5) + .5) % 1 - .5   # C on top, G one twelfth on
            patch = np.exp(-(away / .035) ** 2) * self.notes
            return .75 * patch @ self._around((np.arange(12) * 7 % 12) / 12) + .5 * amount * kick[:, None] * self.struck["kick"]
        at = self.climb * (spatial.RANGES - 1)
        a, part = np.minimum(at.astype(int), spatial.RANGES - 2), at % 1
        sides = self.quick * (1 - .5 * (1 - self.values["sides"])) + self.quick[::-1] * .5 * (1 - self.values["sides"])
        level = sides[self.half_of, a] * (1 - part) + sides[self.half_of, a + 1] * part
        seam = np.exp(-np.minimum(self.climb, 1 - self.climb) / .04) / 2          # both sides meet softly
        level = level * (1 - seam) + level[::-1] * seam
        return .9 * level[:, None] * self._around(turn + .6 * self.climb) + .5 * amount * kick[:, None] * self.struck["kick"]

    def _lit(self, now):
        light = (self._picture(now + self.lead) + spatial.IDLE * self.idle * self._around(self.climb)) * LIFT * self._gain()
        return light / np.maximum(light.max(axis=1, keepdims=True), 1)

    def _keep(self, light, steps):
        if steps:
            self.film = np.roll(self.film, -steps, axis=0)
            self.film[-steps:] = light

    def colors(self, now, locked):
        passed, self.last = min(max(now - self.last, 0.), .25) if self.last is not None else 0., now
        # What runs out is remembered in steps of 1 / 60 s, whatever the rate of the pictures is: at 30 a second also the one between two of them, from before this sound was heard
        step = round(now * 60)
        gone = min(max(step - self.at, 0), KEPT) if self.at is not None else KEPT
        for back in range(min(gone, 3) - 1, 0, -1):
            self._keep(self._lit(now - back / 60), 1)
        if self.fresh is not None:
            self._listen(now, passed)
            self._hear(now, passed)
        light = self._lit(now)
        self._keep(light, gone if gone > 3 else min(gone, 1))
        self.at = step
        self._count(light @ spatial.BRIGHT, now)
        for d in DRUMS:
            self.heard[d] = [one for one in self.heard[d] if one[0] > now - 1.6]
        self.shares, self.full = {key: share for key, share in self.shares.items() if key[1] > now - 2}, {when for when in self.full if when > now - 2}
        out, joins = self.out, int(self.values["joins"])
        late = np.maximum(self.far / self.values["speed"] + self.lead - out.early, 0) * 60
        a = np.minimum(late.astype(int), KEPT - 2)
        part = np.minimum(late - a, 1)[:, None]
        shown = self.film[KEPT - 1 - a, self.place] * (1 - part) + self.film[KEPT - 2 - a, self.place] * part
        shown = np.where(self.ring[:, None], light[self.place], shown * self.weak[:, None])
        self.stage, inner = out, self.stage
        given = self.sent(shown)
        self.stage = inner
        if joins != ALL and self.ring.any():
            given[~self.ring if joins == ALONE else (out.shines == made.DESK) | (out.shines == made.AWAY), 3] = 0     # what lies below shows there
        return given
