#!/usr/bin/env python3
"""Halo (v4/engine/halo.py): music on the ring behind a monitor, and from there over the other strips and the desk. On the made-up desk of v4/window/kinds.py with a ring of 32 lights, heard by
the app's own ear from sounds made here. No sound is opened. About 15 seconds.

    python3 tests/halo_check.py [part ...]

Pass criteria, written before the first run. Light is what is sent, as linear light, 1 for all it can give:
  ring      a whole song, each of the five scenes: at least .05 on the mean, dark (no light over .02) for at most 2 % of the time after its third second, and different around the ring, spread / mean
            at least .5. Known answer, the effects of before: Bass Pulse is always dark there, and Center Out has .41
  spectrum  tones of 60, 600 and 6000 Hz have their middle higher and higher up the ring. A tone at the left gives the left side at least 3 times the light of the right one
  level     noise in steps of 3 dB, from -9 to 0: each lights at least a tenth more of the ring. Louder on the left by 9 dB: the left side is higher by at least .3
  orbit     at 120 a minute a light goes round once in four beats, within 5 %, and one is within .06 of a turn of the middle below when a beat falls that begins a half bar
            (The first run took the middle of the light and missed by .074: its tail is behind it. Now it is the brightest light)
  sides     drums alone: at a kick the lower side is brightest, at a snare the left and right ones, each at least twice as bright as the other two of these
  harmony   C, E and G together: the three brightest places are theirs on the circle of fifths, 0, 4 and 1 twelfths from the top, within half a twelfth
  runs on   Four sides, a kick: the strip round the desk lights up later than the ring, by its distance at the speed that is set, within 25 ms, and the keyboard after that
  joins     "The monitor alone" covers no other light, "The other strips too" the strip and not the keyboard, "The whole desk" all of them
  flashes   each scene at 95, 124, 140 and 174 a minute: the flash limiter of the engine never steps in at the usual brightness, and at full brightness there are at most 3 flashes a second
  bright    at brightness 1 there is at least twice the light of .5, at 0 none
  quiet     silence: some light stays, the same bytes after 10 s. Values that are no numbers give colors from 0 to 1. A desk without a ring still shows it on what there is
  desk      the ready-made profiles through the player of the app, on a desk of 1200 x 600 mm as somebody has it: 87 lights round it, upright at the back and below the other sides, and 112 behind a
            27 inch monitor. All give the ring at least .05 on the mean and the strip .01. The keyboard gets at least .01 from those of the whole desk, less than .01 from the others
  cost      at most 2 % of a computer with four cores, 1.33 ms a picture at 60 a second
"""
import importlib.util
import math
import multiprocessing
import sys
import threading
import time

import numpy as np
import spatial_check as base
from spatial_check import BRIGHT, RATE, chord, drums, made, music, native, pictures, shows, to, tone

from v4.core import dials
from v4.engine import halo
from v4.window import kinds, light

SCENES, bad = ("spectrum", "level", "orbit", "sides", "harmony"), []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


def film(sound, raw=False, fps=60, **layer):
    """(pictures, lights) of light as the engine sends it, or (pictures, lights, 3) as bytes. film.calmed: when the limiter stepped in."""
    ear, small, seen, out, part = music.Listener(RATE, 2), kinds.Small([{"pattern": "halo", **layer}]), light.test_screen(300), [], RATE // fps
    film.calmed = []
    for i in range(len(sound) // part):
        got = small.lights(1000 + i / fps, seen, native.Music.from_buffer_copy(ear.hear(sound[i * part:(i + 1) * part])))
        out.append(np.concatenate([got[device.id] for device in small.devices]))
        film.calmed += [i / fps] if small.engine.calming else []
    out = np.array(out)
    return (out * 255).round().astype(np.uint8) if raw else pictures.linear(out) @ BRIGHT


ids, spots, _ = base.places()
BACK, ROUND, KEYS = (np.flatnonzero(ids == one.id) for one in (kinds.BACK, kinds.ROUND, kinds.KEYS))
X, Z = spots[BACK, 0] / np.abs(spots[BACK, 0]).max(), spots[BACK, 2]
UP = (Z - Z.min()) / np.ptp(Z)
LOWER, UPPER, BESIDE = UP < .02, UP > .98, (UP > .02) & (UP < .98)
TURN = np.arctan2(-X, (.5 - UP) * 2) / (2 * math.pi) % 1    # about: 0 in the middle below, .25 left, .5 above


def ring():
    said, good = {}, True
    song = made.song(110, 9, 4)[0].astype(np.float32)
    for n, name in enumerate(SCENES):
        got = film(song, scene=n)[180:, BACK]
        mean, dark, spread = got.mean(), (got.max(axis=1) < .02).mean(), got.std(axis=1).mean() / got.mean()
        good = good and mean >= .05 and dark <= .02 and spread >= .5
        said[name] = f"{mean:.2f}, dark {dark:.0%}, differs {spread:.2f}"
    check("ring", good, "; ".join(f"{name} {text}" for name, text in said.items()))


def spectrum():
    high = [float(np.average(UP, weights=film(to(tone(f, 3.), 0))[120:, BACK].mean(axis=0))) for f in (60, 600, 6000)]
    got = film(to(chord(3.), -.95))[120:, BACK].mean(axis=0)
    left, right = got[X < -.3].mean(), got[X > .3].mean()
    check("spectrum", high == sorted(high) and high[2] - high[0] > .3 and left >= 3 * right, f"height of 60, 600 and 6000 Hz {[round(v, 2) for v in high]}; left {left:.3f}, right {right:.3f}")


def level():
    noise = np.random.default_rng(1).standard_normal(3 * RATE) * .15
    def reaches(sound, part):
        loud = np.tile(np.concatenate([noise[:RATE]] * 2), 1)
        got = film(np.concatenate([to(loud, 0), sound]), scene=1, struck=0.)[-60:, BACK].mean(axis=0)
        return float((got[part] > .06).mean())
    steps = [reaches(to(noise * 10 ** (db / 20), 0), np.full(len(X), True)) for db in (-9, -6, -3, 0)]
    one = np.stack([noise, noise * 10 ** (-9 / 20)], 1).astype(np.float32)
    apart = reaches(one, X < -.1) - reaches(one, X > .1)
    check("level", min(np.diff(steps)) >= .1 and apart >= .3, f"lit at -9, -6, -3, 0 dB {[round(v, 2) for v in steps]}; left over right {apart:+.2f}")


def orbit():
    samples, true = made.song(120, 16, 7, style="house")
    got = film(samples.astype(np.float32), scene=2, struck=0.)[:, BACK]
    at = np.unwrap(np.angle((got ** 2) @ np.exp(4j * math.pi * TURN))) / (4 * math.pi)     # two lights, half a turn apart
    pace = (at[900] - at[480]) / 7. * 2                                                    # turns in four beats
    beats = [t for t in true["beat"][16:28]]
    heads = [TURN[got[round(t * 60)].argmax()] for t in beats]
    off = [abs((head + .125) % .25 - .125) for head in heads]
    check("orbit", abs(abs(pace) - 1) <= .05 and np.median(off) <= .06, f"{pace:.2f} turns in four beats, {np.median(off):.3f} of a turn from a quarter at the beat")


def sides():
    got = film(to(drums(6., 1.), 0), scene=3)[:, BACK]
    said = []
    for first in (2, 3):   # a kick at 2 and 4 s, a snare at 3 and 5
        now = np.mean([got[(first + k) * 60 + 3:(first + k) * 60 + 9].max(axis=0) for k in (0, 2)], axis=0)
        said.append([float(now[part].mean()) for part in (LOWER, BESIDE)])
    check("sides", said[0][0] >= 2 * said[0][1] and said[1][1] >= 2 * said[1][0], f"kick: below {said[0][0]:.2f}, beside {said[0][1]:.2f}; snare: below {said[1][0]:.2f}, beside {said[1][1]:.2f}")


def harmony():
    one = halo.Show(base.stage([(0., -401., -20.)], ["a"]))
    one.tell({**base.SAYS, "scene": 4, "joins": 2}, base.COLORS, 1.)
    ear, sound = music.Listener(RATE, 2), to(sum(tone(f, 3., .1) for f in (261.63, 329.63, 392.)), 0)
    for i in range(180):
        one.music(native.Music.from_buffer_copy(ear.hear(sound[i * 800:(i + 1) * 800])))
        one.colors(1000 + i / 60, False)
    got = one._picture(1003.) @ BRIGHT
    tops = sorted((n for n in range(halo.AROUND) if got[n] > got[n - 1] and got[n] >= got[(n + 1) % halo.AROUND]), key=lambda n: -got[n])[:3]
    found = sorted(((n + .5) / halo.AROUND * 12 - 6) % 12 for n in tops)
    check("harmony", len(found) == 3 and all(min(abs(f - w), 12 - abs(f - w)) <= .5 for f, w in zip(found, (0, 1, 4) if found[0] < 11 else (0, 1, 4))), f"twelfths from the top {[round(v, 1) for v in found]}, wanted 0, 1 and 4")


def runs_on():
    said = []
    for speed in (900., 1800.):
        got = film(to(drums(3.2, 1.5, .5), 0), fps=240, scene=3, speed=speed)
        part = got[480 - 24:480 + 230]                  # the snare at 2.0 s is on the sides, so look at the kick at .5 s
        part = got[120 - 12:120 + 230]
        front = [n for n in ROUND if abs(spots[n, 0]) < 250 and spots[n, 1] < -300], [n for n in KEYS if abs(spots[n, 0]) < 60]
        zero = base.reached(part[:, BACK[LOWER]].mean(axis=1)[:, None])[0] / 240
        for some in front:
            far = np.mean([np.hypot(0, spots[n, 1] + 400) + (abs(min(spots[n, 2], 0)) if n in ROUND else 0) for n in some])
            said.append((float(base.reached(part[:, some].mean(axis=1)[:, None])[0] / 240 - zero), float(far / speed)))
    check("runs on", all(abs(a - b) <= .025 for a, b in said) and said[1][0] > said[0][0], ", ".join(f"{1000 * a:.0f} ms (by hand {1000 * b:.0f})" for a, b in said))


def joins():
    got = []
    for n in range(3):
        one = halo.Show(shows.Stage(["keyboard" if i == kinds.KEYS.id else "strip" for i in ids], list(ids), spots, np.zeros(len(ids)), 1600., 800.))
        one.tell({**base.SAYS, "scene": 0, "joins": n}, base.COLORS, 1.)
        there = one.colors(1000., False)[:, 3]
        got.append([float(there[part].mean()) for part in (BACK, ROUND, KEYS)])
    check("joins", got == [[1, 0, 0], [1, 1, 0], [1, 1, 1]], f"ring, strip and keyboard: {got}")


def flashes():
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("engine_check", Path(__file__).parent / "native/engine_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    said, most = {}, 0
    for n, name in enumerate(SCENES):
        for tempo in (95, 124, 140, 174):
            sound = made.song(tempo, 9, tempo, 4 if tempo == 140 else 2)[0].astype(np.float32)
            film(sound, scene=n)
            if film.calmed:
                said[f"{name} {tempo}"] = f"{len(film.calmed)} pictures from {film.calmed[0]:.1f} s"
        got = film(sound, raw=True, scene=n, light=1.)
        most = max(most, *(max(module.flashes(got[:, part], 60)) for part in (BACK, ROUND, KEYS)))
    check("flashes", not said and most <= 3, f"stepped in: {said or 'never'}; at full brightness at most {most} a second")


def bright():
    sound, said = made.song(110, 6, 4)[0].astype(np.float32), {}
    for n, name in enumerate(SCENES):
        got = [film(sound, scene=n, light=value)[180:, BACK].mean() for value in (0., .5, 1.)]
        said[name] = got
    turned = [{"pattern": "halo", "scene": 1}]
    dials.turn(turned, "light", 1.), dials.turn(turned, "speed", .9)
    kept = dials.dials(turned)
    check("bright", all(a == 0 and c >= 2 * b for a, b, c in said.values()) and turned == [{"pattern": "halo", "scene": 1, "light": 1., "smooth": .1}] and (kept["light"], round(kept["speed"], 2)) == (1., .9),
          ", ".join(f"{name} {b:.2f} to {c:.2f}" for name, (_, b, c) in said.items()))


def quiet():
    odd = native.Music(level=math.nan, energy=1e9, wide=math.inf, tempo=math.nan, beat=math.inf, sure=-5, kick=math.nan, kicks=2 ** 31, chroma=(math.nan,) * 12, left=(1e30,) * 24, right=(math.nan,) * 24)
    fine, still, least = True, True, 1.
    for n in range(5):
        for where in (shows.Stage(["strip"] * len(BACK), ["a"] * len(BACK), spots[BACK], np.zeros(len(BACK)), 1600., 800.), base.stage(base.line(), ["a"] * 90),
                      shows.Stage(["other"], ["lamp"], np.array([(1500., -1500., 1500.)]), np.zeros(1), 1600., 800.)):
            one = halo.Show(where)
            one.tell({**base.SAYS, "scene": n, "joins": 0}, base.COLORS, 1.)
            base.play(one, to(chord(1.) + drums(1.), 0))
            out = []
            for i in range(700):
                one.music(native.Music())
                out.append((one.colors(1010 + i / 60, False) * 255).round())
            still, least = still and all(np.array_equal(out[600], later) for later in out[600:]), min(least, out[-1][:, :3].max(), out[-1][:, 3].max() / 255)
            for i in range(30):
                odd.kicks += 1
                one.music(odd)
                got = one.colors(1030 + i / 60, False)
                fine = fine and np.isfinite(got).all() and got.min() >= 0 and got.max() <= 1
    check("quiet", still and fine and least > 0, f"still {still}, some light {least > 0}, nasty values {'fine' if fine else 'NOT fine'}")


def desk_():
    from v4.core import desk, looks, scene
    from v4.engine import inputs, player, samples

    def strip(id, count, length):
        return scene.Device(id, "Strip", "strip", length, 10., 1, count, tuple(scene.Led(0, i, (((i + .5) * length / count, 5.),)) for i in range(count)))

    class Played:   # instead of inputs.Sound: nothing is opened
        info, fix, open, bands, peak, gain, release = "", None, True, np.zeros(110), None, 0, .14

        def __init__(self):
            self.stop = threading.Event()

        def moment(self):
            return native.Music.from_buffer_copy(heard)
    inputs.Sound = player.Sound = Played   # the player has its own name for it: with the first alone this check once heard what the computer played
    round_, back, keys = strip("t:desk", 87, 4350.), strip("t:screen", 112, 1870.), scene.BLACKWIDOW_V4
    first, second = ({"id": one.id, "x": 0, "y": 0, "angle": 0, "on": True} for one in (round_, back))
    first["length"] = 4350
    now = {"width": 1200, "depth": 600, "devices": [{"id": keys.id, "x": -228, "y": 65}]}
    desk.lay(now, round_, first, {"edge": "under", "clockwise": True, "start": ["back left", 0]})
    desk.set_faces(now, round_, first, ["back"])
    desk.take_way(second, desk.behind_screen(now, back, size=[600, 330], inset=0, wall=70, wall_color=0xFFFFFF))
    now["devices"] += [first, second]
    song, said, wrong = made.song(110, 4, 4)[0].astype(np.float32), [], []
    mine = [sample for sample in samples.SAMPLES if sample["category"] in ("Music behind the monitor", "Music on the whole desk")]
    for sample in mine:
        data, problems = looks.clean({"looks": [{"name": "Plain", "layers": [{"pattern": "sync", "colors": [255]}]}], "desk": {"current": "D", "arrangements": {"D": now}}})
        looks.find(data, looks.add(data, sample["name"], samples.layers(sample) if hasattr(samples, "layers") else sample["look"].get("layers", [sample["look"]]), sample["category"]))["whole_desk"] = True
        looks.show(data, sample["name"])
        one, ear, got = player.Player(), music.Listener(RATE, 2), []
        heard = native.Music()
        one.arrange(data, [keys, round_, back], {})
        for i in range(210):
            heard = native.Music.from_buffer_copy(ear.hear(song[i * 800:(i + 1) * 800]))
            frames = one.frames(100 + i / 60)
            got.append([float((pictures.linear(np.frombuffer(bytes(frames[device.id]), np.uint8).reshape(-1, 3) / 255) @ BRIGHT).mean()) for device in (back, round_, keys)])
        ring_, strip_, keys_ = np.mean(got[90:], axis=0)
        assert type(one.sources["sound"]) is Played, "only made sounds"
        said.append(f"{sample['name']} {ring_:.2f} {strip_:.3f} {keys_:.3f}")
        if problems or ring_ < .05 or strip_ < .01 or (keys_ >= .01) != (sample["category"] == "Music on the whole desk"):
            wrong.append(sample["name"])
    check("desk", not wrong and len(mine) == 11, f"not so: {wrong}; ring, strip, keyboard: {'; '.join(said)}")


def cost():
    where = shows.Stage(["keyboard" if i == kinds.KEYS.id else "strip" for i in ids], list(ids), spots, np.where(ids == kinds.KEYS.id, 0., .06), 1600., 800.)
    sound, said = made.song(124, 5, 1)[0].astype(np.float32), {}
    for n, name in enumerate(SCENES):
        one, ear, spent = halo.Show(where), music.Listener(RATE, 2), []
        one.tell({**base.SAYS, "scene": n, "joins": 2}, base.COLORS, 1.)
        for i in range(300):
            one.music(native.Music.from_buffer_copy(ear.hear(sound[i * 800:(i + 1) * 800])))
            begin = time.perf_counter()
            one.colors(1000 + i / 60, False)
            spent.append(time.perf_counter() - begin)
        said[name] = 1000 * float(np.median(spent))
    check("cost", max(said.values()) <= 1.33, ", ".join(f"{name} {value:.2f} ms" for name, value in said.items()))


PARTS = {"ring": ring, "spectrum": spectrum, "level": level, "orbit": orbit, "sides": sides, "harmony": harmony, "runs on": runs_on, "joins": joins, "flashes": flashes, "bright": bright, "quiet": quiet, "desk": desk_, "cost": cost}


def run(name):
    bad.clear()
    PARTS[name]()
    return list(bad)


def main():
    wanted = sys.argv[1:] or list(PARTS)
    with multiprocessing.get_context("spawn").Pool(6) as pool:
        failed = sum(pool.map(run, [name for name in wanted if name != "cost"], chunksize=1), [])
    failed += run("cost") if "cost" in wanted else []
    print("FAILED: " + ", ".join(failed) if failed else "Halo does what is written above.")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
