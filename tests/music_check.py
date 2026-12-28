#!/usr/bin/env python3
"""Checks what the app hears in music (engine/music.py), on sounds made here whose drums, tempo, notes and sides are known. No sound device is opened.
What must hold, written down before the first run:

  drums     of kick, snare and hat at least 90 % found and 90 % of what is found is there, within 50 ms, over songs with other drums, bass and chords.
            A hat at the same moment as a snare may be missed. At most 1 % struck once and counted twice. Better than a plain threshold on the energy of the range
  tempo     70, 95, 120, 128, 140 and 174 a minute within 2 % from the 8th second on, not the half or the double; also with swing and hats
            twice as fast. After a change of tempo within 2 % again in 8 s
  beat      the beat falls within 20 ms of the true one in the middle, and within 45 ms for 95 of 100
  sure      over .6 with drums; under .3 for noise, sound with the rhythm of speech, a held chord and silence
  notes     the three strongest are those of the chord, for C, Am, F and G, in tune and 30 cents out of tune up and down
  sides     only left is -1, only right 1, both 0; the same sound on both is not wide, two sounds of their own are
  loudness  a sine of 997 Hz at full scale on one side is -3.01 LKFS, as ITU-R BS.1770 says, within .1
  drop      once, within .3 s, when bass and drums come back after 8 s without; never in a song that goes on, nor when one starts
  any       every value finite and in its range for silence, full scale, samples that are no numbers, 1 to 8 channels, 44.1 to 192 kHz
  delay     from the first sample of a drum to its count, sound coming in parts of 10 ms: 20 ms in the middle, 40 ms at worst
  bands     the 110 levels of inputs.Analyzer are what they were in version 0.1.0, within a hundredth
  cost      all analysis takes less than 3 % of one core at 48 kHz

    python tests/music_check.py [part ...]
"""
import math
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # as v4/__init__.py does
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from v4.engine import music  # noqa: E402

RATE, PART = 48000, 480
CHORDS = {"C": (0, 4, 7), "Am": (9, 0, 4), "F": (5, 9, 0), "G": (7, 11, 2)}
SEEDS = range(1, 7)
failed = []


def check(name, good, text):
    print(f"{'PASS' if good else 'FAIL'}  {name}: {text}", flush=True)
    if not good:
        failed.append(name)


# ---- a small drum machine ----

def passed_noise(dice, count, low):
    """Noise above `low` Hz."""
    z = np.fft.rfft(dice.standard_normal(count))
    f = np.fft.rfftfreq(count, 1 / RATE)
    return np.fft.irfft(z / np.sqrt(1 + (low / np.maximum(f, 1)) ** 8), count)


def kit(dice):
    """One sound each of kick, snare and hat, unlike those of the next kit."""
    t = np.arange(round(.6 * RATE)) / RATE
    base, sweep, decay = dice.uniform(44, 62), dice.uniform(60, 180), dice.uniform(.07, .22)
    kick = np.sin(2 * np.pi * (base * t + sweep * .02 * (1 - np.exp(-t / .02)))) * np.exp(-t / decay)
    kick += dice.uniform(.05, .4) * passed_noise(dice, len(t), 1500) * np.exp(-t / .003)
    tone = dice.uniform(160, 230)
    snare = .5 * np.sin(2 * np.pi * tone * t) * np.exp(-t / .06) + .35 * np.sin(2 * np.pi * tone * 1.6 * t) * np.exp(-t / .04)
    snare += dice.uniform(.35, .6) * passed_noise(dice, len(t), 1200) * np.exp(-t / dice.uniform(.05, .12))
    hat = .4 * passed_noise(dice, len(t), dice.uniform(6000, 9000)) * np.exp(-t / dice.uniform(.015, .06))
    ramp = np.minimum(1, t / .0005) * np.minimum(1, (t[-1] - t) / .02)
    return {"kick": kick * ramp, "snare": snare * ramp, "hat": hat * ramp}


def note(pitch, seconds, bright, attack=.004):
    """A tone with overtones, `pitch` in semitones above A 440."""
    t = np.arange(round(seconds * RATE)) / RATE
    f = 440 * 2 ** (pitch / 12)
    tone = sum(np.sin(2 * np.pi * f * h * t + h) / h / (1 + (f * h / bright) ** 2) for h in range(1, 13) if f * h < 16000)
    return tone * np.minimum(1, t / attack) * np.minimum(1, (t[-1] - t) / .02)


def song(tempo, seconds, seed, hats=2, swing=.5, style=None, quiet=None):
    """(samples of two channels, {"kick", "snare", "hat", "beat": when each falls}). `tempo` a number, or (one, another, when it changes). In `quiet`,
    (from, to) in seconds, there are only chords and hats. `swing`: where the second half of a beat starts."""
    dice = np.random.default_rng(seed)
    sounds, out = kit(dice), np.zeros((round((seconds + 1) * RATE), 2))
    style = style or ("house", "rock", "broken")[seed % 3]
    level = {"kick": .8, "snare": dice.uniform(.45, .8), "hat": dice.uniform(.15, .4), "bass": dice.uniform(.1, .22), "chord": dice.uniform(.03, .07)}
    kicks = {"house": (0, 1, 2, 3), "rock": (0, 1.5, 2), "broken": (0, 2.5)}[style]
    pan = {"kick": 0, "snare": dice.uniform(-.2, .2), "hat": dice.uniform(-.5, .5), "bass": 0}
    true, longer = {"kick": [], "snare": [], "hat": [], "beat": []}, dice.random() < .5

    def put(sound, when, loud, side=0.):
        at = round(when * RATE)
        part = sound[:max(0, len(out) - at)]
        out[at:at + len(part)] += part[:, None] * loud * np.array([math.cos((side + 1) * math.pi / 4), math.sin((side + 1) * math.pi / 4)]) * math.sqrt(2)

    def bent(place):  # a place in beats, with swing
        return math.floor(place) + (place % 1 * 2 * swing if place % 1 <= .5 else swing + (place % 1 - .5) * 2 * (1 - swing))

    now, beat = .05, 0
    while now < seconds:
        speed = tempo if not isinstance(tempo, tuple) else tempo[0] if now < tempo[2] else tempo[1]
        long, inside = 60 / speed, quiet and quiet[0] <= now < quiet[1]
        true["beat"].append(now)
        steps = [("hat", i / hats) for i in range(hats) if dice.random() < .8]
        if not inside:
            steps += [("kick", place - beat % 4) for place in kicks if 0 <= place - beat % 4 < 1] + [("snare", 0.)] * (beat % 2)
        for name, place in steps:
            when, soft = now + bent(place) * long, dice.uniform(.8, 1) * (.7 if name == "hat" and place % 1 else 1)
            put(sounds[name], when, level[name] * soft, pan[name])
            true[name].append(when)
        roots = list(CHORDS.values())[beat // 4 % 4]
        if not inside:
            for place in (0, .5) if longer else (.5,):
                put(note(roots[0] % 12 - 9 - 36 + 12 * (roots[0] < 4), .45 * long, 500), now + bent(place) * long, level["bass"])
        if beat % 4 == 0:
            for i, one in enumerate(roots):
                put(note(one - 9 - (12 if one > 6 else 0), 4 * long, 2500, attack=.03), now, level["chord"], (i - 1) * .6)
        now, beat = now + long, beat + 1
    out = np.tanh(1.1 * out[:round(seconds * RATE)])
    return (out * .9 / np.abs(out).max()).astype(np.float32), {k: np.array([v for v in found if v < seconds - .1]) for k, found in true.items()}


def speech(seconds, seed):
    """Something with the rhythm of speech: a buzzing voice whose pitch and color move, in syllables of uneven length, with hisses and pauses."""
    dice = np.random.default_rng(seed)
    out, now = np.zeros(round(seconds * RATE)), 0.
    while now < seconds - 1:
        long = dice.uniform(.09, .32)
        if dice.random() < .3:
            sound = .3 * passed_noise(dice, round(long * .5 * RATE), 4000)
        else:
            sound = note(dice.normal(-24, 2.5), long, dice.uniform(400, 2500), attack=.02)
        at = round(now * RATE)
        out[at:at + len(sound)] += sound * np.hanning(len(sound)) * dice.uniform(.3, 1)
        now += long + (dice.uniform(.2, .9) if dice.random() < .15 else dice.uniform(0, .05))
    return np.stack([out, out], 1).astype(np.float32) * .3


def listen(samples, rate=RATE, part=PART, keep=None):
    """[(seconds of sound given so far, the Music)], and the listener."""
    listener, found = music.Listener(rate, samples.shape[1]), []
    for at in range(0, len(samples) - part + 1, part):
        found.append(((at + part) / rate, listener.hear(samples[at:at + part])))
    return found, listener


# ---- drums ----

def struck(found, name):
    """When the count went up."""
    counts = [getattr(now, name + "s") for _, now in found]
    return np.array([when for (when, _), a, b in zip(found, [0, *counts], counts) for _ in range(b - a)])


def plain(samples, name):
    """The simple way: the energy of the range against its mean over the last second, as many music lights do it."""
    low, high = {"kick": (20, 150), "snare": (1000, 5000), "hat": (7000, 16000)}[name]
    size, energies, last, found = 1024, [], -1, []
    f = np.fft.rfftfreq(size, 1 / RATE)
    window = np.hanning(size)
    for end in range(size, len(samples), PART):
        z = np.fft.rfft(samples[end - size:end].mean(1) * window)
        energies.append(float((np.abs(z[(f >= low) & (f < high)]) ** 2).sum()))
        now = end / RATE
        if energies[-1] > 1.5 * np.mean(energies[-100:]) + 1e-6 and now - last > .1:
            found.append(now)
            last = now
    return np.array(found)


def matched(true, found, masked=()):
    """(hits, missed, false, counted twice, delays)."""
    free, delays = list(found), []
    missed = 0
    for when in true:
        near = [f for f in free if -.005 <= f - when <= .05]
        if near:
            free.remove(near[0])
            delays.append(near[0] - when)
        elif not any(abs(when - other) < .01 for other in masked):
            missed += 1
    twice = sum(any(0 <= f - when <= .1 for when in true) for f in free)
    return len(delays), missed, len(free), twice, delays


def scores(rows):
    hits, missed, wrong, twice = (sum(row[i] for row in rows) for i in range(4))
    return hits / max(1, hits + missed), hits / max(1, hits + wrong), twice / max(1, hits)


def songs(seeds, seconds=20):
    for seed in seeds:
        for tempo, hats, swing in ((95, 2, .64), (124, 2, .5), (140, 4, .5), (174, 2, .5)):
            yield song(tempo, seconds, 100 * seed + tempo, hats, swing)


def drums(seeds=SEEDS):
    rows = {(name, way): [] for name in ("kick", "snare", "hat") for way in ("ours", "plain")}
    for samples, true in songs(seeds):
        found, _ = listen(samples)
        for name in ("kick", "snare", "hat"):
            masked = true["snare"] if name == "hat" else ()
            start = 2.  # it learns how loud things are
            for way, times in (("ours", struck(found, name)), ("plain", plain(samples, name))):
                rows[name, way].append(matched(true[name][true[name] >= start], times[times >= start], masked))
    late = []
    for name in ("kick", "snare", "hat"):
        recall, precision, twice = scores(rows[name, "ours"])
        simple = scores(rows[name, "plain"])
        f, g = (2 * a * b / max(1e-9, a + b) for a, b in ((recall, precision), simple[:2]))
        late += [delay for row in rows[name, "ours"] for delay in row[4]]
        check("drums", min(recall, precision) >= .9 and twice <= .01 and f > g, f"{name}: found {recall:.1%}, right {precision:.1%}, twice {twice:.1%} "
              f"(plain threshold: found {simple[0]:.1%}, right {simple[1]:.1%}, twice {simple[2]:.1%})")
        delays = [delay for row in rows[name, "ours"] for delay in row[4]]
        print(f"      {name}: {np.median(delays) * 1000:.0f} ms in the middle, {np.quantile(delays, .95) * 1000:.0f} for 95 of 100, {max(delays) * 1000:.0f} at worst")
    check("delay", np.median(late) <= .02 and max(late) <= .04, f"{np.median(late) * 1000:.0f} ms in the middle, {max(late) * 1000:.0f} ms at worst")


# ---- beat ----

def tempos(seeds=SEEDS):
    errors = []
    for title, hats, swing in (("straight", 2, .5), ("swing", 2, .64), ("fast hats", 4, .5)):
        for tempo in (70, 95, 120, 128, 140, 174):
            said, good, first, sure = [], 0, [], []
            for seed in seeds:
                samples, true = song(tempo, 24, 1000 * seed + tempo, hats, swing)
                found, _ = listen(samples)
                late = [now.tempo for when, now in found if when >= 8]
                right = [abs(value / tempo - 1) <= .02 for value in late]
                good += all(right)
                said.append(float(np.median(late)))
                every = [abs(now.tempo / tempo - 1) <= .02 for _, now in found]
                first.append(next((when for (when, _), ok in zip(found, every) if ok), 99))
                sure.append(float(np.median([now.sure for when, now in found if when >= 8])))
                if np.mean(right) > .9:
                    errors += off(found, true["beat"], tempo)
            check("tempo", good == len(seeds) and min(sure) > .6, f"{tempo} {title}: {good} of {len(seeds)} songs right all the time from 8 s on, said {[round(v, 1) for v in said]}, "
                  f"first right after {max(first):.1f} s at worst, sure {min(sure):.2f} at least")
    check("beat", np.median(errors) <= .02 and np.quantile(errors, .95) <= .045,
          f"{np.median(errors) * 1000:.0f} ms off in the middle, {np.quantile(errors, .95) * 1000:.0f} ms for 95 of 100, where the tempo is right")
    for one, other in ((100, 130), (128, 90), (140, 125)):
        times = []
        for seed in seeds:
            samples, _ = song((one, other, 14.), 34, 2000 * seed + one, style="house")
            found, _ = listen(samples)
            wrong = [when for when, now in found if when > 14 and abs(now.tempo / other - 1) > .02]
            times.append(max(wrong, default=14) - 14)
        check("tempo", max(times) <= 8, f"from {one} to {other}: right after {np.median(times):.1f} s in the middle, {max(times):.1f} s at worst")


def off(found, beats, tempo):
    """How far each beat that is said lies from the true one, in seconds, from the 8th second on."""
    times, places = np.array([when for when, _ in found]), np.array([now.beat for _, now in found])
    errors = []
    for beat in beats[(beats > 8) & (beats < times[-1] - .1)]:
        i = np.searchsorted(times, beat)
        place = places[i] - (times[i] - beat) * tempo / 60
        errors.append(abs((place + .5) % 1 - .5) * 60 / tempo)
    return errors


def certain():
    dice = np.random.default_rng(5)
    count = 30 * RATE
    held = sum(note(pitch, 30, 3000) for pitch in (-9, -5, -2))
    for title, samples in (("noise", dice.standard_normal((count, 2)) * .2), ("speech", None), ("a held chord", np.stack([held, held], 1) * .1), ("silence", np.zeros((count, 2)))):
        most = 0
        for seed in range(6) if samples is None else (0,):
            found, _ = listen(speech(30, seed) if samples is None else samples.astype(np.float32))
            most = max(most, *(now.sure for when, now in found if when > 3))
        check("sure", most < .3, f"{title}: {most:.2f} at most")


# ---- notes, sides, loudness ----

def notes():
    for cents in (0, 30, -30):
        said, gaps = {}, []
        for name, chord in CHORDS.items():
            tone = sum(note(one - 9 - (12 if one > 6 else 0) + cents / 100, 4, 3000) for one in chord)
            found, _ = listen(np.stack([tone, tone], 1).astype(np.float32) * .1)
            chroma = np.array(found[-10][1].chroma)
            said[name] = sorted(chord) == sorted(np.argsort(chroma)[-3:])
            gaps.append(min(chroma[list(chord)]) - max(np.delete(chroma, list(chord))))
        check("notes", all(said.values()), f"{cents:+d} cents: {', '.join(name for name in said if said[name]) or 'none'} right, the chord's weakest note over all others by {min(gaps):.2f}")
    right = total = 0
    for seed in SEEDS:  # with drums and bass over them
        samples, true = song(110, 20, 3000 + seed)
        for when, now in listen(samples)[0]:
            beat = np.searchsorted(true["beat"], when) - 1
            if when > 4 and beat % 4 in (2, 3):
                total += 1
                right += sorted(np.argsort(now.chroma)[-3:]) == sorted(list(CHORDS.values())[beat // 4 % 4])
    print(f"      in whole songs, the second half of each bar: all three right {right / total:.0%} of the time")


def sides():
    t = np.arange(3 * RATE) / RATE
    dice = np.random.default_rng(9)
    tone, one, two = np.sin(2 * np.pi * 330 * t) * .3, dice.standard_normal(len(t)) * .1, dice.standard_normal(len(t)) * .1
    said = {}
    for title, left, right in (("left", tone, 0 * t), ("right", 0 * t, tone), ("both", tone, tone), ("own", one, two), ("against", tone, -tone)):
        now = listen(np.stack([left, right], 1).astype(np.float32))[0][-1][1]
        said[title] = now.side, now.wide, max(now.left), max(now.right)
    check("sides", abs(said["left"][0] + 1) < .02 and abs(said["right"][0] - 1) < .02 and abs(said["both"][0]) < .02 and abs(said["own"][0]) < .1,
          f"side: only left {said['left'][0]:.2f}, only right {said['right'][0]:.2f}, both {said['both'][0]:.2f}")
    check("sides", said["both"][1] < .05 and said["own"][1] > .8 and said["against"][1] > .8 and said["left"][3] == 0 == said["right"][2],
          f"wide: the same {said['both'][1]:.2f}, two of their own {said['own'][1]:.2f}, against each other {said['against'][1]:.2f}")


def loudness():
    t = np.arange(3 * RATE) / RATE
    _, listener = listen(np.stack([np.sin(2 * np.pi * 997 * t), 0 * t], 1).astype(np.float32))
    check("loudness", abs(listener.loudness + 3.01) <= .1, f"{listener.loudness:.2f} LKFS for the sine of BS.1770, -3.01 is right")


def drops():
    good, false, late = 0, 0, []
    for seed in SEEDS:
        samples, true = song(126, 40, 4000 + seed, quiet=(16, 24))
        back = true["kick"][true["kick"] >= 23.9][0]
        found, _ = listen(samples)
        jumps = [when for (when, now), (_, before) in zip(found[1:], found) if now.drop > before.drop + .3]
        hit = [when for when in jumps if 0 <= when - back <= .3]
        good, false = good + bool(hit), false + len(jumps) - bool(hit)
        late += [hit[0] - back] if hit else []
    check("drop", good == len(SEEDS) and not false, f"{good} of {len(SEEDS)} found, {np.max(late or [9]) * 1000:.0f} ms late at worst, {false} where there is none")


# ---- everything else ----

def sane(now):
    plain = [getattr(now, name) for name in ("level", "energy", "bass", "middle", "treble", "kick", "snare", "hat", "beat", "bar", "sure", "bright", "rough", "wide", "drop")]
    plain += [*now.chroma, *now.left, *now.right]
    return all(0 <= value <= 1 for value in plain) and all(-1 <= value <= 1 for value in (now.side, *now.wave)) and 0 <= now.tempo < 1000


def anything():
    dice = np.random.default_rng(3)
    bad, runs = [], 0
    for rate in (44100, 48000, 96000, 192000):
        for channels in (1, 2, 3, 6, 8):
            count = rate // 2
            loud = np.sign(dice.standard_normal((count, channels)))
            broken = dice.standard_normal((count, channels))
            broken[dice.random((count, channels)) < .01] = np.nan
            broken[dice.random((count, channels)) < .01] = np.inf
            broken[dice.random((count, channels)) < .01] = -np.inf
            broken[dice.random((count, channels)) < .01] = 3e38
            mixed = np.concatenate([0 * loud, loud, broken, np.full_like(loud, np.nan), 0 * loud, 1e-7 * loud, loud]).astype(np.float32)
            listener, at = music.Listener(rate, channels), 0
            while at < len(mixed):
                part = int(dice.integers(0, rate // 20))
                with np.errstate(all="raise", under="ignore"):
                    now = listener.hear(mixed[at:at + part])
                at += part
                runs += 1
                if not sane(now):
                    bad.append((rate, channels, at / rate))
            if channels == 1 and abs(now.side) > .01:
                bad.append(("side", rate, now.side))
    check("any", not bad, f"{runs} parts of any length" + (f", wrong at {bad[:5]}" if bad else ", all finite and in range"))
    for rate in (44100, 96000, 192000):  # the same song at another rate
        samples, true = song(120, 16, 77)
        t = np.arange(round(16 * rate) - rate // 100) / rate
        other = np.stack([np.interp(t, np.arange(len(samples)) / RATE, samples[:, i]) for i in (0, 1)], 1).astype(np.float32)
        found, _ = listen(other, rate, rate // 100)
        hits, missed, *_ = matched(true["kick"][2:], struck(found, "kick"))
        check("any", missed <= 1 and abs(found[-1][1].tempo / 120 - 1) < .02, f"{rate} Hz: {hits} kicks found, {missed} missed, tempo {found[-1][1].tempo:.1f}")


def bands():
    from v4.engine.inputs import Analyzer
    dice, worst, notes_off = np.random.default_rng(8), 0, 0
    for rate in (44100, 48000, 96000, 192000):
        new, t = Analyzer(rate), np.arange(8192 * max(1, round(rate / 48000))) / rate
        for turn in range(30):
            samples = 10 ** dice.uniform(-4, 0) * np.stack([sum(a * np.sin(2 * np.pi * f * t + p) for a, f, p in zip(dice.random(6), 10 ** dice.uniform(1.3, 4.3, 6), dice.random(6))) for _ in (0, 1)], 1)
            samples = (samples + 10 ** dice.uniform(-6, -1) * dice.standard_normal(samples.shape)).astype(np.float32)
            new.env[:] = 0
            levels, peak = new.analyze(samples)
            want, note_ = first_bands(rate, samples)
            worst = max(worst, np.abs(levels - want).max())
            notes_off = max(notes_off, abs(peak - note_) / max(1, note_))
    check("bands", worst <= .01 and notes_off <= .001, f"levels within {worst:.4f}, the strongest note within {notes_off:.3%}")


def first_bands(rate, samples):
    """inputs.Analyzer as version 0.1.0 had it, without its release."""
    size = 8192 * max(1, round(rate / 48000))
    edges = np.geomspace(30, min(20000, rate * .48), 111)
    centers = np.sqrt(edges[:-1] * edges[1:])
    peaks, top = np.zeros(110), (0., 0.)
    for w, lo, hi in zip([np.hanning(size // div) for div in (1, 2, 8)], (0, 180, 1200), (180, 1200, 22000)):
        n = len(w)
        padded = n * (4 if lo == 0 else 2)
        a = np.sqrt(np.mean(np.abs(np.fft.rfft(samples[-n:] * w[:, None], n=padded, axis=0)) ** 2, axis=1)) * 2 / w.sum()
        f = np.fft.rfftfreq(padded, 1 / rate)
        mask = (centers >= lo) & (centers < hi)
        peaks[mask] = np.interp(centers[mask], f, a)
        idx = np.searchsorted(edges, f) - 1
        keep = (f >= max(lo, 30)) & (f < min(hi, edges[-1])) & (idx >= 0) & (idx < 110)
        np.maximum.at(peaks, idx[keep], a[keep])
        if keep.any():
            k = np.argmax(np.where(keep, a, 0))
            if a[k] > top[0] and 0 < k < len(a) - 1:
                l, m, r = np.log(a[k - 1:k + 2] + 1e-14)
                top = (a[k], (k + np.clip(.5 * (l - r) / (l - 2 * m + r + 1e-14), -.5, .5)) * rate / padded)
    tilt = 4.5 * np.log2(np.maximum(centers, 200) / 200)
    return np.clip((20 * np.log10(peaks + 1e-10) + 68 + tilt) / 68, 0, 1), float(top[1]) if top[0] > .0004 else 0.


def cost():
    from v4.engine.inputs import Analyzer
    samples, _ = song(128, 20, 31)
    shares = {"music": [], "bands": []}
    for _ in range(3):
        listener, analyzer = music.Listener(RATE, 2), Analyzer(RATE)
        spent = {"music": 0., "bands": 0.}
        for at in range(0, len(samples), PART):
            part = samples[at:at + PART]
            start = time.process_time()
            listener.hear(part)
            middle = time.process_time()
            analyzer.bands(listener)
            spent["music"] += middle - start
            spent["bands"] += time.process_time() - middle
        for name in shares:
            shares[name].append(spent[name] / 20)
    total = min(a + b for a, b in zip(*shares.values()))
    check("cost", total < .03, f"{total:.1%} of one core, of it {min(shares['music']):.1%} for music and {min(shares['bands']):.1%} for the 110 bands")


PARTS = {"drums": drums, "tempo": tempos, "sure": certain, "notes": notes, "sides": sides, "loudness": loudness, "drop": drops, "any": anything, "bands": bands, "cost": cost}

if __name__ == "__main__":
    for part in sys.argv[1:] or PARTS:
        PARTS[part]()
    sys.exit(bool(failed))
