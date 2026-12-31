#!/usr/bin/env python3
"""The drums in the wall (v4/engine/drummer.py): whether the light strikes with the drum although a strip shows it 91 ms late, and what it does where no beat can be foreseen.
About 60 seconds.

    python3 tests/drummer_check.py

The songs are made by music_check.song(), which says when each drum falls: that is the known answer. native/music.c hears them as it hears the computer. The room is support/chair.py.
Whether people point to the place of a drum better with the light than without was not tried (the proposal: 20 rounds, under 4 degrees gained and it is dead).

Pass criteria, written before the first run:
  smoke    the app's Player, the engine and the driver's own fitting, rock at 112 a minute: from the 4th bar on the wall is lit red where the kick is and blue where the snare is, each strip
           gets at most 13 areas in every picture
  foreseen at 70 to 174 beats a minute, house, rock and broken beats, and with swing: at least 90 % of the kicks and snares that it plans fall within 60 ms of a real one, planned 91 ms before.
           Of hats two thirds, as those of the songs come by chance
  on time  as seen on the wall, with the picture that a strip takes and the rise of the light: the middle of all is within 30 ms of the drum, and 9 of 10 within 60 ms
  places   (new with the large bodies) kick and snare are always across from each other, 764 mm apart (.78 of the desk's 1200 less 110 at each end), and change sides after 32 beats, not before
  body     (new) at its largest a kick lights at least a third of the wall behind the desk, 400 mm, more than half as strongly as its middle; a snare lights the side of the monitor on its side and not the other
  bass     (new) the floor: under the same song its light is at least .2 in the middle of the time with its bass, and at most a quarter of that when the bass is left out
  dark     the wall behind the desk is dark (under a tenth) for at least a quarter of the time
  stops    the music breaks off: at most one strike more of each drum, all of it dark 1.2 s later, and then the picture stands still so that the service rests
  speech   somebody speaks: nothing is ever foreseen
  flashes  no light of a strip, and (new) no more than a tenth of the keys, goes brighter and darker by a tenth more than 3 times a second (WCAG 2.2, 2.3.1), also at 174 a minute
  supply   never more than 4 A for a strip of 12 V, 10 W a metre and 4.35 m
  quick    a picture for 331 lights is worked out in under 3 ms on average (the median of three runs)
"""
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "support")]
import chair  # noqa: E402
import music_check as made  # noqa: E402
from chair import DESK, RING  # noqa: E402

from v4.devices import power  # noqa: E402
from v4.engine import drummer, music  # noqa: E402

LEAD, BRIGHT, bad = .091, np.array((.30, .55, .15)), []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


class Heard:
    """What the app's own ear says of these samples at each moment, and silence after them."""
    bands, at, last = np.zeros(110), 0, None

    def __init__(self, samples):
        self.samples, self.ear = samples, music.Listener(made.RATE, 2)

    def __call__(self, now):
        while (self.at + 480) / made.RATE <= now:
            part = self.samples[self.at:self.at + 480]
            self.last, self.at = self.ear.hear(part if len(part) == 480 else np.zeros((480, 2), np.float32)), self.at + 480
        return self

    def moment(self):
        return self.last or music.native.Music()


def near(found, true):
    """How far each of `found` is from the nearest of `true`, in seconds."""
    away = np.subtract.outer(np.array(sorted(found), float), true)
    return away[np.arange(len(away)), np.abs(away).argmin(axis=1)] if len(away) else np.full(1, 9.)


def planned(samples):
    """{drum: when each strike was planned to be seen}, and the most trust."""
    heard, pattern, sent, trust = Heard(samples), drummer.Pattern(), {d: set() for d in drummer.DRUMS}, 0.
    for i in range(1, len(samples) // 480):
        now = i * 480 / made.RATE + 1e-6
        pattern.hear(now, heard(now).moment())
        trust = max(trust, pattern.trust)
        for d in drummer.DRUMS if pattern.trust > .5 else ():
            sent[d].update(round(when, 4) for when, _ in pattern.near(d, now, now + LEAD))
    return sent, trust


worst, rows = 1., []
for tempo, style, swing in ((120, "house", .5), (95, "rock", .5), (128, "house", .5), (140, "broken", .5), (174, "broken", .5), (70, "rock", .5), (110, "rock", .62)):
    samples, true = made.song(tempo, 24, 40 + tempo, style=style, swing=swing)
    sent, _ = planned(samples)
    good = {d: float(np.mean(np.abs(near(sent[d], true[d])) < .06)) for d in drummer.DRUMS}
    rows.append((tempo, good))
    worst = min(worst, good["kick"], good["snare"])
hats = float(np.mean([good["hat"] for _, good in rows]))
check("foreseen", worst >= .9 and hats >= .66, "; ".join(f"{t}: {g['kick']:.0%} {g['snare']:.0%} {g['hat']:.0%}" for t, g in rows))

END, rate = 22., 100
samples, true = made.song(112, END, 5, style="rock")
fed = power.Supply({"volts": 12, "amps": 5, "watts": 10, "length": 4350, "plug": False}, 87, 1)
play = chair.Play([{"pattern": "drummer"}], music=Heard(samples))
most, drawn, wall, lamps, frames, found, tone, rows, keys, floor = 0, 0., [], [], [], {"kick": [], "snare": []}, {"kick": [], "snare": []}, [], [], []
for i in range(int((END + 5) * rate)):
    light = play.lights(i / rate)
    one = next(one for engine in play.player.engines.values() for _, one in engine._made.values())
    rear = [n - next(k for k, id in enumerate(one.stage.ids) if id == DESK) for n in one.wall]
    wall.append(light[DESK][rear].max(axis=0))
    bright = light[DESK][rear] @ BRIGHT
    where = one.places(one.pattern.beats)
    for d in found:   # what is seen at the place of each of them
        found[d].append(bright[np.abs(one.x[one.wall] - where[d]) < 60].max())
        tone[d].append(light[DESK][rear][np.abs(one.x[one.wall] - where[d]) < 60].mean(axis=0))
    ring, x = light[RING] @ BRIGHT, one.x[one.ring]
    rows.append((bright, ring[x * where["snare"] > 250 * abs(where["snare"])].mean(), (light[RING][:, 2])[x * where["snare"] < -250 * abs(where["snare"])].mean(), where["snare"]))
    keys.append(light[chair.BOARD.id] @ BRIGHT)
    floor.append((light[DESK][[n - next(k for k, id in enumerate(one.stage.ids) if id == DESK) for n in one.floor]] @ (1, 1, 1)).mean())
    lamps.append(np.vstack([light[DESK], light[RING]]) @ BRIGHT)
    if play.sent:
        most, drawn = max(most, *(1 + sum(a != b for a, b in zip(v, v[1:])) for v in play.sent.values())), max(drawn, fed.draws(play.frames[DESK]))
    if i > (END + 2) * rate:
        frames.append(dict(play.frames))
wall, lamps = np.array(wall), np.array(lamps)
red, blue = np.array(tone["kick"]), np.array(tone["snare"])
kick, snare = (red[:, 0] > .3) & (red[:, 0] > 1.5 * red[:, 2]), (blue[:, 2] > .3) & (blue[:, 2] > 1.5 * blue[:, 0])
start = int(3 * 4 * 60 / 112 * rate)
begins = {d: start + np.flatnonzero(lit[start:int(END * rate)][1:] & ~lit[start:int(END * rate)][:-1]) + 1 for d, lit in (("kick", kick), ("snare", snare))}
check("smoke", all(len(v) > 8 for v in begins.values()) and most <= 13, f"{len(begins['kick'])} kicks and {len(begins['snare'])} snares on the wall, at most {most} areas")
off = []
for d, v in found.items():
    lit = np.array(v) > .12
    rises = start + np.flatnonzero(lit[start:int(END * rate)][1:] & ~lit[start:int(END * rate)][:-1]) + 1
    off.extend(near([i / rate for i in rises], true[d]))
off = np.array(off)
check("on time", abs(np.median(off)) <= .03 and np.mean(np.abs(off) <= .06) >= .9, f"{len(off)} strikes: middle {1000 * np.median(off):+.0f} ms, {np.mean(np.abs(off) <= .06):.0%} within 60 ms, {1000 * off.min():+.0f} to {1000 * off.max():+.0f}")
gaps = [one.places(beat)["snare"] - one.places(beat)["kick"] for beat in (0, 31.9, 32, 63.9, 64)]
check("places", np.allclose(gaps, (764.4, 764.4, -764.4, -764.4, 764.4), atol=1), f"{[round(g) for g in gaps]} mm from kick to snare after 0, 31.9, 32, 63.9 and 64 beats")
width = np.array([(row[0] > .5 * row[0].max()).sum() * 1200 / len(row[0]) for row in rows])
large = [width[i:i + 20].max() for i in begins["kick"]]
mine, other = (np.array([max(row[k] for row in rows[i:i + 20]) for i in begins["snare"]]) for k in (1, 2))
check("body", np.median(large) >= 400 and np.median(mine) > .15 and np.median(other) < .05, f"kick {np.median(large):.0f} mm; of the snare {np.median(mine):.2f} on its side of the monitor, {np.median(other):.2f} on the other")
plain, without = chair.Play([{"pattern": "drummer"}], music=Heard(made.song(112, 12, 5, style="rock", bass=0.)[0])), []
for i in range(12 * 30):
    light = plain.lights(i / 30)
    without.append((light[DESK][[n - next(k for k, id in enumerate(one.stage.ids) if id == DESK) for n in one.floor]] @ (1, 1, 1)).mean())
held = np.median(floor[start:int(END * rate)]), np.median(without[4 * 30:])
check("bass", held[0] >= .2 and held[1] <= held[0] / 4, f"{held[0]:.2f} with the bass, {held[1]:.2f} without")
dark = float(np.mean(wall[start:int(END * rate)].max(axis=1) < .1))
check("dark", dark >= .25, f"{dark:.0%} of the time")
after = {d: int((lit[int((END + .02) * rate):][1:] & ~lit[int((END + .02) * rate):][:-1]).sum()) for d, lit in (("kick", kick), ("snare", snare))}
check("stops", max(after.values()) <= 1 and lamps[int((END + 1.2) * rate):].max() < .02 and all(f == frames[0] for f in frames), f"strikes into the silence {after}, light after 1.2 s {lamps[int((END + 1.2) * rate):].max():.3f}")
sent, trust = planned(made.speech(20, 3))
check("speech", not any(sent.values()), f"trust at most {trust:.2f}")
fast = chair.Play([{"pattern": "drummer"}], music=Heard(made.song(174, 14, 46, style="broken")[0]))
shown = np.array([np.vstack([light[DESK], light[RING], light[chair.BOARD.id]]) @ BRIGHT for light in (fast.lights(i / 30) for i in range(14 * 30))])
strips = lamps.shape[1]
share = chair.flashes(lamps[::4], 25), chair.flashes(shown[:, :strips], 30)
board = chair.flashes(np.array(keys)[::4], 25), chair.flashes(shown[:, strips:], 30)
check("flashes", max(share) == 0 and max(board) <= .1, f"{share[0]:.1%} of the lights at 112 and {share[1]:.1%} at 174 a minute; of the keys {board[0]:.1%} and {board[1]:.1%}")
check("supply", drawn <= 4000, f"at most {drawn:.0f} mA of 4000")
times = []
for n in range(3):
    begun = time.perf_counter()
    for i in range(200):
        one.colors(2000 + n * 10 + i / 60, False)
    times.append((time.perf_counter() - begun) / 200)
check("quick", sorted(times)[1] < .003, f"{1000 * sorted(times)[1]:.2f} ms")

print("FAILED: " + ", ".join(bad) if bad else "all passed")
sys.exit(bool(bad))
