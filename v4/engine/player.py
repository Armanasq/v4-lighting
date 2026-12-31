"""Plays the looks on the whole desk with the native engine.

Effects are laid out in millimetres on the desk, so what leaves the keyboard reaches the next device when it
gets there. In a room (core/room.py) that holds for the lamps on the walls too, by the straight way through the air. Each device goes one of three ways: "flow" takes part in that, "mirror" shows what the keyboard
shows at the same moment, and "own" has a look of its own.
"""
import collections
import math
from dataclasses import replace

import numpy as np

from ..core import ambient, desk, looks, regions, room, scene, signals, timelines
from ..core.color import rgb
from ..core.keys import INSIDE
from ..core.layout import NAMES, USAGES
from . import day, native
from .inputs import Keys, Sound
from .leader import Leader

RAZER_GRIDS = (8, 23), (6, 22)  # frames in which every key has the row and column of core/layout.py
CORNERS = "/corners"  # no light, see fitting()
NOTHING = {"pattern": "map", "background": 0, "play": 1}  # what a look shows while none of its timelines runs
TAKEN = 0  # the id of the layer that holds what programs color. Those of a look start at 1
PAUSE = .5  # seconds at least between two changes that signals or programs make: the engine fades each in for .4 s, and one in the middle of that starts anew
BUSY = 2.   # the same while keys are pressed: what they light would come late during such a fade
FOLLOWED = 3, 7  # H, in the middle of the keyboard: what a mirroring device shows


class Player:
    """Every light of every device has its own color. Raises EngineError if the engine can't be built."""
    def __init__(self):
        self.patterns = native.patterns()
        self.engines, self.sources, self.waiting = {}, {}, []  # engines: {"desk" or a device id: Engine}
        self.leader = None
        self.touches = collections.deque(maxlen=8)  # the latest: ((x, y, z) in mm from the middle of the desk's top, when)
        self.runs, self.happened, self.last = {}, [], math.inf  # runs: {(name of a look, id of a layer): timelines.Run}. happened: events since the last frame
        self.pressed = 0  # how many keys were pressed, as far as an effect listens to them
        self.locked = False  # whether the screen is, as the service says
        self.told = True  # whether the system says how long there was no key and no mouse
        self.hand = None  # where the last key lies, if an effect listens to the keys
        self.saver = None  # the layer of a screen saver, which all lights show instead of their looks as long as there is one, see service/saving.py
        self.session, self.chosen = day.Session(), None  # the clock of One Day, and the profile that the user had chosen when it last showed
        self.afresh = False  # another look starts without the engine's own fade, as service/change.py moves it over the desk

    def arrange(self, data, devices, leads, app="", net="", by=""):
        """Take over what to show, which devices there are, where they stand and how late each responds. `net`, "desk" or "room": frames()
        has the color at each node of that mesh too, under scene.NET, if a device shares the look of the desk and the engine has room."""
        self.data, self.places, self.lifted = data, desk.places(data["desk"], devices, everything=True), room.lifted(data, devices)
        self.ones = {device.id: scene.one(device) for device, _ in self.places.values() if device.together}
        self.lifted.update({one.id: (tuple(point for light in self.lifted[name] for point in light),) for name, one in self.ones.items() if name in self.lifted})
        leads = {**leads, **{one.id: leads[name] for name, one in self.ones.items() if name in leads}}
        where = regions.standing(self.places, self.lifted)
        self.net = self.nodes(data, net, sum(len(points) for lights in where.values() for _, _, points in lights))
        if self.net and self.net[0]:
            where[scene.NET] = [(0, i, [point]) for i, point in enumerate(self.net[2])]
        self.regions, self.pixel = regions.lights(data, where, {device.id for device in devices if device.kind == "strip"}), regions.followed(data)
        self.main = min(devices, key=lambda d: (d.kind != "keyboard", (d.rows, d.columns) not in RAZER_GRIDS))
        self.shown = looks.shown(data, list(self.places), app, self.main.id, by)
        self.off = all(look is None for look, _, _ in self.shown.values())
        choice = data["showing"]["look"]
        if any(look and any(layer["pattern"] == "day" and layer.get("on", True) for layer in look["layers"]) for look, _, _ in self.shown.values()):
            self.chosen = choice
        elif choice != self.chosen:  # an app in front or a dark hour leaves it alone. Another choice ends it
            self.session.ask({"do": "again"})
        width, depth = desk.size(data["desk"])
        area = -width / 2, -depth / 2, width / 2, depth / 2
        groups = {}
        for name, (look, mode, _) in self.shown.items():  # the main device comes first, as the engine wants it
            if look:
                source = self.main.id if mode == "mirror" else name
                groups.setdefault(source if self.shown[source][1] == "own" else "desk", []).append(name)
        before, self.looks, wanted, self.drawn_by = getattr(self, "looks", {}), {}, {}, {}
        for group, names in groups.items():
            ones = {self.ones[name].id: (self.ones[name], self.places[name][1]) for name in names if name in self.ones}
            where = [self.seen(name) for name in names] + [one for one, _ in ones.values()], \
                {**{name: self.places[name][1] for name in names}, **{name: place for name, (_, place) in ones.items()}}, area, leads, None, None, self.lifted, \
                {name: scene.on_desk(*self.places[name])[0][1] for name in names if self.covered(name)}
            if self.pixel:
                at = {}
                for device in where[0]:
                    lights = where[6].get(device.id) or [points for _, points in scene.on_desk(device, where[1][device.id])]
                    at[device.id] = [tuple(self.pixel(point) for point in points) for points in lights]
                where = *where[:7], {name: tuple(self.pixel(point) for point in points) for name, points in where[7].items()}, at
            for number, part in enumerate(fitting(where)):
                key = group + "+" * number
                if key == "desk" and self.net and self.net[0]:  # last, so all others keep their numbers
                    mesh, lifted, _ = self.net
                    part = [*part[0], mesh], {**part[1], mesh.id: scene.Place()}, *part[2:6], {**part[6], **({mesh.id: lifted} if lifted else {})}, *part[7:]
                wanted[key], self.looks[key] = part, self.shown[names[0]][0]
                self.drawn_by.update({device.id: key for device in part[0]})
        stage, self.stage = getattr(self, "stage", {}), wanted
        self.engines = {key: engine for key, engine in self.engines.items()
                        if key in wanted and not (self.afresh and before[key]["name"] != self.looks[key]["name"])}
        for key, where in wanted.items():
            if key not in self.engines:
                self.engines[key] = native.Engine(*where)
                self.engines[key].real, self.engines[key].session = True, self.session
            elif where != stage[key]:
                self.engines[key].arrange(*where)
        self.keys = {device.id: self.keys_of(device) for device in devices if device.kind == "keyboard" or device is self.main}
        self.inside = next((device.id for device in devices if device.inside and device.kind == "keyboard"), "")
        self.copies = {device.id: neighbors(device) for device in devices if device.kind == "keyboard"}
        self.drawn, self.meant = {}, {}
        self.pointed, self.watching = set(), set()  # the engines in which an effect that shows follows the mouse pointer, or the screen
        self.stands = {}  # {(monitors, which of them): where they stand}
        self.followed = signals.used([layer for look in self.looks.values() for layer in look["layers"]])
        self.plain = {key: [(1., {})] * len(look["layers"]) for key, look in self.looks.items() if not any(map(signals.follows, look["layers"]))}
        self.heard = None  # the readings for which self.level, {key: what levels() says}, was worked out
        on = [(look, layer) for look in self.looks.values() for layer in look["layers"] if layer.get("on", True) and layer["pattern"] in self.patterns]
        self.timed = {(look["name"], layer["id"]): (look, layer) for look, layer in on if "timeline" in layer}
        self.runs = {key: self.runs.get(key) or timelines.Run() for key in self.timed}
        for run in self.runs.values():
            run.bars = {}  # as something may have moved
        self.listen({kind for _, layer in on for kind in self.patterns[layer["pattern"]].hears}
                    | {"keys" for _, layer in self.timed.values() if "key" in layer["timeline"].get("event", {})})

    @staticmethod
    def nodes(data, on, used):
        """(the mesh as a device or None if there are too many nodes, where its lights are as in room.lifted() or None, [(x, y, z), ...] from the
        middle of the desk's top), or None if nobody asks. `used`: the points of all real lights, of which each may be there twice."""
        count = regions.count(data, on) if on else 0
        if not count:
            return None
        if count + 2 * used > native.POINTS:
            return None, None, range(count)  # only their number is asked for then, and there can be millions
        found = [node[:3] for node in regions.mesh(data, {}, on)[0]]
        if on == "desk":
            return scene.net([node[:2] for node in found]), None, found
        lifted = room.raised(data, found)
        return scene.net([point[:2] for point in lifted]), [(point,) for point in lifted], [point[:3] for point in lifted]

    def lasting(self, name):
        """(one color, what `meant` would hold) of a device by the user's own choice alone, for a light that every change wears
        out: of the lowest layer that is on, rather one that doesn't wait for keys, sound or a signal. Only the settings change it, not
        the app in front, a profile that comes by itself, an idle computer or turning all lights off."""
        data = {**self.data, "showing": {**self.data["showing"], "off": False}}
        look, _, level = looks.shown(data, list(self.places), "", self.main.id)[name]
        kind = self.places[name][0].kind
        layers = [(self.patterns[layer["pattern"]], layer) for layer in looks.drawable(data, look, 0., self.regions)["layers"]
                  if layer["pattern"] in self.patterns and any(
                      part.get("device", name) == name and "keys" not in part and scene.KINDS.get(part.get("group"), kind if "group" not in part else "") == kind
                      for part in layer.get("lights", [{}]))]
        reacts = lambda both: bool(both[0].reacts) or signals.follows(both[1])  # noqa: E731
        pattern, layer = min(layers, key=reacts, default=(None, None))
        if not pattern:
            return 0, None
        own = [both for both in layers if not reacts(both)]  # that move by themselves: waves from clicks change nothing here
        colors = layer.get("colors") or pattern.colors
        strong = [color for color in colors if max(rgb(color)) >= 128] or [color for color in colors if color] or [0]
        return (int.from_bytes(bytes(round(part * level) for part in rgb(strong[0])), "big"),
                self.described(pattern, layer, look["tempo"], level) if len(own) <= 1 else None)

    @staticmethod
    def described(pattern, layer, tempo, level):
        seconds = layer.get("seconds", pattern.parameters["seconds"].default) if "seconds" in pattern.parameters else 0.
        description = {"pattern": pattern.name, "colors": list(layer.get("colors") or pattern.colors),
                       "seconds": seconds / tempo, "level": level}
        if isinstance(layer.get("mouse_effect"), str):
            description["mouse_effect"] = layer["mouse_effect"]
        if isinstance(layer.get("mouse_colors"), list) and 1 <= len(layer["mouse_colors"]) <= 8 and all(
                type(color) is int and 0 <= color <= 0xFFFFFF for color in layer["mouse_colors"]):
            description["mouse_colors"] = layer["mouse_colors"]
        return description

    def seen(self, name):
        """The device as effects see it: of one light all around a mousepad, the stretch beside what lies on it. A strip
        is where its points are. Waves from keys, sound and water touch the whole light, see engine.h."""
        device, place = self.places[name]
        if not self.covered(name):
            return device
        return replace(device, leds=desk.open_side(device, place, [other for key, other in self.places.items() if key != name]))

    def covered(self, name):
        device = self.places[name][0]
        return device.kind != "strip" and len(device.leds) == 1 and device.width > desk.STRETCH and name not in self.lifted

    def listen(self, wanted):
        """Start and stop listening to keys and sound."""
        for kind, source in (("keys", Keys), ("sound", Sound)):
            if kind in wanted and kind not in self.sources:
                self.sources[kind] = source()
                if kind == "sound":  # the engine does this itself, per look
                    self.sources[kind].gain, self.sources[kind].release = 0, .01
            elif kind not in wanted and kind in self.sources:
                self.sources.pop(kind).stop.set()

    def follow(self, now, clock):
        """From now on keep to the clock of another light, {"round", "red", "green", "blue"} as Leader.set() takes them, or to none."""
        if clock:
            self.leader = self.leader or Leader()
            self.leader.set(now, **clock)
        else:
            self.leader = None

    @property
    def led(self):
        """Whether anything in the last frame kept to that clock."""
        return any(engine.led for engine in self.engines.values())

    def keys_of(self, device):
        """{key as (row, column) of the table in layout.py: where it is}. Empty if nobody knows which light is which key."""
        where = self.lifted.get(device.id) or [points for _, points in scene.on_desk(*self.places[device.id])]
        found = {(led.row, led.column): points[0][:3] for led, points in zip(device.leds, where)}
        if (device.rows, device.columns) == (1, 256):  # one column for each USB HID usage code
            return {key: found[0, usage] for usage, key in USAGES.items() if (0, usage) in found}
        return found if device.id == self.main.id or (device.rows, device.columns) in RAZER_GRIDS else {}

    def press(self, place, board=""):
        """A key went down, on the keyboard `board` as keys.boards() names it. Without one, as for a key clicked on screen, or
        if that keyboard has no lights we know, it counts for the main one."""
        self.happened.append(("key", place))
        name = self.inside if board == INSIDE else next((name for name in self.keys if board and name.startswith(board)), "")
        point = self.keys.get(name, {}).get(place) or self.keys[self.main.id].get(place)
        if point:
            self.hand = tuple(point[:2])
            self.touch(point)

    def touch(self, point):
        """The same anywhere, (x, y) or (x, y, z) in mm from the middle of the desk's top."""
        self.waiting.append(self.pixel(point) if self.pixel else point)

    def event(self, name):
        """A program says that something happened."""
        self.happened.append(("name", name))

    @property
    def locks(self):
        """Whether something that shows answers when the screen is locked."""
        return any(show.locks for engine in self.engines.values() for _, show in engine._made.values())

    def ask(self, message):
        """What the page of an effect asks for, see engine/made.py."""
        for engine in self.engines.values():
            engine.ask(message)

    @property
    def day(self):
        """{"left": seconds, "minutes", "paused"} of the day that shows, see day.py, or None."""
        return next((show.told for engine in self.engines.values() for (_, pattern), show in engine._made.values() if pattern == "day"), None)

    @property
    def looking(self):
        """Whether anything that shows needs the screen now."""
        return any(self.engines[key].looking for key in self.watching if key in self.engines)

    def shows(self, what):
        """Whether a pattern of engine/made.py that shows `wants` something or is `awake`, see there."""
        return any(engine.shows(what) for engine in self.engines.values())

    def play(self, passed, idle, readings):
        """Let the timelines go on."""
        for key, (look, layer) in self.timed.items():
            run, line, share = self.runs[key], layer["timeline"], signals.level(layer, readings)
            run.share = run.share if share is None else share
            event = line.get("event", {})
            came = sum(kind == "name" and what == event.get("name") or kind == "key" and "key" in event and (not event["key"] or what == NAMES.get(event["key"]))
                       for kind, what in self.happened)
            run.step(line, passed * look["tempo"], share is not None and not (layer.get("when") == "idle" and idle < layer.get("after", looks.IDLE)), came)

    def levels(self, look, readings):
        """[(what signals.level() says, signals.values())] of each layer, or ("timeline",) for one that played() sees to."""
        return [("timeline",) if "timeline" in layer and (look["name"], layer["id"]) in self.timed else
                (signals.level(layer, readings), signals.values(layer, readings) if "follow" in layer else {}) for layer in look["layers"]]

    def played(self, key, look, readings):
        """A look from shape() with its timelines as they are now: a layer for each play, without the oldest copies if the engine has no room for all."""
        if not any("timeline" in layer for layer in look["layers"]):
            return look
        layers, spare, group = [], looks.LAYERS - len(look["layers"]), key.rstrip("+")
        for layer in look["layers"]:
            run = self.runs.get((self.looks[key]["name"], layer["id"])) if "timeline" in layer else None
            if not run:
                layers.append(layer)
                continue
            pattern, plays = self.patterns[layer["pattern"]], run.plays[-1 - spare:]
            spare -= max(len(plays) - 1, 0)
            for number, at, _ in plays:
                found = timelines.put(layer, {**timelines.moment(layer["timeline"], at), **signals.values(layer, readings)}, pattern)
                found = signals.drawn(found, run.share, pattern.colors, lambda layer, share: run.bars.get((group, share)) or run.bars.setdefault((group, share), self.bar(group, layer, share)))
                layers.append({**found, "id": (layer["id"], number), "play": number})
        return {**look, "layers": layers or [NOTHING]}

    def bar(self, group, layer, share):
        """The "lights" of a layer that is a bar: of those it is on, in all engines that draw its look, the ones from the left up to this share of the way."""
        places = [(name, engine, cell, light) for key, engine in self.engines.items() if key.rstrip("+") == group
                  for (name, *cell), light in engine.reached(layer) if name != CORNERS and not name.endswith(scene.ONE)]  # such a strip shows the bar as soon as one of its pieces does
        ends = [point[0] for name, engine, _, light in places if name != scene.NET for point in engine.spots[light]]
        if not ends or not share:
            return []
        edge, found = min(ends) + share * (max(ends) - min(ends)), {}
        for name, engine, cell, light in places:
            across = [point[0] for point in engine.spots[light]]
            if sum(across) / len(across) <= edge + .01:  # its middle, and a hundredth of a millimetre for the sums of floats
                found.setdefault(name, []).append(cell)
        return [{"device": name, "cells": cells} for name, cells in found.items()]

    def standing(self, monitors, shows):
        """ambient.placed(), worked out once for a layout."""
        if (monitors, shows) not in self.stands:
            self.stands[monitors, shows] = ambient.placed(self.data, monitors, shows)
        return self.stands[monitors, shows]

    def frames(self, now, idle=0., readings=None, painted=None, pointer=None, screen=None):
        """{device id: its colors, row by row}. A strip that is lit as one has its pieces there, and the one color under the id of scene.one(). `idle` is the time in seconds without a key or the mouse,
        `readings` what the signals say, see core/signals.py, and `painted` {device id: {(row, column): color}} what other programs color.
        `pointer` gives where the mouse pointer is, see Engine.point(). It is called only if an effect that shows follows that. `screen` gives what the
        screens show, a system.screen.Seen or None, in the same way."""
        painted, seen = painted or {}, []
        pause = BUSY if self.touches and now - self.touches[-1][1] < 1 else PAUSE
        keys, sound = self.sources.get("keys"), self.sources.get("sound")
        while keys and keys.pressed:
            self.press(*keys.pressed.popleft())
            self.pressed += 1
        found = {name: bytes(3 * device.rows * device.columns) for name, (device, _) in self.places.items()}
        found.update({one.id: bytes(3) for one in self.ones.values()})
        if self.leader:
            self.leader.tick(now)
        readings = readings or {}
        if self.timed:
            self.play(max(now - self.last, 0.), idle, readings)
        self.happened, self.last = [], now
        if readings != self.heard:
            self.heard, self.level = readings, {key: self.plain.get(key) or self.levels(look, readings) for key, look in self.looks.items()}
        saver, held = self.saver, None
        for key, engine in self.engines.items():
            for x, y, *z in self.waiting:
                engine.touch(x, y, now, 1., *z)
            if saver:
                if self.drawn.get(key, (None,))[0] != "saver":
                    self.drawn[key] = "saver", None, now  # so that afterwards the look is worked out as if it were new
                    self.pointed.discard(key), self.watching.discard(key)
                    self.meant.update({name: {"pattern": "", "colors": [], "seconds": 0., "level": self.shown[name][2]} for name in self.stage[key][1] if name in self.places})
                held = held or {"tempo": 1., "layers": [saver]}
                found.update(engine.render(held, now))
                continue
            if sound:
                engine.bands([float(v) for v in sound.bands])
                engine.music(sound.moment())
            passed = sum(idle >= after for after in looks.wakes(self.looks[key]))
            before, _, since = self.drawn.get(key, ((None,), None, 0.))
            before = (None,) if before == "saver" else before
            said = passed, self.level[key], painted
            if before != said and (before[0] != passed or not 0 <= now - since < pause):
                look, alone = self.shape(key, idle, said[1])
                if painted:  # a look with as many layers as there can be does without its top one meanwhile
                    look["layers"] = look["layers"][:looks.LAYERS - 1] + [taken(painted)]
                self.drawn[key] = said, look, now
                for kind, some in (("pointer", self.pointed), ("screen", self.watching)):
                    follows = any(kind in self.patterns[layer["pattern"]].hears and engine.reached(layer) for layer in look["layers"] if layer["pattern"] in self.patterns)
                    (some.add if follows else some.discard)(key)
                self.meant.update({name: self.meaning(name, engine, alone) for name in self.stage[key][1] if name in self.places})
                self.meant.update({name: {**self.meant[name], "pattern": ""} for name in painted if name in self.meant})
            if key in self.pointed:
                seen = seen or [pointer() if pointer else None]  # once, for all engines and at the last moment
                engine.point(seen[0], now)
            if key in self.watching:
                engine.see(screen() if screen else None, self.standing)
            engine.hands(idle if self.told else None, now)
            look = self.drawn[key][1]
            if self.timed and key not in self.plain:
                look = self.played(key, look, readings)
            engine.locked = self.locked
            found.update(engine.render(look, now, leader=self.leader))
        self.touches.extend(((*point, 0.)[:3], now) for point in self.waiting)
        self.waiting = []
        found.pop(CORNERS, None)
        for name, sources in self.copies.items():
            found[name] = np.frombuffer(found[name], "V3")[sources].tobytes()
        row, column = FOLLOWED
        at = 3 * (row * self.main.columns + column) if row < self.main.rows and column < self.main.columns else 0
        for name, (_, mode, _) in self.shown.items():
            if mode == "mirror" and not saver:
                own, columns = found[name], self.places[name][0].columns
                frame = bytearray(found[self.main.id][at:at + 3] * (len(own) // 3))
                for row, column in painted.get(name, ()):  # what programs color shows there too
                    cell = 3 * (row * columns + column)
                    frame[cell:cell + 3] = own[cell:cell + 3]
                found[name] = bytes(frame)
                if name in self.ones and name not in painted:
                    found[self.ones[name].id] = found[name][:3]
        return found

    def shape(self, key, idle, levels):
        """What the engine gets of a look, as looks.drawable() has it, with each layer as its signal leaves it; and the same with only those that follow none."""
        look, every, alone = self.looks[key], [], []
        for layer, (level, *values) in zip(look["layers"], levels):
            timed = level == "timeline"  # played() does the rest, with every picture
            for found in looks.drawable(self.data, {**look, "layers": [layer]}, math.inf if timed else idle, self.regions)["layers"] if level is not None else ():
                if signals.follows(layer) and not timed and (pattern := self.patterns.get(layer["pattern"])):
                    found = signals.drawn(timelines.put(found, values[0], pattern), level, pattern.colors, lambda layer, share: self.bar(key.rstrip("+"), layer, share))
                elif not timed:
                    alone.append(found)
                every.append(found)
        return {"tempo": look["tempo"], "layers": every}, {"tempo": look["tempo"], "layers": alone}

    def meaning(self, name, engine, look):
        """What a device shows, for a light that has effects of its own: {"pattern", "colors", "seconds", "level"} of the layer
        that moves there by itself, without what reacts to keys or sound. Of several it is the highest one that covers the others,
        or else the lowest. "pattern" is "" if there is none."""
        _, mode, level = self.shown[name]
        layers = [layer for layer in look["layers"] if layer["pattern"] in self.patterns and not self.patterns[layer["pattern"]].reacts
                  and engine.reaches(layer, name)]
        if mode == "mirror" or not layers:
            return {"pattern": "", "colors": [], "seconds": 0., "level": level}
        layer = next((layer for layer in reversed(layers) if layer.get("blend", "normal") == "normal"), layers[0])
        return self.described(self.patterns[layer["pattern"]], layer, look["tempo"], level)

    def geometry(self):
        """{device id: {"points", "middles" and "way": as the Engine has them, "front": [speed, reach, slows] of what a press starts there, or None,
        "from": the point at which it counts if that is on another device}} for the window."""
        found = {}
        for name, (look, mode, _) in self.shown.items():
            key = self.drawn_by.get(name)
            if key not in self.engines or name not in self.engines[key].points:
                continue
            source = self.main.id if mode == "mirror" else name
            engine, its = self.engines[key], self.engines[self.drawn_by[source]]
            layer = next((layer for layer in reversed(look["layers"]) if layer.get("on", True) and layer.get("when") != "idle" and layer["pattern"] in self.patterns
                          and self.patterns[layer["pattern"]].reacts == "keys" and its.reaches(layer, source)), None)
            front = layer and native.front(layer, look["tempo"], any(other in self.lifted for other in engine.points))
            found[name] = {"points": engine.points[name], "middles": engine.middles[name], "way": engine.ways.get(name), "front": front and [front.speed, front.reach, front.slows], "from": None}
            if mode == "mirror" and name != source:
                cells = [(led.row, led.column) for led in self.main.leds]
                found[name]["from"] = its.points[source][cells.index(FOLLOWED) if FOLLOWED in cells else 0][0]
        return found

    def close(self):
        self.listen(set())


def fitting(where):
    """What Engine() takes, in as many parts as engines are needed for it. All draw one picture, each a part of it: many patterns are as large as
    what they light, so each part also has places at the corners of the whole. ponytail: the Follow pattern sees only the lights of its own part, and
    a device with more than POINTS - 4 points, which leaves no room for corners, is as large as itself."""
    devices, places, area, *_, lifted, _, at = (*where, None)[:9]
    parts, used = [[]], 0
    counts = {device.id: sum(len(led.points) for led in device.leds) + len(where[7].get(device.id, ())) for device in devices}
    for device in devices:
        if parts[-1] and (len(parts[-1]) > native.DEVICES - 3 or used + counts[device.id] > native.POINTS - 4):  # and the mesh, and these corners
            parts.append([])
            used = 0
        parts[-1].append(device)
        used += counts[device.id]
    if len(parts) == 1:
        return [where]
    lights = {d.id: [[point[-2:] for point in light] for light in (at or {}).get(d.id) or lifted.get(d.id) or [p for _, p in scene.on_desk(d, places[d.id])]] for d in devices}
    middles = [(tuple(sum(v) / len(light) for v in zip(*light)), all(area[0] <= x <= area[2] and area[1] <= y <= area[3] for x, y in light))
               for found in lights.values() for light in found]
    corners = [(edge(x for (x, _), _ in some), edge(y for (_, y), _ in some)) for some in (middles, [one for one in middles if one[1]]) if some for edge in (min, max)]
    rest = scene.Device(CORNERS, "Corners", "other", 0., 0., 1, len(corners), tuple(scene.Led(0, i, (point,)) for i, point in enumerate(corners)))
    return [([*part, rest] if sum(counts[d.id] for d in part) <= native.POINTS - 4 else part, {**places, rest.id: scene.Place()}, *where[2:])
            for part in parts]


def taken(painted):
    """The layer over all others that shows what programs color: as one of the engine, so that it can't flash faster than an effect may."""
    paint = []
    for name, cells in painted.items():
        colors = {}
        for cell, color in cells.items():
            colors.setdefault(color, []).append(cell)
        paint += [{"device": name, "cells": found, "color": color} for color, found in colors.items()]
    return {"id": TAKEN, "pattern": "map", "paint": paint, "lights": [{"device": name, "cells": list(cells)} for name, cells in painted.items()]}


def neighbors(device):
    """The cell whose color each cell shows: its own, or for one without a known light that of a neighbor, so an unknown one is not dark."""
    known, found = {led.row * device.columns + led.column for led in device.leds}, []
    for cell in range(device.rows * device.columns):
        found.append(cell if cell in known else found[cell - 1] if cell % device.columns else found[cell - device.columns] if cell else min(known))
    return np.array(found)
