"""How the chosen effect changes by itself or when something happens, under the name `W`: the "timeline" of its layer, see core/timelines.py. On the Studio
page and on that of a device."""
import copy
import math

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import signals, timelines
from ..core.layout import NAMES
from ..engine import native

KINDS = {"No": None, "Over and over": {}, "Once": {"once": True}, "When a key is pressed": {"event": {"key": ""}}, "When a program says so": {"event": {"name": "event"}}}
AGAIN = {"Start over": {}, "Play one more on top": {"again": "copy"}, "Go on as it was": {"again": "ignore"}, "Switch it off": {"toggle": True}}
CURVES = {"In a straight line": "line", "Softly": "soft", "Slowly at first": "slow start", "Slowly at the end": "slow end", "At once, when it is there": "hold"}
BREATH = {"middle": 2, "frames": {"opacity": [{"at": 0, "value": 0, "curve": "soft"}, {"at": 1, "value": 1, "curve": "soft"}, {"at": 2, "value": 0}]}}
FLASH = {"middle": 1, "frames": {"opacity": [{"at": 0, "value": 1, "curve": "soft"}, {"at": 1, "value": 0}]}}


def number(text):
    """What was typed, or None."""
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


class Values:
    """What a layer has that can change: {label: name}, and each as it is written in a field."""
    def __init__(self, layer, more=()):
        self.layer, self.pattern = layer, native.patterns()[layer["pattern"]]
        self.colors = list(layer.get("colors") or self.pattern.colors)
        self.names = {"Strength": "opacity"}
        if self.pattern.palette != "unused":
            self.names.update({f"Color {i}": f"color {i}" for i in range(1, len(self.colors) + 1)})
        if not (self.pattern.name == "sync" and len(self.colors) == 1):  # one color has no pace
            self.names.update({p.label: p.name for p in self.pattern.parameters.values() if p.kind in ("number", "whole", "color")})
        self.names.update({name.capitalize(): name for name in more if name not in self.names.values()})  # only a file has those

    def label(self, name):
        return next((label for label, one in self.names.items() if one == name), "Strength")

    def now(self, name):
        """What the layer has by itself."""
        place = timelines.place(name)
        if place is not None:
            return self.colors[min(place, len(self.colors) - 1)]
        return self.layer.get(name, 1. if name == "opacity" else self.pattern.parameters[name].default if name in self.pattern.parameters else 0)

    def unit(self, name):
        info = self.pattern.parameters.get(name)
        return "%" if name == "opacity" else {"degrees": "°", "seconds": "s"}.get(info.unit, info.unit) if info else ""

    @staticmethod
    def text(name, value):
        return f"#{value:06X}" if timelines.is_color(name) else f"{round(value * (100 if name == 'opacity' else 1), 3):g}"

    def typed(self, name, text):
        """The value for this text, within what the pattern takes, or None."""
        if timelines.is_color(name):
            try:
                return int(text.lstrip("#")[-6:], 16)
            except ValueError:
                return None
        value, info = number(text), self.pattern.parameters.get(name)
        if value is None:
            return None
        if name == "opacity":
            return round(min(max(value / 100, 0), 1), 4)
        value = min(max(value, info.low), info.high) if info else value
        return round(value) if info and info.kind == "whole" else round(value, 3)


class Timing(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.name, self.at, self.of = bridge, None, 0, None  # which value is shown, which of its moments, and of which layer
        bridge.changed.connect(self.changed)

    def _layer(self):
        layer = self.bridge.open_layer
        return layer if layer and layer["pattern"] in native.patterns() else None

    def _show(self, name=None, at=0):
        self.name, self.at = name or self.name, at
        self.changed.emit()

    @staticmethod
    def _total(line):
        return sum(line.get(part, 0) for part in timelines.PARTS)

    def _open(self):
        """(layer, its timeline, Values, the name of the value that is shown) or None without a timeline."""
        layer, of = self._layer(), ((self.bridge._look() or {}).get("name"), self.bridge.layer)
        if of != self.of:
            self.name, self.at, self.of = None, 0, of
        line = layer and layer.get("timeline")
        if not line:
            return None
        frames = line.get("frames", {})
        values = Values(layer, frames)
        return layer, line, values, self.name if self.name in values.names.values() else next(iter(frames), "opacity")

    @Property("QVariantMap", notify=changed)
    def chosen(self):
        found = {"kind": "No", "kinds": list(KINDS), "values": [], "moments": [], "parts": [], "event": "", "again": "", "goes": "", "color": False}
        opened = self._open()
        if not opened:
            return found
        layer, line, values, name = opened
        event, moments, total = line.get("event"), line.get("frames", {}).get(name, []), self._total(line)
        at = min(self.at, len(moments) - 1)
        kind = "Over and over" if event is None and not line.get("once") else "Once" if event is None else "When a program says so" if "name" in event else "When a key is pressed"
        found.update({
            "kind": kind, "event": "" if event is None else "name" if "name" in event else "key", "says": (event or {}).get("name") or (event or {}).get("key") or "",
            "again": "" if event is None else next(label for label in reversed(AGAIN) if AGAIN[label].items() <= line.items()), "agains": list(AGAIN),
            "goes": (line.get("leave") if line.get("leave") in timelines.LEAVE else "finish") if "only" in layer or line.get("toggle") else "",
            "while": self.bridge.signal_label(layer["only"]["name"]) if "only" in layer else "",
            "parts": [{"part": part, "seconds": f"{line.get(part, 0):g}", "share": line.get(part, 0) / total} for part in timelines.PARTS],
            "value": values.label(name), "values": list(values.names), "changing": [values.label(one) for one in line.get("frames", {})], "color": timelines.is_color(name), "unit": values.unit(name),
            "moments": [{"at": f"{one['at']:g}", "share": min(one["at"] / total, 1), "text": values.text(name, one["value"])} for one in moments], "at": at,
            "curve": next((label for label, curve in CURVES.items() if curve == (moments[at].get("curve", "line") if moments else "line")), "In a straight line"), "curves": list(CURVES)})
        return found

    def _change(self, text, change, drag=None):
        """`change` gets the timeline."""
        self.bridge._change_layer(text, lambda layer: change(layer["timeline"]), drag)

    @Slot(str)
    def setKind(self, kind):
        def change(layer):
            if KINDS[kind] is None:
                layer.pop("timeline", None)
                return
            line = layer.setdefault("timeline", copy.deepcopy(BREATH if kind == "Over and over" else FLASH))
            for key in ("once", "event", *(("toggle", "again") if "event" not in KINDS[kind] else ())):
                line.pop(key, None)
            line.update(copy.deepcopy(KINDS[kind]))
        if kind in KINDS:
            self.bridge._change_layer("Changes by itself", change)

    @Slot(str)
    def setEvent(self, text):
        """The key, "" for any, or the name that a program sends."""
        if self.chosen["event"] == "key":
            key = next((name for name in NAMES if name.casefold() == text.strip().casefold()), "")
            if text.strip() and not key:
                self.bridge.say(f"There is no key called {text.strip()[:20]}. Its name is what is on it, such as W, F5, Space or KP1.")
                return
            self._change("Key", lambda line: line.update(event={"key": key}))
        elif signals.NAME.fullmatch(text.strip()):
            self._change("Event", lambda line: line.update(event={"name": text.strip()}))
        else:
            self.bridge.say("The name of an event has 1 to 40 of a-z, 0-9, _, - and .")

    @Slot(str)
    def setAgain(self, label):
        def change(line):
            line.pop("again", None), line.pop("toggle", None)
            line.update(AGAIN[label])
        if label in AGAIN:
            self._change("What the next one does", change)

    @Slot(str)
    def setLeave(self, how):
        if how in timelines.LEAVE:
            self._change("How it goes", lambda line: line.update(leave=how))

    @Slot(str, str)
    def setPart(self, part, text):
        seconds, opened = number(text), self._open()
        if not opened or part not in timelines.PARTS:
            return
        if seconds is None or not 0 <= seconds <= timelines.LONGEST:
            self.bridge.say(f"Type seconds, up to {timelines.LONGEST:.0f}.")
        elif not self._total({**opened[1], part: seconds}):
            self.bridge.say("One of the three parts needs a length.")
        else:
            self._change("Length", lambda line: line.update({part: round(seconds, 3)}))

    # Moments

    @Slot(str)
    def showValue(self, label):
        opened = self._open()
        if opened and label in opened[2].names:
            self._show(opened[2].names[label])

    @Slot(int)
    def showMoment(self, number):
        self._show(at=number)

    @Slot()
    def addMoment(self):
        """In the middle of the longest stretch without one, with the value that it has there anyway."""
        opened = self._open()
        if not opened:
            return
        _, line, values, name = opened
        moments = line.get("frames", {}).get(name, [])
        if len(moments) >= timelines.FRAMES:
            self.bridge.say(f"A value has at most {timelines.FRAMES} moments.")
            return
        times = [one["at"] for one in moments]
        ends = [*times, max(self._total(line), times[-1])] if times else [0, 0]
        length, begin = max((b - a, -a) for a, b in zip(ends, ends[1:]))
        last = times and -begin == times[-1]  # behind the last one it goes to the end of the timeline
        at = 0 if not times else round(self._total(line) if last and length else -begin + length / 2, 3)
        value = timelines.value(moments, at, timelines.is_color(name)) if moments else values.now(name)

        def change(line):
            found = line.setdefault("frames", {}).setdefault(name, [])
            found.append({"at": at, "value": value})
            found.sort(key=lambda one: one["at"])
        self.name, self.at = name, sum(time <= at for time in times)
        self._change("New moment", change)

    def _moment(self, text, change, drag=None):
        """`change` gets the moments of the value that is shown, and the number of the one that is."""
        opened, at = self._open(), self.chosen.get("at", -1)
        if opened and at >= 0:
            self.name, self.at = opened[3], at
            self._change(text, lambda line: change(line["frames"][opened[3]], at), drag)

    @Slot()
    def removeMoment(self):
        opened = self._open()

        def change(line):
            found = line["frames"][opened[3]]
            del found[self.chosen["at"]]
            if not found:
                del line["frames"][opened[3]]
        if opened and self.chosen["moments"]:
            self._change("Remove a moment", change)
            self._show(at=max(self.at - 1, 0))

    @Slot(str)
    def setTime(self, text):
        seconds, opened = number(text), self._open()
        if not opened or seconds is None or not 0 <= seconds <= self._total(opened[1]):
            self.bridge.say(f"Type seconds, up to the {self._total(opened[1]):g} that all three parts take." if opened else "")
            return

        def change(found, number):
            one = found.pop(number)
            one["at"] = round(seconds, 3)
            self.at = sum(other["at"] <= one["at"] for other in found)
            found.insert(self.at, one)
        self._moment("Moment", change)

    @Slot(str, str)
    def setValue(self, text, drag):
        opened = self._open()
        value = opened[2].typed(opened[3], text) if opened else None
        if value is None:
            self.bridge.say("Type a number.")
        else:
            self._moment(opened[2].label(opened[3]), lambda found, number: found[number].update(value=value), drag)

    @Slot(str)
    def setCurve(self, label):
        if label in CURVES:
            self._moment("The way to the next moment", lambda found, number: found[number].update(curve=CURVES[label]))
