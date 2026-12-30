"""What the Studio shows and can do, under the name `S`: the effects of the profile that shows now, from top to bottom, and which
devices each one is on. The settings of the chosen one are those of the bridge, as on the page of a device."""
from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import looks
from ..engine import native
from .bridge import APART, STILL, WHITE, swapped, without

WHEN = {"base": {}, "type": {"when": "typing"}, "idle": {"when": "idle", "after": 300}}


def fresh(effect):
    """(layer, role, name) for an effect that is new in a profile."""
    pattern = native.patterns()["sync" if effect == STILL else effect]
    role = "type" if pattern.reacts == "keys" else "base"
    layer = {"pattern": pattern.name, **WHEN[role], **({"colors": WHITE} if effect == STILL else {}), **({"blend": "add"} if role == "type" else {}), **({"spread": 1} if effect in APART else {})}
    return layer, role, "One color" if effect == STILL else pattern.label


class Studio(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge = bridge
        bridge.changed.connect(self.changed)

    data = property(lambda self: self.bridge.store.data)
    look = property(lambda self: looks.find(self.data, self.bridge.current))

    resettable = Property(bool, lambda self: bool(self.look) and looks.changed(self.look), notify=changed)

    def _covers(self, layer, device):
        """all, some or none of the lights of a device."""
        on = self.bridge.covered(layer, device)
        return "all" if on.all() else "some" if on.any() else "none"

    @Property("QVariantList", notify=changed)
    def layers(self):
        """The top one first."""
        look, found = self.look, []
        labels, shown = self.bridge.labels(look) if look else {}, self.bridge._shown(on=True)
        for layer in reversed(look["layers"]) if look else ():
            role = self.bridge._role(layer)
            on = [{"id": id, "name": self.bridge.name(id), "covers": self._covers(layer, device), "own": shown.get(id, (None, ""))[1] == "own"} for id, device in self.bridge.devices.items()]
            using = [d for d in on if shown.get(d["id"], (None,))[0] is look]  # the others show another profile, so it does not reach them
            names = [d["name"] for d in using if d["covers"] != "none"]
            where = "On all devices" if len(names) == len(on) else f"On all {len(names)} that use this profile" if len(names) == len(using) > 1 else "On nothing here" if not names else names[0] if len(names) == 1 else f"On {len(names)} devices"
            parts = layer.get("lights")
            region = parts[0].get("region") if parts and all(part == parts[0] and part.keys() == {"region"} for part in parts) else None
            found.append({"id": layer["id"], "label": labels[layer["id"]], "on": layer.get("on", True), "role": role, "devices": on,
                          "where": f"In {region}" if region else where, "timed": "timeline" in layer,
                          "follows": " and ".join(dict.fromkeys(self.bridge.signal_label(one["name"]) for one in ([layer["signal"]] if "signal" in layer else []) + list(layer.get("follow", {}).values()))), "limited": region in self.data["regions"],
                          "scope": "Everywhere" if parts is None else where if not region else region if region in self.data["regions"] else f"{region} (deleted)",
                          "what": f"layer/{look['name']}/{layer['id']}",
                          "number": next((i for i, d in enumerate(on) if d["covers"] != "none" and (i == self.number or on[self.number]["covers"] == "none")), 0)})
        return found

    @Property(int, notify=changed)
    def number(self):
        """In D.shapes, the device that shows an effect in small."""
        return next((i for i, id in enumerate(self.bridge.devices) if id == self.bridge.face()), 0)

    def _edit(self, text, change):
        """`change` gets the layers, from bottom to top, of the profile that shows, and the profile."""
        name = self.bridge.current
        return self.bridge._edit(text, lambda data: change(looks.find(data, name)["layers"], looks.find(data, name)))

    def _name(self, number):
        return next((l["label"] for l in self.layers if l["id"] == number), "")

    @Slot()
    def keep(self):
        """One layer is always chosen, if there is any. When the page opens, after an Undo or with another profile it is the top one."""
        look = self.look
        if look and look["layers"] and not looks.layer(look, self.bridge.layer):
            self.choose(-1)

    @Slot(int)
    def choose(self, number):
        known = [l["id"] for l in reversed(self.look["layers"])]
        self.bridge.layer = number if number in known else known[0] if known else None
        self.bridge.changed.emit()

    @Slot(str)
    def add(self, effect):
        """A new layer on all devices. It goes on top, but below what shows only while typing or idle."""
        (layer, role, label), made = fresh(effect), []
        if self._edit(f"Add {label}", lambda _, look: made.append(self.bridge.put_layer(look, layer, role))):
            self.choose(made[0])

    @Slot(str)
    def become(self, effect):
        """The chosen layer gets another effect and keeps its place and its devices."""
        number = self.bridge.layer
        if not looks.layer(self.look, number):  # nothing to change, so the click adds one
            return self.add(effect)
        self._edit(f"Another effect for {self._name(number)}", lambda _, look: swapped(looks.layer(look, number), effect))

    @Slot(int, int)
    def move(self, number, to):
        """To this place from the top."""
        def change(layers, look):
            layer = looks.layer(look, number)
            layers.remove(layer)
            layers.insert(max(0, len(layers) - to), layer)
        self._edit(f"Move {self._name(number)}", change)

    @Slot(int)
    def copy(self, number):
        made = []

        def change(layers, look):
            layer = looks.layer(look, number)
            made.append(looks.add_layer(look, layer, layers.index(layer) + 1))
        if self._edit(f"Copy {self._name(number)}", change):
            self.choose(made[0])

    @Slot(int)
    def remove(self, number):
        if self._edit(f"Remove {self._name(number)}", lambda layers, look: layers.remove(looks.layer(look, number))):
            self.choose(self.bridge.layer)

    @Slot(int, str, bool)
    def cover(self, number, device, on):
        """Put a layer on a device, all of its lights, or take it away from there."""
        others = [id for id, d in self.bridge.devices.items() if id != device and self._covers(looks.layer(self.look, number), d) != "none"]
        alone = {id for id, d in self.bridge.devices.items() if self._covers(looks.layer(self.look, number), d) == "all"} | {device} == set(self.bridge.devices)

        def change(_, look):
            layer = looks.layer(look, number)
            if on and alone:
                layer.pop("lights", None)  # everywhere, also on what will be connected one day
                return
            without(layer, device, others)
            if on:
                layer["lights"].append({"device": device})
        self._edit(f"{self._name(number)} {'on' if on else 'away from'} {self.bridge.name(device)}", change)

    @Slot(int, str)
    def limit(self, number, region):
        """Show a layer only in this region, or everywhere again with ""."""
        def change(_, look):
            layer = looks.layer(look, number)
            layer.pop("lights", None)
            if region:
                layer["lights"] = [{"region": region}]
        self._edit(f"{self._name(number)} {'in ' + region if region else 'everywhere'}", change)

    @Slot(int, str)
    def setWhen(self, number, role):
        def change(_, look):
            layer = looks.layer(look, number)
            for key in ("when", "after"):
                layer.pop(key, None)
            layer.update(WHEN[role])
        self._edit(f"When {self._name(number)} shows", change)
