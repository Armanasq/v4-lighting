"""The one that the user puts together: what moves, on which way through the devices, in which colors, how fast and how many.

A way is a line in mm like that of all others, so what goes over the keys comes into the picture where it left them, and goes on over the wall. Each thing has a way of its own by chance, and is
quicker where nobody can see it. What it leaves behind is simply where it was before.
"""
import math

import numpy as np

from .stage import GLOW, Trail, below, beside, flat, smooth
from . import Base

THINGS = {  # mm/s, size in mm, seconds of its tail, how far it swings to the side in mm, how often a second, and how quickly its tail goes out
    "comet": (190., 11., 1.5, 0., 0., 1.7), "butterfly": (75., 30., .9, 13., .55, 3.), "plane": (150., 36., 1.2, 9., .13, 2.2), "lantern": (42., 27., 1.6, 5., .11, 3.5), "bubble": (58., 22., .7, 7., .28, 3.)}
DARK_ = 4.              # so many times quicker where nothing can show it
MOST, TAIL = 8, 10      # things, and points of a tail, that the shader takes


class World(Base):
    def begin(self):
        stage = self.stage
        self.x, self.y, self.z, self.wide, self.high, _ = stage.screen
        self.what, self.way = self.said.get("what", "comet"), self.said.get("way", "round")
        self.speed, self.size, self.tail, self.swing, self.often, self.fades = THINGS[self.what]
        self.things = []
        for n in range(self.much):
            dice = self.dice(21, n)
            trail = self.trail(dice, n)
            self.things.append((trail, (n + dice.uniform(-.25, .25)) / self.much * trail.long, dice.uniform(.8, 1.2), dice.uniform(0, 6.3), n % 2))

    # Ways

    def places(self, dice, n):
        """The parts of a way that can be seen here: over the keys from front to back, up the picture (or the lights round it), and out beside it. Each a list of points."""
        stage, x, side = self.stage, self.x, 1 if n % 2 else -1
        keys = []
        if stage.keys:
            left, back, right, front = stage.board
            keys = [(dice.uniform(left, right), back + (front - back) * u, 0.) for u in (.95, .55, .15)]
        if stage.has("picture") or not stage.has("ring"):
            a, wide = dice.uniform(-2.5, -1.7) + (0 if side > 0 else math.pi), dice.uniform(.14, .34)     # so that it is on the side on which it leaves
            up = [(x + self.wide * wide * math.sin(a + 3.6 * u), self.y, self.z + self.high * u) for u in (-.15, .10, .32, .55, .80)]
        else:           # no picture: it keeps to the lights
            up = [(x + side * self.wide * u, self.y, self.z + self.high * v) for u, v in ((-.05, .0), (-.45, .1), (-.5, .55), (-.4, 1.), (.1, 1.), (.4, 1.))]
        if not stage.has("picture") and not stage.has("ring") and stage.keys:
            up = []
        out = [(beside(stage, side), self.y, self.z + self.high * u) for u in (.85, .45, .05)] if up else []
        return keys, up, out, side

    def trail(self, dice, n):
        keys, up, out, side = self.places(dice, n)
        first = keys[0] if keys else (up[0][0], self.y + 200, 0.)
        lone = not keys or not up       # only one device to be on
        if self.way == "up" and up:
            points = [(first[0], first[1] + 60, 0.), *keys, *up, (up[-1][0] + dice.uniform(-60, 60), self.y, self.z + self.high * 1.12), (up[-1][0] + dice.uniform(-90, 90), self.y, self.z + self.high * 1.12 + 260)]
            return self.along(smooth(points), closed=False)
        if self.way == "across" and not (lone and keys):
            level = dice.uniform(.2, .85)
            over = [(self.x + side * self.wide * u, self.y, self.z + self.high * min(max(level + dice.uniform(-.14, .14), .05), .97)) for u in (-.62, -.3, 0., .3, .62)]
            back = [(k[0], k[1], 0.) for k in sorted(((dice.uniform(self.stage.board[0], self.stage.board[2]), dice.uniform(self.stage.board[1], self.stage.board[3])) for _ in range(4)), key=lambda k: -side * k[0])] if keys else [(self.x, self.y - 300, self.z)]
            points = [*over, *back]
        elif self.way == "wander" and not lone:
            points = []
            for _ in range(3):
                some, more, beyond, _ = self.places(dice, dice.randrange(2))
                points += dice.sample(some, 2) + dice.sample(more, 3) + (beyond if dice.random() < .5 else [])
        elif lone and keys:             # round and round over the keys
            left, back, right, front = self.stage.board
            points = [((left + right) / 2 + (right - left) * .52 * math.cos(a) * dice.uniform(.6, 1.1), (back + front) / 2 + (front - back) * .5 * math.sin(a) * dice.uniform(.5, 1.2), 0.) for a in np.arange(9) * 2 * math.pi / 9]
        else:
            points = [*keys, *up, *out, *(below(self.stage, out[-1][0], first, side)[:-1] if out else [])]
        if self.way == "back":
            points = points[::-1]
        return self.along(smooth([*points, points[0]]), closed=True)

    def along(self, line, closed):
        """A Trail of (x, y, z, how much of it is there)."""
        board, stage = self.stage.board, self.stage
        x, y, z = line.T
        on = (np.abs(y - self.y) < 12) & (np.abs(x - self.x) < self.wide / 2 + (110 if stage.has("ring") else 25)) & (z > self.z - 50) & (z < self.z + self.high + (110 if stage.has("ring") else 25))
        if board:
            on |= (x > board[0] - 30) & (x < board[2] + 30) & (y > board[1] - 25) & (y < board[3] + 25) & (np.abs(z) < 12)
        on |= (z < -20) & stage.has("floor")
        on = np.convolve(on, np.ones(17), "same") > 0       # it hurries only well away from what shows it: over an edge it goes at one speed
        slower = np.convolve(np.pad(np.where(on, 1., DARK_), 6, mode="edge"), np.ones(13) / 13, "valid")
        steps = np.linalg.norm(np.diff(line, axis=0), axis=1) / self.speed / ((slower[1:] + slower[:-1]) / 2)
        t = np.concatenate([[0.], np.cumsum(steps)])
        much = np.ones(len(t)) if closed else np.clip(np.minimum(t, t[-1] - t) / 1.2, 0, 1)
        if not closed:
            t, line, much = np.append(t, t[-1] + .8), np.vstack([line, line[-1:]]), np.append(much, 0.)
        return Trail(t, np.column_stack([line, much]))

    def where(self, thing, times):
        """(moments, x y z how much) of a thing."""
        trail, since, how, a, _ = thing
        found = trail.many((np.asarray(times) * how + since) % trail.long)
        if self.swing:      # it swings to the side: on the desk along x, else up and down as well
            s = np.asarray(times) * self.often * 2 * math.pi * how + a
            found[:, 0] += self.swing * np.sin(s)
            up = np.abs(found[:, 1] - self.y) < 12
            found[:, 2] += np.where(up, self.swing * .8 * np.sin(s * 1.37 + 1), 0)
            found[:, 1] += np.where(~up & (np.abs(found[:, 2]) < 4), self.swing * .6 * np.sin(s * 1.37 + 1), 0)
        return found

    def glows(self, t):
        found = []
        for thing in self.things:
            colors, a = (self.colors[:2] if thing[4] == 0 else self.colors[1::-1]), thing[3]
            ago = np.arange(6) / 5 * self.tail
            beat = {"butterfly": .75 + .25 * math.sin(t * 7 + a), "lantern": .9 + .1 * math.sin(t * 3.1 + a) * math.sin(t * 5.3)}.get(self.what, 1.)
            for k, (x, y, z, much) in enumerate(self.where(thing, t - ago)):
                keys = abs(z) < 12 and abs(y - self.y) > 40
                wide = (8. + self.size * .22 if keys else GLOW) * (1 - .06 * k)
                found.append((x, y, 0. if keys else z, wide, *((colors[0] * beat if k == 0 else colors[1] * .6 * math.exp(-self.fades * ago[k])) * much)))
                if keys and k == 0:
                    found.append((x, y, 0., GLOW, *(colors[0] * .16 * much)))
        return found

    def draw(self, t):
        rows = [(t % 3600, len(self.things)), (self.x, self.z, self.wide, self.high), (list(THINGS).index(self.what), self.size, self.fades * self.tail, self.seed % 977), *self.colors[:2]]
        rows += [()] * (8 - len(rows))
        ago = np.arange(TAIL) / (TAIL - 1) * self.tail
        for thing in self.things:
            line = self.where(thing, t - ago)
            soon = self.where(thing, [t + .05])[0]
            for one in (*line, soon):
                if one[2] < 12 and 14 <= one[1] - self.y < 250:
                    one[1], (one[0], one[2]) = self.y, flat(self.stage, *one[:2], 0.)
            near = (np.abs(line[:, 1] - self.y) < 14) & (np.abs(line[:, 0] - self.x) < self.wide / 2 + 60) & (line[:, 2] > self.z - 260) & (line[:, 2] < self.z + self.high + 70)
            if not near[0] and not near[1:].any():
                rows += [(0, -999)] + [()] * 5
                continue
            line[~near, :3] = (0, 0, -999.)
            heading = math.atan2(soon[2] - line[0, 2], soon[0] - line[0, 0]) if near[0] else 0.
            rows += [(line[0, 0], line[0, 2], heading, line[0, 3] + 2 * thing[4]), *line[:, (0, 2)].reshape(-1, 4)]
        return rows
