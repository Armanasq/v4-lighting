#!/usr/bin/env python3
"""How near the light behind a monitor comes to the picture going on over the wall: the numbers of docs/dev/SCREEN.md. A calculation, no check. About a minute:

    python3 tests/support/screen_wall.py [folder with photographs, at least 1920 pixels wide]

112 LEDs around a 27 inch picture, 20 mm inside its edge, that shine at a white wall. Each gives a place of the wall d^2 / (r^2 + d^2)^2 of its light (r: from the place in front of
it, d: to the wall); native/room_light.c has to agree within 2 %. What is on the screen is the middle of a wider picture. So `cut off` is the truth: the part around it. `edge` is what an
LED can aim at: each place has the color of the nearest 5 % of the edge. Compared is the color of the wall, not how bright it is, as OKLab distances with the weight of the light there.
"""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from v4.core import ambient, pictures  # noqa: E402
from v4.devices.network import banlanx  # noqa: E402
from v4.engine import room_light  # noqa: E402

WIDE, HIGH, AWAY, BAND = 597., 336., 700., 150.  # mm: the picture, from the eye to it, and how much of the wall around it counts
NX, NY, MX, MY, EDGE = 120, 67, 40, 40, 3        # places across and up in the picture, around it, and in the edge
X, Y = np.meshgrid((np.arange(-MX, NX + MX) + .5) / NX * WIDE - WIDE / 2, HIGH - (np.arange(-MY, NY + MY) + .5) / NY * HIGH)
IN = np.s_[MY:MY + NY, MX:MX + NX]
OUT = ((np.abs(X) > WIDE / 2) | (Y < 0) | (Y > HIGH)) & (np.abs(X) < WIDE / 2 + BAND) & (Y > -BAND) & (Y < HIGH + BAND)


def around(count=112, inset=20.):
    x, low, high = WIDE / 2 - inset, inset, HIGH - inset
    way = [(x, low), (x, high), (-x, high), (-x, low), (x, low)]
    along = np.cumsum([0, *(math.dist(a, b) for a, b in zip(way, way[1:]))])
    return np.stack([np.interp((np.arange(count) + .5) / count * along[-1], along, [p[i] for p in way]) for i in (0, 1)], axis=1)


LEDS = around()


def light(d):
    """(how much of the wall's light at each place comes from each LED, the weight of each place)"""
    wider = (AWAY + d) / AWAY  # what the eye sees beside the picture is farther out on the wall
    r2 = (X[OUT][:, None] * wider - LEDS[:, 0]) ** 2 + ((Y[OUT][:, None] - HIGH / 2) * wider + HIGH / 2 - LEDS[:, 1]) ** 2
    given = d * d / (r2 + d * d) ** 2
    return given / given.sum(axis=1, keepdims=True), given.sum(axis=1) / given.sum()


def agrees(d):
    """The most that room_light.c is off from that formula, where there is more than 1 % of the brightest light."""
    x, y = (v.ravel() for v in np.meshgrid(np.arange(-300, 301, 30.), np.arange(-300, 301, 30.)))
    wall, lamp, out = np.zeros(x.size, room_light.PATCH), np.zeros(1, room_light.LIGHTS), np.zeros((x.size, 1), np.float32)
    wall["middle"][:, 0], wall["middle"][:, 1], wall["across"][:, 0], wall["down"][:, 1], wall["front"][:, 2] = x, y, 1, 1, 1
    lamp["aim"], lamp["power"], lamp["lumens"], lamp["own"], lamp["points"], lamp["fresh"] = (0, 0, -1), 1, 10, -1, 1, 1
    room_light.kernel().direct(wall, np.zeros(0, room_light.SOLID), lamp, np.array([[0, 0, d, 1, 0, 0, 0]], np.float32), out)
    want = 10 / math.pi * 1e6 * d * d / (x * x + y * y + d * d) ** 2
    return float(np.abs(out[:, 0] / want - 1)[want > .01 * want.max()].max())


def made():
    base, found = np.zeros((NY + 2 * MY, NX + 2 * MX, 3)), {}
    found["red and blue"] = np.where((X < 0)[..., None], (1., 0, 0), (0, 0, 1.))
    found["window in a corner"] = np.where(((X > WIDE / 2 - 90) & (Y > HIGH - 70))[..., None], (1, .9, .7), base + .01)
    found["blocks of 75 mm"] = np.array(([1, .1, 0], [0, .6, .1], [.1, .1, 1], [1, .8, 0]))[((X + 1000) // 75 + (Y + 1000) // 75).astype(int) % 4]
    found["gradient"] = np.stack([np.clip(X / WIDE + .5, 0, 1), np.clip(Y / HIGH, 0, 1), 1 - np.clip(X / WIDE + .5, 0, 1)], axis=2)
    return found


def photographs(folder):
    from PIL import Image
    found, wide, high = {}, NX + 2 * MX, NY + 2 * MY
    for path in sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")):
        image = Image.open(path).convert("RGB")
        w, h = image.size
        part = min(w / wide, h / high)
        left, top = (w - part * wide) / 2, (h - part * high) / 2
        small = pictures.linear(np.asarray(image.crop((int(left), int(top), int(left + part * wide), int(top + part * high))).resize((4 * wide, 4 * high), Image.BOX)) / 255.)
        found[path.name] = small.reshape(high, 4, wide, 4, 3).mean(axis=(1, 3))
    return found


def held(picture):
    """The picture with the mean of the nearest EDGE places of its edge everywhere around it."""
    inner = np.pad(picture[IN], ((MY, MY), (MX, MX), (0, 0)), mode="edge")
    rows, columns = np.arange(NY + 2 * MY), np.arange(NX + 2 * MX)
    total = np.zeros_like(inner)
    for k in range(EDGE):  # inward from the edge, only in the direction in which a place is outside
        r = np.where(rows < MY, MY + k, np.where(rows >= MY + NY, MY + NY - 1 - k, rows))
        c = np.where(columns < MX, MX + k, np.where(columns >= MX + NX, MX + NX - 1 - k, columns))
        total += inner[np.ix_(r, c)] / EDGE
    return total


def bell(d, depth=.05):
    table = ambient.Table(ambient.Stand(0, 0, 0, 0, WIDE, HIGH, wall=d), [[(x, 0., y)] for x, y in LEDS], depth, NX, NY)
    found = np.zeros((len(LEDS), NX * NY))
    for i, (a, b) in enumerate(zip(table.first, table.first[1:])):
        found[i, table.cell[a:b]] = table.weight[a:b]
    return found


def plain():
    """The simplest: the mean of a rectangle at the edge, as wide as an LED and EDGE deep."""
    found = np.zeros((len(LEDS), NY, NX))
    x, y = X[IN], Y[IN]
    for one, (a, b) in zip(found, LEDS):
        sides = WIDE / 2 - abs(a), b, HIGH - b
        beside, along = ((WIDE / 2 - np.sign(a) * x, y - b), (y, x - a), (HIGH - y, x - a))[int(np.argmin(sides))]
        one[:] = (beside < EDGE * WIDE / NX) & (np.abs(along) <= 8.4)
        one /= one.sum()
    return found.reshape(len(LEDS), -1)


def solved(given, weight, target, steps=400):
    """The colors from 0 to 1 whose wall is nearest to the target in light: least squares with limits, by projected gradients."""
    normal, aim = given.T @ (given * weight[:, None]), given.T @ (target * weight[:, None])
    step, now, on, t = 1 / np.linalg.eigvalsh(normal)[-1], np.full((given.shape[1], 3), .5), np.full((given.shape[1], 3), .5), 1.
    for _ in range(steps):
        new, following = np.clip(on - step * (normal @ on - aim), 0, 1), (1 + math.sqrt(1 + 4 * t * t)) / 2
        on, now, t = new + (t - 1) / following * (new - now), new, following
    return now


def runs(colors, count=13):
    """What a strip shows that takes so many runs of one color, their borders where they cost least."""
    shown = [tuple(map(int, one)) for one in np.round(255 * pictures.encoded(colors))]
    return pictures.linear(np.array(banlanx.fitted(shown, count)) / 255.)


def even(colors, count=13):
    return np.concatenate([np.repeat(part.mean(axis=0)[None], len(part), axis=0) for part in np.array_split(colors, count)])


def off(one, other, weight):
    return float((np.linalg.norm(pictures.oklab(one) - pictures.oklab(other), axis=1) * weight).sum())


def main():
    photos = photographs(sys.argv[1]) if sys.argv[1:] else {}
    print(f"{len(made())} made-up pictures and {len(photos)} photographs. OKLab distance from the edge that goes on, and in brackets of the photographs from what was cut off")
    print("light against room_light.c, at most off: " + ", ".join(f"{d} mm {agrees(d):.2%}" for d in (30, 70, 150, 400)))
    for d in (30, 50, 70, 90, 150):
        (given, weight), weighted, found = light(d), bell(d), {}
        for name, picture in {**made(), **photos}.items():
            flat, target = picture[IN].reshape(-1, 3), held(picture)[OUT]
            colors = weighted @ flat
            for way, one in (("plain mean", plain() @ flat), ("bell", colors), ("solved", solved(given, weight, target)), ("bell, 13 runs", runs(colors)), ("bell, 13 even runs", even(colors))):
                found.setdefault(way, []).append((off(given @ one, target, weight), off(given @ one, picture[OUT], weight) if name in photos else math.nan))
        print(f"{d:4} mm  " + "   ".join(f"{way} {np.mean(values, axis=0)[0]:.4f}" + (f" ({np.nanmean([v[1] for v in values]):.4f})" if photos else "") for way, values in found.items()), flush=True)


if __name__ == "__main__":
    main()
