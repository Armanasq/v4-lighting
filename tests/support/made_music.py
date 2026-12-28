"""Made music for the checks: no sound, but what the app would hear in it, at times that are known.

    song = Song(seed=1)              a tempo, a drum pattern, four chords and a tune of its own
    song.at(12.5)                    {name: value} as struct v4e_music in native/engine.h has them, and "bands", the 110 levels of inputs.Analyzer
    song.moment(12.5)                the struct itself, as native.Music
    song.feed(engine, 12.5)          gives both to a native.Engine
    song.sections                    [(kind, first second, seconds)]: "quiet" (chords and a tune), "groove", "build", "loud", "silence"
    song.hits["kick"]                [seconds] of every one

Nothing here comes from a song of anybody: patterns and notes are drawn from `seed`.
"""
import math
import random

import numpy as np

from v4.engine import native

RATE = 100  # values a second
STEPS = {  # of a bar, 16 steps
    "kick": ((0, 4, 8, 12), (0, 6, 8, 14), (0, 3, 8, 10), (0, 7, 10)),
    "snare": ((4, 12), (4, 12, 15), (8,), (4, 11)),
    "hat": (tuple(range(2, 16, 4)), tuple(range(0, 16, 2)), tuple(range(16)), (2, 5, 8, 10, 13, 14)),
}
CHORDS = ((0, 4, 7), (9, 0, 4), (5, 9, 0), (7, 11, 2), (2, 5, 9), (4, 7, 11))  # of C major, moved to a key of the song's own
LOUD = {"quiet": .35, "groove": .72, "build": .6, "loud": 1., "silence": 0.}
PARTS = (("quiet", 2), ("groove", 3), ("build", 2), ("loud", 2), ("silence", 1))


class Song:
    def __init__(self, seed=1, seconds=None, bpm=None, parts=None, drums=None):
        rng = random.Random(seed)
        self.bpm = bpm or rng.choice((92, 104, 112, 120, 126, 134))
        beat = 60 / self.bpm
        self.bar = 4 * beat
        parts = parts or PARTS
        if seconds:  # as many rounds of the parts as fit, the order of what is in the middle drawn again
            rounds, bars = [], round(seconds / self.bar) + 1
            while sum(n for _, n in rounds) < bars:
                rounds += parts if not rounds else [(kind, rng.randint(2, 3)) for kind in rng.sample(("groove", "quiet", "loud"), 2)] + [("build", 2), ("loud", 2), ("silence", 1)]
            parts = rounds
        self.sections, now = [], 0.
        for kind, bars in parts:
            self.sections.append((kind, now, bars * self.bar))
            now += bars * self.bar
        self.seconds = now
        pattern = drums or {name: rng.choice(found) for name, found in STEPS.items()}
        key, chords = rng.randrange(12), [CHORDS[0], *rng.sample(CHORDS[1:], 3)]
        self.hits = {"kick": [], "snare": [], "hat": []}
        self.chords, self.tune = [], []  # (second, notes), (second, note, seconds)
        strong = {"kick": {}, "snare": {}, "hat": {}}
        for kind, start, long in self.sections:
            for bar in range(round(long / self.bar)):
                at = start + bar * self.bar
                if kind != "silence":
                    chord = [(note + key) % 12 for note in chords[round(at / self.bar) % 4]]
                    self.chords.append((at, chord))
                    for eighth in range(0, 8, 2 if kind == "quiet" else 1):
                        if rng.random() < .62:
                            self.tune.append((at + eighth * beat / 2, rng.choice(chord if rng.random() < .75 else [(key + n) % 12 for n in (2, 5, 9, 11)]), beat * rng.choice((.5, .5, 1))))
                for name, steps in pattern.items():
                    if kind in ("quiet", "silence") or kind == "build" and name == "kick":
                        continue
                    if kind == "build" and name == "snare":
                        steps = range(0, 16, 4 if bar == 0 else 2)
                    for step in steps:
                        when = at + step * beat / 4
                        self.hits[name].append(when)
                        strong[name][when] = {"kick": .95, "snare": .85, "hat": .7}[name] * (1 if step % 4 == 0 else .8)
        self._play(strong, beat, key)

    def _play(self, strong, beat, key):
        n = math.ceil(self.seconds * RATE) + 1
        t = np.arange(n) / RATE
        v = {name: np.zeros(n) for name in ("level", "energy", "bass", "middle", "treble", "kick", "snare", "hat", "tempo", "beat", "bar", "sure", "bright", "rough", "side", "wide", "drop")}
        for name, fall in (("kick", .13), ("snare", .11), ("hat", .05)):
            count = np.zeros(n)
            for when in self.hits[name]:
                after = t >= when - 1e-9
                v[name] = np.maximum(v[name], np.where(after, strong[name][when] * np.exp(-np.maximum(0, t - when) / fall), 0))
                count += after
            v[name + "s"] = count
        loud = np.zeros(n)
        kinds = np.full(n, "silence", object)
        for kind, start, long in self.sections:
            inside = (t >= start - 1e-9) & (t < start + long)
            loud[inside], kinds[inside] = LOUD[kind], kind
            if kind == "build":
                loud[inside] = .45 + .35 * (t[inside] - start) / long
                v["treble"][inside] = .7 * (t[inside] - start) / long
            if kind == "loud":
                v["drop"] = np.maximum(v["drop"], np.where(t >= start - 1e-9, np.exp(-np.maximum(0, t - start) / .7), 0))
        drums = np.isin(kinds, ("groove", "build", "loud"))
        self.kinds = kinds
        tune, tone, pan = np.zeros(n), np.zeros((n, 12)), np.zeros(n)
        for i, (when, note, long) in enumerate(self.tune):
            env = np.where((t >= when - 1e-9), np.exp(-np.maximum(0, t - when) / .35) * np.clip((when + long * 1.6 - t) / .08, 0, 1), 0) * np.clip(loud + .25, 0, .85) * (loud > 0)
            louder = env > tune
            pan[louder] = .75 * math.sin(when * .9)
            tune = np.maximum(tune, env)
            tone[:, note] = np.maximum(tone[:, note], env)
        for when, chord in self.chords:
            env = np.clip(np.minimum((t - when) / .05, (when + self.bar - t) / .1), 0, 1)
            for i, note in enumerate(chord):
                tone[:, note] = np.maximum(tone[:, note], env * (.85, .6, .7)[i])
        bassline = np.where(np.isin(kinds, ("groove", "loud")), .55 * np.exp(-((t / beat * 2) % 1) * 1.2), 0) + np.where(kinds == "quiet", .15, 0)
        v["bass"] = np.maximum(v["kick"], bassline)
        v["middle"] = np.maximum(tune, .55 * v["snare"])
        v["treble"] = np.clip(np.maximum(v["treble"], np.maximum(v["hat"] * .8, v["snare"] * .6)) + .1 * loud, 0, 1)
        top = np.maximum(np.maximum(v["bass"], v["middle"]), v["treble"])
        level = np.clip(loud * (.55 + .45 * top), 0, 1)
        slow, energy = 0., np.zeros(n)
        smooth, s = np.zeros(n), 0.
        for i in range(n):
            s = max(level[i], s * math.exp(-1 / RATE / .25)) if level[i] < s else level[i]
            smooth[i] = s
            slow += (loud[i] - slow) * (1 - math.exp(-1 / RATE / 2.5))
            energy[i] = slow
        v["level"], v["energy"] = smooth, energy
        found = np.zeros(n)  # the tempo is known two beats into the drums, and doubted when they stop
        for i in range(1, n):
            found[i] = np.clip(found[i - 1] + (1 / RATE / 1.5 if drums[i] else -1 / RATE / 3), 0, 1)
        v["sure"] = found * .9
        v["tempo"] = np.where(found > .05, self.bpm, 0)
        v["beat"], v["bar"] = t / beat % 1, t / beat / 4 % 1
        v["bright"] = np.clip(.15 + .7 * v["treble"] / (.2 + v["bass"] + v["middle"] + v["treble"]) + .2 * tune, 0, 1) * (loud > 0)
        v["rough"] = np.clip(.1 + .6 * np.maximum(v["snare"], v["hat"]), 0, 1) * (loud > 0)
        v["side"] = np.clip(pan * tune * .4, -1, 1)  # of the whole sound, as the drums are in the middle
        v["wide"] = np.clip(.2 + 1.2 * np.abs(v["side"]), 0, 1) * (loud > 0)
        self.values = v
        self.tone = tone
        x = np.arange(24) / 23
        sides = []
        note = lambda middle, wide, height: height[:, None] * np.exp(-.5 * ((x[None] - (middle[:, None] if np.ndim(middle) else middle)) / wide) ** 2)  # noqa: E731
        place = np.zeros(n)
        for when, which, long in self.tune:
            place = np.where(t >= when, .38 + .28 * which / 11, place)
        for sign in (-1, 1):
            sides.append(np.clip(note(.08, .07, v["bass"]) + note(place, .05, tune * (1 + sign * pan) * .9) + note(.45, .12, v["snare"] * .6)
                                 + note(.9, .1, v["hat"] * (1 + .4 * sign)) + .25 * loud[:, None] * (tone @ np.exp(-.5 * ((np.arange(12)[:, None] / 11 * .3 + .33 - x) / .03) ** 2)) + .04 * loud[:, None], 0, 1))
        self.loudest = np.maximum(*sides)
        self.left, self.right = (np.clip(1 + 20 * np.log10(side + 1e-4) / 68, 0, 1) * (loud > 0)[:, None] for side in sides)  # decibels, as the bands
        self.key, self.pitch = key, 130.8
        # what is played on the keys from C2 on: (from, to, key): the chords below middle C, the tune an octave above it
        self.played = sorted([(when, when + self.bar, 12 + note) for when, chord in self.chords for note in chord]
                             + [(when, when + long, 36 + note) for when, note, long in self.tune])

    def at(self, second):
        """What is heard at this moment. After the end there is silence."""
        i = min(max(int(second * RATE + 1e-6), 0), len(self.tone) - 1)
        over = second > self.seconds
        now = {name: 0. if over and not name.endswith("s") or over and name == "bass" else float(values[i]) for name, values in self.values.items()}
        gone = math.exp(-(second - self.seconds) / 2.5) if over else 1
        now["energy"] = float(self.values["energy"][i]) * gone
        tone = self.tone[i]
        now["chroma"] = [0.] * 12 if over or tone.max() < .05 else np.maximum(tone / tone.max(), .12 + .1 * np.sin(np.arange(12) * 2.1 + second)).tolist()
        now["key"], now["presses"] = [0.] * 61, [0] * 61
        for start, end, key in self.played:
            now["presses"][key] += start <= second
            if start <= second < end and not over:
                now["key"][key] = max(now["key"][key], math.exp(start - second) * now["level"])
        now["left"], now["right"] = ([0.] * 24, [0.] * 24) if over else (self.left[i].tolist(), self.right[i].tolist())
        s = np.arange(128) / 128 * .03
        wave = .8 * now["bass"] * np.sin(2 * np.pi * 66 * s)
        for note, strong in enumerate([0.] * 12 if over else tone):
            wave = wave + .3 * strong * np.sin(2 * np.pi * self.pitch * 2 ** (note / 12) * s)
        wave = wave + .25 * max(now["snare"], now["hat"]) * np.random.default_rng(i).uniform(-1, 1, 128) * np.minimum(1, np.arange(128) / 8)
        now["wave"] = (wave / max(1e-3, np.abs(wave).max()) if now["level"] > 0 else 0 * wave).tolist()
        now["bands"] = np.interp(np.arange(110) / 109, np.arange(24) / 23, self.loudest[i] * (not over))
        return now

    def moment(self, second):
        """The same as native.Music."""
        return self._music(self.at(second))

    @staticmethod
    def _music(now):
        heard = native.Music(**{name: int(value) if name in ("kicks", "snares", "hats") else value for name, value in now.items() if isinstance(value, float)})
        for name in ("chroma", "key", "presses", "left", "right", "wave"):
            getattr(heard, name)[:] = now[name]
        return heard

    def feed(self, engine, second):
        now = self.at(second)
        engine.bands(now["bands"].tolist())
        engine.music(self._music(now))
