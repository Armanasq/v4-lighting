"""A small being of light that lives in the whole place, also where no lamp is.

    being = Being(Ground(lights, kinds, numbers))   lights: [[(x, y, z), ...] of each light], what kind of device each is on, and the number of that device
    being.key(place), being.hand(across, up), being.hear(level), being.see(color, place)       what it notices
    being.step(now)                                 it lives on until now
    being.light(early)                              (lights, 3): the light it gives
    Show                                            it on the user's lights, see made.py

It has one true place in millimetres. A lamp shows as much of it as it is near, so between two lamps nothing shows it and the eye completes the way. What makes one spot of light look alive was
measured with a single moving thing: it changes speed and direction at the same moment (Tremoulet and Feldman 2000), and moves as things in nature do (Schultz and Buelthoff 2013).
What seems to be hidden for a moment is seen as going on without a break (Scherzer and Ekroll 2009). So here nothing goes at an even pace: it goes in
short runs with rests between, looks where it wants to go before it goes, gathers itself before a leap, and its tail comes after.

A leap is a throw: it goes up and falls with one weight, so its time follows from the height. PULL is a third of the Earth's, as for something as light as this.
It wants nothing from anybody. It has no hunger, no score and no message, and alone it is well: it sleeps. Nothing gets worse because somebody was away.

What it lived through is one small file, see core/kept.py, and only if the user chose that. Quiet hours with somebody make it at home, over weeks; a fright takes a little of
that back. Each color it drinks leaves a trace in its own. It has places that it likes, as it was well there. And when it has been at home for long, there is a second one.
"""
import collections
import functools
import math

import numpy as np

from ..core import kept, pictures, scene
from . import made

PULL = 3000.                  # mm/s^2, by the setting Weight up to that of the Earth
WALK, RUN, HURRY = 330., 780., 3200.  # mm/s at ease and in flight, and mm/s^2
NEXT = 3.                     # lights of a strip farther apart than so many times the usual are two ways
BODY = {"keyboard": (21., 13.), "strip": (36., 24.)}  # mm: how wide its body and its head are on keys, and in the light of a strip, which is wide anyway
HAMMER, STEADY = 10., 120.    # presses a second that frighten it if this person seldom types so fast, and seconds of typing after which it lies down so as not to disturb
AWAY, GONE = 45., 600.        # seconds without anybody after which it goes to sleep, and after which it gives no light any more, so that the lights can rest
FEAR, HOME = .5, .66          # above this much fear it hides; above this much trust it is at home
BOLD = .5                     # of its ways over the dark are long leaps
WORN = 150.                   # seconds that it wears a color it drank
HERE = 100                    # mm: places that are nearer to each other are one to it


def _toward(value, aim, passed, slow):
    return aim + (value - aim) * math.exp(-passed / slow)


class Way:
    """A strip as a way that one can walk along: `at(s)` for a distance from its start, `lamps` the numbers of its lights, `along` their distances."""
    def __init__(self, lamps, points):
        gaps = np.linalg.norm(np.diff(points, axis=0), axis=1)
        usual = float(np.median(gaps)) if len(gaps) else 50.
        back = [i for i in range(4, len(points)) if math.dist(points[i], points[0]) < 1.5 * usual]  # it comes round, and what follows lies over its beginning
        self.loop = bool(back)
        count = back[0] if back else len(points)
        self.lamps, self.points = lamps[:count], points[:count]
        self.along = np.concatenate([[0.], np.cumsum(gaps[:count - 1])])
        self.long = float(self.along[-1]) + (math.dist(points[count - 1], points[0]) if back else 0.)
        self.ring = np.vstack([self.points, points[:1]]) if back else self.points
        self.stops = np.append(self.along, self.long) if back else self.along

    def at(self, s):
        s = s % self.long if self.loop else min(max(s, 0.), self.long)
        return np.array([np.interp(s, self.stops, self.ring[:, k]) for k in range(3)])

    def between(self, a, b):
        """The shorter way from a to b, with its sign."""
        d = b - a
        return (d + self.long / 2) % self.long - self.long / 2 if self.loop else d


class Leg:
    """A part of a journey: `at(u)` for u mm of `long`, and for a leap for u seconds."""
    def __init__(self, at, long, region, leap=False, to=None):
        self.at, self.long, self.region, self.leap, self.to = at, max(long, 1e-6), region, leap, to


class Ground:
    """Where it can be: the lights as ways, boards of keys and single spots, and how to come from one to another."""
    def __init__(self, lights, kinds, numbers):
        self.points = np.array([points[0] if len(points) == 1 else np.mean(points, axis=0) for points in lights], float).reshape(-1, 3)
        self.kinds, self.regions = kinds, []  # regions: ("way", Way), ("keys", numbers) or ("spot", numbers)
        for number in dict.fromkeys(number for number in numbers if number >= 0):
            mine = np.flatnonzero(np.asarray(numbers) == number)
            kind = kinds[mine[0]]
            if kind == "strip" and len(mine) > 1:
                gaps = np.linalg.norm(np.diff(self.points[mine], axis=0), axis=1)
                for part in np.split(mine, np.flatnonzero(gaps > NEXT * np.median(gaps) + 20) + 1):
                    if len(part) > 1:
                        self.regions.append(("way", Way(part, self.points[part])))
            else:
                self.regions.append(("keys" if kind in ("keyboard", "keypad") and len(mine) > 8 else "spot", mine))
        self.lamps = [one.lamps if what == "way" else one for what, one in self.regions]
        self.home = {int(lamp): r for r, lamps in enumerate(self.lamps) for lamp in lamps}
        self.live = [r for r, (what, _) in enumerate(self.regions) if what != "spot"] or list(range(len(self.regions)))
        under = [lamp for r in self.live for lamp in self.lamps[r] if self.regions[r][0] == "way" and self.points[lamp][2] < -30]
        ways = [lamp for r in self.live for lamp in self.lamps[r] if self.regions[r][0] == "way"]
        self.under = np.array(under or ways or [lamp for r in self.live for lamp in self.lamps[r]])  # where it can hide
        self.high = np.array([lamp for r in self.live for lamp in self.lamps[r] if self.regions[r][0] == "way" and self.points[lamp][2] > 40] or ways, int)  # behind a monitor
        self.keys = np.array([lamp for r in self.live for lamp in self.lamps[r] if self.regions[r][0] == "keys"], int)

    def like(self, other):
        """Whether it can live there as here: all lights where it can be are the same. A mouse that moves, or a mesh, changes nothing for it."""
        return self.live == other.live and all(np.array_equal(self.lamps[r], other.lamps[r]) and np.array_equal(self.points[self.lamps[r]], other.points[other.lamps[r]]) for r in self.live)

    @functools.cached_property
    def sides(self):
        """{key: the keys left and right of it in its row}, for its eyes."""
        x, y, z = self.points[self.keys].T
        found = []
        for side in (-19.05, 19.05):
            near = (x[None] - x[:, None] - side) ** 2 + (y[None] - y[:, None]) ** 2 + (z[None] - z[:, None]) ** 2
            found.append([int(key) if off < 1 else None for key, off in zip(self.keys[near.argmin(axis=1)], near.min(axis=1))] if len(x) else [])
        return dict(zip(map(int, self.keys), zip(*found)))

    @functools.cached_property
    def narrow(self):
        """Whether each key has none on one side."""
        return np.array([None in self.sides[int(lamp)] for lamp in self.keys], bool)

    def route(self, region, place, lamp, dice, weight):
        """The legs from a place in a region to a lamp. Now and then it is bold, and leaps far where it could have walked."""
        near = .25 if dice.random() < BOLD else 1.2
        goal, legs = self.home[int(lamp)], []
        for step in self._over(region, goal)[1:]:
            here, there = self.points[self.lamps[region]], self.points[self.lamps[step]]
            far = np.linalg.norm(here[:, None] - there[None], axis=2)
            cost = .9 * np.linalg.norm(here - place, axis=1)[:, None] + near * far + .7 * np.linalg.norm(there - self.points[lamp], axis=1)[None]
            i, j = np.unravel_index(np.argmin(cost + dice.uniform(0, 90, cost.shape)), cost.shape)  # never quite the same place twice
            legs += self.walk(region, place, self.lamps[region][i])
            legs.append(self.leap(self.points[self.lamps[region][i]], self.points[self.lamps[step][j]], step, weight))
            region, place = step, self.points[self.lamps[step][j]]
        return legs + self.walk(region, place, lamp)

    def _over(self, a, b):
        """The regions from a to b with the shortest leaps."""
        if not hasattr(self, "gaps"):
            self.gaps = np.array([[np.linalg.norm(self.points[p][:, None] - self.points[q][None], axis=2).min() if len(p) and len(q) else 1e9 for q in self.lamps] for p in self.lamps])
        cost, before, left = {a: 0.}, {}, set(self.live) | {a, b}
        while left:
            now = min(left, key=lambda r: cost.get(r, math.inf))
            left.remove(now)
            if now == b:
                break
            for other in left:
                through = cost.get(now, math.inf) + self.gaps[now][other] ** 1.5
                if through < cost.get(other, math.inf):
                    cost[other], before[other] = through, now
        way = [b]
        while way[-1] != a:
            way.append(before[way[-1]])
        return way[::-1]

    def walk(self, region, place, lamp):
        what, one = self.regions[region]
        to = self.points[lamp]
        if what == "way":
            a = float(one.along[np.argmin(np.linalg.norm(one.points - place, axis=1))])
            d = one.between(a, float(one.along[np.flatnonzero(one.lamps == lamp)[0]]))
            return [Leg(lambda u: one.at(a + math.copysign(u, d)), abs(d), region)] if abs(d) > 1 else []
        far = math.dist(place, to)
        start = np.array(place)
        side = np.array([-(to - start)[1], (to - start)[0], 0.]) * .12  # on the keys it goes in a slight bow
        return [Leg(lambda u: start + (to - start) * u / far + side * math.sin(math.pi * u / far), far, region)] if far > 1 else []

    @staticmethod
    def leap(a, b, region, weight):
        """A throw from a to b that rises 25 mm and a sixth of the way over the higher end."""
        a, b, pull = np.array(a), np.array(b), PULL * weight
        top = max(a[2], b[2]) + 25 + math.dist(a, b) / 6
        up, down = math.sqrt(2 * (top - a[2]) / pull), math.sqrt(2 * (top - b[2]) / pull)
        whole = up + down

        def at(t):
            t = min(max(t, 0.), whole)
            return np.array([*(a[:2] + (b[:2] - a[:2]) * t / whole), top - pull * (t - up) ** 2 / 2])
        return Leg(at, whole, region, True, b)


class Being:
    def __init__(self, ground, seed=1, colors=(0xFFE6B4, 0xFF9628, 0xE6321E), trust=.8, weight=1., size=1.):
        self.ground, self.dice, self.weight, self.size = ground, np.random.default_rng(seed), weight, size
        self.birth = [pictures.linear(np.array([c >> 16 & 255, c >> 8 & 255, c & 255]) / 255) for c in colors]  # head, body, tail
        self.trust, self.fear, self.now = trust, 0., None
        self.presses, self.pointer, self.moved, self.level, self.loud = [], None, -1e9, 0., 0.  # presses: [(when, where)] of the last seconds
        self.closest = 40.                     # mm to a hand below which it gives way
        self.usual = 4.                        # presses a second of this person while writing
        self.lived = self.since = self.typing = 0.  # since: when somebody was here last. typing: seconds of steady work
        self.legs, self.gone, self.speed, self.rest, self.crouch, self.flying = [], 0., 0., 0., 0., 0.
        self.run = self._run()
        self.trail, self.rings = [], []  # trail: [(when, where)] of its last half second. rings: [(when, where, color, strength, mm/s, from mm)]
        self.act, self.until, self.look, self.gaze = "wake", 0., None, np.zeros(3)
        self.glow, self.wide, self.beat, self.breath, self.squash, self.swing = 0., 1., .2, 0., 0., 0.
        self.lids, self.blink = 1., 2.
        self.worn, self.drank, self.thirst, self.wants = None, -1e9, 25., False
        self.other = None                      # the second one, if there is one
        bed = ground.under if len(ground.under) else np.arange(len(ground.points))
        self.lamp = int(bed[self.dice.integers(len(bed))])
        self.region = ground.home.get(self.lamp, 0)
        self.place = ground.points[self.lamp].copy()
        self.calm, self.frights, self.likes = 0., 0, {}  # what stays with it: seconds of quiet company, how often it was frightened, and {(x, y, z) in steps of HERE: seconds that it was well there}

    def settle(self, ground):
        """The same place to live in, with other things around it."""
        ground.sides, self.ground = self.ground.sides, ground
        self.__dict__.pop("sorts", None)

    # What it notices

    def key(self, place):
        self.presses.append((self.now or 0., np.array(place, float)[:3]))
        if self.act in ("sit", "wake", "idle"):
            self.look = self.presses[-1][1]  # it looks at the key
        self.since = self.now or 0.

    def hand(self, across, up):
        """The pointer, 0 to 1 over the screens. None: nobody knows."""
        place = None if across is None or not math.isfinite(across) else (across, up)
        if place and self.pointer and math.dist(place, self.pointer) > .002:
            self.moved = self.since = self.now or 0.
        self.pointer = place

    def hear(self, level):
        """How loud it is, 0 to 1. A bang is much more than what went before."""
        if level - self.loud > .45 and self.loud < .3 and self.now is not None:
            self.startle(.75)
        self.level = level

    def startle(self, much, where=None):
        self.fear = min(1., self.fear + much * (1.25 - .7 * self.trust))
        self.squash = max(self.squash, .8)
        if self.fear > FEAR and self.act not in ("flee", "hide"):
            self.frights += 1
            self.flee()

    # What it does

    def flee(self):
        ground, away = self.ground, self.hands() if self.presses else self.place
        spots = ground.points[ground.under]
        far = np.linalg.norm(spots - self.place, axis=1) - .8 * np.linalg.norm(spots - away, axis=1)
        self.go(ground.under[int(np.argmin(far + self.dice.uniform(0, 120, len(far))))], "flee")
        self.crouch, self.rest = min(self.crouch, .09), 0.

    def go(self, lamp, act):
        self.lamp, self.act = int(lamp), act
        if self.flying and self.legs:  # nobody turns round in the air
            first = self.legs[0]
            self.legs = [first, *self.ground.route(first.region, first.to, lamp, self.dice, self.weight)]
        else:
            self.legs, self.gone, self.speed = self.ground.route(self.region, self.place, lamp, self.dice, self.weight), 0., self.speed if act == "flee" else 0.
            self._ready()
        self.look, self.until = self.ground.points[lamp], self.now + .5  # counts from when it is there
        self.rest = 0. if act == "flee" else float(self.dice.uniform(.18, .4))  # it looks there first

    def _ready(self):
        self.crouch = (.09 if self.act == "flee" else float(self.dice.uniform(.3, .55))) if self.legs and self.legs[0].leap else 0.

    def _run(self):
        """How far it goes in one run. Most are short and some are long, as with animals that stop to look."""
        return float(np.clip(self.dice.lognormal(math.log(190), .6), 50, 800))

    def hands(self):
        """Where somebody types: the middle of the last presses."""
        if not self.presses:
            keys = self.ground.keys
            return self.ground.points[keys].mean(axis=0) if len(keys) else np.zeros(3)
        return np.mean([place for _, place in self.presses[-12:]], axis=0)

    def beside(self):
        """The key beside the hand, as near as it dares: 60 mm from the nearest key that was pressed for one that is at home, 330 for a shy one."""
        ground, keys = self.ground, self.ground.keys
        if not len(keys):
            return int(self.ground.high[len(self.ground.high) // 2]) if len(self.ground.high) else self.lamp
        spots, pressed = self.ground.points[keys], np.array([place for _, place in self.presses[-12:]] or [self.hands()])
        near = np.linalg.norm(spots[:, None] - pressed[None], axis=2).min(axis=1)
        want = 62 + 270 * (1 - min(1., self.trust / .9)) + (70 if self.other and self.other.act in ("sit", "come") and self.other.size > self.size else 0)
        want = min(want, .9 * near[~ground.narrow].max()) if not ground.narrow.all() else want  # no farther than the keyboard goes
        self.closest = .75 * want
        rows = np.abs(spots[:, 1] - np.median(spots[:, 1])) / 60
        return int(keys[int(np.argmin(np.abs(near - want) + 100 * (near < self.closest) + 90 * ground.narrow + 14 * rows + self.dice.uniform(0, 30, len(keys)) + .06 * np.linalg.norm(spots - self.place, axis=1)))])

    def decide(self):
        """What next. Called when it is where it wanted to be and has been there long enough."""
        now, dice, ground = self.now, self.dice, self.ground
        alone, rate = now - self.since, self.rate()
        busy = rate > .7
        if self.act == "flee":
            self.act, self.until = "hide", now + float(dice.uniform(1.2, 2.5)) * (1.6 - self.trust)
        elif self.act == "hide" and self.fear < .3:
            corner = ground.points[ground.under]  # to the end of its cover, from where it can see
            seen = ground.points[ground.high] if len(ground.high) else np.zeros((1, 3))
            near = np.linalg.norm(corner[:, None] - seen[None], axis=2).min(axis=1) + .5 * np.linalg.norm(corner - self.place, axis=1)
            self.go(ground.under[int(np.argmin(near))], "peek")
        elif self.act == "hide":
            self.until = now + .4
        elif self.fear > FEAR:
            self.flee()
        elif alone > AWAY and self.act != "sleep":
            self.act, self.until, self.look = ("sleep", now + 1e9, None) if self.act == "bed" else (self.act, now, None)
            if self.act != "sleep":
                self.go(self.beside() if len(ground.keys) and self.trust > .4 else ground.under[int(dice.integers(len(ground.under)))], "bed")  # where the hands were
        elif self.typing > STEADY and self.act != "doze":
            self.act, self.until = "doze", now + 30
        elif alone < 20 and self.presses and not busy and self.act not in ("sit", "come") or busy and self.trust > HOME and self.act not in ("sit", "come", "doze"):
            self.go(self.beside(), "come")
        elif self.act == "come":
            self.act, self.until, self.look = "sit", now + float(dice.uniform(9, 24)) * (.5 + self.trust), self.hands()
        elif now - self.moved < 2.5 and self.pointer and len(ground.high):
            self.go(self.near_pointer(), "follow")
        elif self.thirst < 0 and len(ground.high) and self.act != "drink":
            self.wants, self.thirst, self.until = True, 1., now + 1.  # it looks at the screen: see() may give it a color
        elif self.other and self.other.act in ("sit", "stroll", "idle", "drink") and dice.random() < .45:
            near = np.linalg.norm(ground.points - self.other.place, axis=1)
            lamps = ground.lamps[self.other.region]
            self.go(lamps[int(np.argmin(np.abs(near[lamps] - (60 if ground.kinds[lamps[0]] == "keyboard" else 170))))], "stroll")
        elif self.act == "stroll":
            self.act, self.until, self.look = "idle", now + float(dice.lognormal(.3, .7)), None
        else:
            liked = max(self.likes, key=lambda place: self.likes[place] * dice.random(), default=None)
            places = [*ground.high[dice.integers(0, len(ground.high), 3)], *ground.under[dice.integers(0, len(ground.under), 1)]] if len(ground.high) else ground.under
            if liked and dice.random() < .5 * self.trust:  # to one of the places it likes
                lamps = np.concatenate([ground.lamps[r] for r in ground.live])
                places = [lamps[int(np.argmin(np.linalg.norm(ground.points[lamps] - np.multiply(liked, HERE), axis=1)))]]
            self.go(places[int(dice.integers(len(places)))], "stroll")

    def near_pointer(self):
        high = self.ground.points[self.ground.high]
        (left, _, low), (right, _, top) = high.min(axis=0), high.max(axis=0)
        x, z = left + (right - left) * self.pointer[0], top - (top - low) * self.pointer[1]
        return int(self.ground.high[int(np.argmin((high[:, 0] - x) ** 2 + (high[:, 2] - z) ** 2))])

    def see(self, color, place):
        """A strong color on the screen near this place, or None if there is none worth it. It goes there and drinks."""
        self.wants = False
        if color is None or not len(self.ground.high):
            self.thirst = 40.
            return
        high = self.ground.points[self.ground.high]
        self.go(self.ground.high[int(np.argmin(np.linalg.norm(high - np.asarray(place), axis=1)))], "sip")
        self.cup = np.asarray(color, float)

    def rate(self):
        """Presses a second over the last two seconds."""
        return self._pressed(2.)

    def _pressed(self, seconds):
        return sum(self.now - at < seconds for at, _ in self.presses) / seconds

    # Living on

    def step(self, now):
        if self.now is None:
            self.now, self.since, self.presses = now, now, [(now, place) for _, place in self.presses]  # what was pressed just before it came
            self.until = now + 1.
        passed, self.now = min(max(now - self.now, 0.), .25), now
        self.lived += passed
        self.presses = [one for one in self.presses[-24:] if now - one[0] < 25]
        rate = self.rate()
        self.typing = min(self.typing + passed, 1e4) if rate > .7 else _toward(self.typing, 0., passed, 6.)
        self.usual += (rate - self.usual) * min(passed / 90, 1) * (rate > .7)
        if self._pressed(1.5) > max(HAMMER, 1.8 * self.usual) + 5 * max(0., self.trust - .5) and self.act not in ("flee", "hide"):
            self.startle(1.)
        self.fear = _toward(self.fear, 0., passed, 3.5 + 9 * (1 - self.trust))
        self.loud = _toward(self.loud, self.level, passed, 1.5)
        self.thirst -= passed
        if self.act in ("sleep", "bed", "doze") and now - self.since < .5 and (self.act != "doze" or rate < .7):
            self.act, self.until, self.look, self.squash = "wake", now + 1.2, self.hands(), .5
        if self.act in ("sit", "doze") and self.presses and not self.legs and len(self.ground.keys):  # it keeps its distance to the hands
            if min(math.dist(self.place, place) for _, place in self.presses[-12:]) < self.closest:
                self.go(self.beside(), "come")
        self._move(passed)
        if not self.legs and now >= self.until:
            if self.act == "sip":
                self.act, self.until, self.gulps = "drink", now + 2.4, 0
            elif self.act == "drink":
                self.act, self.until, self.thirst = "idle", now + 1.5, float(self.dice.uniform(70, 160))
            elif self.act == "peek":
                self.act, self.until = "idle", now + float(self.dice.uniform(.8, 1.8))
            else:
                self.decide()
        if self.act == "drink" and (gulp := int((2.4 - (self.until - now)) / .6)) > self.gulps - 1 and gulp < 4:
            self.gulps = gulp + 1
            self.rings.append((now, self.place.copy(), self.cup, .55, -300., 170.))
            before = self.worn if self.worn is not None else self.birth[1]
            self.worn, self.drank, self.squash = before + (self.cup - before) * .45, now, max(self.squash, .25)
        self._feel(passed)

    def _move(self, passed):
        before = self.place.copy()
        self.rest = max(0., self.rest - passed)
        while passed > 0 and self.legs and not self.rest:
            leg = self.legs[0]
            if leg.leap:
                if self.crouch > 0:
                    used = min(self.crouch, passed)
                    self.crouch, passed, self.look = self.crouch - used, passed - used, leg.to
                    continue
                self.flying += passed
                self.place, over = leg.at(self.flying), self.flying - leg.long
                if over < 0:
                    break
                passed, self.flying, self.region = over, 0., leg.region
                self.squash = 1.
                self.rings.append((self.now, leg.to.copy(), None, .8 if self.act != "flee" else .35, 520., 0.))
                self.speed = self.speed if self.act == "flee" else 0.
                self.rest = 0. if self.act == "flee" else float(self.dice.uniform(.25, .6))
            else:
                left, hurry = leg.long - self.gone, self.act == "flee"
                most = RUN if hurry else (WALK + 160 * self.beat) * (.75 + .5 * abs(math.sin(2.7 * self.lived) * math.sin(1.7 * self.lived)))
                if self.act == "come" and len(self.legs) == 1:
                    most *= min(1., .35 + left / 260)  # it comes nearer more and more slowly
                last = len(self.legs) == 1 or not hurry
                goal = min(most, math.sqrt(2 * HURRY * max(left if last else 1e3, 0.)) + 12)
                self.speed += min(max(goal - self.speed, -HURRY * passed), HURRY * (1. if hurry else .5) * passed)
                self.gone += self.speed * passed
                self.run -= self.speed * passed
                self.place, passed = leg.at(min(self.gone, leg.long)), 0.
                if self.gone < leg.long:
                    if self.run < 0 and not hurry and left > 60:  # it stops and looks around
                        self.run, self.speed, self.rest = self._run(), 0., float(np.clip(self.dice.lognormal(-1.5, .7), .08, 1.4))
                        self.swing = float(self.dice.choice((-1, 1)))
                    break
            self.legs.pop(0)
            self.gone = 0.
            self._ready()
            if not self.legs:
                self.speed, self.until = 0., self.now + float(self.dice.uniform(.2, .7))
        self.trail.append((self.now, before))
        self.trail = [one for one in self.trail if self.now - one[0] < .6]

    def _feel(self, passed):
        """Its glow, size, breath, eyes and where it looks, each of which follows what it does a little late."""
        act, alone = self.act, self.now - self.since
        asleep = act == "sleep"
        glow = 0. if asleep and alone > GONE else .2 if asleep else .38 if act == "doze" else .3 if act == "hide" else .5 if act == "flee" else .8 if act == "bed" else 1.
        beat = .13 if asleep else .18 if act == "doze" else 1.6 if act in ("hide", "flee") else .24 + .4 * self.fear
        self.glow = _toward(self.glow, glow, passed, 2.5 if act in ("sleep", "bed", "doze") else .35)
        if self.glow < .004 and not glow:
            self.glow = 0.
        self.wide = _toward(self.wide, 1.12 if asleep or act == "doze" else .72 if act in ("hide", "flee") else 1., passed, .4)
        self.beat = _toward(self.beat, beat, passed, .8)
        self.breath = (self.breath + passed * self.beat) % 1.
        self.squash = _toward(self.squash, 0., passed, .16)
        self.swing = _toward(self.swing, 0., passed, .5)
        aim = np.zeros(3) if self.look is None else np.asarray(self.look) - self.place
        if self.swing:
            aim = aim + np.array([self.swing * 300, 0, 0])
        far = np.linalg.norm(aim)
        self.gaze = self.gaze + ((aim / far if far > 1 else aim * 0) - self.gaze) * (1 - math.exp(-passed / .11))
        self.blink -= passed
        if self.blink < 0:
            self.blink = float(np.clip(self.dice.lognormal(1.1, .7), .25, 8))
        shut = asleep or act == "doze" or self.blink < .13 or self.squash > .6
        self.lids = _toward(self.lids, 0. if shut else 1., passed, .03 if self.blink < .13 else .12)
        if self.now - self.drank > WORN * .5 and self.worn is not None:
            self.worn = self.worn + (self.birth[1] - self.worn) * (1 - math.exp(-passed / (WORN * .25)))
            self.worn = None if self.now - self.drank > 2 * WORN else self.worn
        self.rings = [ring for ring in self.rings if self.now - ring[0] < 1.6]
        if act in ("sit", "idle") and self.fear < .1 and alone < 60:
            self.calm += passed
            here = tuple(int(v) for v in np.round(self.place / HERE))
            self.likes[here] = self.likes.get(here, 0.) + passed

    # What the lights show

    def ahead(self, early):
        """Where it will be so many seconds from now, for lights that show it late: on its way, never past the end of it."""
        if not early or not self.legs or self.rest or self.crouch > 0:
            return self.place
        leg = self.legs[0]
        return leg.at(self.flying + early) if leg.leap else leg.at(min(self.gone + self.speed * early, leg.long))

    def behind(self, seconds):
        """Where it was so long ago."""
        return next((place for at, place in self.trail if at >= self.now - seconds), self.place)

    def light(self, early=None):
        """(lights, 3) of linear light. `early`: seconds that each light is late."""
        ground, out = self.ground, np.zeros((len(self.ground.points), 3))
        head, body, tail = self.birth
        if self.worn is not None:
            body = self.worn
            head, tail = .45 * head + .55 * body / max(body.max(), 1e-6), .25 * tail + .5 * body
        breath = .5 - .5 * math.cos(2 * math.pi * self.breath ** .8)  # in faster than out
        bright = self.glow * (.72 + .28 * breath) * (1 + .5 * (self.crouch > 0))
        wide = self.wide * self.size * (1 + .07 * breath) * (1 + .3 * self.squash - .25 * (self.crouch > 0))
        late = np.zeros(len(ground.points)) if early is None else early
        trails = math.exp(-self.flying / .1)  # in the air it leaves nothing behind: what is between the lamps is dark
        for kind, some in self._sorts():
            here = self.ahead(float(late[some[0]]))
            big, small = BODY.get(kind, BODY["strip"])
            spots, on = ground.points[some], ground.regions[self.region][0] == "keys"
            if kind not in BODY:  # one light under or beside it: its glow falls there while it is near
                near = np.linalg.norm(spots - here, axis=1).min()
                out[some] += bright * body * .16 * math.exp(-(near / 260) ** 2)
                continue
            reach = 13. if kind == "keyboard" else 28.
            lean = here + self.gaze * reach * (1 - .6 * (self.act == "sleep"))
            for at, color, share, size in ((here, body, 1., big), (lean, head, .6, small), (self.behind(.10), tail, .30 * trails, .9 * big), (self.behind(.24), tail, .16 * trails, .8 * big)):
                d2 = ((spots - at) ** 2).sum(axis=1)
                out[some] += bright * share * np.exp(-d2 / (2 * (size * wide) ** 2))[:, None] * color
            if kind == "keyboard" and on and not self.flying:
                self._eyes(out, here)
        for at, place, color, much, speed, first in self.rings:
            t = self.now - at
            r = np.linalg.norm(ground.points - place, axis=1)
            thick = np.where(self._board, 13., 40.)
            size = much * self.glow * math.exp(-t / .38) if speed > 0 else much * math.sin(math.pi * min(1., t * -speed / first))
            out += (size * np.exp(-((r - max(first + speed * t, 0.)) / thick) ** 2))[:, None] * (body if color is None else color) * (r < 460)[:, None]
        return out

    def _eyes(self, out, here):
        """Two keys with one between them are its eyes. They look where it looks. Where a row has no such keys it shows none."""
        ground = self.ground
        for key in ground.sides[int(ground.keys[np.linalg.norm(ground.points[ground.keys] - (here + self.gaze * 9), axis=1).argmin()])]:
            if key is not None:
                eye = self._board & (np.linalg.norm(ground.points - ground.points[key], axis=1) < 1)  # all that lie there
                out[eye] = out[eye] * (1 - self.lids) * .5 + self.lids * self.glow * np.array([1., .95, .8])

    def _sorts(self):
        if not hasattr(self, "sorts"):
            kinds = np.asarray(self.ground.kinds)
            self.sorts = [(kind, np.flatnonzero(kinds == kind)) for kind in dict.fromkeys(self.ground.kinds)]
            self._board = np.isin(kinds, ("keyboard", "keypad"))
        return self.sorts


def cover(light, strips=False):
    """(lights, 4) for v4e_picture() that adds this light, as it is to be sent, to what is below, as far as a layer that covers can do that. strips: which of them are of a strip. The engine
    mixes with 2.2 for the curve of a color, so a faint one is a bit off. There that is made up for: a wall would show it, as red, green and blue of a white one are not alike."""
    most = light.max(axis=1, keepdims=True)
    share = np.clip(3 * most, 0, 1)
    share[most < .003] = 0
    part = np.maximum(share, 1e-6)
    color = np.where(np.reshape(strips, (-1, 1)), pictures.encoded(light) / part ** (1 / 2.2), pictures.encoded(light / part))
    return np.concatenate([np.clip(color, 0, 1), share], axis=1).astype(np.float32)


# What stays with it

NATURE = None, .12, .5, .92   # its trust, for the setting: as it grows, shy, curious, at home
START = .5                    # its trust where nothing is remembered: then it is curious each time
GROWS = 8 * 3600.             # seconds of quiet company after which it has 63 % of all the trust it can have. A fright costs FRIGHT of them
FRIGHT = 240.
SECOND = 21, .85              # days and trust after which there is a second one
SAVED = 600.                  # seconds between two times that it is written down
LEAVES = .012                 # of a color that it drinks stays with it


def trust(calm, frights):
    return .1 + .87 * (1 - math.exp(-max(calm - FRIGHT * frights, 0.) / GROWS))


class Show(made.Base):
    def __init__(self, stage):
        self.being = self.second = self.said = None
        super().__init__(stage)

    def arrange(self, stage):
        before = getattr(self, "ground", None)
        super().arrange(stage)
        # what is no light of its own is no place to be, and the one color of a strip is none either. All of them show it when it is near, a node on the desk as a key there would
        numbers = {id: n for n, id in enumerate(dict.fromkeys(stage.ids))}
        single = all(id.endswith(scene.ONE) for id, light in zip(stage.ids, stage.lights) if light)
        numbers = [numbers[id] if light and (single or not id.endswith(scene.ONE)) else -1 for id, light in zip(stage.ids, stage.lights)]
        many = collections.Counter(stage.ids)  # a strip of one color glows as a lamp does. ponytail: it is where its middle is, for a long one its nearest point would be better
        kinds = [("strip" if abs(z) > 30 else "keyboard") if id == scene.NET else "lamp" if kind == "strip" and many[id] == 1 else kind for id, kind, (_, _, z) in zip(stage.ids, stage.kinds, stage.spots)]
        self.ground = Ground([[tuple(spot)] for spot in stage.spots], kinds, numbers)
        if self.being and before.like(self.ground):
            for one in self._all():
                one.settle(self.ground)
        elif self.being:  # another place to live in: it begins somewhere there, with all that stays with it
            self._sum()
            self._begin()

    def tell(self, values, colors, tempo):
        super().tell(values, colors, tempo)
        said = values["nature"], values["company"], tuple(map(tuple, self.palette)), self.real and kept.on
        if said != self.said:
            self.said = said
            self._born()
        for one in filter(None, (self.being, self.second)):
            one.weight = values["weight"]

    def _born(self):
        """It comes, with what it has lived through if that may be remembered."""
        self.remembers = self.real and kept.on
        self.life = kept.being() if self.remembers else {"born": kept.today(), "calm": 0., "frights": 0, "color": None, "likes": {}, "second": 0}
        self.stamp, self.saved = kept.stamp(kept.BEING), None
        self._begin()

    def _begin(self):
        self.being = self._one(self.said[0], 1)
        self.being.likes = dict(self.life["likes"])
        self.second = None
        self._company()

    def _one(self, nature, seed):
        colors = [int.from_bytes(bytes(round(255 * v) for v in color), "big") for color in np.resize(self.palette, (3, 3))]
        natural = trust(self.life["calm"], self.life["frights"]) if self.remembers else START
        one = Being(self.ground, seed * 7919 + kept.today(), colors, NATURE[int(nature)] or natural, self.values["weight"])
        if self.life["color"] is not None:
            one.birth[1] = np.array(self.life["color"])
        return one

    def _company(self):
        """Whether there are two now. The second one is younger: smaller, shyer, and of the color that the first one's leaves out."""
        wanted = int(self.said[1])
        if wanted == 0 and self.remembers and not self.life["second"] and kept.today() - self.life["born"] >= SECOND[0] and self.being.trust > SECOND[1]:
            self.life["second"] = kept.today()
        if (wanted == 2 or wanted == 0 and self.life["second"]) and not self.second:
            self.second = self._one(self.said[0], 2)
            self.second.trust, self.second.size = .7 * self.being.trust, .8
            self.second.birth = [color[[2, 1, 0]] for color in self.being.birth]
            self.being.other, self.second.other = self.second, self.being

    def _all(self):
        return [one for one in (self.being, self.second) if one]

    def touch(self, x, y, z, strength, now):
        for one in self._all():
            keys = self.ground.points[self.ground.keys]
            if len(keys) and np.linalg.norm(keys - (x, y, z), axis=1).min() < 30:
                one.key((x, y, z))
            else:
                one.since = max(one.since, one.now or 0.)  # a click

    def music(self, now):
        for one in self._all():
            one.hear(now.level)

    def point(self, place, now):
        for one in self._all():
            one.hand(*(place or (None, None)))

    def hands(self, idle, now):
        """The keys and the pointer say when somebody came. Where nobody can read the pointer this does."""
        for one in self._all():
            if idle is not None and one.now is not None and one.now - one.since > idle + 1:
                one.since = one.now - idle

    @property
    def wants(self):
        return any(one.wants for one in self._all())

    def see(self, seen, stands):
        """It looks for the strongest color on the screens. Nothing of the picture stays but that one."""
        found, waits = None, self.being.now - self.asked < 4
        if seen is None and waits:  # the first picture takes a moment
            return
        best = .12
        for stand, number in stands(seen.monitors, 0) if seen else ():
            columns, rows = seen.monitors[number].grid
            light = pictures.linear(np.frombuffer(seen.pictures[number], np.uint8).reshape(rows, columns, 4)[..., 2::-1] / 255)
            down, across = min(6, rows), min(10, columns)
            parts = np.array([[part.mean(axis=(0, 1)) for part in np.array_split(row, across, axis=1)] for row in np.array_split(light, down)])
            strong = parts.max(axis=2) - parts.min(axis=2)
            r, c = np.unravel_index(strong.argmax(), strong.shape)
            if strong[r, c] > best:
                left, right, _, top = map(np.array, stand.corners())
                best = strong[r, c]
                found = parts[r, c] / parts[r, c].max(), left + (right - left) * (c + .5) / across + (top - left) * (1 - (r + .5) / down)
        for one in self._all():
            if one.wants:
                one.see(*(found or (None, None)))

    def colors(self, now, locked):
        light = 0.
        wanted = self.wants
        for one in self._all():
            one.pointer = None if locked else one.pointer
            drank = one.drank
            one.step(now)
            if one is self.being and one.drank != drank:  # a trace of it stays
                one.birth[1] = one.birth[1] + (one.cup * one.birth[1].max() - one.birth[1]) * LEAVES
            light = light + one.light(self.stage.early)
        if self.wants and not wanted:
            self.asked = now
        self.saved = now if self.saved is None else self.saved
        if self.remembers and now - self.saved > SAVED:
            self._keep(now)
        return cover(self.given(light), self.stage.shines != made.DESK)

    def _keep(self, now):
        """Write down what stays with it, or begin anew if the user had all of it forgotten."""
        if self.stamp and not kept.stamp(kept.BEING):
            self._born()
            return
        self._sum()
        self.saved = now
        if NATURE[int(self.said[0])] is None:
            self.being.trust = trust(self.life["calm"], self.life["frights"])
        self._company()
        kept.keep_being(self.life)
        self.stamp = kept.stamp(kept.BEING)

    def _sum(self):
        one, life = self.being, self.life
        life.update(calm=life["calm"] + one.calm, frights=life["frights"] + one.frights, likes=dict(one.likes), color=[float(v) for v in one.birth[1]])
        one.calm, one.frights = 0., 0
