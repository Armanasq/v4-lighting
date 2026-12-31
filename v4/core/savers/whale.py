"""The whale: longer than the monitor, so there is never all of her in it. What is beyond its edge shines on the wall, and on her way back she goes through under the keys, where small fish flee.

The light is that of the sea itself: tiny algae (Noctiluca) shine blue where the water is stirred, so it glows along her body and for a while behind her. She beats her tail up and down as whales
do, a stroke in 5 seconds, and what the tail does the body has done before in small. The fish keep to a school and turn away from whatever large comes near, all together, and glint as they turn.
"""
import math

import numpy as np

from .stage import KEYS, along, beside, lit, smooth
from . import Acts, Base

SWIMS = 105.            # mm/s
STROKE = 5.2            # seconds of one beat of her tail
UNDER = 330.            # mm of her that goes through under the keys, as one looks down on her: a dark back with the line of her spine, in water that shines around it
SHY = 74.               # mm at which a fish is most afraid of her
FISH = 22               # that the shader takes


class Act:
    pass


class World(Base):
    def begin(self):
        stage = self.stage
        self.x, self.y, self.z, self.wide, self.high, _ = stage.screen
        self.long = 1.28 * self.wide if stage.has("picture") or stage.has("ring") else 1.15 * 470
        self.above = stage.has("picture") or stage.has("ring")
        self.acts = Acts(self.make)
        dice = self.dice(5)
        self.count = self.much
        self.ways = [self.school(n, self.dice(6, n)) for n in range(2)]
        self.fish = [(n % 2 if stage.has("keys") and self.above else 0, dice.uniform(0, 6.3), dice.uniform(12, 52), dice.uniform(.5, 1.1), dice.uniform(-1.2, 1.2), dice.uniform(.75, 1.25)) for n in range(self.count)]

    def make(self, number, before):
        dice, act = self.dice(4, number), Act()
        act.way = before.way * -1 if before else (1 if dice.random() < .5 else -1)
        act.path = self.z + self.high * dice.uniform(.42, .60), self.high * dice.uniform(.05, .11), 2 * math.pi / (self.wide * dice.uniform(1.5, 2.4)), dice.uniform(0, 6.3)
        half = self.wide / 2 + 150
        act.over = (2 * half + self.long) / SWIMS if self.above else 0.
        board = self.stage.board
        act.under = (board[2] - board[0] + 300 + UNDER) / (SWIMS * 1.1) if board else 2.
        act.gap = 3.
        act.long = act.over + act.gap + act.under + 1.5
        act.half = half
        return act

    def school(self, n, dice):
        """Round and round with the fish: the first school in the picture and over the wall, the second between the keys."""
        stage, x, points = self.stage, self.x, []
        if n == 0 and self.above:
            side = 1 if dice.random() < .5 else -1
            points = [(x + self.wide * dice.uniform(-.42, .42), self.y, self.z + self.high * dice.uniform(.12, .85)) for _ in range(5)]
            if stage.has("ring"):
                points += [(beside(stage, side) - 20 * side, self.y, self.z + self.high * u) for u in (.75, .3)]
        elif stage.has("keys"):
            left, back, right, front = stage.board
            points = [(dice.uniform(left, right), dice.uniform(back, front), 0.) for _ in range(6)]
        else:
            points = [(x + dice.uniform(-250, 250), self.y, self.z + self.high * dice.uniform(0, 1)) for _ in range(5)]
        way = smooth([*points, points[0]])
        way[:, 2] = np.where(way[:, 2] < 4, 0, way[:, 2])
        return along(way, 62.)

    def body(self, act, now):
        """Where her head is: (x, which way she goes, what she is in: "over", "under" or None)."""
        if now < act.over:
            return self.x + act.way * (-act.half + SWIMS * now), act.way, "over"
        s = now - act.over - act.gap
        if 0 <= s < act.under and self.stage.board:
            left, _, right, _ = self.stage.board
            return (left - 150 + SWIMS * 1.1 * s if act.way < 0 else right + 150 - SWIMS * 1.1 * s), -act.way, "under"
        return 0., act.way, None

    @staticmethod
    def bend(u, t):
        """How far her spine is out of the middle at the part u of her length, in parts of it."""
        return (.004 + .040 * u * u) * math.sin(2 * math.pi * t / STROKE - 4.6 * u)

    def spine(self, t):
        """[(x, y, z, part of her length from head to tail), ...] and what she is in."""
        act, now, _ = self.acts.at(t)
        head, way, where = self.body(act, now)
        if not where:
            return [], None
        parts = np.linspace(0, 1, 11)
        if where == "over":
            z, a, k, since = act.path
            xs = head - way * parts * self.long
            return [(x, self.y, z + a * math.sin(k * x + since) + self.bend(u, t) * self.long, u) for x, u in zip(xs, parts)], where
        _, back, _, front = self.stage.board
        long = UNDER
        return [(head - way * u * long, (back + front) / 2 + self.bend(u, t) * long * 2.4, 0., u) for u in parts], where

    def swim(self, t):
        """(fish, 5): x, y, z, heading and how bright each is."""
        spine, _ = self.spine(t)
        spine = np.array(spine).reshape(-1, 4)[:, :3]
        step = float(np.linalg.norm(spine[1] - spine[0])) / 110 if len(spine) else 0.
        school, since, far, how, up, size = np.array(self.fish, float).T
        moments = t * how ** .2 + since * 3
        both = np.concatenate([moments, moments + .3])                      # where each is, and where it will be soon
        at, soon = np.split(np.stack([way.many(both % way.long) for way in self.ways])[np.tile(school.astype(int), 2), np.arange(2 * len(school))], 2)
        a = since + t * .55 * how
        flat = (at[:, 2] == 0) & (at[:, 1] > self.y + 30)
        place, aside, off = at.copy(), np.cos(a) * far, np.sin(a) * far * .55
        place[:, 0] += aside
        place[:, 1] += np.where(flat, off, 0)
        place[:, 2] += np.where(flat, 0, off)
        gone = place[:, None] - spine                                       # they get out of her way
        flee = (gone * (np.exp(-.5 * (gone ** 2).sum(axis=2) / SHY ** 2) * step)[..., None]).sum(axis=1)
        place += flee * np.where(flat[:, None], (1, 1, 0), (1, 0, 1))
        ahead = soon - at
        heading = np.arctan2(np.where(flat, ahead[:, 1], ahead[:, 2]), ahead[:, 0]) + .35 * np.sin(a * 1.7 + up)
        scared, glint = np.minimum(1., np.linalg.norm(flee, axis=1) / 60), np.maximum(0., np.sin(a * 1.9 + up * 3)) ** 6
        return np.column_stack([place, heading, np.minimum(1.2, (.26 + .55 * glint + .7 * scared) * size)])

    def shine(self, lamps, t):
        keys = np.flatnonzero(lamps.what == KEYS)
        if not len(keys) or self.body(*self.acts.at(t)[:2])[2] != "under":
            return lit(lamps, np.vstack([np.reshape(self.glows(t), (-1, 7)), self.shoal(t)]))
        found = lit(lamps, self.glows(t))
        found[keys] = self.shape(lamps.seen[keys], t)
        return found + lit(lamps, self.shoal(t))

    def shape(self, places, t):
        """Her light at these places on the desk. Three rows of keys are as wide as her back, so the middle one shows her spine, and those beside it are dark."""
        act, now, _ = self.acts.at(t)
        (head, way, _), (_, back, _, front) = self.body(act, now), self.stage.board
        u = (head - places[:, 0]) * way / UNDER
        v = places[:, 1] - (back + front) / 2 - np.sin(2 * math.pi * t / STROKE - 4.6 * u) * (.004 + .04 * u * u) * UNDER
        beat = 2 * math.pi * t / STROKE - 4.6                               # of her tail. Seen from above it looks shorter and longer, and the water shines most while it moves
        ends = np.clip((u - .01) / .04, 0, 1) * np.clip((.94 - u) / .04, 0, 1)
        half = 36 * np.clip(1 - np.abs((u - .33) / np.where(u < .33, .34, .56)) ** 2.2, 0, 1) ** .6 + 5 * ends
        far = np.abs(v) - half
        out = np.hypot(np.maximum(far, 0), np.maximum(np.maximum(-u, u - .92), 0) * UNDER)
        light = np.exp(-out / 10) * np.clip((np.maximum(far, np.maximum(-u, u - .92) * UNDER) + 1) / 8, 0, 1) * (.95 - .45 * np.clip(u, 0, 1))
        light += .8 * np.exp(-.5 * (v / 5.5) ** 2) * ends * (.62 + .38 * np.sin(38 * u - 2.4 * t))     # her spine
        light = np.maximum(light, 1.15 * (.45 + .55 * abs(math.sin(beat))) * np.exp(-.5 * (np.maximum(np.abs(u - .955 - np.abs(v) / 900) - .03, 0) * UNDER / 7) ** 2 - .5 * (np.maximum(np.abs(v) - 24 - 34 * abs(math.cos(beat)), 0) / 7) ** 2))
        swing = 26 + 12 * math.sin(beat * .5)                               # her arms, half a beat of her tail
        along_ = np.clip((np.abs(v) - 24) / 40, 0, 1)
        light = np.maximum(light, .9 * np.exp(-.5 * ((u - .27) * UNDER - along_ * swing - 6) ** 2 / 64 - .5 * (np.maximum(np.abs(v) - 66, 0) / 8) ** 2) * np.clip((np.abs(v) - 18) / 9, 0, 1))
        light += .5 * np.exp(-np.maximum(u - 1, 0) * 6) * np.clip((u - .97) / .05, 0, 1) * np.exp(-.5 * (v / 34) ** 2)
        return light[:, None] * self.colors[0]

    def shoal(self, t):
        x, y, z, _, bright = self.swim(t).T
        flat = z == 0
        wide = np.where(flat, 8. + 32 * np.clip((self.y + 60 - y) / 40, 0., 1.), 40.)
        return np.column_stack([x, y, z, wide, np.outer(bright * np.where(flat, 1.1, .8), self.colors[1])])

    def glows(self, t):
        sea = self.colors[0]
        spine, where = self.spine(t)
        size = lambda u: .35 + .65 * math.sin(math.pi * min(1., u ** .7 * .95 + .06))    # noqa: E731
        found = [(x, y, z, 62. if where == "over" else 6. + 20. * size(u), *(sea * size(u) * (.62 if where == "over" else .72))) for x, y, z, u in spine]
        if spine:       # the water goes on shining behind her
            (ax, ay, az, _), (bx, *_, _) = spine[-1], spine[-2]
            found += [(ax + (ax - bx) * k * 1.2, ay, az, 60. if where == "over" else 34., *(sea * .42 * .6 ** k)) for k in range(1, 4)]
        return found

    def draw(self, t):
        act, now, _ = self.acts.at(t)
        head, way, where = self.body(act, now)
        rows = [(x, z, heading, bright) for x, y, z, heading, bright in self.swim(t) if y < self.y + 25 and abs(x - self.x) < self.wide / 2 + 12][:FISH]
        return [(t % 3600, len(rows)), (self.x, self.z, self.wide, self.high), (head, way, self.long, 1. if where == "over" else 0.), (*act.path,), (2 * math.pi * t / STROKE % (2 * math.pi), self.seed % 977),
                *self.colors, *rows]
