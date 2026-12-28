"""What the chosen effect follows, under the name `F`: a signal of the computer or of a program, see core/signals.py. On the Studio page and on that of a device."""
import math
import threading

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import looks, signals
from ..system import sensors

NOTHING, ALWAYS = "Nothing", "Always"  # in the lists, which otherwise hold signals


class Following(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.offered, self.seen = bridge, (), None  # offered: the names of what this computer can say
        bridge.changed.connect(self.changed)
        bridge.ticked.connect(self._look)

        def ask():
            self.offered = tuple(sensors.offered())
        threading.Thread(target=ask, daemon=True).start()

    readings = property(lambda self: (self.bridge.frame or {}).get("signals") or {})

    def _look(self):
        now = self.offered, self.readings
        if now != self.seen:
            self.seen = now
            self.changed.emit()

    def _layer(self):
        look = self.bridge._look()
        return looks.layer(look, self.bridge.layer) if look and self.bridge.layer is not None else None

    def _names(self):
        """{label: name} of all signals there are now, and of those that the chosen effect follows."""
        layer = self._layer() or {}
        mine = [layer[key]["name"] for key in ("signal", "only") if key in layer]
        games = signals.GAMES if self.bridge.store.data["app"].get("games") is True else ()  # also before a game runs, to set an effect up
        programs = sorted(name for name in self.readings if not signals.computer(name) and name not in signals.GAMES)
        return {self.bridge.signal_label(name): name for name in dict.fromkeys([*self.offered, *games, *programs, *self.bridge.hardware, *mine])}

    def _range(self, name):
        """(unit, low, high) as the signal itself has it."""
        if name in signals.KNOWN:
            return signals.KNOWN[name][1:]
        if name in self.bridge.hardware:
            unit = self.bridge.hardware[name][1]
            return (unit, *signals.ENDS.get(unit, (0, 100)))
        said = self.readings.get(name, {})
        return said.get("unit", ""), said.get("low", 0), said.get("high", 100)

    def _now(self, name):
        said = self.readings.get(name)
        return f"Now {said['value']:.0f} {self._range(name)[0]}".rstrip() if said else "No reading now, so this effect does not show"

    @Property("QVariantMap", notify=changed)
    def chosen(self):
        layer = self._layer() or {}
        found = {"signals": list(self._names()), "name": NOTHING, "as": "", "only": ALWAYS, "side": "", "now": "", "limitNow": ""}
        if signal := layer.get("signal"):
            unit, low, high = self._range(signal["name"])
            found.update({"name": self.bridge.signal_label(signal["name"]), "as": signal["as"], "unit": unit, "now": self._now(signal["name"]),
                          "low": f"{signal.get('low', low):g}", "high": f"{signal.get('high', high):g}"})
        if only := layer.get("only"):
            side = "below" if "below" in only else "above"
            found.update({"only": self.bridge.signal_label(only["name"]), "side": side, "limit": f"{only.get(side, 0):g}", "limitUnit": self._range(only["name"])[0], "limitNow": self._now(only["name"])})
        return found

    @Slot(str)
    def follow(self, label):
        name = self._names().get(label)

        def change(layer):
            before = layer.pop("signal", {})
            if name:
                layer["signal"] = {"name": name, "as": before.get("as", "bar")}
        self.bridge._change_layer("Signal", change)

    @Slot(str)
    def setAs(self, way):
        if way in signals.WAYS:
            self.bridge._change_layer("Signal", lambda layer: layer["signal"].update({"as": way}))

    def _number(self, text):
        """What was typed, or None after saying so."""
        try:
            value = float(text.replace(",", "."))
        except ValueError:
            value = math.nan
        if not abs(value) <= 1e12:
            self.bridge.say("Type a number.")
            return None
        return value

    @Slot(str, str)
    def setEnd(self, key, text):
        """key: "low", where a bar is empty, or "high", where it is full."""
        value, layer = self._number(text), self._layer()
        if value is None or key not in ("low", "high") or "signal" not in (layer or {}):
            return
        usual = dict(zip(("low", "high"), self._range(layer["signal"]["name"])[1:]))[key]

        def change(layer):
            layer["signal"].pop(key, None) if value == usual else layer["signal"].update({key: value})  # missing means what the signal says
        self.bridge._change_layer("Range", change)

    @Slot(str)
    def onlyWhile(self, label):
        name = self._names().get(label)

        def change(layer):
            layer.pop("only", None)
            if name:
                _, low, high = self._range(name)
                layer["only"] = {"name": name, "above": round((low + high) / 2, 3)}
        self.bridge._change_layer("Condition", change)

    @Slot(str, str)
    def setLimit(self, side, text):
        value = self._number(text)
        if value is None or side not in ("above", "below"):
            return

        def change(layer):
            for key in ("above", "below"):
                layer["only"].pop(key, None)
            layer["only"][side] = value
        self.bridge._change_layer("Condition", change)
