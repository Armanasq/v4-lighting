"""The music that plays, and nothing else. Whatever moves here was just heard, and what cannot be heard any more is dark.

    the wall        the sound from its lowest note, in the middle below, to its highest, in the middle above, the left side of it on the left. A place is as bright as its notes are loud now
    other strips    how loud it is: light runs out from below the monitor to both ends, as far as each side is loud
    the keyboard    the same sound once more, low notes left and high ones right, as columns that rise and fall

A range of notes has the same color everywhere and always, so that one learns within a minute which light is the bass and which the voice.

It learns the song while it plays:
    its ranges      each is measured against its own loud and quiet moments of the last HEARS seconds. So a soft voice moves the light as much as a drum does, and no range is always on
    its places      ranges in which much happens get much of the wall, and those that are silent none: a piano alone fills the wall as well as a whole band
    its strikes     light may flash three times a second at most, so only what stands out in this song is struck: a drum in a loud song, one key of a piano in a quiet one. All else swells softly
    its pace        a strike is gone within a third of a beat, so that quick music is crisp and slow music flows
    its loudness    a quiet part is dim beside a loud one

Drums of a steady beat are foreseen, see drummer.py: then the light of a strip that is late is there with the sound. Measured on real music, see docs/dev/SPATIAL_MUSIC.md.
"""
import math

import numpy as np

from . import made, score, spatial
from .drummer import LIFT, swells

RANGES, DECIBELS = spatial.RANGES, 10 * spatial.DEEP    # of v4e_music.left and .right, from 0 to 1
HEARS, EACH = 8., .1                # seconds of the song that a range is measured against, and between two looks
LEAST = 12.                         # decibels from dark to bright at least, or noise would look like music
UNDER = 38.                         # so many decibels under the loudest range one is not seen
STRUCK = 11.                        # decibels above its last moments at which a range is as bright as it gets
LATELY = .16                        # seconds of these moments
HOLDS, CONTRAST = .42, 1.6          # how bright a note is that only sounds on, of 1 for one that begins; and how much darker what is quieter gets
LEADS = .8                          # how much of the light of a range belongs to strikes where the drums of a steady beat are
SOFT = .7                           # how bright all that is without a strike
QUIET = .4                          # of its light that the wall keeps while the sound as a whole is at its quietest
SECOND = 1.02                       # and at least so long from one fall of a light to the next but one. The engine counts six turns up or down within a second as too much, see watch() in native/engine.c
LUMINANCE = np.array((.2126, .7152, .0722))
GAP, GROWS = .36, .17               # seconds from one strike to the next at least; and in which all that belongs to it has begun
STANDS, WEAKER, EASES = .10, .5, 4.    # how much must be struck at once; how strong a strike must be beside the last ones; seconds in which that is forgotten
EVEN = .7                           # of the wall is shared out evenly, the rest by where something happens
FALLS = .34, .10, .30               # light falls within so much of a beat, and in so many seconds at least and at most


class Show(score.Show):
    def __init__(self, stage):
        self.song, self.learned = np.zeros((0, RANGES + 1)), 0.
        self.quiet, self.loudest, self.just = np.full(RANGES, 0.), np.full(RANGES, LEAST), None
        self.lit, self.places = np.zeros((2, RANGES)), (np.arange(RANGES) + .5) / RANGES
        self.whole, self.counts, self.kept_light, self.usual = (0., 1.), np.zeros(RANGES), None, 0.
        self.strikes, self.known, self.falls = [], {}, .2     # [when, how strong each range of both sides is struck]; how each drum of this song looks; seconds in which a strike fades
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        self.kept_light, self.fell = None, np.full((2, len(self.far)), -1e9)
        self.half_of, self.along = np.where(stage.spots[:, 0] < 0, 0, 1), np.zeros(len(self.far))
        for half in range(2):       # of the lights of a side, so many are nearer to the monitor: each step of loudness is as many lights
            some = np.flatnonzero(self.strips & (self.half_of == half))
            self.along[some] = (np.argsort(np.argsort(self.far[some], kind="stable"), kind="stable") + .5) / max(len(some), 1)

    def _hear(self, now, passed):
        """How bright each range is on each side, and how far each side reaches."""
        m, calm = self.fresh, self.values["smooth"]
        both = made.clip(np.nan_to_num(np.stack([np.frombuffer(m.left), np.frombuffer(m.right)])), 0, 1) * DECIBELS
        heard = m.level >= .01
        mono = both.max(axis=0)
        weight = 20 * np.log10(spatial.LOUDNESS)
        power = 10 * np.log10((10 ** ((both + weight) / 10)).sum(axis=1))
        if self.just is None:
            self.just = both.copy()
        look = math.floor(now / EACH + 1e-3)         # at the same moments whatever the rate of the pictures is
        if heard and look != self.learned:
            self.learned = look
            full = float((self.lit @ self.counts).max() / max(float(self.counts.sum()), 1e-6))        # how much of all that this song has sounds now
            self.song = np.concatenate([self.song, np.append(mono, full)[None]])[-round(HEARS / EACH):]
            low, high = np.percentile(self.song, (15, 96), axis=0)
            less = np.maximum(LEAST - (high - low)[:-1], 0)
            self.quiet, self.loudest = low[:-1] - .8 * less, high[:-1] + .2 * less       # a note that is held for long stays lit
            self.whole = low[-1], max(high[-1], low[-1] + .15)
            happens = np.clip(1 - ((self.loudest + weight).max() - self.loudest - weight) / UNDER, 0, 1) * (self.loudest > 6)
            share = EVEN / RANGES + (1 - EVEN) * happens / max(happens.sum(), 1e-6)
            ends = np.cumsum(share) / share.sum()
            self.places += ((ends - share / share.sum() / 2) - self.places) * .06      # slowly, or the wall would wander
            self.counts = happens
        beat = 60 / self.pattern.tempo if self.pattern.tempo else .8
        self.falls = min(max(FALLS[0] * beat, FALLS[1]), FALLS[2]) * (.55 + 1.5 * calm)
        level = np.clip((both - self.quiet) / (self.loudest - self.quiet), 0, 1) ** CONTRAST * np.sqrt(self.counts) * heard
        struck = np.clip((both - self.just) / STRUCK, 0, 1) * np.sqrt(level)
        self.lit = np.maximum(HOLDS * level + (1 - HOLDS) * struck, self.lit * math.exp(-passed / self.falls))
        self._strike(now, passed, struck)
        self.just += (both - self.just) * (1 - math.exp(-passed / LATELY))
        # How loud this part is in this song, as score.py has it
        loud = float(power.max())
        if heard:
            self.loud += (loud - self.loud) * (1 - math.exp(-passed / 1.2)) if self.loud > -59 else loud - self.loud
            self.top = max(self.top - .05 * passed, self.loud) if self.top > -29.9 else self.loud
        self.lift += ((min(max(1 - (self.top - self.loud) / 24, 0.), 1.) if heard else 0.) - self.lift) * (1 - math.exp(-passed / .5))

    def _full(self, lit):
        """0 to 1 for each side: how much of all that this song has sounds now, from its emptiest moments to its fullest."""
        return np.clip((lit @ self.counts / max(float(self.counts.sum()), 1e-6) - self.whole[0]) / (self.whole[1] - self.whole[0]), 0, 1)

    def _strike(self, now, passed, struck):
        """Take in how much each range is struck now. Of all that is, only what stands out in this song becomes a strike."""
        strength = float((struck.max(axis=0) * self.counts).sum() / max(self.counts.sum(), 1.))
        self.usual *= math.exp(-passed / EASES)
        last = self.strikes[-1] if self.strikes else None
        if last and now - last[0] < GROWS:
            last[1] = np.maximum(last[1], struck)       # not all of a sound begins at the same moment, and the deep part of a kick is heard last
            self.usual = max(self.usual, strength)
        elif strength > max(STANDS, WEAKER * self.usual) and (not last or now - last[0] >= GAP):
            self.strikes.append(last := [now, struck, set()])
            self.usual = strength if strength > self.usual else .5 * (self.usual + strength)
        if last and now - last[0] < GROWS:
            last[2].update(self.pattern.hits)
        for one in self.strikes:
            if one[2] and now - one[0] >= GROWS:        # now all of it was heard: so this drum looks in this song
                for d in one[2]:
                    self.known[d] = .6 * self.known.get(d, one[1]) + .4 * one[1]
                one[2] = set()
        self.strikes = [one for one in self.strikes if one[0] > now - 1.6]

    def _struck(self, now, lead):
        """((2, ranges), how much of each range is left to them): the strikes as they are seen `lead` seconds from now. For a light that is so late, drums of a steady beat are foreseen, and look as this drum did before."""
        found = []       # (when it will be seen, how strong)
        if lead > 0 and self.pattern.trust > spatial.SURE:
            for d in "kick", "snare":
                found += [(when, self.known[d]) for when, _ in self.pattern.near(d, now, now + lead, ("kick",) if d == "snare" else ()) if d in self.known]
        sent, out = [when for when, _ in found], np.zeros((2, RANGES))
        most = 1 - SOFT
        if self.known and self.pattern.trust > spatial.SURE:        # else a drum is seen once more when its deep part is heard, a tenth of a second later
            drums = np.max([self.known[d] for d in self.known], axis=0)
            most = most + (LEADS - most) * np.minimum(1.5 * drums / max(float(drums.max()), .1), 1)
        for when, one in [(when - lead, one) for when, one in found] + [(when, np.max([one, *(self.known[d] for d in drums if d in self.known)], axis=0)) for when, one, drums in self.strikes if all(abs(when - other) >= GAP / 2 for other in sent)]:
            out = np.maximum(out, one * float(swells(now - when, self.falls)))      # what was foreseen is that much earlier, and there once
        return out * self.values["struck"] / .8, most

    def colors(self, now, locked):
        passed, self.last = min(max(now - self.last, 0.), .25) if self.last is not None else 0., now
        if self.fresh is not None:
            self._listen(now, passed)
            self._hear(now, passed)
        light = np.zeros((len(self.climb), 3))
        tint = np.interp(np.linspace(0, 1, 97), self.places, np.arange(RANGES) / RANGES * .8)       # the color of a place is that of the range that is there
        mix = .5 * (1 - self.values["sides"])
        for lead, at in self.leads:
            struck, most = self._struck(now, lead)
            lit = (1 - most) * self.lit + most * struck
            reach = self._full(np.maximum(struck, (1 - most * (lead > 0)) * self.lit))
            lit = lit * (1 - mix) + lit[::-1] * mix
            wall, strips, desk = (at[some[at]] for some in (self.on_wall, self.strips, self.on_desk))
            if len(wall):
                up, hand = self.climb[wall], self.half_of[wall]
                shown = np.where(hand == 0, np.interp(up, self.places, lit[0]), np.interp(up, self.places, lit[1]))
                light[wall] = (1.25 * (QUIET + (1 - QUIET) * reach.max()) * shown)[:, None] * self._color(tint[(up * 96).astype(int)])
            if len(strips):
                far = self.along[strips]
                reach = (reach * self.lift)[self.half_of[strips]]
                shown = made.step(-.06, .06, reach - far) * (.25 + .75 * reach)
                light[strips] = shown[:, None] * self._color(.8 * far)
            if len(desk):
                across, back = self.across[desk], self.back[desk]
                high = np.interp(across, self.places, lit.max(axis=0))
                light[desk] = (made.step(-.16, .10, 1.15 * high - back) * high ** .6)[:, None] * self._color(tint[(across * 96).astype(int)])
        light *= (score.DIM + (1 - score.DIM) * self.lift) * (1 - self.idle) * LIFT
        light += spatial.IDLE * self.idle * self._color(.8 * self.climb)
        light *= self._gain()
        light /= np.maximum(light.max(axis=1, keepdims=True), 1)
        light = self._steadied(light, now)
        for heard in self.heard.values():
            heard.clear()       # what spatial.py keeps of drums is not needed
        given, joins = self.sent(light), int(self.values.get("joins", score.ALL))
        if joins != score.ALL and self.on_wall.any():
            given[~self.on_wall if joins == score.ALONE else self.on_desk | (self.stage.shines == made.AWAY), 3] = 0     # what lies below shows there
        return given

    def _steadied(self, light, now):
        """A place that has fallen twice in a second stays bright until that is over: quick strikes become one light that trembles, and the flash limiter of the engine has nothing to do."""
        bright = self.given(light) @ LUMINANCE
        stays = self.rising & (self.fell[1] > now - SECOND) & (bright < self.turn - .8 * spatial.RISE)
        if stays.any():
            was = self.kept_light[stays]
            light[stays] = was * ((self.turn[stays] - .8 * spatial.RISE) / np.maximum(self.given(self.kept_light)[stays] @ LUMINANCE, 1e-6))[:, None]
            bright = self.given(light) @ LUMINANCE
        self.kept_light = light.copy()
        was = self.rising
        self._count(bright, now)
        fell = was & ~self.rising
        self.fell[1, fell], self.fell[0, fell] = self.fell[0, fell], now
        return light
