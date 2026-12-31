"""The dominoes: the key that was pressed last tips over the first one, and from there one fall runs through everything.

Each piece falls when its neighbor reaches it, so all there is to know is that moment, one number for each place: over the keys away from the first one, along the lower edge of the picture and up
through its rows, on over the wall at the same pace, around the floor on both sides, and back to where it began. Each light is a domino too, however large. What has fallen shows its other side, and
all sides together are one picture that goes on beyond the monitor. Then the film runs backwards, four times as fast, and the next picture is another one.
"""
import math

import numpy as np

from .stage import FLOOR, LAMP
from . import Acts, Base

STARTS = 1.3            # seconds in which the first one sways
KEYS_, ALONG, UP, BELOW = 170., 190., 100., 620.    # mm/s of the fall over the keys, along the picture's edge, up through it, and on the floor
STAYS, BACK, DARK_ = 5., 4., 2.2    # seconds that all lie, how many times faster they stand up again, and seconds before the next


class Act:
    pass


class World(Base):
    def begin(self):
        stage = self.stage
        self.x, self.y, self.z, self.wide, self.high, _ = stage.screen
        self.first = stage.key(*self.hand[:2]) if stage.keys else None
        self.enters = min(max(self.first[0] if self.first else self.x, self.x - .4 * self.wide), self.x + .4 * self.wide)
        self.risen = STARTS + (math.dist(self.first, (self.enters, self.y)) / KEYS_ if self.first else 0.)       # when it is at the picture
        above = stage.has("picture") or stage.has("ring")
        out = 70. if stage.has("ring") else 0.
        self.through = self.risen + (abs(self.enters - self.x) + self.wide / 2 + out) / ALONG + (self.high + out) / UP if above else STARTS + 460 / KEYS_
        self.last = self.through + ((stage.desk[0] / 2 + stage.desk[1]) / BELOW + .4 if stage.has("floor") else .5)    # when the last one falls, and that is the first
        self.up = self.last + STAYS
        self.acts = Acts(self.make)

    def make(self, number, before):
        dice, act = self.dice(31, number), Act()
        act.art = number % 4 if before else dice.randrange(4), dice.uniform(0, 6.3), dice.uniform(.8, 1.25), dice.uniform(-.3, .3)
        act.shift = dice.randrange(3)
        act.long = self.up + self.last / BACK + DARK_
        return act

    def falls(self, lamps):
        """When each light falls."""
        (x, y, z), what = lamps.seen.T, lamps.what
        flat = (z == 0) & (y > self.y + 30)
        when = self.risen + np.abs(x - self.enters) / ALONG + np.maximum(z - self.z, 0) / UP
        if self.first:
            when = np.where(flat, STARTS + np.hypot(x - self.first[0], y - self.first[1]) / KEYS_, when)
        wide, deep = self.stage.desk
        when = np.where(what == FLOOR, self.through + .4 + (np.clip(y + deep / 2, 0, deep) + np.clip(wide / 2 - np.abs(x), 0, wide)) / BELOW, when)
        return np.where(what == LAMP, self.through + np.hypot(x - self.x, y - self.y) / 1500., when)

    def art(self, act, x, up):
        """How far through the colors the picture is at a place, 0 to 1. The shader has the same."""
        kind, a, much, off = act.art
        x, up = (x - self.x) / self.wide - off, up / self.wide - .28
        if kind == 0:
            v = np.hypot(x, up) * 13 * much + a
        elif kind == 1:
            v = (x * math.cos(a) + up * math.sin(a)) * 9 * much + 1.3 * np.sin((up * math.cos(a) - x * math.sin(a)) * 7 + a)
        elif kind == 2:
            v = np.arctan2(up, x) * 3 + np.hypot(x, up) * 5 * much + a
        else:
            v = 2.6 * np.sin(x * 5.5 * much + a) * np.cos(up * 6.5 + a * 2) + 2 * x + a
        return .5 + .5 * np.cos(v)

    def tones(self, act):
        return [self.colors[(k + act.shift) % 3] for k in range(3)]

    def shine(self, lamps, t):
        act, now, _ = self.acts.at(t)
        if not hasattr(lamps, "falls") or lamps.falls[0] is not self:
            lamps.falls = self, self.falls(lamps)
        falls = lamps.falls[1]
        since, stands = now - falls, now - self.up - (self.last - falls) / BACK
        x, y, z = lamps.seen.T
        v = self.art(act, x, np.where((z == 0) & (y > self.y + 30), self.y - y, z - self.z))[:, None]
        a, b, c = self.tones(act)
        color = np.where(v < .5, a + (b - a) * v * 2, b + (c - b) * (v * 2 - 1))
        soft = .09 + lamps.wide / 500
        there = np.clip(since / soft, 0, 1) * np.exp(-np.maximum(stands, 0) / .14)
        crest = np.exp(-np.maximum(since - soft, 0) / .13) * np.clip(since / soft, 0, 1)
        found = color * ((.26 + .8 * np.exp(-np.maximum(since, 0) / .9)) * there)[:, None] + (.75 * color + .35) * crest[:, None]
        if self.first:      # the first one sways, and it is the last one too
            off = np.hypot(x - self.first[0], y - self.first[1])
            on = np.where(z == 0, np.exp(-.5 * (off / 7) ** 2), 0)
            sways = .55 * min(now / .5, 1.) * (.75 + .25 * math.cos(now * 9)) * (now < STARTS)
            end = now - self.last
            ring = np.where(z == 0, np.exp(-.5 * ((off - 420 * end) / 26) ** 2), 0) * math.exp(-end * 1.6) if end > 0 else 0.
            found = found + (on * (sways + (1.2 * math.exp(-end / .8) if end > 0 else 0.)) + ring)[:, None] * (.6 + .4 * self.colors[act.shift])
        return found

    def draw(self, t):
        act, now, _ = self.acts.at(t)
        return [(t % 3600, now), (self.x, self.z, self.wide, self.high), (self.enters, self.risen, ALONG, UP), (self.up, self.last, BACK, self.seed % 977), act.art, *self.tones(act)]
