#!/usr/bin/env python3
"""Draws the pictures of the README, the social preview and the icons again.

    python packaging/screenshots.py                    all of them
    python packaging/screenshots.py gear room          only these: desk mesh gear looks settings room social icons

The screenshots are of the real window with a made-up desk: six devices that do not exist, lit by the app's own engine.
No service is started, no device is touched and nothing of the user is read: every folder is a temporary one, and what the
window would ask this computer (its devices, open apps, keyboard layout, sign-in entry) is answered with made-up facts.

The window has to be drawn by a graphics card or a software OpenGL, so not by Qt's "offscreen" platform. It is put far
outside the screen. On Linux without a display: xvfb-run -s "-screen 0 3000x2400x24" python packaging/screenshots.py
"""
import argparse
import json
import os
import struct
import sys
import tempfile
import time
from base64 import b64encode
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS, IMAGES = ROOT / "v4/assets", ROOT / "docs/images"
SHOTS = "desk", "mesh", "gear", "looks", "settings", "room"  # in the order they are taken: the room is added last
SIZE = 1280, 800     # of the window. Every picture has twice as many pixels
TALL = {"gear": 1176, "looks": 770, "settings": 700}  # pages with another height, so that nothing is cut off or left empty
WAVE = [0x2FD9FF, 0x4F8CFF, 0x8F63FF, 0xE24BE6, 0xFF5596, 0xFF8C52, 0xFFD271]  # the colors of the icon


# The icons. v4/assets/icon.svg is the drawing, icon-small.svg the one for the sizes of a notification area.

def drawn(name, edge):
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    renderer = QSvgRenderer(str(ASSETS / f"{name}.svg"))
    if not renderer.isValid():
        sys.exit(f"v4/assets/{name}.svg can't be read")
    picture = QImage(edge, edge, QImage.Format_ARGB32_Premultiplied)
    picture.fill(Qt.transparent)
    p = QPainter(picture)
    p.setRenderHint(QPainter.Antialiasing)
    renderer.render(p, QRectF(0, 0, edge, edge))
    p.end()
    return picture.convertToFormat(QImage.Format_ARGB32)


def icons():
    """icon.png, and icon.ico with every size that Windows asks for. Up to 128 pixels the entries are plain bitmaps, which
    every program reads; the one of 256 is a PNG, as usual."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice

    def png(picture):
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.WriteOnly)
        picture.save(buffer, "PNG")
        return bytes(data.data())

    def bitmap(picture):
        edge = picture.width()
        rows = [bytes(picture.constScanLine(y))[:4 * edge] for y in reversed(range(edge))]  # BGRA, from the bottom up
        empty = bytes((edge + 31) // 32 * 4)  # the mask: nothing, as the alpha says it all
        return struct.pack("<IiiHHIIiiII", 40, edge, 2 * edge, 1, 32, 0, 0, 0, 0, 0, 0) + b"".join(rows) + empty * edge

    drawn("icon", 256).save(str(ASSETS / "icon.png"))
    entries = [(edge, (png if edge == 256 else bitmap)(drawn("icon-small" if edge <= 24 else "icon", edge)))
               for edge in (16, 20, 24, 32, 48, 64, 128, 256)]
    at, table = 6 + 16 * len(entries), []
    for edge, data in entries:
        table.append(struct.pack("<BBBBHHII", edge % 256, edge % 256, 0, 0, 1, 32, len(data), at))
        at += len(data)
    (ASSETS / "icon.ico").write_bytes(struct.pack("<HHH", 0, 1, len(entries)) + b"".join(table) + b"".join(data for _, data in entries))
    (IMAGES / "logo.svg").write_bytes((ASSETS / "icon.svg").read_bytes())
    print("icons: v4/assets/icon.png, v4/assets/icon.ico, docs/images/logo.svg")


# The made-up desk

def devices():
    from v4.core import scene
    from v4.core.layout import KEYS
    key = scene.KEY
    width, height = max(x + size for _, _, _, x, size, *_ in KEYS) * key + 14, 6.25 * key + 14
    keys = tuple(scene.Led(row, column, ((7 + (x + size / 2) * key, 7 + (row + .5 + .25 * (row > 0)) * key),))
                 for _, row, column, x, size, *_ in KEYS)

    def strip(id, name, length, count):
        return scene.Device(id, name, "strip", length, 12, 1, count,
                            tuple(scene.Led(0, i, (((i + .5) * length / count, 6),)) for i in range(count)))
    return [
        scene.Device("demo:keyboard", "Keyboard", "keyboard", round(width), round(height), 6, 22, keys),
        scene.Device("demo:mouse", "Mouse", "mouse", 70, 122, 1, 4,
                     tuple(scene.Led(0, i, (point,)) for i, point in enumerate([(35, 30), (35, 90), (7, 66), (63, 66)]))),
        scene.Device("demo:mat", "Desk mat", "mousepad", 920, 380, 1, 40,
                     tuple(scene.Led(0, i, (point,)) for i, point in enumerate(scene.edge(920, 380, 40)))),
        strip("demo:bar", "Monitor light bar", 480, 16),
        strip("demo:shelf", "Shelf strip", 1100, 33),
        strip("demo:edge", "Desk edge strip", 2500, 75),
    ]


def settings_file(found):
    """looks.json of somebody who has arranged the desk and made a few profiles."""
    from v4.core import desk

    def look(name, pattern, **more):
        return {"name": name, "layers": [{"pattern": pattern, **more}]}
    now = {"width": 1600, "depth": 800, "devices": []}
    places = {"demo:mat": (10, 165), "demo:keyboard": (-105, 175), "demo:mouse": (300, 180), "demo:bar": (0, -150),  # the mat first:
              "demo:shelf": (0, -285)}                                                       # what comes later lies on it
    now["devices"] = [{"id": id, "x": x, "y": y, "angle": 0} for id, (x, y) in places.items()]
    edge = next(d for d in found if d.id == "demo:edge")
    now["devices"].append({"id": "demo:edge", **desk.around(now, edge, edge.width)})
    return {"looks": [look("Spectrum Wave", "wave", colors=WAVE, seconds=7, scale=1250, direction=12),
                      look("Northern Sky", "wave", colors=[0x2BFF88, 0x00D8A8, 0x4A5CFF, 0xB02CFF], seconds=12, scale=900),
                      look("Ember", "sync", colors=[0x350300, 0xA61B00, 0xFF7505, 0xA61B00], seconds=4.1),
                      look("Ice Blue", "sync", colors=[0x006CB3]),
                      look("Warm Lamp", "sync", colors=[0xFFB46E, 0xFFD2A0, 0xFFE6C8], seconds=20)],
            "desk": {"unit": "cm", "snap": True, "current": "My desk", "arrangements": {"My desk": now}},
            "rules": {"Photo editor": {"look": "Warm Lamp"}, "Video player": {"look": "Ember"}},
            "app": {"brightness": 100, "idle_minutes": 15},
            "showing": {"off": False, "at": 0, "look": "Spectrum Wave"}}


def room_of(desks):
    """A small study around the desk."""
    from v4.core import room
    study = {"width": 3400, "depth": 2900, "height": 2400,
             "things": [{"id": "desk", "kind": "desk", "desk": desks["current"], "x": 0, "y": -1000, "z": 0, "angle": 0},
                        {"id": "chair", "kind": "chair", "x": -640, "y": -330, "z": 0, "angle": 140},
                        {"id": "monitor", "kind": "monitor", "on": "desk", "x": 0, "y": -250, "z": 0, "angle": 0},
                        {"id": "bar", "kind": "light bar", "on": "monitor", "x": 0, "y": 0, "z": 0, "angle": 0, "device": "demo:bar"},
                        {"id": "tower", "kind": "pc", "x": 1080, "y": -1180, "z": 0, "angle": 0},
                        {"id": "shelf", "kind": "shelf", "x": 0, "y": -1320, "z": 1520, "angle": 0, "size": [1300, 240, 40]},
                        {"id": "strip", "kind": "wall strip", "x": 0, "y": -1430, "z": 1500, "device": "demo:shelf",
                         "path": [[-620, 0, 0], [620, 0, 0]]},
                        {"id": "plant", "kind": "plant", "x": -1350, "y": -1050, "z": 0, "angle": 0},
                        {"id": "window", "kind": "window", "x": -1700, "y": 200, "z": 900, "angle": 270}]}
    return {"current": "Study", "rooms": {"Study": room._room(study, "Study", desks, [])}}


def outside(app_window):
    """Where nobody sees it, and it takes no keys."""
    from PySide6.QtCore import Qt
    app_window.setFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
    app_window.setPosition(-12000, -12000)


class Studio:
    """The window and, in place of the service, the engine that tells it what the lights show."""
    def __init__(self, folder):
        from v4.core import ipc, settings
        from v4.devices import catalog, detect
        from v4.engine.player import Player
        from v4.system import battery, chroma_connect, desktop, focus
        from v4.window import app, keycaps, lamps

        # Whatever would start the service, or ask this computer what it has
        ipc.start_service = lambda: None
        self.lock = ipc.single_instance("Controller")  # held, so that a service started all the same ends at once
        if not self.lock:
            sys.exit("The lock of these screenshots is taken: is another run still going?")
        self.found = devices()
        kinds = {d.id: d.kind.capitalize() for d in self.found}
        catalog.connected = lambda: []
        catalog.places = lambda: ()
        catalog.serial = lambda: []
        detect.search = lambda: [detect.Found(d.id, "1", d.name, kinds[d.id], "Bluetooth" if d.id == "demo:shelf" else "USB")
                                 for d in self.found]
        lamps.Lamps.poll = lambda self: None  # it starts a helper process that reads the user's network lights
        keycaps._printed = lambda: {}  # the letters of a US keyboard, not those of this computer's layout
        desktop.starts_at_login = lambda: True
        battery.there = lambda: False
        chroma_connect.control_problem = lambda: ""
        focus.watch = lambda: (lambda: None, lambda: ["Music player", "Text editor"])

        self.ipc, self.settings = ipc, settings
        (folder / "looks.json").write_text(json.dumps(settings_file(self.found)), encoding="utf-8")
        self.live, self.rooms, self.net = ipc.Live(), ipc.Live("scene"), ""
        self.rooms.publish({"devices": [asdict(d) for d in self.found]})
        self.app = app.application()
        self.view, self.bridge = app.window()
        if self.bridge.store.problems:
            sys.exit(f"The made-up settings are not right: {self.bridge.store.problems}")
        self.player = Player()
        self.page_root = self.view.rootObject()
        outside(self.view)
        self.view.setMinimumSize(self.view.size().__class__(100, 100))
        self.view.show()
        self.app.processEvents()
        for width in (SIZE[0] + 2, SIZE[0]):  # twice, so that the pages surely learn of the size
            self.view.resize(width, SIZE[1])
            self.app.processEvents()
        self.arrange()

    def arrange(self):
        """Work out what the lights show, at a moment that is the same every time."""
        from v4.core import scene
        data = self.bridge.store.data
        self.player.arrange(data, self.found, {d.id: 0. for d in self.found}, "", self.net)
        if self.player.sources:
            sys.exit("A profile of the demo listens to keys or sound")
        for step in range(91):
            frames = self.player.frames(100 + step / 30)
        net = frames.pop(scene.NET, None)
        lights = {d.id: {"name": d.name, "kind": d.kind, "by": "demo", "state": "Lit", "fps": 30, "map": "published", "proof": "",
                         "effect": "", "clock": None, "steady": False, "because": "", "keeps": False, "power": "", "fed": True,
                         "battery": False, "beside": "", "effects": {}} for d in self.found}
        self.frame = {"asleep": False, "devices": {}, "lights": lights, "ready": True, "follows": None, "status": "Lit", "rule": "",
                      "why": {}, "fix": None, "code": self.bridge.code, "folder": str(self.settings.FOLDER), "release": self.ipc.RELEASE,
                      "shown": {name: [look["name"] if look else "", mode] for name, (look, mode, _) in self.player.shown.items()},
                      "colors": {id: b64encode(frames[id]).decode() for id in lights}, "touches": [], "points": 1.}
        if net:
            nodes = self.player.net[2]
            self.frame["mesh"] = {"on": self.net, "apart": data["mesh"].get(self.net, 50), "count": len(nodes),
                                  "colors": b64encode(net).decode()}
        self.spin(1)

    def spin(self, seconds, size=None):
        if size and (self.view.width(), self.view.height()) != size:
            self.view.resize(*size)
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.live.publish({**self.frame, "stamp": time.monotonic()})
            self.bridge.search_text = ""  # "Searched at 14:03" says when the picture was taken
            self.bridge.tick()
            self.app.processEvents()
            time.sleep(.02)

    def tool(self, name):
        return self.view.rootContext().contextProperty(name)

    def item(self, having, under=None):
        """The first item of the window that has this property."""
        waiting = [under or self.page_root]
        while waiting:
            item = waiting.pop(0)
            if item.metaObject().indexOfProperty(having) >= 0:
                return item
            waiting += item.childItems()
        sys.exit(f"The window has nothing with {having!r}")

    def go(self, place, seconds=2.5, tall=None):
        self.page_root.setProperty("place", place)
        self.spin(seconds, (SIZE[0], tall or SIZE[1]))

    def grab(self):
        picture = self.view.grabWindow()
        if picture.width() != 2 * self.view.width() or self.page_root.width() != self.view.width():
            sys.exit(f"The window of {self.view.width()} was drawn {picture.width()} pixels wide, with pages of {self.page_root.width():.0f}")
        return picture.convertToFormat(picture.Format.Format_RGB888)

    def save(self, name):
        path = IMAGES / f"{name}.jpg"  # PNG would be five times as large, and every new set stays in the history
        self.grab().save(str(path), "JPG", 90)
        print(f"{path.relative_to(ROOT).as_posix()}  {path.stat().st_size // 1024} KB", flush=True)

    # The pages

    def desk(self):
        self.go("desk")
        self.save("screenshot-desk")

    def mesh(self):
        self.go("desk", 1)
        self.net = "desk"
        self.tool("G").setTab("mesh")
        self.tool("L").toggle()
        self.spin(.5)
        self.arrange()
        self.spin(1.5)
        self.save("screenshot-mesh")
        self.tool("L").toggle()
        self.tool("G").setTab("layout")
        self.net = ""
        self.arrange()

    def gear(self):
        self.go("gear", tall=TALL["gear"])
        self.save("screenshot-gear")

    def looks(self):
        self.go("profiles", .5, TALL["looks"])
        self.item("shelf").setProperty("shelf", "")  # the ready-made ones, all of them
        self.spin(8)  # the small pictures are drawn a few at a time
        self.save("screenshot-looks")

    def settings_(self):
        store = self.bridge.store
        folder, store.folder = store.folder, Path("%LOCALAPPDATA%/V4 Lighting" if sys.platform == "win32" else "~/v4-lighting")
        self.tool("O").openSection("lights")
        self.go("settings", tall=TALL["settings"])
        self.save("screenshot-settings")
        store.folder = folder
        self.go("gear", .2)

    def room(self):
        if not self.tool("R").property("able"):
            sys.exit("Qt Quick 3D is not installed, so there is no room")
        store = self.bridge.store
        data = json.loads(store.path.read_text(encoding="utf-8"))
        data["rooms"] = room_of(store.data["desk"])
        time.sleep(.05)
        store.path.write_text(json.dumps(data), encoding="utf-8")
        self.spin(1)
        if store.problems:
            sys.exit(f"The made-up room is not right: {store.problems}")
        self.arrange()
        self.go("room", 4)
        page = self.item("yaw")
        for name, value in (("yaw", 27.), ("tilt", 27.), ("seenFrom", "")):
            page.setProperty(name, value)
        page.setProperty("away", page.property("away") * .86)
        self.spin(3)
        self.save("screenshot-room")

    def desk_alone(self):
        """The desk and nothing else, as the tab "Preview" shows it."""
        from PySide6.QtCore import QRect
        self.go("desk", .5, 960)  # higher than the desk needs, so that the buttons of the view stay out of the cut
        self.tool("G").setTab("preview")
        self.spin(2.5)
        page = self.item("fitted")
        s, mid, stage = page.property("s"), page.property("mid"), page.property("stage")
        x, y = stage.x() + stage.width() / 2 - mid.x() * s, stage.y() + stage.height() / 2 - mid.y() * s  # the middle of the desk
        picture = self.grab().copy(QRect(*(round(2 * v) for v in (x - 845 * s, y - 430 * s, 1690 * s, 860 * s))))
        self.tool("G").setTab("layout")
        return picture


# The social preview

def social(desk):
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QRadialGradient
    picture = QImage(1280, 640, QImage.Format_RGB888)
    picture.fill(QColor("#08090b"))
    p = QPainter(picture)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    for x, y, color in ((1040, 120, "#4f8cff"), (760, 620, "#e24be6"), (1240, 540, "#ff8c52")):
        glow = QRadialGradient(QPointF(x, y), 420)
        shade = QColor(color)
        shade.setAlpha(38)
        glow.setColorAt(0, shade)
        shade.setAlpha(0)
        glow.setColorAt(1, shade)
        p.fillRect(picture.rect(), glow)
    # the desk
    frame = QRectF(576, 130, 660, 660 * desk.height() / desk.width())
    frame.moveTop(320 - frame.height() / 2)
    outline = QPainterPath()
    outline.addRoundedRect(frame, 18, 18)
    p.save()
    p.setClipPath(outline)
    p.drawImage(frame, desk)
    p.restore()
    p.setPen(QPen(QColor("#3a3f4b"), 2))
    p.setBrush(Qt.NoBrush)
    p.drawPath(outline)
    p.drawImage(QRectF(72, 112, 108, 108), drawn("icon", 216))

    def write(text, y, size, color, weight=QFont.Normal):
        font = QFont("Barlow Semi Condensed")
        font.setPixelSize(size)
        font.setWeight(weight)
        p.setFont(font)
        p.setPen(QColor(color))
        p.drawText(QPointF(72, y), text)
    write("V4 Lighting", 326, 100, "#f3f1ec", QFont.DemiBold)
    write("One place for the lights", 394, 42, "#f3f1ec")
    write("of a whole desk and room.", 442, 42, "#f3f1ec")
    write("Keyboard, mouse, mat and strips as one picture", 500, 25, "#aeb1ba")
    write("Open source  ·  Windows and Linux", 544, 25, "#ffdf9e", QFont.DemiBold)
    p.end()
    picture.save(str(IMAGES / "social.png"))
    print(f"docs/images/social.png  {(IMAGES / 'social.png').stat().st_size // 1024} KB")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", nargs="*", help=" ".join([*SHOTS, "social", "icons"]) + " (all without any)")
    args = parser.parse_args()
    wanted = set(args.what or [*SHOTS, "social", "icons"])
    if unknown := wanted - {*SHOTS, "social", "icons"}:
        parser.error(f"unknown: {', '.join(sorted(unknown))}")

    with tempfile.TemporaryDirectory(prefix="v4-shots-", ignore_cleanup_errors=True) as temporary:
        folder = Path(temporary)
        os.environ.update(V4_INSTANCE=f"shots-{os.getpid()}", V4_DATA=temporary, V4_SHARED=temporary, LOCALAPPDATA=temporary,
                          XDG_CONFIG_HOME=temporary, QT_ENABLE_HIGHDPI_SCALING="0", QT_SCALE_FACTOR="2", QSG_RENDER_LOOP="basic",
                          # Qt asks the system, not LOCALAPPDATA, where the app's cache is: without these it writes into the user's
                          QML_DISABLE_DISK_CACHE="1", QT_DISABLE_SHADER_DISK_CACHE="1", QSG_RHI_DISABLE_DISK_CACHE="1")
        for name in ("QT_QPA_PLATFORM", "QT_QUICK_BACKEND"):
            os.environ.pop(name, None)
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT))
        IMAGES.mkdir(parents=True, exist_ok=True)

        from PySide6 import QtCore
        QtCore.QStandardPaths.setTestModeEnabled(True)  # and whatever else Qt keeps goes to its folders for tests
        problems = []
        QtCore.qInstallMessageHandler(lambda kind, where, text: problems.append(text) if ".qml" in text else None)
        if wanted == {"icons"}:
            from PySide6.QtGui import QGuiApplication
            application = QGuiApplication(["screenshots", "-platform", "offscreen"])
            icons()
            del application
            return
        studio = Studio(folder)
        for name in SHOTS:
            if name in wanted:
                getattr(studio, "settings_" if name == "settings" else name)()
        if "social" in wanted:
            social(studio.desk_alone())
        if "icons" in wanted:
            icons()
        studio.view.setSource(QtCore.QUrl())  # before the bridge goes, which every page uses
        studio.view.close()
        if problems:
            sys.exit("Qt said:\n" + "\n".join(dict.fromkeys(problems)))


if __name__ == "__main__":
    main()
