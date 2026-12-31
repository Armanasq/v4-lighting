"""The seed: it sprouts at the key that was pressed last, creeps over the keys, climbs up the monitor and blossoms on the wall. Each day on which it plays it comes back bigger.

While it stands up there, its roots go on over the keys, further and further, and small blossoms open where they end.
It grows from its tip only, as plants do: a shoot comes from the stem at a place that the tip has passed, a leaf unfolds behind it, and the blossoms open last. Leaves stand at both sides in turn. Its
sap shines: every few seconds a pulse of light starts at the key, runs up the stem and the shoots as fast as the way is long, and lets the blossoms on the wall glow up. In the end it lets its petals
fall, on the wall and into the keys, and a new one sprouts where one of them fell.
"""
import json
import math

import numpy as np

from .. import settings
from .stage import beside, smooth
from . import Acts, Base

CREEPS, HIDDEN, CLIMBS, SHOOTS = 30., 120., 24., 17.    # mm/s: over the keys, in the dark, up the stem, in a shoot
OPENS = 7.              # seconds until a blossom is open
STANDS = 34.            # seconds in full bloom
FALLS = 13.             # and in which the petals fall
PULSE, RUNS = 7.4, 210. # seconds from one pulse of the sap to the next, and mm/s of it
MOST = 14               # days until it is as big as it gets
TWIGS, BLOOMS, PETALS = 7, 7, 8
ROOTS, KNOT = 7, 15.     # how many run over the keys, and mm from one light of them to the next


def bent(a, b, c, s):
    return (1 - s) ** 2 * a + 2 * s * (1 - s) * b + s * s * c


def days(today, keep=False):
    """On how many days it has played, today too. `keep`: it plays today, so write that down."""
    path = settings.data() / "seed.json"
    try:
        said = json.loads(path.read_text(encoding="utf-8"))
        many, last = int(said["days"]), int(said["day"])
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        many, last = 0, 0
    if last != today:
        many = min(max(many, 0), 9999) + 1
        if keep:
            settings.write(path, json.dumps({"days": many, "day": today}))
    return max(many, 1)


class Act:
    pass


class World(Base):
    def begin(self):
        self.x, self.y, self.z, self.wide, self.high, _ = self.stage.screen
        self.acts = Acts(self.make)

    def make(self, number, before):
        dice, act, stage = self.dice(14, number), Act(), self.stage
        size = min(max(self.days, 1), MOST) / MOST
        size = min(1., size * dice.uniform(.94, 1.06))
        start = stage.key(*(before.next if before else self.hand)) if stage.keys else self.hand
        x, foot, wide, high = self.x, self.z, self.wide, self.high
        base = min(max(start[0] + dice.uniform(-60, 60), x - .30 * wide), x + .30 * wide)
        act.number, act.start = number, start
        act.keys, act.crept = np.zeros((0, 3)), 0.
        if stage.keys:
            back = stage.board[1]
            line = smooth([(*start, 0.), (start[0] + dice.uniform(-45, 45), start[1] + (back - start[1]) * .5, 0.), (start[0] + (base - start[0]) * .4, back - 8, 0.)], 9.)
            act.keys, act.crept = line, float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum())
        act.gap = (math.dist((*act.keys[-1][:2],), (base, self.y)) + foot) if stage.keys else 40.
        act.up = act.crept / CREEPS + act.gap / HIDDEN              # when its tip comes over the picture's lower edge
        lean = dice.choice((-1, 1)) * dice.uniform(.04, .11) * wide
        top = high * (.50 + .44 * size)
        middle = np.array([base + lean, foot + top * .52])
        act.stem = [np.array([base, foot - 4]), np.array([base - lean * .5, foot + top * .24]), middle], [middle, 2 * middle - np.array([base - lean * .5, foot + top * .24]), np.array([base + lean * dice.uniform(.6, 1.6), foot + top])]
        act.stem[1][1] = np.array([act.stem[1][1][0], min(act.stem[1][1][1], foot + top * .82)])
        act.long_ = [self.length(*part) for part in act.stem]
        act.twigs = []                                              # (its three points, when it starts, how long it takes, how far its foot is from the edge)
        n = min(TWIGS, 3 + round(4 * size))
        ring = stage.has("ring")
        for k in range(n):
            u, side = .16 + .80 * (k + dice.uniform(.2, .6)) / n, 1 if (k + number) % 2 else -1
            part = 0 if u < .52 else 1
            s = u / .52 if part == 0 else (u - .52) / .48
            a = bent(*act.stem[part], s)
            far = wide * (.17 + .30 * size) * dice.uniform(.65, 1.15)
            leaves = ring and (k < 4 or size > .6)                  # over the edge and onto the wall
            tip = np.array([beside(stage, side) if leaves else a[0] + side * far, min(foot + high * (1.02 if leaves else .93), a[1] + dice.uniform(.05, .30) * high)])
            b = np.array([a[0] + (tip[0] - a[0]) * .45, a[1] + dice.uniform(-.02, .10) * high - (.05 * high if leaves else 0)])
            begins = act.up + (act.long_[0] * min(u / .52, 1) + act.long_[1] * max(0., (u - .52) / .48)) / CLIMBS
            long = self.length(a, b, tip)
            act.twigs.append((a, b, tip, begins, long / SHOOTS / (1.6 if leaves else 1), act.gap + act.crept + (begins - act.up) * CLIMBS, long, leaves))
        ends = [(tip, begins + takes, far + long, leaves) for *_, tip, begins, takes, far, long, leaves in act.twigs]
        ends.append((act.stem[1][2], act.up + sum(act.long_) / CLIMBS, act.crept + act.gap + sum(act.long_), False))
        act.blooms = [(place, at, far, leaves, dice.uniform(.75, 1.15) * (.7 + .4 * size), dice.uniform(0, 6.3), dice.randrange(2)) for place, at, far, leaves in ends][-BLOOMS - 1:]
        act.full = max(at for _, at, *_ in act.blooms) + OPENS
        act.sheds = act.full + STANDS
        act.long = act.sheds + FALLS
        act.petals = [(*act.blooms[k % len(act.blooms)][0], dice.uniform(0, 5.5), dice.uniform(20, 55), dice.uniform(0, 6.3), dice.uniform(38, 60), k % 2) for k in range(PETALS)]
        act.roots = self.roots(act, self.dice(15, number), size) if stage.keys else []
        act.next = (dice.uniform(stage.board[0], stage.board[2]), dice.uniform(stage.board[1] + 30, stage.board[3])) if stage.keys else self.hand
        return act

    def roots(self, act, dice, size):
        """[(their points, how many mm from the seed each is, when it starts, mm/s), ...]: each goes its own way to a part of the keys where none is yet, the last ones out of another one."""
        left, back, right, front = self.stage.board
        found, ends = [], [act.start]
        for k in range(3 + round((ROOTS - 3) * size)):
            foot, far, begins = (*act.start, 0.), 0., 3. + 1.5 * k
            to = max((self.stage.key(dice.uniform(left, right), dice.uniform(back, front)) for _ in range(12)), key=lambda key: min(math.dist(key, p) for p in ends))
            if k > 2:                                               # it grows out of the one that passes nearest
                points, fars, start, fast = min(found, key=lambda one: np.linalg.norm(one[0][:, :2] - to, axis=1).min())
                at = int(np.linalg.norm(points[:, :2] - to, axis=1).argmin() * .6)
                foot, far = tuple(points[at]), fars[at]
                begins = start + (fars[at] - fars[0]) / fast + 1
            way = np.subtract(to, foot[:2]) * (.25 + .75 * size)    # a young one does not come so far
            side = np.array([-way[1], way[0]]) * dice.uniform(-.35, .35)
            line = smooth([foot, (*(foot[:2] + way * .35 + side), 0.), (*(foot[:2] + way * .7 - side * .4), 0.), (*(foot[:2] + way), 0.)], KNOT)
            fars = far + np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
            found.append((line, fars, begins, max((fars[-1] - fars[0]) / max(act.full + 14 - begins, 8.), 4.)))
            ends.append(tuple(line[-1][:2]))
        return found

    @staticmethod
    def length(a, b, c):
        line = np.array([bent(a, b, c, s) for s in np.linspace(0, 1, 9)])
        return float(np.linalg.norm(np.diff(line, axis=0), axis=1).sum())

    def pulse(self, now, far):
        """How bright the sap is so many mm from the seed."""
        since = (now - far / RUNS) % PULSE
        return math.exp(-((since - 1) / .42) ** 2) if now > far / RUNS else 0.

    @staticmethod
    def there(act, now):
        """How much of it is still there: it fades with its last petals."""
        s = min(max((now - act.sheds - 5) / (FALLS - 6), 0.), 1.)
        return 1 - s * s * (3 - 2 * s)

    def bloom(self, act, now, bloom):
        """How far a blossom is open."""
        s = min(max((now - bloom[1]) / OPENS, 0.), 1.)
        closed = min(max((now - act.sheds - bloom[5] * .5) / 3.5, 0.), 1.)
        return s * s * (3 - 2 * s) * (1 - closed)

    def glows(self, t):
        leaf, *petal = self.colors
        act, now, _ = self.acts.at(t)
        there, found = self.there(act, now), []
        crept, n = min(now * CREEPS, act.crept), len(act.keys)
        far = 0.
        for k in range(n):
            far += math.dist(act.keys[k], act.keys[k - 1]) if k else 0.
            if far > crept:
                break
            new = max(0., 1 - (now - far / CREEPS) / 1.4) if act.crept > crept - 1 else 0.
            found.append((*act.keys[k], 6.5, *(leaf * (.13 + .62 * self.pulse(now, far) + .8 * new) * there)))
        if n:                                                       # the seed glows on, and swells before each pulse
            found.append((*act.keys[0], 9., *(petal[0] * (.22 + .5 * self.pulse(now + .25, 0)) * there)))
        for k, (line, fars, begins, fast) in enumerate(act.roots):
            gone = (now - begins) * fast
            for (x, y, _), far in zip(line, fars):
                s = far - fars[0]
                if s > gone:
                    break
                new = max(0., 1 - (gone - s) / fast / 2.2)
                found.append((x, y, 0., 8., *(leaf * (.07 + .42 * self.pulse(now, far) + .5 * new) * there)))
            else:                                                   # where it ends, a small blossom
                since = min((gone - fars[-1] + fars[0]) / fast / 4., 1.)
                found.append((*line[-1], 11., *(petal[k % 2] * since * (.30 + .5 * self.pulse(now, fars[-1])) * there)))
        for bloom in act.blooms:
            place, _, far, leaves, size, _, which = bloom
            much = self.bloom(act, now, bloom)
            if much > 0:
                found.append((place[0], self.y, place[1], 58. * size, *(petal[which] * much * (.40 + .75 * self.pulse(now, far)) * (1. if leaves else .5))))
        for a, b, c, begins, takes, far, long, leaves in act.twigs:  # a shoot that passes the edge of the picture shines green there
            s = min(max((now - begins) / takes, 0.), 1.)
            if leaves and s > .8:
                x, z = bent(a, b, c, .86)
                found.append((x, self.y, z, 34., *(leaf * (.10 + .30 * self.pulse(now, far + long * .86)) * there)))
        if self.stage.has("floor") or self.stage.has("rear"):       # its roots
            found += [(act.start[0] * .6 + k * 190, self.y + 25, -34., 90., *(leaf * (.05 + .22 * self.pulse(now + .6, 120. * abs(k))) * there * min(1., now / 12))) for k in (-1, 0, 1)]
        for x, y, z, much, which in self.falling(act, now):
            found.append((x, y, z, 9. if z == 0 else 26., *(petal[which] * much)))
        return found

    def falling(self, act, now):
        """[(x, y, z, how bright, which color), ...] of the petals: they rock down before the wall, and some come to lie on the keys and go out."""
        for k, (x, z, waits, wide, since, fast, which) in enumerate(act.petals):
            s = now - act.sheds - waits
            if s < 0:
                continue
            down = z - fast * s
            if down > 0:
                yield x + wide * math.sin(s * 1.9 + since) - wide * math.sin(since), self.y, down, .55, which
            elif self.stage.board:
                rests = (s - z / fast) - .5
                if 0 <= rests < 4:
                    left, back, right, front = self.stage.board
                    at = self.stage.key(left + (right - left) * ((since * 7 + k * .37) % 1), back + (front - back) * ((since * 3 + k * .61) % 1))
                    yield *at, 0., .8 * math.exp(-rests / 1.3), which

    def draw(self, t):
        act, now, _ = self.acts.at(t)
        there = self.there(act, now)
        climbed = max(0., (now - act.up) * CLIMBS)
        grown = [min(1., climbed / act.long_[0]), min(1., max(0., climbed - act.long_[0]) / act.long_[1])]
        first = act.crept + act.gap
        rows = []
        for part, long, far, much in zip(act.stem, act.long_, (first, first + act.long_[0]), grown):
            rows += [(*part[0], *part[1]), (*part[2], much, far)]
        twigs = []
        for a, b, c, begins, takes, far, long, _ in act.twigs:
            twigs += [(*a, *b), (*c, min(max((now - begins) / takes, 0.), 1.), far)]
        twigs += [(0, -999, 0, -999), (0, -999, 0, 0)] * (TWIGS - len(act.twigs))
        blooms = [(*b[0], (9. + 13. * b[4]) * (1 if not b[3] else 1.1), self.bloom(act, now, b) + 2 * b[6]) for b in act.blooms][:BLOOMS + 1]
        blooms += [(0, -999, 1, 0)] * (BLOOMS + 1 - len(blooms))
        petals = [(x, z, k * 1.7 + now * 1.3, much + 2 * which) for k, (x, y, z, much, which) in enumerate(self.falling(act, now)) if z > 0]
        petals += [(0, -999, 0, 0)] * (PETALS - len(petals))
        return [(t % 3600, len(act.twigs)), (self.x, self.z, self.wide, self.high), (now, there, PULSE, RUNS), (self.seed % 977, act.number % 100, act.up, 0), *self.colors, *rows, *twigs, *blooms, *petals]
