"""The user's two strips with every light at its true place, worked out by hand and not by the app, for strips_check.py and for looking at patterns.

    python3 tests/support/strips.py FOLDER [name ...]    draws patterns or ready-made profiles over time: the desk from above with its wall, and the
                                                         frame behind the monitor from the front

A is 4350 mm in 87 pieces of 50 mm around a desk of 1200 x 600, clockwise from its back left corner: behind the rear edge, 12.5 under the top, and
35 inside the other three edges, 45 under the top. Once around is 1130 + 570 + 1130 + 570 = 3400, so the last 19 pieces are a second round.
B has 112 lights on 1866 mm around the back of a monitor, 597 x 336, 200 behind the middle of the desk and 110 above it. From the lower right corner, as seen
from the front, up, to the left, down and to the right.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.core import scene  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402
from v4.engine import native, samples  # noqa: E402

DESK = (-600, -300, 600, 300)


def corners(side, sides):
    """The point `side` mm along the straight lines (length, start, direction)."""
    for length, start, way in sides:
        if side < length:
            return tuple(a + side * b for a, b in zip(start, way))
        side -= length
    raise ValueError


ROUND_A = [(1130, (-565, -305, -12.5), (1, 0, 0)), (570, (565, -305, -45), (0, 1, 0)), (1130, (565, 265, -45), (-1, 0, 0)), (570, (-565, 265, -45), (0, -1, 0))]
ROUND_B = [(336, (298.5, -200, 110), (0, 0, 1)), (597, (298.5, -200, 446), (-1, 0, 0)), (336, (-298.5, -200, 446), (0, 0, -1)), (597, (-298.5, -200, 110), (1, 0, 0))]
PLACE_A = [corners((25 + 50 * i) % 3400, ROUND_A) for i in range(87)]
PLACE_B = [corners((i + .5) * 1866 / 112, ROUND_B) for i in range(112)]
WAY_A = [(1160 + 50 * i) % 3400 for i in range(87)]                        # mm clockwise from the middle of the front edge, seen from above
WAY_B = [(1567.5 - (i + .5) * 1866 / 112) % 1866 for i in range(112)]      # and of the lower side, seen from the front


def strip(id, places):
    """(the device, what core/room.py's lifted() would say of it). In the picture of a room a wall is folded up behind the desk."""
    device = Device(id, "Strip", "strip", 10. * len(places), 10., 1, len(places), tuple(Led(0, i, ((10. * i + 5, 5.),)) for i in range(len(places))))
    return device, [((x, y, z, x, y - max(z, 0)),) for x, y, z in places]


FAR = 70  # mm from both to the wall
(A, AT_A), (B, AT_B) = strip("t:a", PLACE_A), strip("t:b", PLACE_B)
KEYS = scene.BLACKWIDOW_V4
KEYS_AT = scene.Place(-140, 100)
PLACE_KEYS = [(*np.mean(points, axis=0), 0.) for _, points in scene.on_desk(KEYS, KEYS_AT)]


def engine(devices=(A, B, KEYS), extra=None, **more):
    known = {A.id: AT_A, B.id: AT_B, **(extra or {})}
    return native.Engine(list(devices), {KEYS.id: KEYS_AT}, DESK, room={d.id: known[d.id] for d in devices if d.id in known}, **more)


def film(look, seconds, fps=25, made=None, start=0., since=0, typed=0):
    """{device id: moments x lights x 3}, from `start` on, of an engine that began at 0. `typed`: keys a second."""
    made, seen = made or engine(), []
    for i in range(since, round((start + seconds) * fps)):
        if typed and int((i + 1) * typed / fps) > int(i * typed / fps):
            made.press(KEYS.id, 2 + i * 7 % 3, 2 + i * 5 % 10, i / fps)
        frame = made.render(look, i / fps)
        if i >= round(start * fps):
            seen.append(frame)
    return {d.id: np.array([np.frombuffer(frame[d.id], np.uint8).reshape(d.rows, d.columns, 3)[[k.row for k in d.leds], [k.column for k in d.leds]] for frame in seen])
            for d in made.devices}


def runs(colors):
    """Of equal color, one light after the other."""
    return 1 + int((colors[1:] != colors[:-1]).any(axis=-1).sum())


# Pictures

def glow(shape, points, colors, far):
    """What a white wall `far` away shows, in pixels like `points`: a small light that shines straight at it gives (far^2 / (far^2 + r^2))^2 of what is
    right before it, once for its own cosine and once for the wall's, both squared with the distance."""
    y, x = np.mgrid[:shape[0], :shape[1]]
    found = np.zeros((*shape, 3))
    for (a, b), color in zip(points, colors):
        if color.any():
            found += (color / 255.) ** 2.2 * ((far ** 2 / (far ** 2 + (x - a) ** 2 + (y - b) ** 2)) ** 2)[..., None]
    return found


def draw(look, seconds, moments, scale=.2):
    from PIL import Image, ImageDraw
    known, wall = film(look, seconds, 25, typed=5 * any("keys" in native.patterns()[layer["pattern"]].hears for layer in look.get("layers") or [look])), 34
    wide, high = round(1330 * scale), round(700 * scale) + wall
    tall = round(480 * scale) + 10
    sheet = Image.new("RGB", (moments * (wide + 6), high + tall + 60), (24, 25, 29))
    for n in range(moments):
        at = round((n + .5) * len(known[A.id]) / moments)
        a, b, k = (known[d.id][at] for d in (A, B, KEYS))
        left = n * (wide + 6)
        # The desk from above, with the light of its rear side on the wall and that of the other three on the floor around it
        points = [((x + 665) * scale, (y + 350) * scale + wall) for x, y, _ in PLACE_A]
        spots = [(x, y - (12 if i < 23 or i >= 68 and i < 91 else -4)) for i, (x, y) in enumerate(points)]
        light = glow((high, wide), spots, a, FAR * scale)
        picture = Image.fromarray((np.clip(light * .3, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
        pen = ImageDraw.Draw(picture)
        pen.rectangle([65 * scale, 50 * scale + wall, 1265 * scale, 650 * scale + wall], fill=(40, 42, 48))
        for (x, y), color in zip(points, a):
            pen.rectangle([x - 4, y - 2, x + 4, y + 2] if abs(y - points[0][1]) < 2 or abs(y - points[45][1]) < 2 else [x - 2, y - 4, x + 2, y + 4], fill=tuple(map(int, color)))
        for (x, y, _), color in zip(PLACE_KEYS, k):
            pen.rectangle([(x + 665) * scale - 1, (y + 350) * scale + wall - 1, (x + 665) * scale + 1, (y + 350) * scale + wall + 1], fill=tuple(map(int, color)))
        sheet.paste(picture, (left, 0))
        # The monitor from the front, dark before its glow
        points = [((x + 665) * scale, (520 - z) * scale + 5) for x, _, z in PLACE_B]
        light = glow((tall + 50, wide), points, b, FAR * scale)
        picture = Image.fromarray((np.clip(light * .16, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
        pen = ImageDraw.Draw(picture)
        pen.rectangle([(665 - 306) * scale, 66 * scale + 5, (665 + 306) * scale, 418 * scale + 5], fill=(12, 12, 14))
        for (x, y), color in zip(points, b):
            pen.rectangle([x - 1, y - 1, x + 1, y + 1], fill=tuple(map(int, color)))
        sheet.paste(picture, (left, high + 6))
    return sheet


def main(folder, names):
    looks = {**{name: {"pattern": name} for name in native.patterns()}, **{s["name"]: s["look"] for s in samples.SAMPLES}}
    for name in names:
        look = looks[name]
        first = (look.get("layers") or [look])[0]
        ranges = native.patterns()[first["pattern"]].parameters
        value = lambda key: first.get(key, ranges[key].default)  # noqa: E731
        seconds = min(60 * value("minutes") if "minutes" in ranges else value("seconds") if "seconds" in ranges else value("presses") / 5 + 4 if "presses" in ranges else 6, 60)
        draw(look, seconds, 10).save(Path(folder) / f"{name.replace(' ', '-')}.png")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
