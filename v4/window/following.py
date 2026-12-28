"""What the chosen effect follows, under the name `F`: a signal of the computer or of a program, see core/signals.py. On the Studio page and on that of a device. And
on the page of the profiles when one comes by itself, see core/switching.py."""
import math
import threading

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import looks, signals, switching, timelines
from ..engine import native
from ..system import sensors
from .timing import Values

NOTHING, ALWAYS, NEVER = "Nothing", "Always", "Never"  # in the lists, which otherwise hold signals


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
        return self.bridge.open_layer

    def _names(self):
        """{label: name} of all signals there are now, and of those that the chosen effect and the profile follow."""
        layer, when = self._layer() or {}, self._when()
        mine = sorted(signals.used([{**layer, "on": True}]) | ({when["only"]["name"]} if "only" in when else set()))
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

    def _now(self, name, silent="so this effect does not show"):
        said = self.readings.get(name)
        return f"Now {said['value']:.0f} {self._range(name)[0]}".rstrip() if said else "No reading now, " + silent

    def _value(self):
        """(Values, the name of the value that follows a signal, what "follow" says of it) or None. The first: a file can have more, which stay as they are."""
        layer = self._layer()
        if not layer or "signal" in layer or not layer.get("follow") or layer["pattern"] not in native.patterns():
            return None
        name = next(iter(layer["follow"]))
        return Values(layer, layer["follow"]), name, layer["follow"][name]

    @Property("QVariantMap", notify=changed)
    def chosen(self):
        layer = self._layer() or {}
        found = {"signals": list(self._names()), "name": NOTHING, "as": "", "only": ALWAYS, "side": "", "now": "", "limitNow": "", "value": "", "values": [], "color": False}
        value = self._value()
        if signal := value[2] if value else layer.get("signal"):
            unit, low, high = self._range(signal["name"])
            found.update({"name": self.bridge.signal_label(signal["name"]), "as": "value" if value else signal["as"], "unit": unit,
                          "now": self._now(signal["name"], "so it stays as set above") if value else self._now(signal["name"]), "low": f"{signal.get('low', low):g}", "high": f"{signal.get('high', high):g}"})
        if value:
            values, name, one = value
            found.update({"value": values.label(name), "values": list(values.names), "color": timelines.is_color(name), "valueUnit": values.unit(name),
                          "from": values.text(name, one["from"]), "to": values.text(name, one["to"])})
        return {**found, **self._limit(layer.get("only"))}

    def _limit(self, only, silent="so this effect does not show"):
        if not only:
            return {}
        side = "below" if "below" in only else "above"
        return {"only": self.bridge.signal_label(only["name"]), "side": side, "limit": f"{only.get(side, 0):g}", "limitUnit": self._range(only["name"])[0], "limitNow": self._now(only["name"], silent)}

    @Slot(str)
    def follow(self, label):
        name, value = self._names().get(label), self._value()

        def change(layer):
            if value:
                self._drop(layer, value[1])
                if name:
                    layer["follow"] = {value[1]: {"name": name, "from": value[2]["from"], "to": value[2]["to"]}, **layer.get("follow", {})}
                return
            before = layer.pop("signal", {})
            if name:
                layer["signal"] = {"name": name, "as": before.get("as", "bar")}
        self.bridge._change_layer("Signal", change)

    @Slot(str)
    def setAs(self, way):
        value, layer = self._value(), self._layer() or {}
        signal = value[2] if value else layer.get("signal")
        if not signal or way not in (*signals.WAYS, "value"):
            return
        signal = {key: signal[key] for key in ("name", "low", "high") if key in signal}

        def change(layer):
            if way == "value":
                if not value:
                    del layer["signal"]
                    layer["follow"] = {"opacity": {**signal, "from": 0, "to": 1}, **layer.get("follow", {})}
                return
            if value:
                self._drop(layer, value[1])
            layer["signal"] = {**signal, "as": way}
        self.bridge._change_layer("Signal", change)

    @staticmethod
    def _drop(layer, name):
        del layer["follow"][name]
        if not layer["follow"]:
            del layer["follow"]

    @Slot(str)
    def setValue(self, label):
        """Which value of the effect follows the signal: from the lowest to the highest that it can be, a color from the one it has to red."""
        value = self._value()
        name = value and value[0].names.get(label)
        if not name or name == value[1]:
            return
        info = value[0].pattern.parameters.get(name)
        ends = (value[0].now(name), 0xFF0000) if timelines.is_color(name) else (0, 1) if name == "opacity" or not info else (info.low, info.high)

        def change(layer):
            self._drop(layer, value[1])
            layer["follow"] = {name: {**value[2], "from": ends[0], "to": ends[1]}, **{key: one for key, one in layer.get("follow", {}).items() if key != name}}
        self.bridge._change_layer("Value that follows", change)

    @Slot(str, str, str)
    def setReach(self, key, text, drag):
        """key: "from", what the value is at the low end of the signal, or "to", at the high one."""
        value = self._value()
        if value and key in ("from", "to"):
            typed = value[0].typed(value[1], text)
            if typed is None:
                self.bridge.say("Type a number.")
            else:
                self.bridge._change_layer(value[0].label(value[1]), lambda layer: layer["follow"][value[1]].update({key: typed}), drag)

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
        value, follows = self._number(text), self._value()
        find = (lambda layer: layer["follow"][follows[1]]) if follows else (lambda layer: layer.get("signal"))
        if value is None or key not in ("low", "high") or not find(self._layer() or {}):
            return
        usual = dict(zip(("low", "high"), self._range(find(self._layer())["name"])[1:]))[key]

        def change(layer):
            find(layer).pop(key, None) if value == usual else find(layer).update({key: value})  # missing means what the signal says
        self.bridge._change_layer("Range", change)

    @Slot(str)
    def onlyWhile(self, label):
        name = self._names().get(label)

        def change(layer):
            layer.pop("only", None)
            if name:
                layer["only"] = self._begin(name)
        self.bridge._change_layer("Condition", change)

    def _begin(self, name):
        _, low, high = self._range(name)
        return {"name": name, "above": round((low + high) / 2, 3)}

    @Slot(str, str)
    def setLimit(self, side, text):
        value = self._number(text)
        if value is None or side not in ("above", "below"):
            return

        self.bridge._change_layer("Condition", lambda layer: layer.update(only={**{key: one for key, one in layer["only"].items() if key not in ("above", "below")}, side: value}))

    # The profile

    def _when(self):
        return (looks.find(self.bridge.store.data, self.bridge.current) or {}).get("when", {})

    def _come(self, text, change):
        """`change` gets "when" of the profile, which goes away with the last that is in it."""
        name = self.bridge.current

        def edit(data):
            look = looks.find(data, name)
            when = dict(look.pop("when", {}))
            change(when)
            if when.keys() & {"only", "keys"}:
                look["when"] = when
        self.bridge._edit(f"{text} of {name}", edit)

    @Property("QVariantMap", notify=changed)
    def itself(self):
        """When the profile that is chosen now comes by itself."""
        when = self._when()
        return {"signals": list(self._names()), "only": NEVER, "side": "", "limitNow": "", "keys": "+".join(when.get("keys", [])), "hold": when.get("hold") is True,
                "deaf": (self.bridge.frame or {}).get("deaf") or "", **self._limit(when.get("only"), "so it does not come")}

    @Slot(str)
    def comeWhile(self, label):
        name = self._names().get(label)
        self._come("Condition", lambda when: when.update(only=self._begin(name)) if name else when.pop("only", None))

    @Slot(str, str)
    def setComeLimit(self, side, text):
        value = self._number(text)
        if value is not None and side in ("above", "below") and "only" in self._when():
            self._come("Condition", lambda when: when.update(only={"name": when["only"]["name"], side: value}))

    @Slot(str)
    def setKeys(self, text):
        """"Ctrl+Alt+P", or nothing for none."""
        try:
            keys = switching.keys(text)
        except ValueError as error:
            self.bridge.say(str(error))
            return
        other = next((look["name"] for look in self.bridge.store.data["looks"] if keys and look["name"] != self.bridge.current and set(look.get("when", {}).get("keys", [])) == set(keys)), None)
        if other:
            self.bridge.say(f"These keys bring {other} already.")
        else:
            self._come("Keys", lambda when: when.update(keys=keys) if keys else [when.pop(key, None) for key in ("keys", "hold")])

    @Slot(bool)
    def setHold(self, on):
        if "keys" in self._when():
            self._come("Keys", lambda when: when.update(hold=on))
