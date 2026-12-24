"""What is connected but not lit: who could light it, trying a driver that nobody has tried, and how many lights hang on an output.
The page gets it under the name `A`.

Nothing is sent to a device by looking at it here. Only a switch that the user moves writes to "lights" of looks.json, and the service
does the rest:

    "lights": {"hid": {"on": ["0b05:18f3"],                    the user wants to try it
                       "seen": ["0b05:18f3"],                  the user has seen the colors. It stays on this computer
                       "outputs": {"0b05:18f3": [30, 0, 24]}}}
"""
import time

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..devices import catalog

BLOCKED = {"1038:1146"}  # nothing may be sent to it, whatever a list says
WAIT = 4  # seconds that it has to be lit before the question if the colors can be seen
WAYS = {catalog.OPENRAZER: "Another program that knows it", catalog.OPENRGB: "Another program that knows it", catalog.CHROMA: "A program of its maker",
        catalog.LAMPARRAY: "The open standard for lights. The device describes them itself"}
AFTER = {"own": "Switched off again, V4 Lighting gives it its own lighting back.", "white": "Switched off again, it shows soft white until it is unplugged.",
         "last": "Switched off again, it keeps the last color until it is unplugged."}
SIGNS = {"keyboard": "keyboard", "mouse": "mouse", "strip": "lightbulb", "mainboard": "thing-pc"}


def more(found, name, usual):
    """What newer lists say about a connected device, see catalog.Connected."""
    return getattr(found, name, usual)


def blocked(found):
    return found.id in BLOCKED or more(found, "blocked", False)


def driver(found):
    """Under which name in "lights" an untried device is switched on, or "" if there is nothing to switch."""
    return "" if blocked(found) else catalog.option(found)


class Adding(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.chosen, self.since, self.asked = bridge, "", {}, set()
        bridge.gear.connect(self.changed)
        bridge.changed.connect(self.changed)
        bridge.ticked.connect(self._tick)

    def _options(self, id):
        return self.bridge.store.data.get("lights", {}).get(self.bridge.trying(id), {})

    def _tick(self):
        """Ask only about what has been lit for a while."""
        now = time.monotonic()
        lit = {id for id, light in self.bridge._lit().items() if light["state"] == "Lit" and self.bridge.trying(id)} if not self.bridge.off else set()
        self.since = {id: self.since.get(id, now) for id in lit}
        asked = {id for id, begin in self.since.items() if now - begin >= WAIT and id not in self._options(id).get("seen", [])}
        if asked != self.asked:
            self.asked = asked
            self.changed.emit()

    @Property("QVariantList", notify=changed)
    def waiting(self):
        """What is not lit, and what the user is trying now."""
        b, result = self.bridge, {}
        for c in b.known:
            lit = b.is_lit(c.id)
            if c.way == catalog.NOT_LIGHTING or c.id in result or lit and not b.trying(c.id) and c.id != self.chosen:  # the one that is open stays
                continue
            own = driver(c)
            result[c.id] = {
                "id": c.id, "name": b.name(c.id), "sign": SIGNS.get(c.kind, "usb"),
                "about": " · ".join(filter(None, ("" if c.kind == catalog.UNKNOWN else c.kind.capitalize(), "Bluetooth" if c.port == "Bluetooth" else "USB"))),
                "line": "Lit" + ". You are trying it" * bool(b.trying(c.id)) if lit else "You are trying it" if b.trying(c.id) else "Its driver was never tried" if own
                        else "Switched off" if b.switchable(c.id) and not b._switched_on(c.id) else "Stays off" if c.ways and blocked(c) else "Not lit" if c.ways else "Can't be lit yet",
                "why": "" if lit or own and not b.trying(c.id) else b._why_not(c.id), "lit": lit, "try": bool(own), "trying": bool(b.trying(c.id)), "switch": b.switchable(c.id), "on": b._switched_on(c.id),
                "tried": catalog.tried(c), "told": more(c, "about", ""), "fix": b._fix() if not lit and (b.trying(c.id) or b.switchable(c.id) and b._switched_on(c.id)) and c.id in b._fixable() else "",
                "after": AFTER.get(more(c, "after", "unknown"), ""), "ask": c.id in self.asked,
                "ways": [{"name": "V4 Lighting" if way == catalog.OWN_DRIVER else way, "used": lit and way == catalog.OWN_DRIVER, "new": way == catalog.OWN_DRIVER and not catalog.tried(c),
                          "line": WAYS.get(way) or ("Its own driver" + ("" if catalog.tried(c) else ". Nobody has tried it on a real one yet"))} for way in c.ways],
                "outputs": self._outputs(c), "most": (more(c, "outputs", None) or (0, 0))[1] if own else 0}
        return list(result.values())

    def _outputs(self, found):
        count = (more(found, "outputs", None) or (0, 0))[0] if driver(found) else 0
        said = self.bridge.store.data.get("lights", {}).get(driver(found), {}).get("outputs", {}).get(found.id, [])
        return [*(said if isinstance(said, list) else []), *[0] * count][:count]

    @Property(str, notify=changed)
    def at(self):
        """The one that is open, or the first."""
        ids = [one["id"] for one in self.waiting]
        return self.chosen if self.chosen in ids or not ids else ids[0]

    @Slot(str)
    def open(self, id):
        self.chosen = id
        self.changed.emit()

    @Slot(str, bool)
    def attempt(self, id, on):
        """Try the driver of a device that nobody has tried, or stop that."""
        found = next((c for c in self.bridge.known if c.id == id), None)
        name = found and driver(found)
        if not on:
            self.bridge.switchOn(id, False)
        elif name and not self.bridge.trying(id):
            def change(data):
                options = data.setdefault("lights", {}).setdefault(name, {})
                options["on"] = [*options.get("on", []), id]
            self.bridge._edit(f"Try {self.bridge.name(id)}", change)

    @Slot(str, bool)
    def answer(self, id, yes):
        """Whether the user sees the colors."""
        name = self.bridge.trying(id)
        if not yes:
            self.bridge.switchOn(id, False)
            self.bridge.say("Switched off again. Nothing more is sent to it.", False)
        elif name:
            def change(data):
                options = data["lights"][name]
                options["seen"] = [*options.get("seen", []), id]
            self.bridge._edit("Remember that the colors were seen", change)

    @Slot(str, int, str)
    def setOutput(self, id, at, text):
        found = next(c for c in self.bridge.known if c.id == id)
        most, counts = found.outputs[1], self._outputs(found)
        if not text.strip().isdecimal() or int(text) > most:
            self.bridge.say(f"Enter 0 to {most} lights")
            return
        counts[at] = int(text)
        self.bridge._edit(f"Lights on output {at + 1}", lambda data: data.setdefault("lights", {}).setdefault(driver(found), {}).setdefault("outputs", {}).update({id: counts}))
