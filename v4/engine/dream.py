"""The desk dreams: when the computer rests in the evening, the day that core/kept.py remembers comes back over wall, floor and keys, backward, and ends in tomorrow's dawn.

By day the light of a screen goes from the picture outward. Here it goes back: what the screen showed comes in from the far ends of the room, runs along the wall to the
monitor and is gone in it, minute before minute. That is the whole picture, and all else serves it.

A night's sleep begins shallow, goes deep, and dreams vividly toward the morning, so this has those parts in small, as shares of its length:

    PARTS    falling asleep    the last picture stays, fades and breathes ever more slowly
             deep              two large slow lights, one in the color of today and one of an older day, drift until they meet
             vivid             where they met the pictures open: pieces of today from the evening back to the morning, and between them older hours that looked alike. One melts
                               into the next first where both have the same color. Keys that were typed close as rings into a key; music swells and stops, as sound does backward
             whole             the whole day lies along the wall once, morning on the left, and a look goes over it from the evening to the morning
             dawn              the sky at tomorrow's sunrise, in the order that its colors have, with the sun where it rises at this place and season. The wall is the east

What was gray, as a page of text is, has the color of the daylight at that hour, so that a morning of work looks like a morning.

Everything on a strip is drawn in AREAS that stand still, so each has at most as many colors as a strip whose controller takes thirteen can show.
A key or the mouse wakes it: the light draws back into the key, and what the lights show otherwise comes after it.
"""
import math
import time

import numpy as np

from ..core import kept, pictures, sun
from . import made

PARTS = .1, .24, .38, .13, .15  # of the length: falling asleep, deep, vivid, the whole day, dawn
AREAS = 13
PIECE, OLDER = 24, 12         # minutes of a piece of today, and of one of an older day
MELT = .3                     # of a piece, in which the next one takes over
FLOW, CREST = 420., 760.      # mm/s at which the light runs back to the monitor, and mm between two crests of it, which show that it runs
FAINT = (0, .0035, .03, 9), (0, .0132, .03, 9)  # in a dark bedroom most of a dream is so faint that a strip has no color for it, see made.on_wall(). So its darkest parts are lifted to where it has one
AWAKE = 2.2, .8               # seconds in which it draws back into the key, and in which the rest goes out
DARK_OUT = -4.                # degrees of the sun: below that it is dark outside
AGAIN = 3 * 3600.             # seconds between two dreams
LOOKS, WATCHES, MOVES = 4., 120., .008  # before it begins it looks at the screen for so many seconds: if the picture moves by more than that, somebody watches something, and it waits
REAL = -9., 2.5               # degrees of the sun between which the true dawn is shown, if the user wants it
SHARE = {made.RING: 1., made.WALL: .8, made.FLOOR: .5, made.DESK: .45, made.AWAY: .45}  # how bright each part of the place is


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def daylight(hour):
    """The color of white things at this hour of the clock: gold in the morning and evening, blue-white at noon, lamplight at night."""
    at = [0, 5, 7, 10, 14, 17, 19, 21, 24]
    colors = [(1, .52, .2), (1, .5, .22), (1, .66, .36), (.86, .92, 1), (.8, .9, 1), (1, .8, .52), (1, .5, .2), (1, .46, .16), (1, .52, .2)]
    return np.stack([np.interp(hour, at, [c[k] for c in colors]) for k in range(3)], axis=-1)


def dreamt(rows):
    """(rows, 13, 3) of light from the rows of a day: full colors, no matter how bright the screen was, and gray as the daylight of its hour."""
    light = pictures.linear(rows["colors"] / 255.)
    most = light.max(axis=(1, 2), keepdims=True)
    light = light / np.maximum(most, 1e-4)
    gray = light.min(axis=2, keepdims=True)
    hour = ((rows["minute"] / 60. + kept.BEGINS) % 24)
    colorful = np.clip((light - gray) * 1.25, 0, 1)
    return (colorful + .55 * gray * daylight(hour)[:, None]) * np.where(rows["marks"] & kept.DARK, 0, .35 + .65 * smooth(np.sqrt(most[:, 0, 0]) * 1.6))[:, None, None]


class Film:
    """The vivid part: which minute of which day each moment has. `at(u, late)` gives the colors of the 13 places at a share u of it, for places that are `late` by a share."""
    def __init__(self, days, today, dice, seconds):
        self.light = np.concatenate([dreamt(rows) for rows in days.values()])
        self.typed = np.concatenate([rows["typed"] for rows in days.values()]).astype(float)
        self.music = np.concatenate([rows["marks"] & kept.MUSIC for rows in days.values()]).astype(bool)
        minutes, starts = [rows["minute"].astype(int) for rows in days.values()], np.cumsum([0, *map(len, days.values())])
        strong = (self.light.max(axis=2) - self.light.min(axis=2)).mean(axis=1)
        turns = np.concatenate([[0], np.abs(np.diff(self.light, axis=0)).mean(axis=(1, 2))])
        self.worth = .1 + 2 * strong + 1.5 * turns + self.typed / 400 + .3 * self.music
        many = max(3, round(seconds / 28))  # pieces of today
        pieces, old = [], []
        for day, minute, start in zip(days, minutes, starts):
            spans = {}
            for i, m in enumerate(minute):
                spans.setdefault(m // (PIECE if day == today else OLDER), []).append(start + i)
            (pieces if day == today else old).extend(spans.values())
        best = []
        while pieces and len(best) < many:  # those in which most happened, and that are not like one that is chosen already
            looks = [self.light[some].mean(axis=0) for some in pieces]
            new = [min([.25 + 2 * np.abs(one - self.light[other].mean(axis=0)).mean() for other in best], default=1.) for one in looks]
            best.append(pieces.pop(int(np.argmax([self.worth[some].sum() * n for some, n in zip(pieces, new)]))))
        best.sort(key=lambda some: -some[0])
        self.pieces = []  # (the first number of a row, the last, the share of the time that it gets), backward
        for some in best or old[-many:]:
            self.pieces.append((some[-1], some[0], 1.))
            if old and best and len(best) > 1 and dice.random() < .6:  # an older hour that looks like the end of this one
                far = [np.abs(self.light[one[-1]] - self.light[some[0]]).mean() for one in old]
                alike = old.pop(int(np.argmin(far)))
                self.pieces.append((alike[-1], alike[0], .5))
        shares = np.array([share for *_, share in self.pieces])
        self.edges = np.concatenate([[0], np.cumsum(shares)]) / shares.sum()

    def row(self, piece, share):
        first, last, _ = self.pieces[piece]
        return np.clip(first + (last - first) * share, min(first, last), max(first, last))

    def mix(self, row, weights):
        """(places, 3): what each place shows of its own row."""
        low = np.floor(row).astype(int)
        high, part = np.minimum(low + 1, len(self.light) - 1), (row - low)[:, None]
        return (weights[:, :, None] * self.light[low]).sum(axis=1) * (1 - part) + (weights[:, :, None] * self.light[high]).sum(axis=1) * part

    def at(self, u, late, weights):
        u = np.clip(u - late, 0, 1 - 1e-9)
        piece = np.clip(np.searchsorted(self.edges, u, side="right") - 1, 0, len(self.pieces) - 1)
        out = np.zeros((len(u), 3))
        for number in np.unique(piece):
            some = np.flatnonzero(piece == number)
            share = (u[some] - self.edges[number]) / (self.edges[number + 1] - self.edges[number])
            here = self.mix(self.row(number, share), weights[some])
            if number + 1 < len(self.pieces):
                going = (share - (1 - MELT)) / MELT
                there = self.mix(np.full(len(some), float(self.pieces[number + 1][0])), weights[some])
                apart = np.abs(here - there).mean(axis=1)
                waits = apart / max(apart.max(), 1e-6)  # where both look alike it is the next one first
                over = smooth(going * 2 - waits)[:, None]
                here = here * (1 - over) + there * over
            out[some] = here
        return out

    def now(self, u):
        """The number of the row that the middle of the picture shows."""
        piece = int(np.clip(np.searchsorted(self.edges, u, side="right") - 1, 0, len(self.pieces) - 1))
        return int(self.row(piece, np.clip((u - self.edges[piece]) / (self.edges[piece + 1] - self.edges[piece]), 0, 1)))


class Dream:
    def __init__(self, stage, days, today, seconds, seed, east=90.):
        self.seconds, self.dice = seconds, np.random.default_rng(seed)
        self.film = Film(days, today, self.dice, seconds * PARTS[2])
        starts = np.cumsum([0, *map(len, days.values())])
        number = list(days).index(today)
        self.day, self.east = (starts[number], starts[number + 1] - 1), east  # the first and the last row of today
        whole = np.concatenate([self.film.light[a:b + 1] if a <= b else self.film.light[b:a + 1] for a, b, _ in self.film.pieces]).reshape(-1, 3)
        self.last = self.film.light[self.day[1]]
        strength = (whole.max(axis=1) - whole.min(axis=1)) + .02
        hot = int(np.argmax(strength))
        apart = np.linalg.norm(whole / np.maximum(whole.max(axis=1, keepdims=True), 1e-6) - whole[hot] / max(whole[hot].max(), 1e-6), axis=1) * strength
        self.two = [whole[i] / max(whole[i].max(), 1e-6) for i in (hot, int(np.argmax(apart)))]  # the strongest color, and the strongest that is far from it
        self.sparks, self.then = [], 0.
        self.phase = self.dice.uniform(0, 6.28, 4)
        self.settle(stage)

    def settle(self, stage):
        """Where the lights are. How far the picture reaches is said by the lights at the desk alone: not by a lamp across the room, nor by the nodes of the mesh."""
        self.stage = stage
        self.group, self.spots, self.shines, self.lights = groups(stage)
        self.boards = self.shines == made.DESK
        ring = (self.shines == made.RING) & self.lights
        self.screen = self.spots[ring].mean(axis=0) if ring.any() else np.array([0., -stage.depth / 2, 330.])
        self.weights = self._places()
        self.bright = np.array([SHARE[place] for place in self.shines])
        self.far = np.linalg.norm(self.spots - self.screen, axis=1)
        self.late = np.maximum(self.far[self.lights].max() - self.far, 0) / FLOW / (self.seconds * PARTS[2])  # the far ends show it first: it runs to the monitor
        self.keys = np.flatnonzero(self.boards & self.lights) if (self.boards & self.lights).sum() > 20 else np.zeros(0, int)

    def _span(self, values, some):
        """The least of these values and how far they reach, for the lights of one part of the place."""
        mine = values[some & self.lights] if (some & self.lights).any() else values[some]
        return (mine.min(), np.ptp(mine)) if len(mine) else (0., 0.)

    def _places(self):
        """(groups, 13): how much of each of the 13 colors a place shows, as the picture would lie over that part of the desk."""
        x, y, z = self.spots.T
        across, up = np.zeros(len(x)), np.zeros(len(x))
        for place in dict.fromkeys(self.shines):
            some = self.shines == place
            left, width = self._span(x, some) if place in (made.RING, made.DESK) else (-self.stage.width / 2, self.stage.width)
            across[some] = np.clip((x[some] - left) / width, 0, 1) if width > 1 else .5
            if place == made.RING:
                low, high = self._span(z, some)
                up[some] = smooth((z[some] - low) / max(high, 1.))
            elif place == made.DESK:
                low, high = self._span(y, some)
                up[some] = smooth(1 - (y[some] - low) / high) if high > 60 else 0.
            else:
                up[some] = .2 if place == made.WALL else 0.
        found = np.zeros((len(x), kept.LOWER + kept.UPPER))
        for first, count, much in ((0, kept.LOWER, 1 - up), (kept.LOWER, kept.UPPER, up)):
            at = across * (count - 1)
            low = np.minimum(at.astype(int), count - 2)
            found[np.arange(len(x)), first + low] += much * (1 - (at - low))
            found[np.arange(len(x)), first + low + 1] += much * (at - low)
        return found

    def light(self, t):
        """(groups, 3): the light at t seconds, 1 at the most."""
        share, out = min(max(t / self.seconds, 0.), 1.), np.zeros((len(self.spots), 3))
        a, b, c, e = np.cumsum(PARTS[:4])
        soft = .035
        weight = lambda start, end: float(smooth((share - start + soft) / (2 * soft)) * (1 - smooth((share - end + soft) / (2 * soft))))  # noqa: E731
        sleepy, deep, vivid, whole = weight(-1, a), weight(a, b), weight(b, c), weight(c, e)
        slow = 13. - 6.5 * min(share / a, 1.)  # breaths a minute
        breath = .5 - .5 * math.cos(2 * math.pi * t * slow / 60)
        if sleepy > 0:
            out += sleepy * (1 - .75 * smooth(share / a)) * (.55 + .45 * breath) * np.einsum("gc,cd->gd", self.weights, self.last)
        if deep > 0:
            out += deep * self._deep(t, min(max((share - a) / (b - a), 0.), 1.))
        if vivid > 0:
            u = (share - b + soft) / (c - b + 2 * soft)
            shown = self.film.at(u, self.late, self.weights)
            opens = smooth((u * 9 * 900 - np.linalg.norm(self.spots - self.meet(), axis=1)) / 300 + 1)[:, None]  # from where the two lights met
            crest = .5 - .5 * np.cos(2 * math.pi * (self.far + FLOW * t) / CREST + 1.2 * math.sin(t / 3.1 + self.phase[3]))
            out += vivid * opens * shown * (.42 + .75 * crest ** 2)[:, None] * self._sounds(t, u)
            self._typed(t, u, out, vivid)
        if whole > 0:
            out += whole * self._whole((share - c + soft) / (e - c + 2 * soft))
        out *= self.bright[:, None]
        if share > e - soft:
            out = out * (1 - smooth((share - e + soft) / soft)) + self.dawn(-13 + 14.5 * (share - e + soft) / (1 - e + soft)) * float(1 - smooth((share - .975) / .025))
        self.then = t
        return np.clip(out, 0, 1)

    def meet(self):
        return self.screen + (.18 * self.stage.width * math.sin(self.phase[2]), 0, -150)

    def _deep(self, t, share):
        """Two lights as large as a body, slower than breath, that end up in one place."""
        out, near = np.zeros((len(self.spots), 3)), 1 - smooth(share * 1.15 - .15)
        for number, (color, way) in enumerate(zip(self.two, (-1, 1))):
            at = self.meet() + near * np.array([way * .42 * self.stage.width + 160 * math.sin(t / 7 + self.phase[number]), 0, 130 * math.sin(t / 11 + self.phase[number + 1])])
            d2 = ((self.spots - at) ** 2 * (1, .35, 1)).sum(axis=1)
            out += (.42 * np.exp(-d2 / (2 * (230 + 60 * near) ** 2)) * (.8 + .2 * math.sin(t / 5 + number)))[:, None] * color
        return out

    def _whole(self, share):
        across = np.clip(self.spots[:, 0] / (1.08 * self.stage.width) + .5, 0, 1)
        first, last = self.day
        out = self.film.mix(np.clip(first + across * (last - first), first, last), self.weights)
        look = np.exp(-((across - (1.12 - 1.24 * share)) / .15) ** 2)
        return out * (.07 + .95 * look)[:, None]

    def _sounds(self, t, u):
        if not self.film.music[self.film.now(u)]:
            return 1.
        beat = (t / .95) % 1  # it swells and stops, as a drum does that runs backward
        return .62 + .55 * beat ** 2 * float(smooth((1 - beat) / .12))

    def _typed(self, t, u, out, much):
        """Rings that close into the key that was pressed."""
        if not len(self.keys):
            return
        rate = min(self.film.typed[self.film.now(u)] / 40., 5.)  # a second
        if self.dice.random() < rate * min(max(t - self.then, 0.), .1):
            self.sparks.append((t, self.spots[self.dice.choice(self.keys)]))
        color = out[self.keys].max(axis=0)
        self.sparks = [one for one in self.sparks if 0 <= t - one[0] < 1.1]
        for begun, place in self.sparks:
            q = (t - begun) / .8
            r = np.linalg.norm(self.spots[self.boards] - place, axis=1)
            ring = np.exp(-((r - 130 * max(1 - q, 0.) ** 1.4) / 15) ** 2) * (min(q, 1.) ** 1.5 if q < 1 else max(1 - (q - 1) / .35, 0.))
            out[self.boards] += much * 1.1 * ring[:, None] * (.35 + .65 * color / max(color.max(), 1e-3))

    def dawn(self, over):
        """The eastern sky with the sun so many degrees over the horizon: over the horizon first red and gold and above it blue, as low sun lights the air."""
        x, y, z = self.spots.T
        wall = (self.shines == made.RING) | (self.shines == made.WALL)
        (low_z, high_z), (low_y, high_y) = (self._span(v, np.ones(len(x), bool)) for v in (z, y))
        high = np.where(self.shines == made.RING, .15 + .85 * np.clip((z - low_z) / max(high_z, 1.), 0, 1), np.where(self.shines == made.WALL, .08, 0.))  # 0 at the horizon, 1 high
        side = np.clip((self.east - 90) / 32, -1, 1) * .3 * self.stage.width  # south is right for who looks east
        near = np.exp(-((x - side) / (.42 * self.stage.width)) ** 2)
        table = [-14, -9, -6, -3, -.8, 1.5, 3]
        low = [(.0, .002, .012), (.03, .01, .04), (.22, .03, .035), (.62, .10, .012), (.95, .22, .015), (1, .4, .06), (1, .58, .2)]
        top = [(.0, .001, .008), (.003, .007, .045), (.008, .02, .12), (.025, .04, .19), (.10, .07, .2), (.24, .19, .25), (.36, .36, .4)]
        sky = lambda colors: np.array([np.interp(over, table, [c[k] for c in colors]) for k in range(3)])  # noqa: E731
        light = near[:, None] * (1 - high)[:, None] ** 1.5 * sky(low) + (high[:, None] ** .8 * (.55 + .45 * near[:, None])) * sky(top)
        disc = np.exp(-((x - side) ** 2 + (z - (self.screen[2] - 170 + 40 * over)) ** 2 * wall + (self.boards * 400.) ** 2) / (2 * 95 ** 2)) * float(smooth((over + 1.2) / 1.4))
        light += disc[:, None] * (1, .55, .16)
        return light * np.where(wall, 1., np.where(self.boards, .3 + .3 * smooth(1 - (y - low_y) / max(high_y, 1.)), .35))[:, None]


def groups(stage):
    """(the number of the group of each light, (groups, 3) where they are, where each shines, whether it is a light). Lights of a strip that are one area are a group, any other light is one."""
    group, first = np.zeros(len(stage.ids), int), []
    ids = np.array(stage.ids)
    for id in dict.fromkeys(stage.ids):
        mine = np.flatnonzero(ids == id)
        if stage.kinds[mine[0]] == "strip" and len(mine) > AREAS:
            turns = [0, *(np.flatnonzero(stage.shines[mine][1:] != stage.shines[mine][:-1]) + 1), len(mine)]
            runs = [mine[a:b] for a, b in zip(turns, turns[1:])]
            if len(runs) > AREAS // 2:
                runs = [mine]
            count, seen = [1] * len(runs), [len(run) * (1. if stage.shines[run[0]] == made.FLOOR else 2.3) for run in runs]
            for _ in range(AREAS - len(runs)):  # the wall is looked at, so its areas are smaller
                count[max(range(len(runs)), key=lambda i: seen[i] / count[i] if count[i] < len(runs[i]) else 0.)] += 1
            for part in (part for run, n in zip(runs, count) for part in np.array_split(run, n)):
                group[part] = len(first)
                first.append(part[0])
        else:
            group[mine] = len(first) + np.arange(len(mine))
            first.extend(mine)
    spots = np.stack([np.bincount(group, values) for values in stage.spots.T], axis=1) / np.bincount(group)[:, None]
    return group, spots, stage.shines[first], stage.lights[first]


def invented():
    """A made-up day, for the small pictures in the window and where nothing is remembered: a white morning, a green noon, an afternoon of code, a red film and music in the evening."""
    dice, rows = np.random.default_rng(5), np.zeros(13 * 60, kept.ROW)
    rows["minute"] = 4 * 60 + np.arange(len(rows))
    parts = ((0, 130, (225, 228, 232), (240, 240, 240), 60), (130, 200, (60, 150, 60), (120, 190, 235), 5), (200, 390, (20, 60, 110), (15, 150, 140), 140),
             (390, 470, (235, 120, 20), (250, 190, 60), 10), (470, 620, (150, 20, 20), (30, 30, 90), 0), (620, 780, (160, 30, 190), (20, 90, 230), 4))
    for first, last, low, high, typed in parts:
        n = last - first
        windows = np.repeat(dice.integers(0, 2, (n // 7 + 1, 13)), 7, axis=0)[:n, :, None]  # every seven minutes something else is where
        wander = np.cumsum(dice.normal(0, .06, (n, 13)), axis=0)
        sway = .45 + .3 * np.sin(wander + np.arange(13) * .9) + .25 * dice.random((n // 7 + 1, 13)).repeat(7, axis=0)[:n]
        rows["colors"][first:last] = np.clip(np.where(windows, low, high) * sway[..., None], 0, 255)
        rows["typed"][first:last] = np.clip(dice.normal(typed, typed / 3 + .1, n), 0, 255)
        rows["marks"][first:last] = kept.MUSIC if first == 620 else 0
    return {1: rows}, 1


class Show(made.Base):
    clock = staticmethod(time.time)  # another one for checks

    def __init__(self, stage):
        self.dream, self.begun, self.woke, self.over = None, None, None, False  # over: it has dreamt, and stays dark until somebody comes
        self.idle, self.armed, self.last = 0., True, -math.inf
        self.asks, self.first, self.moved, self.looks_again = None, None, 0., -math.inf
        self.where, self.hand = sun.place(), None
        self.sky, self.told = None, -math.inf
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        if self.dream:  # it goes on in the new place
            self.dream.settle(stage)
        self.group = self.dream.group if self.dream else groups(stage)[0]

    def touch(self, x, y, z, strength, now):
        self.hand = np.array([x, y, z])
        self._wake(now)

    def _wake(self, now):
        if self.real and (self.begun is not None or self.over) and self.woke is None:
            self.woke = now
        self.armed = True

    def hands(self, idle, now):
        idle = idle or 0.  # where nobody says it, nobody is ever away
        if idle < self.idle and idle < 1.5:  # also the mouse, which touches nothing
            self._wake(now)
        self.idle = idle

    @property
    def awake(self):
        return self.begun is not None or self.sky is not None

    @property
    def wants(self):
        return self.asks is not None

    def see(self, seen, stands):
        """Whether the picture moves. All that is kept of it for some seconds is a mean of each part."""
        if seen is None:
            return
        means = [np.frombuffer(one, np.uint8).astype(np.float32).reshape(-1, 4)[:, :3] / 255 for one in seen.pictures]
        if self.first is None or [m.shape for m in means] != [m.shape for m in self.first]:
            self.first = means
        self.moved = max(self.moved, max(float(np.abs(a - b).mean()) for a, b in zip(means, self.first)))

    def _begins(self, now):
        """Whether it may begin: a rest long enough, dark outside, one dream for each time that somebody was here, and nobody who watches a film."""
        if not self.armed or self.idle < self.values["after_rest"] * 60 or now - self.last < AGAIN or now < self.looks_again:
            return False
        if self.values["nights"] < 1 and sun.height(self.clock(), *self.where)[0] > DARK_OUT:
            self.looks_again = now + 30
            return False
        if self.asks is None:
            self.asks, self.first, self.moved = now, None, 0.
        if now - self.asks < LOOKS:
            return False
        self.asks, self.first = None, None
        if self.moved > MOVES:
            self.looks_again = now + WATCHES
            return False
        return True

    def _sleep(self, now):
        found = kept.days() if self.real and kept.on else {}
        today = kept.today(self.clock())
        if self.real and kept.on and sum(map(len, found.values())) < 20:
            found = {}
        if not found:  # nothing is remembered
            found, today = invented()
        elif today not in found:
            today = max(found)
        seconds = self.values["lasts"] * 60 / self.tempo if self.real else 45.
        rises = sun.rises(self.clock(), *self.where)
        self.dream = Dream(self.stage, found, today, seconds, today, sun.height(rises, *self.where)[1] if rises else 90.)

    def colors(self, now, locked):
        out = np.zeros((len(self.stage.ids), 4), np.float32)
        if self.woke is not None and now - self.woke > sum(AWAKE):
            self.begun = self.woke = self.dream = self.sky = None
            self.over = False
        if not self.real and self.begun is None:
            self.begun = now
        if self.begun is None and not self.over and self.woke is None and self._begins(now):
            self.begun, self.armed, self.last = now, False, now
        self._morning(now)
        if self.begun is None and not self.over and self.sky is None:
            return out
        if self.dream is None and (self.begun is not None or self.sky is not None):
            self._sleep(now)
        light = np.zeros((self.group.max() + 1, 3))
        if self.begun is not None and self.dream:
            t = now - self.begun
            if t >= self.dream.seconds:
                self.begun, self.dream = (now if not self.real else None), (self.dream if not self.real else None)
                self.over = self.real
            else:
                light = self.dream.light(t)
        elif self.sky is not None and self.dream:
            light = self.dream.dawn(self.sky)
        cover = np.ones(len(light))
        if self.begun is not None:
            cover *= float(smooth((now - self.begun) / 3)) if self.real else 1.  # what the lights showed before goes slowly
        if self.woke is not None and self.dream:
            light, cover = self._leaves(light, now - self.woke)
        elif self.woke is not None:  # it was dark
            cover *= 1 - float(smooth((now - self.woke) / AWAKE[1]))
        light = np.clip(light * (self.values["light"] if self.real else 1.), 0, 1)  # a small picture in the window is no light in a bedroom
        light *= smooth((light.max(axis=1, keepdims=True) - .0015) / .002)  # fainter than that a light has only one or two steps of each color, and green or blue ones at that
        most = np.maximum((light @ made.AS_SEEN).max(axis=1, keepdims=True), 1e-6)
        out[:, :3] = np.where((self.stage.shines == made.DESK)[:, None], pictures.encoded(light)[self.group], self.sent((light * np.interp(most, *FAINT) / most)[self.group])[:, :3])
        out[:, 3] = cover[self.group]
        return out

    def _leaves(self, light, t):
        """It draws back into the key: far lights first, and at the end the key itself."""
        hand = self.hand if self.hand is not None else np.array([0., 100., 0.])
        far = np.linalg.norm(self.dream.spots - hand, axis=1)
        edge = (far.max() + 200) * (1 - float(smooth(t / AWAKE[0])))
        stays = smooth((edge - far) / 200 + 1)
        color = light.max(axis=0) + .05
        glow = np.exp(-(far / 45) ** 2) * float(smooth(t / 1.) * (1 - smooth((t - AWAKE[0]) / AWAKE[1])))
        return light * stays[:, None] + glow[:, None] * color / color.max(), np.maximum(stays * float(1 - smooth((t - AWAKE[0]) / AWAKE[1])), np.minimum(glow * 3, 1))

    def _morning(self, now):
        """The true dawn at its true time, if the user wants it and nobody is up."""
        if now - self.told < 10 and now >= self.told:
            return
        self.told, self.sky = now, None
        if self.real and self.values["dawn"] >= 1 and self.idle > 60 * self.values["after_rest"] and self.begun is None:
            over, way = sun.height(self.clock(), *self.where)
            if REAL[0] < over < REAL[1] and way < 180:
                self.sky = over
