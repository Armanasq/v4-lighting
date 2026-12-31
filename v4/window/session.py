"""How much is left of the time that One Day shows, under the name `U`, and what one can do about it. The service has the clock, see engine/day.py."""
import math

from PySide6.QtCore import Property, QObject, Signal, Slot

SHORT, LONG = 5, 120   # minutes that the slider offers. The setting of the effect goes on to 240


def told(day):
    """(what it says, the words below it) of what the service says about its day."""
    left = math.ceil(day["left"] / 60)
    if not left:
        return "Your time is over", "The moon stands over the monitor until you start again."
    said = f"{left} min left" if left > 1 else "less than a minute left"
    if day["paused"]:
        return f"Focus is paused, {said}", "The sun stands still until you go on."
    return f"Focus, {said}", "The sun goes over your desk once. When it is gone, your time is over."


def suns(look):
    return [layer for layer in (look or {}).get("layers", ()) if layer["pattern"] == "day" and layer.get("on", True)]


class Session(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.said = bridge, {}
        bridge.ticked.connect(self.look)
        bridge.changed.connect(self.look)
        self.look()

    def look(self):
        day = (self.bridge.frame or {}).get("day")
        said = {"shows": False}
        if day and suns(self.bridge._look()):
            title, about = told(day)
            total = 60 * day["minutes"]
            said = {"shows": True, "title": title, "about": about, "paused": day["paused"], "over": not day["left"], "minutes": day["minutes"], "part": round(1 - day["left"] / total, 3)}
        if said != self.said:
            self.said = said
            self.changed.emit()

    now = Property("QVariantMap", lambda self: self.said, notify=changed)

    @Slot(str)
    def ask(self, what):
        """pause, go on or again."""
        self.bridge.wonder("day", {"do": what})

    @Slot(float, str)
    def setMinutes(self, minutes, drag):
        """How long the whole of it takes. What is over stays over."""
        look = self.bridge._look()

        def change(data):
            for layer in suns(next(one for one in data["looks"] if one["name"] == look["name"])):
                layer["minutes"] = round(min(max(minutes, SHORT), LONG))
        if suns(look):
            self.bridge._edit("Time of Focus", change, drag)
