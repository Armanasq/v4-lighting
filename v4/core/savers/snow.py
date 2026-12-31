"""Snow: it falls through the picture and heaps up on the lower edge of the monitor, until it is too heavy and slides off. What falls melts on the wall and runs as drops of light through the keys.

The heap grows by what falls, and lies no steeper than snow does (38 degrees). When a piece of it is too high it breaks off, falls by its weight, and glows blue where it lands. Its water runs down
to the front as drops on a slope do: each holds on, grows, lets go, runs fast, joins what lies in its way and is held again. In the picture there is a lamp in a wood at night.
"""
import math

import numpy as np

from .stage import Trail
from . import Acts, Base

PLACES = 40             # of the heap
STEEP = math.tan(math.radians(38))
FALLS = 900.            # mm/s^2
GROWS = .62             # mm/s that the heap rises in a usual fall
DROPS = 16


class Act:
    pass


class World(Base):
    def begin(self):
        stage = self.stage
        self.x, self.y, self.z, self.wide, self.high, _ = stage.screen
        dice = self.dice(8)
        self.rate = np.array([.72 + .28 * math.sin(i * .37 + dice.uniform(0, 6)) * math.sin(i * .11 + dice.uniform(0, 6)) for i in range(PLACES)])
        self.across = self.x + (np.arange(PLACES) + .5) / PLACES * self.wide - self.wide / 2
        self.lamp = self.x + self.wide * dice.choice((-1, 1)) * dice.uniform(.17, .26), self.z + self.high * .60
        self.acts = Acts(self.make)

    def make(self, number, before):
        """One heap and what becomes of it: it grows for some 20 seconds, a piece slides off, and its water runs."""
        dice, act = self.dice(9, number), Act()
        act.number = number
        act.under = before.after if before else np.zeros(PLACES)    # what still lies there
        act.slides = dice.uniform(15, 21) if before else dice.uniform(9, 11)
        act.middle = int(dice.uniform(.18, .82) * PLACES)
        act.half = dice.randint(5, 9)
        act.long = act.slides + 8.5
        heap = self.settled(act.under + self.rate * GROWS * act.slides * self.much / 3)
        act.full = heap
        gone = np.exp(-(np.abs(np.arange(PLACES) - act.middle) / act.half) ** 6)
        act.piece = heap * gone * .92
        act.after = self.settled(heap - act.piece + self.rate * GROWS * 8.5 * self.much / 3)
        act.after = np.minimum(act.after, 34)
        act.x = float(self.across[act.middle])
        act.wide = act.half * 2 * self.wide / PLACES
        act.far = self.z + 12.
        act.lands = act.slides + .9 + math.sqrt(2 * act.far / FALLS)     # .9 s: it tilts first
        act.drops = [self.drop(dice, act) for _ in range(DROPS)] if self.stage.board else []
        return act

    @staticmethod
    def settled(heap):
        """Snow that lies steeper than it can slides to its neighbors."""
        heap = heap.copy()
        step = 597 / PLACES * STEEP
        for _ in range(12):
            over = np.clip(np.diff(heap) - step, 0, None) - np.clip(-np.diff(heap) - step, 0, None)
            heap[:-1] += over * .25
            heap[1:] -= over * .25
        return heap

    def drop(self, dice, act):
        """A drop on its way from the back to the front of the keys: when, where and how large."""
        left, back, right, front = self.stage.board
        x = min(max(act.x + dice.gauss(0, act.wide * .45), left + 4), right - 4)
        t, y, when, places = dice.uniform(0, 2.4), back - 12., [], []
        when.append(t), places.append((x, y))
        while y < front + 8:
            run = dice.uniform(16, 62)                                  # it lets go and runs, then something holds it
            speed = dice.uniform(90, 240)
            x += dice.uniform(-7, 7)
            y += run
            t += run / speed
            when.append(t), places.append((x, y))
            t += dice.uniform(.05, .55)
            when.append(t), places.append((x + dice.uniform(-1, 1), y + 1.5))
        return Trail(when, places), dice.uniform(.55, 1.)

    def glows(self, t):
        act, now, _ = self.acts.at(t)
        ice, _, white = self.colors
        found, s = [], now - act.slides - .9
        falls = math.sqrt(2 * act.far / FALLS)
        if 0 <= s < falls:                                              # it falls behind the desk's edge
            z = self.z - FALLS * s * s / 2
            found += [(act.x + k * act.wide * .3, self.y, z, 34., *(white * .55 + ice * .25)) for k in (-1, 0, 1)]
        s -= falls
        if s >= 0:                                                      # it lies there and melts, and turns blue
            much = math.exp(-s / 2.6)
            found += [(act.x + k * act.wide * (.35 + .12 * s), self.y, 6., 46. + 9 * s, *((white * math.exp(-s * 1.4) * .8 + ice * .85) * much)) for k in (-1, 0, 1)]
            found += [(act.x * .9, self.y + 40, -30., 120., *(ice * .4 * much))]
            for way, size in act.drops:
                if way.t[0] <= s - .35 <= way.long:
                    x, y = way.at(s - .35)
                    fast = np.linalg.norm(way.at(s - .30) - (x, y)) > 3
                    found.append((x, y, 0., 7.5 if fast else 9., *((ice * .8 + white * .35) * size)))
                    for back in (.06, .13, .22):                        # the wet way behind it
                        a, b = way.at(s - .35 - back)
                        if b < y - 2:
                            found.append((a, b, 0., 6.5, *(ice * size * .5 * math.exp(-back * 7))))
        if self.stage.board:                                            # now and then a flake comes down on a key and melts
            left, back, right, front = self.stage.board
            for n in range(3 if self.stage.has("picture") else 9):
                dice = self.dice(13, n)
                every, since = dice.uniform(6, 9), dice.uniform(0, 9)
                dice, s = self.dice(14, n, int((t + since) // every)), (t + since) % every
                rises = min(s / .25, 1.)
                found.append((*self.stage.key(dice.uniform(left, right), dice.uniform(back, front)), 0., 7., *((white * .5 * math.exp(-s * 1.6) + ice * .4 * math.exp(-s * .8)) * rises)))
        # the lamp's light is on the wall next to it, weak, and the snow that falls beside the picture passes it
        x, z = self.lamp
        side = 1 if x > self.x else -1
        found.append((self.x + side * self.wide / 2, self.y, z, 95., *(self.colors[1] * .16 * (1 + .04 * math.sin(t * 7.1) * math.sin(t * 2.3)))))
        for n in range(3 + 2 * self.much):
            dice = self.dice(10, n)
            how, a = dice.uniform(38, 60), dice.uniform(0, 9)
            high = self.high + 160
            z = self.z + self.high + 80 - (t * how + dice.uniform(0, high)) % high
            left = dice.random() < .5
            found.append((self.x + (-1 if left else 1) * (self.wide / 2 + 12 + 14 * math.sin(t * .8 + a)), self.y, z, 15., *(white * dice.uniform(.10, .26))))
        return found

    def heap(self, act, now):
        """How high it lies at each place, and the piece that slides: (heights, how far it has slid, how far fallen)."""
        if now < act.slides:
            return self.settled(act.under + self.rate * GROWS * now * self.much / 3), 0., 0.
        s = now - act.slides
        rest = act.full - act.piece * min(1., s / .35 if s < .35 else 1.)
        rest = rest + (act.after - (act.full - act.piece)) * min(1., s / 8.5)
        return np.maximum(rest, 0), min(s, .9) ** 2 * 6., FALLS * max(0., s - .9) ** 2 / 2

    def draw(self, t):
        act, now, _ = self.acts.at(t)
        heights, slid, fell = self.heap(act, now)
        heights = heights if len(heights) == PLACES else np.zeros(PLACES)
        on = act.slides <= now and fell < 60
        piece = act.piece if on else np.zeros(PLACES)
        return [(t % 3600, self.much), (self.x, self.z, self.wide, self.high), (*self.lamp, slid + fell, 1. if on else 0.), (act.x, act.wide, act.number % 100, self.seed % 977), *self.colors,
                *heights.reshape(-1, 4), *piece.reshape(-1, 4)]
