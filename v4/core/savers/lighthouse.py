"""The lighthouse: it stands in the picture, and its beam goes round in the whole place. It runs along the wall behind the monitor, over the desk and through the keys, and out to sea.

The lamp is where it is seen in the picture, and each light is lit when the beam points at what it lights: a key, or the wall behind the picture. So the light comes up behind the monitor, runs
away over the wall faster and faster, as a real one does over a beach, and goes across the keys as a stripe. A ship that sails by stands in the light, and its shadow crosses the wall as it goes.
In the picture the beam is drawn in depth: thin when it goes away from you, and blinding in the moment in which it looks at you, as fog throws light forward.
"""
import math

import numpy as np

from .stage import FLOOR, KEYS, LAMP, PAD, REAR, RING
from . import Base

TURN = 10.              # seconds of a round. One lens: while the beam is on the keys the wall is dark, and the eye sees it come round
LOBE = math.radians(9)
SHIPS = 3
WALL = 150.             # mm from the lamp to the wall that it runs along. The true 70 would hold it behind the lamp for most of its way and let it leap over the rest


class World(Base):
    def begin(self):
        stage = self.stage
        self.x, self.y, self.z, self.wide, self.high, _ = stage.screen
        dice = self.dice(13)
        self.side = 1 if dice.random() < .5 else -1
        self.lamp = self.x + self.side * self.wide * dice.uniform(.20, .27), self.z + self.high * .70
        self.start = dice.uniform(0, math.pi)
        self.ships = [(dice.uniform(0, 1), dice.uniform(150, 230), 1 if dice.random() < .5 else -1, dice.uniform(.72, 1.35) + n * .5, dice.uniform(0, 6)) for n in range(self.much)]

    def turned(self, t):
        """Which way the beam points: 0 right, a quarter turn toward the user."""
        return self.start - t * 2 * math.pi / TURN

    def sailing(self, t):
        """[(how far across the picture, -.75 to .75, how far away, which way, how it rolls), ...]"""
        return [(way * (((t / long + since) % 1) - .5) * 1.6, far, way, math.sin(t * .8 + roll)) for since, long, way, far, roll in self.ships]

    def shine(self, lamps, t):
        across, down = lamps.points[:, 0] - self.lamp[0], np.where(np.isin(lamps.what, (RING, REAR)), -WALL, lamps.points[:, 1] - self.y)
        angle, far = np.arctan2(down, across), np.hypot(across, down)
        off = (angle - self.turned(t) + math.pi) % (2 * math.pi) - math.pi
        wide = np.hypot(LOBE, 24. / np.maximum(far, 30.))
        much = np.exp(-.5 * (off / wide) ** 2) / (1 + far / 900.)
        ring = lamps.what == RING
        much *= np.where(ring, np.exp(-.5 * ((lamps.points[:, 2] - self.lamp[1]) / (110 + .55 * far)) ** 2), 1.)
        much *= np.select([ring, np.isin(lamps.what, (KEYS, PAD)), lamps.what == REAR, lamps.what == FLOOR, lamps.what == LAMP], [1.25, 1., .85, .6, .6], .5)
        shadow = np.ones(len(lamps))
        found = np.zeros((len(lamps), 3))
        for at, away, way, roll in self.sailing(t):
            x = at * self.wide + self.x - self.lamp[0]                                           # the ship, between the lamp and the wall
            if abs(x) > 12:
                where = math.atan2(-WALL * .55, x)
                half = .5 * 34 / away / math.hypot(x, WALL * .55)
                shadow *= 1 - .93 * np.exp(-((angle - where) / half) ** 4) * (far > abs(x)) * ring
            edge = self.x + at * self.wide                                                       # its lantern, when it is beside the picture
            if abs(at) > .44:
                near = np.exp(-.5 * (((lamps.seen[:, 0] - edge) / 45) ** 2 + ((lamps.seen[:, 2] - self.z - self.high * .36) / 45) ** 2)) * ring
                found += near[:, None] * self.colors[2] * .5 * (1 + .15 * roll)
        return found + (much * shadow)[:, None] * self.colors[0]

    def draw(self, t):
        rows = [(at, far, way, roll) for at, far, way, roll in self.sailing(t)]
        return [(t % 3600, len(rows)), (self.x, self.z, self.wide, self.high), (*self.lamp, self.turned(t) % (2 * math.pi), LOBE), (self.seed % 977, self.side), *self.colors, *rows]
