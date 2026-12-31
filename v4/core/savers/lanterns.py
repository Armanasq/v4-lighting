"""The lanterns: paper lanterns go up from a boat on a lake in the picture, out over its edge, and stay on the wall. One after the other, until the whole room is full of them.

A lantern goes up because the air in it is warm, quickly at first and slower as it cools, and one wind moves all. Outside each keeps its place and its own color, and only its flame moves. The lake
mirrors all that hang over it, also those that have left the picture, and the keys are the near water: the reflections glitter on them, few at first and an hour later everywhere. When the room
is full they rise together and are gone, and a single one starts again.
"""
import math

import numpy as np

from .stage import FLOOR, KEYS, LAMP, OUT, PAD, lit, some
from . import Acts, Base

MOST = 26               # lanterns that the room has when it is full
FLIES = 15.             # seconds from the water to its place
WIDE_ = 46.             # mm of the light of one, in the picture and on the wall
LEAVES = 11.            # seconds in which all rise at the end
NIGHT = 5.
SHORE = .34             # of the picture's height: the far shore


class Act:
    pass


class World(Base):
    def begin(self):
        self.x, self.y, self.z, self.wide, self.high, _ = self.stage.screen
        self.hour = 60. * self.much
        self.acts = Acts(self.make)

    def boat(self, t):
        return self.x + self.wide * .20 * math.sin(t / 47. + self.seed % 7)

    def make(self, number, before):
        """Each lantern: when it starts, from where, where it stays, its color, 0 to 1, and its flame."""
        dice, act, stage = self.dice(41, number), Act(), self.stage
        act.long, turn, rows = self.hour + LEAVES + NIGHT, dice.random(), []
        begins = number and before.begins + before.long
        act.begins = begins or 0.
        up, over = self.high * .92, self.wide / 2 + OUT
        rear = max(stage.desk[0] / 2 - 20 - over, 0) if stage.has("rear") else 0.
        around = 2 * (up + over) + 2 * rear
        for n in range(MOST):
            starts = 1.5 + (self.hour - 70) * (n / MOST) ** 1.35 + (dice.uniform(-2, 2) if n > 2 else 0)
            s = (turn + n * .381966 + dice.uniform(-.012, .012)) % 1. * around            # places that fill evenly, however many there are: from the left end over the top to the right one
            x, z = _around(s, rear, up, over, self.high)
            rows.append((starts, self.boat(act.begins + starts) + 14, self.x + x, self.z + z, (n * .618 + dice.uniform(-.1, .1)) % 1., dice.uniform(0, 6.3)))
        act.starts, act.from_, act.x, act.z, act.hue, act.flame = np.array(rows).T
        return act

    def where(self, act, now):
        """(x, z, how large, how much of its light) of all lanterns. In the picture they grow, as they come nearer."""
        f = np.clip((now - act.starts) / FLIES, 0, 1)
        up, side = 1 - (1 - f) ** 1.6, f ** 2 * (3 - 2 * f)
        lake = self.z + self.high * (SHORE - .10)
        # those that stay at the side or below go up first and come down outside, where the wind takes them
        top = np.maximum(act.z, np.where(np.abs(act.x - self.x) > self.wide / 2, self.z + self.high * .62, act.z))
        z = lake + (top - lake) * np.minimum(up * 1.12, 1) + (act.z - top) * np.clip((f - .72) / .28, 0, 1) ** 1.5
        x = act.from_ + (act.x - act.from_) * side + 9 * np.sin(now * .7 + act.flame) * f * (1 - f) * 4
        much = np.clip((now - act.starts) / .8, 0, 1) * (.88 + .12 * np.sin(now * 2.1 + act.flame) * np.sin(now * 1.27 + act.flame * 2))
        gust = np.exp(-.5 * ((x - self.x - (now % 41. - 6.) * 190.) / 130) ** 2)              # a wind that goes along the wall now and then, and all flames bow to it one after the other
        much = much * (1 - .45 * gust)
        ends = now - self.hour - (act.x - self.x) / self.wide * 1.2 - 1.5
        gone = np.maximum(ends, 0.)
        return x, z + 26. * gone ** 1.7, .32 + .68 * np.minimum(up * 1.1, 1), much * np.clip(1 - (gone - 4) / 4, 0, 1)

    def tones(self, act):
        a, b, c = self.colors
        v = act.hue[:, None]
        return np.where(v < .5, a + (b - a) * v * 2, b + (c - b) * (v * 2 - 1))

    def shine(self, lamps, t):
        act, now, _ = self.acts.at(t)
        (x, z, size, much), colors = self.where(act, now), self.tones(act)
        out = np.array([n for n in range(len(lamps)) if lamps.what[n] not in (KEYS, PAD, FLOOR, LAMP)], int)
        found = np.zeros((len(lamps), 3))
        wide = WIDE_ * np.maximum(size, .6)
        found[out] = lit(some(lamps, out), np.column_stack([x, np.full(MOST, self.y), z, wide, colors * (.62 * much * size)[:, None]]))
        # the keys and the pad are water: each lantern has its line of glints toward the one who looks
        water = np.flatnonzero((lamps.what == KEYS) | (lamps.what == PAD))
        if len(water):
            px, py = lamps.seen[water, 0], lamps.seen[water, 1]
            wide, middle = (self.stage.board[2] - self.stage.board[0], (self.stage.board[0] + self.stage.board[2]) / 2) if self.stage.board else (300, 0)
            at = middle + (x - self.x) / max(self.stage.desk[0] * .9, 1) * wide
            waves = np.sin(px * .047 + now * .83) + np.sin(py * .11 - now * 1.31 + px * .021) + np.sin(px * -.071 + py * .063 + now * 1.07)
            glints = np.clip((waves - .35) / 1.7, 0, 1) ** 1.5
            found[water] = np.exp(-.5 * ((px[:, None] - at) / 24) ** 2) @ (colors * (.95 * much * size)[:, None]) * glints[:, None]
        full = (colors * much[:, None]).mean(axis=0)
        found[lamps.what == FLOOR] = full * .30
        rooms = np.flatnonzero(lamps.what == LAMP)     # a lamp in the room is one more place where they stay: the first from a fourth of the time on
        for k, n in enumerate(rooms):
            one = min(int(MOST * (.25 + .7 * k / max(len(rooms) - 1, 1))), MOST - 1)
            found[n] = colors[one] * .7 * much[one] * min(max((now - act.starts[one] - FLIES) / 4, 0), 1)
        return found

    def draw(self, t):
        act, now, _ = self.acts.at(t)
        x, z, size, much = self.where(act, now)
        return [(t % 3600, MOST), (self.x, self.z, self.wide, self.high), (self.boat(act.begins + now), SHORE, self.seed % 977, float(np.clip(1 - np.abs(now - act.starts - .5) / 3, 0, 1).max())), *self.colors, (self.tones(act) * much[:, None]).mean(axis=0), (),
                *np.column_stack([x, z, size * np.sign(much), act.hue + np.floor(np.clip(much, 0, 1) * 99)])]


def _around(s, rear, up, over, high):
    """A place on the way from the left end behind the desk, up beside the picture, over it and down: (across, up)."""
    for long, at in ((rear, lambda s: (-over - rear + s, 0.)), (up, lambda s: (-over, high * .06 + s)), (2 * over, lambda s: (-over + s, high + 42.)), (up, lambda s: (over, high * .06 + up - s)), (rear, lambda s: (over + s, 0.))):
        if s <= long:
            return at(s)
        s -= long
    return over, 0.
