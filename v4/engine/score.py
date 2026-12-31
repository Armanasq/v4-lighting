"""One piece of light for the whole place, written by the music while it plays. Wall, strips and keyboard each have a part of their own in it, as instruments have in a score.

    the wall        the tune: each note is born at the height of its pitch, on the side where it is heard, in a color of its own, and flows on while the next ones come. Below it lies the bass
    other strips    the bass and the drums: each kick and each bass note runs out from below the monitor to both ends
    the keyboard    the tune once more, as if it were written there: low notes left, high ones right, and what was played moves away toward the monitor

A kick does not light everything up. It is a push from below that bends what is there: the notes jump up the wall and glow in their own colors. A snare opens in the middle of both sides, hats
glint near the top. How strong each is comes from how strong it was struck.

And the piece has a form. `Form` hears when another part of the song begins. Then another picture runs over the wall, the strips and the keys from below the monitor: other colors, and
the notes move another way (FIGURES). When a part comes back, as a chorus does, its picture comes back with it. Quiet parts stay low and dim, loud ones fill the wall.

Measured on soundtracks and songs, see docs/dev/SPATIAL_MUSIC.md.
"""
import math

import numpy as np

from . import made, spatial
from .drummer import DRUMS, LIFT, swells

BASS = 16                              # so many of the 61 keys of native/music.c, from C2 on, are bass
MOST = 28                              # notes that are seen at once
RISE, FIGURES = .035, 4                # seconds until a note is there; ways in which notes move, see _notes()
HALF, LOW, HIGH = 280., 130., 420.     # mm: a monitor of 27 inches, if there is no strip behind one
CROSSES = 1700.                        # mm/s at which the picture of another part runs over the place
ALONE, STRIPS, ALL = range(3)
STAYS = 16.                            # seconds of one part after which its notes begin to move another way: 8 bars, as long as a phrase often is, at 120 a minute
DIM = .38                              # of the light of the loudest part that a quiet one has


def _sound(value):
    """A number that was heard, 0 for one that is none."""
    return float(value) if math.isfinite(value) else 0.


class Form:
    """Which part of a song this is. Each quarter of a second gets a print: its notes, how the ranges share the sound, its drums, and how loud it is. What counts is how prints differ, measured by how
    much this song varies anyway. A part begins where the last LATE seconds differ from those before more than most moments of the song do. That is heard some 4 s after it began: nobody can know earlier.
    ponytail: made-up songs are read without a mistake, real ones only a little better than by chance, see docs/dev/SPATIAL_MUSIC.md. A trained network would hear more, and needs the whole song."""
    EACH, LATE, BEFORE, LEAST = .25, 16, 32, 8.   # seconds of a print; prints in the two stretches that are compared; seconds of the shortest part
    SURE, MOST = 1.3, .8                          # it differs at least so much, and more than this share of all moments
    SAME = .62                                    # a part from before that is nearer than so much of the difference is meant
    KEPT, PARTS = 1200, 12                        # prints, 5 minutes of them, and parts that are remembered

    def __init__(self):
        self.prints, self.sum, self.count, self.wait, self.since, self.news = [], None, 0, 0., 0., []
        self.parts, self.part = [], 0

    @staticmethod
    def print(chroma, both, drums, loud):
        """From twelve notes, the ranges of both sides, 1 for each of the three drums that is struck now, and decibels."""
        ranges = both.mean(axis=0).reshape(8, 3).mean(axis=1)
        return np.concatenate([chroma / (np.linalg.norm(chroma) + 1e-6) / math.sqrt(12), (ranges - ranges.mean()) / math.sqrt(8), np.asarray(drums) / math.sqrt(3), [loud / 40]])

    def hear(self, passed, what):
        """Take in the print of a moment. True if another part has begun: then self.part is its number, that of before if it is one that was there."""
        self.sum, self.count, self.wait, self.since = what if self.sum is None else self.sum + what, self.count + 1, self.wait + passed, self.since + passed
        if self.wait < self.EACH:
            return False
        self.prints = [*self.prints, self.sum / self.count][-self.KEPT:]
        self.sum, self.count, self.wait = None, 0, self.wait % self.EACH
        if len(self.prints) < 2 * self.LATE:
            return False
        prints = np.array(self.prints)
        new, old = prints[-self.LATE:].mean(axis=0), prints[-self.LATE - self.BEFORE:-self.LATE].mean(axis=0)
        varies = np.sqrt(np.square(prints[self.LATE:] - prints[:-self.LATE]).mean(axis=0) / self.LATE * 2 + 1e-6) + .004
        self.news = [*self.news, self._apart(new, old, varies)][-self.KEPT:]
        if not self.parts:
            self.parts = [new]
        off = self.news[-2] if len(self.news) > 3 else 0.
        if self.since < self.LEAST or off < max(self.news[-1], self.news[-3] if len(self.news) > 3 else 0., self.SURE, float(np.quantile(self.news, self.MOST))):
            if self.since > self.LATE * self.EACH:
                self.parts[self.part] = .96 * self.parts[self.part] + .04 * new
            return False
        near = [self._apart(new, one, varies) for one in self.parts]
        best = int(np.argmin(near))
        if near[best] >= self.SAME * off and len(self.parts) < self.PARTS:
            best, self.parts = len(self.parts), [*self.parts, new]
        if best == self.part:
            return False
        self.part, self.since = best, 0.
        return True

    @staticmethod
    def _apart(a, b, varies):
        return float(np.sqrt(np.square((a - b) / varies).mean()))


class Show(spatial.Show):
    def __init__(self, stage):
        self.form, self.notes, self.pressed, self.range = Form(), [], None, [30., 52.]
        self.loud, self.top, self.floor, self.lift, self.powers, self.varied = -60., -30., -50., .5, {}, 0
        self.scene, self.before, self.changed, self.turned, self.low, self.drift = (0, 0.), (0, 0.), -99., 0., 0., 0.
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        x, y, z = stage.spots.T
        ring = stage.shines == made.RING
        left, right, low, high = (x[ring].min(), x[ring].max(), z[ring].min(), z[ring].max()) if ring.sum() > 3 else (-HALF, HALF, LOW, HIGH)
        middle, wide, tall = (left + right) / 2, max(right - left, 1.), max(high - low, 1.)
        self.on_wall, self.on_desk = ring, stage.shines == made.DESK
        self.strips = ~ring & ~self.on_desk
        # the wall: how far up it is from the middle below, 0 to 1 in the middle above, along the ring
        across, up = x - middle, np.clip(z - low, 0, tall)
        below, above = z <= low + 1, z >= high - 1
        way = np.where(below, abs(across), np.where(above, wide / 2 + tall + wide / 2 - abs(across), wide / 2 + up))
        self.climb, self.hand = np.clip(way / (wide + tall), 0, 1), np.where(across < 0, -1., 1.)
        self.far = np.hypot(np.maximum(abs(across) - wide / 2, 0), y + stage.depth / 2) + np.where(self.strips, np.abs(np.minimum(z, 0)), 0)   # mm from below the monitor
        self.far = np.where(ring, way, self.far + np.where(self.strips, np.minimum(abs(across), wide / 2), 0))
        keys = np.flatnonzero(self.on_desk & stage.lights)     # what stands elsewhere in the room shows this too, and changes nothing here
        keys = keys if len(keys) else np.flatnonzero(self.on_desk)
        self.across, self.back = np.zeros(len(x)), np.zeros(len(x))
        if len(keys):
            a, b, c, d = x[keys].min(), x[keys].max(), y[keys].min(), y[keys].max()
            self.across, self.back = np.clip((x - a) / max(b - a, 1), 0, 1), np.clip((d - y) / max(d - c, 1), 0, 1)   # 0 left and 0 at the hands, 1 right and 1 at the monitor

    def tell(self, values, colors, tempo):
        super().tell({"scale": 100., "held": 1., **values}, colors, tempo)
        self.vivid = self.loop / np.maximum(self.loop.max(axis=1, keepdims=True), 1e-6)     # as bright as they can be. What is struck is never white

    def _color(self, turn):
        """The colors of the palette as a ring, (.., 3)."""
        return self.vivid[(np.asarray(turn) % 1 * 96).astype(int) % 96]

    def _hear(self, now, passed):
        m, calm = self.fresh, self.values["smooth"]
        both = made.clip(np.nan_to_num(np.stack([np.frombuffer(m.left), np.frombuffer(m.right)])), 0, 1)
        power = float(((spatial.LOUDNESS * 10 ** (spatial.DEEP / 2 * both)) ** 2).sum())
        heard = m.level >= .01
        # How loud this part is, from the quietest to the loudest of the song so far: m.energy is near 1 most of the time
        if heard:
            self.loud += (10 * math.log10(power + 1e-9) - self.loud) * (1 - math.exp(-passed / 1.2)) if self.loud > -59 else 10 * math.log10(power + 1e-9) - self.loud
            self.top = max(self.top - .05 * passed, self.loud) if self.top > -29.9 else self.loud
            self.floor = min(self.floor + .15 * passed, self.loud) if self.floor > -49.9 else self.loud - 8
        aim = min(max((self.loud - self.floor) / max(self.top - self.floor, 8.), 0.), 1.) if heard else 0.
        self.lift += (aim - self.lift) * (1 - math.exp(-passed / .9))
        # Drums, each as strong as it was struck
        for d in DRUMS:
            if d in self.pattern.hits:
                self.powers[d] = .5 * self.powers.get(d, .8) + .5 * min(max(_sound(getattr(m, d)), .25), 1.)
        chroma = made.clip(np.nan_to_num(np.frombuffer(m.chroma)), 0, 1)
        another = heard and self.form.hear(passed, Form.print(chroma, both, [d in self.pattern.hits for d in DRUMS], 10 * math.log10(power + 1e-9)))
        if another:
            self.varied = 0
        elif heard and self.form.since > STAYS * (self.varied + 1) and now - self.changed > STAYS / 2:
            self.varied, another = self.varied + 1, True      # it stays long: the notes begin to move another way, in the same colors
        if another:
            self.before, self.changed = self.scene if now - self.changed > .6 else self.before, now
            self.scene = (self.form.part + self.varied) % FIGURES, self.form.part * .382 % 1     # by the golden section, so that no two parts near each other look alike
        # New notes: the strongest that were just pressed
        counts, strong = np.frombuffer(m.presses, np.uint32).copy(), np.nan_to_num(np.frombuffer(m.key))
        if self.pressed is not None and heard:
            new = np.flatnonzero(counts != self.pressed)
            for k in new[np.argsort(-strong[new])][:4]:
                band = min(max(int(np.searchsorted(spatial._AT, 65.4 * 2 ** (k / 12))), 0), spatial.RANGES - 1)
                if k >= BASS:
                    self.range = [min(self.range[0] + .4, k), max(self.range[1] - .4, k)]
                self.notes.append([now, int(k), .45 + .55 * min(float(strong[k]), 1.), float(self.pan[band]), None, len(self.notes) % 2 * 2 - 1])
                if k < BASS:     # it runs along the strips as a kick does, so both together must not flash too often, see spatial.STRONG
                    if any(.03 <= abs(now - when) < spatial.STRONG for when in self.full):
                        self.notes[-1][2] *= spatial.FAINT / max(1., self._gain())
                    else:
                        self.full.add(now)
        self.pressed = counts
        for one in self.notes:
            if one[4] is None and (strong[one[1]] <= 0 or now - one[0] > 3):
                one[4] = now
        self.notes = [one for one in self.notes if one[4] is None or now - one[4] < 3.2][-MOST:]
        bass = min(max(_sound(m.bass), 0.), 1.)
        self.low += (float(both[:, :6].max()) * (.4 + .6 * bass) - self.low) * (1 - math.exp(-passed / (.05 if bass > self.low else .25 + .5 * calm)))
        pace = self.pattern.tempo / 60 if self.pattern.tempo else 1.2
        self.drift += passed * pace * (.5 + self.lift) * (1 - self.idle)

    def _place(self, figure, note, age, height, side):
        """Where a note is on the wall: (how far up, which hand or 0 for both)."""
        flow = age * (.05 + .10 * self.lift)
        if figure == 0:      # it rises on the side where it is heard
            return height + flow, side
        if figure == 1:      # it opens to both sides
            return height + .6 * flow, 0
        if figure == 2:      # it goes round: up on the left, down on the right
            return height, "round"
        return height - 1.2 * flow, side     # it falls from above

    def _tune(self, figure, turn, now, pushed):
        """(lights, 3): the notes on wall and keys."""
        light, calm = np.zeros((len(self.climb), 3)), self.values["smooth"]
        if not self.notes:
            return light
        low, high = self.range[0], max(self.range[1], self.range[0] + 10)
        wall, desk, reach = self.on_wall, self.on_desk, .45 + .55 * self.lift
        at, hand = self.climb[wall] - pushed[wall], self.hand[wall]
        whole = np.where(hand < 0, self.climb[wall], 2 - self.climb[wall]) / 2          # once around, from the middle below up the left side
        across, back = self.across[desk], self.back[desk]
        for born, k, strength, pan, gone, turnabout in self.notes:
            if k < BASS:
                continue
            age = now - born
            shown = strength * min(1., age / RISE) * (math.exp(-max(age, 0) / 2.2) if gone is None else math.exp(-(gone - born) / 2.2) * math.exp(-(now - gone) / (.35 + 1.1 * calm)))
            if shown < .015:
                continue
            tall = min(max((k - low) / (high - low), 0.), 1.)
            color = self._color(turn + .55 * (k * 7 % 12) / 12)
            side = math.copysign(1, pan) if abs(pan) > .25 and self.values["sides"] > .3 else turnabout
            place, where = self._place(figure, k, age, (.16 + .74 * tall) * (reach if figure != 3 else 1), side)
            wide = .045 + .035 * age
            if where == "round":
                off = (whole - (.08 + .84 * tall) - .035 * self.drift + .5) % 1 - .5
                on = np.exp(-(off / (.7 * wide)) ** 2)
            else:
                on = np.exp(-((at - place) / wide) ** 2) * (1 if where == 0 else np.where(hand == where, 1, .06))
            light[wall] += (shown * on)[:, None] * color
            if len(across):
                moved = age * .9
                row = np.exp(-np.square(np.maximum(abs(back - moved) - .08, 0) / .22)) if moved < 1.6 else 0.
                light[desk] += (.75 * shown * np.exp(-((across - (.04 + .92 * tall)) / .055) ** 2) * row)[:, None] * color
        return light

    def _scene(self, look, now, kick, pushed):
        """(lights, 3) of one part of the song."""
        figure, turn = look
        root = math.atan2(self.key[1], self.key[0]) / (2 * math.pi)     # on the circle of fifths: related chords have related colors
        turn = turn + .10 * math.sin(.21 * self.drift)
        light = self._tune(figure, turn, now, pushed)
        wall, up = self.on_wall, self.climb - pushed
        # The bass lies below and swells, and above it the wall is never quite dark
        deep = .10 + .34 * self.low
        bed = .34 * self.low * np.exp(-np.square(np.maximum(up, 0) / deep))
        light[wall] += (self.values["held"] * bed[wall])[:, None] * self._color(turn + .5 + .25 * root)
        air = (.020 + .035 * self.lift) * (1 + .6 * np.sin(2 * math.pi * (self.climb * self.hand - .06 * self.drift)))
        light[wall] += (self.values["held"] * air[wall])[:, None] * self._color(turn + .72 + .12 * self.hand[wall] * self.climb[wall])
        if self.strips.any():
            far = self.far[self.strips]
            run = np.zeros(len(far))
            for born, k, strength, *_ in self.notes:
                if k < BASS and now - born < 2.5:
                    run += strength * swells(now - born - far / self.values["speed"], .30) * np.exp(-far / 1800)
            light[self.strips] += (.05 + .07 * self.low * self.lift + .45 * run)[:, None] * self._color(turn + .5 + .25 * root + far / 9000)
        light[self.on_desk] += (.012 + .03 * self.low * (1 - self.back[self.on_desk]))[:, None] * self._color(turn + .5 + .25 * root)
        return light

    def colors(self, now, locked):
        passed, self.last = min(max(now - self.last, 0.), .25) if self.last is not None else 0., now
        if self.fresh is not None:
            self._listen(now, passed)
            self._hear(now, passed)
        amount, count = self.values["struck"], len(self.climb)
        kick, snare, hat, pushed = np.zeros(count), np.zeros(count), np.zeros(count), np.zeros(count)
        for lead, at in self.leads:
            seen = now + lead
            for d in DRUMS:
                for when, strength, side in self._strikes(d, now, seen):
                    after = seen - when
                    if not 0 <= after < 1.6:
                        continue
                    one = strength / spatial.POWER[d] * self.powers.get(d, .8) * amount
                    if d == "kick":
                        out = one * swells(after - self.far[at] / self.values["speed"], .22) * self._share(d, when, seen)[at]
                        kick[at] += out
                        pushed[at] += .10 * out
                    elif d == "snare":     # opens from the middle of each side
                        open_ = abs(self.climb[at] - .5)
                        lean = np.clip(1 + self.hand[at] * side * self.values["sides"], .25, 1)
                        snare[at] += one * lean * np.exp(-((open_ - .45 * min(after, .5)) / .06) ** 2) * math.exp(-after / .16) * min(1., after / .03 + .3) * self._share(d, when, seen)[at]
                    else:
                        lucky = (self.luck[at] + math.sin(int(when * 4)) * 43758.5453) % 1 < .22
                        hat[at] += one * lucky * (self.climb[at] > .55) * float(swells(after, .07))
        kick, snare = np.minimum(kick, 1), np.minimum(snare, 1)
        light = self._scene(self.scene, now, kick, pushed)
        turn = np.full(count, self.scene[1])
        front = (now - self.changed) * CROSSES
        if front < self.far.max(initial=0) + 400:       # another part: it runs out over the place, with a bright edge
            old, mixed = self._scene(self.before, now, kick, pushed), made.step(0, 160, front - self.far)
            light = old * (1 - mixed)[:, None] + light * mixed[:, None]
            turn = np.where(mixed < .5, self.before[1], turn)
            light += (.30 * np.exp(-((front - self.far) / 110) ** 2))[:, None] * self._color(turn + .5)
        light *= (1 + 1.6 * kick)[:, None]
        wall, strips, desk = self.on_wall, self.strips, self.on_desk
        light[wall] += (.42 * kick * np.exp(-self.climb / .16))[wall, None] * self._color(turn[wall] + .5)
        light[strips] += (.50 * kick)[strips, None] * self._color(turn[strips] + .45)
        light[wall] += (.62 * snare)[wall, None] * self._color(turn[wall] + .33)
        light[wall] += (.40 * hat)[wall, None] * (.35 + .65 * self._color(turn[wall] + .85))
        light[desk] += (.10 * kick * (1 - self.back))[desk, None] * self._color(turn[desk] + .5)
        light *= (DIM + (1 - DIM) * self.lift) * (1 - self.idle) * LIFT
        light += spatial.IDLE * self.idle * self._color(.5 + .4 * self.climb * self.hand)
        for d in DRUMS:
            self.heard[d] = [one for one in self.heard[d] if one[0] > now - 1.6]
        self.shares, self.full = {key: share for key, share in self.shares.items() if key[1] > now - 2}, {when for when in self.full if when > now - 2}
        light *= self._gain()
        light /= np.maximum(light.max(axis=1, keepdims=True), 1)
        self._count(light @ spatial.BRIGHT, now)
        given, joins = self.sent(light), int(self.values.get("joins", ALL))
        if joins != ALL and wall.any():
            given[~wall if joins == ALONE else desk | (self.stage.shines == made.AWAY), 3] = 0     # what lies below shows there
        return given
