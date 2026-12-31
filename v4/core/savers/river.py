"""The river that runs upward: springs between the keys, a stream to the back edge, a waterfall that falls up through the picture, and mist on the wall where it goes over the top.

Only one sign is wrong in it: its weight pulls up. So the water runs together and up the monitor, faster and faster, v = sqrt(v0^2 + 2 g h), its threads drawn thin as it speeds up, and breaks into
drops and mist above. Each surge that comes from the springs is seen on the keys first, then in the fall, then on the wall. When the moon is high enough a rainbow stands in the mist, at 42 degrees
round the point away from it, as one does by night: hardly any color, and then for a while more.
"""
import math

import numpy as np

from .stage import smooth
from . import Base, rgb

LIGHT = 260.            # mm/s^2 with which it falls up
FIRST = 55.             # mm/s at the picture's lower edge
RUNS = 105.             # mm/s over the keys
STEP = 20.              # mm from one piece of it to the next
GLINT = 85.             # mm of water from one glint to the next: shorter ones would flicker on a key
BOW = 74.               # seconds from one rainbow to the next
RAINBOW = [rgb(c) for c in (0xFF2010, 0xFF7A10, 0xFFE020, 0x20FF40, 0x10A0FF, 0x3020FF, 0x9010FF)]


class World(Base):
    def begin(self):
        stage = self.stage
        self.x, self.y, self.z, self.wide, self.high, _ = stage.screen
        dice = self.dice(11)
        self.lip = self.x + self.wide * dice.uniform(-.10, .10)             # where the fall is, and half its width
        self.half = self.wide * .115
        self.springs, self.beds = [], []
        if stage.keys:
            left, back, right, front = stage.board
            mouth = min(max(self.lip, left + 30), right - 30)
            for n in range(2 + self.much):
                a = stage.key(left + (right - left) * ((n + .5) / (2 + self.much) + dice.uniform(-.06, .06)), dice.uniform(back + (front - back) * .55, front - 8))
                toward = mouth + (a[0] - mouth) * .32
                bends = [a, (a[0] + (toward - a[0]) * .25 + dice.uniform(-16, 16), a[1] + (back - a[1]) * .35), (a[0] + (toward - a[0]) * .7 + dice.uniform(-14, 14), a[1] + (back - a[1]) * .72), (toward, back - 6)]
                line = smooth(bends, 6.)
                self.beds.append((line, np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])))
                self.springs.append((a, dice.uniform(0, 9), dice.uniform(6.5, 9.5)))
            most = max(far[-1] for _, far in self.beds)                 # where the water is so many mm from its spring
            self.table = np.array([[np.interp(np.arange(most + 2), far, line[:, i]) for i in (0, 1)] for line, far in self.beds]).transpose(0, 2, 1)
            self.ends, self.steps = np.array([[far[-1]] for _, far in self.beds]), np.arange(0, most, STEP)[None]
            self.since = np.array([one[1:] for one in self.springs]).T[:, :, None]
        self.mist = [(dice.uniform(9, 14), dice.uniform(0, 14)) for _ in range(6)]
        self.gate = (stage.board[1] - self.y if stage.board else 100.) / RUNS / 1.7       # seconds in the dark between keys and picture
        self.rises = (math.sqrt(FIRST ** 2 + 2 * LIGHT * self.high) - FIRST) / LIGHT        # and from the lower to the upper edge

    def surge(self, t):
        """How much water leaves the springs: it swells every now and then."""
        return .55 + .45 * np.maximum(0., np.sin(t * 2 * math.pi / 13.) + .35 * np.sin(t * 2 * math.pi / 7.3 + self.seed % 6)) / 1.35

    def bow(self, t):
        """How strong the rainbow is."""
        s = (t + BOW * .62) % BOW
        return max(0., min(1., s / 6., (24 - s) / 9.)) if s < 24 else 0.

    def glows(self, t):
        water, moon, _ = self.colors
        found = []
        for spring, since, every in self.springs:                       # the water wells up
            found.append((*spring, 0., 7. + 3 * math.sin(t * 2 + since), *(water * (.35 + .5 * math.exp(-((t + since) % every) * 1.3)) + moon * .10)))
        if self.springs:                                                # and runs: all beds at once, a row for each
            s = (t * RUNS) % STEP + self.steps
            since, every = self.since
            age = t - s / RUNS                                          # when this water left its spring: what it is goes with it
            name = age * RUNS / GLINT
            i, f = np.floor(name), name % 1
            a, b = np.sin(i * 12.9898 + since * 7) * 43758.5453 % 1, np.sin((i + 1) * 12.9898 + since * 7) * 43758.5453 % 1
            glint = np.maximum(0., a + (b - a) * f * f * (3 - 2 * f) - .5) * 1.5
            much = np.clip(np.minimum(s, self.ends - s) / STEP, 0, 1)   # each comes and goes softly
            run, shine = much * self.surge(age) * (.05 + .55 * np.exp(-((age + since) % every - 1.6) ** 2 / .9) + .35 * glint), much * glint * .22
            bed, k = np.nonzero(much)
            rows = np.empty((len(bed), 7))
            rows[:, :2], rows[:, 2], rows[:, 3] = self.table[bed, s[0, k].astype(int)], 0., 11.
            rows[:, 4:] = run[bed, k, None] * water + shine[bed, k, None] * moon
            found += rows.tolist()
        stage = self.stage
        up = t - self.gate
        if stage.has("ring"):
            low, high = self.surge(up), self.surge(up - self.rises)
            swirl = .12 * math.sin(t * 1.9) + .08 * math.sin(t * 3.1 + 1)
            found += [(self.lip, self.y, self.z - 5, 60., *(water * low * (.42 + swirl) + moon * .06)), (self.lip, self.y, self.z + self.high + 25, 85., *(water * high * (.48 - swirl) + moon * .30 * high))]
            for n in range(6):                                           # the mist drifts away to both sides and sinks
                long, since = self.mist[n]
                side, s = 1 if n % 2 else -1, ((t + since) % long) / long
                x = self.lip + side * (40 + s * (self.wide * .62 - side * self.lip))
                z = self.z + self.high * (1.12 - .75 * s * s)
                x = max(min(x, self.x + self.wide / 2 + 20), self.x - self.wide / 2 - 20)
                found.append((x, self.y, z, 60. + 50 * s, *((water * .30 + moon * .16) * math.sin(math.pi * s) ** .8 * high)))
            much = self.bow(t)
            if much > .01:
                for n, color in enumerate(RAINBOW):                     # its two feet stand on the wall beside the picture, red outside
                    for side in (-1, 1):
                        a = .22 + .115 * n
                        found.append((self.x + side * (self.wide / 2 + 5), self.y, self.z + self.high * (1.0 - a), 26., *(color * much * .55)))
        if stage.has("floor") or stage.has("rear"):
            found.append((self.lip * .5, self.y + 30, -30., 170., *(water * .16 * self.surge(up + 1))))
        return found

    def draw(self, t):
        up = t - self.gate
        return [(t % 3600, self.much), (self.x, self.z, self.wide, self.high), (self.lip, self.half, FIRST, LIGHT), (self.bow(t), self.seed % 977, 2 * math.pi / 13., (up * 2 * math.pi / 13.) % (2 * math.pi)),
                (up * 2 * math.pi / 7.3 % (2 * math.pi), self.seed % 6), *self.colors]
