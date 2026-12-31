#!/usr/bin/env python3
"""Living Score (v4/engine/score.py): one piece of light over wall, strips and keyboard, written by the music. On the made-up desk of v4/window/kinds.py, heard by the app's own ear from sounds made
here. No sound is opened. About 40 seconds.

    python3 tests/score_check.py [part ...]

Pass criteria, written before the pattern was built. Light is what is sent, as linear light, 1 for all it can give:
  tune      a scale of ten notes from A3 up, half a second each: where each new note stands on the ring behind the monitor goes up with its pitch, rank correlation over .8, and so does its place on the
            keyboard from left to right. Known answer: the notes that were made
  strikes   a kick and a snare look different: how much light each adds to each place of the ring, correlation under .5. The kick reaches the strip round the desk, and there later the farther it is
  roles     a made-up song: the brightness of ring, strip and keyboard over time, correlation at the best delay under .8 for each two of them. Today's others have up to .89 on real music
  parts     a made-up song in the parts A B A C A, 16 s each: every change is heard within 6.5 s, no other part is, the look of A comes back and B and C have other ones. Then the ring has other
            colors: the mean hue of its light differs by more between A and B than between A and A
  long      one part of 70 s: its notes begin to move another way at least once, and its colors stay
  loud      the same music 15 dB weaker for 12 s: the ring has at most .7 of its light, and gets it back
  flashes   at 95, 124, 140 and 174 a minute the flash limiter of the engine never steps in at the usual brightness, and at full brightness there are at most 3 flashes a second
  joins     "The monitor alone" covers no other light, "The other strips too" the strip and not the keyboard, "The whole desk" all of them
  quiet     silence: some light stays, the same bytes after 12 s. Values that are no numbers give colors from 0 to 1, also on a desk without a ring, without keys, and with one lamp
  cost      at most 2 % of a computer with four cores, 1.33 ms a picture at 60 a second
"""
import math
import multiprocessing
import sys
import time

import halo_check as halo_
import numpy as np
import spatial_check as base
from halo_check import BACK, KEYS, RATE, ROUND, UP, check, kinds, made, music, native, shows, spots
from spatial_check import chord, drums, to, tone

from v4.core import pictures
from v4.engine import score

SAYS = {**base.SAYS, "joins": 2, "speed": 1800.}


def film(sound, raw=False, **layer):
    return halo_.film(sound, raw=raw, pattern="score", **layer)


def ranks(a):
    return np.argsort(np.argsort(a))


def tune():
    notes = [57, 59, 60, 62, 64, 65, 67, 69, 71, 72]       # A3 to C5
    one = np.concatenate([tone(440 * 2 ** ((n - 69) / 12), .5, .3) * np.minimum(1, np.minimum(np.arange(RATE // 2), np.arange(RATE // 2)[::-1]) / 300) for n in notes])
    got = film(to(np.concatenate([np.zeros(RATE), one]), 0), struck=0., held=0.)
    high, along = [], []
    for i in range(len(notes)):
        new = np.maximum(got[60 + 30 * i + 14] - got[60 + 30 * i - 1], 0)
        high.append(float(np.average(UP[: len(BACK)], weights=new[BACK] ** 2 + 1e-12)))
        along.append(float(np.average(spots[KEYS, 0], weights=new[KEYS] ** 2 + 1e-12)))
    a, b = (float(np.corrcoef(np.arange(len(notes)), ranks(v))[0, 1]) for v in (high, along))
    check("tune", a > .8 and b > .8, f"height with pitch {a:.2f}, along the keys {b:.2f}; heights {[round(v, 2) for v in high]}")


def strikes():
    got = film(to(drums(6., 1.), 0), struck=1.)
    adds = [np.mean([np.maximum(got[s * 60 + 3:s * 60 + 9].max(axis=0) - got[s * 60 - 2], 0) for s in some], axis=0) for some in ((2, 4), (3, 5))]
    strip = np.mean([got[s * 60:s * 60 + 45][:, ROUND].max(axis=0) - got[s * 60 - 2][ROUND] for s in (2, 4)])    # to its ends the light takes .46 s
    alike = float(np.corrcoef(adds[0][BACK], adds[1][BACK])[0, 1])
    far = np.abs(spots[ROUND, 0])
    behind = spots[ROUND, 1] <= -399
    came = got[120:165][:, ROUND].argmax(axis=0)
    near, away = came[behind & (far < 300)].mean() / 60, came[behind & (far > 600)].mean() / 60
    check("strikes", alike < .5 and strip > .02 and near < away, f"kick and snare alike {alike:.2f}; the kick adds {strip:.3f} to the strip, the strip after {1000 * near:.0f} and {1000 * away:.0f} ms")


def roles():
    got = film(made.song(110, 12, 4)[0].astype(np.float32))[120:]
    lines, said = {name: got[:, some].mean(axis=1) for name, some in (("ring", BACK), ("strip", ROUND), ("keys", KEYS))}, {}
    for a, b in (("ring", "strip"), ("ring", "keys"), ("strip", "keys")):
        said[f"{a} and {b}"] = max(float(np.corrcoef(lines[a][:len(got) - k], lines[b][k:])[0, 1]) for k in range(0, 40, 2))
    check("roles", max(said.values()) < .8, ", ".join(f"{name} {v:.2f}" for name, v in said.items()))


def part(chords, pace, voice, beat, seconds, loud, seed):
    """A made-up part of a song: chords broken into notes, with drums if `beat`."""
    rng, total, step = np.random.default_rng(seed), int(seconds * RATE), 60 / pace
    out = np.zeros(total)
    for i in range(int(seconds / step)):
        a = int(i * step * RATE)
        s = np.arange(min(int(step * RATE), total - a)) / RATE
        keys = chords[(i // 4) % len(chords)]
        sound = lambda k: sum(v * np.sin(2 * np.pi * 65.4 * 2 ** (k / 12) * (n + 1) * s) for n, v in enumerate(voice))  # noqa: E731, B023
        one = sum(.10 * sound(k) for k in keys) * np.exp(-s * 1.2) + .16 * sound(keys[i % len(keys)] + 12) * np.exp(-s * 3)
        if beat:
            one = one + .5 * np.sin(2 * np.pi * (50 * s + 4 * (1 - np.exp(-s * 30)))) * np.exp(-s * 12) + (i % 2) * .22 * rng.standard_normal(len(s)) * np.exp(-s * 18)
        out[a:a + len(s)] += loud * one
    return out


A = [(24, 28, 31), (21, 24, 28), (17, 21, 24), (19, 23, 26)], 112, (1, .5, .3), True


def watched(sound, fps=30):
    """(pictures of the ring, [(second, part, look), ...] of what changed)."""
    ear, small, seen, show, found, out = music.Listener(RATE, 2), kinds.Small([{"pattern": "score"}]), halo_.light.test_screen(300), None, [], []
    for i in range(len(sound) * fps // RATE):
        got = small.lights(1000 + i / fps, seen, native.Music.from_buffer_copy(ear.hear(sound[i * RATE // fps:(i + 1) * RATE // fps])))
        out.append(got[kinds.BACK.id])
        show = show or next(iter(small.engine._made.values()))[1]
        if not found or found[-1][3] != show.changed:
            found.append((i / fps, show.form.part, show.scene, show.changed))     # another part, or after long in one its notes begin to move another way
    return pictures.linear(np.array(out)), found


def parts():
    b, c = ([(14, 18, 21), (16, 20, 23)], 112, (1, .1, .6, .4, .3), False), ([(22, 25, 29), (20, 24, 27)], 112, (1, .9, .8, .7, .6), True)
    got, found = watched(to(np.concatenate([part(*A, 16, .8, 1), part(*b, 16, .35, 2), part(*A, 16, .8, 3), part(*c, 16, 1., 4), part(*A, 16, .8, 5)]), 0))
    found = found[:1] + [new for old, new in zip(found, found[1:]) if new[1] != old[1]]     # without those of long()
    at, names = [t for t, *_ in found[1:]], [p for _, p, *_ in found]
    heard = len(at) == 4 and all(0 <= t - want <= 6.5 for t, want in zip(at, (16, 32, 48, 64)))
    looks = [look for _, _, look, _ in found]
    hue = [got[30 * s:30 * (s + 7)].sum(axis=(0, 1)) / got[30 * s:30 * (s + 7)].sum() for s in (8, 24, 40, 56, 72)]
    same, other = np.linalg.norm(hue[0] - hue[2]), min(np.linalg.norm(hue[0] - hue[1]), np.linalg.norm(hue[2] - hue[1]))
    check("parts", heard and names[0] == names[2] == names[4] and len(set(names)) == 3 and looks[0] == looks[2] == looks[4] and len(set(looks)) == 3 and other > same,
          f"heard at {[round(t, 1) for t in at]} s, parts {names}; color of A and A {same:.3f} apart, A and B {other:.3f}")


def long():
    _, found = watched(to(part(*A, 70, .8, 1), 0))
    check("long", len(found) > 1 and len({look[0] for _, _, look, _ in found}) > 1 and len({look[1] for _, _, look, _ in found}) == 1, f"{[(round(t), look) for t, _, look, _ in found]}")


def loud():
    one = part(*A, 12, .8, 1)
    got = film(to(np.concatenate([one, one * 10 ** (-15 / 20), one]), 0))[:, BACK].mean(axis=1)
    a, b, c = (float(got[s * 60:(s + 7) * 60].mean()) for s in (4, 16, 28))
    check("loud", b <= .7 * a and c >= .8 * a, f"{a:.3f}, weak {b:.3f}, again {c:.3f}")


def flashes():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("engine_check", Path(__file__).parent / "native/engine_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    said, most = {}, 0
    for tempo in (95, 124, 140, 174):
        sound = made.song(tempo, 9, tempo, 4 if tempo == 140 else 2)[0].astype(np.float32)
        film(sound)
        if halo_.film.calmed:
            said[tempo] = f"{len(halo_.film.calmed)} pictures from {halo_.film.calmed[0]:.1f} s"
        got = film(sound, raw=True, light=1.)
        most = max(most, *(max(module.flashes(got[:, some], 60)) for some in (BACK, ROUND, KEYS)))
    check("flashes", not said and most <= 3, f"stepped in: {said or 'never'}; at full brightness at most {most} a second")


def joins():
    got, ids = [], halo_.ids
    for n in range(3):
        one = score.Show(shows.Stage(["keyboard" if i == kinds.KEYS.id else "strip" for i in ids], list(ids), spots, np.zeros(len(ids)), 1600., 800.))
        one.tell({**SAYS, "joins": n}, base.COLORS, 1.)
        there = one.colors(1000., False)[:, 3]
        got.append([float(there[some].mean()) for some in (BACK, ROUND, KEYS)])
    check("joins", got == [[1, 0, 0], [1, 1, 0], [1, 1, 1]], f"ring, strip and keyboard: {got}")


def quiet():
    odd = native.Music(level=math.nan, energy=1e9, wide=math.inf, tempo=math.nan, beat=math.inf, sure=-5, kick=math.nan, bass=math.nan, kicks=2 ** 31, chroma=(math.nan,) * 12, key=(math.nan,) * 61, left=(1e30,) * 24,
                       right=(math.nan,) * 24)
    fine, still, least = True, True, 1.
    for where in (shows.Stage(["strip"] * len(BACK), ["a"] * len(BACK), spots[BACK], np.zeros(len(BACK)), 1600., 800.), base.stage(base.line(), ["a"] * 90),
                  shows.Stage(["other"], ["lamp"], np.array([(1500., -1500., 1500.)]), np.zeros(1), 1600., 800.)):
        one, out = score.Show(where), []
        one.tell(SAYS, base.COLORS, 1.)
        base.play(one, to(chord(1.) + drums(1.), 0))
        for i in range(800):
            one.music(native.Music())
            out.append((one.colors(1010 + i / 60, False) * 255).round())
        still, least = still and all(np.array_equal(out[720], later) for later in out[720:]), min(least, out[-1][:, :3].max())
        for i in range(60):
            odd.kicks, odd.level = odd.kicks + 1, math.nan if i < 30 else 1.
            odd.presses[i % 61] += 1
            one.music(odd)
            got = one.colors(1030 + i / 60, False)
            fine = fine and np.isfinite(got).all() and got.min() >= 0 and got.max() <= 1
    check("quiet", still and fine and least > 0, f"still {still}, some light {least > 0}, nasty values {'fine' if fine else 'NOT fine'}")


def cost():
    ids = halo_.ids
    one, spent = score.Show(shows.Stage(["keyboard" if i == kinds.KEYS.id else "strip" for i in ids], list(ids), spots, np.zeros(len(ids)), 1600., 800.)), []
    one.tell(SAYS, base.COLORS, 1.)
    ear, sound = music.Listener(RATE, 2), made.song(124, 9, 4)[0].astype(np.float32)
    for i in range(len(sound) // 800):
        one.music(native.Music.from_buffer_copy(ear.hear(sound[i * 800:(i + 1) * 800])))
        begun = time.perf_counter()
        one.colors(1000 + i / 60, False)
        spent.append(time.perf_counter() - begun)
    check("cost", np.median(spent) <= .00133, f"{1000 * np.median(spent):.2f} ms for {len(ids)} lights, {1000 * np.quantile(spent, .99):.2f} at the most")


PARTS = {"tune": tune, "strikes": strikes, "roles": roles, "parts": parts, "long": long, "loud": loud, "flashes": flashes, "joins": joins, "quiet": quiet, "cost": cost}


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
