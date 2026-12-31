"""The sea on the wall. The monitor stands in it, the keyboard is its beach, and below the desk it is deep.

What is worked out and what is drawn. The surface over the desk is the wave equation of shallow water in a tank as large as the desk and the gap behind it, with
walls that throw waves back; each press is a drop at its true place. The swell is a few long waves that each run at the speed of deep water for their length, slowed
down as if the sea were large. Water runs out by Torricelli's law: fast at first, slower the lower it stands. The rest is drawn: colors, foam, the light net on the sand, the beach.
How plankton lights up, where water is sheared and for about a second, is as seen in real dinoflagellates; how bright is chosen.

    level    mm above the desk's top where the surface stands on the wall, DRY when it is empty. The ring's sides show it to one LED, the strip on the rear face below shows the
             deep water: bright patches where a crest gathers the light
    wind     what typing leaves behind, 0 to 1. It dies away, and without it the water is a mirror: below the line stands the same sky upside down
"""
import math
import time

import numpy as np

from ..core import pictures
from . import made

CELL, STEP = 25., 1 / 60       # mm and seconds of the tank
GAP = 70.                      # mm of it behind the desk, up to the wall
SPEED, LASTS = 430., 4.5       # mm/s of a wave on it, and seconds until it is a third
DRY, SURGE = -70., 9.          # the empty sea, and seconds in which it rises
EMPTIES = 8.                   # seconds until the last of it is gone
RUNS = 520.                    # mm/s along the floor
CALMS = 32.                    # seconds until a third of the wind is left when nobody types
PRESS, STORM = .035, (.5, .95)  # wind of one press, and from where to where it is a storm
SWELL = ((1250, 1., 1), (820, .8, -1), (610, .6, 1), (430, .42, 1), (330, .3, -1))  # mm from crest to crest, height against the first, and which way it runs
LONG, HIGH, WAY = np.array(SWELL, float).T
HOLDS = 1300.                  # how much smaller than a real sea: a wave of 820 mm passes in 5 s
SOFT = .13                     # seconds, twice, over which the wall shows a wave, so that fast typing, which throws up to ten a second, does not make it flicker
NET = np.array(((150, .3, 1.), (118, 1.5, 1.2), (175, 2.6, .8), (131, 4., 1.1), (104, 5.3, 1.35)))  # the light net: mm from line to line, which way, how fast
GLOWS = .9                    # seconds until plankton is a third as bright
SKIES = {                      # light at the horizon, half the way up and at the top; sun or moon; and how much of it there is on the water
    "rise": ((1., .50, .10), (.95, .30, .20), (.20, .26, .55), (1., .78, .30), .8),
    "day": ((.40, .66, 1.), (.12, .40, 1.), (.03, .20, .80), (1., .92, .70), .6),
    "set": ((1., .34, .0), (1., .13, .02), (.42, .03, .20), (1., .55, .03), 1.),
    "night": ((.012, .028, .075), (.008, .016, .055), (.004, .008, .035), (.80, .90, 1.), .55)}
NOW, OWN = "As outside", ("rise", "day", "set", "night")
HOURS = ((0, "night"), (5, "night"), (6.3, "rise"), (8.5, "day"), (16.2, "day"), (18.2, "set"), (19.6, "night"), (24, "night"))  # ponytail: the same all year. The sun of the place needs its latitude


def clip(v, low, high):
    return np.minimum(np.maximum(v, low), high)   # np.clip takes three times as long for so few


def step(low, high, v):
    v = min(max((v - low) / (high - low), 0.), 1.) if isinstance(v, float) else clip((v - low) / (high - low), 0, 1)
    return v * v * (3 - 2 * v)


def sky(which, hour):
    """(horizon, middle, top, sun or moon, glade), and how far the sun or the moon is on its way over the monitor, 0 to 1 from left to right."""
    if which:
        return tuple(np.array(v, float) for v in SKIES[OWN[which - 1]]), (.09, .45, .885, .36)[which - 1]
    (a, one), (b, other) = next((p, q) for p, q in zip(HOURS, HOURS[1:]) if p[0] <= hour <= q[0])
    part = float(step(a, b, hour))
    way = (hour - 6) / 12 if 6 <= hour <= 18 else ((hour - 18) % 24) / 12
    return tuple(np.array(p, float) * (1 - part) + np.array(q, float) * part for p, q in zip(SKIES[one], SKIES[other])), way


class Show(made.Base):
    locks = True

    def __init__(self, stage):
        self.last = self.phase = None
        self.level, self.wind, self.night = DRY, .45, 0.
        self.since, self.full, self.behind = 0., False, 0.   # when it began to rise or to run out, which of both, and time of the tank not yet stepped
        self.clock = self.flow = 0.      # seconds, and those of all that waves by itself: they stand still when the sea is a mirror
        self.turns, self.drops = None, []
        self.high = None
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        shape = round((stage.depth + GAP) / CELL), round(stage.width / CELL)
        if self.high is None or self.high.shape != shape:
            self.high, self.fast, self.glow, self.slow, self.soft = (np.zeros(shape) for _ in range(5))
        x, y, self.z = stage.spots.T
        self.x, self.y = x, y
        self.ring, self.wall, self.floor, self.desk = (stage.on(where) for where in (made.RING, made.WALL, made.FLOOR, made.DESK))
        self.low, self.top = (self.z[self.ring].min(), self.z[self.ring].max()) if len(self.ring) else (0., 170.)
        self.stands = float(self.low + .5 * (self.top - self.low))
        self.left, self.right = (x[self.ring].min(), x[self.ring].max()) if len(self.ring) else (-280., 280.)
        across = clip((x + stage.width / 2) / CELL - .5, 0, shape[1] - 1.001)
        along = clip((np.where(np.isin(np.arange(len(x)), self.desk), y, -1e9) + stage.depth / 2 + GAP) / CELL - .5, 0, shape[0] - 1.001)
        j, i, v, u = along.astype(int), across.astype(int), along % 1, across % 1
        self.cell = np.stack([j * shape[1] + i, j * shape[1] + i + 1, (j + 1) * shape[1] + i, (j + 1) * shape[1] + i + 1])   # the four around each light
        self.share = np.stack([(1 - v) * (1 - u), (1 - v) * u, v * (1 - u), v * u])
        # Each keyboard is a beach. What else lies on the desk is on that of the whole desk
        self.back, self.front = np.full(len(x), -stage.depth / 2), np.full(len(x), stage.depth / 2)
        for board in stage.boards():
            self.back[board], self.front[board] = y[board].min(), max(y[board].max(), y[board].min() + 60)
        self.way = (y + stage.depth / 2) + np.maximum(0, stage.width / 2 - 40 - np.abs(x)) * (y > stage.depth / 2 - 60)  # mm along the floor strips from the wall

    def tell(self, values, colors, tempo):
        super().tell(values, colors, tempo)
        found = [pictures.linear(c) for c in self.palette]
        self.paints = [found[min(i, len(found) - 1)] for i in range(4)]   # deep, shallow, foam and plankton

    def touch(self, x, y, z, strength, now):
        self.wind = min(1., self.wind + PRESS * strength)
        self.drops.append((x, y, strength * self.values["strength"]))

    # The water

    def _step(self):
        rows, columns = self.high.shape
        for x, y, strength in self.drops:
            a, b = (np.arange(columns) + .5) * CELL - self.stage.width / 2 - x, (np.arange(rows) + .5) * CELL - self.stage.depth / 2 - GAP - y
            away = np.add.outer(b * b, a * a) / 48 ** 2
            self.fast += 34 * strength * (1 - away) * np.exp(-away)   # a hole and the rim around it hold as much water as before
            self.glow = np.maximum(self.glow, strength * np.exp(-away * 2.2))
        self.drops = []
        bend, down, right = np.zeros_like(self.high), np.diff(self.high, axis=0), np.diff(self.high, axis=1)   # nothing passes the walls
        bend[:-1] += down
        bend[1:] -= down
        bend[:, :-1] += right
        bend[:, 1:] -= right
        self.fast += STEP * ((SPEED / CELL) ** 2 * bend - 2 / LASTS * self.fast)
        self.high += STEP * self.fast
        self.slow += STEP / SOFT * (self.high - self.slow)
        self.soft += STEP / SOFT * (self.slow - self.soft)
        self.glow = np.maximum(self.glow * math.exp(-STEP / GLOWS), clip((np.abs(self.fast) - 2.4) / 11, 0, .8))
        self.glow[self.glow < .004] = 0

    def _swell(self, x, y, t):
        """Height in parts of the first wave, and its slope the same way."""
        k = 2 * math.pi / LONG
        turn = np.multiply.outer(k * WAY, x) + (.35 * k * y + self.turns[:5])[:, None] - np.multiply.outer(np.sqrt(9810 / HOLDS * k) * 2.1, t)
        height, slope = HIGH @ np.sin(turn), HIGH * WAY @ np.cos(turn)
        # Most of what one sees is the whole sea that swings from side to side, as in a bath tub that somebody bumped
        half = math.pi / self.stage.width
        swing = 1.9 * np.sin(math.sqrt(9810 / HOLDS * half) * 2.1 * t + self.turns[5]) * (1 + .35 * np.sin(.11 * t + self.turns[6]))
        return height / 2.4 - swing * np.sin(half * x), slope / 1.7 - .6 * swing * np.cos(half * x)

    def _move(self, passed, locked):
        if self.phase != locked:   # the first picture, or it was locked or unlocked
            self.phase, self.since, self.full = locked, self.clock, not locked
            self.began = self.level
            if not self.real:              # a small picture in the window does not wait for the flood
                self.since -= 99
            if not locked:
                self.wind = max(self.wind, .45)
        self.clock += passed
        gone = self.clock - self.since
        if self.full:
            part = float(clip((gone - 1.9 * len(self.floor[:1])) / SURGE, 0, 1))   # over the floor first
            self.level = max(self.began, DRY + (self.stands - DRY) * (1 - (1 - part) ** 1.7))
        else:
            self.level = DRY + (self.began - DRY) * max(0., 1 - gone / EMPTIES) ** 2
        self.moving = gone < SURGE + 14
        self.wind *= math.exp(-passed / CALMS)
        if self.wind < .02 and not self.moving:
            self.wind = 0.
        self.flow += passed * float(step(0, .25, self.wind))
        self.behind = min(self.behind + passed, .25)
        while self.behind >= STEP:
            self.behind -= STEP
            if self.drops or np.abs(self.high).max() > 2e-3 or np.abs(self.fast).max() > 2e-2 or self.glow.any():
                self._step()
            else:
                for field in (self.high, self.fast, self.slow, self.soft):
                    field[:] = 0

    def _tank(self, field, at):
        """What a field of the tank is at these lights."""
        if not field.any():
            return np.zeros(len(at))
        return (field.ravel()[self.cell[:, at]] * self.share[:, at]).sum(axis=0)

    # The light

    def _sky(self, height, x):
        """The light of the sky at `height` mm above the horizon."""
        (low, middle, top, sun, _), way = self.sky
        up = clip(height / max(self.top - self.stands, 60.), 0, 1.6)
        paints = np.array((low, middle, top, sun))
        paints[:3] = paints[:3] * .8 * (1 - self.storm) + np.outer(paints[:3] @ (.3, .6, .1), (.275, .462, .682)) * self.storm   # a storm is slate gray
        return np.stack((np.exp(-(up / .30) ** 2), np.exp(-((up - .5) / .36) ** 2), step(.3, 1., up), self._sun(height, x) * (1 - self.storm)), axis=1) @ paints

    def _sun(self, height, x):
        """It goes around the monitor: up on the left side, over the top, down on the right side into the water."""
        wide, tall = self.right - self.left, self.top - self.stands
        at = self.sky[1] * (2 * tall + wide) - 12
        sx, sz = (self.left, at) if at < tall else (self.left + at - tall, tall) if at < tall + wide else (self.right, 2 * tall + wide - at)
        self.under = sx
        return 1.5 * np.exp(-((x - sx) ** 2 + (height - sz) ** 2) / 34 ** 2) * (sz > -40)

    def colors(self, now, locked):
        if self.turns is None:   # another sea each time, and the same one for the same moment
            self.turns = np.random.default_rng(int(abs(now) * 1000)).uniform(0, 2 * math.pi, 16)
        passed = min(max(now - self.last, 0.), .5) * self.tempo if self.last is not None else 0.
        self.last = now
        self._move(passed, bool(locked))
        clock = time.localtime()
        self.sky = sky(int(self.values["sky"]), clock.tm_hour + clock.tm_min / 60)
        self.storm = float(step(*STORM, self.wind))
        self.night = 1 - min(1., float(self.sky[0][0].max()) * 2.2)
        self._sun(np.zeros(1), np.zeros(1))
        light, t = np.zeros((len(self.x), 3)), self.flow
        size = self.values["swell"] * float(step(0, .55, self.wind)) * (1 + 1.1 * self.storm)
        if len(self.ring):
            self._on_ring(light, self.ring, t, size)
        if len(self.wall):
            self._on_wall(light, self.wall, t, size)
        if len(self.floor):
            self._on_floor(light, self.floor, t)
        if len(self.desk):
            self._on_desk(light, self.desk, t, size)
        return self.sent(clip(light, 0, 1))

    def _surface(self, at, t, size):
        """(mm above the desk's top, how steep, how the light is gathered) of the water at the wall, as it will be when these lights show it."""
        early = self.stage.early[at]
        swell, slope = self._swell(self.x[at], 0., t + early)
        waves = self._tank(self.soft, at)
        return self.level + 21 * size * swell + 38 * np.tanh(waves / .35), slope * size + 2 * waves, waves

    def _sunk(self, deep, bright):
        """Water `deep` mm under the surface."""
        far, near, _, _ = self.paints
        through = np.exp(-np.maximum(deep, 0) / 85)[:, None]
        return (far * (1 - through) * .8 + near * through) * bright[:, None]

    def _on_ring(self, light, at, t, size):
        surface, slope, waves = self._surface(at, t, size)
        x, z = self.x[at], self.z[at]
        deep, rough = surface - z, min(1., size)
        _, _, foam, plankton = self.paints
        day = 1 - .82 * self.night
        water = self._sunk(deep, day * (.55 + .45 * clip(slope * .5 + .5, 0, 1.4)) * (1 - .4 * self.storm))
        mirror = self._sky(np.maximum(deep, 0), x) * (.7 * (1 - 1.6 * rough) * np.exp(-np.maximum(deep, 0) / 260))[:, None] if rough < .625 else 0.
        line = np.exp(-(deep / 11) ** 2) * (.10 + .9 * clip(.5 * rough + .55 * np.abs(slope) * rough, 0, 1))
        wet = step(-8, 8, deep)[:, None]
        shown = float(step(DRY + 40, self.stands, self.level)) if self.full else float(step(1, .2, (self.clock - self.since - 4) / 6))  # the sky goes out after the water
        light[at] = self._sky(z - self.level, x) * (1 - wet) * shown + (water + mirror) * wet
        light[at] += line[:, None] * (foam * day * (.35 + .65 * step(DRY, self.stands * .6, self.level)) + plankton * self.night * 1.1 * min(1., .2 + rough))
        light[at] += plankton * (self._tank(self.glow, at) * self.night * np.exp(-np.maximum(deep, 0) / 70))[:, None] * wet

    def _on_wall(self, light, at, t, size):
        surface, slope, waves = self._surface(at, t, size)
        deep = surface - self.z[at]
        _, near, foam, plankton = self.paints
        far = self.paints[0]
        day = 1 - .92 * self.night
        crest = clip((surface - self.level) / 62 + .2, 0, 1.3) ** 1.4
        filling = np.exp(-((self.level - 45) / 75) ** 2)                      # the front of the water, while it passes here
        body = far * (.30 + .5 * crest)[:, None] + near * (.03 + .8 * crest ** 1.5 + .75 * filling)[:, None] + foam * (.55 * clip(crest - .75, 0, 1) * (1 + self.storm) + .35 * filling)[:, None]
        glade = np.exp(-((self.x[at] - self.under) / (48 + 40 * min(1, size))) ** 2) * self.sky[0][4] * (1 - self.storm) * (.55 + .45 * clip(slope, -1, 1))
        mirror = self._sky(np.maximum(deep, 0), self.x[at]) * (.6 * (1 - 1.6 * size)) if size < .625 else 0.
        there = step(0, 45, deep)[:, None] * step(DRY + 40, 40, self.level)
        body = body * (1 - .85 * clip(glade, 0, 1) * step(120, 230, self.level))[:, None]
        light[at] = (body * day * (1 - .7 * max(0., 1 - 1.6 * size) * step(120, 220, self.level)) + mirror * step(120, 220, self.level) + self.sky[0][3] * (.75 * glade * step(120, 230, self.level))[:, None]) * there
        light[at] += plankton * (1.5 * self._tank(self.glow, at) * self.night)[:, None] * there

    def _on_floor(self, light, at, t):
        far, near, foam, _ = self.paints
        way, gone = self.way[at], self.clock - self.since
        side = np.sign(self.x[at]) * (np.abs(self.x[at]) > self.stage.width / 2 - 60)
        if self.full:
            front = (gone - .2) * RUNS * 1.4 - (self.way[at].max() - way)
        else:
            front = (gone - .5) * RUNS - way
        run = np.where(front > 0, np.exp(-np.maximum(front, 0) / (620 if self.full else 1500)), np.exp(-(front / 60) ** 2) * 1.)
        run = run * (1. if self.full else float(clip(1.25 - gone / (EMPTIES + 2.2), 0, 1)))
        deep = .10 + .05 * np.sin(.23 * t + 2.1 * side) + .04 * np.sin(.37 * t + 1.3 * side)
        still = float(step(60, self.stands, self.level)) * deep * (1 - .6 * self.night)
        light[at] = far * (still + .5 * run)[:, None] + near * (run * .75)[:, None] + foam * (np.exp(-(front / 120) ** 2) * .5 * (run > .01))[:, None]

    def _on_desk(self, light, at, t, size):
        x, y = self.x[at], self.y[at]
        low, high = self.back[at], self.front[at]
        far, near, foam, plankton = self.paints
        day, full = 1 - .97 * self.night, float(step(.45, 1., (self.level - DRY) / (self.stands - DRY)))
        waves = self._tank(self.high, at)
        # The edge of the water: long swell comes up the beach fast and goes back slowly
        turn = .95 * t + .004 * x + .6 * np.sin(.0061 * x + .21 * t)
        wash = np.sin(turn + .45 * np.sin(turn))
        reach = low - 45 + full * ((high - low) * .62 + 45) + full * min(1.3, size) * 30 * wash + 26 * np.tanh(waves / .5) + full * 34 * self.storm
        deep = reach - y
        long, angle, speed = NET.T
        net = np.sin(np.outer(6.283 / long * np.cos(angle), x) + np.outer(6.283 / long * np.sin(angle), y) + (1.1 * t * speed + self.turns[6:11])[:, None] + .9 * waves).sum(axis=0)
        net = clip(1 - np.abs(net) / 1.7, 0, 1) ** 3 * min(1., .25 + size)
        wet = step(-6, 10, deep)
        shoal = np.exp(-np.maximum(deep, 0) / 55)
        body = far * (.34 * (1 - shoal))[:, None] + near * (.05 + .22 * shoal + .6 * net + .5 * clip(waves, 0, 1))[:, None] + foam * (.25 * net ** 2 + .5 * clip(waves - .5, 0, 1))[:, None]
        glade = np.exp(-((x - self.under * .8) / 45) ** 2) * self.sky[0][4] * (1 - self.storm) * clip(.35 + net + waves, 0, 1)
        lace = np.exp(-((deep - 6) / 13) ** 2) * (.45 + .55 * clip(np.cos(turn), 0, 1)) + .5 * self.storm * np.exp(-((deep - 45) / 16) ** 2)
        sand = np.array((.030, .017, .007)) * day * (1 + 2 * np.exp(np.minimum(deep, 0) / 25))[:, None]
        light[at] = (body * day + self.sky[0][3] * (.7 * glade)[:, None]) * wet[:, None] + sand * (1 - wet)[:, None] * full
        light[at] += foam * (lace * day * full * .9)[:, None] + plankton * ((lace * full * .10 + self._tank(self.glow, at) ** 1.7 * 1.3) * self.night)[:, None]
