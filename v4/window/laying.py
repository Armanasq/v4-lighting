"""What the Desk page shows and can do with the pictures of a profile, under the name `W`, and the colors that any effect can take from one.

Each is a layer of the profile, see core/pictures.py. Its frame is in mm from the middle of the desk. Every step of a drag is saved, so the lights
follow; all of one drag is one step to undo. A chosen file is read beside this thread, by a process of its own: decoding.py.
"""
import math
import threading
import time

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QImage

from ..core import desk, looks, pictures, room
from .bridge import hexed
from .decoding import Refused, ask
from .desk import measure, plain, read
from .regions import SIDES

FITS = {"cover": "Fill", "contain": "Whole", "stretch": "Stretch"}
MOVES = {"still": "Lies still", "sway": "Goes to and fro", "zoom": "Comes nearer and goes back", "left": "Runs to the left", "right": "Runs to the right",
         "up": "Runs to the back", "down": "Runs to the front"}
NAMES = {"angle": "Turn", "width": "Size of", "height": "Size of", "seconds": "Pace of"}


class Laying(QObject):
    changed = Signal()

    def __init__(self, bridge, table, view):
        super().__init__(bridge)
        self.bridge, self.table, self.view = bridge, table, view
        self.held, self.wish = None, None    # what the mouse holds and where that was, and where it is now
        self.grip, self.gripped = time.time_ns(), (None, 0.)
        self.reading = None                  # (thread, what for, the layer it is for, the profile, what came of it)
        bridge.changed.connect(self.changed)
        bridge.ticked.connect(self._tick)

    data = property(lambda self: self.bridge.store.data)
    look = property(lambda self: self.bridge._look())  # the profile, or on the page of a device that has its own, that one

    # What is there

    def _layers(self):
        """The top one first."""
        return [layer for layer in reversed(self.look["layers"]) if layer["pattern"] == "picture"] if self.look else []

    def _layer(self):
        there = self._layers()
        return next((layer for layer in there if layer["id"] == self.bridge.layer), there[0] if there else None)

    def _said(self, layer):
        said = layer.get("picture") if isinstance(layer.get("picture"), dict) else {}
        return pictures.checked(said if "width" in said else {**self._frame("desk"), **said})

    def _frame(self, where):
        """The place of a picture that covers this, with the whole area of the lights at the edge of the keyboard."""
        thing = next((t for t in self.table.all if t["id"] == self.bridge._main()), None) if where == "keyboard" else None
        if thing:
            return {"x": thing["x"], "y": thing["y"], "width": thing["width"] + pictures.KEY, "height": thing["height"] + pictures.KEY, "angle": thing["angle"]}
        width, depth = desk.size(self.data["desk"])
        return {"x": 0., "y": 0., "width": width, "height": depth, "angle": 0.}

    def _source(self, name):
        """Where QML finds the first frame of this picture, or ""."""
        picture = pictures.load(name)
        if not picture:
            return ""
        frame = picture.frames[0]
        self.bridge.pictures.images.setdefault("laid" + name, lambda: QImage(frame.tobytes(), frame.shape[1], frame.shape[0], frame.shape[1] * 4, QImage.Format_RGBA8888).copy())
        return "image://v4/laid" + name

    @Property("QVariantList", notify=changed)
    def list(self):
        """The lowest first, as they are drawn."""
        chosen, labels = self._layer(), self.bridge.labels(self.look) if self.look else {}
        return [{**(said := self._said(layer)), "id": layer["id"], "name": labels[layer["id"]], "on": layer.get("on", True), "chosen": layer is chosen, "source": self._source(said["file"])}
                for layer in reversed(self._layers())]

    @Property("QVariantMap", notify=changed)
    def one(self):
        """The chosen one, for its settings."""
        layer = self._layer()
        if not layer:
            return {"id": -1}
        said, unit = self._said(layer), self.table.unit
        picture, name = pictures.load(said["file"]), self.bridge.labels(self.look)[layer["id"]]
        texts = {key: measure(said[key], unit) for key in ("x", "y", "width", "height")}
        note = ("This picture is gone from this computer. Choose it again." if not picture else
                f"An animation of {len(picture.delays)} pictures in {plain(picture.ends[-1], 1)} s. The lights play it, here you see the first one." if len(picture.delays) > 1 else
                "This one is an example. Choose a picture of your own." if said["file"] == pictures.SAMPLE else "")
        return {**said, "id": layer["id"], "name": name, "on": layer.get("on", True), "note": note, "missing": not picture, "sample": said["file"] == pictures.SAMPLE,
                "fitName": FITS[said["fit"]], "moveName": MOVES[said["move"]], "texts": {**texts, "angle": plain(said["angle"], 1), "seconds": plain(said["seconds"], 1)},
                "says": f"{name}, {texts['width']} by {texts['height']} {unit}, its middle at {texts['x']}, {texts['y']}, turned {plain(said['angle'], 1)} degrees"}

    onDesk = Property(bool, lambda self: bool(self.look) and self.look["name"] == self.bridge.current, notify=changed)  # whether the Desk page shows this profile
    busy = Property(bool, lambda self: self.reading is not None, notify=changed)
    fits = Property("QVariantList", lambda self: [{"name": name, "label": label} for name, label in FITS.items()], constant=True)
    moves = Property("QVariantList", lambda self: [*MOVES.values()], constant=True)
    keyboard = Property(bool, lambda self: self.bridge._main() is not None, notify=changed)
    handles = Property("QVariantList", lambda self: [{"a": a, "b": b, "name": name} for (a, b), name in SIDES.items()], constant=True)

    # Choosing one from a file

    @Slot(QUrl, str)
    def open(self, url, what):
        """what: new, other for the chosen one, or colors for the effect whose settings are shown."""
        if self.reading or not self.look or not url.toLocalFile():
            return
        path, found = url.toLocalFile(), []

        def work():
            try:
                pictures.tidy()  # before the new one is there, which nothing names yet
                found.append(pictures.save(ask(path)))
            except Refused as error:
                found.append(error)
            except OSError as error:
                found.append(Refused(f"Could not keep the picture: {error.strerror or error}"))
            except Exception as error:  # else the window would wait for ever
                found.append(Refused(f"The picture could not be read: {type(error).__name__}"))
        layer = self._layer() if what == "other" else None
        number = layer["id"] if layer else self.bridge.layer
        self.reading = threading.Thread(target=work, daemon=True), what, number, self.look["name"], found
        self.reading[0].start()
        self.changed.emit()

    def _finish(self):
        (_, what, number, look, found), self.reading = self.reading, None
        self.changed.emit()
        name = found[0] if found else Refused("The picture could not be read. Try again.")
        picture = None if isinstance(name, Refused) else pictures.load(name)
        if not picture:
            self.bridge.say(str(name) if isinstance(name, Refused) else "The picture could not be read. Try again.")
            return
        colors = pictures.palette(picture)
        if what == "colors":
            if number == self.bridge.layer:
                self.bridge.setColors([hexed(color) for color in colors], "")
            return
        # What has nothing around it is a sign, to be seen whole; anything else fills its frame
        fresh = {"file": name, "fit": "contain" if (picture.frames[..., 3] < 128).any() else "cover"}
        made = []

        def edit(data):
            now = looks.find(data, look)
            layer = looks.layer(now, number) if what == "other" else None
            if layer and layer["pattern"] == "picture":
                had = layer.get("picture") if isinstance(layer.get("picture"), dict) else {}
                layer["picture"] = {**(had if "width" in had else {**had, **self._frame("keyboard")}), **fresh}
                layer["colors"] = colors  # for whatever shows the colors of a profile
                made.append(number)
            else:
                made.append(self.bridge.put_layer(now, {"pattern": "picture", "colors": colors, "picture": {**self._frame("keyboard"), **fresh}}, "base"))
        if self.bridge._edit("New picture" if what == "new" else "Another picture", edit):
            self.choose(made[0])

    # Changing

    @Slot(int)
    def choose(self, number):
        self.bridge.layer = number
        self.bridge.changed.emit()

    def _save(self, text, change, drag=None):
        layer = self._layer()
        if not layer:
            return False
        look = self.look["name"]
        name, number, said = self.bridge.labels(self.look)[layer["id"]], layer["id"], self._said(layer)
        fresh = pictures.checked({**said, **change})
        fresh = {key: round(value, 3) if isinstance(value, float) else value for key, value in fresh.items()}
        self.bridge.layer = number

        def edit(data):
            had = layer.get("picture")
            looks.layer(looks.find(data, look), number)["picture"] = {**(had if isinstance(had, dict) else {}), **fresh}
        return self.bridge._edit(f"{text} {name}", edit, drag)

    @Slot(str, str)
    def set(self, key, label):
        """fit by its name, move as the list has it."""
        self._save("Fit of" if key == "fit" else "Movement of", {key: label if key == "fit" else next(name for name, text in MOVES.items() if text == label)})

    @Slot(float, str)
    def setLight(self, value, drag):
        self._save("Brightness of", {"light": value}, drag)

    @Slot(str, str)
    def setNumber(self, key, text):
        value = read(text, "" if key in ("angle", "seconds") else self.table.unit)
        if value is None:
            self.bridge.say("Please enter a number.")
            self.changed.emit()
            return
        self._save(NAMES.get(key, "Move"), {key: float(value % 360 if key == "angle" else value)})

    @Slot(str)
    def put(self, where):
        """On the keyboard or over the whole desk."""
        self._save("Move", self._frame(where))

    @Slot()
    def remove(self):
        layer = self._layer()
        if layer:
            look, name = self.look["name"], self.bridge.labels(self.look)[layer["id"]]
            self.bridge._edit(f"Remove {name}", lambda data: looks.find(data, look)["layers"].remove(looks.layer(looks.find(data, look), layer["id"])))

    @staticmethod
    def _pulled(was, handle, x, y):
        """With this side or corner brought here. The other side stays."""
        a, b = [*SIDES][handle]
        u, v = room.turned(x - was["x"], y - was["y"], -was["angle"])
        width = desk.bounded(a * u + was["width"] / 2, pictures.LIMITS["width"]) if a else was["width"]
        height = desk.bounded(b * v + was["height"] / 2, pictures.LIMITS["height"]) if b else was["height"]
        dx, dy = room.turned(a * (width - was["width"]) / 2, b * (height - was["height"]) / 2, was["angle"])
        return {"x": was["x"] + dx, "y": was["y"] + dy, "width": width, "height": height}

    @Slot(float, float, result=int)
    def at(self, x, y):
        """The picture under the mouse, the top one, or -1."""
        for layer in sorted(self._layers(), key=lambda layer: layer is not self._layer()):
            said = self._said(layer)
            u, v = room.turned(x - said["x"], y - said["y"], -said["angle"])
            if abs(u) <= said["width"] / 2 and abs(v) <= said["height"] / 2:
                return layer["id"]
        return -1

    @Slot(str, float, float, int)
    def grab(self, what, x, y, handle):
        """what: move, turn or pull, that is a handle."""
        layer = self._layer()
        if layer:
            self.grip += 1
            self.held = what, x, y, self._said(layer), handle

    @Slot(float, float, bool)
    def drag(self, x, y, free):
        self.wish = (x, y, free) if self.held else None

    def _tick(self):
        if self.reading and not self.reading[0].is_alive():
            self._finish()
        if not self.wish or not self.held:
            return
        (x, y, free), (what, x0, y0, was, handle), self.wish = self.wish, self.held, None
        if what == "move":
            change = {"x": was["x"] + x - x0, "y": was["y"] + y - y0}
        elif what == "turn":
            angle = math.degrees(math.atan2(x - was["x"], was["y"] - y))
            right = round(angle / 90) * 90
            change = {"angle": float(right if not free and abs(angle - right) < 5 else round(angle)) % 360}
        else:
            change = self._pulled(was, handle, x, y)
        self._save({"turn": "Turn", "pull": "Size of"}.get(what, "Move"), change, f"laying{self.grip}")

    @Slot()
    def drop(self):
        self._tick()
        self.held = self.wish = None

    @Slot(result=bool)
    def cancel(self):
        """Whether there was a drag to take back."""
        if not self.held:
            return False
        self.held = self.wish = None
        self.bridge.let_go(f"laying{self.grip}")
        return True

    @Slot(int, int, int)
    def nudge(self, handle, dx, dy):
        """By so many mm: a side or corner, or with -1 all of it."""
        layer = self._layer()
        if not layer or self.held:
            return
        was, now = self._said(layer), (layer["id"], handle)
        if self.gripped[0] != now or time.monotonic() - self.gripped[1] > 1:  # presses in quick succession are one step
            self.grip += 1
        self.gripped = now, time.monotonic()
        change = {"x": was["x"] + dx, "y": was["y"] + dy}
        if handle >= 0:
            a, b = [*SIDES][handle]
            along = room.turned(a * was["width"] / 2, b * was["height"] / 2, was["angle"])
            change = self._pulled(was, handle, was["x"] + along[0] + dx, was["y"] + along[1] + dy)
        self._save("Move" if handle < 0 else "Size of", change, f"laying{self.grip}")

    # A color from the window

    @Slot(float, float, result=str)
    def pixel(self, x, y):
        """The color that the window shows there."""
        image = self.view.grabWindow()
        scale = image.width() / max(self.view.width(), 1)
        return image.pixelColor(min(int(x * scale), image.width() - 1), min(int(y * scale), image.height() - 1)).name() if not image.isNull() else ""
