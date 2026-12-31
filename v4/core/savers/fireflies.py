"""Fireflies: they live in a meadow under the moon in the picture, come out of it onto the wall, over the keys and under the desk, and one walks over the keys from where the hand lay last.

As the real ones of the Smoky Mountains (Photinus carolinus) do, each flashes in its own rhythm at first; then they look at each other and fall into step, until one flash runs as a wave through
the whole place, beginning at the one on the key, with full dark between two of them. Then they lose it again. A flash rises within a sixth of a second and dies away slowly.
"""
import math

import numpy as np

from .stage import GLOW, Trail, along, beside, smooth
from . import Base

MOST = 40
EVERY = 3.5             # seconds from one flash of each to its next
ROUND = 56.             # seconds from one time in step to the next: sixteen flashes
WAVE = 620.             # mm/s of the wave
SITS = 8., 42.          # seconds in a round between which the one is on the keys
MOON = np.array([.80, .88, 1.])


def flash(since):
    """How bright, so many seconds after it began."""
    if since < 0:
        return 0.
    rise = min(since / .16, 1.)
    return rise * rise * (3 - 2 * rise) * math.exp(-max(0., since - .16) / .5)


class World(Base):
    def begin(self):
        stage = self.stage
        x, y, z, wide, high, _ = stage.screen
        self.x, self.y, self.z, self.wide, self.high = x, y, z, wide, high
        self.count = min(self.much, MOST)
        dice = self.dice(5)
        self.moon = x + wide * dice.choice((-1, 1)) * dice.uniform(.16, .34), z + high * .84
        self.hand = stage.key(*self.hand) if stage.keys else self.hand
        self.ways, self.starts, self.phase, self.flutter = [], [], [], []
        for n in range(self.count):
            dice = self.dice(2, n)
            way = self.way(n, dice)
            self.ways.append(way)
            self.starts.append(dice.uniform(0, way.long))
            self.phase.append((n * .618 + dice.uniform(-.08, .08)) % 1)
            self.flutter.append([(dice.uniform(.7, 1.9), dice.uniform(0, 6.3), dice.uniform(3, 8)) for _ in range(4)])
        self.sitter = stage.has("keys")
        if self.sitter:                         # the first one goes to the key and back, once in each round
            a, b = self.air(self.dice(3)), (*self.hand, 0.)
            up = [(b[0], y + 40, 0.), (b[0] * .5 + a[0] * .5, y, max(0., z))]
            there = along(smooth([a, *up[::-1], (b[0], stage.board[1] - 10, 0.), b]), 130.)
            dice, left, back_, right, front = self.dice(4), *stage.board
            stops = [b]
            for k in range(4):                  # four times it hops to another key and rests there
                stops.append((*max((stage.key(dice.uniform(left, right), dice.uniform(back_, front)) for _ in range(4)), key=lambda key: min(math.dist(key, p[:2]) for p in stops)), 0.))
            walk, each = [along(smooth(pair), 110.) for pair in zip(stops, stops[1:])], (SITS[1] - SITS[0]) / len(stops)
            home = along(smooth([stops[-1], (stops[-1][0] + 20, back_ - 10, 0.), *up, a]), 130.)
            parts = [(min(there.long, SITS[0]) / there.long, max(0., SITS[0] - there.long), there), *((1., SITS[0] + each * (k + 1) - way.long / 2, way) for k, way in enumerate(walk)), (1., SITS[1], home)]
            self.first = Trail(np.concatenate([[-1.], *(at + way.t * fast for fast, at, way in parts)]), np.concatenate([[there.p[0]], *(way.p for *_, way in parts)]))

    def air(self, dice):
        """Somewhere in the picture, over the grass."""
        return self.x + self.wide * dice.uniform(-.44, .44), self.y, self.z + self.high * dice.uniform(.2, .82)

    def way(self, n, dice):
        """Round and round: a while in the picture, then out to where there is a light to be seen by, and back."""
        stage, points = self.stage, []
        if stage.has("picture"):
            points = [self.air(dice) for _ in range(dice.choice((1, 2)))]
        out = [name for name in ("ring", "keys", "ring", "keys", "floor", "lamp") if stage.has(name)] or ["picture"]
        for k in range(1 if points else 3):
            what = out[(n + k) % len(out)]
            if what == "ring":
                side = 1 if dice.random() < .5 else -1
                if dice.random() < .6:
                    points += [(beside(stage, side) + side * dice.uniform(-30, 20), self.y, self.z + self.high * u) for u in (dice.uniform(.1, .5), dice.uniform(.5, .95))]
                else:
                    points += [(self.x + side * self.wide * u, self.y, self.z + self.high + dice.uniform(20, 60)) for u in (dice.uniform(.1, .45), dice.uniform(-.4, 0))]
            elif what == "keys":
                left, back, right, front = stage.board
                a, b = stage.key(dice.uniform(left, right), dice.uniform(back, front)), stage.key(dice.uniform(left, right), dice.uniform(back, front))
                gate = lambda x: [(x, self.y + 30, 0.)]     # noqa: E731
                points += [*gate(a[0]), (*a, 0.), (*b, 0.), *gate(b[0])]
            elif what == "floor":
                a, b = (dice.uniform(-.45, .45) * stage.desk[0] for _ in range(2))
                points += [(a, self.y, -20.), (a, self.y + 130, -40.), (b, self.y + 130, -40.), (b, self.y, -20.)]
            else:
                points.append(self.air(dice))
        round_ = smooth([*points, points[0]])
        round_[:, 2] = np.where(np.isclose(round_[:, 2], 0, atol=2.), 0, round_[:, 2])
        return along(round_, dice.uniform(60, 105))

    @staticmethod
    def step(t):
        """How much they are in step, 0 to 1."""
        rise, fall = min(max((t % ROUND - 16) / 9, 0.), 1.), min(max((t % ROUND - 45) / 8, 0.), 1.)
        return (rise * rise * (3 - 2 * rise)) * (1 - fall * fall * (3 - 2 * fall))

    def flies(self, t):
        """[(x, y, z, how bright), ...]"""
        now, step = t % ROUND, self.step(t)
        found = []
        for n in range(self.count):
            if n == 0 and self.sitter:
                place = self.first.at(now)
                sits = place[2] == 0 and SITS[0] <= now <= SITS[1]
            else:
                place, sits = self.ways[n].at((t + self.starts[n]) % self.ways[n].long), False
                a, b, c, d = (much * math.sin(how * t + since) for how, since, much in self.flutter[n])
                place = place + ((a + c, 0., b + d) if place[1] < self.y + 5 else (a, b, 0.))
            far = abs(place[0] - self.hand[0]) * .5 + abs(self.hand[1] - place[1]) + abs(place[2])
            turn = (t / EVERY + (1 - step) * self.phase[n] - step * far / WAVE / EVERY) % 1
            bright = flash(turn * EVERY)
            if sits:
                bright = max(bright, .16 + .10 * math.sin(now * 1.7))      # it glows as it walks
            found.append((*place, bright))
        return found

    def glows(self, t):
        color = self.colors[0]
        moon = [(self.moon[0], self.y, self.moon[1], 110., *(MOON * .07))] if self.stage.has("picture") else []      # what of the moon lies on the wall over the picture
        found = []
        for x, y, z, bright in self.flies(t):
            on = min(max((y - self.y - 10) / 80, 0.), 1.) * min(max(1.25 - max(z, 0.) / 64, 0.), 1.) if z > -8 else 0.     # small over the keys, wide before the wall, and in between on its way from one to the other
            found.append((x, y, z, GLOW * .8 * (1 - on) + (10. + 9. * min(bright * 1.6, 1.)) * on, *(color * bright * (1.1 + .15 * on))))
        return moon + found

    def draw(self, t):
        rows = [(x, z, bright, math.sin(t * .8 + n * 2)) for n, (x, y, z, bright) in enumerate(self.flies(t)) if bright > .002 and y < self.y + 25]     # only what shines costs time
        return [(t % 3600, len(rows)), (self.x, self.z, self.wide, self.high), *rows, *[(0, 0, 0, 0)] * (MOST - len(rows)), self.colors[0], self.colors[1],
                (self.seed % 977, self.step(t), t / EVERY % 4096), (*self.moon, self.wide * .027)]
