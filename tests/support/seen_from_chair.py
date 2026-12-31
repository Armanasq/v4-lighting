"""The user's room as it is seen from the chair, for films of what the lights do. A calculation from what the drivers would send, no photograph and no check.

    room = Chair(data, devices)                 data as in looks.json, for the places. The desk's strip, a strip behind a 27 inch monitor, a keyboard, a mousepad
    image = room.see({device id: its bytes})     (HIGH, WIDE, 3) of uint8
    Sent()                                       what a strip shows of it: at most 13 runs of one color, one picture each 41 ms, 50 ms late

Each piece of a strip is a matt light at its place that shines at the wall or at the floor: E = I cos cos / r^2. The wall and the floor hand on a quarter to two thirds
of it, once, to the desk and to each other. Taken from data sheets and not measured: 0.7 lumens for each mm of both strips. The exposure is the same for a whole film.
"""
import collections
import contextlib
import math

import numpy as np

with contextlib.suppress(ImportError):  # home() and Sent work without
    from PIL import Image, ImageDraw, ImageFont

from chair import STRIP
from v4.core import pictures, room, scene
from v4.devices.network import banlanx

WIDE, HIGH, FINE = 960, 540, 2                   # pixels, and how many of them share a value of the soft light
EYE, LOOK, ANGLE = (0., 800., 520.), (0., -370., 150.), 80.   # mm from the middle of the desk's top; degrees from left to right
WALL, FLOOR, DESK = -370., -740., (1200., 600.)  # the wall 70 mm behind the desk
SCREEN, SCREEN_Y = (597., 336., 110.), -262.     # the picture: width, height and lower edge; and how far back its front is
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


class Sent:
    """What a strip on its controller shows."""
    def __init__(self, every=.041, late=.05):
        self.every, self.late, self.last, self.next, self.way, self.shown, self.runs = every, late, [], -math.inf, collections.deque(), None, 0

    def at(self, now, colors):
        if now >= self.next - 1e-6:
            self.next = now + self.every
            some = banlanx.fitted(list(zip(*[iter(colors)] * 3)), banlanx.SLOTS, self.last)
            self.runs = 1 + sum(a != b for a, b in zip(some, some[1:]))
            self.way.append((now + self.late, b"".join(map(bytes, some))))
        while self.way and self.way[0][0] <= now + 1e-6:
            self.shown = self.way.popleft()[1]
        return self.shown or bytes(len(colors))


def _norm(v):
    return v / np.linalg.norm(v)


class Chair:
    def __init__(self, data, devices, exposure=1., plain=False):
        self.devices, self.exposure = [d for d in devices], exposure
        lifted = room.lifted(data, devices)
        from v4.core import desk
        places = desk.places(data["desk"], devices, everything=True)
        forward = _norm(np.subtract(LOOK, EYE))
        right = _norm(np.cross((0, 0, 1), forward))  # y goes toward the user, so this is a left-handed world
        up = np.cross(forward, right)
        half = math.tan(math.radians(ANGLE / 2))
        def rays(w, h):
            x, y = np.meshgrid((np.arange(w) + .5) / w * 2 - 1, 1 - (np.arange(h) + .5) / h * 2)
            return forward + half * (x[..., None] * right + y[..., None] * up * h / w)
        eye = np.array(EYE)

        def hit(way):
            """For each ray, which thing it meets first and where: 0 nothing, 1 wall, 2 floor, 3 desk, 4 screen, 5 its frame and foot, 6 the front of the desk's top."""
            thing, best, spot = np.zeros(way.shape[:2], int), np.full(way.shape[:2], np.inf), np.zeros(way.shape)
            def plane(number, axis, at, inside):
                with np.errstate(divide="ignore", invalid="ignore"):
                    t = (at - eye[axis]) / way[..., axis]
                p = eye + t[..., None] * way
                ok = (t > 0) & (t < best) & inside(p)
                thing[ok], best[ok], spot[ok] = number, t[ok], p[ok]
            w, h, low = SCREEN
            plane(1, 1, WALL, lambda p: p[..., 2] > FLOOR)
            plane(2, 2, FLOOR, lambda p: (p[..., 1] > WALL))
            plane(3, 2, 0., lambda p: (abs(p[..., 0]) <= DESK[0] / 2) & (abs(p[..., 1]) <= DESK[1] / 2))
            plane(5, 1, -230., lambda p: (abs(p[..., 0]) < 30) & (p[..., 2] > 0) & (p[..., 2] < low))
            plane(5, 2, 6., lambda p: (abs(p[..., 0]) < 110) & (abs(p[..., 1] + 215) < 65))
            plane(5, 1, SCREEN_Y + 1, lambda p: (abs(p[..., 0]) < w / 2 + 7) & (p[..., 2] > low - 14) & (p[..., 2] < low + h + 7))
            plane(4, 1, SCREEN_Y + 2, lambda p: (abs(p[..., 0]) < w / 2) & (p[..., 2] > low) & (p[..., 2] < low + h))
            return thing, spot
        self.thing, self.spot = hit(rays(WIDE, HIGH))
        w, h = WIDE // FINE, HIGH // FINE
        thing, spot = hit(rays(w, h))

        # the pieces of the strips: where, which way they shine
        self.pieces = [(d, i) for d in devices if d.kind == "strip" for i in range(len(d.leds))]
        at = np.array([lifted[d.id][i][0][:3] for d, i in self.pieces]) if self.pieces else np.zeros((0, 3))
        lumens = np.array([.7 * d.width / len(d.leds) for d, _ in self.pieces])
        down = (at[:, 2] < 0) & (at[:, 1] > -DESK[1] / 2)
        aim = np.where(down[:, None], (0., 0., -1.), (0., -1., 0.))
        at = np.where((at[:, 2] > 40)[:, None], at * (1, 0, 1) + (0, -300, 0), at)  # behind the monitor: 70 mm from the wall

        def given(points, normal, sources, aims, shade=None):
            """(points, sources): the share of each source's light that a mm^2 gets, for matt sources."""
            way = points[:, None] - sources[None]
            r2 = np.maximum((way ** 2).sum(-1), 100.)
            leaves, comes = np.einsum("ijk,jk->ij", way, aims), -np.einsum("ijk,k->ij", way, normal)
            found = np.clip(leaves, 0, None) * np.clip(comes, 0, None) / (r2 * r2) / math.pi
            return (found if shade is None else found * shade(points, sources)).astype(np.float32)

        def hidden(points, sources):
            """The desk is between what is above and what is below it, but for the gap at the wall."""
            above, under = points[:, None, 2] > -1, sources[None, :, 2] > -1
            t = np.where(above != under, -sources[None, :, 2] / np.where(above != under, points[:, None, 2] - sources[None, :, 2], 1), 0)
            cross = sources[None] + t[..., None] * (points[:, None] - sources[None])
            return ~((above != under) & (abs(cross[..., 0]) < DESK[0] / 2) & (cross[..., 1] > -DESK[1] / 2 - 1) & (cross[..., 1] < DESK[1] / 2))
        # what the wall and the floor hand on: coarse squares
        def squares(a, b, make, size):
            u, v = np.meshgrid(np.arange(a[0] + size / 2, a[1], size), np.arange(b[0] + size / 2, b[1], size))
            return make(u.ravel(), v.ravel())
        size = 120.
        wall = squares((-1500, 1500), (FLOOR, 900), lambda u, v: np.stack([u, 0 * u + WALL, v], 1), size)
        floor = squares((-1500, 1500), (WALL, 900), lambda u, v: np.stack([u, v, 0 * u + FLOOR], 1), size)
        up3, out3 = np.array((0., 0., 1.)), np.array((0., 1., 0.))
        area = size * size
        on_wall, on_floor = given(wall, out3, at, aim, hidden), given(floor, up3, at, aim, hidden)
        table = np.zeros((h * w, len(self.pieces)), np.float32)
        flat, points = thing.ravel(), spot.reshape(-1, 3)
        tint = {1: .72, 2: .30, 3: .16, 5: .035, 6: .1}
        self.albedo = np.zeros((h * w, 3), np.float32)
        for number, normal in ((1, out3), (2, up3), (3, up3), (5, out3)):
            some = np.flatnonzero(flat == number)
            for part in np.array_split(some, max(1, len(some) // 4000)):
                p = points[part]
                light = given(p, normal, at, aim, hidden) if number != 5 else np.zeros((len(p), len(at)), np.float32)
                if number != 1:
                    light += .72 * area * given(p, normal, wall, np.tile(out3, (len(wall), 1)), hidden) @ on_wall
                if number != 2:
                    light += .30 * area * given(p, normal, floor, np.tile(up3, (len(floor), 1)), hidden) @ on_floor
                table[part] = light * tint[number]
        self.table = table * lumens
        self.soft = thing.reshape(h, w)
        self.shape = h, w

        # lights that one sees themselves: keys, the edge of a mousepad
        self.own, self.count = [], 0
        spots, on_desk = self.spot, self.thing == 3
        self.body = np.zeros((HIGH, WIDE), np.float32)
        for d in devices:
            if d.kind == "strip":
                continue
            _, place = places[d.id]
            inside = on_desk & (abs(spots[..., 0] - place.x) < d.width / 2) & (abs(spots[..., 1] - place.y) < d.height / 2)
            self.body[inside] = .0035 if d.kind == "keyboard" else .0018
            pixels = np.flatnonzero(inside | (on_desk & (abs(spots[..., 0] - place.x) < d.width / 2 + 25) & (abs(spots[..., 1] - place.y) < d.height / 2 + 25)))
            p = spots.reshape(-1, 3)[pixels, :2]
            lights = [np.array([q[-2:] for q in points]) for _, points in scene.on_desk(d, place)]
            if len(lights) == 1:
                edge = np.minimum.reduce([abs(abs(p[:, 0] - place.x) - d.width / 2 + 3), abs(abs(p[:, 1] - place.y) - d.height / 2 + 3)])
                near = np.where((abs(p[:, 0] - place.x) < d.width / 2 + 25) & (abs(p[:, 1] - place.y) < d.height / 2 + 25), .55 * np.exp(-(edge / 2.5) ** 2) + .05 * np.exp(-(edge / 12) ** 2), 0)
                self.own.append((d.id, pixels, np.zeros(len(pixels), int), near.astype(np.float32), 1, None))
                continue
            middle = np.array([light[0] for light in lights])
            away = ((p[:, None] - middle[None]) ** 2).sum(-1)
            first = away.argmin(1)
            dx, dy = (np.abs(p - middle[first])).T
            cap = (dx < 7.6) & (dy < 7.6)
            legend = np.exp(-((dx / 5) ** 4 + (dy / 5) ** 4))
            self.own.append((d.id, pixels, first, (np.where(cap, .035 + .95 * legend, 0)).astype(np.float32), len(lights), np.exp(-away / 22 ** 2).astype(np.float32) * .045))
        self.cells = {d.id: [3 * (led.row * d.columns + led.column) for led in d.leds] for d in devices}
        self.screen = np.zeros((HIGH, WIDE, 3), np.float32)
        s = np.argwhere(self.thing == 4)
        self.corner = (s[:, 1].min(), s[:, 0].min(), s[:, 1].max() + 1, s[:, 0].max() + 1)
        self.on_screen = self.thing == 4
        self.font = {size: ImageFont.truetype(FONT, size) for size in (11, 13, 16, 20, 28)}

    def light(self, frames, id):
        raw = np.frombuffer(frames[id], np.uint8)
        cells = np.array(self.cells[id])
        light = pictures.linear(raw[cells[:, None] + np.arange(3)] / 255.)
        return (light @ STRIP.T if next(d.kind for d in self.devices if d.id == id) == "strip" else light).astype(np.float32)   # the LEDs of a strip are other ones than a screen's

    def see(self, frames, screen=None, says="", note="simulated"):
        """`screen`: a PIL picture as large as corner says, or None for a dark one."""
        lamps = {d.id: self.light(frames, d.id) for d in self.devices if d.id in frames}
        strips = np.concatenate([lamps[d.id] if d.id in lamps else np.zeros((len(d.leds), 3), np.float32) for d in self.devices if d.kind == "strip"] or [np.zeros((0, 3), np.float32)])
        soft = (self.table @ strips).reshape(*self.shape, 3) * 1500 * self.exposure
        night = np.array((.0016, .0018, .0024), np.float32)
        picture = np.zeros((HIGH, WIDE, 3), np.float32)
        for number in (1, 2, 3, 5):  # each surface made fine on its own, so that no light leaks over an edge
            here = self.soft == number
            weight = Image.fromarray(here.astype(np.float32)).resize((WIDE, HIGH), Image.BILINEAR)
            weight = np.maximum(np.asarray(weight), 1e-3)
            mask = self.thing == number
            for c in range(3):
                fine = np.asarray(Image.fromarray(np.where(here, soft[..., c], 0).astype(np.float32)).resize((WIDE, HIGH), Image.BILINEAR)) / weight
                picture[..., c][mask] = fine[mask]
        picture += night * np.select([self.thing == n for n in (1, 2, 3, 5)], [1.5, .8, 1., .35], .2)[..., None]
        flat = picture.reshape(-1, 3)
        dark = self.body.ravel()
        inside = dark > 0
        flat[inside] = flat[inside] * .35 + dark[inside, None] * np.array((.9, .95, 1.1), np.float32)
        for id, pixels, first, near, count, halo in self.own:
            if id in lamps:
                color = lamps[id]
                flat[pixels] += 1.8 * color[first] * near[:, None] + 1.8 * (halo @ color if halo is not None else 0)
        shown = _seen(picture)
        image = Image.fromarray(shown)
        x0, y0, x1, y1 = self.corner
        face = screen if screen is not None else Image.new("RGB", (x1 - x0, y1 - y0), (7, 8, 11))
        whole = Image.new("RGB", (WIDE, HIGH))
        whole.paste(face.resize((x1 - x0, y1 - y0)), (x0, y0))
        image.paste(whole, (0, 0), Image.fromarray(self.on_screen))
        draw = ImageDraw.Draw(image)
        if says:
            draw.text((WIDE / 2, HIGH - 24), says, (225, 225, 230), self.font[16], anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0))
        draw.text((WIDE - 10, 10), note, (130, 130, 138), self.font[11], anchor="ra")
        return image


def _seen(light):
    """An eye that is used to the dark: more light than it can tell apart gets whiter, bit by bit, and keeps its hue."""
    most = light.max(-1, keepdims=True)
    held = np.where(most > .5, .5 + .5 * (1 - np.exp(-(most - .5) / .5)), most)
    colors = light * (held / np.maximum(most, 1e-9))
    colors += np.clip(most - .8, 0, 3) * .1 * (held - colors)
    return (np.clip(pictures.encoded(colors), 0, 1) * 255 + np.random.default_rng(1).random(colors.shape)).clip(0, 255).astype(np.uint8)


def film(path, images, rate=24):
    """`images`: PIL pictures one after another, to an mp4 that every player shows."""
    import subprocess
    run = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDE}x{HIGH}", "-r", str(rate), "-i", "-", "-c:v", "libx264", "-preset", "slow",
                            "-crf", "17", "-tune", "animation", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)
    for image in images:
        run.stdin.write(image.convert("RGB").tobytes())
    run.stdin.close()
    assert run.wait() == 0


def sheet(path, images):
    """Four moments in one picture."""
    out = Image.new("RGB", (2 * WIDE + 6, 2 * HIGH + 6), (0, 0, 0))
    for n, image in enumerate(images[:4]):
        out.paste(image, ((n % 2) * (WIDE + 6), (n // 2) * (HIGH + 6)))
    out.save(path)


def home(look=None):
    """(data of looks.json, the devices) of the user's room, with made-up names: the desk's strip on its rear face and under the other sides, a strip behind the monitor."""
    from v4.core import convert, desk, looks, settings
    def strip(count, length, id):
        return scene.Device(id, "Strip", "strip", length, 10., 1, count, tuple(scene.Led(0, i, (((i + .5) * length / count, 5.),)) for i in range(count)))
    now, long, ring = {"width": 1200, "depth": 600, "devices": []}, strip(87, 4350., "t:desk"), strip(112, 1866., "t:ring")
    entries = [_hung(now, long),
               {"id": ring.id, "on": True, **desk.behind_screen(now, ring, size=(597, 336), y=-300, length=1700)}]
    data = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    keyboard, pad = scene.BLACKWIDOW_V4, scene.GOLIATHUS
    entries += [{"id": pad.id, "on": True, "x": 0, "y": 130, "angle": 0}, {"id": keyboard.id, "on": True, "x": -140, "y": 95, "angle": 0}]
    data["desk"] = {"unit": "cm", "snap": True, "current": "A", "arrangements": {"A": {"width": 1200, "depth": 600, "devices": entries}}}
    data["rooms"] = {"current": "R", "rooms": {"R": {"width": 6000, "depth": 6000, "height": 2500, "things": [
        {"id": "desk", "kind": "desk", "desk": "A", "x": 0, "y": -2630, "angle": 0, "size": [1200, 600, 740]}]}}}
    data, problems = looks.clean(data)
    assert not problems, problems
    if look:
        name = looks.add(data, "Shown", look)
        looks.show(data, name)
    return data, [keyboard, pad, long, ring]


def _hung(now, device):
    from v4.core import desk
    entry = {"id": device.id, "on": True, "length": 4350, **desk.along(now, device, 4350, "under")}
    desk.set_faces(now, device, entry, ["back"])
    return entry
