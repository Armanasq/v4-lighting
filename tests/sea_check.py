#!/usr/bin/env python3
"""The sea on the wall (v4/engine/sea.py): a smoke test from a press to what the strips are sent, and its water against numbers worked out by hand. About 40 seconds.

    python3 tests/sea_check.py

The desk is 1200 x 600 mm, a strip on its rear face and under it, a strip behind a 27 inch monitor, a keyboard: see support/chair.py. No device is touched.
Pass criteria, written before the first run. The known answers:
  smoke    the app's Player, the real engine and the driver's own fitting: after 13 s at sunset the lowest lights of the ring are water (blue at least twice the red), the highest
           are sky (red at least twice the blue), no warning of numpy, and each strip gets at most 13 areas in every picture
  crest    (new with the great wave) in the usual swell, from 9 to 21 s: the highest place of the water behind the desk is at least three times as bright as the lowest in the middle of the
           time, and that place travels over at least 700 of the 1200 mm
  keys     (new) from 8 s until the storm ends at least three quarters of the keys are in the water (more blue than red), at every moment, and the floor is lit
  empty    the first picture is dark, all sent values below 6 of 255
  hue      (new) sun, moon and foam have on a white wall the color they have on a screen: within .010 in the u'v' diagram by the LEDs' places in the CIE diagram, as support/chair.py has them.
           Sent with the balance of white alone they were up to .052 off, and pink
  arrives  a wave runs 430 mm/s. A press 600 mm from a place in the open water throws its crest there after 600 / 430 = 1.40 s, and what the wall at the right end throws back comes
           from the mirrored place, 900 mm of way: 2.09 s. Both within 0.15 s
  volume   waves neither make nor lose water: the sum over the tank stays 0 within 1 % of the sum of its heights without sign
  drains   Torricelli: the height of what runs out of a tank falls as (1 - t / T)^2. After half the time a quarter is left, and after all of it no strip shows water
  returns  unlocked, it rises again to where it stood
  tilt     (what a computer can say about the kill test of the proposal) the water stands 10 to 30 mm higher on one side of the monitor and as much lower on the other, by chance left or right:
           from the 13 areas sent to the ring alone, in the usual swell, a rule reads the higher side right 20 times of 20, and the difference within 15 mm. Read is the color on
           the wall: of the amounts sent to a strip even white has half as much blue as red
  storm    8 presses a second for 12 s make a storm (over .5), and 90 s after the last there is none
  mirror   200 s after the last press the sea is a mirror and stands still: the pictures are the same byte for byte, so that the service rests
  flashes  in the storm no light of a strip goes brighter and darker by a tenth more than 3 times a second, and less than a quarter of the keys, where each press
           throws up its drop (WCAG 2.2, 2.3.1, which allows it on a small area)
  supply   never more than a strip of 12 V, 10 W a metre and 4.35 m may take from its 5 A: 80 % of them
  quick    a picture for 331 lights is worked out in under 4 ms on average (the median of three runs)
  alone    another profile shows: nothing of the sea is left in the engine, and a program that never showed it has not even loaded it
"""
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent / "support")]
import chair  # noqa: E402
from chair import DESK, RING  # noqa: E402

from v4.core import pictures, scene  # noqa: E402
from v4.devices import power  # noqa: E402
from v4.engine import made, sea  # noqa: E402

warnings.simplefilter("error")
bad = []


def check(name, good, text=""):
    print(f"{'PASS' if good else 'FAIL'}  {name:8} {text}", flush=True)
    bad.extend([] if good else [name])


def show(play):
    return next(one for engine in play.player.engines.values() for _, one in engine._made.values())


def runs(colors):
    return 1 + sum(a != b for a, b in zip(colors, colors[1:]))


W = scene.NAMES["W"] if hasattr(scene, "NAMES") else (3, 3)
BRIGHT = np.array((.30, .55, .15))

# From start to finish: rise, a storm, the lock
fed = power.Supply({"volts": 12, "amps": 5, "watts": 10, "length": 4350, "plug": False}, 87, 1)
play = chair.Play([{"pattern": "sea", "sky": 3}], press=[(14 + i / 8, W) for i in range(96)])
first, most, drawn, seen = None, 0, 0., []
for i in range(26 * 30):
    light = play.lights(i / 30)
    if first is None:
        first = {k: np.array(v) for k, v in play.sent.items()}
    most, drawn = max(most, *(runs(v) for v in play.sent.values())), max(drawn, fed.draws(play.frames[DESK]))
    if i == 13 * 30:
        z = show(play).z[show(play).ring]
        low, high = light[RING][z < z.min() + 60].mean(axis=0), light[RING][z > z.max() - 20].mean(axis=0)
    if i >= 13 * 30:
        seen.append(np.r_[np.vstack([light[DESK], light[RING]]) @ BRIGHT, light[chair.BOARD.id] @ (.2126, .7152, .0722)])
storm = show(play).storm
check("smoke", low[2] > 2 * low[0] and high[0] > 2 * high[2] and most <= 13, f"ring below {low.round(2)}, above {high.round(2)}, at most {most} areas")
check("empty", max(v.max() for v in first.values()) < 6, f"brightest value {max(v.max() for v in first.values())}")
strips, keys = chair.flashes(np.array(seen)[:, :199], 30), chair.flashes(np.array(seen)[:, 199:], 30)
check("flashes", strips == 0 and keys < .25, f"{strips:.1%} of the lights of the strips and {keys:.1%} of the keys flash more than 3 times in a second")
check("supply", drawn <= 4000, f"at most {drawn:.0f} mA of 4000")

def first_of(id):
    return show(play).stage.ids.index(id)


calm, places, wet, deep = chair.Play([{"pattern": "sea", "sky": 2}]), [], [], []
for i in range(21 * 10):
    light = calm.lights(i / 10)
    if i >= 90:
        rear = light[DESK][show(calm).wall - first_of(DESK)] @ BRIGHT
        places.append((rear.max() / max(rear.min(), 1e-3), show(calm).x[show(calm).wall][rear.argmax()]))
        deep.append(light[DESK][show(calm).floor - first_of(DESK)].sum(axis=1).min())
play = chair.Play([{"pattern": "sea", "sky": 3}], press=[(14 + i / 8, W) for i in range(96)])
for i in range(26 * 5):
    board = play.lights(i / 5)[chair.BOARD.id]
    if i >= 8 * 5:
        wet.append(float(np.mean(board[:, 2] > board[:, 0])))
ratio, way = np.median([r for r, _ in places]), np.ptp([x for _, x in places])
check("crest", ratio >= 3 and way >= 700, f"{ratio:.1f} times as bright, over {way:.0f} mm")
check("keys", min(wet) >= .75 and min(deep) > .2, f"at least {min(wet):.0%} of the keys in the water, light of the floor at least {min(deep):.2f}")

def uv(light):
    x, y, z = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]) @ light   # sRGB to CIE XYZ
    return np.array([4 * x, 9 * y]) / (x + 15 * y + 3 * z)


whites = {"sunrise": sea.SKIES["rise"][3], "sun": sea.SKIES["day"][3], "sunset": sea.SKIES["set"][3], "moon": sea.SKIES["night"][3], "foam": (.791, 1., .956)}
hues = {name: float(np.linalg.norm(uv(chair.STRIP @ made.on_wall(np.array([light]) * .8)[0]) - uv(np.array(light)))) for name, light in whites.items()}
check("hue", max(hues.values()) < .010, ", ".join(f"{name} {off:.4f}" for name, off in hues.items()))

# The tank by itself, on a stage of the same size
def tank(real=True):
    one = sea.Show(show(play).stage)
    one.real = real
    one.tell({"sky": 3, "swell": 1., "strength": 1.}, [0x0032C8, 0x00C8D2, 0xE6FFFA, 0x14DCFF], 1.)
    return one


def peak(at, press, after, until):
    """When the first crest passes the cell at (x, y) between these two times."""
    one, heights = tank(), []
    one.drops.append((*press, 1.))
    j, i = int((at[1] + 300 + sea.GAP) / sea.CELL), int((at[0] + 600) / sea.CELL)
    for _ in range(int(until / sea.STEP)):
        one._step()
        heights.append(one.high[j, i])
    first = int(after / sea.STEP)
    return (first + int(np.argmax(heights[first:]))) * sea.STEP, one


straight, one = peak((300, 0), (-300, 0), 0, 1.7)
total, size = abs(one.high.sum()), np.abs(one.high).sum()
back, _ = peak((300, 0), (0, 0), 1.6, 2.4)       # 300 mm to the place, or 600 to the end and 300 back
check("arrives", abs(straight - 1.40) < .15 and abs(back - 2.09) < .15, f"straight {straight:.2f} s for 1.40, thrown back {back:.2f} s for 2.09")
check("volume", total < .01 * size, f"{total:.4f} of {size:.2f}")

# Locked and unlocked
play = chair.Play([{"pattern": "sea", "sky": 3}], locked=lambda t: 13 < t < 40, step=.05)
levels = {}
for i in range(60 * 10):
    light = play.lights(i / 10)
    levels[i / 10] = show(play).level
    if i == 270:
        gone = play.sent[DESK]
stands = show(play).stands
part = (levels[13 + sea.EMPTIES / 2] - sea.DRY) / (levels[13.] - sea.DRY)
check("drains", abs(part - .25) < .03 and levels[22] == sea.DRY and max(map(max, gone)) < 6, f"{part:.2f} left after half the time, level {levels[22]:.0f} mm after 9 s, desk strip at most {max(map(max, gone))} after 14 s")
check("returns", abs(levels[55.] - stands) < 1, f"{levels[55.]:.0f} mm of {stands:.0f}")

# Which side is higher, read from the areas that the ring is sent
right, errors, chance = 0, [], np.random.default_rng(4)
for n in range(20):
    way, one, height = chance.choice((-1, 1)), chair.Play([{"pattern": "sea", "sky": 3}]), 10 + n * 20 / 19
    one.lights(0.)
    water = show(one)
    water._surface = lambda at, t, size, water=water, way=way, height=height: (water.level + way * height * np.sign(water.x[at]), 0 * water.x[at], 0 * water.x[at])
    for i in range(14 * 5):
        one.lights(i / 5)
    seen, x, z = pictures.linear(np.array(one.sent[RING], float) / 255) @ chair.STRIP.T, water.x[water.ring], water.z[water.ring]
    stand = []
    for side in (x < x.min() + 5, x > x.max() - 5):
        order = np.flatnonzero(side)[z[side].argsort()]
        wet = seen[order][:, 2] > seen[order][:, 0]          # bluer than red on the wall: water below, sunset above
        stand.append(z[order][wet].max() if wet.any() else z.min())
    right += (stand[1] > stand[0]) == (way > 0)
    errors.append(abs(abs(stand[1] - stand[0]) - 2 * height))
check("tilt", right == 20 and max(errors) <= 15, f"{right} of 20 right, off by at most {max(errors):.0f} mm")

# After the last press
play = chair.Play([{"pattern": "sea", "sky": 3}], press=[(12 + i / 8, W) for i in range(96)], step=.05)
for i in range(24):
    play.lights(i)
high = show(play).storm
for i in range(24, 224):
    play.lights(i)
    if i == 114:
        calm = show(play).storm
        one = show(play).wind
frames = [play.lights(224 + i / 10) and dict(play.frames) for i in range(30)]
check("storm", high > .5 and calm < .01, f"{high:.2f}, 90 s later {calm:.2f} and a wind of {one:.2f}")
check("mirror", all(frame == frames[0] for frame in frames) and max(frames[0][RING]) > 60, "the same picture for 3 s, and not a dark one" if all(f == frames[0] for f in frames) else f"moves with a wind of {show(play).wind:.3f}")

times = []
one = tank()
for n in range(3):
    one.drops.append((0, 0, 1.))
    begun = time.perf_counter()
    for i in range(200):
        one.colors(n * 10 + i / 60, False)
    times.append((time.perf_counter() - begun) / 200)
check("quick", sorted(times)[1] < .004, f"{1000 * sorted(times)[1]:.2f} ms for {len(one.x)} lights")

play.player.arrange(chair.data([{"pattern": "sync"}]), play.devices, play.leads)
play.player.frames(2000.)
fresh = subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = sys.argv[1:]; import chair; p = chair.Play([{'pattern': 'sync'}]); p.lights(1.); print('v4.engine.sea' in sys.modules)", *sys.path[:2]],
                       capture_output=True, text=True).stdout.strip()
check("alone", not any(engine._made for engine in play.player.engines.values()) and fresh == "False" and "sea" in made.SHOWS, f"loaded where it never showed: {fresh}")

print("FAILED: " + ", ".join(bad) if bad else "all passed")
sys.exit(bool(bad))
