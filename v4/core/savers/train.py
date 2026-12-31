"""The night train: over the keys, through the dark up the wall, across a viaduct in the picture to the station, out at the other side, down behind the desk, along the floor and back to the keys.

It is one train on one track of so many mm, and every light is where its carriage is. It brakes into the station at an even rate, waits, and pulls away at another. While it is up there, the
underground runs below the desk, one train each 13 seconds, and lets it pass when it comes down. The city lives by the hour of this
computer: the sky, the clock at the station, how many windows are still lit, and the moon with its true phase (new on 6 January 2000 at 18:14 UTC, and again each 29.530588 days).
"""
import math

import numpy as np

from .stage import GLOW, along, beside, smooth
from . import Acts, Base

GOES, BRAKES, STARTS = 230., 40., 32.   # mm/s, and mm/s^2
WAITS = 8.                              # seconds in the station
CAR = 150.                              # mm from one carriage to the next: a train that goes by right before you
PANES = .16, .39, .61, .84              # where the lit windows of a carriage are, of its length
BELOW, HEAD, FAST = 5, 13., 360.        # carriages of the underground, the seconds from one of them to the next, and its mm/s
HEADLIGHT = np.array([1., .93, .8])
NEW_MOON, MONTH = 730125.76, 29.530588  # datetime's ordinal
AWAKE = (0, .16), (1, .09), (2, .05), (4, .04), (5, .09), (6.5, .22), (8, .06), (16, .04), (17.5, .18), (19, .42), (21, .5), (22.5, .38), (24, .16)   # hour, share of the windows that are lit


class Act:
    pass


class World(Base):
    def begin(self):
        stage = self.stage
        self.x, self.y, self.z, self.wide, self.high, _ = stage.screen
        self.track, self.cars = self.z + .36 * self.high, self.much + 1    # with the engine
        self.acts = Acts(self.make)

    def make(self, number, before):
        dice, act, stage = self.dice(7, number), Act(), self.stage
        act.number, x, y, z, half = number, self.x, self.y, self.track, self.wide / 2
        right, left, marks = beside(stage, 1), beside(stage, -1), {}
        points = []
        board = stage.board
        if board:
            rows = sorted({round(k[1]) for k in stage.keys if board[0] + 20 < k[0] < board[2] - 20}) or [board[1]]
            row = rows[int(len(rows) * dice.choice((.2, .45, .45, .7)))]
            points += [(board[0] - 40, row, 0.), (board[2] + 30, row, 0.)]
            line = smooth([(board[2] + 30, row, 0.), (board[2] + 95, row - 60, 0.), (max(board[2] + 110, right) if stage.has("ring") else board[2] + 60, y + 60, 0.)])
            points += [tuple(p) for p in line[1:]]
        above = stage.has("picture") or stage.has("ring")
        if above:
            if stage.has("ring"):
                points += [(right, y, 0.), (right, y, self.z + self.high * .16)]
            points += [(x + half + 45, y, z), (x - half - 45, y, z)]
            if stage.has("ring"):
                points += [(left, y, self.z + self.high * .16), (left, y, 0.)]
        if stage.has("floor"):
            wide, deep = stage.desk
            left = left if above and stage.has("ring") else -wide * .3
            points += [(left, y, -20.), (-wide * .36, y + 10, -40.), (-wide * .45, y + 90, -40.), (-wide * .47, 0., -40.), (-wide * .43, deep / 2 - 50, -40.), (-wide * .3, deep / 2 - 30, -40.)]
        if not points:
            points = [(-300., 0., 0.), (300., 0., 0.)]
        points = [points[0], *(b for a, b in zip(points, points[1:]) if math.dist(a, b) > 1)]
        act.way = along(points, 1.)                         # by distance
        full = act.way.long + self.cars * CAR
        if above:                                           # where its middle stands in the middle of the picture
            i = int(np.argmin([abs(p[0] - x - half - 45) + abs(p[2] - z) for p in points]))
            stop = act.way.t[i] + half + 45 + self.cars * CAR / 2
            marks = stop - GOES ** 2 / 2 / BRAKES, stop, WAITS + dice.uniform(-1, 2)
        else:
            marks = None
        act.marks = marks
        act.long = (full / GOES if not marks else marks[0] / GOES + GOES / BRAKES + marks[2] + GOES / STARTS + max(0., full - stop - GOES ** 2 / 2 / STARTS) / GOES) + .6
        act.dark = [dice.random() < .12 for _ in range(self.cars * len(PANES))]
        act.below = next((float(d) for d, p in zip(act.way.t, act.way.p) if p[2] < -8), None)      # where it comes under the desk, and when
        act.comes = 0. if act.below is None else next((s for s in np.arange(0, act.long, .1) if self.gone(act, s)[0] > act.below - 150), act.long)
        return act

    @staticmethod
    def gone(act, now):
        """(mm that its front has gone, how long it has stood or None, how long it will still)."""
        if not act.marks:
            return GOES * now, None, 0
        brakes, stop, waits = act.marks
        now -= brakes / GOES
        if now < 0:
            return brakes + GOES * now, None, 0
        if now < GOES / BRAKES:
            return brakes + GOES * now - BRAKES * now * now / 2, None, 0
        now -= GOES / BRAKES
        if now < waits:
            return stop, now, waits - now
        now -= waits
        if now < GOES / STARTS:
            return stop + STARTS * now * now / 2, None, 0
        return stop + GOES ** 2 / 2 / STARTS + GOES * (now - GOES / STARTS), None, 0

    def hour(self, t):
        return (self.clock + t / self.pace) / 3600 % 24

    def glows(self, t):
        warm, _, red = self.colors
        act, now, _ = self.acts.at(t)
        front, _, _ = self.gone(act, now)
        found = self.under(act, now) if act.below else []
        for car in range(self.cars):
            for k, off in enumerate(PANES):
                s = front - (car + off) * CAR
                if not 0 < s < act.way.long:
                    continue
                x, y, z = act.way.at(s)
                flat, much = z == 0 and y > self.y + 60, min(s / 40, (act.way.long - s) / 220, 1.)    # at the end of its way it does not go out at once
                much *= 1 - .6 * sum(act.dark[car * len(PANES):(car + 1) * len(PANES)]) / len(PANES)      # where windows are dark the whole carriage is dimmer. One dark window by itself would be a flash for each key that it passes
                if car or k > 1:
                    found.append((x, y, z, 17. if flat else GLOW * .7, *(warm * (much if flat else much * .5))))
                elif k == 0:
                    found.append((x, y, z, 20. if flat else GLOW * 1.1, *(HEADLIGHT * much * (1.2 if flat else 1.1))))
        s = front - self.cars * CAR + 2
        if 0 < s < act.way.long:
            x, y, z = act.way.at(s)
            found.append((x, y, z, 11. if z == 0 and y > self.y + 60 else 50., *(red * .9 * min(1., (act.way.long - s) / 220))))
        return found

    def under(self, act, now):
        """The underground, along the rear edge of the desk and round below its right side to the front, unless the train itself comes there."""
        warm, _, red = self.colors
        found, wide, deep, long = [], *self.stage.desk, BELOW * 130.
        corners = [(-wide / 2, -deep / 2), (wide / 2 - 40, -deep / 2), (wide / 2 - 40, deep / 2 - 40), (-wide / 2, deep / 2 - 40)]
        sides = [math.dist(a, b) for a, b in zip(corners, corners[1:])]
        for n in (int(now // HEAD), int(now // HEAD) - 1):
            if n < 0 or n * HEAD + (sum(sides) + long) / FAST > act.comes:
                continue
            front = (now - n * HEAD) * FAST
            for k in range(BELOW * 3 + 1):
                s = front - k * long / BELOW / 3
                much = min(max(min(s / 200, (sum(sides) - s) / 200), 0.), 1.)
                for (ax, ay), (bx, by), side in zip(corners, corners[1:], sides):
                    if 0 <= s < side:
                        found.append((ax + (bx - ax) * s / side, ay + (by - ay) * s / side, -40., 34., *(HEADLIGHT * 1.1 * much if k == 0 else red * .8 * much if k == BELOW * 3 else warm * .8 * much * (1. if k % 3 else .4))))
                    s -= side
        return found

    def busy(self, t):
        return True

    def draw(self, t):
        act, now, _ = self.acts.at(t)
        front, stood, left = self.gone(act, now)
        entry = next((float(d) for d, p in zip(act.way.t, act.way.p) if abs(p[2] - self.track) < 1 and p[0] > self.x), None) if act.marks else None
        head = self.x + self.wide / 2 + 45 - (front - entry) if entry is not None else 1e5
        hour = self.hour(t)
        high = math.sin(2 * math.pi * (hour - 6) / 24)
        lit = float(np.interp(hour, *zip(*AWAKE)))
        phase = (self.day + hour / 24 - NEW_MOON) / MONTH % 1
        across = ((hour - 12 - phase * 24 + 12) % 24 - 12) / 7.                 # it stands highest so much later each day; -1 rising, 1 setting
        doors = 0. if stood is None else min(1., stood / 1.2, max(0., left - .8))
        return [(t % 3600, self.cars), (self.x, self.z, self.wide, self.high), (head, self.track, CAR, doors), (hour, lit, high, act.number % 50),
                (self.x + across * self.wide * .46, self.z + self.high * (.93 - .30 * across * across), phase, 1. if abs(across) < 1.25 else 0.), (self.seed % 977, 1. if stood is not None or act.marks and now > act.marks[0] / GOES + GOES / BRAKES else 0.),
                *self.colors]
