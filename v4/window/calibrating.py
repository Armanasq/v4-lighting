"""What the Calibration page shows and can do, under the name `M`. What is measured and how is in core/calibration.py."""
import copy
import time

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from ..core import calibration

STATES = {"never": "Not measured yet", "good": "Good", "due": "Due", "invalid": "No longer right", "": ""}
GONE = 3  # seconds without the light that is tested: it may only start again with new settings
NAMES = {"round": "One round", "green": "Green after red", "blue": "Blue after red", "delay": "Sent earlier by", "candela": "Brightness"}


def described(constant):
    error = f" ± {constant['error']:.2g}" if constant["error"] else ""
    return {"name": NAMES[constant["name"]], "value": f"{constant['value']:.4g}{error} {constant['unit']}", "how": constant["how"],
            "when": time.strftime("%d %b %Y, %H:%M", time.localtime(constant["when"]))}


class Calibrating(QObject):
    changed, stepped = Signal(), Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.opened, self.looked, self.kept = bridge, False, -1e9, 0.
        self.edited = ""  # the step that a measured brightness was for the undo of the window
        self.there = 0.  # when the light of the test was last seen
        self.all, self.running, self.back, self.trouble = [], None, None, ""  # running: (item, Session); back: (text, for restore())
        bridge.ticked.connect(self._tick)
        QCoreApplication.instance().aboutToQuit.connect(self.stop)

    def _lights(self):
        return (self.bridge.frame or {}).get("lights") or {}

    def _tick(self):
        now = time.monotonic()
        if self.running and not self.running[1].done and now - self.kept >= 1:
            self.kept = now
            self.running[1].keep()
        if now - self.looked >= (1 if self.opened else 10) and self.bridge.frame:
            self._look()

    def _lost(self):
        """Why the test that runs can't go on, or ""."""
        if not self.running or self.running[1].done or self.running[0]["kind"] == "numbers":  # to measure those a light is switched off on purpose
            return ""
        item, session = self.running
        light, began = self._lights().get(item["device"]), getattr(session, "began", None)
        if light and (light["clock"] or not began):
            self.there = time.monotonic()
            return calibration.broken(began, calibration.clock(light["clock"])) if began else ""
        if time.monotonic() - self.there < GONE:
            return ""
        return "The lights are off" if self.bridge.off else calibration.RAINBOW if light else f"{item['name']} is not there any more"

    def _look(self):
        why = self._lost()
        if why:
            self.running[1].at = None  # what was said by eye is about the rainbow as it ran until now
            self.stop()
            self.bridge.say(f"{why}. {self.bridge.message}")
        self.looked, now, found = time.monotonic(), time.time(), []
        lights = self._lights()
        names = {id: name if (name := self.bridge.name(id)) != id else light["name"] for id, light in lights.items()}
        for item in calibration.listed(lights):
            left = f" for another {calibration.told(item['until'] - now)}" if item["state"] == "good" and item["until"] else ""
            found.append({**item, "name": names[item["device"]], "said": STATES[item["state"]] + left, "constants": [described(c) for c in item["constants"]]})
        if found != self.all:
            self.all = found
            self.changed.emit()

    @Property("QVariantList", notify=changed)
    def groups(self):
        """[{"device", "name", "items"}], first what runs by its own clock: all others keep to that."""
        groups = {}
        for item in self.all:
            groups.setdefault(item["device"], {"device": item["device"], "name": item["name"], "items": []})["items"].append(item)
        return sorted(groups.values(), key=lambda group: group["items"][0]["kind"] != "taps")

    due = Property(bool, lambda self: any(item["state"] in ("due", "invalid") for item in self.all), notify=changed)

    @Property("QVariantMap", notify=changed)
    def next(self):
        """What to measure now: what is no longer right, then a rainbow that never was. The rest only helps if something looks wrong."""
        return next((item for state in ("invalid", "due", "never") for item in self.all if item["state"] == state and (state != "never" or item["kind"] == "taps")), {})

    # Only if something is different now: a test may end with nothing
    undoText = Property(str, lambda self: self.back[0] if self.back and calibration.load().get(self.back[1][0]) != self.back[1][1] else "", notify=changed)

    @Property("QVariantMap", notify=stepped)
    def session(self):
        if not self.running:
            return {"id": "", "trouble": self.trouble}
        item, session = self.running
        return {"id": item["id"], "kind": item["kind"], "title": item["title"], "name": item["name"], "minutes": item["minutes"], "done": session.done, "good": session.good,
                "result": list(session.result), "step": {} if session.done else session.step, "trouble": self.trouble}

    @Slot(bool)
    def open(self, on):
        if not on:
            self.stop()
            self.back = None
        self.opened, self.trouble, self.looked = on, "", -1e9

    @Slot(str)
    def start(self, id):
        self.stop()
        self.bridge.say("")
        item, self.trouble = next((item for item in self.all if item["id"] == id), None), ""
        if not item:  # unplugged while its result was shown
            self.trouble = "This light is not there any more."
            self.stepped.emit()
            return
        before = item["device"], copy.deepcopy(calibration.load().get(item["device"]))
        try:
            self.running, self.there = (item, calibration.start(id, self._lights())), time.monotonic()
        except ValueError as error:
            self.trouble = f"{error}."
        else:
            self.back, self.edited = (f"What was measured of {item['name']}", before), ""
        self.changed.emit(), self.stepped.emit()

    @Slot(result=bool)
    def tap(self):
        """A press. Whether it was counted."""
        counted = bool(self.running) and self.running[1].tap()
        self._stepped()
        return counted

    @Slot(float)
    def answer(self, value):
        self._try(lambda session: session.answer(value))

    @Slot("QVariantMap")
    def answerNumbers(self, texts):
        """The fields of the page as they were typed."""
        def told(session):
            numbers = {}
            for field in session.step["fields"]:
                text = str(texts.get(field["name"], "") or "").replace(",", ".").strip()
                try:
                    numbers[field["name"]] = float(text)
                except ValueError:
                    raise ValueError(f"{field['label']}: please enter a number") from None
            session.answer(numbers)
        self._try(told)

    @Slot()
    def finish(self):
        self._try(lambda session: session.finish())

    def _try(self, do):
        if not self.running or self.running[1].done:
            return
        self.trouble = ""
        try:
            do(self.running[1])
        except ValueError as error:
            self.trouble = f"{error}."
        self._stepped()

    def _stepped(self):
        item, session = self.running or ({}, None)
        if session and session.done and session.good and session.edits:
            devices = list(self.bridge.devices.values())
            self.edited = f"Brightness of {item['name']}"
            self.bridge._edit(self.edited, lambda data: session.apply(data, devices))
        self.stepped.emit()
        self._look()

    @Slot()
    def stop(self):
        """End what runs, or put away its result. What was finished is kept, and this says so."""
        if not self.running:
            return
        (item, session), self.running = self.running, None
        if not session.done:
            session.cancel()
            if item["kind"] == "taps":
                colors = " and ".join(dict.fromkeys(color for color, _ in session.kept))
                self.bridge.say(f"Stopped. What you finished is kept: {colors}." if colors else "Stopped. No color was finished, so nothing has changed.", trouble=False)
            else:
                self.bridge.say("Stopped. What you said by eye is kept." if session.good else "Stopped. Nothing has changed.", trouble=False)
        self.stepped.emit()
        self._look()

    @Slot(str)
    def forget(self, id):
        self.stop()
        item = next(item for item in self.all if item["id"] == id)
        self.back, self.edited = (f"Forget {item['title'][0].lower()}{item['title'][1:]} of {item['name']}", calibration.reset(id)), ""
        self._look()
        self.changed.emit()

    @Slot()
    def undo(self):
        if self.back:
            calibration.restore(self.back[1])
            if self.edited and self.bridge.undoText == self.edited:  # the room took the number over
                self.bridge.undo()
            self.back = None
            self._look()
            self.changed.emit()

    @Slot(str, bool)
    def lead(self, device, on):
        calibration.lead(device, on)
        self._look()

    @Slot()
    def copy(self):
        """All of it as text, with the names that the user sees and no address or serial number."""
        lines = [f"Calibration, {time.strftime('%d %b %Y, %H:%M')}"]
        for group in self.groups:
            lines += ["", group["name"]]
            for item in group["items"]:
                lines.append(f"  {item['title']}: {item['said'] or 'on the Desk page'}" + (f" ({item['reason']})" if item["reason"] else ""))
                lines += [f"    {text}" for text in item["result"]] + [f"    {c['name']}: {c['value']}, {c['how']}, {c['when']}" for c in item["constants"]]
        QGuiApplication.clipboard().setText("\n".join(lines) + "\n")
        self.bridge.say("Copied.", trouble=False)
