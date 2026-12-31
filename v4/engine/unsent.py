"""A piece of one minute whose main color no lamp sends: the eye makes it. The page of the effect begins it, see window/qml/Minute.qml.

    eclipse   all goes dark and a violet ring closes round the monitor
    chase     a gap runs round in the ring. It is gray, as bright as the violet. The eye is tired of violet there, so the gap looks green: the after-image of
              Hering's opponent colors, and running round as in Hinton's "lilac chaser"
    bloom     the ring opens over the whole place: the left half violet, the right half gray and as bright, with the border behind the middle of the monitor
    green     both halves go over to one and the same green. The left half of the eye has nothing left for red and blue, so there the green is purer than the lamp's own.
              The right half shows the lamp's own beside it, and while one looks the two grow alike

All that works only if the gray is as bright as the violet, which depends on the kind of the LED: "Brightness of the gray" sets it.
Safe for eyes: a place changes and changes back at most once a second, and none of them changes how bright it is until the green comes.
"""
import math

import numpy as np

from ..core import pictures
from . import made

VIOLET, GREEN = np.array((.64, .013, 1.)), np.array((0., 1., 0.))  # light, not what is sent
BRIGHT = np.array((.30, .55, .15))   # how much of the brightness of white each part of a strip gives, see made.AS_SEEN
WHITE = np.array((1., 1., .55))      # the gray of a strip. It is a trace redder than white, see gray()
KEYS = np.array((.2126, .7152, .0722))   # the same of keys, as a screen has them
PLACES = 8                           # where the gap stops on its way round
CLOSES, CHASE, BLOOM, TURN, FADE, END = 1., 5., 27., 47., 57., 60.   # the seconds at which each part begins
WAITS = .05                          # light of the ring while nobody has begun it
LEFT = .72                           # light of the large halves against the ring, as they are looked at for long


def ease(low, high, t):
    v = np.clip((t - low) / (high - low), 0, 1)
    return v * v * (3 - 2 * v)


class Show(made.Base):
    def __init__(self, stage):
        self.began, self.wanted = None, None
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        x, y, z = stage.spots.T
        strip = stage.on(made.RING)
        rings = [strip] if len(strip) else stage.boards() or [np.arange(len(x))]   # without a strip behind the monitor each keyboard is a ring
        middle, self.along = np.full(len(x), (x[strip].min() + x[strip].max()) / 2 if len(strip) else 0.), np.zeros(len(x))
        for ring in rings:
            middle[ring] = middle[strip[0]] if len(strip) else (x[ring].min() + x[ring].max()) / 2
            up = z[ring] if len(strip) else -y[ring]
            across, high = x[ring] - middle[ring], up - (up.min() + up.max()) / 2
            along = np.arctan2(across, high) / (2 * math.pi) % 1   # 0 above the middle, then clockwise
            if len(strip):                                        # by the way along the strip, so that the gap is everywhere as long
                order = along.argsort()
                way = np.r_[0, np.cumsum(np.hypot(np.diff(across[order]), np.diff(high[order])))]
                along[order] = way / (way[-1] + way[-1] / max(1, len(way) - 1))
            self.along[ring] = along
        self.ring = np.unique(np.concatenate(rings))
        self.along, self.side = self.along[self.ring], 1 - ease(-60, 60, x - middle)   # side: 1 on the left, 0 on the right

    def ask(self, message):
        self.wanted = bool(message.get("begin"))

    def gray(self):
        """As bright as the violet, for each light. Never more green than red, or a lamp would send what the eye should make."""
        strip, key = (white * (VIOLET @ bright) / (white @ bright) * self.values["balance"] for bright, white in ((BRIGHT, WHITE), (KEYS, np.ones(3))))
        return np.where((self.stage.shines == made.DESK)[:, None], key, strip)

    def gap(self, t):
        """How much of each place of the ring is gap."""
        stop = self.values["seconds"] / PLACES
        away = np.abs((self.along - math.floor(t / stop) / PLACES + .5) % 1 - .5) * PLACES
        return 1 - ease(.42, .72, away)

    def colors(self, now, locked):
        if self.wanted is not None:
            self.began, self.wanted = now if self.wanted else None, None
        if not self.real:
            self.began = now - 3 * now % 62      # the small pictures in the window play it by themselves, three times as fast
        t = now - self.began if self.began is not None else math.inf
        if t >= END:
            self.began = None
        count = len(self.stage.spots)
        light, seen = np.zeros((count, 3)), now - (self.began or 0) + self.stage.early[:, None]
        if self.began is None:
            light[self.ring] = VIOLET * WAITS
        else:
            gray = self.gray()
            halves = VIOLET * self.side[:, None] + gray * (1 - self.side[:, None])
            light += LEFT * halves * ease(BLOOM, BLOOM + 3, seen)
            s = seen[self.ring]
            closes = ease(0, .12, (s[:, 0] - CLOSES) / (CHASE - CLOSES - .8) - .88 * np.abs(self.along - .5) * 2)[:, None]   # from below up both sides
            gap = self.gap(t - CHASE + float(self.stage.early[self.ring[0]]))[:, None] * (s >= CHASE) * (1 - ease(BLOOM - 1.5, BLOOM - .5, s))
            ring = (VIOLET * (1 - gap) + gray[self.ring] * gap) * closes
            still = VIOLET * WAITS * (1 - ease(0, .9, s))
            light[self.ring] = (ring + still) * (1 - ease(BLOOM, BLOOM + 3, s)) + light[self.ring]
            turn = ease(TURN, TURN + 1.6, seen)
            light = (light * (1 - turn) + GREEN * LEFT * turn) * (1 - ease(FADE, END - .6, seen))
            light[self.ring] += VIOLET * WAITS * ease(END - .6, END, s)
        out = np.ones((count, 4))
        out[:, :3] = pictures.encoded(np.clip(light, 0, 1))
        return out
