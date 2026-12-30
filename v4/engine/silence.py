"""What the Music Leaves: a song takes the light out of the room, and gives it back as its own negative when it is over. See made.py.

While something plays, a low warm light loses what sounds: each beat takes a gulp of it, and the places of the notes that sound most get dark first. Plate keeps
what was heard, and lights show nothing of it. The last note ends: the room is dark for a breath. Then the song is there once more, all of it at once, from left
to right along the wall: the louder a moment was, the brighter it is and the higher its light climbs, from the desk up to the top of the monitor. Its color is
that of the notes that were missing. On a circle of fifths (C G D A E B F# ...) the notes of a key lie side by side and those it never uses lie opposite, so the
opposite of what was heard is what was missing. A keyboard shows the same finer, time across and pitch upward, lit where nothing sounded.

When is a song over? Nobody says so, and an app that looked for titles would know too much. So a second of silence is, after ROOM seconds of music. Until that second is over
the room only gets dark, and a rest within a song is a short dark. What has gaps like speech, or no notes that stay and no beat, is no music, see music(). A stream
without an end fills the plate ever more coarsely, and whoever presses pause sees what it was so far. When the same
notes and the same beat go on after it, that was a pause, and the plate goes on.
"""
import math

import numpy as np

from ..core import keepsakes, pictures
from . import made

COLUMNS, ROWS, SLICES = keepsakes.COLUMNS, 6, 96   # of the wall; of the keys, low to high notes; and the moments that are kept of a song
ENOUGH = 40.                        # seconds of music without which nothing is shown
OVER, HUSH = 1.5, .15               # seconds of silence after which a song is over, and after which the room begins to get dark
KNOWN = 6.                          # seconds of sound after a silence by which it is known whether the song goes on
AGAIN = .6                          # seconds of sound that end what is shown. A single message that pings does not
QUIET = 38.                         # dB below the song's mean that count as silence
FIFTHS = np.exp(2j * math.pi * (7 * np.arange(12) % 12) / 12)
SKY = .1
STEP = .16                          # of the circle of colors from the loudest moments to the quietest
OPEN, COURSE, SINK, POINT = .14, .62, .68, .93  # shares of the time shown: open, told once more, still, sinking, one last point


def power(levels):
    """Of levels as v4e_bands has them, decibels over 68, 0 where nothing is heard."""
    levels = np.clip(np.nan_to_num(levels), 0, 1)
    return np.where(levels > .001, 10 ** (6.8 * (levels - 1)), 0)


class Plate:
    """What is kept of one song: SLICES moments of the same length at most, twice as long each time that they are full."""
    def __init__(self):
        self.long, self.time, self.steady, self.sound = .5, np.zeros(SLICES), 0., 0.   # steady: seconds with a beat or notes that stay
        self.bands, self.notes, self.count, self.filled = np.zeros((SLICES, ROWS)), np.zeros((SLICES, 12)), 0, 0.
        self.last, self.tempo = np.zeros(12), 0.

    def add(self, bands, notes, sure, passed, tempo=0.):
        self.filled += passed
        if self.filled >= self.long:
            self.count, self.filled = self.count + 1, 0.
            if self.count == SLICES:
                for name in ("time", "bands", "notes"):
                    old = getattr(self, name)
                    setattr(self, name, np.concatenate([old[::2] + old[1::2], np.zeros_like(old[::2])]))
                self.count, self.long = SLICES // 2, 2 * self.long
        self.time[self.count] += passed
        self.bands[self.count] += bands * passed
        self.notes[self.count] += notes * passed
        self.sound += passed
        self.last += (notes - self.last) * min(1, passed / 1.5)
        stays = float(self.last @ notes) / (np.linalg.norm(self.last) * np.linalg.norm(notes) + 1e-9)
        self.steady += passed * (sure > .3 or stays > .9)
        self.tempo = tempo or self.tempo

    @property
    def mean(self):
        return self.bands.sum() / max(self.sound, 1e-9)

    def music(self):
        """Whether it was music, and enough of it."""
        return self.sound >= ENOUGH and self.steady > .5 * self.sound

    def recent(self, seconds):
        """How strong each note was in the last so many seconds, against their mean, of length 1."""
        back = np.cumsum(self.time[self.count::-1])[::-1] - self.time[:self.count + 1]
        notes = self.notes[:self.count + 1][back < seconds].sum(0)
        notes = notes - notes.mean()
        return notes / (np.linalg.norm(notes) + 1e-9)

    def goes_on(self, new):
        """Whether what came after a silence is the same song still: the same notes, and the same beat if both have one."""
        beat = not self.tempo or not new.tempo or abs(self.tempo / new.tempo - 1) < .02
        return beat and self.recent(20) @ new.recent(20) > .75

    def join(self, new):
        steady = self.steady + new.steady
        for n in range(new.count + 1):
            if new.time[n]:
                self.add(new.bands[n] / new.time[n], new.notes[n] / new.time[n], 0, new.time[n], new.tempo)
        self.steady = steady

    def picture(self, columns):
        """(how loud, 0 to 1; the place of the missing notes on the circle, 0 to 1; how clear that is; how strong each row was, (columns, ROWS))"""
        used = np.flatnonzero(self.time > 0)
        long = self.time[used]
        ends = np.concatenate([[0], np.cumsum(long)]) / long.sum() * columns
        share = np.clip(np.minimum(ends[1:, None], np.arange(columns) + 1) - np.maximum(ends[:-1, None], np.arange(columns)), 0, 1)  # of each slice in each column
        share = share / np.maximum(np.diff(ends)[:, None], 1e-9)
        time, bands, notes = share.T @ long, share.T @ self.bands[used], share.T @ self.notes[used]
        loud = 10 * np.log10(bands.sum(1) / np.maximum(time, 1e-9) + 1e-12)
        low, high = np.sort(loud)[columns // 8], loud.max()
        loud = np.clip((loud - low) / max(high - low, 5.) + max(0., 1 - (high - low) / 5.), 0, 1)
        loud = .5 * loud + .5 * np.argsort(np.argsort(loud)) / (columns - 1)  # most songs are about as loud all the time: their order tells the moments apart
        around = (notes - notes.min(1, keepdims=True)) @ FIFTHS
        clear = abs(around) / np.maximum((notes - notes.min(1, keepdims=True)).sum(1), 1e-9)
        whole = around.sum()
        turned = np.angle(around / (whole / (abs(whole) + 1e-12) + 1e-12))  # from the key of the whole song, made twice as wide, as chords only sway a little
        missing = (np.angle(whole) + 1.6 * np.clip(turned, -1.2, 1.2) + math.pi) / (2 * math.pi) % 1
        rows = 10 * np.log10(bands / np.maximum(time[:, None], 1e-9) + 1e-12)
        rows = np.clip(1 + (rows - rows.max(0)) / 16, 0, 1)
        return loud, missing, np.clip(clear * 2.2, 0, 1), rows


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def hue(palette, missing, clear):
    """The light of a place on the circle, from the palette, paler the less clear it is."""
    around = pictures.linear(palette)
    at = missing * len(around)
    low, part = at.astype(int) % len(around), (at % 1)[:, None]
    color = around[low] * (1 - part) + around[(low + 1) % len(around)] * part
    color = color / np.maximum(color.max(1, keepdims=True), 1e-6)
    return color + (1 - color) * (.3 * (1 - clear))[:, None]


def row(song, palette):
    """A kept song as COLUMNS colors, 0 to 1 as they are sent, for the window. The palette the same way."""
    loud, notes, clear = (np.array(song[name], float) for name in ("loud", "notes", "clear"))
    light = hue(np.asarray(palette), (notes / 360 + STEP * (1 - loud / 100)) % 1, clear / 100) * (.02 + .98 * (loud[:, None] / 100) ** 2.4)
    return pictures.encoded(np.clip(light, 0, 1))


class Show(made.Base):
    def __init__(self, stage):
        self.plate, self.old, self.state, self.since, self.before, self.heard, self.hush, self.loud = Plate(), None, "still", 0., None, None, 0., 0.
        self.shown = None                                          # the plate that was shown last
        self.taken, self.gulp, self.kicks, self.paper = np.zeros(COLUMNS), 0., 0, 1.
        super().__init__(stage)

    def arrange(self, stage):
        super().arrange(stage)
        x = stage.spots[:, 0]
        wide = max(stage.width, 2 * abs(x[stage.shines == made.WALL]).max(initial=0)) or 1.
        self.across = np.clip(x / wide + .5, 0, .9999)
        self.column = (self.across * COLUMNS).astype(int)
        self.height = np.select([stage.shines == made.RING, stage.shines == made.WALL], [np.clip((stage.spots[:, 2] - 100) / 330, 0, 1) * .6 + .3, 0.], -1.)  # -1: not on the wall
        ring = stage.shines == made.RING
        if ring.any():
            low, high, ends = stage.spots[ring, 2].min() + 7, stage.spots[ring, 2].max() - 7, (self.column[ring].min(), self.column[ring].max())
            self.height[ring & ((stage.spots[:, 2] > low) & (stage.spots[:, 2] < high) | np.isin(self.column, ends))] = .6  # one area for each side with its corners: 12 in all
        self.fine, self.row = self.across.copy(), np.full(len(x), -1)
        for mine in stage.boards():
            for values, axis, count in ((self.fine, 0, 1.), (self.row, 1, ROWS)):
                at = stage.spots[mine, axis]
                share = (at - at.min()) / max(np.ptp(at), 1e-9)
                values[mine] = np.minimum((1 - share) * ROWS, ROWS - 1).astype(int) if axis else share

    def music(self, now):
        self.now = now
        self.heard = power(np.maximum(now.left, now.right)).reshape(ROWS, -1).sum(1)

    # what happens

    def step(self, now):
        passed = min(max(now - (self.before if self.before is not None else now), 0.), .25)
        self.before = now
        if self.heard is None or not passed:
            return passed
        total = self.heard.sum()
        quiet = total < max(1e-7, self.plate.mean * 10 ** (-QUIET / 10))
        self.hush, self.loud = (self.hush + passed, 0.) if quiet else (0., self.loud + passed)
        if not quiet and self.state in ("still", "hearing") or self.state == "after" and self.loud > AGAIN:
            if self.state != "hearing":
                self.state, self.since, self.plate, self.old = "hearing", now, Plate(), self.plate
            self.plate.add(self.heard, np.array(self.now.chroma), self.now.sure, passed, self.now.tempo)
            if self.old and self.plate.sound > KNOWN:
                if self.old.sound and self.old.goes_on(self.plate):
                    self.old.join(self.plate)
                    self.plate = self.old
                self.old = None
            share = np.interp((np.arange(COLUMNS) + .5) / COLUMNS, (np.arange(ROWS) + .5) / ROWS, np.sqrt(self.heard / max(self.heard.max(), 1e-12)))
            self.taken += (1 - self.taken) * (1 - math.exp(-passed / 28)) * (.35 + .65 * share)
            if self.now.kicks != self.kicks:
                self.gulp = 1.
        self.kicks = self.now.kicks
        self.gulp *= math.exp(-passed / .16)
        if self.state == "hearing" and self.hush > OVER:
            short = bool(self.old)
            if short:  # too short to say what it was: a message that sounds, or a note before a rest. What was shown is not shown again for that
                self.old.join(self.plate)
                self.plate, self.old = self.old, None
            self.state, self.since = ("after", now) if self.plate.music() and not (short and self.shown is self.plate) else ("still", now)
            self.shown = self.plate if self.state == "after" else self.shown
            if self.state == "after":
                self.wall, self.keys = self.plate.picture(COLUMNS), self.plate.picture(22)
                if self.real and self.values["keep"]:
                    keepsakes.keep(*self.wall[:3])               # it takes a moment, and just now all is dark
        if self.state == "after" and now - self.since > self.values["seconds"] + 3:
            self.state, self.since = "still", now
        if self.state != "hearing":
            self.taken *= math.exp(-passed / 6) if self.state == "still" else 1.
        return passed

    def colors(self, now, locked):
        if self.real:
            self.step(now)
        else:                                                     # a small picture in the window: a made-up song, over and over
            x = np.arange(22) / 22
            self.wall, self.keys = ((lambda at: (.5 + .5 * np.sin(5 * at + 9 * at * at), .55 + .06 * np.sin(20 * at), 0 * at + 1, np.abs(np.sin(9 * at[:, None] + np.arange(ROWS)))))(at)
                                    for at in (x[::2], x))
            self.state, self.since = "after", now - now % (self.values["seconds"] + 1)
        light = self.after(now - self.since) if self.state == "after" else self.during(now)
        return np.concatenate([pictures.encoded(np.clip(light, 0, 1)), np.ones((len(light), 1))], axis=1)

    def ask(self, message):
        """Show a song that was kept once more, {"again": its number}."""
        songs, number = keepsakes.read()["songs"], message.get("again")
        if type(number) is int and 0 <= number < len(songs) and self.state != "hearing" and self.before is not None:
            loud, notes, clear = (np.array(songs[number][name]) for name in ("loud", "notes", "clear"))
            self.wall = self.keys = loud / 100, notes / 360, clear / 100, np.zeros((COLUMNS, ROWS))
            self.state, self.since = "after", self.before

    def during(self, now):
        """The low light that the song takes away."""
        left = self.values["rest"] * (1 - .97 * self.taken) * (1 - .55 * self.gulp) * (1 - smooth((self.hush - HUSH) / .7) if self.state == "hearing" else 1)
        place = np.where(self.height > .35, .45, np.where(self.height >= 0, 1., .5))
        shown = np.where(self.height < 0, left.mean(), left[self.column])
        return (shown * place)[:, None] * pictures.linear(np.array((1., .62, .3)))

    def hue(self, missing, clear):
        return hue(self.palette, missing, clear)

    def after(self, passed):
        long = self.values["seconds"]
        t = passed / long
        loud, missing, clear, _ = self.wall
        middle, peak = (np.arange(COLUMNS) + .5) / COLUMNS, int(np.argmax(loud))
        colors = self.hue((missing + STEP * (1 - loud)) % 1, clear)
        head = np.interp(t, (OPEN, COURSE), (-.12, 1.12))
        full = math.exp(-((head - middle[peak]) / .1) ** 2) if OPEN < t else 0.  # the loudest moment comes by

        def moment(x, loud, best):
            """How much of its light each of these places across shows, 0 to 1."""
            opened = smooth((1.25 * smooth(t / OPEN) - abs(x - .5) * 2) / .25)
            seen = smooth((head - x) / .05 + .5)                           # what the course has passed
            first = .8 * (1 - smooth((t - .8 * OPEN) / (.5 * OPEN)))       # all of it at once, and it falls back
            shown = np.maximum(first, .1 + .5 * seen) + .5 * np.exp(-((x - head) / .06) ** 2) * (OPEN < t < 1.1 * COURSE) + .4 * full
            sunk = smooth((t - SINK) / (POINT - SINK))
            far = abs(x - best) / max(best, 1 - best)
            return opened * np.clip(shown, 0, 1) * smooth((1.12 * (1 - sunk) - far) / .12 + .5)
        there, ending = moment(middle, loud, middle[peak]), 1 - smooth((t - POINT) / .045)
        level = (.012 + .988 * loud ** 3.2) * there * ending
        climb = smooth((np.clip(loud * there ** .5 + .25 * full, 0, 1)[self.column] * 1.2 - np.maximum(self.height, 0)) / .3)
        light = colors[self.column] * level[self.column, None] * climb[:, None]
        ring = self.height > 0
        if ring.any():  # above the hills a faint sky in the song's own color: the notes that were there
            sky = self.hue(np.array([(missing[peak] + .5) % 1]), clear[peak:peak + 1])[0] * SKY * smooth(t / OPEN - .6) * (1 - smooth((t - SINK) / .2))
            light[ring] = np.maximum(light[ring], 0) + (1 - climb[ring, None]) * sky
        low = self.height < 0
        if low.any():  # the floor and lone lights: all of it together, low
            light[low] = (colors * level[:, None]).mean(0) * .8
        keys = self.row >= 0
        if keys.any():
            louds, missings, clears, rows = self.keys
            at = np.minimum((self.fine[keys] * len(louds)).astype(int), len(louds) - 1)
            gone = smooth((1 - rows[at, self.row[keys]]) * 1.8)  # nothing sounded here
            x = (at + .5) / len(louds)
            light[keys] = self.hue((missings + STEP * (1 - louds)) % 1, clears)[at] * ((.1 + .9 * louds[at] ** 1.5) * gone * moment(x, louds[at], (np.argmax(louds) + .5) / len(louds)) * ending)[:, None]
        return light
