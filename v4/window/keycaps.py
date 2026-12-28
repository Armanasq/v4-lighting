"""The shape of a device: where its lights are pressed, and the pictures its surface is drawn from.

Everything comes from the device's own list of lights, so a device the app has never seen gets a picture too.
Sizes are millimetres from the device's back left corner.
"""
import contextlib
import ctypes
import functools
import hashlib
import json
import os
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PySide6.QtCore import QRectF, Qt, qVersion
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter

from ..core.layout import KEY_AT, KEYS, TYPING, USAGES
from ..core.layout_titan import KEYS as TITAN
from ..core.scene import TITAN_KEYBOARD
from . import bodies

NONE = 0xFFFF  # a spot without a light
KEPT = 16      # devices whose pictures stay on the disk, about 1 MB each
COLUMNS = 23   # of the frames of devices/backends/lamparray.py, which keep the keys in the places of core/layout.py
_WIDTHS = {(row, column): (label, x, width) for label, row, column, x, width, *_ in KEYS}


@dataclass(frozen=True)
class Spot:
    """One light as something to point at. Only a key has a cap and letters."""
    light: int
    name: str
    x: float
    y: float
    w: float
    h: float
    cap: bool = False
    letters: str = ""


def _typed(user, layout):
    """{place: the letter or sign that this layout types at that key}. Only Latin ones: a keyboard for Russian or Persian shows Latin ones too."""
    found = {}
    for scan, place in TYPING.items():
        key = user.MapVirtualKeyExW(scan, 1, layout)  # 1: scan code to virtual key
        char = chr(user.MapVirtualKeyExW(key, 2, layout) & 0x7FFFFFFF) if key else ""  # 2: virtual key to its character; the top bit: a dead key
        if char and " " < char < "\u0250" and char.isprintable():
            found[place] = char
    return found


@functools.lru_cache(1)
def _printed():
    """What is printed on the typing keys, as far as Windows tells by the user's layout: a German keyboard has Z where a US one has Y."""
    if sys.platform != "win32":
        return {}
    user = ctypes.WinDLL("user32")
    user.GetKeyboardLayout.restype = ctypes.c_void_p
    user.GetKeyboardLayout.argtypes = [ctypes.c_uint32]
    user.MapVirtualKeyExW.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    return _typed(user, user.GetKeyboardLayout(0))


def ours(device):
    """Whether the keys are laid out and numbered as core/layout.py says, so that they have names."""
    return device.kind == "keyboard" and _WIDTHS.keys() <= {(led.row, led.column) for led in device.leds}


def _named_keys(device):
    at = {(led.row, led.column): led.points[0] for led in device.leds}
    key, line = at[3, 8][0] - at[3, 7][0], at[4, 3][1] - at[3, 3][1]
    for light, led in enumerate(device.leds):
        (x, y), place = led.points[0], (led.row, led.column)
        if place in _WIDTHS:
            label, _, width = _WIDTHS[place]
            yield Spot(light, KEY_AT[place], x - width * key / 2, y - line / 2, width * key, line, True, _printed().get(place, label))
        elif led.row == 0:
            yield Spot(light, f"Media key {led.column - 17}", x - key / 2 + 2.4, y - .8, key - 4.8, 8.6, True)
        else:
            yield _beside(device, light, led, f"Side light {light - len(KEYS) - 3}", 9.)


def _beside(device, light, led, name, size):
    """A light without a key. On the edge of the device its spot reaches inward."""
    x, y = led.points[0]
    return Spot(light, name, min(max(x - size / 2, 0), device.width - size), min(max(y - size / 2, 0), device.height - size), size, size)


def _keys_by_place(device):
    """Keys of which only the middle is known: each reaches to its neighbors in the row."""
    names = {(x, y): label for label, x, y in TITAN.values()} if device.id.startswith(TITAN_KEYBOARD.id) else {}
    rows = {}
    for light, led in enumerate(device.leds):
        x, y = led.points[0]
        rows.setdefault(round(y / 5), []).append((x, y, light))
    heights = sorted(min(y for _, y, _ in row) for row in rows.values())
    steps = sorted(b - a for a, b in zip(heights, heights[1:]) if b - a > 8) or [19.]
    tall = min(19.05, steps[len(steps) // 2])
    for row in rows.values():
        row.sort()
        for (x, y, light), half in zip(row, _halves([x for x, _, _ in row])):
            # A laptop of an unknown model says which key each light is, not what is printed on it: a US board is assumed
            label = names.get((x, y)) or (KEY_AT.get(USAGES.get(device.leds[light].column), "") if device.id.startswith(TITAN_KEYBOARD.id) else "")
            printed = _printed().get(USAGES.get(device.leds[light].column), label) if label else label
            yield Spot(light, label or f"Key {light + 1}", x - half, y - tall / 2, 2 * half, tall, True, printed)


def _halves(places):
    """Half the width of each key of a row, from where their middles are."""
    steps = [b - a for a, b in zip(places, places[1:])]
    even = len(steps) > 1 and max(steps) - min(steps) < 1  # a grid, as of a keypad: no key in it is a wide one
    halves = []
    for i in range(len(places)):
        gaps = steps[max(0, i - 1):i + 1] or [19.05]
        # Usual keys are up to 19 mm wide. One with more room than a gap between blocks is a wide key, and keeps
        # clear of its nearest neighbor's usual size.
        halves.append(min(min(gaps) / 2, 9.5) if even or min(gaps) < 28 else min(min(gaps) - 9.5, 62.))
    for i, step in enumerate(steps):  # no two of them lie over each other
        if halves[i] + halves[i + 1] > step:
            wide = i if halves[i] > halves[i + 1] else i + 1
            halves[wide] = max(step / 2, step - halves[2 * i + 1 - wide])
            halves[2 * i + 1 - wide] = min(halves[2 * i + 1 - wide], step - halves[wide])
    return halves


def spots(device):
    """What of the device can be pointed at, one entry per light, in the order of its lights."""
    if ours(device):
        return list(_named_keys(device))
    if device.kind in ("keyboard", "keypad") and len(device.leds) > 20:
        return sorted(_keys_by_place(device), key=lambda spot: spot.light)
    if len(device.leds) == 1:  # one color for the whole device
        return [Spot(0, "Light", 0, 0, device.width, device.height)]
    return [_beside(device, i, led, f"Light {i + 1}", min(12., device.height)) for i, led in enumerate(device.leds)]


def radius(device):
    """How round the corners of its box are. What is rounder than that has its outline drawn, see bodies.py."""
    return {"mouse": 6., "mousepad": 9., "headset": 4., "strip": min(device.height / 2, 5.)}.get(device.kind, 7.)


def _pixels(picture):
    return np.frombuffer(picture.constBits(), np.uint8).reshape(picture.height(), picture.width(), 4)[..., 0].copy()


def _blur(picture, reach):
    for axis in (0, 1) * 3:
        padded = np.pad(picture, [(reach, reach) if a == axis else (0, 0) for a in (0, 1)], mode="edge")
        total = np.cumsum(padded, axis, dtype=np.float64)
        total = total.swapaxes(0, axis)
        picture = ((total[2 * reach:] - total[:-2 * reach]) / (2 * reach)).swapaxes(0, axis)
    return picture


def image(array):
    array = np.ascontiguousarray(array)
    return QImage(array.tobytes(), array.shape[1], array.shape[0], array.shape[1] * 3, QImage.Format_RGB888).copy()


def _file(device, family):
    """Where the pictures of this device are kept. Its name changes with all that they are made of."""
    here = Path(__file__).parent
    made = [path.read_bytes() for path in (here / "keycaps.py", here / "bodies.py", *sorted((here / "fonts").glob("*.ttf")))]
    digest = hashlib.sha256(b"".join(made) + repr((device, spots(device), family, qVersion(), sys.byteorder)).encode()).hexdigest()[:24]
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "v4-lighting" / f"pictures-{digest}"


def _load(path):
    """The pictures in this file, or None if it is not there or damaged."""
    try:
        data = path.read_bytes()
        if hashlib.sha256(data[32:]).digest() != data[:32]:  # Qt would believe any sizes and crash
            return None
        head, _, body = data[32:].partition(b"\n")
        body, found, at = zlib.decompress(body), {}, 0
        for name, width, height, line, form in json.loads(head):
            found[name] = QImage(body[at:at + line * height], width, height, line, QImage.Format(form)).copy()
            at += line * height
        return found
    except (OSError, ValueError, TypeError, zlib.error):
        return None


def _keep(path, found):
    head = [(name, p.width(), p.height(), p.width() * p.depth() // 8, p.format().value) for name, p in found.items()]
    # without what Qt fills up each line with, which is whatever was in the memory
    body = b"".join(np.frombuffer(found[name].constBits(), np.uint8).reshape(height, -1)[:, :line].tobytes() for name, _, height, line, _ in head)
    temp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    with contextlib.suppress(OSError):  # no space, or a folder that can't be written to: then they are drawn each time
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            data = json.dumps(head).encode() + b"\n" + zlib.compress(body, 1)
            temp.write_bytes(hashlib.sha256(data).digest() + data)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
        for old in sorted(path.parent.glob("pictures-*"), key=lambda p: p.stat().st_mtime, reverse=True)[KEPT:]:
            old.unlink(missing_ok=True)


@functools.lru_cache(32)  # a device that comes or goes must not cost the time to draw all of them again
def pictures(device, family):
    """What drawn() makes. It takes up to a second for a keyboard, so it is kept for the next start."""
    path = _file(device, family)
    found = _load(path)
    if not found:
        found = drawn(device, family)
        _keep(path, found)
    return found


def drawn(device, family):
    """`mask`: letters in red, whole caps in green, the tops of the caps in blue. `shade`: how the caps catch the
    light of the room in red, and where the device's own light comes out in green. `lights`: which light every spot
    belongs to, low byte first. `body`: how much of each spot is the device in red, and what is raised or sunk there
    in green. `shadow`: see bodies.shadow()."""
    found = spots(device)
    caps = [(s, QRectF(s.x + .75, s.y + .75, s.w - 1.5, s.h - 1.5)) for s in found if s.cap]
    low = device.inside  # the keys of a laptop are flat ones
    scale = min(6., 3000 / max(device.width, device.height)) if caps else min(8., 1600 / max(device.width, device.height))
    size = max(2, round(device.width * scale)), max(2, round(device.height * scale))

    def top(cap):
        if low:
            return cap.adjusted(.7, .5, -.7, -1.1)
        return cap.adjusted(1, .7, -1, -1.5) if cap.height() < 10 else cap.adjusted(2.1, 1.1, -2.1, -3.7)

    def filled(p, box, corner, brush):
        p.setPen(Qt.NoPen)
        p.setBrush(brush)
        p.drawRoundedRect(box, corner, corner)

    def letters(p, spot, cap):
        middle = top(cap).center()
        if spot.name == "Space" or spot.letters == "Space":
            half = min(13., cap.width() * .12)
            filled(p, QRectF(middle.x() - half, middle.y() - .45, 2 * half, .9), .45, Qt.white)
            return
        if not spot.letters:  # nobody knows what is printed on it: a point, so that its light is seen
            filled(p, QRectF(middle.x() - .9, middle.y() - .9, 1.8, 1.8), .9, Qt.white)
            return
        font = QFont(family)
        long = len(spot.letters) > 1
        font.setPixelSize(4 if long else 6)
        font.setWeight(QFont.DemiBold)
        p.setPen(Qt.white)
        p.setFont(font)
        p.drawText(top(cap), Qt.AlignCenter, spot.letters)
        if spot.letters in ("F", "J") and not long:  # the two bumps that the fingers find
            filled(p, QRectF(middle.x() - 2.2, top(cap).bottom() - 1.7, 4.4, .7), .35, Qt.white)

    def shade(p, spot, cap):
        walls = QLinearGradient(cap.topLeft(), cap.bottomLeft())
        for at, level in ((0, 150), (.6, 70), (1, 22)):
            walls.setColorAt(at, QColor(level, level, level))
        filled(p, cap, 2.6, walls)
        filled(p, top(cap).adjusted(-.25, -.25, .25, .1), 2.9, QColor(205, 205, 205))  # the rim catches light
        dish = QLinearGradient(top(cap).topLeft(), top(cap).bottomLeft())
        dish.setColorAt(0, QColor(92, 92, 92))
        dish.setColorAt(.75, QColor(130, 130, 130))
        dish.setColorAt(1, QColor(150, 150, 150))
        filled(p, top(cap).adjusted(0, .22 if low else .35, 0, 0), 2.7, dish)

    def paint(draw):
        picture = QImage(*size, QImage.Format_RGB32)
        picture.fill(Qt.black)
        p = QPainter(picture)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(scale, scale)
        for spot, cap in caps:
            draw(p, spot, cap)
        p.end()
        return _pixels(picture)

    whole = paint(lambda p, spot, cap: filled(p, cap, 2.6, Qt.white))
    out = np.maximum(_blur(whole.astype(np.float32), round((1.3 if low else 2.2) * scale)) * (.7 if low else 1) if caps else 0,
                     _openings(device, found, size, scale))
    mask = np.dstack([paint(letters), whole, paint(lambda p, spot, cap: filled(p, top(cap), 2.7, Qt.white))])
    shades = np.dstack([paint(shade), np.clip(out, 0, 255).astype(np.uint8), whole])
    cover, tone = bodies.body(device, found, size, scale, _blur)
    return {"mask": image(mask), "shade": image(shades), "lights": image(_belongs(device, found)),
            "body": image(np.dstack([cover, tone, tone * 0])), "shadow": bodies.shadow(device, found, _blur)}


def _near(places, low, high):
    """The part of `places`, which rise, that lies from low to high. Ask for a little more than is needed: rounding decides about its ends."""
    return slice(*np.searchsorted(places, (low, high)))


def _openings(device, found, size, scale):
    """Where light comes out beside the caps: 0 to 255."""
    x, y = (np.arange(size[0]) + .5) / scale, (np.arange(size[1]) + .5) / scale
    if not any(spot.cap for spot in found):
        return bodies.openings(device, found, *np.meshgrid(x, y))
    total = np.zeros((size[1], size[0]))
    for spot in found:
        if spot.cap:
            continue
        for px, py in device.leds[spot.light].points:  # only the part that it reaches: the whole surface for each took seconds at every start
            edge = _on_edge(device, px, py)
            reach = 10 if edge else 15  # mm. At 15 what comes next is below 1 of 255
            part = _near(y, py - reach, py + reach), _near(x, px - reach, px + reach)
            dx, dy = x[part[1]] - px, y[part[0], None] - py
            if edge:  # a bar along the side
                across, along = (dx, dy) if min(px, device.width - px) < 1 else (dy, dx)
                light = 255 * (np.abs(across) < 4.4) * (np.abs(along) < 9)
            else:
                light = 255 * np.exp(-(dx ** 2 + dy ** 2) / (2 * 4.5 ** 2))
            total[part] = np.maximum(total[part], light)
    return total


def _on_edge(device, x, y):
    return min(x, y, device.width - x, device.height - y) < 1


def _belongs(device, found):
    """The number of the light that each spot of the surface shows, 2 spots to the millimetre at most."""
    scale = min(2., 1000 / max(device.width, device.height))
    size = max(1, round(device.width * scale)), max(1, round(device.height * scale))
    x, y = (np.arange(size[0]) + .5) / scale, (np.arange(size[1]) + .5) / scale
    places, nearest = np.full((size[1], size[0]), NONE, np.uint16), np.full((size[1], size[0]), 1e8, np.float32)
    caps = any(spot.cap for spot in found)
    for spot in found:
        points, part = device.leds[spot.light].points, (slice(None), slice(None))
        if spot.cap:  # and up to 4 mm around it, where no other key is closer
            part = _near(y, spot.y - 5, spot.y + spot.h + 5), _near(x, spot.x - 5, spot.x + spot.w + 5)
            dx, dy = x[part[1]], y[part[0], None]
            distance = np.maximum(np.maximum(spot.x - dx, dx - spot.x - spot.w), np.maximum(spot.y - dy, dy - spot.y - spot.h))
            distance = np.where(distance < 4, distance, 1e9)
        elif caps and _on_edge(device, *points[0]):  # the bars at the sides of a keyboard come before its keys
            part = slice(None), _near(x, points[0][0] - 6, points[0][0] + 6)
            distance = np.min([np.hypot(x[part[1]] - px, y[:, None] - py) for px, py in points], 0) - 100
            distance = np.where(np.abs(x[part[1]] - points[0][0]) < 5.5, distance, 1e9)
        else:
            distance = np.min([np.hypot(x - px, y[:, None] - py) for px, py in points], 0)
        closer = distance < nearest[part]
        places[part][closer], nearest[part][closer] = spot.light, distance[closer]
    return np.dstack([places & 255, places >> 8, places * 0]).astype(np.uint8)


if __name__ == "__main__":  # python3 -m v4.window.keycaps
    from PySide6.QtGui import QGuiApplication

    from ..core.scene import BLACKWIDOW_V4, DEVICES
    application = QGuiApplication(["", "-platform", "offscreen"])
    for device in DEVICES.values():
        found = spots(device)
        assert [s.light for s in found] == list(range(len(device.leds))), device.name
        assert all(-1 <= s.x and s.x + s.w <= device.width + 1 and s.w > 5 for s in found), device.name
        keys = [s for s in found if s.cap]
        for a in keys:
            for b in keys:
                across = min(a.x + a.w, b.x + b.w) - max(a.x, b.x)
                assert a is b or across < 1.5 or min(a.y + a.h, b.y + b.h) - max(a.y, b.y) < 6, ("two keys overlap", a, b)
        # The middle of every spot belongs to its own light.
        places, scale = _belongs(device, found), min(2., 1000 / max(device.width, device.height))
        for s in found:
            if len(device.leds[s.light].points) == 1:
                x, y = (min(int(v * scale), n - 1) for v, n in zip((s.x + s.w / 2, s.y + s.h / 2), places.shape[1::-1]))
                assert int(places[y, x, 0]) + 256 * int(places[y, x, 1]) == s.light, (device.name, s)
    names = {s.name: s for s in spots(BLACKWIDOW_V4)}
    assert abs(names["Space"].w - 6.25 * 19.05) < .1 and abs(names["LShift"].w - 2.25 * 19.05) < .1, "widths of ANSI keys"
    print("ok:", len(DEVICES), "devices")
