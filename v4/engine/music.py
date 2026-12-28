"""What the played sound is made of: drums, beat, notes and sides, as native.Music has it, for effects that follow music."""
import math

import numpy as np

from .native import Music


class Listener:
    """Hears the samples as they come, in parts of any length."""
    def __init__(self, rate, channels):
        self.rate, self.channels = rate, channels
        self.now = Music()
        self.recent = np.zeros((4096, 2))
        self.high, self.slow, self.last = np.full(4, 1e-3), np.zeros(3), np.zeros(3)
        self.clock = 0.

    def hear(self, part):
        """The Music after these samples, one row for each moment and one column for each channel."""
        now, passed = Music.from_buffer_copy(self.now), len(part) / self.rate
        part = np.nan_to_num(part, nan=0., posinf=0., neginf=0.).clip(-4, 4)
        part = part[:, [0, min(1, self.channels - 1)]]
        self.recent = np.concatenate((self.recent, part))[-4096:]
        self.clock += passed
        power = np.abs(np.fft.rfft(self.recent * np.hanning(4096)[:, None], axis=0)) ** 2 / 1024 ** 2
        notes, both = np.fft.rfftfreq(4096, 1 / self.rate), power.sum(axis=1)
        ranges = [math.sqrt(both[(notes >= low) & (notes < high)].sum()) for low, high in ((30, 150), (150, 2000), (2000, 20000))]
        loud = np.array([*ranges, math.sqrt(sum(value * value for value in ranges))])
        self.high = np.maximum(np.maximum(loud, self.high * math.exp(-passed / 10)), 1e-3)
        now.bass, now.middle, now.treble, now.level = loud / self.high
        now.energy += (now.level - now.energy) * (1 - math.exp(-passed / 3))
        for i, name in enumerate(("kick", "snare", "hat")):
            value = loud[i] / self.high[i]
            setattr(now, name, getattr(now, name) * math.exp(-passed / (.15, .12, .06)[i]))
            if value - self.slow[i] > .25 and self.clock - self.last[i] > .12:
                setattr(now, name, min(1, value))
                setattr(now, name + "s", getattr(now, name + "s") + 1)
                self.last[i] = self.clock
            self.slow[i] += (value - self.slow[i]) * (1 - math.exp(-passed / .1))
        now.tempo, now.sure = 120, 0  # not found out yet
        now.beat, now.bar = self.clock * 2 % 1, self.clock / 2 % 1
        total = both.sum()
        if total > 1e-9:
            now.bright = min(1, max(0, math.log2(max(both @ notes / total, 60) / 60) / 8))
            now.rough = float(np.exp(np.log(both[4:1700] + 1e-12).mean()) / (both[4:1700].mean() + 1e-12))
            now.side = float((power[:, 1].sum() - power[:, 0].sum()) / total)
            now.wide = float((np.diff(self.recent[-2048:]) ** 2).sum() / (2 * (self.recent[-2048:] ** 2).sum() + 1e-12))
            heard = (notes > 80) & (notes < 2000)
            chroma = np.bincount(np.round(12 * np.log2(notes[heard] / 440) + 9).astype(int) % 12, np.sqrt(both[heard]), 12)
            now.chroma[:] = list(chroma / chroma.max()) if chroma.max() > 1e-6 else [0] * 12
        edges = np.searchsorted(notes, np.geomspace(30, min(20000, self.rate * .48), 25))
        for name, side in (("left", power[:, 0]), ("right", power[:, 1])):
            levels = np.array([side[a:max(b, a + 1)].max() for a, b in zip(edges, edges[1:])])
            getattr(now, name)[:] = list(np.clip((10 * np.log10(levels + 1e-12) + 68) / 68, 0, 1))
        mono, long = self.recent.mean(axis=1), round(.03 * self.rate)
        rising = np.flatnonzero((mono[-2 * long:-long - 1] < 0) & (mono[-2 * long + 1:-long] >= 0))
        at = len(mono) - 2 * long + (int(rising[-1]) + 1 if len(rising) else 0)
        wave = mono[np.linspace(at, at + long - 1, 128).astype(int)]
        now.wave[:] = list(np.clip(wave / max(1e-3, np.abs(wave).max()), -1, 1))
        self.now = now
        return now
