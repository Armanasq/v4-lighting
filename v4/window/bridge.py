"""What QML shows and what it can do, under the name `D`. The only part of the window that knows the app's data.

It reads looks.json through core/store.py and the live colors through core/ipc.py, and writes only edits and
presses. Everything that lights a device happens in the service.
"""
import copy
import json
import logging
import re
import sys
import threading
import time
from base64 import b64decode
from dataclasses import replace

import numpy as np
from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import desk, ipc, looks, regions, room, scene, secrets, settings, signals
from ..core.layout import KEY_AT
from ..core.store import Store
from ..devices import catalog, detect, power
from ..engine import native, samples
from ..system import setup, steelseries_gg
from . import adding, inside, keycaps, light, testing
from .lamps import Lamps

OWN_JOBS = {  # what the window does itself, as (button, what will happen)
    "gg": ("Start SteelSeries GG", "Windows may ask for your permission."),
    "takeover": ("Use this one", "The other copy stops running the lights, and this one takes over."),
}
NUMBER = re.compile("[0-9a-f]{4}:[0-9a-f]{4}")  # of a USB or Bluetooth product, as the system lists them
STARTING = 120  # seconds that the first start of a service may take, as it may have to build the engine
ROWS = 160          # pictures that can be in view at once, the live one included
AWAY = 10    # seconds until a device that is gone leaves the desk
GONE = 2     # the same if it is one with a plug, and the system does not list it any more either
SILENT = 5   # seconds without sound until the window says that this is why a light is dark
PREVIEWS = .008  # seconds that all previews together may take for a picture
VISIBLE, SHARE = .45, .11  # a small picture shows something if this share of its lights is at least this bright, see Arranged.show()
AHEAD, STEP = 15., .2  # seconds that it may be ahead of the start of its effect, to begin where there is something to see
# What the small picture of an effect gets that would tell nothing by itself: a map without keys, and a day that takes an hour
TELLING = {"map": {"keys": {**dict.fromkeys("QWERTYUIOP", 0xFF3D7F), **dict.fromkeys("ASDFGHJKL", 0xFFB020), **dict.fromkeys("ZXCVBNM", 0x20C8FF)}}, "day": {"seconds": 60}}
NIGHT = {"pattern": "sync", "colors": [0x2C4488]}  # lies under the small picture of "being", which is a few lights large and alone in the dark
FRESH = 2.          # seconds after which a frame of the service is too old to show
KEEP = {"id", "on", "blend", "opacity", "lights", "when", "after", "signal", "only", "follow", "timeline"}  # of a layer, when it gets another effect
STILL, STILL_ABOUT = "one", "One color that stays as it is."  # in the list of effects, see Bridge._still()
SEALED = "It takes only the moment of each key, not which one, and the place of the pointer, and only while this shows."
POINTED = "Only the place of the pointer is read, and only while this shows. Keyboards and strips show it best: a mousepad of one light only says that it is there."
SCREENED = "While this shows, a small blurred copy of your screen is read many times a second. It stays in this computer's memory, and is never saved or sent. " \
           "The lights show what is nearest to them, so place them on the Desk page first, and a strip behind a monitor there too."
NOTES = {"being": "It notices keys, the pointer and how loud the sound is. About every two minutes it looks at a small blurred copy of your screen for a moment, for one color to drink. "
                  "It changes over weeks only if you let the lights remember your days, in Settings under Apps.",
         "dream": "It dreams of your own days only if you let the lights remember them, in Settings under Apps. Else it dreams of a made-up day. By day this effect shows nothing, so put it above "
                  "the effect that you want then. It dreams only while the computer is on: the screen may be locked or off."}
BLENDS = {"normal": "Cover", "lighten": "Brighter wins", "add": "Add light", "screen": "Soft add", "multiply": "Tint"}
SELECTIONS = {"Movement": ("W A S D", ["W", "A", "S", "D"]), "Arrows": ("Arrows", ["↑", "←", "↓", "→"]),
              "Function": ("F keys", [f"F{i}" for i in range(1, 13)]),
              "Number pad": ("Number pad", [name for (_, column), name in KEY_AT.items() if column >= 18])}
WHITE, LAMP = [0xFFFFFF], 0xFFDF9E
# How the effects are sorted where one is picked. What is in none of them comes last, see effects()
GROUPS = {
    "Wonders": ("sea", "drummer", "unsent", "silence", "elsewhere", "sealed", "being", "dream"),  # those of engine/made.py: the whole place plays one piece
    "Colors": (STILL, "sync", "gradient", "picture", "screen", "drift", "cycle", "steps", "fixed"),
    "Movement": ("wave", "radial", "spiral", "plasma", "wipe", "checker", "breathe", "heartbeat", "scanner", "comets", "radar", "helix", "traffic"),
    "Made for strips": ("line", "turning", "level", "typed", "runners", "meet", "fill", "stack", "grower", "parts", "crossing", "timer"),
    "Made for keys": ("map", "zones", "matrix", "snake"),
    "Nature": ("storm", "lightning", "fire", "lava", "ocean", "borealis", "rain", "pond", "stars", "fireflies", "day"),
    "Simulated": ("swell", "chemical", "marbles"),
    "Scenes": ("car", "city", "street", "jungle"),
    "Self-playing games": ("blocks", "football", "hungry_snake", "wall", "rally"),
    "Pictures of music": ("mirror", "score", "halo", "spatial", "flames", "fountain", "land", "face", "drums", "dancers", "boombox", "jaws", "grains", "piano", "sheet", "roll")}
# What comes first where one light or strip is asked about, and what last: figures that need a field of keys. Nothing is left out
APT = {"strip": (("Made for strips",), ("Scenes", "Self-playing games", "Pictures of music", "Made for keys")),
       "keys": (("Made for keys", "Colors", "Pictures of music"), ("Made for strips",))}
FIRST = "heading", "axis", "direction", "tilt", "travel", "count", "minutes", "speed", "seconds", "trail"  # settings that come before the others in effects for strips
APART = {*GROUPS["Self-playing games"], *GROUPS["Pictures of music"], "cursor", "embers", "paint"} - {"jaws"}  # figures: over the whole desk they would fall between the devices
SHELVES = {"sound": "From sound", "pointer": "From the mouse", "keys": "Your keys start them"}
PALETTES = "Rainbow", "Neon", "Sunset", "Lagoon", "Ice", "Fire", "Synth City", "Lavender Field", "Warm White"
# Why a device that is found can't be lit, where docs/HARDWARE.md knows more than "no driver".
# Lights that can be left alone: where in "lights" of looks.json, and what counts if it is not there
SWITCHES = {setup.MOUSE_ID: ("msi_mouse", "on", True, "own"), "1038:113a": ("steelseries", "keyboard", False, "start")}
if sys.platform == "win32":
    SWITCHES[setup.MOUSE_ID] = ("msi_mouse", "on", True, "kept")  # on Windows nothing gives it its old lighting back
    SWITCHES[scene.TITAN_KEYBOARD.id] = ("steelseries", "keyboard", True, "start")  # the rear light has none: it can't be lit
UNKNOWN = {} if sys.platform == "win32" else {
    "1038:1146": "The driver is ready but has not been tried on the real lights yet, so it stays off."}


def hexed(value):
    return f"#{int(value):06X}"


def revealed(layer):
    """What the user gives a color or another effect is to be seen, also if it was hidden or without strength."""
    layer.pop("on", None)
    if not layer.get("opacity", 1.):
        del layer["opacity"]


def swapped(layer, effect):
    """Give a layer another effect. Its place, its lights and how it mixes stay."""
    revealed(layer)
    colors = layer.get("colors", WHITE)
    for key in set(layer) - KEEP:
        del layer[key]
    layer["pattern"] = "sync" if effect == STILL else effect
    if effect in APART:
        layer["spread"] = 1
    if effect == STILL:
        layer["colors"] = colors[:1]
    elif len(colors) > 1 and native.patterns()[effect].palette != "unused":  # with one color most effects would show nothing
        layer["colors"] = colors


def without(layer, device, others):
    """Take a layer away from a device. `others` are the ids of those that it stays on."""
    if "paint" in layer:
        layer["paint"] = [entry for entry in layer["paint"] if entry["device"] != device]
    if "lights" not in layer:
        layer["lights"] = [{"device": id} for id in others]
    else:
        layer["lights"] = [{**p, "device": id} for p in layer["lights"] for id in others if p.get("device", id) == id]


ONCE = ("Each change may wear the mouse a little, so yours is sent when it has stood still for some seconds. "
        "The picture shows the profile, not this effect. The names are those of a similar mouse.")
CARD_ONCE = ("Nobody knows whether the card stores this and wears a little with each change, so it is sent when it has stood still for some seconds, a few times a day. "
             "The picture shows the profile, not this effect.")


class Bridge(QObject):
    changed, ticked, framed, gear, said = Signal(), Signal(), Signal(), Signal(), Signal()  # framed: other colors than before

    def __init__(self, pictures, family, store=None, code=None):
        super().__init__()
        self.pictures, self.family = pictures, family
        self.store = store or Store()
        self.live, self.rooms, self.presses = ipc.Live(), ipc.Live("scene"), ipc.Presses()
        self.devices, self.placed, self.spots, self.glows, self.cells, self.first = {}, {}, {}, {}, {}, {}
        self.lamps, self.ran, self.unseen = Lamps(), {}, ""  # unseen: why the lights can't follow the screen
        self.hardware = {}  # {name: (label, unit)} of the signals that are temperatures and speeds of this computer, see cooling.py
        self.lamps.failed.connect(self._refused)
        self.lamps.changed.connect(self.gear)
        self.lamps.changed.connect(self.changed)
        self.frame, self.count, self.stamp, self.waited = None, 0, None, 0.
        self.code, self.restarts, self.since = code or ipc.code(), 0, None  # since: when the window began to wait for a service
        self.away = 0  # since when a device is missing
        self.heard, self.silent = time.monotonic(), False  # when there last was sound, or nobody listened; and whether that is long ago
        self.plugged, self.next_look = catalog.places(), 0.  # see _watch()
        self.found, self.known, self.searching, self.search_text, self.held = [], [], None, "", {}  # known: [catalog.Connected], who could light what
        self.strips, self.unchosen = {}, set()  # {id: name} of the strips on a serial port that are on, and those whose port has to be chosen again, see adding.py
        self.serial = lambda data=None: {}  # {id: its entry in looks.json} of them, by adding.py
        self.keyed = None, {}  # see `entries`
        self.agreed = {}  # {key: how "untried" names it} of what is known, see `entries` and catalog.agreed()
        self.standing, self.where, self.inside, self.lifted = None, {}, {}, {}  # see regions_lights()
        self.staged, self.stage = None, None  # see _stage()
        self.device, self.role, self.selected, self.layer = "", "base", frozenset(), None
        self.anchor = None  # the light a click with Shift counts from
        self.opened, self.paged, self.note, self.working, self.closing = None, "", "", None, False
        self.colors, self.fresh = np.zeros((ROWS, 1, 3), np.float32), set()  # and its rows that may have changed since they were drawn
        self.rows, self.previews, self.seen = {}, {}, {}  # {what: (row, times in view)}, {what: (source, Preview)}, {what: when it was last drawn}
        self.start = time.monotonic()
        if self.store.problems:
            self.say("The saved settings were damaged, so the newest backup is used. The damaged file is kept as looks.broken.json."
                     if "restored from a copy" in self.store.problems else
                     "Some saved settings were invalid and were left out. The old file is looks.broken.json.")
        self.lights, self.gone, self.told_gone = {}, set(), ("", {})  # {id: [name, backend, when it was last there]}, what was pulled, and what was said of it: {id: name}
        self.scene_now, self.live_devices = None, [scene.BLACKWIDOW_V4, scene.GOLIATHUS]  # until the service says
        self._scene()
        self.search()

    # Time

    def tick(self, seen=True):
        """Called about 30 times a second: take over what other processes changed, and show the newest frame. Not `seen`, as while the
        window is minimized: nothing is drawn, and it is called more seldom, see app.beat()."""
        now = time.monotonic()
        if ipc.receive("close"):
            self.closing = True
            return
        if self.store.refresh():
            self._apply()
        self._finish_search()
        self._watch(now)
        self.lamps.poll()
        self._pulled(now)
        message = self.rooms.read()
        if message and message["devices"] == self.scene_now:
            self.away = 0  # all are back, and the next time counts from its own start
        elif message and not self._blinks(message["devices"], now):
            self.scene_now, self.live_devices = message["devices"], [scene.device_from(d) for d in message["devices"]]
            self.lamps.ask(do="lights")
            self._scene()
        frame = self.live.read(seen) or self.frame  # nothing: read while it was written, so the last one still counts
        if frame and not -.1 <= time.monotonic() - frame["stamp"] < FRESH:  # not `now`: what came before in here may have taken longer
            frame = None
        before, self.frame = self._status(), frame
        if not frame or "bands" not in frame or frame["peak"]:
            self.heard = now
        self.silent = now - self.heard > SILENT
        ran = {id: d.get("effect") for id, d in ((self.frame or {}).get("lights") or {}).items()}
        if ran != self.ran:  # it may have been set outside this window
            self.ran = ran
            self.lamps.ask(do="lights")
        if frame:
            self.waited, self.restarts, self.since = 0., 0, None
        else:
            self._wake_service(now)
        if before != self._status():
            self.gear.emit()
            self.changed.emit()
        if frame and frame.get("screen", "") != self.unseen:
            before, self.unseen = self.unseen, frame.get("screen", "")
            if self.unseen or self.note == before:  # the lights stay dark, and nobody has to look for why
                self.say(self.unseen)
        if seen:
            self._draw(now)
        self.ticked.emit()

    def _watch(self, now):
        """Search again by itself when something was plugged in or out."""
        if now > self.next_look and not self.searching:
            self.next_look, before, self.plugged = now + 2, self.plugged, catalog.places()
            if self.plugged != before:
                self.search()

    def _blinks(self, devices, now):
        """Whether a device is only away for a moment, as while a light starts again with new settings. It stays chosen then."""
        away = {d.id for d in self.live_devices} & self.lights.keys() - {d["id"] for d in devices} - self.gone
        self.away = (self.away or now) if away else 0
        return away and now - self.away < AWAY

    def _pulled(self, now):
        """Say which devices were unplugged, wherever the user is, and close the page of one: it would show a dark device that nothing reaches.
        It cannot be told from the scene: with the last device gone the service sends the two usual ones, and one of them may be the one that was pulled."""
        if not self.frame or self.off or self.frame["asleep"]:  # then the service may hold none of them, whatever is plugged in
            self.lights = {id: [*light[:2], now] for id, light in self.lights.items()}
            return
        there = self.frame["lights"]
        for id, light in there.items():
            self.lights[id] = [self.name(id), light.get("by"), now]
        shown = self.told_gone[1] if self.note == self.told_gone[0] else {}
        self.gone -= there.keys()
        pulled = {}
        for id, (name, by, seen) in list(self.lights.items()):
            number = adding.number_of(id)
            listed = sum(c.id == number for c in self.known) > sum(adding.number_of(one) == number for one in there)  # still plugged in, or not looked for yet
            if id in there or now - seen < (GONE if NUMBER.fullmatch(number) and not listed else AWAY):
                continue
            del self.lights[id]
            if by != "network" and not listed:  # a network light only goes when the user removes it
                pulled[id] = name
        self.gone |= pulled.keys()
        told = {id: name for id, name in shown.items() if id in self.gone} | pulled  # those of one hub go one after the other, and come back so
        if told == shown:
            return
        *others, last = told.values() or [""]
        self.say(f"{', '.join(others)} and {last} are not connected any more" if others else f"{last} is not connected any more" if last else "")
        self.told_gone = self.note, told
        if self.device in self.gone:
            self.open("")
        self.gear.emit()
        self.changed.emit()

    def _wake_service(self, now):
        # A service that fails every time is not started every few seconds for ever
        if now - self.waited <= (60 if self.restarts > 5 else 5):
            return
        if (self.live.version() or 0) > ipc.VERSION:  # an updated app runs the lights: ending it would only start a loop
            self.waited = now
            self.gear.emit()
            return
        if self.waited:  # 5 s after a start there is still nothing: an older version may be in the way
            self.since = self.since or self.waited
            said = self.live.read() or {}
            if not (said.get("stamp") == 0 and said.get("code") == self.code and now - self.since < STARTING):  # not one that still starts
                ipc.send("quit", f"the window got no new picture for {now - self.since + FRESH:.0f} s and starts the service again")
                self.restarts += 1
                self.gear.emit()
        self.waited = now
        ipc.start_service()

    def _draw(self, now):
        self.colors[0] = 0
        self.fresh.add(0)
        sent = (self.frame or {}).get("colors", {})
        for id, device in self.devices.items():
            if id in sent and id in self.first:
                at, frame = self.first[id], b64decode(sent[id])
                if len(frame) == device.rows * device.columns * 3:  # not of a strip that has got another number of lights since
                    self.colors[0, at:at + len(device.leds)] = light.colors_of(frame, self.cells[id])
        self.count += 1
        begun = {what: known[1] is None or known[1].begun for what, known in self.previews.items()}  # which have something to show, or never will
        if self.count % 2 == 0 or len(begun) < len(self.rows) or not all(begun.values()):
            until, shown = time.perf_counter() + PREVIEWS, self._looked()
            part = slice(self.first.get(shown, 0), self.first.get(shown, 0) + len(self.devices[shown].leds)) if shown else slice(None)
            for what in sorted(self.rows, key=lambda what: (begun.get(what, False), self.seen.get(what, 0))):  # black ones first, then those that had to wait longest: a page full of water would take too long
                preview, row, self.seen[what] = self._preview(what), self.rows[what][0], self.count
                if preview:
                    effect = what.startswith("effect/")
                    self.colors[row] = preview.show(now - self.start, self.colors.shape[1], part if effect else slice(None), effect, until)
                    self.fresh.add(row)
                if time.perf_counter() > until:
                    break
        anew = self.drawn is None
        if anew:
            self.drawn, self.fresh = np.zeros(self.colors.shape, np.uint8), set(range(ROWS))
        rows, self.fresh = sorted(self.fresh), set()  # only these: all of them would cost most of the time that a picture may take
        drawn = (np.clip(self.colors[rows], 0, 1) * 255 + .5).astype(np.uint8)
        if np.array_equal(drawn, self.drawn[rows]) and len(rows) < ROWS:
            return  # nothing moves, so nothing is drawn: a new picture costs the graphics card the whole window
        others = (drawn[0] != self.drawn[0]).any(1)  # row 0, the lights themselves, is always among them
        self.drawn[rows] = drawn
        for number, id in enumerate(self.devices):
            own = slice(self.first[id], self.first[id] + len(self.devices[id].leds))
            if not (anew or others[own].any()):
                continue  # its glow costs more than all the rest of the picture, also while only previews move
            own = self.colors[0, own].copy()
            self.pictures.images[f"glow{number}"] = lambda glow=self.glows[id], own=own: keycaps.image((glow.picture(own) * 255 + .5).astype(np.uint8))
        self.pictures.images["colors"] = keycaps.image(self.drawn)
        self.framed.emit()

    # Devices

    def _scene(self):
        """Take over the devices the service lights. Those found that only have a known shape come after them."""
        known = {d.id: d for d in self.live_devices}
        for f in self.found:
            if f.id in scene.DEVICES:
                known.setdefault(f.id, scene.DEVICES[f.id])
        if known == self.devices:
            return
        gone = self.name(self.device) if self.device in self.devices and self.device not in known and not self._kept(self.device) else ""
        for id, device in known.items():
            if self.devices.get(id) != device:
                self.spots[id], self.glows[id], self.cells[id] = keycaps.spots(device), light.Glow(device), light.frame_cells(device)
        whole = self.device in self.devices and len(self.selected) == len(self.devices[self.device].leds)
        self.devices, at = known, 0
        if self.device in known:  # it may have other lights now, as a strip that got shorter
            lights = range(len(known[self.device].leds))
            self.selected = frozenset(lights if whole else self.selected.intersection(lights))
        for number, (id, device) in enumerate(known.items()):
            self.first[id], at = at, at + len(device.leds)
            for name, picture in keycaps.pictures(device, self.family).items():
                self.pictures.images[f"{name}{number}"] = picture
        self.colors, self.drawn = np.zeros((ROWS, max(at, 1), 3), np.float32), None
        self.previews.clear()
        self.version += 1
        if self.device not in known and not self._kept(self.device):
            self.device = ""
        if gone:  # its page closes, which must not come without a word
            self.say(f"{gone} is not lit any more")  # it was not unplugged, or _pulled() would have closed the page
        self.gear.emit()
        self.changed.emit()

    version = 0

    @Slot()
    def search(self):
        """Look for devices beside the window: Windows takes seconds to answer."""
        ipc.send("again")  # lights that could not be reached are tried again too
        if self.searching:
            return
        result = []

        def work():
            try:
                known = catalog.connected()
                result.append((detect.search(), known, {key: catalog.agreed(c) for key, c in adding.keys(known).items() if catalog.untried(c)}))
            except Exception as error:
                logging.warning("Could not search for devices: %r", error)
        self.searching = threading.Thread(target=work, daemon=True), result
        self.searching[0].start()
        self.gear.emit()

    def _finish_search(self):
        if not self.searching or self.searching[0].is_alive():
            return
        result, self.searching = self.searching[1], None
        if result:
            before, (self.found, self.known, self.agreed) = {(d.id, d.port) for d in self.found}, result[0]
            new = [d.name for d in self.found if (d.id, d.port) not in before]
            self.search_text = time.strftime("Searched at %H:%M") + (". New: " + ", ".join(new) if before and new else "")
        else:
            self.search_text = "The system did not answer. Try again."
        self._scene()
        self.gear.emit()
        self.changed.emit()  # see `there`

    @property
    def there(self):
        """The devices of the service that are really there. While there is none, it goes on with these two: the small pictures of the effects need some."""
        usual = {scene.BLACKWIDOW_V4.id, scene.GOLIATHUS.id}
        if {d.id for d in self.live_devices} != usual:
            return self.live_devices
        found = {d.id for d in self.found} | self._lit().keys()
        return [d for d in self.live_devices if d.id in found]

    def _lit(self):
        """The lights the service holds. While they are off it holds none, so the last known ones count."""
        if self.frame and self.frame["lights"]:
            self.held = {id: light for id, light in self.frame["lights"].items() if id not in self._left()}
        return self.held if self.frame and (self.frame["lights"] or self.off) else {}

    def _kept(self, id):
        """The light of a device that this app sets no lights of, only what it keeps itself (see base.Light.unlit), or None. It is not in
        `devices`: it has no place on the desk and gets no colors."""
        light = self._lit().get(id)
        return light if light and light.get("unlit") else None

    def _left(self):
        """The lights that the service gave up, so nothing reaches them any more. Their state says why."""
        return {id: light for id, light in ((self.frame or {}).get("lights") or {}).items() if light.get("stopped")}

    def _status(self):
        f = self.frame
        return f and (f.get("follows"), f["status"], f["ready"], f.get("fix"), f.get("rule"), f.get("by"), f.get("deaf"), f["asleep"], f.get("shown"), f.get("why"), self.silent, f.get("hears"), f.get("pointer"), f.get("screen"),
                      [(id, d["state"], d.get("effect"), d.get("steady"), d.get("beside"), d.get("power"), self._charge(id)) for id, d in f["lights"].items()])

    def _charge(self, id):
        return inside.charge((((self.frame or {}).get("devices") or {}).get(id) or {}).get("settings") or {})

    def name(self, id):
        return self.named(id) or self.reported(id)

    def named(self, id):
        """The name that the user gave it, or "". """
        return self._entry(id).get("name") or ""

    @Slot(str, str)
    def rename(self, id, name):
        """The user's own name for a device. Nothing or the reported name brings the reported one back."""
        name, old = desk.tidy_name(name), self.name(id)
        if name == old:
            return
        wanted, others = name, [self.name(one) for one in {*self.devices, *self._lit(), *self.lamps.known, *self.strips} - {id}]
        if name and name != self.reported(id):
            name = looks.free_name(others, name)

        def change(data):
            looks.set_device(data, id, name=name)
            if name in ("", self.reported(id)):
                del data["devices"][id]["name"]
        if self._edit(f"Rename {old}", change) and name != wanted:
            self.say(f"There is already a {wanted}, so this one is called {name}.", False)

    def reported(self, id):
        """What a device calls itself. Of several lights of the network with one name the second that was added is "... 2" and so on, whichever answers first.
        So is the second USB device of one model, by the number that its id ends with."""
        said, known, twin = self._reported(id), self.lamps.known, id.partition("#")[2]
        if twin.isdecimal():
            return f"{said} {twin}"
        same = [one for one, light in known.items() if light["name"] == known[id]["name"]] if id in known else [id]
        return f"{said} {same.index(id) + 1}" if same[0] != id else said

    def _reported(self, id):
        """Only if it says nothing the name of its model."""
        if id in self.strips:
            return self.strips[id]
        found, device = next((d for d in self.found if d.id == id), None), self.devices.get(id)
        listed = self._listed(id)
        if sys.platform == "win32" and listed and listed.family in ("steelseries-laptop", "holtek-mouse"):
            return listed.name
        if id == setup.MOUSE_ID and device:
            return device.name
        if found and found.name != detect.NAMELESS:
            return found.name
        if device or listed:
            return (device or listed).name
        return {**self._lit(), **self._left()}.get(id, {}).get("name") or self.lamps.known.get(id, {}).get("name") or (found.name if found else id)  # one that is away still has the name its driver gave, and a new one that nobody has lit yet too

    def _described(self, id, found=None):
        """One device for the Gear page. `found` is what the system says about it, if it was found that way."""
        device, lit, kept = self.devices.get(id), self._lit().get(id), self._kept(id)
        lit = None if kept else lit  # it is not lit, though the service holds it
        listed = self._listed(id)
        kind = found.kind if found else listed.kind.capitalize() if listed and listed.kind != catalog.UNKNOWN else (self._left().get(id) or kept or {}).get("kind", "other").capitalize()
        builtin = sys.platform == "win32" and listed and listed.family == "steelseries-laptop"
        if builtin:
            kind = listed.kind.capitalize()
        if kind == "Other" and (device or kept):  # the device does not say what it is, but its driver knows
            said = device.kind if device else kept["kind"]
            kind = "Light" if said == "other" else said.capitalize()
        if id in self.strips:
            kind = "Strip"
        showing = self._shown(on=True).get(id)  # the profile it has, also while the lights are off
        own = self.own(id)
        dark = id in self._dark()
        waits = self.waits(id) if lit and not dark else ""
        follows = (self.frame or {}).get("follows") or {}  # the light whose rainbow sets the pace of all others
        link = catalog.BUILT_IN if builtin else found.link if found else listed.port if listed and listed.port in catalog.APART else "USB" if listed else self._link(id)
        note = (lit.get("beside") or "") if lit else self._why_not(id)
        controller = {"Playing the active SteelSeries GG profile": "SteelSeries GG",
                      "Controlled by Razer Synapse and Chroma Studio": "Razer Chroma"}.get(note, "")
        return {"id": id, "name": self.name(id), "reported": self.reported(id), "kind": kind, "link": link, "lit": bool(lit), "unlit": bool(kept), "controller": controller, "charge": self._charge(id) if lit or kept else "",
                "state": "" if not lit else self.state(id, dark), "dark": bool(lit) and dark, "own": own, "away": bool(lit) and not dark and not own and lit.get("state") not in ("Lit", "Connecting", "", None),  # its picture must not shine
                 "ownEffects": self.own_effects(id), "number": self._number(id), "slow": bool((lit or {}).get("steady")), "because": (lit or {}).get("because") or "it may store each color", "keeps": str((lit or {}).get("keeps", False)), "waits": waits, "moves": id in self._moving(), "power": (lit or {}).get("power", ""), "feeds": self._feeds(id), "undescribed": self._undescribed(id), **self._unplaced(id), "assumed": bool(device and device.assumed),
                "switch": self.switchable(id), "on": self._switched_on(id), "trying": self.trying(id), "setup": not lit and not self.trying(id) and bool(listed and adding.untried(listed)),
                "back": {"own": ", back to its own lighting", "start": ", soft white until the computer starts again", "kept": ", it gets back the effect it had before"}.get(self.after(id, listed), ""),
                "note": note, "fix": self._fix() if not lit and not kept and id in self._fixable() else "",
                "look": showing[0]["name"] if showing and showing[0] else "Off", "mode": showing[1] if showing else self._entry(id)["mode"], "unchosen": id in self.unchosen and not lit,
                "runs": (lit or {}).get("effect", ""),  # an effect of its own that comes near the profile, by its own clock
                "leads": f"The others follow it, {follows['seconds']:.1f} s" if follows.get("device") == id else "",
                "brightness": round(self._entry(id)["brightness"]), "main": id == self._main(),
                "effects": ", ".join(l["label"] for l in self._layers(id) if l["on"] and l["role"] != "idle")}

    def state(self, id, dark=False):
        """How a light is doing, in words. "Lit" only if it shows what the picture shows."""
        said, own = (self._lit().get(id) or {}).get("state", ""), self.own(id)
        return said if said != "Lit" else "Switched off on the Desk" if dark else f"Runs its own effect, {own['name']}" if own else said

    def waits(self, id):
        """Why a light that is well stays dark: all that it shows follows sound, and there is none. Else ""."""
        if self.off or not self.silent or self.own(id):
            return ""
        shown = [layer for layer in self._layers(id) if layer["on"] and layer["role"] == "base"]
        if not shown or any(layer["reacts"] != "sound" for layer in shown):
            return ""
        return "It follows sound, and none is heard now" if (self.frame or {}).get("hears", True) else "It follows sound, and the sound of this computer can't be read now"

    def own_effects(self, id):
        """The names of the effects of its own that the user can let a light run."""
        return [name.capitalize() for name in (self._lit().get(id) or {}).get("effects", {})] or self.lamps.effects(id)

    def own(self, id):
        """The one that it runs whatever the profile says, or None: name, speed 1 to `fastest`, 0 if it has none, brightness in
        percent, -1 if it has none, and what to know about it."""
        known = (self._lit().get(id) or {}).get("effects")
        if not known:
            own = self.lamps.own(id)
            return own and {**own, "fastest": 10, "about": "It ignores the profile until you choose “Follows the profile”. The picture here shows the profile, not this effect."}
        set_ = self.store.data.get("lights", {}).get(self._lit()[id]["by"], {})
        if set_.get("effect") not in known:
            return None
        paced, dimmed = known[set_["effect"]]
        numbers = {key: min(max(int(set_[key]), 0), most) if type(set_.get(key)) in (int, float) and set_[key] == set_[key] else usual for key, most, usual in (("speed", 4, 3), ("brightness", 100, 100))}
        return {"name": set_["effect"].capitalize(), "fastest": 5, "about": CARD_ONCE if self._lit()[id]["by"] == "bus" else ONCE,
                "speed": 1 + numbers["speed"] if paced else 0, "brightness": numbers["brightness"] if dimmed else -1}

    @property
    def entries(self):
        """What is connected, by a key of its own for each: see adding.keys()."""
        if self.keyed[0] is not self.known:
            self.keyed = self.known, adding.keys(self.known)
        return self.keyed[1]

    def key(self, id):
        """The key of the device that a light belongs to, or `id` if none is known. Of two that share a number the name decides."""
        entries, number = self.entries, adding.number_of(id)
        if id in entries:
            return id
        same = [key for key, c in entries.items() if c.id == number]
        name = (self._lit().get(id) or self._left().get(id) or {}).get("name", "")
        return same[0] if len(same) == 1 else next((key for key in same if name.endswith(entries[key].name)), id)

    def _listed(self, id):
        """What the lists of products say about a connected device."""
        return self.entries.get(self.key(id))

    def is_lit(self, key):
        return any(self.key(id) == key for id in self._lit())

    def tried(self, data=None):
        """The products that the user lets be tried although nobody has before, see devices/untried.py. Anyone may have edited the file."""
        said = (data or self.store.data).get("lights", {}).get("untried")
        on = said.get("on") if isinstance(said, dict) else None
        return on if isinstance(on, list) else []

    def _names(self, id):
        """What stands for a device in "untried" and "seen": its number, and the name behind it if it has to have one."""
        return [adding.number_of(id), *filter(None, [self.agreed.get(self.key(id))])]

    def trying(self, id):
        listed = self._listed(id)
        return adding.number_of(id) not in adding.BLOCKED and not (listed and adding.blocked(listed)) and any(name in self.tried() for name in self._names(id))

    @staticmethod
    def after(id, listed):
        """What it shows when we let go of it, a key of AFTER in adding.py."""
        return SWITCHES[id][3] if id in SWITCHES else getattr(listed, "after", "unknown")

    def switchable(self, id):
        return id in SWITCHES or self.trying(id)

    def _switched_on(self, id):
        driver, key, usual, _ = SWITCHES.get(id, ("", "", True, ""))
        if id == setup.MOUSE_ID and sys.platform == "win32":  # on already only where this computer has used it, see msi_windows.py
            usual = any(secrets.stamp(f"m99-windows-{n}.json") is not None for n in ("effect", "writes", "year"))
        return self.store.data.get("lights", {}).get(driver, {}).get(key, usual) is not False

    @Slot(str, bool)
    def switchOn(self, id, on):
        """Light a device, or leave it alone. One that is only being tried can be switched off here, and on only where it says what that means."""
        text, trying, names = f"Switch {self.name(id)} {'on' if on else 'off'}", self.trying(id), self._names(id)
        if id in SWITCHES:
            driver, key, *_ = SWITCHES[id]
            self._edit(text, lambda data: data.setdefault("lights", {}).setdefault(driver, {}).update({key: on}))
        elif trying and not on:
            def change(data):
                data["lights"]["untried"]["on"] = [one for one in self.tried(data) if one not in names]
                if isinstance(data.get("seen"), list):
                    data["seen"] = [one for one in data["seen"] if one not in names]
            self._edit(text, change)

    def _moving(self, data=None):
        """The lights that the user lets show moving pictures though nobody knows whether they store each color, see devices/wear.py."""
        said = (data or self.store.data).get("lights", {}).get("moving")
        on = said.get("on") if isinstance(said, dict) else None
        return [id for id in on if isinstance(id, str)] if isinstance(on, list) else []

    @Slot(str, bool)
    def letMove(self, id, on):
        self._edit(f"{'Moving pictures' if on else 'One still picture'} on {self.name(id)}", lambda data: data.setdefault("lights", {}).update(
            moving={"on": [*(one for one in self._moving(data) if one != id), *[id] * on]}))

    def _feeds(self, id):
        """What the user has said about what feeds a strip, as text for each answer, or {} where that is not theirs to say."""
        strip, lamp = self.serial().get(id), self.lamps.known.get(id) or {}
        said = power.checked(strip) if strip else lamp.get("supply")
        if said is None:
            return {}
        desk_ = self.store.data["desk"]
        typed = next((e.get("length") for e in desk_["arrangements"][desk_["current"]]["devices"] if e["id"] == id), None)
        length = typed or (strip.get("length") if strip else lamp["length"] if lamp["measured"] else None) or 0
        around = 2 * sum((self._behind(self.store.data, id) or {}).get("size", ()))
        lights = len(self.devices[id].leds) if id in self.devices else strip.get("count", 0) if strip else 0
        probably = power.likely(length, lights, around) if length and type(lights) is int else None
        unit = desk_["unit"]
        doubt = {"text": f"{lights} lights on {round(length / desk.UNITS[unit], 2):g} {unit} cannot be." if 1000 * lights / length > power.CROWD else "That is much less than once around its monitor.",
                 "length": f"{round(probably / desk.UNITS[unit], 1):g} {unit}", "say": f"{round(probably / desk.UNITS[unit], 1):g} {unit}"} if probably else {}
        if doubt:
            doubt["text"] += f" Is it {doubt['say']}?"
        return {**{key: f"{said[key]:g}" if key in said else "" for key in power.ASKS}, "plug": {True: "yes", False: "no"}.get(said.get("plug"), ""), "length": length, "doubt": doubt,
                "strip": bool(strip) or lamp.get("kind") == "strip", **self.follows(*((its.tells(), its.odd) if (its := self._fed_there(strip)) else (lamp.get("tells", ""), lamp.get("odd", ()))), said)}

    def _undescribed(self, id):
        """Whether its user has never said what this strip is: it was added before the app asked, see plan.py."""
        strip, lamp = self.serial().get(id), self.lamps.known.get(id) or {}
        if strip:
            return "volts" not in strip and "volts" not in power.guesses(strip)
        asks = lamp.get("asks") or ()  # nothing for a lamp
        return lamp.get("spacing") is None if "leds" in asks else "supply" in asks and "volts" not in (lamp.get("supply") or {}) and "volts" not in (lamp.get("guess") or ())

    def _unplaced(self, id):
        """"hint": what a strip from before the app asked still has to be told, and "upright": whether that is only if a side of it is upright, see desk.unsaid()."""
        entry = next((e for e in self.store.data["desk"]["arrangements"][self.store.data["desk"]["current"]]["devices"] if e["id"] == id), {})
        upright, unsaid = desk.unsaid(entry), self._undescribed(id)
        return {"upright": upright, "hint": "The light on the wall needs to know where this strip is: does it stand upright behind the desk?" if upright else
                "" if not unsaid else "Set it up, as nobody has said yet how it is built." if entry.keys() & {"screen", "place"} or desk.at_wall(entry) else
                "Set it up, as the light on the wall needs to know where this strip is."}

    @staticmethod
    def _fed_there(strip):
        """The supply of a strip on a serial port, as its driver has it."""
        if not strip or type(strip.get("count")) is not int or strip["count"] < 1:
            return None
        return power.Supply({**power.checked(strip), **{key: strip[key] for key, kind in (("length", (int, float)), ("chipset", str), ("guess", list)) if isinstance(strip.get(key), kind)}}, strip["count"], power.USB)

    @staticmethod
    def follows(tells, odd, said):
        """What follows from the answers about a supply, for Feeds.qml: in words, and which of them the user should look at again, each with what one click answers."""
        return {"tells": tells, "odd": [{"key": key, "text": text, **({"button": f"Yes, {said.get('amps', 0):g} A", "put": "sure", "with": "yes", "other": "It is less"} if key == "amps" else {"button": "Leave it empty", "put": "watts", "with": ""})} for key, text in odd]}

    @staticmethod
    def fed(said, key, text):
        """The answers about what feeds a strip with this one, "" if the user does not know it. ValueError with what can be entered."""
        said, unit = {one: value for one, value in said.items() if one != key and (one != "sure" or key != "amps")}, {"volts": "v", "amps": "a", "watts": "w"}.get(key, "")
        try:
            value = said.get("amps") if key == "sure" else {"yes": True, "no": False}[text] if key == "plug" and text else float(text.strip().lower().removesuffix(unit).replace(",", ".")) if text.strip() else None
        except (KeyError, ValueError):
            value = -1  # as is what can't be
        if value is not None:
            said[key] = value
        if power.checked(said) != said:
            raise ValueError("Enter " + {"amps": "the amperes from the label of the supply, 0.1 to 100", "watts": "the watts for one metre, 0.5 to 100"}.get(key, "one of the answers"))
        return said

    @Slot(str, str, str)
    def setFeed(self, id, key, text):
        """One answer about what feeds a strip, see fed()."""
        strip, lamp = self.serial().get(id), self.lamps.known.get(id) or {}
        try:
            said = self.fed(power.checked(strip) if strip else lamp.get("supply") or {}, key, text)
            if wrong := power.clash((strip or lamp).get("chipset"), said.get("volts")):
                raise ValueError(wrong)
        except ValueError as error:
            self.say(str(error))
            return
        if strip:
            def change(data):
                entry = self.serial(data)[id]
                for one in power.ANSWERS:
                    entry.pop(one, None)
                entry.update(said)
            self._edit(f"What feeds {self.name(id)}", change)
        else:
            self.quiet()
            self.lamps.feed(id, said)

    @staticmethod
    def _behind(data, id):
        """The monitor that a strip is behind, as its place on the desk has it, or None."""
        return next((e.get("screen") for e in data["desk"]["arrangements"][data["desk"]["current"]]["devices"] if e["id"] == id), None)

    @Property("QVariantList", notify=changed)
    def apart(self):
        """The devices that do not show the chosen profile now and about which the user can do something from here. A light that is
        switched off or out of reach is no news for every page: the page Gear says so."""
        found = []
        for id, light in self._lit().items():
            showing = self._shown().get(id)
            if light["state"] not in ("Lit", "Connecting"):
                continue
            if light.get("power", "").startswith("Dimmed: tell") and self._feeds(id):  # only what the user can answer
                found.append({"id": id, "name": self.name(id), "waits": True, "asks": True, "text": light["power"]})
            elif showing and showing[1] == "own" and showing[0] and not self.off:
                found.append({"id": id, "name": self.name(id), "waits": False, "text": f"Has a profile of its own, {showing[0]['name']}"})
        return sorted(found, key=lambda one: not one["waits"])

    def _refused(self, text):
        self.say(text)
        self.lamps.ask(do="lights")  # what is shown may not have come true

    def _link(self, id):
        """How a light is connected that the system does not list as a device."""
        family = id.partition(":")[0]
        return ("Bluetooth" if family in ("banlanx", "elk", "sp6xx") else "Network" if family in ("wled", *self.lamps.families) else
                "Serial port" if family == "serial" else "Connection not known")

    def _fixable(self):
        """The devices that the present problem is about."""
        job, _, number = self._fix().partition(":")
        if job == "mouse":
            return {setup.MOUSE_ID}
        if job == "bus":
            return {key for key, one in self.entries.items() if one.port in (catalog.CARD, catalog.MEMORY) and self.trying(key)}
        if job in setup.OFFERS:  # all goes on as it is
            return set()
        if job == "keys":  # only for lights that need the program for it, as the service said
            return {key for key in self.entries if self.trying(key) and "permission" in self._told(key)}
        if number:  # it is for this one alone
            return {number, *(key for key in self.entries if adding.number_of(key) == number and self.trying(key))}
        ours = {scene.BLACKWIDOW_V4.id, scene.GOLIATHUS.id, *(id for id in SWITCHES if id != setup.MOUSE_ID and self._switched_on(id))}
        return ours | {key for key in self.entries if self.trying(key)}

    def _fix(self):
        frame = self.frame or {}
        if frame.get("folder") not in (None, str(settings.FOLDER)):
            return "takeover"
        return frame.get("fix") or ""

    def _told(self, id):
        """Why the service does not light a device, in its own words."""
        told, listed = (self.frame or {}).get("why") or {}, self._listed(id)
        if id not in told and listed:  # the service has ids of its own for two with one number, so then only what names this one
            alone = len([c for c in self.known if c.id == listed.id]) == 1
            id = next((one for one, why in told.items() if adding.number_of(one) == listed.id and (alone or listed.name in why)), id)
        why = told.get(id, "").removeprefix(f"{self._reported(id)}: ")  # its name is above it
        return self._left().get(id, {}).get("state") or why[:1].upper() + why[1:]

    def _why_not(self, id):
        if self._kept(id):
            return "The lights are released." if self.off else "This app sets no lights of it, only what it keeps itself."
        if id in self.unchosen:
            return "Its board has no serial number, so its port has to be chosen again."
        if id in UNKNOWN:
            return UNKNOWN[id]
        if not self._switched_on(id):
            if id in SWITCHES and SWITCHES[id][3] == "kept":
                return self._told(id) or "You switched it off here. It gets back the effect it had before, if the mouse could tell it."
            return "You switched it off here. It shows its own lighting." if SWITCHES[id][2] else "Off until you switch it on."
        known = self._listed(id)
        if known and id not in SWITCHES and not self.trying(id) and adding.untried(known):
            return "Its driver was never tried on a real one. You can try it."
        if danger := adding.more(known, "danger", ""):
            return f"V4 Lighting leaves it alone: {danger[0].lower()}{danger[1:]}."
        if not (known.ways if known else id in {scene.BLACKWIDOW_V4.id, scene.GOLIATHUS.id, *SWITCHES}):
            return self._told(id) or "V4 Lighting has no driver for it yet."
        if not self.frame:
            return "The lights are starting."
        if self.off:
            return "The lights are released."
        if id not in self._left() and self._fix().partition(":")[0] in ("access", "qmk-access", "mouse", "keys", "bus") and id in self._fixable():
            return "Needs your permission once."
        if self._told(id):
            return self._told(id)
        if not self.frame["ready"] and self.frame["status"].startswith("Connecting"):
            return "V4 Lighting is connecting to it."
        return "It is connected, but V4 Lighting could not light it yet. Try Search again, or unplug it and plug it in again."  # not the status: that can be about another one

    def _number(self, id):
        return list(self.devices).index(id) if id in self.devices else -1

    def _main(self):
        """The keyboard that others can mirror."""
        lit = [d for id, d in self.devices.items() if id in self._lit()]
        return next((d.id for d in lit if keycaps.ours(d)), next((d.id for d in lit if d.kind == "keyboard"), None))

    def face(self):
        """The device that a profile is shown on in small."""
        return self._main() or next(iter(self.devices), None)

    @Property("QVariantList", notify=gear)
    def devicesFound(self):
        """Everything connected: what is lit first, then what is not."""
        known, shown = self.entries, {**self._lit(), **self._left()}
        found = {key: None for key, device in known.items() if device.way != catalog.NOT_LIGHTING}
        for device in self.found:
            if sys.platform != "win32" or device.id in found or device.id in shown or device.id in scene.DEVICES:
                found[device.id] = device
        there, numbers = {self.key(id) for id in shown}, {adding.number_of(key) for key in known}
        found = {id: d for id, d in found.items() if id in shown or id not in there and (id in known or id not in numbers)}  # one card for each, whatever its light is called
        strips = [id for id in self.strips if id in self.unchosen or self._told(id)]  # that are there and stay dark
        all_ = [self._described(id, found.get(id)) for id in dict.fromkeys([*shown, *found, *strips]) if id in found or id in self.devices or id in self._left() or id in strips or self._kept(id)]
        return sorted(all_, key=lambda d: (not d["lit"], d["kind"] != "Keyboard", d["kind"] not in ("Mouse", "Mousepad"), d["number"] < 0, d["name"]))

    @Property("QVariantList", notify=gear)
    def shapes(self):
        """What DeviceView needs to draw each device, by number."""
        return [{"id": id, "name": self.name(id), "kind": d.kind, "width": d.width, "height": d.height, "first": self.first[id],
                 "count": len(d.leds), "radius": keycaps.radius(d), "area": list(self.glows[id].area), "keys": any(s.cap for s in self.spots[id])}
                for id, d in self.devices.items()]

    @Property("QVariantMap", notify=gear)
    def status(self):
        """One line about the lights, and the help the app can give itself."""
        f, job = self.frame, self._fix()
        if self.working:
            return {"text": "Waiting for your password, then setting up. This can take a minute.", "good": True, "action": "", "about": "", "brief": "", "busy": True}
        if not f:
            trouble = ""
            if (self.live.version() or 0) > ipc.VERSION:
                trouble = "V4 Lighting was updated. Close this window and open it again."
            elif self.restarts >= 2:
                why = ipc.last_error()
                trouble = "The lights don't start" + (f": {why}" if why else ". See status.log beside your presets.")
            return {"text": trouble or "Starting the lights", "good": not trouble, "action": "", "about": "", "brief": "", "busy": not trouble}
        none, silent = self.brightness == 0, [id for id, light in f["lights"].items() if light["state"] == "Lit" and self.waits(id)]
        lit, off = 0 if none else sum(light["state"] == "Lit" and id not in silent and not light.get("unlit") and id not in self._dark() for id, light in f["lights"].items()), self.off and not f.get("rule") and not f.get("by")
        text = ("The lights are off" if off else f["status"] if not f["ready"] or job and job not in setup.OFFERS
                else "The brightness is at 0 %" if none else f"{lit} device{'s' * (lit != 1)} lit" if lit else "No device is lit")
        first = text
        if f["asleep"]:
            text += ". Dark while you are away"
        if f.get("rule"):
            text += f". Showing the profile for {f['rule']}"
        elif f.get("by"):
            text += f". Showing {f['by']}, which came by itself"
        dark = [self.name(id) for id, light in f["lights"].items() if light["state"] == setup.BLUETOOTH_OFF]
        if dark and not self.off:
            text += f". {setup.BLUETOOTH_OFF}. Switch it on to light " + (", ".join(dark) if len(dark) < 4 else f"{len(dark)} devices")
        if silent:
            text += ". " + self.waits(silent[0]).replace("It follows", f"{self.name(silent[0])} follows" if len(silent) == 1 else f"{len(silent)} devices follow")
        if f.get("screen"):
            text += f". {f['screen']}"
        if job == "takeover":
            text = f"Another copy of V4 Lighting runs the lights, from {f['folder']}"
        button, about = OWN_JOBS.get(job) or (setup.about(job) if job else ("", ""))
        short = "Bluetooth is off" if dark and not self.off else "No sound" if silent else "The screen can't be read" if f.get("screen") else "No lights found yet" if text.startswith("No lights") else first if first != text and job != "takeover" else ""  # where there is no room for all
        return {"text": text, "good": bool(f["ready"] or self.off) and job not in OWN_JOBS and (self.off or not dark) and not f.get("screen"), "action": button,
                "about": about, "brief": setup.BRIEF.get(job, ""), "short": short, "says": f["status"], "offer": job in setup.OFFERS, "busy": False,  # an offer: nothing is wrong, all lights go on
                "dark": not lit or off}

    searchBusy = Property(bool, lambda self: bool(self.searching), notify=gear)
    searchText = Property(str, lambda self: self.search_text, notify=gear)
    scene_version = Property(int, lambda self: self.version, notify=gear)

    @Slot()
    def fix(self):
        """Run setup beside the window, so it keeps painting while the password dialog is open."""
        job = self._fix()
        if self.working or not job:
            return
        if job == "gg":  # the user's own click, so Windows may ask for the administrator's permission
            if not steelseries_gg.start():
                self.say("SteelSeries GG could not be started. Open it from the Start menu.")
            return
        if job == "takeover":
            ipc.send("quit", "the window was told to take over from another copy of the app")
            ipc.start_service()  # it waits for the other one to let the lights go
            return

        def work():
            try:
                worked, message = setup.run([job])
            except Exception as error:
                logging.warning("Setup: %r", error)
                worked, message = False, "Setup stopped unexpectedly. See status.log."
            self.working, self.note, self.trouble = None, message, not worked
            self.gear.emit(), self.said.emit()
        self.working = threading.Thread(target=work, daemon=True)
        self.working.start()
        self.gear.emit()

    # The profile, and what is always in reach

    def _dark(self):
        """The devices that are switched off on the Desk page."""
        desk_ = self.store.data["desk"]
        return {e["id"] for e in desk_["arrangements"][desk_["current"]]["devices"] if not e["on"]}

    @Slot(str)
    def lightOnDesk(self, id):
        """What the Desk page switched off."""
        self._edit(f"{self.name(id)} on", lambda data: [e.update(on=True) for e in data["desk"]["arrangements"][data["desk"]["current"]]["devices"] if e["id"] == id])

    @Property(str, notify=changed)
    def instead(self):
        """Which profile shows now in place of the chosen one, and why, or ""."""
        frame = self.frame or {}
        if frame.get("by"):
            return f"{frame['by']} shows now, as it came by itself. {self.current} is chosen"
        return f"The profile for {frame['rule']} shows now. {self.current} is chosen" if frame.get("rule") else ""

    @Slot(str, str)
    def setProfileOf(self, id, name):
        """This profile for one device, whatever the others show."""
        self.give_profile([id], name)

    def give_profile(self, ids, name):
        """The devices get a copy, so that what is changed there changes nothing elsewhere, or the profile itself if it is such a copy and no other device has it."""
        kinds = {self._described(id)["kind"].lower() for id in ids}

        def change(data):
            before = [data["devices"].get(id, looks.SHOWN)["look"] for id in ids]
            elsewhere = {entry["look"].casefold() for id, entry in data["devices"].items() if id not in ids}  # also one that waits there until it is on its own again
            copied = looks.COPIED.search(name) and name.casefold() not in elsewhere
            own = name if copied else looks.for_devices(data, name, kinds.pop() if len(kinds) == 1 else "several")
            for id in ids:
                looks.set_device(data, id, mode="own", look=own)
            for old in before:
                looks.tidy(data, old)
        self._edit(f"{name} on {self.together(ids)}", change)

    @Slot()
    def quiet(self):
        """Another page: what was said was about the one before."""
        if self.note:
            self.say("")

    def _shown(self, on=False):
        """{device id: (look, mode, brightness)}, with the rule for the app in front and the profile that came by itself. `on`: as if the lights were on."""
        data, frame = self.store.data, self.frame or {}
        return looks.shown({**data, "showing": {**data["showing"], "off": False}} if on else data, list(self.devices), frame.get("rule", ""), self._main(), frame.get("by", ""))

    @Slot(str, result=bool)
    def plays(self, pattern):
        """Whether a light shows it now."""
        return any(layer["pattern"] == pattern and layer.get("on", True) for look, *_ in self._shown().values() if look for layer in look["layers"])

    @Slot(str, "QVariantMap")
    def wonder(self, pattern, message):
        """Ask something of a pattern of engine/made.py, see there."""
        ipc.leave("wonder", json.dumps({**message, "pattern": pattern}))

    def _look(self):
        """The look that the page now open is about."""
        shown = self._shown(on=True).get(self.device, (None,))[0] if self.device else None
        return shown or looks.find(self.store.data, self.store.data["showing"]["look"])

    @Property("QVariantList", notify=changed)
    def profiles(self):
        """`single`: it was made for one device, see looks.singles(). The list for all devices leaves it out, unless it shows."""
        single = looks.singles(self.store.data)
        return [{"name": l["name"], "category": l["category"], "favorite": l["favorite"], "colors": self._palette(l), "layers": len(l["layers"]), "single": l["name"] in single and l["name"] != self.current}
                for l in looks.in_order(self.store.data)]

    @staticmethod
    def _palette(look):
        for layer in look["layers"]:
            pattern = native.patterns().get(layer["pattern"])
            colors = layer.get("colors") or (pattern and pattern.colors)
            if colors:
                return [hexed(c) for c in colors]
        return []

    current = Property(str, lambda self: self.store.data["showing"]["look"], notify=changed)
    currentColors = Property("QVariantList", lambda self: self._palette(looks.find(self.store.data, self.current)), notify=changed)
    off = Property(bool, lambda self: self.store.data["showing"]["off"], notify=changed)
    brightness = Property(int, lambda self: round(self.store.data["app"]["brightness"]), notify=changed)
    message = Property(str, lambda self: self.note, notify=said)
    messageIsTrouble = Property(bool, lambda self: self.trouble, notify=said)
    undoText = Property(str, lambda self: self.steps[0] or "", notify=changed)
    redoText = Property(str, lambda self: self.steps[1] or "", notify=changed)

    @property
    def steps(self):
        if self.stamp != self.store.data["revision"]:
            self.stamp = self.store.data["revision"]
            try:
                self.waiting_steps = self.store.waiting()
            except TimeoutError:
                self.stamp = None
        return self.waiting_steps

    waiting_steps, trouble = (None, None), False

    def _set_own(self, id, text, change, drag=None):
        """For a light whose own effects are in "lights" of looks.json, with the names of its driver."""
        driver = self._lit()[id]["by"]
        self._edit(f"{text} of {self.name(id)}", lambda data: change(data.setdefault("lights", {}).setdefault(driver, {})), drag)

    @Slot(str, str)
    def setOwn(self, id, name):
        """Let a light run this effect of its own, or "" to follow the profile. For a light of the network undo does not know it."""
        if (self._lit().get(id) or {}).get("effects"):
            self._set_own(id, "Own effect", lambda set_: set_.update(effect=name.lower()) if name else [set_.pop(key, None) for key in ("effect", "speed", "brightness")])
            return
        now = self.lamps.own(id)
        self.lamps.play(id, {**(now or {"speed": 5, "brightness": 100}), "name": name} if name else None)

    @Slot(str, str, float, str)
    def setOwnNumber(self, id, key, value, drag):
        now = self.own(id)
        if now and key in ("speed", "brightness") and (self._lit().get(id) or {}).get("effects"):
            self._set_own(id, f"{key.capitalize()} of the own effect", lambda set_: set_.update({key: round(value) - (key == "speed")}), drag)
        elif now and key in ("speed", "brightness"):
            now = self.lamps.own(id)
            self.lamps.play(id, {**now, key: round(value)})

    def say(self, text, trouble=True):
        self.note, self.trouble = text, trouble
        self.said.emit()

    @property
    def _open_role(self):
        """The first part of the open device that shows something."""
        there = {layer["role"] for layer in self._layers(self.device)}
        return next((role for role in ("base", "type", "idle") if role in there), "base")

    def _edit(self, text, change, drag=None, chosen=False):
        """Save one step. Returns whether that worked; if not, the window says why."""
        try:
            with self.store.edit(text, drag or None, chosen) as data:
                change(data)
        except (ValueError, OSError, TimeoutError) as error:
            self.say(str(error) if not isinstance(error, OSError) or not error.strerror else f"Could not save: {error.strerror}")
            self._apply()
            return False
        if self.note:
            self.say("")
        self._apply()
        return True

    def _do(self, action, *arguments):
        try:
            result = action(*arguments)
        except (ValueError, OSError, TimeoutError) as error:
            self.say(str(error))
            result = None
        self._apply()
        return result

    def _apply(self):
        if self.device in self.devices:
            self._keep()
        self.changed.emit()
        self.gear.emit()

    @Slot()
    def undo(self):
        self.say("")
        text = self._do(self.store.undo)
        if text:  # else _do() has said why, or there was nothing
            self.say(f"Undone: {text}", trouble=False)

    def let_go(self, drag):
        """Take back what this drag has changed. It may have changed nothing, and then the last step is another one. There is nothing to redo: the user has left it."""
        done = self.store.steps.get("done")
        if done and json.loads(done[-1]).get("drag") == f"{drag} {self.store.began}":
            self.say("")
            text = self._do(self.store.withdraw)
            if text:
                self.say(f"Taken back: {text}", trouble=False)

    @Slot()
    def redo(self):
        self.say("")
        text = self._do(self.store.redo)
        if text:
            self.say(f"Done again: {text}", trouble=False)

    @Slot(str)
    def show(self, name):
        self._do(self.store.show, name)
        self.open(self.device)

    @Slot(int)
    def step(self, by):
        """The next or the previous profile, among the favorites if there are several."""
        self._do(self.store.choose, "next" if by > 0 else "previous-profile")
        self.open(self.device)

    @Slot()
    def togglePower(self):
        self._do(self.store.show, self.current) if self.off else self._do(self.store.choose, "off")

    @Slot(int, str)
    def setBrightness(self, value, drag):
        self._edit("Brightness", lambda data: data["app"].update(brightness=value), drag)

    # One device

    def _entry(self, id):
        return self.store.data["devices"].get(id, looks.SHOWN)

    @Slot(str, int, str)
    def setDeviceBrightness(self, id, value, drag):
        self._edit(f"Brightness of {self.name(id)}", lambda data: looks.set_device(data, id, brightness=value), drag)

    @Slot(str, str)
    def setMode(self, id, mode):
        """flow, mirror or own. The first time on its own, a device gets a copy of the profile it shows."""
        self.change_modes([id], mode)
        self._settle()

    def change_modes(self, ids, mode):
        self._edit(self.together(ids) + {"flow": " with the desk", "mirror": " mirroring the keyboard", "own": " on its own"}[mode], self._moded(ids, mode))

    def _moded(self, ids, mode):
        """What does that to the data."""
        shown, kinds = self._shown(), {id: self._described(id)["kind"].lower() for id in ids}

        def change(data):
            for id, kind in kinds.items():
                entry = {**looks.SHOWN, **data["devices"].get(id, {})}
                if mode == "own" and not looks.find(data, entry["look"]):
                    entry["look"] = looks.for_devices(data, (shown[id][0] or looks.find(data, data["showing"]["look"]))["name"], kind)
                looks.set_device(data, id, mode=mode, look=entry["look"])
                if mode != "own":
                    looks.tidy(data, entry["look"])
        return change

    def start_apart(self, ids):
        """The first strip goes with the desk, as every other device. Another one that would share its profile with a strip starts with a copy: two of them
        are for two places, each to be set by itself. Only what is saved counts, as the service may not have named the new one yet."""
        known, devices = self.lamps.known, self.store.data["devices"]
        strips = [*self.serial(), *(id for id, light in known.items() if light.get("kind") == "strip")]
        together = [id for id in strips if self._entry(id)["mode"] != "own"]
        ids = [id for id in ids if id not in devices and id in strips and together[0] != id]

        def change(data):
            for id in ids:
                looks.set_device(data, id, mode="own", look=looks.for_devices(data, data["showing"]["look"], "strip"))
        if ids:
            self._edit(self.together(ids) + " on its own", change)
        return ids

    def together(self, ids):
        return self.name(ids[0]) if len(ids) == 1 else f"{len(ids)} devices"

    @Slot(str)
    def open(self, id):
        """Go to the page of a device, with all of its lights selected. An empty id leaves it."""
        if id and id not in self.devices and not self._kept(id):
            return  # unplugged just now
        other, self.device, self.layer = id and self.device and id != self.device, id, None
        self.role = self._open_role
        if id in self.devices:
            self.selected, self.anchor = frozenset(range(len(self.devices[id].leds))), None
            self.opened = copy.deepcopy(self._look())
            self.paged = self.opened["name"]
        self._settle()
        if other:
            self.gear.emit()  # straight from page to page: `spotsOfPage` is another device's

    def _keep(self):
        """The page of a device stays open when another profile is chosen elsewhere, or when Undo takes its layer away."""
        look, layers = self._look(), self._layers(self.device)
        if look["name"] != self.paged:
            self.paged, self.opened = look["name"], copy.deepcopy(look)
        elif self.layer in [layer["id"] for layer in layers]:
            return
        if self.role not in [layer["role"] for layer in layers]:
            self.role = self._open_role
        self._settle()

    def _settle(self):
        """Choose the layer that the present selection is about: the top one that covers exactly it, or else all of it."""
        found = [l for l in self._layers(self.device) if l["role"] == self.role] if self.device else []
        exact = [l for l in found if set(l["covered"]) == self.selected]
        wider = [l for l in found if self.selected and self.selected <= set(l["covered"])]
        self.layer = ((exact or wider or found)[0]["id"]) if found else None
        self.changed.emit()

    def _layers(self, id):
        """The layers that reach a device, top first. The same while the lights are off."""
        all_, device = self._shown(on=True), self.devices.get(id)
        shown = all_.get(id, (None,))[0]
        if not shown or not device:
            return []
        result, names = [], self.labels(shown)
        for layer in reversed(shown["layers"]):
            covered = np.flatnonzero(self.covered(layer, device))
            if not len(covered):
                continue
            pattern = native.patterns().get(layer["pattern"])
            role = "idle" if layer.get("when") == "idle" else "type" if pattern and pattern.reacts == "keys" or layer.get("when") == "typing" else "base"
            others = [other for other, d in self.devices.items() if other != id and other in self._lit() and all_[other][0] is shown and self.covered(layer, d).any()]
            where, n = self._where(device, covered), len(others)
            if others:
                where = f"On {n + 1} devices" if len(covered) == len(device.leds) else f"{where} + {n} device{'s' * (n > 1)}"
            result.append({"id": layer["id"], "role": role, "reacts": pattern.reacts if pattern else "", "on": layer.get("on", True), "covered": [int(n) for n in covered],
                           "label": names[layer["id"]],
                           "where": where, "others": ", ".join(self.name(other) for other in others),
                           "what": f"layer/{shown['name']}/{layer['id']}"})
        return result

    def regions_lights(self):
        """Which lights lie in each region, as the service works it out: regions.lights(). self.where is where each light stands, and
        self.lifted what room.lifted() says of those that don't lie flat on the desk."""
        now = self.store.data["revision"], self.there
        if now != self.standing:
            data, devices = self.store.data, now[1]
            self.lifted = room.lifted(data, devices)
            self.where = regions.standing(desk.places(data["desk"], devices, everything=True), self.lifted)
            self.standing, self.inside = now, regions.lights(data, self.where, {device.id for device in devices if device.kind == "strip"})
        return self.inside

    def _stage(self):
        """Every device with its place, and what else the engine needs so that a small picture shows an effect as it is on the desk and in the
        room, on the mesh too if effects follow it. The same object until some of that changes."""
        now = self.store.data["revision"], self.devices
        if now != self.staged:
            data, lying = self.store.data, desk.places(self.store.data["desk"], list(self.devices.values()), everything=True)  # a strip with its length and corners
            (width, depth), lifted, put = desk.size(data["desk"]), room.lifted(data, list(self.devices.values())), regions.followed(data)
            at = {id: [tuple(map(put, points)) for points in lifted.get(id) or [points for _, points in scene.on_desk(*both)]] for id, both in lying.items()} if put else None
            fresh, self.staged = (lying, {"desk": (-width / 2, -depth / 2, width / 2, depth / 2), "room": lifted, "at": at}), now
            if fresh != self.stage:
                self.stage = fresh
        return self.stage

    def covered(self, layer, device):
        return light.covered(self.store.data, layer, device, self.regions_lights())

    def _where(self, device, lights):
        lights = set(int(n) for n in lights)
        total = len(device.leds)
        if total == 1:
            return "Its light"
        if len(lights) == total:
            return "All lights"
        names = {spot.light: spot.name for spot in self.spots[device.id]}
        chosen = {names[n] for n in lights}
        if keycaps.ours(device):
            for label, keys in SELECTIONS.values():
                if chosen == set(keys):
                    return label
        if len(lights) <= 4:
            return " ".join(sorted(chosen, key=lambda name: [n for n in lights if names[n] == name])) or "Nothing"
        return f"{len(lights)} lights"

    @Property("QVariantMap", notify=changed)
    def page(self):
        """The device whose page is open."""
        device = self.devices.get(self.device)
        found = next((d for d in self.found if d.id == self.device), None)
        if not device:
            return self._described(self.device, found) if self._kept(self.device) else {}  # "unlit": the window shows the page of what it keeps
        layers = self._layers(self.device)
        look = self._look()
        painted = self._painted(device)
        chosen = {painted.get(n) for n in self.selected}
        shown = self._shown(on=True)
        sharing = [self.name(id) for id in self.devices if id != self.device and id in self._lit() and shown[id][0] is shown[self.device][0]]
        return {**self._described(self.device, found), "sharing": sharing, "paint": hexed(chosen.pop()) if len(chosen) == 1 and None not in chosen else "",
                "painted": [hexed(color) for color in dict.fromkeys(painted.values())][:8],
                "coloredSelected": any(n in painted for n in self.selected), "lights": len(device.leds), "together": device.together, "named": keycaps.ours(device), "testable": bool(testing.places(device)),
                "roles": {role: [l for l in layers if l["role"] == role] for role in ("base", "type", "idle")}, "role": self.role,
                "selection": sorted(self.selected), "whole": len(self.selected) == len(device.leds),
                "selected": "Nothing selected" if not self.selected else self._where(device, self.selected) + " selected",
                "changed": bool(self.opened and look and look["name"] == self.opened["name"] and look != self.opened),
                "resettable": bool(look) and looks.changed(look)}

    @Property("QVariantList", notify=gear)
    def spotsOfPage(self):
        return [{"light": s.light, "name": s.name + (" key" if s.cap else ""), "x": s.x, "y": s.y, "w": s.w, "h": s.h}
                for s in self.spots.get(self.device, ())]

    @Property("QVariantList", constant=True)
    def selections(self):
        return [{"name": name, "label": label} for name, (label, _) in SELECTIONS.items()]

    @Slot(str)
    def chooseRole(self, role):
        self.role = role
        self._settle()

    @Slot(int)
    def chooseLayer(self, number):
        """Choosing a layer selects the lights it is on."""
        layer = next((l for l in self._layers(self.device) if l["id"] == number), None)
        if layer:
            self.role, self.layer, self.selected = layer["role"], number, frozenset(layer["covered"])
            self.changed.emit()

    @Slot("QVariantList", str)
    def select(self, lights, how):
        """how: only, add or toggle."""
        chosen = frozenset(int(n) for n in lights)
        self.selected = chosen if how == "only" else self.selected | chosen if how == "add" else self.selected ^ chosen
        self._settle()

    @Slot(int, bool, bool)
    def pick(self, light, ctrl, shift):
        """A click on a light, with the keys of a file list: alone only it, with Ctrl in or out, with Shift all from the
        last one clicked to it, row by row."""
        order = [s.light for s in sorted(self.spots[self.device], key=lambda s: (round(s.y / 10), s.x))]
        if shift and self.anchor in order and light in order:
            first, last = sorted((order.index(self.anchor), order.index(light)))
            span = frozenset(order[first:last + 1])
            self.selected = self.selected | span if ctrl else span
        else:
            self.selected = self.selected ^ {light} if ctrl else frozenset({light})
            self.anchor = light
        self._settle()

    def _cells(self, device, lights):
        return [(device.leds[n].row, device.leds[n].column) for n in sorted(lights)]

    def _painted(self, device):
        """{light: color} of those of the open device that have a color of their own."""
        look = self._look()
        at = {(led.row, led.column): n for n, led in enumerate(device.leds)}
        return {at[cell]: color for cell, color in looks.painted(look, device.id).items() if cell in at} if look else {}

    @Slot(str, str)
    def paint(self, color, drag):
        """Give the selected lights this color. An empty color takes their own color away again."""
        device, look = self.devices.get(self.device), self._look()
        if not device or not look or not self.selected:
            self.say("Select some lights first.")
            return
        value = int(color.lstrip("#")[-6:], 16) if color else None
        cells = self._cells(device, self.selected)

        def change(data):
            stack = looks.find(data, look["name"])
            layer = looks.paint(stack, device.id, cells, value)
            if layer:  # on top of what is always on, below what answers typing or waits for idle time
                stack["layers"].remove(layer)
                above = [i for i, other in enumerate(stack["layers"]) if self._role(other) != "base"]
                stack["layers"].insert(above[0] if above else len(stack["layers"]), layer)
        where = self._where(device, self.selected)
        if self._edit(f"{'Color' if color else 'Clear the color'} of {where}", change, drag):
            self.role = "base"
            self._settle()

    @Slot()
    def selectSame(self):
        """All lights with the same own color as the selected ones, or all without one."""
        device = self.devices.get(self.device)
        if device and self.selected:
            painted = self._painted(device)
            colors = {painted.get(n) for n in self.selected}
            self.selected = frozenset(n for n in range(len(device.leds)) if painted.get(n) in colors)
            self._settle()

    @Slot(str)
    def selectGroup(self, name):
        if name == "all":
            self.selected = frozenset(range(len(self.devices[self.device].leds)))
        else:
            self.selected = frozenset(s.light for s in self.spots[self.device] if s.name in SELECTIONS[name][1])
        self._settle()

    @Slot(int, float, float)
    def press(self, number, x, y):
        """A click on a device presses it for the lights. Nothing is typed anywhere. x and y: mm on the device."""
        device = self.devices[self.device]
        if self.press_key(device, number):
            return
        touched = replace(device, leds=(scene.Led(0, 0, ((x, y),)),))  # it lies on the desk where a light there would, on a strip around its corners
        spot = desk.places(self.store.data["desk"], [touched if d is device else d for d in self.devices.values()], everything=True).get(self.device)
        if spot:
            self.presses.send(scene.on_desk(*spot)[0][1][0], on_desk=True)

    def press_key(self, device, number):
        """Press the key with this light, if the service knows it as a key. Returns whether it does."""
        place = (device.leds[number].row, device.leds[number].column) if number >= 0 else None
        known = keycaps.ours(device) and device.id == self._main() and place in KEY_AT
        if known:
            self.presses.send(place)
        return known

    # Effects

    @Property("QVariantList", constant=True)
    def effects(self):
        """Every effect to pick. Not "follow": it needs a light to follow, which can't be picked yet. "saver" has its own page. The wonders lie together, whatever they react to."""
        place = {name: (number, i, group) for number, (group, names) in enumerate(GROUPS.items()) for i, name in enumerate(names)}
        found = [{"name": STILL, "label": "One color", "about": STILL_ABOUT, "reacts": "", "keys": False}] + [
            {"name": p.name, "label": p.label, "about": p.about, "reacts": "" if p.name in GROUPS["Wonders"] else p.reacts, "keys": "keys" in p.hears}
            for p in native.patterns().values() if p.name not in ("follow", "saver")]
        found.sort(key=lambda e: place.get(e["name"], (len(GROUPS),))[:2])  # which keeps the order of the others
        return [{**e, "what": "effect/" + e["name"], "group": place[e["name"]][2] if e["name"] in place else SHELVES.get(e["reacts"], "More")} for e in found]

    @Slot(str, result="QVariantList")
    def effectsFor(self, kind):
        """The same list for lights of a kind of APT: the groups made for them first. Any other kind gets it as it is."""
        first, last = APT.get(kind, ((), ()))
        return sorted(self.effects, key=lambda e: first.index(e["group"]) - len(first) if e["group"] in first else e["group"] in last)

    @staticmethod
    def _still(layer):
        """Whether a layer is one color that stays. The engine has no pattern for it: Together with one color is that."""
        return layer["pattern"] == "sync" and len(layer.get("colors", ())) == 1

    def labels(self, look):
        """{id: name} of the layers. Those of one name get a number, by age, so it stays when they are moved."""
        names = {l["id"]: l.get("label") or self._label(l) for l in look["layers"]}
        same = {name: sorted(id for id in names if names[id] == name) for name in names.values()}
        return {id: f"{name} {same[name].index(id) + 1}" if len(same[name]) > 1 else name for id, name in names.items()}

    def signal_label(self, name):
        """As the lists have it. A program chooses its own words, so its signal has its name behind them."""
        if name in signals.KNOWN:
            return signals.KNOWN[name][0]
        if name in self.hardware:
            return self.hardware[name][0]
        said = ((self.frame or {}).get("signals") or {}).get(name, {}).get("label", name)
        return name if said == name else f"{said} ({name})"

    def _label(self, layer):
        pattern = native.patterns().get(layer["pattern"])
        return "One color" if self._still(layer) else pattern.label if pattern else layer["pattern"].capitalize()

    def _entry_for(self, device):
        """The present selection as a layer's "lights"."""
        if len(self.selected) == len(device.leds):
            return [{"device": device.id}]
        places = [(device.leds[n].row, device.leds[n].column) for n in sorted(self.selected)]
        named = keycaps.ours(device)
        keys = [KEY_AT[p] for p in places if named and p in KEY_AT]
        cells = [list(p) for p in places if not named or p not in KEY_AT]
        return ([{"device": device.id, "keys": keys}] if keys else []) + ([{"device": device.id, "cells": cells}] if cells else [])

    @Slot(str)
    @Slot(str, bool)
    def putEffect(self, name, alone=False):
        """Give the selected lights this effect, in the part of the profile that is open: always, typing or idle. `alone`: a device that shares its profile
        goes on its own first, so that the effect is only there. Both are one step for Undo."""
        still, device = name == STILL, self.devices.get(self.device)
        name = "sync" if still else name
        pattern = native.patterns().get(name)
        if not pattern or not device or not self.selected:
            self.say("Select some lights first.")
            return
        where = self._where(device, self.selected)
        text, drag = f"{'One color' if still else pattern.label} on {where if where != 'Its light' else self.name(device.id)}", None
        if alone and self.page["sharing"]:
            role, drag = self.role, f"alone {self.count} {time.monotonic()}"
            if not self._edit(text, self._moded([device.id], "own"), drag):
                return
            self.role = role  # _keep() went to the first part of what it takes for another profile
        look = self._look()
        colored = {layer["id"] for layer in look["layers"] if "paint" in layer}
        same = [l for l in self._layers(self.device)
                if l["role"] == self.role and set(l["covered"]) == self.selected and l["id"] not in colored]
        target = next((l for l in same if l["id"] == self.layer), same[0] if same else None)
        entry, role, number = self._entry_for(device), self.role, []

        cells = self._cells(device, self.selected)

        def change(data):
            stack = looks.find(data, look["name"])
            if role == "base":
                looks.paint(stack, device.id, cells, None)  # the latest choice for a light wins over its own color
            if target:
                swapped(looks.layer(stack, target["id"]), STILL if still else name)
                number.append(target["id"])
                return
            layer = {"pattern": name, "lights": entry, **({"colors": WHITE} if still else {})}
            if role == "type":
                layer.update(when="typing", blend="add")
            elif role == "idle":
                layer.update(when="idle", after=300)
            number.append(self.put_layer(stack, layer, role))
        if self._edit(text, change, drag):
            self.layer = number[0]
            if drag:
                self.say(f"{self.name(device.id)} is on its own now, the others stay as they were. Undo puts it back with them", trouble=False)
            self.changed.emit()

    def put_layer(self, look, layer, role):
        """Base layers stay below those for typing, and both below those for idle times. Returns the new layer's id."""
        order = {"base": 0, "type": 1, "idle": 2}
        above = [i for i, l in enumerate(look["layers"]) if order[self._role(l)] > order[role]]
        return looks.add_layer(look, layer, above[0] if above else None)

    @staticmethod
    def _role(layer):
        pattern = native.patterns().get(layer["pattern"])
        return "idle" if layer.get("when") == "idle" else "type" if pattern and pattern.reacts == "keys" or layer.get("when") == "typing" else "base"

    @property
    def open_layer(self):
        """The layer whose settings are shown, or None."""
        look = self._look()
        return looks.layer(look, self.layer) if look and self.layer is not None else None

    @Property("QVariantMap", notify=changed)
    def chosen(self):
        """The layer whose settings are shown."""
        look = self._look()
        layer = looks.layer(look, self.layer) if look and self.layer is not None else None
        pattern = native.patterns().get(layer["pattern"]) if layer else None
        if not pattern:
            return {"id": -1, "label": "", "about": "", "colors": [], "parameters": [], "pattern": "", "usesColors": False, "opacity": 1., "blend": "normal", "after": 0}
        colors, still = layer.get("colors") or pattern.colors, self._still(layer)
        trouble = (self.frame or {}).get(pattern.reacts) if pattern.reacts in ("pointer", "screen") else ""
        strips = pattern.name in GROUPS["Made for strips"]
        unused = () if layer.get("heading", 0) == 3 or "heading" not in pattern.parameters else ("direction", "tilt")  # they count for "Turned"
        return {"id": layer["id"], "others": next((l["others"] for l in self._layers(self.device) if l["id"] == layer["id"]), "") if self.device else "",
                "label": self.labels(look)[layer["id"]], "about": STILL_ABOUT if still else pattern.about, "pattern": STILL if still else pattern.name, "reacts": pattern.reacts,
                "note": trouble or SEALED * (pattern.name == "sealed") or {"pointer": POINTED, "screen": SCREENED}.get(pattern.reacts) or NOTES.get(pattern.name, ""), "trouble": bool(trouble),
                "colors": [hexed(c) for c in colors], "usesColors": pattern.palette != "unused", "opacity": layer.get("opacity", 1.),
                "blend": layer.get("blend", "normal"), "after": round(layer.get("after", looks.IDLE) / 60),
                "parameters": [{"name": p.name, "label": "Speed" if self._pace(pattern, p) else p.label, "pace": self._pace(pattern, p), "unit": p.unit, "kind": p.kind, "low": p.low, "high": p.high, "usual": p.default,
                                "choices": list(p.choices), "value": float(layer.get(p.name, p.default)),
                                "color": hexed(layer.get(p.name, p.default)) if p.kind == "color" else ""} for p in sorted(pattern.parameters.values(), key=lambda p: FIRST.index(p.name) if p.name in FIRST and strips else len(FIRST)) if not still and p.name not in unused]}

    @staticmethod
    def _pace(pattern, parameter):
        """Whether these seconds are one turn of something that goes on, which people set as a speed."""
        return parameter.name == "seconds" and pattern.reacts != "keys" and pattern.name != "silence"  # there it is how long the picture of a song stays

    def _change_layer(self, text, change, drag=None):
        look, number = self._look(), self.layer
        if look and looks.layer(look, number):
            self._edit(f"{text} of {self.chosen['label']}", lambda data: change(looks.layer(looks.find(data, look["name"]), number)), drag)

    @Slot(str, float, str)
    def setParameter(self, name, value, drag):
        info = native.patterns().get(self.chosen["pattern"])
        info = info and info.parameters.get(name)
        if not info:
            return
        value = min(max(value, info.low), info.high)
        value = round(value, 3) if info.kind == "number" else int(round(value))

        def change(layer):
            layer.pop(name, None) if value == info.default else layer.update({name: value})  # missing means the default
        self._change_layer(info.label, change, drag)

    @Slot(float, str)
    def setOpacity(self, value, drag):
        self._change_layer("Strength", lambda layer: layer.update(opacity=round(min(max(value, 0), 1), 3)), drag)

    @Slot(str)
    def setBlend(self, blend):
        if blend in looks.BLENDS:
            self._change_layer("Over what is below", lambda layer: layer.update(blend=blend))

    @Slot(int)
    def setAfter(self, minutes):
        self._change_layer("Idle time", lambda layer: layer.update(after=minutes * 60))

    @Slot("QVariantList", str)
    def setColors(self, colors, drag):
        values = [int(str(c).lstrip("#")[-6:], 16) for c in colors][:native.COLORS]
        if values:
            self._change_layer("Colors", lambda layer: (layer.update(colors=values), revealed(layer)), drag)

    @Property("QVariantList", constant=True)
    def palettes(self):
        return [{"name": name, "colors": [hexed(c) for c in samples.PALETTES[name]]} for name in dict.fromkeys([*PALETTES, *samples.PALETTES])]

    @Property("QVariantMap", constant=True)
    def blends(self):
        return BLENDS

    mostColors = Property(int, lambda self: native.COLORS, constant=True)

    @Slot(int)
    def toggleLayer(self, number):
        look = self._look()
        on = looks.layer(look, number).get("on", True)
        self._edit("Hide an effect" if on else "Show an effect", lambda data: looks.layer(looks.find(data, look["name"]), number).update(on=not on))

    @Slot(int)
    def removeLayer(self, number):
        """Take an effect away from this device. A layer that also covers other devices stays there."""
        look, device = self._look(), self.devices[self.device]
        label = next((l["label"] for l in self._layers(self.device) if l["id"] == number), "")
        others = [d.id for id, d in self.devices.items() if id != device.id and self.covered(looks.layer(look, number), d).any()]

        def change(data):
            stack = looks.find(data, look["name"])
            layer = looks.layer(stack, number)
            if not others:
                stack["layers"].remove(layer)
            else:
                without(layer, device.id, others)
        if self._edit(f"Remove {label}", change):
            self._settle()

    @Slot()
    def resetLook(self):
        """The effects, custom colors and tempo of the profile as before its first change."""
        name = self._look()["name"]
        if self._edit(f"Reset {name}", lambda data: looks.reset(data, name)):
            self._settle()

    @Slot()
    def revert(self):
        """Back to how the profile was when this page was opened."""
        before = copy.deepcopy(self.opened)

        def change(data):
            look = looks.find(data, before["name"])
            kept = {key: look[key] for key in ("default",) if key in look}  # what Reset goes back to is not what this page opened with
            look.clear()
            look.update(before, **kept)
        if before and self._edit(f"{before['name']} as it was", change):
            self._settle()

    # Pictures in small

    frameNumber = Property(int, lambda self: self.count, notify=framed)
    rowCount = Property(int, lambda self: ROWS, constant=True)
    lightCount = Property(int, lambda self: self.colors.shape[1], notify=gear)

    @Slot(str, result=int)
    def hold(self, what):
        """A preview comes into view. Returns its row in the colors."""
        row, times = self.rows.get(what, (None, 0))
        if row is None:
            taken = {row for row, _ in self.rows.values()}
            row = next((n for n in range(1, ROWS) if n not in taken), 0)
            if not row:
                logging.warning("More than %d previews in view", ROWS)
                return ROWS - 1
        if not times:
            self.colors[row] = 0
            self.fresh.add(row)
        self.rows[what] = row, times + 1
        return row

    @Slot(str)
    def release(self, what):
        row, times = self.rows.get(what, (None, 0))
        if times > 1:
            self.rows[what] = row, times - 1
        elif row is not None:
            del self.rows[what]
            self.previews.pop(what, None), self.seen.pop(what, None)

    def _looked(self):
        """The device whose lights the small pictures of effects show."""
        return self.device if self.device in self.devices else self.face()

    def _preview(self, what):
        kind, _, rest = what.partition("/")
        if kind == "saver":  # its page gives the colors itself, see savers.py
            return None
        if kind == "effect":
            layers = [{"pattern": "sync", "colors": [LAMP]} if rest == STILL else {"pattern": rest, **({"spread": 1} if rest in APART else {}), **TELLING.get(rest, {})}]
            layers = [NIGHT, *layers] if rest == "being" else layers
        elif kind == "sample":
            layers = next(s["look"].get("layers") or [s["look"]] for s in samples.SAMPLES if s["name"] == rest)
        else:
            name, _, number = rest.rpartition("/") if kind == "layer" else (rest, "", "")
            look = looks.find(self.store.data, name)
            layers = [l for l in look["layers"] if kind == "look" and l.get("when") != "idle" or str(l["id"]) == number] if look else []
            if kind == "layer":  # alone, at full strength
                layers = [{**l, "blend": "normal", "opacity": 1.} for l in layers]
        source = layers, self.store.data["groups"], self.regions_lights(), self._stage(), self._looked() if kind == "effect" else None
        known = self.previews.get(what)
        if not known or known[0] != source:
            lying, stage = source[3]
            devices, places = [device for device, _ in lying.values()], {id: place for id, (_, place) in lying.items()}
            devices.sort(key=lambda d: d.id != self._main())
            if what == "effect/being":  # it is somewhere, and that is where one looks
                devices = [device for device in devices if device.id == source[4]] or devices
            try:
                known = self.previews[what] = source, Arranged(self, light.Preview(self.store.data, layers, devices, places, source[2], stage), devices)
                known[1].preview.typed_on = next((device for device in devices if device.id == source[4]), devices[0])  # an effect that starts at the pressed key shows it where one looks
            except (ValueError, native.EngineError) as error:
                logging.warning("No preview of %s: %s", what, error)
                known = self.previews[what] = source, None
        return known[1]


class Arranged:
    """A preview whose lights come in the order of the picture, while the engine wants the main device first."""
    def __init__(self, bridge, preview, devices):
        order = [bridge.first[device.id] + i for device in devices for i in range(len(device.leds))]
        self.preview, self.draw, self.order = preview, preview.draw, order
        self.kept, self.ahead, self.last, self.begun = None, 0., 0., False

    @staticmethod
    def _shows(colors, part):
        return (colors[part].max(1) >= VISIBLE).mean() >= SHARE

    def show(self, now, count, part, alone, until):
        """The picture of this moment, (count, 3), which is never dark for long: it begins at the first moment that shows something, and what was lit glows on
        while too little is. Only pictures do so, the lights themselves go dark as the effect says. `part`: the lights that are looked at. `alone`: an effect by
        itself, which may also be shown brighter than it is, while a profile is as dark as its user made it. `until`: when to stop looking ahead. The first picture
        comes at once, as others wait for theirs."""
        first = self.kept is None or len(self.kept) != count
        while True:
            frame = np.zeros((count, 3), np.float32)
            frame[self.order] = self.draw(now + self.ahead)
            if self.kept is None or len(self.kept) != count:
                self.kept = frame
            faded = self.kept * .5 ** ((now + self.ahead - self.last) / .2)
            for before in (faded, self.kept):  # with the light of before only as far as it is needed
                shown = np.where(frame.max(1, keepdims=True) >= before.max(1, keepdims=True), frame, before)
                shows = self._shows(shown, part)
                if shows:
                    break
            self.kept, self.last, gain = shown, now + self.ahead, 1.
            if alone and not shows:
                gain = 1.2 * VISIBLE / max(1e-3, float(np.quantile(shown[part].max(1), 1 - 1.4 * SHARE)))
            most = 1 + 24 * (self.ahead / AHEAD) ** 2  # the longer it looked in vain, the more it may brighten what there is
            self.begun = self.begun or shows or alone and gain <= most or self.ahead >= AHEAD
            if self.begun or first or time.perf_counter() > until:
                return np.minimum(shown * min(gain, 25.), 1) if gain > 1 and self.begun else shown
            self.ahead += STEP
