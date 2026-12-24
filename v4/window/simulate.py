"""What "Simulate" shows on the Desk and the Room page, under the name `L`: the net with the light that its nodes have now.

The colors come from the engine, of the same state and moment as those of the devices: frame["mesh"] of the live frame, asked for with
ipc.Live("mesh") as long as it is looked at. None is worked out here, and what doesn't fit the nodes of this window is not shown.
"""
import time
from base64 import b64decode

import numpy as np
from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import ipc, regions, room
from . import keycaps

ASK = .5                # seconds. The service stops 3 s after the last time
FAINT = .4              # how clearly devices are drawn at first, or a mousepad would hide all nodes below it
NAMED = 12              # lights of a device at one node. More are told as a number
WIDE = 1024             # nodes in a row of the picture for the room, which can have more than a picture can be wide


class Simulation(QObject):
    changed, lit = Signal(), Signal()

    def __init__(self, bridge, on_desk, in_room):
        super().__init__(bridge)
        self.bridge, self.nets, self.live = bridge, {"desk": on_desk, "room": in_room}, ipc.Live("mesh")
        self.wanted, self.shown_on, self.asked = False, "", 0.
        self.raw, self.reason, self.count = b"", "", 0
        self.under, self.lights = -1, (None, {})
        self.picture = None
        bridge.ticked.connect(self._tick)
        for net in self.nets.values():  # the keys may have gone on to another node
            net.changed.connect(self._moved)

    net = property(lambda self: self.nets.get(self.shown_on))

    @Slot()
    def toggle(self):
        self.wanted, self.asked = not self.wanted, 0.
        was, now = (1., FAINT) if self.wanted else (FAINT, 1.)
        if self.nets["desk"].strength == was:
            self.nets["desk"].setStrength(now)
        self._tick()
        self.changed.emit()

    def _look_at(self, place):
        """desk or room while that page is in view, else nothing."""
        if place != self.shown_on:
            self.shown_on, self.under, self.asked = place, -1, 0.
            self._tick()
            self.changed.emit()

    on = Property(bool, lambda self: self.wanted, notify=changed)
    place = Property(str, lambda self: self.shown_on, _look_at, notify=changed)
    shown = Property(bool, lambda self: bool(self.raw), notify=changed)
    number = Property(int, lambda self: self.count, notify=lit)
    colors = Property(QObject, lambda self: self._picture(), constant=True)
    why = Property(str, lambda self: self.reason, notify=changed)

    def _picture(self):
        if not self.picture:
            from .space import Picture  # only the Room page asks for it, and there is none without Qt Quick 3D
            self.picture = Picture(self)
        return self.picture

    def _tick(self):
        raw = why = None
        if self.wanted and self.net:
            now = time.monotonic()
            if now - self.asked >= ASK:
                self.asked = now
                self.live.publish({"on": self.shown_on, "stamp": now})
            raw, why = self._told((self.bridge.frame or {}).get("mesh"))
        raw, why = raw or b"", why or ""
        if raw != self.raw:
            fresh, self.raw = bool(raw) != bool(self.raw), raw
            if raw:
                self._draw()
            if fresh:
                self.nets["room"].simulated(bool(raw) and self.shown_on == "room")
                self.changed.emit()
            self.lit.emit()
        if why != self.reason:
            self.reason = why
            self.changed.emit()

    def _told(self, told):
        """The colors, three bytes for each node of this window, and otherwise why there are none."""
        net = self.net
        finest = net.mesh["finest"] and net.mesh["finestText"]
        many = f"Too many nodes to show their light. {finest} is the finest that can be shown." if finest else "There are too many nodes to show their light. A wider spacing helps."
        apart, count = net.mesh["apart"], len(net.nodes)
        if self.bridge.off:
            return None, "The lights are off, and so are the nodes."
        if self.shown_on == "room" and not room.now(self.bridge.store.data):
            return None, "This is only an example of a room. Set its size or move something in it, then its nodes show their light."
        if not count:
            return None, many
        if not told:
            return None, "" if self.raw else "Waiting for the light of the nodes."
        if told.get("on") != self.shown_on:
            return None, ""
        if not told.get("colors"):
            return None, {"many": many,
                          "own": "Every device shows something of its own, so the profile lights no node."}.get(told.get("why"), "The nodes have no light now.")
        raw = b64decode(told["colors"])
        return (raw, "") if told.get("count") == count and abs(told.get("apart", 0) - apart) < .01 and len(raw) == 3 * count else (None, "")

    def _draw(self):
        colors = np.frombuffer(self.raw, np.uint8).reshape(-1, 3)
        self.count += 1
        if self.shown_on == "desk":
            across, taken = len(self.net.mesh["xs"]), np.zeros_like(colors)
            taken[self.net.mesh["lit"]] = 255
            self.bridge.pictures.images["net"] = keycaps.image(np.concatenate([colors, taken]).reshape(-1, across, 3))
        else:
            rows = np.zeros((-(-len(colors) // WIDE) * WIDE, 3), "f4")
            rows[:len(colors)] = (colors / 255) ** 2.2
            self._picture().show(rows.reshape(-1, WIDE, 3))

    # One node: the one under the pointer, or else where the arrow keys are

    @Slot(float, float, float)
    def over(self, x, y, reach):
        """The pointer is here: on the desk mm and how many of them still count, in the room pixels from the middle of the picture."""
        node = self.net.near(x, y, reach) if self.wanted and self.net else -1
        if node != self.under:
            self.under = node
            self._moved()

    def _moved(self):
        if self.wanted:
            self.changed.emit(), self.lit.emit()

    def _there(self):
        """{node: {device id: [numbers of its lights]}}, each at the node nearest to it, as in regions.mesh()."""
        net, bridge = self.net, self.bridge
        bridge.regions_lights()
        if self.lights[0] != (self.shown_on, bridge.standing):
            axes = [np.array(net.mesh[key]) for key in ("xs", "ys", "zs") if key in net.mesh]
            found = {}
            for id, leds in bridge.where.items():
                for number, (_, _, points) in enumerate(leds):
                    for point in points:
                        if self.shown_on == "room":
                            point = regions.in_room(net.data, point)
                        elif not regions.LEVEL[0] <= point[2] <= regions.LEVEL[1]:
                            continue
                        node = 0
                        for axis, at in reversed([*zip(axes, point)]):
                            node = node * len(axis) + int(abs(axis - at).argmin())
                        lights = found.setdefault(node, {}).setdefault(id, [])
                        if number not in lights:
                            lights.append(number)
            self.lights = (self.shown_on, bridge.standing), found
        return self.lights[1]

    def _which(self, device, lights):
        """All of them by name as long as they can be read at a glance."""
        names = {spot.light: spot.name for spot in self.bridge.spots[device.id]}
        return ", ".join(str(names[n]) for n in sorted(lights)) if 1 < len(lights) <= NAMED else self.bridge._where(device, lights)

    @Property("QVariantMap", notify=changed)
    def node(self):
        net = self.net
        at = self.under if self.under >= 0 else net.node if net and net.mode == "mesh" else -1
        if not self.wanted or not net or not 0 <= at < len(net.nodes):
            return {"at": -1}
        *place, _ = net.nodes[at]
        there = [f"{self.bridge.name(id)}: {self._which(self.bridge.devices[id], numbers)}" for id, numbers in self._there().get(at, {}).items() if id in self.bridge.devices]
        text = f"Node {', '.join(net._text(v) for v in place[:3 if self.shown_on == 'room' else 2])} {net.table.unit}"
        return {"at": at, "x": place[0], "y": place[1], "z": place[2], "text": text, "lights": "; ".join(there) or "No light here"}

    @Property(str, notify=lit)
    def light(self):
        """The color of that node now."""
        at = self.node["at"]
        return "#" + self.raw[3 * at:3 * at + 3].hex() if self.raw and at >= 0 else ""
