"""Music as one field of light in the room. A light is only a place in it: how far left or right, and how far along the way from the front of the desk over its top and up the wall.
Nothing here knows where one device ends and the next begins.

    held     what sounds on: voices, chords, bass. Each of the 24 ranges of notes is a soft patch: left or right where it is heard, low notes at the front, high ones up the
             wall. The less the two sides have in common, the wider it is. Its colors turn with the harmony, on the circle of fifths, so that related chords have related colors
    drums    each strike is a front that runs out from the side on which that drum is heard. Those of a steady beat are foreseen, see drummer.py: then the light is
             there with the sound. All others come as soon as they are heard

Held and struck are told apart as D. FitzGerald does ("Harmonic/percussive separation using median filtering", DAFx 2010), by what each range has most of the time. His median looks
as far ahead as back. This only looks back, so a new note takes .18 s to be there, and no drum waits for it.

A stereo mix says left or right and how wide, and no more. Front, back and height are pitch here, not where something was recorded.
"""
import math

import numpy as np

from ..core import pictures
from . import made
from .drummer import DRUMS, HEARD, LIFT, STEPS, Pattern, swells

RANGES = 24                # of native/music.c, 30 Hz to 20 kHz, for each side
KEEPS, EACH = 1 / 3, 1 / 60    # seconds of each range that are looked at, and from one look to the next, whatever the rate of the pictures is
RANK = .25                 # held is what a range had for three quarters of them. The median lets twice as much of the drums through
DEEP = 6.8                 # tens of decibels from 0 to 1 in v4e_music.left and .right
FORGETS = 8.               # seconds in which the loudest of late falls to a third
SHOWN = .3                 # so far under it a range is dark: 20 decibels
CONTRAST = 1.6             # how much darker what is quieter gets
NARROW = .35               # a song that keeps nearer to the middle than this is drawn wider, up to here and no more, or noise would run from side to side
OF = {"kick": slice(0, 7), "snare": slice(7, 17), "hat": slice(17, 24)}      # the ranges in which each drum is looked for
FALL, REACH, POWER = {"kick": .20, "snare": .15, "hat": .09}, {"kick": 520., "snare": 420., "hat": 400.}, {"kick": 1., "snare": .8, "hat": .7}   # seconds; mm; light at most
SPARKS = .15               # of the lights near a hat that spark at once: so few that hats never make a place flash
STRONG, FAINT = .52, .10   # seconds at least from one strong strike to the next, and how strong those between are: they change the light by less than a tenth, which WCAG 2.3.1 does not
                           # count as a flash. So quick drums run on as faint waves, and the flash limiter of the engine has nothing to do
RISE, SECOND = .08, 1.05    # a light that got so much brighter, of all it can give, has flashed once. Where that happened twice within so many seconds the next strike is a faint one
MORE = 4.
AGAIN = .12                # seconds in which the same drum heard and foreseen is one
SURE = .45                 # so much trust in the beat, and drums are foreseen
HELD = 1.2                 # how bright held sounds are, before CEILING
CEILING = .15              # and no light of them gets much brighter than this, so that drums stand out
BRIGHT = np.array((.30, .55, .15))    # of red, green and blue of an LED
IDLE = .05                 # the light that stays when nothing plays


_AT = 30 * (20000 / 30) ** ((np.arange(RANGES) + .5) / RANGES)
LOUDNESS = 10 ** (-4.5 * np.log2(np.maximum(_AT, 200) / 200) / 20)    # takes back that native/music.c makes high notes louder
_TURN = 2 * math.pi * 7 / 12 * np.arange(12)
FIFTHS = np.stack([np.cos(_TURN), np.sin(_TURN)])   # where each note stands on the circle of fifths


def panned(left, right):
    """-1 for left to 1 for right, from two amounts of power."""
    return np.arctan2(np.sqrt(right), np.sqrt(left)) * 4 / math.pi - 1


class Show(made.Base):
    def __init__(self, stage):
        self.pattern, self.fresh, self.last, self.flow, self.idle = Pattern(), None, None, 0., 1.
        self.kept, self.looked = np.zeros((round(KEEPS / EACH), 2 * RANGES)), 0.
        self.level, self.pan, self.peak, self.wide, self.widest, self.key, self.most = np.zeros(RANGES), np.zeros(RANGES), np.zeros(RANGES), 0., 1., np.zeros(2), 0.
        self.side, self.steps = dict.fromkeys(DRUMS, 0.), {d: np.full(STEPS, np.nan) for d in DRUMS}   # where each drum was heard, and on each step of the bar
        self.heard = {d: [] for d in DRUMS}
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        x, y, z = stage.spots.T
        way, mine = stage.depth / 2 - y + np.maximum(z, 0), stage.lights
        self.half, low, high = max(150., float(np.abs(x[mine]).max())), float(way[mine].min()), float(way[mine].max())
        self.x, self.way, self.high = np.clip(x / self.half, -1, 1).astype(np.float32), way.astype(np.float32), high   # half as long numbers take half the time
        self.flat = high - low <= 60   # one straight strip has no front and back
        self.up = (np.full(len(x), .5) if self.flat else np.clip((way - low) / (high - low), 0, 1)).astype(np.float32)
        self.edge = min(max(stage.depth, low), high)   # where the drums start: at the back of the desk, below the monitor
        self.lamps = stage.shines != made.DESK
        self.leads = [(float(lead), np.flatnonzero(stage.early == lead)) for lead in np.unique(stage.early)]
        self.luck = np.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453 % 1     # by place, so that it is the same however the lights are cut into devices
        self.turn, self.rising = np.zeros(len(x)), np.zeros(len(x), bool)   # see _count()
        self.rises = np.full((2, len(x)), -1e9)     # when each got brighter, the last time and the one before
        self.shares, self.full, self.near = {}, set(), None

    def tell(self, values, colors, tempo):
        super().tell(values, colors, tempo)
        light, places = pictures.linear(self.palette), np.arange(96) * len(self.palette) / 96
        a, part = places.astype(int), (places % 1)[:, None]
        self.loop = light[a] * (1 - part) + light[(a + 1) % len(light)] * part     # the colors as a ring of 96
        self.struck = {d: .88 * light[i * len(light) // 3] + .12 for i, d in enumerate(DRUMS)}     # with more white in it all drums look alike
        self.size, self.near = values["scale"] / 100, None

    def music(self, now):
        self.fresh = now

    def _listen(self, now, passed):
        m, calm = self.fresh, self.values["smooth"]
        both = made.clip(np.nan_to_num(np.concatenate([np.frombuffer(m.left), np.frombuffer(m.right)])), 0, 1)
        gone = min(round((now - self.looked) / EACH), len(self.kept))
        if gone > 0:
            self.kept, self.looked = np.roll(self.kept, -gone, axis=0), now
        self.kept[-max(gone, 1):] = both
        before = self.kept[-4]
        rank = int(len(self.kept) * RANK)
        steady = np.partition(self.kept, rank, axis=0)[rank]
        left, right = np.split(10 ** (DEEP * steady) - 1, 2)
        loud, falls = np.log10(left + right + 1) / DEEP, math.exp(-passed / FORGETS)
        self.peak = np.maximum(np.maximum(both[:RANGES], both[RANGES:]), self.peak * falls)   # of all that sounds, or the tail of a drum would count as a quiet note
        self.most = max(float(loud.max()), self.most * falls)
        against = .5 * (self.peak + self.most)      # half against itself, so that a loud bass does not hide all others
        aim = np.where(loud > .05, np.clip(1 - (against - loud) / SHOWN, 0, 1) ** CONTRAST, 0) * (.6 + .4 * min(max(m.energy, 0), 1))
        blend = 1 - np.exp(-passed / np.where(aim > self.level, .01 + .5 * calm ** 2 + self.idle, .20 + 1.2 * calm ** 2))
        self.level += (aim - self.level) * blend
        pan = np.where(left + right > 1, panned(left, right), 0)
        self.widest = max(NARROW, self.widest * falls, float((np.abs(pan) * aim).max()))
        self.pan += (np.clip(pan / self.widest, -1, 1) - self.pan) * (1 - math.exp(-passed / (.04 + .5 * calm)))
        self.wide += (self._width(m, both) - self.wide) * (1 - math.exp(-passed / .4))
        self.key += (FIFTHS @ made.clip(np.nan_to_num(np.frombuffer(m.chroma)), 0, 1) - self.key) * (1 - math.exp(-passed / 1.2))
        self.pattern.hear(now, m)
        for d in self.pattern.hits:
            rise = np.maximum(10 ** (DEEP * both) - 10 ** (DEEP * before), 0)
            a, b = float(rise[:RANGES][OF[d]].sum()), float(rise[RANGES:][OF[d]].sum())
            if a + b > 0:
                at, step = min(max(float(panned(a, b)) / self.widest, -1), 1), round((self.pattern.beats - HEARD * self.pattern.tempo / 60) * STEPS / 4) % STEPS
                self.side[d] += .5 * (at - self.side[d])
                self.steps[d][step] = at
            if all(abs(now - w) >= AGAIN for w in [w for w, *_ in self.heard[d]] + [w for w, _ in self.pattern.sent[d]]):
                self.heard[d].append((now, POWER[d], at if a + b > 0 else self.side[d]))
        self.idle += ((m.level < .01) - self.idle) * (1 - math.exp(-passed / .8))
        self.flow += passed * (.15 + m.energy) * (1 - self.idle)     # it stands still when nothing plays, so that the lights can rest

    def _width(self, m, both):
        """0 to 1: how little the two sides have in common beyond this, that some instruments are left and others right. Two that stand apart are two narrow ones, and m.wide would
        call them one wide sound. ponytail: one number for all ranges; native/music.c would have to compare the sides in each of them for more."""
        left, right = np.split(both, 2)
        a, b = LOUDNESS * 10 ** (DEEP / 2 * left), LOUDNESS * 10 ** (DEEP / 2 * right)
        apart = float(a @ b) / (math.sqrt(float(a @ a) * float(b @ b)) + 1e-12)      # alike as the sides would be if each range had one place
        return math.sqrt(min(max(1 - (1 - min(max(m.wide, 0), 1) ** 2) / max(apart, 1e-3), 0), 1))

    def _strikes(self, d, now, seen):
        """[(when, strength, side)] of a drum, as seen at this moment."""
        if self.pattern.trust > SURE:
            self.pattern.near(d, now, seen)
        found = list(self.heard[d])
        for when, strength in self.pattern.sent[d]:
            if all(abs(when - w) >= AGAIN for w, *_ in self.heard[d]):
                step = round((self.pattern.beats + (when - now) * self.pattern.tempo / 60) * STEPS / 4) % STEPS
                known = self.steps[d][step]
                found.append((when, strength * POWER[d], self.side[d] if math.isnan(known) else known))
        return found

    def _share(self, d, when, seen):
        """How much of its strength a strike has on each light, the same each time it is asked. Kick and snare at the same moment are one."""
        if (d, when) not in self.shares:
            faint = FAINT / max(1., self._gain())
            if d == "hat" or all(abs(when - w) >= STRONG or abs(when - w) < .03 for w in self.full):
                self.full |= {when} if d != "hat" else set()
                self.shares[d, when] = np.where(self.rises[1] > seen - SECOND, faint, 1.)
            else:
                self.shares[d, when] = np.full(len(self.x), faint)
        return self.shares[d, when]

    def _gain(self):
        """How much brighter all of it is: 1 at a brightness of .5, 0 at 0, and MORE at 1. Then most strikes are all that a light can give."""
        bright = self.values["light"]
        return (2 * bright) ** 2 if bright <= .5 else MORE ** (2 * bright - 1)

    def _count(self, light, now):
        """Take in how bright each light is now, to know when it flashed."""
        self.turn = np.where(self.rising, np.maximum(self.turn, light), np.minimum(self.turn, light))   # the brightest since it rose, or the darkest since it fell
        up, down = ~self.rising & (light > self.turn + RISE), self.rising & (light < self.turn - RISE)
        self.rises[1, up], self.rises[0, up] = self.rises[0, up], now
        self.turn, self.rising = np.where(up | down, light, self.turn), self.rising & ~down | up

    def _fronts(self, strikes, seen, at):
        """The light of all these strikes, [(drum, when, strength, side)], on the lights `at`."""
        numbers = [(seen - when, strength * self.values["struck"], self.values["sides"] * side, self.high if d == "hat" else self.edge, FALL[d], REACH[d] * self.size) for d, when, strength, side in strikes]
        after, strength, side, start, fall, reach = np.array(numbers, np.float32).T[:, :, None]
        far = np.hypot((self.x[at] - side) * self.half, self.way[at] - start)
        front = strength * swells(after - far / self.values["speed"], fall) * np.exp(-far / reach)
        for n, (d, when, *_) in enumerate(strikes):
            front[n] *= self._share(d, when, seen)[at]
            if d == "hat":
                front[n] *= (self.luck[at] + math.sin(int(when * 4)) * 43758.5453) % 1 < SPARKS
        return front.T @ np.array([self.struck[d] for d, *_ in strikes], np.float32)

    def colors(self, now, locked):
        passed, self.last = min(max(now - self.last, 0.), .25) if self.last is not None else 0., now
        if self.fresh is not None:
            self._listen(now, passed)
        say, x, up, flow = self.values, self.x, self.up, self.flow
        if self.near is None:
            self.near = np.exp(-((up[:, None] - np.linspace(0, 1, RANGES)) / (.2 * self.size)) ** 2) if not self.flat else np.ones((len(x), RANGES))
            self.near = (self.near / (self.near.sum(axis=1, keepdims=True) + .5)).astype(np.float32)
        turn = math.atan2(self.key[1], self.key[0]) / (2 * math.pi)
        bent = x + .10 * np.sin(3.1 * up + .9 * flow) + .07 * np.sin(5.3 * x - 1.3 * flow + 4 * up)     # the patches sway like something in water
        color = self.loop[((np.arange(RANGES) / RANGES * .3 + turn) * 96).astype(int) % 96]
        sides, width = say["sides"], (.42 + .5 * self.wide) * self.size
        on = np.flatnonzero(self.level > .004)
        light = np.zeros((len(x), 3))
        if len(on) and say["held"] > 0:
            light += (self.near[:, on] * np.exp(-((bent[:, None] - (sides * self.pan[on]).astype(np.float32)) / np.float32(width)) ** 2)) @ (HELD * say["held"] * self.level[on, None] * color[on]).astype(np.float32)
            light /= 1 + (light @ BRIGHT)[:, None] / CEILING
        light += IDLE * self.idle * self.loop[((.5 + .5 * x) * 95).astype(int) % 96]
        for lead, at in self.leads if say["struck"] > 0 else ():
            seen, lasts = now + lead, min(3 * REACH["kick"] * self.size, 2 * self.half + self.high) / say["speed"]
            all_ = [(d, *one) for d in DRUMS for one in self._strikes(d, now, seen) if 0 <= seen - one[0] < 5.6 * FALL[d] + lasts]
            if all_:
                light[at] += self._fronts(all_, seen, at)
        for d in DRUMS:
            self.heard[d] = [one for one in self.heard[d] if one[0] > now - 1.6]
        self.shares, self.full = {key: share for key, share in self.shares.items() if key[1] > now - 2}, {when for when in self.full if when > now - 2}
        light[self.lamps] *= LIFT
        light *= self._gain()
        light /= np.maximum(light.max(axis=1, keepdims=True), 1)
        self._count(light @ BRIGHT, now)
        return self.sent(light)
