#!/usr/bin/env python3
"""The desk in a dark room as one sees it from behind the chair, with what the real lights could show and no more. A picture made by calculation, no photograph.

    chair = Chair()                              the room of the films: desk 1200 x 600, strip on its rear face and under it, strip behind a 27 inch monitor, a keyboard
    play = Play(layers, press=[(second, key)])   the app's own Player with these layers. play.lights(t) are the colors as they are seen at second t
    image = chair.picture(play.lights(t))        (720, 960, 3) bytes

What is true to the hardware: the strips take one picture each 41 ms and show it 50 ms later, in at most 13 runs of one color, fitted by the driver's own code; each LED gives a
place of a matt surface d^2 / (r^2 + d^2)^2 of its light, d the distance (70 mm to the wall); light adds up as light; the wall lights the desk once more (one bounce); the keys show 60
pictures a second. What is assumed: a white matt wall, both strips equally strong for each mm and with the LEDs of a WS2812B, a camera whose exposure stays the same through a film, a black room, and nobody on the chair.
"""
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)] if str(ROOT) not in sys.path else []
from v4.core import convert, desk, layout, looks, scene, settings  # noqa: E402
from v4.devices.network import banlanx  # noqa: E402
from v4.devices.network.light import LINEAR  # noqa: E402
from v4.engine import player  # noqa: E402

DESK, RING = "t:desk", "t:ring"
WIDTH, DEPTH, WALL, FLOOR = 1200., 600., -375., -740.   # mm: the wall is 70 behind both strips, the floor 740 below the top of the desk
KEYS = -40., 170.                                       # the middle of the keyboard on the desk
ROWS, COLUMNS = 720, 960
EYE, PITCH, ACROSS = (0., 1000., 480.), math.radians(-21), math.radians(80)   # where the camera is, how far down it looks and how wide
PICTURE, SEEN = .041, .05                               # seconds from one picture of a strip to the next, and until it shows
# From the light of a strip to that of this picture. Its red, green and blue have these places in the CIE diagram and give .30, .55 and .15 of the brightness of
# white (WS2812B, 622, 525 and 468 nm; its data sheets differ by a tenth). Colors that a screen cannot show are cut off
_AT, _PART = np.array([(.69, .31), (.17, .71), (.13, .07)]), np.array((.30, .55, .15))
_XYZ = np.stack([_AT[:, 0], _AT[:, 1], 1 - _AT.sum(axis=1)]) / _AT[:, 1] * _PART
STRIP = np.array([[3.2406, -1.5372, -.4986], [-.9689, 1.8758, .0415], [.0557, -.2040, 1.0570]]) @ _XYZ
LIGHT = np.frombuffer(LINEAR, np.uint8) / 255.


def on_wall(sent):
    """The light of a white wall, as amounts of a screen's red, green and blue, from colors as they are sent to a strip, 0 to 1: with the steps of its LEDs."""
    return LIGHT[np.round(255 * np.clip(sent, 0, 1)).astype(int)] @ STRIP.T


def uv(light):
    """The place of a color in the CIE 1976 diagram, u' and v'. D65, the white of a screen, is at D65."""
    x, y, z = np.moveaxis(np.asarray(light) @ np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]).T, -1, 0)
    return np.stack([4 * x, 9 * y], axis=-1) / (x + 15 * y + 3 * z)[..., None]


D65 = np.array((.1978, .4683))


def off_white(sent, least=.08):
    """(how many of these colors are at least that bright, how far the farthest of them is from D65 on a white wall)."""
    light = on_wall(sent)
    light = light[light @ (.2126, .7152, .0722) > least]
    return len(light), float(np.linalg.norm(uv(light) - D65, axis=1).max()) if len(light) else math.inf


def strip(count, length, id):
    return scene.Device(id, "Strip", "strip", length, 10., 1, count, tuple(scene.Led(0, i, (((i + .5) * length / count, 5.),)) for i in range(count)))


BOARD, UNDER, BEHIND = scene.BLACKWIDOW_V4, strip(87, 4350, DESK), strip(112, 1706, RING)


def data(layers, ring=True, under=True):
    """looks.json of this desk with a profile of these layers."""
    now = {"width": WIDTH, "depth": DEPTH, "devices": []}
    found = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    entries = [{"id": BOARD.id, "on": True, "x": KEYS[0], "y": KEYS[1], "angle": 0}]
    if under:
        entry = {"id": DESK, "on": True, "length": 4350, **desk.along(now, UNDER, 4350, "under")}
        desk.set_faces(now, UNDER, entry, ("back",))
        entries.append(entry)
    if ring:
        entries.append({"id": RING, "on": True, **desk.behind_screen(now, BEHIND, y=-DEPTH / 2 - 5)})
    found["desk"] = {"unit": "cm", "snap": True, "current": "A", "arrangements": {"A": {"width": WIDTH, "depth": DEPTH, "devices": entries}}}
    looks.show(found, looks.add(found, "Film", layers))
    found, problems = looks.clean(found)
    assert not problems, problems
    return found


class Play:
    """What the lights show, by the app's own code. `lead`: whether the engine is told how late the strips are, as the service does. `step`: seconds from one picture of the engine to the next."""
    def __init__(self, layers, press=(), locked=lambda t: False, music=None, ring=True, under=True, lead=True, start=0., step=1 / 60):
        self.player, self.data = player.Player(), data(layers, ring, under)
        self.player.listen = lambda wanted: None    # the keys and the sound of this computer are not read
        self.devices = [BOARD] + [UNDER] * under + [BEHIND] * ring
        self.leads = {d.id: PICTURE + SEEN if lead and d.kind == "strip" else 0. for d in self.devices}
        self.player.arrange(self.data, self.devices, self.leads)
        self.press, self.locked, self.music = sorted(press), locked, music
        self.step, self.at, self.sent, self.shown, self.borders = step, start, {}, {}, {DESK: [], RING: []}
        self.next, self.queue, self.frames = start, [], None

    def lights(self, t):
        """{device id: (lights, 3) of light, 0 to 1} as seen at second t. Ask for one moment after the other."""
        while self.at <= t + 1e-9:
            now = self.at
            while self.press and self.press[0][0] <= now:
                self.player.press(self.press.pop(0)[1])
            if self.music:
                self.player.sources["sound"] = self.music(now)
            self.player.locked = self.locked(now)
            self.frames = self.player.frames(1000 + now)
            if now >= self.next - 1e-9:
                self.next = now + PICTURE
                self.queue.append((now + PICTURE + SEEN, {d.id: self.fitted(d) for d in self.devices if d.kind == "strip"}))
            self.at += self.step
        while self.queue and self.queue[0][0] <= t:
            self.shown.update(self.queue.pop(0)[1])
        colors = np.frombuffer(self.frames[BOARD.id], np.uint8).reshape(BOARD.rows, BOARD.columns, 3)
        self.shown[BOARD.id] = LIGHT[np.array([colors[led.row, led.column] for led in BOARD.leds])]
        return {d.id: self.shown.get(d.id, np.zeros((len(d.leds), 3))) for d in self.devices}

    def fitted(self, device):
        """What the driver would send: at most 13 runs of one color."""
        colors = list(map(tuple, np.frombuffer(self.frames[device.id], np.uint8).reshape(-1, 3).tolist()))
        self.sent[device.id] = banlanx.fitted(colors, banlanx.most(len(colors)), self.borders[device.id])
        return LIGHT[np.array(self.sent[device.id], int)]


def flashes(light, rate):
    """The largest share of the lights that flash more than three times within one second, by the words of WCAG 2.2, 2.3.1: a flash is a pair of opposite changes of
    10 % or more of the most brightness, the darker one below 80 %. light: (pictures, lights) of brightness, 0 to 1."""
    turns = [[] for _ in range(light.shape[1])]
    for n, one in enumerate(light.T):
        low = high = one[0]
        way = 0
        for i, v in enumerate(one):
            low, high = min(low, v), max(high, v)
            if way >= 0 and high - v >= .1 and v < .8 and high > .1:
                turns[n].append(i)
                way, low, high = -1, v, v
            elif way <= 0 and v - low >= .1 and low < .8:
                turns[n].append(i)
                way, low, high = 1, v, v
    return max((sum(sum(i <= t < i + rate for t in one) > 6 for one in turns) / len(turns) for i in range(0, max(1, len(light) - rate), max(1, rate // 4))), default=0.)


def spread(points, normal, lamps, aim):
    """(points, lamps): what a matt surface at `points` with this normal gets from each lamp that shines along `aim` as a matt one does, for 1 mm of strip."""
    way = points[:, None, :] - lamps[None]
    far = (way ** 2).sum(-1)
    return np.maximum(way @ aim, 0) * np.maximum(-(way @ normal), 0) / np.maximum(far, 1) ** 2


class Face:
    """A flat surface as a raster of light, and which pixel sees which place of it."""
    def __init__(self, corner, across, down, columns, rows):
        self.corner, self.across, self.down, self.columns, self.rows = np.array(corner, float), np.array(across, float), np.array(down, float), columns, rows
        a, b = np.meshgrid((np.arange(columns) + .5) / columns, (np.arange(rows) + .5) / rows)
        self.points = self.corner + a.reshape(-1, 1) * self.across + b.reshape(-1, 1) * self.down
        self.normal = np.cross(self.across, self.down) / np.linalg.norm(np.cross(self.across, self.down))
        self.cell = np.linalg.norm(self.across) * np.linalg.norm(self.down) / columns / rows

    def hit(self, rays):
        """(distance, a, b) of where the rays from the eye meet it. Infinite if they do not."""
        with np.errstate(divide="ignore", invalid="ignore"):
            far = ((self.corner - EYE) @ self.normal) / (rays @ self.normal)
            place = np.array(EYE) + rays * far[:, None] - self.corner
            a, b = place @ self.across / (self.across @ self.across), place @ self.down / (self.down @ self.down)
        good = (far > 0) & (a >= 0) & (a <= 1) & (b >= 0) & (b <= 1)
        return np.where(good, far, np.inf), a, b

    def look(self, a, b, light):
        """The light at these places, between the middles of the cells."""
        x, y = np.clip(a * self.columns - .5, 0, self.columns - 1.001), np.clip(b * self.rows - .5, 0, self.rows - 1.001)
        i, j, u, v = x.astype(int), y.astype(int), (x % 1)[:, None], (y % 1)[:, None]
        light = light.reshape(self.rows, self.columns, 3)
        return (light[j, i] * (1 - u) + light[j, i + 1] * u) * (1 - v) + (light[j + 1, i] * (1 - u) + light[j + 1, i + 1] * u) * v


class Chair:
    def __init__(self, gain=1., ring=True):
        self.gain = gain
        place = {d.id: np.array([p[0][:3] for p in light]) for d, light in self._places(ring).items()}
        self.under, self.ring = place[DESK], place.get(RING, np.zeros((0, 3)))
        rear = self.under[:, 1] < -DEPTH / 2
        self.faces = {
            "wall": Face((-2000, WALL, 1000), (4000, 0, 0), (0, 0, -1740), 500, 217),
            "floor": Face((-2000, WALL, FLOOR), (4000, 0, 0), (0, 1500, 0), 200, 75),
            "top": Face((-WIDTH / 2, -DEPTH / 2, 0), (WIDTH, 0, 0), (0, DEPTH, 0), 120, 60),
            "edge": Face((-WIDTH / 2, DEPTH / 2, 0), (WIDTH, 0, 0), (0, 0, -25), 60, 2)}
        if ring:
            self.faces["screen"] = Face((-305, -DEPTH / 2 + 45, 454), (610, 0, 0), (0, 0, -352), 2, 2)
        back, down = np.array((0., -1, 0)), np.array((0., 0, -1))
        wall, floor = self.faces["wall"], self.faces["floor"]
        dark = wall.points[:, 2] < -20   # the rear strip lights the wall below the desk too; the pieces under the desk light it only from the side
        long = 4350 / len(self.under), 1706 / max(len(self.ring), 1)
        self.given = {
            "wall": np.hstack([spread(wall.points, wall.normal, self.under, back) * rear * long[0] + spread(wall.points, wall.normal, self.under, down) * ~rear * dark[:, None] * long[0],
                               spread(wall.points, wall.normal, self.ring, back) * long[1]]).astype(np.float32),
            "floor": np.hstack([spread(floor.points, floor.normal, self.under, down) * ~rear * long[0], np.zeros((len(floor.points), len(self.ring)))]).astype(np.float32)}
        small = Face(wall.corner, wall.across, wall.down, 50, 30)
        above = small.points[:, 2] > 0
        self.small = np.stack([np.clip(((small.points - wall.corner) @ side / (side @ side) * n).astype(int), 0, n - 1) for side, n in ((wall.across, wall.columns), (wall.down, wall.rows))])
        self.bounce = {name: (spread(self.faces[name].points, self.faces[name].normal, small.points, wall.normal) * small.cell * above * .8 / math.pi).astype(np.float32) for name in ("top",)}
        self._look()

    @staticmethod
    def _places(ring):
        from v4.core import room
        found, devices = data([{"pattern": "sync", "colors": [0xFFFFFF]}], ring), [UNDER] + [BEHIND] * ring
        lifted = room.lifted(found, devices)
        return {d: lifted[d.id] for d in devices}

    def _look(self):
        x, y = np.meshgrid((np.arange(COLUMNS) + .5) / COLUMNS * 2 - 1, 1 - (np.arange(ROWS) + .5) / ROWS * 2)
        a, b = x.ravel() * math.tan(ACROSS / 2), y.ravel() * math.tan(ACROSS / 2) * ROWS / COLUMNS
        c, s = math.cos(PITCH), math.sin(PITCH)
        rays = np.stack([a, -c + b * s, s + b * c], axis=1)  # ahead is -y
        hits = {name: face.hit(rays) for name, face in self.faces.items()}
        far = np.stack([hit[0] for hit in hits.values()])
        nearest = np.where(np.isfinite(far.min(axis=0)), far.argmin(axis=0), -1)
        self.sees = {name: (np.flatnonzero(nearest == n), hits[name][1][nearest == n], hits[name][2][nearest == n]) for n, name in enumerate(self.faces)}
        at, a, b = self.sees["top"]                       # the keyboard lies on the desk
        x, y = a * WIDTH - WIDTH / 2, b * DEPTH - DEPTH / 2
        spots = np.array([p[0] for _, p in scene.on_desk(BOARD, scene.Place(*KEYS))])
        wide = {(row, column): size for _, row, column, _, size, *_ in layout.KEYS}
        body = (np.abs(x - KEYS[0]) < BOARD.width / 2) & (np.abs(y - KEYS[1]) < BOARD.height / 2)
        inside = np.flatnonzero(body)
        half = np.array([9.5 * max(1., wide.get((led.row, led.column), 1.)) for led in BOARD.leds])
        away = np.stack([np.abs(x[inside, None] - spots[:, 0]) / half, np.abs(y[inside, None] - spots[:, 1]) / 9.5], axis=-1).max(axis=-1)
        key = away.argmin(axis=1)
        near = away[np.arange(len(inside)), key]
        self.keys = at[inside], key, np.clip(1.15 - near, 0, 1) ** .7 * (near < 1.6), np.where(near < .82, .06, .02)
        self.spots = spots

    def light(self, lights):
        """{face: light of each cell}."""
        lamps = np.vstack([lights[DESK], lights.get(RING, np.zeros((0, 3)))]).astype(np.float32)
        found = {name: given @ lamps * 70 / (math.pi / 2) for name, given in self.given.items()}  # 1 is what an endless line of full light gives right in front of it, 70 away
        small = found["wall"].reshape(self.faces["wall"].rows, self.faces["wall"].columns, 3)[self.small[1], self.small[0]]
        for name, given in self.bounce.items():
            found[name] = given @ small
        return found

    def picture(self, lights, screen=(.004, .005, .007), text="", title="simulated"):
        found, out = self.light(lights), np.zeros((ROWS * COLUMNS, 3), np.float32)
        color = {"wall": (.85, .84, .82), "floor": (.42, .36, .30), "top": (.16, .13, .11), "edge": (.05, .04, .035)}
        for name, (at, a, b) in self.sees.items():
            if name == "screen":
                edge = np.minimum(np.minimum(a, 1 - a) * 610, np.minimum(b, 1 - b) * 352) < 7
                out[at] = np.where(edge[:, None], .003, np.array(screen, np.float32).reshape(-1, 3) if np.ndim(screen) == 1 else screen(a, b))
            elif name in found:
                out[at] = self.faces[name].look(a, b, np.maximum(found[name] @ STRIP.T, 0)) * np.array(color[name], np.float32) * self.gain + .0012
            else:
                out[at] = .0025
        at, key, share, body = self.keys
        out[at] = out[at] * .35 + lights[BOARD.id][key] * share[:, None] * .9 + body[:, None] * .02
        seen = 1 - np.exp(-1.6 * out)                    # a camera that does not cut off what is bright
        seen = np.clip(np.where(seen < .0031308, 12.92 * seen, 1.055 * np.maximum(seen, 1e-9) ** (1 / 2.4) - .055), 0, 1)
        return self.written((seen * 255 + .5).astype(np.uint8).reshape(ROWS, COLUMNS, 3), text, title)

    @staticmethod
    def written(image, text, title):
        from PIL import Image, ImageDraw, ImageFont
        image = Image.fromarray(image)
        draw, font = ImageDraw.Draw(image), lambda size: ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
        draw.text((14, ROWS - 26), title, font=font(14), fill=(150, 150, 150))
        if text:
            draw.text((COLUMNS / 2, 26), text, font=font(21), fill=(205, 205, 205), anchor="ma")
        return np.asarray(image)


def _drawn(job):
    chair, (lights, more) = job
    return CHAIRS[chair].picture(lights, **more)


CHAIRS = {}


def drawn(jobs, workers=8, **chair):
    """The pictures of [(lights, {more for picture()}), ...], drawn side by side."""
    from multiprocessing import Pool
    said = tuple(sorted(chair.items()))
    CHAIRS[said] = Chair(**chair)   # once, before the others are made of this process
    with Pool(workers) as pool:
        yield from pool.imap(_drawn, ((said, job) for job in jobs), chunksize=4)


def film(path, frames, rate=30, sound=None, quality=21):
    """Write the pictures as mp4. `sound`: a wav file."""
    import subprocess
    out = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{COLUMNS}x{ROWS}", "-r", str(rate), "-i", "-", *(["-i", str(sound)] if sound else []),
                            "-c:v", "libx264", "-preset", "slow", "-crf", str(quality), "-pix_fmt", "yuv420p", *(["-c:a", "aac", "-b:a", "128k", "-shortest"] if sound else []), "-movflags", "+faststart", str(path)],
                           stdin=subprocess.PIPE)
    for image in frames:
        out.stdin.write(image.tobytes())
    out.stdin.close()
    if out.wait():
        raise RuntimeError("ffmpeg failed")


def sheet(path, images):
    """Four moments in one picture."""
    from PIL import Image
    Image.fromarray(np.vstack([np.hstack(images[:2]), np.hstack(images[2:4])])).resize((1440, 1080), Image.LANCZOS).save(path)
