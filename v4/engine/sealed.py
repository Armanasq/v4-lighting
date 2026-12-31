"""The Sealed Letter: a light follows something true, and nobody says what. See made.py and core/keepsakes.py.

A blue light lies on the wall and wanders. It follows one thing that your hands do, drawn by chance and sealed in a letter that the page of this effect opens on a set day. Now and then an
amber light lies down somewhere else: a call. Whoever brings the blue one onto it, by whatever they do, sees the two become white, as blue and amber do. While it stays there the light climbs
around the monitor from below, and when it closes at the top the whole place blooms. People learn to steer a signal like that without being told what it is, as in neurofeedback, but only when
what they do answers at once. So all signals here are of the hands and not of the computer, and the light answers within a third of a second.

Is it skill or luck? For each call there is a second place that is not shown, drawn in the same way. The score is which of the two the light reached first. By luck that is even.
"""
import collections
import math
import os

import numpy as np

from ..core import keepsakes
from . import made
from .silence import smooth

COLUMNS = 11
ANSWER = .16                 # seconds, the time constant of the light: 88 % of the way after a third of a second
NEAR, HOLD = .055, 1.8       # how near, as a share of the wall, and how many seconds, until it counts
CALLING, BLOOM = 60., 5.     # seconds that a call waits, and that the bloom takes
BLUE, AMBER, DARK = (np.array(c) for c in ((.0, .30, 1.), (1., .36, .02), (.004, .003, .012)))
WHITE = np.array((1., .82, .62))
# The same two hues as full as the LEDs of a strip can make them, fuller than a screen can, so less than 0 of its red or blue: .55 in OKLab from each other on the wall, and .35 as on a screen
FULL_BLUE, FULL_AMBER = np.array((-.203, .239, 2.71)), np.array((1.41, .446, -.026))
GOLD, RED, VIOLET = (np.array(c) for c in ((1., .42, .05), (1., .06, .02), (.35, .03, .7)))   # with BLUE above: a morning


class Hands:
    """What the hands do, as each of keepsakes.SIGNALS, 0 to 1. Nothing of it is kept, and which key it was is not even asked."""
    def __init__(self):
        self.presses, self.idle, self.begun, self.last = collections.deque(maxlen=9), 0., None, None
        self.place, self.at, self.way = None, None, None
        self.quick, self.turn, self.paced, self.evenness = 0., 0., 0., .5

    def press(self, now):
        if self.presses and now - self.presses[-1] > 1.5:
            self.presses.clear()                                   # another run of keys
        self.presses.append(now)
        gaps = np.diff(self.presses)
        if len(gaps) >= 2:
            self.paced = math.log2(max(1 / max(gaps[-5:].mean(), 1e-3), .1) / 1.5) / 2              # 1.5 keys a second to 6, as in 72 words a minute
        if len(gaps) >= 3:
            self.evenness = 1 - gaps.std() / max(gaps.mean(), 1e-3) / .7                             # fingers that tap evenly vary by a tenth, people who write by half

    def point(self, place, now):
        if place is None:
            return
        if self.place is not None and now > self.at:
            step, passed = np.subtract(place, self.place), min(now - self.at, .25)
            length = float(np.hypot(*step))
            self.quick += (length / passed / 1.2 - self.quick) * (1 - math.exp(-passed / .25))
            if length > .01:
                if self.way is not None:
                    turned = abs(math.atan2(self.way[0] * step[1] - self.way[1] * step[0], float(self.way @ step)))
                    self.turn += (min(turned / length * .02, 1) - self.turn) * (1 - math.exp(-length / .15))
                self.way = step
                self.place, self.at = place, now
            elif now - self.at > .1:
                self.at = now
            return
        self.place, self.at = place, now

    def rest(self, idle, now):
        if idle > 1 or self.begun is None:
            self.begun = now
        self.idle = idle

    def value(self, name, now):
        found = {"pace": self.paced, "even": self.evenness, "rest": math.log(max(self.idle, .3) / .3) / math.log(30), "steady": (now - (now if self.begun is None else self.begun)) / 20,
                 "quick": self.quick, "turn": self.turn}[name]
        return min(max(found, 0.), 1.)


class Show(made.Base):
    def __init__(self, stage):
        self.hands_, self.p, self.before, self.letter, self.known, self.looked = Hands(), .5, None, None, -1, -math.inf
        self.rng, self.tells = np.random.default_rng(), True         # tells: whether anybody says how long the hands rest
        self.call = self.other = None                              # where the call lies and the other place; None: none
        self.since, self.next, self.held, self.held_other, self.decided, self.bloomed = 0., None, 0., 0., False, -math.inf
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        x, y, z = stage.spots.T
        wall, ring = stage.shines == made.WALL, stage.shines == made.RING
        self.blue, self.amber = (FULL_BLUE, FULL_AMBER) if wall.any() else (BLUE, AMBER)
        wide = max(stage.width, 2 * abs(x[wall]).max(initial=0)) or 1.
        self.column = np.clip((x / wide + .5) * COLUMNS, 0, COLUMNS - 1).astype(int)
        for board in stage.boards() if not wall.any() else ():      # nothing shines at the wall: then it is on the keys
            left, right = x[board].min(), x[board].max()
            self.column[board] = np.clip((x[board] - left) / max(right - left, 1.) * COLUMNS, 0, COLUMNS - 1).astype(int)
            wall[board] = True
        rest = ~wall & ~ring
        self.way = np.zeros(len(x))                                # around the ring from the middle below, 0, to the middle above, 1, in six steps on each side
        if ring.any():
            middle = np.array([(x[ring].min() + x[ring].max()) / 2, (z[ring].min() + z[ring].max()) / 2])
            half, high = x[ring].max() - middle[0], z[ring].max() - middle[1]
            across, up = abs(x[ring] - middle[0]), z[ring] - middle[1]
            around = np.where(up < -high + 15, across, np.where(up > high - 15, 2 * half + 2 * high - across, half + up + high))
            self.way[ring] = np.clip((around / (2 * half + 2 * high) * 6).astype(int), 0, 5) / 5
        self.place = np.where(wall, self.column, np.where(ring, COLUMNS + np.round(self.way * 5).astype(int), COLUMNS + 6))   # what lights of one color share: a column, a step around the ring, or all else
        self.far = np.where(wall, abs((self.column + .5) / COLUMNS - .5) * 2, np.where(ring, .3 + .7 * self.way, np.where(stage.shines == made.DESK, np.hypot(x, y) / 700, 1.)))
        high = np.where(ring, .25 + .75 * np.sin(self.way * math.pi / 2), np.where(wall, .3 * self.far, .1))[:, None]
        self.morning = np.where(high < .3, GOLD + (RED - GOLD) * high / .3, np.where(high < .65, RED + (VIOLET - RED) * (high - .3) / .35, VIOLET + (BLUE * .8 - VIOLET) * (high - .65) / .35))
        self.morning[rest] *= .5

    # what is told

    def touch(self, x, y, z, strength, now):
        self.hands_.press(now)

    def point(self, place, now):
        self.hands_.point(place, now)

    def hands(self, idle, now):
        self.tells = idle is not None
        self.hands_.rest(idle or 0., now)

    # what happens

    def signal(self, now):
        """The name of what it follows, from the letter. One is sealed if there is none."""
        if not self.real:
            return "pace"
        if now - self.looked > 1:
            self.looked, stamp = now, keepsakes.stamp()
            if stamp != self.known or not self.letter:
                self.letter = keepsakes.read()["letter"] or keepsakes.seal(not (os.environ.get("XDG_SESSION_TYPE") == "wayland" or os.environ.get("WAYLAND_DISPLAY")), self.tells)
                self.known = keepsakes.stamp()
        return self.letter["signal"]

    def draw(self):
        """Two places alike, away from where the light is now."""
        while True:
            one, other = self.rng.uniform(.1, .9, 2)
            if min(abs(one - self.p), abs(other - self.p)) > .25 and abs(one - other) > 2.5 * NEAR:
                return one, other

    def step(self, now):
        passed = min(max(now - (self.before if self.before is not None else now), 0.), .25)
        self.before = now
        if not self.real:                                         # a small picture in the window: the hands of nobody
            at = now % 14
            self.p, self.call, self.since = .5 + .36 * math.cos(at / 14 * 2 * math.pi + 2.2) if at < 8 else .72, .72 if at < 9.8 else None, now - at
            self.held, self.bloomed = np.clip(at - 8, 0, HOLD), now - at + 9.8 if at >= 9.8 else -math.inf
            return
        self.p += (.06 + .88 * self.hands_.value(self.signal(now), now) - self.p) * (1 - math.exp(-passed / ANSWER))
        every = self.values["calls"]
        if self.next is None:
            self.next = now + min(every, 20)
        if self.call is None and now > self.next and self.hands_.idle < 2:
            (self.call, self.other), self.since, self.held, self.held_other, self.decided = self.draw(), now, 0., 0., False
        if self.call is not None:
            self.held = self.held + passed if abs(self.p - self.call) < NEAR else max(0., self.held - 2 * passed)
            self.held_other = self.held_other + passed if abs(self.p - self.other) < NEAR else max(0., self.held_other - 2 * passed)
            if not self.decided and max(self.held, self.held_other) >= HOLD:
                self.decided = True
                self.score("won" if self.held >= HOLD else "lost")
            if self.held >= HOLD:
                self.bloomed = now
            if self.held >= HOLD or now - self.since > CALLING:
                self.call, self.next = None, now + every * self.rng.uniform(.6, 1.4)

    def score(self, what):
        if self.real and self.letter and not self.letter["opened"]:
            self.letter = keepsakes.read()["letter"] or self.letter
            self.letter[what] += 1
            keepsakes.mark(**{what: self.letter[what]})
            self.known = keepsakes.stamp()

    def colors(self, now, locked):
        self.step(now)
        middle = (np.arange(COLUMNS) + .5) / COLUMNS
        blue = np.exp(-((middle - self.p) / .085) ** 2)[:, None] * self.blue * .75
        calls = 0. if self.call is None else smooth((now - self.since) / 1.5) * smooth((CALLING - now + self.since) / 3)
        near = 0. if self.call is None else math.exp(-((self.p - self.call) / .16) ** 2) * calls
        areas = DARK + blue
        if calls:
            areas = areas + np.exp(-((middle - self.call) / .06) ** 2)[:, None] * self.amber * .8 * calls
            if self.blue is FULL_BLUE:                             # as full as these are they would be violet together. What both have in common is white, as bright as the two
                both = np.minimum(np.exp(-((middle - self.p) / .085) ** 2), np.exp(-((middle - self.call) / .06) ** 2) * calls)[:, None]
                areas = areas + both * (.77 * WHITE - .75 * self.blue - .8 * self.amber)
        light, steps = np.zeros((COLUMNS + 7, 3)), np.arange(6) / 5
        light[:COLUMNS] = areas
        climbed = min(self.held / HOLD, 1.) if self.call is not None or now - self.bloomed < 1 else 0.                        # the two are together: it climbs around the monitor and closes above
        up = smooth((climbed * 1.25 - steps) / .25)
        light[COLUMNS:-1] = DARK + (.05 * near * (1 - steps) ** 2)[:, None] * self.amber + up[:, None] * WHITE * .6
        light[-1] = DARK * 2 + near * .05 * AMBER + climbed * .12 * WHITE
        after = now - self.bloomed
        if after < BLOOM:                                          # white falls apart into its two colors: a morning, that opens from the middle and sinks back
            front = smooth((after * 1.4 - self.far) / .3) * smooth((BLOOM - after) / 3.2)
            light = light[self.place] * (1 - front[:, None]) + self.morning * front[:, None]
            return self.sent(light)
        return self.sent(light[self.place])
