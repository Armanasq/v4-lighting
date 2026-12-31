"""The page Screen saver, under the name `X`: what plays, when it comes, and all of it in small as it will be in this place: the picture, the keys and the wall by the same world.

It plays only while the page is seen (open() to close()). Nothing of it goes to the lights: those are the service's, once the saver itself runs, see service/saving.py.
"""
import copy
import os
import sys
import threading
import time
from contextlib import suppress

import numpy as np
from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from ..core import desk as desks
from ..core import pictures, savers
from ..core.savers import stage as stages
from ..system import awake
from .saver import monitors
from .showing import Numbers, Showing

ANY = "any"
SEED = 5
ROW = "saver"                   # in Bridge.rows: the lights of the big preview
LAMPS = savers.PLACES // 2      # that the shader of the wall takes
TELLS = {"on": "Screen saver", "minutes": "When the screen saver comes", "battery": "Screen saver on battery", "screens": "Monitors of the screen saver", "late": "Lights early or late", "softly": "Wake softly",
         "after": "Lights after the screen", "colors": "Colors", "pace": "Pace", "much": "How much"}


class Wall(Numbers):
    """The wall and the desk behind the picture: window/shaders/saver_room.frag. Each of its lamps stands for some of the lights there."""
    def __init__(self, lamps, stage, parent=None):
        super().__init__("room", parent)
        self.stage, self.parts, self.rows = stage, [], np.zeros((savers.PLACES, 4), np.float32)
        for kind, most in ((stages.RING, 20), (stages.REAR, 6), (stages.FLOOR, 5)):
            found = np.flatnonzero(lamps.what == kind)
            if kind != stages.RING:
                found = found[np.argsort(lamps.points[found, 0])]
            self.parts += [(kind, some) for some in np.array_split(found, min(most, len(found))) if len(some)] if len(found) else []
        x, y, z, wide, high, _ = stage.screen
        self.rows[0] = len(self.parts), stage.desk[0], stage.desk[1], 1. if stages.PICTURE in stage.there else 0.
        self.rows[1] = x, z, wide, high
        for n, (kind, some) in enumerate(self.parts[:LAMPS - 1]):
            place = lamps.points[some].mean(axis=0)
            self.rows[2 + 2 * n] = place[0], place[2], 0, kind
        self.some = [some for _, some in self.parts[:LAMPS - 1]]

    def show(self, light):
        for n, some in enumerate(self.some):
            self.rows[3 + 2 * n, :3] = light[some].mean(axis=0)
        self.take(self.rows)


class Savers(QObject):
    changed = Signal()
    played = Signal()       # another world is shown

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.row, self.picture, self.back, self.small, self.key, self.sleeps, self.asked = bridge, 0, None, None, {}, None, None, 0
        self.scenery, self.gone = [], []
        bridge.changed.connect(self._look), bridge.gear.connect(self._look), bridge.ticked.connect(self._tick)

    data = property(lambda self: self.bridge.store.data)
    said = property(lambda self: self.data.get("saver") or savers.USUAL)

    # What is set

    @Property("QVariantMap", notify=changed)
    def all(self):
        said, sleeps = self.said, self.sleeps
        early = said["on"] and sleeps and sleeps <= said["minutes"] * 60
        return {**{key: said[key] for key in ("on", "saver", "minutes", "battery", "screens", "late", "softly", "after")}, "monitors": len(QGuiApplication.screens()),
                "trouble": (self.bridge.frame or {}).get("no_idle", "") if said["on"] else "",
                "when": f"Your system puts the screen off after {_time(sleeps)}, so the picture is not seen then. Set less than that here, or more there." if early else "",
                "wayland": sys.platform != "win32" and os.environ.get("XDG_SESSION_TYPE") == "wayland"}

    @Property("QVariantList", constant=True)
    def worlds(self):
        found = [{"name": name, "label": saver.label, "about": saver.about} for name, saver in savers.SAVERS.items()]
        return [*found, {"name": ANY, "label": "Surprise me", "about": "Another one each time."}]

    @Property("QVariantMap", notify=changed)
    def one(self):
        """The one that is chosen."""
        name = self.said["saver"]
        if name == ANY:
            return {"name": ANY, "label": "Surprise me", "about": "Another one of these each time, but not your own.", "how": "The preview shows one of them.", "colors": [], "sets": [], "asks": [], "pace": 0, "much": {}, "usual": True}
        saver, own = savers.SAVERS[name], self.said["sets"].get(name, {})
        colors = own.get("colors", list(saver.colors))
        much = dict(zip(("label", "low", "high"), saver.much), value=own.get("much", saver.much[3])) if saver.much else {}
        return {"name": name, "label": saver.label, "about": saver.about, "how": saver.how, "colors": [f"#{c:06x}" for c in colors], "pace": round(own.get("pace", 1.) * 100), "much": much, "usual": not own,
                "sets": [{"label": label, "colors": [f"#{c:06x}" for c in some], "on": list(some) == colors} for label, some in saver.sets],
                "asks": [{"key": key, "label": label, "value": own.get(key, choices[0][0]), "options": [{"name": n, "label": l} for n, l in choices]} for key, label, choices in saver.asks]}

    def _edit(self, text, change, drag=None):
        def whole(data):
            said = data["saver"] = copy.deepcopy(data.get("saver") or savers.USUAL)
            change(said)
            data["saver"] = savers.clean(said)[0]
        return self.bridge._edit(text, whole, drag)

    @Slot(str, "QVariant")
    @Slot(str, "QVariant", str)
    def set(self, key, value, drag=""):
        value = round(value) if key in savers.LIMITS else value
        self._edit(TELLS[key], lambda said: said.update({key: value}), drag)

    @Slot(str)
    def choose(self, name):
        if name != self.said["saver"]:
            label = next(one["label"] for one in self.worlds if one["name"] == name)
            self._edit(f"Screen saver {label}", lambda said: said.update(saver=name))

    @Slot(str, "QVariant")
    @Slot(str, "QVariant", str)
    def setOne(self, key, value, drag=""):
        """Something of the chosen one: "colors" as strings, "pace" in percent, "much", or what it asks besides."""
        name = self.said["saver"]
        value = [int(str(c).lstrip("#")[-6:], 16) for c in value] if key == "colors" else value / 100 if key == "pace" else round(value) if key == "much" else value
        saver = savers.SAVERS[name]
        self._edit(f"{TELLS.get(key) or next(label for k, label, _ in saver.asks if k == key)} of {saver.label}", lambda said: said["sets"].setdefault(name, {}).update({key: value}), drag)

    @Slot(int, str, str)
    def setColor(self, number, color, drag):
        colors = self.one["colors"]
        colors[number] = color
        self.setOne("colors", colors, drag)

    @Slot()
    def usual(self):
        name = self.said["saver"]
        self._edit(f"{savers.SAVERS[name].label} as it was", lambda said: said["sets"].pop(name, None))

    @Slot()
    def tryIt(self):
        """The real one, on the monitors and all lights, until a key or the mouse ends it."""
        self.bridge.store.refresh()
        with suppress(OSError):
            awake.begin(self.said["saver"])

    # What it looks like

    @Slot()
    def open(self):
        self.row = self.bridge.hold(ROW)
        self._look()
        if time.monotonic() - self.asked > 60:
            self.asked = time.monotonic()

            def ask():
                self.sleeps = awake.sleeps()
                with suppress(RuntimeError):    # the window is closed
                    self.changed.emit()
            threading.Thread(target=ask, daemon=True).start()

    @Slot()
    def close(self):
        if self.row:
            self.bridge.release(ROW)
        gone = [self.picture, self.back, *self.small.values()]
        self.row, self.key, self.picture, self.back, self.small = 0, None, None, None, {}
        self._show(gone)

    def _look(self):
        """Make the world anew when something that it is made of has changed."""
        self.changed.emit()
        if not self.row:
            return
        screens, _ = monitors(QGuiApplication.screens())
        devices = [device for device in self.bridge.devices.values() if device in self.bridge.there]
        name, set_ = self.said["saver"], self.said["sets"]
        key = (name, repr(set_.get(name)), repr(self.data["desk"]), tuple(device.id for device in devices), self.bridge.version, repr(screens))
        if key == self.key:
            return
        there = self.key and self.key[2:] == key[2:]
        same, self.key = there and self.key[0] == name, key
        self.stage, self.devices = stages.of(self.data, devices, screens), devices
        self.points = [(device, points) for device, points in stages.points(self.data, devices)]
        kinds, spots = [d.kind for d, p in self.points for _ in p], [spot for _, p in self.points for spot in p]
        self.lamps = stages.Lamps(kinds, spots, self.stage.desk[1], self.stage)
        self.order = np.array([self.bridge.first[d.id] + i for d, p in self.points for i in range(len(p))], int)
        shown = savers.show(name, self.data, SEED if name != ANY else None)
        since = time.monotonic() - self.picture.began if same and self.picture else max(0., savers.SAVERS[shown["name"]].seen - 6)    # a color that is changed does not begin the world anew
        gone, self.picture = [self.picture, self.back], Showing({**shown, **savers.today(shown["name"])}, self.stage, time.monotonic() - since)
        self.back = Wall(self.lamps, self.stage)
        if not there:   # the small ones do not depend on which is chosen
            gone, self.small = [*gone, *self.small.values()], {}
        self.scenery = [{"number": n, "x": x, "y": y, "angle": place.angle} for n, (id, device) in enumerate(self.bridge.devices.items()) for d, place, x, y in self._flat() if d == id]
        self._show(gone)

    def _show(self, gone):
        """The pictures take what is there now, and only then what was goes."""
        self.gone = gone
        self.played.emit()
        self.gone = []

    def _flat(self):
        """The devices that lie on the desk: (id, place, x, y)."""
        for id, (device, place) in desks.places(self.data["desk"], self.devices).items():
            if device.kind != "strip" and abs(place.y) < self.stage.desk[1]:
                yield id, place, place.x, place.y

    def _tick(self):
        if not self.row or not self.picture:
            return
        t = time.monotonic() - self.picture.began
        light = self.picture.world.light(self.lamps, t) if len(self.lamps) else np.zeros((0, 3))
        if len(light):
            self.bridge.colors[self.row, self.order] = pictures.encoded(light)
            self.bridge.fresh.add(self.row)
        self.back.show(light)

    world = Property(QObject, lambda self: self.picture, notify=played)
    wall = Property(QObject, lambda self: self.back, notify=played)
    lights = Property(int, lambda self: self.row, notify=played)
    lying = Property("QVariantList", lambda self: self.scenery, notify=played)

    @Property("QVariantList", notify=played)
    def screens(self):
        """Where the pictures are, in mm: [[left, lower edge, width, height], ...], the main one first."""
        return [[x - wide / 2, z, wide, high] for x, _, z, wide, high, _ in self.stage.screens] if self.picture else []

    @Property("QVariantList", notify=played)
    def desk(self):
        return [*self.stage.desk] if self.picture else [1200., 600.]

    @Slot(str, result=QObject)
    def still(self, name):
        """One of the small pictures: a moment of it, that goes on while it is pointed at."""
        if not self.picture:
            return None
        set_ = repr(self.said["sets"].get(name))
        found = self.small.get(name)
        if not found or found.set != set_:
            self.gone.append(found)     # until all pictures have taken the new one, see _show()
            found = self.small[name] = Showing({**savers.show(name, self.data, SEED), **savers.today(name)}, self.stage, time.monotonic() - savers.SAVERS[name].seen)
            found.set = set_
            found.tick()
        return found


def _time(seconds):
    return f"{seconds / 60:g} min" if seconds >= 60 else f"{seconds} s"

