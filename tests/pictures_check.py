#!/usr/bin/env python3
"""Checks pictures on the lights: v4/core/pictures.py, v4/window/decoding.py, the Picture pattern of the engine and the page Desk. Under a minute.

    python3 tests/pictures_check.py [part ...]        V4_SHOTS=/some/folder saves what the window shows

Pass criteria, written before the code. The numbers are worked out by hand; a value of light g is 1.055 g^(1/2.4) - .055 of 255 (the sRGB standard).
half      a PNG of 1000 x 500, its left half red and its right half blue, laid on 400 x 200 mm around the middle of the desk. Lights of 20 x 20 mm
          at x -100 and 100 show FF0000 and 0000FF, exactly. The one at x 0 has half of each: g = .5, 188 (BC00BC), within 1. Beside the picture: dark
gradient  light that grows evenly from 0 at x -200 to 1 at 200: g = (x + 200) / 400, so at -100, 0 and 100 it is .25, .5 and .75: 137, 188 and 225, within 2
turned    the first one turned by 90 degrees clockwise: what was left is at the back. At (0, -100) FF0000, at (0, 100) 0000FF
fits      the same picture in a frame of 200 x 200. contain: it is 200 x 100, so (50, 80) is dark and (50, 30) blue. cover: 400 x 200 behind the frame, so
          (-90, 80) is red. stretch: (50, 80) is blue. In a frame of 400 x 200 a light half beside the picture has g = .5 of red over nothing, 186 to 188
one       a mousepad of 300 x 200 with one light, its middle at x 0: the mean of its area, BC00BC. With its middle at x 50 two thirds are blue: g = 1/3 and
          2/3 are 156 and 213
standing  the same pad up in the room, over the same part of the picture: the same color
strip     five lights 50 mm apart on a strip 6 mm behind the back edge of the picture show the edge, FF0000 twice and 0000FF twice, and the middle one 188
moves     to the right, after a quarter of a round: at x -50 is what was at -150, red, and at -150 what was at 150, blue. A GIF of red for .1 s and blue for .3 s is
          red at .05, blue at .15 and .35 and red again at .45 s
through   a layer whose picture covers only the left half leaves what is below on the right: 00FF00. At half the brightness g = .5: 188
beside    while a timeline changes another layer with every frame, the picture is laid once
flashing  a GIF that is white and black in turn 8 times a second on a whole keyboard: the engine says that it calms, and from the third second on it moves by less than
          60 of 255, where it moves by 255 without
palette   three areas, 50 % FF0000, 30 % 00B050 and 20 % 2040FF, give these three in this order within 3; one color gives three with itself first; photos 3 to 8
small     a picture of 12 x 8 pixels keeps each pixel as it is; a black sign on nothing becomes white; empty edges are cut off
hostile   each of these gives a sentence, or a picture without what is not its own, and the process that asks goes on: an empty file, text, a PNG cut off, one of random bytes,
          one that says 60000 x 60000, a GIF cut off (which shows what is there), an SVG with entities, also in UTF-16, one that uses itself 10^11 times (stopped after the time that a picture may take, 4 s here),
          one with a file and an address in it (its left half is there, the file is not), and a folder
file      the small picture is under 100 kB, the same data has the same name, and one with a changed byte, a wrong size or 300 MB of zeros is refused
carried   a profile with a picture saved to a file and loaded in another folder without the first one: the same picture and the same colors on the lights. With the picture changed
          in the file the profile is there and says that its picture is missing. All settings the same way, and looks.json never holds the picture itself
tidy      a picture that only a step to undo or a backup names stays; one that nothing names goes, a day after it was made
window    the real window and service: a file chosen, the keyboard gets its colors in the bytes, it is dragged and resized by mouse and by keys, one Undo each
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
INSIDE = "V4_PRIVATE_BUS" in os.environ  # the part "real", which smoke_test.section() runs on a copy of the app with folders of its own
sys.path[:0] = [str(ROOT / "tests/support")]
sys.dont_write_bytecode = True
TEMP = Path(tempfile.mkdtemp(prefix="v4-pictures-"))
if not INSIDE:
    sys.path[:0] = [str(ROOT)]
    os.environ.update(V4_DATA=str(TEMP / "data"), XDG_RUNTIME_DIR=str(TEMP))
    (TEMP / "data").mkdir()
    from v4.core import looks, pictures, scene
    from v4.core.store import Store
    from v4.engine import native
    from v4.window import decoding

RED, BLUE, GREEN = (255, 0, 0), (0, 0, 255), (0, 255, 0)
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<10} {detail}", flush=True)


def close(a, b, by=1):
    return all(abs(int(x) - int(y)) <= by for x, y in zip(a, b))


def halves(left=RED, right=BLUE, width=160, height=80):
    frame = np.full((1, height, width, 4), 255, np.uint8)
    frame[:, :, :width // 2, :3], frame[:, :, width // 2:, :3] = left, right
    return frame


def png(path, frame):
    from PySide6.QtGui import QImage
    raw = frame.astype(np.uint8).copy()
    assert QImage(raw.data, raw.shape[1], raw.shape[0], 4 * raw.shape[1], QImage.Format_RGBA8888).save(str(path))
    return path


def gif(path, colors, delays, size=8):
    """A GIF89a by hand (its standard, 1990): frames of one color each. Before each pixel its table is cleared, so all codes have 3 bits."""
    def packed(index):
        bits, count, out = 0, 0, bytearray()
        for code in [c for _ in range(size * size) for c in (4, index)] + [5]:
            bits, count = bits | code << count, count + 3
            while count >= 8:
                out.append(bits & 255)
                bits, count = bits >> 8, count - 8
        out.append(bits)
        return bytes([2]) + b"".join(bytes([len(part)]) + part for part in (bytes(out[i:i + 255]) for i in range(0, len(out), 255))) + b"\0"
    table = b"".join(bytes(c) for c in (*colors, *[(0, 0, 0)] * (4 - len(colors))))
    data = b"GIF89a" + size.to_bytes(2, "little") * 2 + b"\xf1\0\0" + table + b"\x21\xff\x0bNETSCAPE2.0\x03\x01\0\0\0"
    for i, delay in enumerate(delays):
        data += b"\x21\xf9\x04\x04" + round(delay * 100).to_bytes(2, "little") + b"\0\0" + b"\x2c\0\0\0\0" + size.to_bytes(2, "little") * 2 + b"\0" + packed(i)
    path.write_bytes(data + b";")
    return path


def decoded(path):
    return pictures.unpack(decoding.ask(path))


def dots(*places):
    """Lights of 20 x 20 mm at these places of the desk, each one of a pair 20 mm apart, so that the engine knows their size."""
    return scene.Device("dots", "Dots", "other", 0, 0, 1, 2 * len(places),
                        tuple(scene.Led(0, i, ((x + 20 * (i % 2), y),)) for i, (x, y) in enumerate(p for p in places for _ in (0, 1))))


def layer(name, **how):
    return {"id": 1, "pattern": "picture", "picture": {"file": name, "x": 0, "y": 0, "width": 400, "height": 200, **how}}


def shown(device, layers, at=(0.,), place=None):
    """The colors of each light at the last of these moments."""
    engine = native.Engine([device], {device.id: place or scene.Place()})
    for moment in at:
        frame = engine.render({"layers": layers}, moment)[device.id]
    return [tuple(frame[3 * i:3 * i + 3]) for i in range(len(frame) // 3)]


def on(places, layers, at=(0.,)):
    return shown(dots(*places), layers, at)[::2]


def places_():
    HALF = pictures.save(decoding.ask(png(TEMP / "half.png", halves(width=1000, height=500)[0])))
    got = on([(-100, 0), (100, 0), (0, 0), (0, 150)], [layer(HALF)])
    check("half", got[:2] == [RED, BLUE] and close(got[2], (188, 0, 188)) and got[3] == (0, 0, 0), got)
    steps = (pictures.encoded((np.arange(1600) + .5) / 1600) * 255 + .5).astype(np.uint8)
    even = np.full((800, 1600, 4), 255, np.uint8)
    even[..., :3] = steps[None, :, None]
    got = on([(-100, 0), (0, 0), (100, 0)], [layer(pictures.save(decoding.ask(png(TEMP / "even.png", even))))])
    check("gradient", all(close(g, (v,) * 3, 2) for g, v in zip(got, (137, 188, 225))), got)
    got = on([(0, -100), (0, 100)], [layer(HALF, angle=90)])
    check("turned", got == [RED, BLUE], got)
    square = {"width": 200, "height": 200}
    got = {fit: on([(50, 80), (50, 30), (-90, 80)], [layer(HALF, fit=fit, **square)]) for fit in pictures.FITS}
    dark = (0, 0, 0)
    edge = on([(-200, 0)], [layer(HALF)])[0]
    check("fits", got == {"contain": [dark, BLUE, dark], "cover": [BLUE, BLUE, RED], "stretch": [BLUE, BLUE, RED]} and 186 <= edge[0] <= 188 and edge[1:] == (0, 0), (got, edge))
    pad = scene.Device("pad", "Pad", "mousepad", 300, 200, 1, 1, (scene.Led(0, 0, scene.edge(300, 200, 20)),))
    a, b = shown(pad, [layer(HALF)])[0], shown(pad, [layer(HALF)], place=scene.Place(50, 0))[0]
    check("one", close(a, (188, 0, 188)) and close(b, (156, 0, 213)), (a, b))
    engine = native.Engine([pad], {}, room={"pad": (tuple((x, y, 500., x, y) for x, y in scene.on_desk(pad, scene.Place(50, 0))[0][1]),)})
    got = tuple(engine.render({"layers": [layer(HALF)]}, 0.)["pad"])
    check("standing", close(got, (156, 0, 213)), got)
    tape = scene.Device("tape", "Tape", "strip", 250, 8, 1, 5, tuple(scene.Led(0, i, ((25 + 50 * i, 4),)) for i in range(5)))
    got = shown(tape, [layer(HALF)], place=scene.Place(0, -106))
    check("strip", got[:2] == [RED] * 2 and got[3:] == [BLUE] * 2 and close(got[2], (188, 0, 188)), got)
    got = on([(-50, 0), (-150, 0)], [layer(HALF, move="right", seconds=20)], (0., 5.))
    turns = pictures.save(decoding.ask(gif(TEMP / "two.gif", [RED, BLUE], [.1, .3])))
    seen = [on([(0, 0)], [layer(turns)], (0., t))[0] for t in (.05, .15, .35, .45)]
    check("moves", got == [RED, BLUE] and seen == [RED, BLUE, BLUE, RED], (got, seen))
    left = halves()
    left[:, :, 80:, 3] = 0
    left = pictures.save(pictures.pack(left))
    below = {"id": 2, "pattern": "sync", "colors": [0x00FF00]}
    got, half = on([(-100, 0), (100, 0)], [below, layer(left)]), on([(-100, 0)], [layer(left, light=.5)])
    check("through", got == [RED, GREEN] and close(half[0], (188, 0, 0)), (got, half))


def beside():
    keyboard = dots((-100, 0), (100, 0))
    engine, made, was = native.Engine([keyboard], {keyboard.id: scene.Place()}), [], pictures.Lying
    pictures.Lying = lambda *a: made.append(1) or was(*a)
    try:
        for i in range(30):  # a running timeline gives a changed profile with every picture
            moved = {"id": 2, "pattern": "solid", "colors": [0x00FF00], "opacity": .5 + i / 100, "play": 1, "lights": []}
            frame = engine.render({"layers": [layer(pictures.SAMPLE), moved]}, i / 30)
    finally:
        pictures.Lying = was
    check("beside", len(made) == 1 and any(frame[keyboard.id]), f"laid {len(made)} times in 30 frames")


def flashing():
    keyboard = scene.BLACKWIDOW_V4
    fast = pictures.save(decoding.ask(gif(TEMP / "fast.gif", [(255, 255, 255), (0, 0, 0)], [.06, .06])))
    engine, calm, levels = native.Engine([keyboard], {keyboard.id: scene.Place()}), 0, []
    for i in range(300):
        frame = engine.render({"layers": [layer(fast, width=600, height=300, fit="stretch")]}, i / 60)
        calm += engine.calming
        levels.append(frame[keyboard.id][3 * (3 * keyboard.columns + 8)])
    first, later = max(levels[:20]) - min(levels[:20]), max(levels[180:]) - min(levels[180:])
    check("flashing", calm > 100 and first == 255 and later < 60, f"calmed in {calm} of 300 pictures, moves by {first} at first and {later} later")


def colors():
    from PySide6.QtGui import QImage
    areas = np.full((1, 100, 100, 4), 255, np.uint8)
    for (a, b), color in {(0, 50): RED, (50, 80): (0, 0xB0, 0x50), (80, 100): (0x20, 0x40, 255)}.items():
        areas[:, :, a:b, :3] = color
    rgb = lambda c: (c >> 16, c >> 8 & 255, c & 255)  # noqa: E731
    got, same = pictures.palette(pictures.Picture(areas, [1])), pictures.palette(pictures.Picture(halves(RED, RED), [1]))
    photos = [len(pictures.palette(decoded(path))) for path in sorted((ROOT / "docs/images").glob("screenshot-[drm]*.jpg"))]
    check("palette", len(got) == 3 and all(close(rgb(g), w, 3) for g, w in zip(got, (RED, (0, 0xB0, 0x50), (0x20, 0x40, 255)))) and len(same) == 3 and close(rgb(same[0]), RED, 2)
          and photos and all(3 <= n <= 8 for n in photos), ([hex(c) for c in got], [hex(c) for c in same], photos))
    tiny = np.random.default_rng(1).integers(0, 256, (8, 12, 4), np.uint8)
    tiny[..., 3] = 255
    sign = np.zeros((60, 60, 4), np.uint8)
    sign[20:40, 10:50, 3] = 255
    kept, white = decoded(png(TEMP / "tiny.png", tiny)).frames[0], decoded(png(TEMP / "sign.png", sign)).frames[0]
    check("small", np.array_equal(kept, tiny) and white.shape == (20, 40, 4) and (white == 255).all(), (kept.shape, white.shape))
    assert not QImage().loadFromData(b"")


def hostile():
    whole = png(TEMP / "whole.png", np.random.default_rng(2).integers(0, 256, (300, 300, 4), np.uint8)).read_bytes()

    def chunk(kind, data):
        return len(data).to_bytes(4, "big") + kind + data + zlib.crc32(kind + data).to_bytes(4, "big")
    huge = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", (60000).to_bytes(4, "big") * 2 + b"\x08\2\0\0\0") + chunk(b"IDAT", zlib.compress(bytes(10_000_000))) + chunk(b"IEND", b"")
    open_, xlink = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 24 24">', "xlink:href"
    entities = '<!DOCTYPE svg [<!ENTITY a "aaaaaaaaaa">]>' + open_ + "<text>&a;</text></svg>"
    again = open_ + '<defs><g id="g0"><rect width="9" height="9"/></g>' + "".join(f'<g id="g{i}">' + f'<use {xlink}="#g{i - 1}"/>' * 10 + "</g>" for i in range(1, 12)) + f'</defs><use {xlink}="#g11"/></svg>'
    outside = open_ + '<style>@import "file:///etc/hostname"; rect {fill: lime}</style><rect width="12" height="24" fill="lime"/>' + "".join(
        f'<image {xlink}="{a}" x="12" width="12" height="24"/>' for a in (TEMP / "whole.png", (TEMP / "whole.png").as_uri(), "http://127.0.0.1:9/a.png")) + "</svg>"
    files = {"empty": b"", "text.png": b"hello", "cut.png": whole[:len(whole) // 3], "junk.png": whole[:8] + os.urandom(4000), "huge.png": huge, "entities.svg": entities.encode(), "wide.svg": entities.encode("utf-16"),
             "again.svg": again.encode()}
    said = {}
    for name, data in files.items():
        (TEMP / name).write_bytes(data)
        start, decoding.WAIT = time.monotonic(), 4 if name == "again.svg" else 40
        try:
            decoding.ask(TEMP / name)
            said[name] = "opened"
        except decoding.Refused as error:
            said[name] = f"{error}" if time.monotonic() - start < 42 else "too late"
    decoding.WAIT = 40
    try:
        decoding.ask(TEMP)
        said["folder"] = "opened"
    except decoding.Refused as error:
        said["folder"] = str(error)
    good = all(text.endswith(".") and " " in text for text in said.values()) and "language" in said["entities.svg"] and "language" in said["wide.svg"] and "large" in said["huge.png"] and "too long" in said["again.svg"]
    (TEMP / "outside.svg").write_text(outside)
    frame = decoded(TEMP / "outside.svg").frames[0]
    lime = (frame[..., :3] == (0, 255, 0)).all(2) & (frame[..., 3] == 255)
    data = gif(TEMP / "cut.gif", [RED, BLUE], [.1, .3], 40).read_bytes()
    (TEMP / "cut.gif").write_bytes(data[:len(data) - 300])
    begun = decoded(TEMP / "cut.gif")
    check("hostile", good and lime.all() and frame.shape[1] * 2 == frame.shape[0] and tuple(begun.frames[0, 0, 0, :3]) == RED, f"{lime.mean():.2f} {frame.shape} {begun.frames[0, 0, 0]}; " + "; ".join(f"{name}: {text}" for name, text in said.items()))


def kept():
    data = decoding.ask(TEMP / "half.png")
    name = pictures.save(data)
    head = data[:data.index(b"\n", len(pictures.MARK)) + 1]
    refused = 0
    for bad in (data[:-9] + b"x" + data[-8:], data.replace(b'"width": 160', b'"width": 161'), head + zlib.compress(bytes(300_000_000), 1), b"", pictures.MARK, pictures.MARK + b"[]\n"):
        try:
            pictures.unpack(bad)
        except ValueError:
            refused += 1
    photo = len(decoding.ask(ROOT / "docs/images/screenshot-room.jpg"))
    check("file", refused == 6 and pictures.save(data) == name and photo < 100_000 and pictures.load("../../../etc/passwd") is None, f"{refused} of 6 refused, a photo has {photo} bytes")

    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(["check", "-platform", "offscreen"])
    from v4.window import profiles, settings as window_settings
    from v4.window.bridge import Bridge
    from v4.window.pictures import Pictures

    def fresh(folder):
        """As on another computer: another folder and nothing remembered."""
        os.environ["V4_DATA"] = str(TEMP / folder)
        (TEMP / folder).mkdir(exist_ok=True)
        pictures._known.clear()
        bridge = Bridge(Pictures(ROOT / "v4/window/icons"), "", Store())
        return bridge, profiles.Profiles(bridge)
    bridge, page = fresh("data")
    with bridge.store.edit("Picture") as draft:
        looks.show(draft, looks.add(draft, "Flag", [layer(name)]))
    lights = [(-100, 0), (0, 0), (100, 0)]
    before = on(lights, bridge.store.data["looks"][-1]["layers"])
    page.save(QUrl.fromLocalFile(str(TEMP / "flag.json")))
    everything = window_settings.Settings(bridge)
    everything.exportTo(QUrl.fromLocalFile(str(TEMP / "all.json")))
    found = {}
    for folder, file in (("second", "flag.json"), ("third", "all.json")):
        bridge, page = fresh(folder)
        if file == "flag.json":
            page.load(QUrl.fromLocalFile(str(TEMP / file)))
        else:
            settings = window_settings.Settings(bridge)
            settings.readFile(QUrl.fromLocalFile(str(TEMP / file)))
            settings.takeFile()
        there = looks.find(bridge.store.data, "Flag")
        text = (TEMP / folder / "looks.json").read_text() + (TEMP / folder / "history.json").read_text()
        found[folder] = bool(there) and (on(lights, there["layers"]) == before, "V4 picture" not in text and '"pictures"' not in text, bridge.note)
    raw = json.loads((TEMP / "flag.json").read_text())
    raw["pictures"][name] = raw["pictures"][name][:-40] + "A" * 40
    (TEMP / "changed.json").write_text(json.dumps(raw))
    bridge, page = fresh("fourth")
    page.load(QUrl.fromLocalFile(str(TEMP / "changed.json")))
    there = looks.find(bridge.store.data, "Flag")
    dark = there and on(lights, there["layers"])
    check("carried", all(v and v[0] and v[1] for v in found.values()) and dark == [(0, 0, 0)] * 3 and "not in the file" in bridge.note, (found, dark, bridge.note))
    os.environ["V4_DATA"] = str(TEMP / "data")

    store = Store()
    alone, undone, saved = (pictures.save(pictures.pack(halves(RED, (0, 0, i)))) for i in (1, 2, 3))
    with store.edit("Another") as draft:
        looks.find(draft, "Flag")["layers"][0]["picture"]["file"] = undone
    with store.edit("Back") as draft:
        looks.find(draft, "Flag")["layers"][0]["picture"]["file"] = name
    (TEMP / "data/backups").mkdir(exist_ok=True)
    (TEMP / "data/backups/looks.old.json").write_text(saved)
    pictures.tidy()
    young = (pictures.folder() / alone).exists()
    for path in pictures.folder().iterdir():
        os.utime(path, (1, 1))
    pictures.tidy()
    left = {path.name for path in pictures.folder().iterdir()}
    check("tidy", young and {undone, saved, name} <= left and alone not in left, f"{len(left)} left")
    del app


def window():
    if sys.platform == "win32":
        print("LEFT  window     drives the window on a virtual X display", flush=True)
        return
    import smoke_test
    given = {name: os.environ.pop(name) for name in ("V4_DATA", "XDG_RUNTIME_DIR")}
    with smoke_test.sections(__file__, ["real"], 1) as running:
        for _, process in running:
            print(process.communicate(timeout=240)[0], end="")
            results.append(process.returncode == 0)
    os.environ.update(given)


def real():
    """What `window` says above, in the process of its own."""
    import smoke_test as smoke
    from window_check import ICE, Bytes, Window, display
    check = smoke.check
    lights = Bytes()
    display()
    for name in ("XDG_CURRENT_DESKTOP", "DESKTOP_SESSION", "GNOME_DESKTOP_SESSION_ID", "KDE_FULL_SESSION", "QT_QPA_PLATFORMTHEME"):
        os.environ.pop(name, None)  # Qt's own file dialog, not that of the desktop of whoever runs this
    subprocess.run([sys.executable, smoke.APP / "v4lighting.py", "--select", "Ice Blue"], check=True, stdout=subprocess.DEVNULL)
    w = Window()
    from PySide6.QtCore import QObject, QUrl
    check("service", w.spin(40, lambda: lights.all("keyboard", ICE) and w.bridge.scene_now), "the keyboard shows the profile")
    file = png(TEMP / "flag.png", halves(width=1000, height=300)[0])
    svg = TEMP / "heart.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 9"><path fill="#ff2040" d="M12 9 C2 4 7 -2 12 2 C17 -2 22 4 12 9Z"/></svg>')

    def choose(button, path):
        """With clicks in the dialog too, which is a window of its own."""
        w.click(button)
        dialog = next(o for o in w.view.rootObject().findChildren(QObject) if o.metaObject().className().startswith("ChoosePicture"))
        dialog.setProperty("currentFolder", QUrl.fromLocalFile(str(path.parent)))
        def there():
            return next((window for window in w.app.topLevelWindows() if window.title() == "Choose a picture"), None)
        w.spin(10, there)
        own = there()

        def press(name):
            waiting = [own.contentItem()]
            while waiting:
                item = waiting.pop()
                if not item.isVisible() or not item.isEnabled():
                    continue
                if item.property("text") == name or item.property("fileName") == name:
                    w.test.mouseClick(own, w.core.Qt.LeftButton, w.core.Qt.NoModifier, item.mapToScene(item.boundingRect().center()).toPoint())
                    return True
                waiting += item.childItems()
            return False
        w.spin(.5)
        return (w.spin(10, lambda: press(path.name) and dialog.property("selectedFile").fileName() == path.name) and w.spin(10, lambda: press("Open"))
                and w.spin(.3) is False and w.spin(30, lambda: not w.rect_there("Reading")))
    w.rect_there = lambda name: any(text.startswith(name) for text, *_ in w.controls())

    def saved():
        looks_ = json.loads((smoke.APP / "looks.json").read_text())
        return next(look for look in looks_["looks"] if look["name"] == looks_["showing"]["look"])["layers"][-1]

    def sides():
        """The colors of the left and the right third of the letter keys."""
        frame = lights.frame("keyboard")
        rows = {key: color for key, color in frame.items() if 1 <= key[0] <= 5}
        return {c for (_, column), c in rows.items() if column <= 5}, {c for (_, column), c in rows.items() if column >= 19}
    w.click("Desk", seconds=.6)
    w.click("Pictures", seconds=.4)
    w.shot("pictures_none")
    opened = choose("Choose a picture", file)
    shown = w.spin(20, lambda: sides() == ({RED}, {BLUE}))
    if not opened or not shown:
        check("chosen", False, (opened, sides(), w.bridge.note, saved()))
    first = saved()["picture"]
    w.shot("pictures_flag")
    check("chosen", opened and shown and first["width"] > 400 and len(list((smoke.APP / "pictures").iterdir())) == 1, (opened, sides(), first))

    left, right = (w.rect(f"{side} side of Picture").center() for side in ("Left", "Right"))
    scale = (right.x() - left.x()) / first["width"]
    middle = (left.x() + right.x()) / 2 + 30, left.y() + 12
    w.drag([(middle[0] + 12 * i, middle[1]) for i in range(11)])
    moved = saved()["picture"]
    w.click("Undo: Move Picture", seconds=.4)
    back = saved()["picture"]
    w.drag([(right.x() - 10 * i, right.y()) for i in range(11)])
    pulled = saved()["picture"]
    w.click("Undo: Size of Picture", seconds=.4)
    near = 2 / scale + .1
    check("mouse", abs(moved["x"] - first["x"] - 120 / scale) < near and moved["y"] == first["y"] and back == first and saved()["picture"] == first
          and abs(first["width"] - pulled["width"] - 100 / scale) < near and abs(pulled["x"] - pulled["width"] / 2 - first["x"] + first["width"] / 2) < .1,
          f"at {scale:.2f} pixels for 1 mm: moved {moved['x'] - first['x']:.1f}, narrower by {first['width'] - pulled['width']:.1f}")

    reached = w.reach("Right side of Picture")
    for _ in range(3):
        w.key("Left")
    narrow = saved()["picture"]
    w.write("To the right in cm", "0")
    w.write("Turned in degrees", "90")
    turned = saved()["picture"]
    w.click("The whole desk")
    whole = saved()["picture"]
    w.shot("pictures_desk")
    w.click("The keyboard")
    w.click("Whole")
    check("keys", reached and round(first["width"] - narrow["width"], 1) == 3 and (turned["x"], turned["angle"]) == (0, 90) and whole["width"] > 1000 and saved()["picture"]["fit"] == "contain",
          (reached, narrow["width"], turned["x"], turned["angle"], whole["width"], saved()["picture"]["fit"]))
    choose("Another picture", svg)
    red = w.spin(20, lambda: any(r > 200 and g < 60 for r, g, _ in lights.frame("keyboard").values()) and ICE in lights.frame("keyboard").values())
    w.shot("pictures_heart")
    check("another", red and saved()["picture"]["fit"] == "contain", "a heart on the profile's own blue")

    w.click("Open the Studio", seconds=.6)
    w.shot("pictures_studio")
    w.focus("Ocean")  # which scrolls to it
    w.click("Ocean", last=True)
    choose("From a picture", file)
    three = saved()
    w.shot("pictures_colors")
    w.click("Color 1")
    w.click("Take from the window" if w.rect_there("Take from the window") else "Take")
    w.click("Color 2")
    check("colors", three["pattern"] == "ocean" and {0xFF0000, 0x0000FF} <= {*three["colors"]}
          and close(*(c.to_bytes(3, "big") for c in saved()["colors"][:2]), 8), ([f"{c:06X}" for c in three["colors"]], [f"{c:06X}" for c in saved()["colors"]]))
    w.quiet()


PARTS = {"places": places_, "beside": beside, "flashing": flashing, "colors": colors, "hostile": hostile, "kept": kept, "window": window}


def main():
    try:
        for name in sys.argv[1:] or PARTS:
            if name in ("kept",) and not (TEMP / "half.png").exists():
                png(TEMP / "half.png", halves(width=1000, height=500)[0])
            PARTS[name]()
    finally:
        subprocess.run(["rm", "-rf", str(TEMP)], check=False)
    print(f"{sum(results)} of {len(results)} passed")
    sys.exit(not results or not all(results))


if __name__ == "__main__":
    if INSIDE:
        import smoke_test
        smoke_test.real = real
        try:
            smoke_test.section("real")
        except SystemExit as end:
            subprocess.run(["rm", "-rf", str(TEMP)], check=False)
            sys.stdout.flush()
            os._exit(1 if end.code else 0)  # at once, as the screen that Qt still has a window on is gone
    main()
