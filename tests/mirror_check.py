#!/usr/bin/env python3
"""Music Mirror (v4/engine/mirror.py): each light shows a part of the sound that plays now, and nothing moves without a sound. On the made-up desk of v4/window/kinds.py, heard by the app's own ear from
sounds made here. No sound is opened. About 40 seconds.

    python3 tests/mirror_check.py [part ...]

Pass criteria. Light is what is sent, as linear light, 1 for all it can give:
  pitch     noise in one octave, from 60 Hz up to 8 kHz: the higher it is, the higher its light stands on the ring and the farther right on the keyboard, in the same order. Known answer: what was made
  sides     noise on the left only: the left half of the ring has at least three times the light of the right one
  clicks    twelve clicks at uneven moments, over soft noise: ring, strip and keyboard each get brighter within .1 s of every one, and at most twice where there was none. Known answer: the moments
  still     a sound that does not change: from the second second on no place of the ring changes by more than .03 within a second, and after 12 s its brightest
            place still has at least .1. Nothing drifts or turns by itself
  loud      the same music in steps of 6 dB: the other strips are lit farther out with each step up
  song      five made-up songs: which of them plays can be told from the light alone, by how its rises fall together with those of the sound, for at least 80 % of stretches of 4 s on each of ring, strip and
            keyboard. By chance it is 20 %. The light of another song must not pass: at most 40 %
  ends      half a second after the sound stops the ring has at most a tenth of its light
  beat      a light that is .1 s late, on a steady beat: its brightest moment is within .05 s of the kick after eight bars. Without foreseeing it would be .1 s or more.
            Between two kicks the light falls to at most half of its brightest
  flashes, joins, quiet, cost    as in tests/score_check.py
"""
import multiprocessing
import sys

import halo_check as halo_
import numpy as np
import score_check as score_
import spatial_check as base
from halo_check import BACK, KEYS, RATE, ROUND, UP, X, check, made, native, shows, spots
from spatial_check import to

from v4.engine import mirror


def film(sound, raw=False, **layer):
    return halo_.film(sound, raw=raw, pattern="mirror", **layer)


score_.film, score_.score = film, mirror      # its parts that hold for any pattern that is made of music
HALVES = {"ring": BACK, "strip": ROUND, "keys": KEYS}


def noise(seconds, low=20., high=20000., seed=1):
    """Noise with nothing below `low` and above `high`, as loud however wide it is."""
    count = int(seconds * RATE)
    parts, at = np.fft.rfft(np.random.default_rng(seed).standard_normal(count)), np.fft.rfftfreq(count, 1 / RATE)
    out = np.fft.irfft(parts * ((at >= low) & (at < high)), count)
    return out / out.std() * .1


def pitch():
    octaves = [60 * 2 ** n for n in range(7)]
    beds = noise(4.) * .05
    high, along = [], []
    for low in octaves:
        got = film(to(np.concatenate([beds, noise(3., low, 2 * low) + noise(3.) * .01]), 0))[-60:].mean(axis=0)
        high.append(float(np.average(UP[:len(BACK)], weights=got[BACK] ** 2 + 1e-12)))
        along.append(float(np.average(spots[KEYS, 0], weights=got[KEYS] ** 2 + 1e-12)))
    check("pitch", high == sorted(high) and along == sorted(along), f"height {[round(v, 2) for v in high]}, along the keys {[round(v) for v in along]}")


def sides():
    got = film(np.stack([noise(4.), np.zeros(4 * RATE)], 1).astype(np.float32))[-120:, BACK].mean(axis=0)
    left, right = got[X < -.3].mean(), got[X > .3].mean()
    check("sides", left >= 3 * right, f"left {left:.3f}, right {right:.3f}")


def clicks():
    dice = np.random.default_rng(4)
    moments = 3 + np.cumsum(dice.uniform(.55, 1.3, 12))
    sound = noise(moments[-1] + 1.5) * .05
    for t in moments:
        a = round(t * RATE)
        sound[a:a + RATE // 4] += noise(.25, seed=9) * 4 * np.exp(-np.arange(RATE // 4) / RATE / .05)
    got, said, good = film(to(sound, 0)), [], True
    for name, some in HALVES.items():
        light = got[:, some].mean(axis=1)
        rise = light[4:] - light[:-4]
        top = [rise[round(t * 60) - 4:round(t * 60) + 5].max() for t in moments]
        limit, found = .4 * float(np.median(top)), []
        for i in np.flatnonzero(rise[150:] > limit) + 150:
            if not found or i - found[-1] > 12:
                found.append(int(i))
        hit = sum(any(-.08 <= i / 60 - t <= .1 for i in found) for t in moments)
        none = sum(all(not -.08 <= i / 60 - t <= .1 for t in moments) for i in found)
        good, said = good and hit == len(moments) and none <= 2 and limit > .004, [*said, f"{name} {hit} of {len(moments)}, {none} for nothing"]
    check("clicks", good, "; ".join(said))


def still():
    s = np.arange(12 * RATE) / RATE
    got = film(to(sum(.05 * np.sin(2 * np.pi * f * s + n) for n, f in enumerate((82., 330., 988., 3100.))), 0))[120:, BACK]
    most, lit = float(np.abs(got[60:] - got[:-60]).max()), float(got[-60:].max(axis=1).mean())
    check("still", most <= .03 and lit >= .1, f"changes by {most:.3f} at most, and its brightest place has {lit:.2f}")


def loud():
    one = made.song(110, 3, 4)[0][:3 * RATE]
    got = film(np.concatenate([one * 10 ** (-db / 20) for db in (0, 18, 12, 6, 0)]).astype(np.float32))[:, ROUND]
    lit = [float((got[(3 + 3 * i) * 60 + 90:(6 + 3 * i) * 60] > .02).mean()) for i in range(4)]
    check("loud", lit == sorted(lit) and lit[-1] > lit[0] + .15, f"lit at -18, -12, -6 and 0 dB {[round(v, 2) for v in lit]}")


def rises(values):
    return np.maximum(values[3:] - values[:-3], 0).sum(axis=1)


def song():
    """The sound is described here by a calculation of its own, not by the app's ear."""
    songs = [made.song(tempo, 14, seed, style=style)[0].astype(np.float32)[:14 * RATE] for tempo, seed, style in ((95, 1, "rock"), (112, 2, "broken"), (124, 3, "house"), (140, 4, "rock"), (104, 5, "broken"))]
    window, edges, at = np.hanning(2048), (40, 120, 250, 500, 1000, 2000, 4000, 8000, 16000), np.fft.rfftfreq(2048, 1 / RATE)
    heard, seen = [], {name: [] for name in HALVES}
    for one in songs:
        mono = np.concatenate([np.zeros(1248), one.mean(axis=1)])
        power = np.abs(np.fft.rfft(np.stack([mono[i:i + 2048] for i in range(0, len(mono) - 2048, 800)]) * window)) ** 2
        ranges = 10 * np.log10(np.stack([power[:, (at >= a) & (at < b)].sum(axis=1) for a, b in zip(edges, edges[1:])], 1) + 1e-3)
        ranges = np.maximum(ranges, ranges.max(axis=0) - 45)
        heard.append(rises(ranges / ranges.std(axis=0)))
        got = np.sqrt(film(one))
        for name, some in HALVES.items():
            seen[name].append(rises(got[:, some][:, :len(some) // 4 * 4].reshape(len(got), -1, 4).mean(axis=2)))

    def told(lights, shift=0):
        right = []
        for i in range(len(songs)):
            for a in range(180, 600, 105):
                fits = [max(np.corrcoef(one[a:a + 240], lights[(i + shift) % len(songs)][a + late:a + late + 240])[0, 1] for late in range(0, 12, 2)) for one in heard]
                right.append(int(np.argmax(fits)) == i)
        return float(np.mean(right))
    found = {name: (told(lights), told(lights, 1)) for name, lights in seen.items()}
    check("song", all(a >= .8 and b <= .4 for a, b in found.values()), "; ".join(f"{name} {a:.0%}, by the light of another song {b:.0%}" for name, (a, b) in found.items()))


def ends():
    got = film(np.concatenate([made.song(110, 6, 4)[0][:6 * RATE], np.zeros((RATE, 2))]).astype(np.float32))[:, BACK].mean(axis=1)
    before, after = float(got[240:360].mean()), float(got[390:].mean())
    check("ends", after <= .1 * before, f"{before:.3f}, half a second after the end {after:.3f}")


def beat():
    from v4.engine import music
    count, late = len(BACK), .1
    one = mirror.Show(shows.Stage(["strip"] * count, ["ring"] * count, spots[BACK], np.full(count, late), 1600., 800.))
    one.tell({**score_.SAYS}, base.COLORS, 1.)
    samples, true = made.song(112, 24, 3, style="house")
    ear, samples, light = music.Listener(RATE, 2), samples.astype(np.float32), []
    for i in range(24 * 60):
        one.music(native.Music.from_buffer_copy(ear.hear(samples[i * 800:(i + 1) * 800])))
        light.append(halo_.pictures.linear(one.colors(1000 + i / 60, False)[:, :3])[UP[:count] < .3].mean())
    light, off, deep = np.array(light), [], []
    for t in [t for t in true["kick"] if 18 < t < 23]:
        a = round((t - late) * 60)                  # what is seen at t was sent so much earlier
        off.append((int(np.argmax(np.diff(light[a - 12:a + 14]))) - 12) / 60)
        deep.append(light[a:a + 32].min() / light[a:a + 32].max())
    check("beat", abs(np.median(off)) <= .05 and np.median(deep) <= .5, f"falls to {np.median(deep):.0%} of its brightest between two; seen {1000 * np.median(off):+.0f} ms from the kick, of {len(off)} from {1000 * min(off):+.0f} to {1000 * max(off):+.0f}")


PARTS = {"pitch": pitch, "sides": sides, "clicks": clicks, "still": still, "loud": loud, "song": song, "ends": ends, "beat": beat,
         "flashes": score_.flashes, "joins": score_.joins, "quiet": score_.quiet, "cost": score_.cost}


def run(name):
    halo_.bad.clear()
    PARTS[name]()
    return list(halo_.bad)


if __name__ == "__main__":
    wanted = sys.argv[1:] or list(PARTS)
    with multiprocessing.get_context("spawn").Pool(4) as pool:
        failed = sum(pool.map(run, [name for name in wanted if name != "cost"], chunksize=1), [])
    failed += run("cost") if "cost" in wanted else []   # alone, or the others count
    print("FAILED: " + ", ".join(failed) if failed else "all passed")
    sys.exit(bool(failed))
