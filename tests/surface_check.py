#!/usr/bin/env python3
"""Check of the pictures that devices are drawn from: that the quick ways to them change nothing. Nothing is shown and no device is used. About 20 seconds.

    python3 tests/surface_check.py

Pass criteria, written before the first run:
  belongs   which light each spot belongs to is what the plain way says, that measures every spot against every key: for each device that the app has the
            shape of, and with every second light left out
  kept      what comes from the disk equals what was drawn, in size, format and every pixel
  damaged   a file that is cut, empty, of something else, has one wrong byte, or names wrong sizes: the pictures are drawn, and the file is good again
  names     another font, width or kind is another file. In the ready-built program for Windows, where a module says that it is a .pyc that is not
            there, it is the same one
  few       after 5 more devices than are kept, that many files are there and nothing half written
  refused   a folder that can't be written is no error
"""
import dataclasses
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from v4.system import qt

if sys.platform != "win32":
    qt.load()
import numpy as np
from PySide6.QtGui import QGuiApplication

from v4.core import scene
from v4.window import app, keycaps

failed = []


def check(name, good, said=""):
    print("PASS " if good else "FAIL ", name, said)
    failed.extend([] if good else [name])


def plain(device, found):
    """keycaps._belongs() as it was before it left out what is too far away."""
    scale = min(2., 1000 / max(device.width, device.height))
    size = max(1, round(device.width * scale)), max(1, round(device.height * scale))
    x, y = np.meshgrid((np.arange(size[0]) + .5) / scale, (np.arange(size[1]) + .5) / scale)
    places, nearest = np.full(x.shape, keycaps.NONE, np.uint16), np.full(x.shape, 1e8, np.float32)
    caps = any(spot.cap for spot in found)
    for spot in found:
        points = device.leds[spot.light].points
        if spot.cap:
            distance = np.maximum(np.maximum(spot.x - x, x - spot.x - spot.w), np.maximum(spot.y - y, y - spot.y - spot.h))
            distance = np.where(distance < 4, distance, 1e9)
        else:
            distance = np.min([np.hypot(x - px, y - py) for px, py in points], 0)
            if caps and keycaps._on_edge(device, *points[0]):
                distance = np.where(np.abs(x - points[0][0]) < 5.5, distance - 100, 1e9)
        closer = distance < nearest
        places[closer], nearest[closer] = spot.light, distance[closer]
    return places


def same(a, b):
    return a.keys() == b.keys() and all(a[name] == b[name] and a[name].format() == b[name].format() for name in a)


def again(device):
    """The pictures as the next start gets them."""
    keycaps.pictures.cache_clear()
    return keycaps.pictures(device, app.FAMILY)


def main():
    devices = [*scene.DEVICES.values()]
    wrong = []
    for device in [*devices, *(dataclasses.replace(d, leds=d.leds[::2]) for d in devices)]:
        got = keycaps._belongs(device, keycaps.spots(device)).astype(np.uint16)
        if not np.array_equal(got[..., 0] | got[..., 1] << 8, plain(device, keycaps.spots(device))):
            wrong.append((device.id, len(device.leds)))
    check("belongs", not wrong, wrong or "")
    kept = damaged = True
    for device in (scene.GOLIATHUS, scene.BLACKWIDOW_V4):
        drawn, path = keycaps.drawn(device, app.FAMILY), keycaps._file(device, app.FAMILY)
        kept = kept and same(again(device), drawn) and path.exists() and same(keycaps._load(path) or {}, drawn)
        good = path.read_bytes()
        for bad in (good[:len(good) // 2], b"", b"hello\nworld", good[:-99] + bytes([good[-99] ^ 255]) + good[-98:],
                    good[:32] + b'[["mask", 9999, 9999, 40000, 13]]\n' + good.partition(b"\n")[2]):
            path.write_bytes(bad)
            damaged = damaged and same(again(device), drawn) and path.read_bytes() == good
    check("kept", kept)
    check("damaged", damaged)
    pad, small = scene.GOLIATHUS, scene.TITAN_REAR
    names = {keycaps._file(*of) for of in ((pad, app.FAMILY), (pad, "Other"), (dataclasses.replace(pad, width=pad.width + 1), app.FAMILY),
                                           (dataclasses.replace(pad, kind="mouse"), app.FAMILY))}
    real, keycaps.__file__ = keycaps.__file__, str(Path(keycaps.__file__).with_suffix(".pyc"))
    named = keycaps._file(pad, app.FAMILY)
    keycaps.__file__ = real
    check("names", len(names) == 4 and named in names)
    for number in range(keycaps.KEPT + 5):
        keycaps.pictures(dataclasses.replace(small, id=f"test:{number}"), app.FAMILY)
    left = [p.name for p in names.pop().parent.iterdir() if p.name.startswith("pictures-")]
    check("few", len(left) == keycaps.KEPT and not [name for name in left if name.endswith(".tmp")], len(left))
    file = Path(os.environ["XDG_CACHE_HOME"]) / "file"
    file.write_text("")
    os.environ["XDG_CACHE_HOME"] = str(file)  # no folder can be made in a file
    check("refused", same(again(small), keycaps.drawn(small, app.FAMILY)))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="v4surface-") as folder:
        os.environ["XDG_CACHE_HOME"] = folder
        application = QGuiApplication(["", "-platform", "offscreen"])
        main()
    print("Surface check:", "FAIL in " + ", ".join(failed) if failed else "PASS")
    sys.exit(bool(failed))
