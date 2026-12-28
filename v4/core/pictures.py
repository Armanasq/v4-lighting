"""Pictures that lie on the desk, reduced to what lights can show, and what each light sees of them.

    name = save(folder(), pack(frames, delays))       frames: (n, height, width, 4) bytes, red green blue alpha in sRGB, not premultiplied
    lying = Lying(load(name), layer["picture"], boxes)
    lying.at(seconds, turns)                          (lights, 4): sRGB, and how much of the light the picture covers

A layer {"pattern": "picture"} says in "picture" which one and how it lies:
    file            the name that save() gave
    x, y            its middle, mm from the middle of the desk
    width, height   of its frame in mm, and angle in degrees clockwise
    fit             contain: all of it in the frame. cover: the frame is full. stretch: both, out of shape
    light           how bright, 0 to 2
    move            still, sway (to and fro over what cover hides, or over a tenth of it), zoom (slowly nearer and back), or left, right,
                    up or down: it goes round and round that way
    seconds         for one round of that
What is missing in it is as in USUAL, and without a width it lies over the whole desk. Each is checked where it is used, so that a value that makes no sense never costs the layer.

The file is kept beside looks.json, under the SHA-256 of what is in it, and never changed. So looks.json, which is written at every step of
a drag and kept 200 steps back, stays small; two profiles can share one; undo and backups need nothing more; and an earlier version of the
app, which doesn't know this layer, leaves both alone. An exported profile carries its files in text, see carried().

Each light shows the mean of the picture over its own area, in amounts of light (linear sRGB). Against the color at its middle, and against
sharpened and stretched ones, that was the best to be told apart and the steadiest in motion; see tests/pictures_check.py for what holds.
"""
import base64
import binascii
import contextlib
import functools
import hashlib
import json
import math
import os
import re
import time
import zlib

import numpy as np

from . import settings

MARK = b"V4 picture 1\n"
SAMPLE = "sunset"           # the name of the one that is always there, see sample()
STILL, MOVING = 160, 96     # pixels on the longer side: 3 for a key where the picture is as wide as a keyboard
FRAMES, SECONDS = 240, 60   # the most that is kept of an animation
BYTES = 4_000_000           # the most of one picture, unpacked
LEAST = .02                 # seconds that a frame shows at least. As in browsers, one that says less gets a tenth of a second
NAME = re.compile(r"[0-9a-f]{32}")
KEY, GRAINS = 19.05, (8., 60.)  # mm: of a light that nothing else says it for, and the least and most
OUTSIDE = 100               # mm beside the picture at which a strip still shows its edge
FITS, WAYS = ("contain", "cover", "stretch"), {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
MOVES = "still", "sway", "zoom", *WAYS
LIMITS = {"x": (-30000, 30000), "y": (-30000, 30000), "width": (20, 10000), "height": (20, 10000), "angle": (0, 360), "light": (0, 2), "seconds": (1, 600)}
USUAL = {"file": SAMPLE, "x": 0., "y": 0., "width": 440., "height": 120., "angle": 0., "fit": "cover", "light": 1., "move": "still", "seconds": 20.}


# Light

def linear(value):
    """Amounts of light from sRGB, both 0 to 1."""
    return np.where(value <= .04045, value / 12.92, ((value + .055) / 1.055) ** 2.4)


def encoded(light):
    light = np.clip(light, 0, 1)
    return np.where(light <= .0031308, light * 12.92, 1.055 * light ** (1 / 2.4) - .055)


_TO_CONES = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])
_TO_LAB = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099], [.0259040371, .7827717662, -.8086757660]])


def oklab(light):
    """Oklab (Björn Ottosson, 2020) of linear sRGB."""
    return np.cbrt(light @ _TO_CONES.T) @ _TO_LAB.T


def from_oklab(lab):
    return (lab @ np.linalg.inv(_TO_LAB).T) ** 3 @ np.linalg.inv(_TO_CONES).T


# The file

class Picture:
    def __init__(self, frames, delays):
        self.frames, self.delays = frames, delays
        self.ends = np.cumsum(delays)

    @functools.lru_cache(maxsize=2)  # noqa: B019  the picture is kept as long as this is
    def sums(self, number):
        """The light from the upper left corner to each corner of a pixel, times alpha, and the alpha: the mean of any box follows from four of them."""
        frame = self.frames[number] / 255.
        light = np.concatenate([linear(frame[..., :3]) * frame[..., 3:], frame[..., 3:]], axis=2)
        return np.pad(light, ((1, 0), (1, 0), (0, 0))).cumsum(0).cumsum(1)

    def number(self, seconds):
        """The frame that shows then."""
        return int(np.searchsorted(self.ends, seconds % self.ends[-1], side="right")) % len(self.ends)


def pack(frames, delays=(1.,)):
    height, width = frames.shape[1:3]
    head = json.dumps({"width": width, "height": height, "space": "sRGB", "alpha": "straight", "delays": [round(float(d), 3) for d in delays]})
    return MARK + head.encode() + b"\n" + zlib.compress(frames.astype(np.uint8).tobytes(), 9)


def unpack(data):
    """The Picture in what pack() made. It may come with a profile from anywhere: raises ValueError, and never takes more than BYTES."""
    if not data.startswith(MARK):
        raise ValueError("this is no picture of V4 Lighting")
    head, _, body = data[len(MARK):].partition(b"\n")
    if len(head) > 20 * FRAMES + 200:
        raise ValueError("damaged")
    try:
        said = json.loads(head)
        width, height, delays = said["width"], said["height"], said["delays"]
    except (ValueError, KeyError, TypeError, RecursionError):
        raise ValueError("damaged") from None
    if not (type(width) is type(height) is int and 1 <= width <= STILL and 1 <= height <= STILL and isinstance(delays, list) and 1 <= len(delays) <= FRAMES
            and all(type(d) in (int, float) and LEAST <= d <= SECONDS for d in delays) and said.get("space") == "sRGB"):
        raise ValueError("damaged")
    size = width * height * 4 * len(delays)
    if size > BYTES:
        raise ValueError("too large")
    try:
        raw = zlib.decompressobj().decompress(body, size + 1)
    except zlib.error:
        raise ValueError("damaged") from None
    if len(raw) != size:
        raise ValueError("damaged")
    return Picture(np.frombuffer(raw, np.uint8).reshape(len(delays), height, width, 4), delays)


def folder(at=None):
    return (at or settings.data()) / "pictures"


def _named(data):
    return hashlib.sha256(data).hexdigest()[:32]


def save(data, at=None):
    """Keep what pack() made, and return its name. Written once and never again: the same picture has the same name."""
    name, where = _named(data), folder(at)
    path = where / name
    if not path.exists():
        where.mkdir(mode=0o700, parents=True, exist_ok=True)
        temp = where / f"{name}.{os.getpid()}.tmp"
        try:
            temp.write_bytes(data)
            settings.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
    return name


def _read(name, at=None):
    """The bytes of a picture that is kept, whole and unchanged, or None."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        return None
    try:
        with open(folder(at) / name, "rb") as file:
            data = file.read(2 * BYTES)
    except OSError:
        return None
    return data if _named(data) == name else None


_known = {}  # {name: Picture} of those used last


@functools.lru_cache
def sample():
    """The sun going down behind the sea, drawn here: what a new picture layer shows until somebody chooses one."""
    x, y = np.meshgrid(np.linspace(-1.2, 1.2, 96), np.linspace(-1, 1, 40))
    def between(at, places, colors):
        return np.stack([np.interp(at, places, [color[i] for color in colors]) for i in range(3)], axis=-1)
    sky = between(y, (-1, -.3, .2), ((38, 24, 120), (214, 40, 110), (255, 128, 20)))
    sea = between(y, (.2, 1), ((170, 60, 60), (4, 30, 90)))
    seen = np.where((y > .2)[..., None], sea, sky)
    glow = np.where(y > .2, np.exp(-(x / (.1 + .25 * (y - .2))) ** 2) * (.6 + .4 * np.sin(38 * np.maximum(y, 0) ** .7)), np.exp(-(np.maximum(np.hypot(x, y - .05) - .24, 0) / .1) ** 2))[..., None]
    seen = seen * (1 - glow) + np.array([255, 214, 90]) * glow
    return Picture(np.dstack([seen, np.full_like(x, 255)]).round().astype(np.uint8)[None], [1.])


def load(name, at=None):
    """The Picture of this name, or None if it is gone or damaged."""
    if name == SAMPLE:
        return sample()
    if name not in _known:
        data = _read(name, at)
        try:
            picture = unpack(data) if data else None
        except ValueError:
            picture = None
        if not picture:
            return None
        while len(_known) >= 8:
            del _known[next(iter(_known))]
        _known[name] = picture
    return _known[name]


def used(looks):
    """The names of the pictures that these profiles show."""
    return list(dict.fromkeys(layer["picture"]["file"] for look in looks for layer in (*look["layers"], *look.get("default", {}).get("layers", ()))
                              if isinstance(layer.get("picture"), dict) and isinstance(layer["picture"].get("file"), str)))


def carried(looks, at=None):
    """{"pictures": {name: its file as text}} to go into a file with these profiles, or {} if they show none."""
    found = {name: base64.b64encode(data).decode() for name in used(looks) if (data := _read(name, at))}
    return {"pictures": found} if found else {}


def bring(raw, at=None):
    """Keep the pictures that a file with profiles carries. Returns how many of those that its profiles show are not here afterwards."""
    said = raw.get("pictures") if isinstance(raw, dict) else None
    looks = [look for look in raw.get("looks", ()) if isinstance(look, dict)] if isinstance(raw, dict) and isinstance(raw.get("looks"), list) else []
    looks = [{"layers": [layer for layer in look["layers"] if isinstance(layer, dict)]} for look in looks if isinstance(look.get("layers"), list)]
    missing = 0
    for name in used(looks):
        text = said.get(name) if isinstance(said, dict) else None
        if isinstance(text, str) and len(text) <= 3 * BYTES:
            with contextlib.suppress(ValueError, binascii.Error):
                data = base64.b64decode(text, validate=True)
                if _named(data) == name:
                    unpack(data)
                    save(data, at)
        missing += not load(name, at)
    return missing


def tidy(at=None, older=86400):
    """Delete the pictures that nothing beside looks.json names any more: no profile, no step to undo, no backup and no damaged file that was put aside."""
    where = folder(at)
    try:
        kept = [path for path in where.iterdir() if time.time() - path.stat().st_mtime > older]
        if not kept:
            return
        texts = b"".join(path.read_bytes() for path in (*where.parent.glob("*.json"), *where.parent.glob("backups/*.json")))
        for path in kept:
            if path.name.partition(".")[0].encode() not in texts:
                path.unlink()
    except OSError:
        return  # what can't be read may name them


# What the lights see

def grain(points):
    """How far apart the lights of a device are, mm: each stands for a square as wide. `points`: [(x, y), ...]"""
    at = np.array(list(dict.fromkeys(points)), float)
    if len(at) < 2:
        return KEY
    some = at[:: max(1, len(at) // 50)]
    far = np.hypot(*(some[:, None] - at).transpose(2, 0, 1))
    far[far < 1] = np.inf
    return float(np.clip(np.median(far.min(1)), *GRAINS))


def checked(said):
    """The settings of a layer's picture, complete and within their limits."""
    said, found = said if isinstance(said, dict) else {}, {}
    for key, usual in USUAL.items():
        value = said.get(key, usual)
        if key in LIMITS:
            fine = type(value) in (int, float) and math.isfinite(value)
            found[key] = min(max(float(value), LIMITS[key][0]), LIMITS[key][1]) if fine else usual
        else:
            found[key] = value if isinstance(value, str) and (key == "file" or value in {"fit": FITS, "move": MOVES}[key]) else usual
    return found


class Lying:
    """A picture as it lies under some lights. `boxes`: (number of the light, x, y, width, height, angle, along) for each area that a light has, in mm and
    degrees; a light with several shows their mean. `along`: a strip, which shows the edge of the picture also from a little beside it."""
    def __init__(self, picture, said, boxes, lights):
        self.picture, self.said = picture, checked(said)
        s = self.said
        self.light, x, y, wide, high, turned, along = (np.array(column, float) for column in zip(*boxes))
        self.light, self.lights = self.light.astype(int), lights
        self.shares = np.maximum(np.bincount(self.light, minlength=lights), 1)[:, None]
        self.single = np.array_equal(self.light, np.arange(lights))  # each light has one area
        turn, own = math.radians(s["angle"]), np.radians(turned - s["angle"])
        c, d = math.cos(turn), math.sin(turn)
        self.x, self.y = (x - s["x"]) * c + (y - s["y"]) * d, (y - s["y"]) * c - (x - s["x"]) * d
        # ponytail: a box that lies aslant in the picture counts as an upright one as wide and as high as it is on average. Exact at right angles
        self.wide, self.high = np.hypot(wide * np.cos(own), high * np.sin(own)), np.hypot(wide * np.sin(own), high * np.cos(own))
        for at, size, half in ((self.x, self.wide, s["width"] / 2), (self.y, self.high, s["height"] / 2)):
            inner = np.maximum(half - size / 2, 0)
            near = (along > 0) & (np.abs(at) - half < OUTSIDE)
            at[near] = np.clip(at, -inner, inner)[near]
        height, width = picture.frames.shape[1:3]
        scales = s["width"] / width, s["height"] / height
        self.scale = scales if s["fit"] == "stretch" else 2 * ((min if s["fit"] == "contain" else max)(scales),)  # mm for a pixel, across and down
        self.moves, self.last = s["move"] != "still", (None, None)

    def at(self, seconds, turns):
        """What each light shows then: red, green and blue as sent to it, 0 to 1, and how much of its area the picture covers. `seconds` for the
        frames of an animation, `turns` for the way that the picture moves, in rounds of it."""
        number = self.picture.number(seconds)
        if not self.moves and self.last[0] == number:
            return self.last[1]
        found = self._seen(self.picture.sums(number), turns)
        self.last = number, found
        return found

    def _seen(self, sums, turns):
        s, (height, width) = self.said, (sums.shape[0] - 1, sums.shape[1] - 1)
        frame, size, shift, zoom = (s["width"], s["height"]), (width * self.scale[0], height * self.scale[1]), [0., 0.], 1.
        swing = .5 - .5 * math.cos(2 * math.pi * turns)  # 0 to 1 and back, without a stop
        if s["move"] == "zoom":
            zoom = 1 + .3 * swing
        elif s["move"] == "sway":
            over = [max(0., a - b) for a, b in zip(size, frame)]
            if max(over) < 1:  # all of it is there already
                zoom, over = 1.1, [.1 * a for a in size]
            shift = [(.5 - swing) * o if o == max(over) else 0. for o in over]
        round_ = WAYS.get(s["move"])
        edges = []
        for axis, (at, half) in enumerate(((self.x, self.wide / 2), (self.y, self.high / 2))):
            low, high = (np.clip(end, -frame[axis] / 2, frame[axis] / 2) for end in (at - half, at + half))
            mm = self.scale[axis] * zoom
            offset = (width, height)[axis] / 2
            if round_ and round_[axis]:
                offset -= round_[axis] * (turns % 1) * (width, height)[axis]
            edges.append([(end - shift[axis]) / mm + offset for end in (low, high)])
        (left, right), (top, bottom) = edges
        around = [bool(round_ and round_[axis]) for axis in (0, 1)]
        a, b, c, d = _sum(sums, np.concatenate((right, left, right, left)), np.concatenate((bottom, bottom, top, top)), around).reshape(4, -1, 4)
        total = (a - b - c + d) * (self.scale[0] * self.scale[1] * zoom ** 2 / (self.wide * self.high))[:, None]
        if not self.single:
            part, total = total, np.zeros((self.lights, 4))
            np.add.at(total, self.light, part)
            total /= self.shares
        alpha = np.clip(total[:, 3:], 0, 1)
        light = np.where(alpha > 1e-6, total[:, :3] / np.maximum(alpha, 1e-6), 0) * s["light"]
        light /= np.maximum(light.max(1, keepdims=True), 1)  # too much light keeps its hue
        return np.concatenate([encoded(light), alpha], axis=1).astype(np.float32)


def _sum(sums, x, y, around):
    """The light from the upper left corner of the picture to these places, exact also between pixels. `around`: whether it repeats that way."""
    height, width = sums.shape[0] - 1, sums.shape[1] - 1
    (nx, x), (ny, y) = (np.divmod(at, size) if again else (None, np.clip(at, 0, size)) for at, size, again in ((x, width, around[0]), (y, height, around[1])))

    flat = sums.reshape(-1, 4)

    def to(x, y):
        i, j = np.minimum(x.astype(int), width - 1), np.minimum(y.astype(int), height - 1)
        u, v, at = (x - i)[:, None], (y - j)[:, None], j * (width + 1) + i
        upper, lower = (flat.take(at + down, axis=0) * (1 - u) + flat.take(at + down + 1, axis=0) * u for down in (0, width + 1))
        return upper + (lower - upper) * v
    found = to(x, y)
    if around[0]:
        found = found + nx[:, None] * to(np.full_like(x, width), y)
    if around[1]:
        found = found + ny[:, None] * to(x, np.full_like(y, height))
    return found


# Colors

def palette(picture, least=3, most=8):
    """The colors that make up a picture, 3 to 8 as 0xRRGGBB, from the strongest to the least: groups in Oklab, where equal distances look equal.
    Those that look alike are one, and black is left out, as lights can't show it."""
    pixels = picture.frames.reshape(-1, 4)
    pixels = pixels[:: max(1, len(pixels) // 6000)]
    pixels = pixels[pixels[:, 3] > 127, :3] / 255.
    lab = oklab(linear(pixels)) if len(pixels) else np.zeros((0, 3))
    seen = lab[lab[:, 0] > .2]
    lab = seen if len(seen) else np.array([[1., 0, 0]])
    weight = .3 + np.hypot(lab[:, 1], lab[:, 2]) * 4  # a small red boat matters more than as much gray
    # The first centers: the heaviest place, then each time where it is farthest from all others. No chance in it, so the same picture gives the same colors
    centers = [lab[np.argmin(((lab - np.average(lab, axis=0, weights=weight)) ** 2).sum(1))]]
    for _ in range(most - 1):
        far = np.min([((lab - c) ** 2).sum(1) for c in centers], axis=0)
        centers.append(lab[np.argmax(far * weight)])
    centers = np.array(centers)
    for _ in range(20):
        group = ((lab[:, None] - centers) ** 2).sum(2).argmin(1)
        sizes = np.bincount(group, weights=weight, minlength=len(centers))
        moved = np.stack([np.bincount(group, weights=weight * lab[:, i], minlength=len(centers)) for i in range(3)], axis=1) / np.maximum(sizes, 1e-9)[:, None]
        centers = np.where(sizes[:, None] > 0, moved, centers)
    groups = [(size, center) for size, center in zip(sizes, centers) if size > 0]
    while len(groups) > least:  # those that look alike become one, and what is hardly there goes
        pairs = [(math.dist(a[1], b[1]), i, j) for i, a in enumerate(groups) for j, b in enumerate(groups) if i < j]
        near, i, j = min(pairs)
        if near >= .09:
            break
        a, b = groups[i], groups[j]
        groups = [g for n, g in enumerate(groups) if n not in (i, j)] + [(a[0] + b[0], (a[0] * a[1] + b[0] * b[1]) / (a[0] + b[0]))]
    groups.sort(key=lambda g: -g[0])
    groups = [g for n, g in enumerate(groups) if n < least or g[0] > .01 * sizes.sum()]
    strongest = groups[0][1]
    while len(groups) < least:  # one or two colors only: darker ones of the first between them
        groups.append((0, strongest * (1 - .25 * len(groups))))
    return [int.from_bytes(bytes(np.round(encoded(from_oklab(center)) * 255).astype(int).tolist()), "big") for _, center in groups]
