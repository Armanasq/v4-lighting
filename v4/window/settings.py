"""The settings that are not about one profile or one device, under the name `O`, and everything known about one device.

Serial numbers and addresses are private: they are shown on the page of facts, and neither logged nor copied."""
import re
import sys
import time

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from .. import __version__
from ..core import ipc, looks, scene
from ..devices import detect
from ..system import battery, chroma_connect, desktop, focus

UNKNOWN = "not reported"
PRIVATE = re.compile("serial|address|key$|token", re.IGNORECASE)
SAID = {"brightness": ("Brightness inside it", lambda v: f"{round(v / 2.55)} %"), "polling_rate": ("Polling rate", lambda v: f"{v} per second"),
        "game_mode": ("Game Mode", lambda v: "on" if v else "off"), "macro_light": ("Macro light", lambda v: "on" if v else "off")}
WHERE = {"device": "told by the device", "published": "published for this model", "assumed": "assumed"}


class Settings(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.about, self.focus, self.open, self.trouble = bridge, "", None, (), ""
        bridge.changed.connect(self.changed)
        bridge.gear.connect(self.changed)

    # The app

    @Property("QVariantMap", notify=changed)
    def all(self):
        data = self.bridge.store.data
        return {"idle": data["app"]["idle_minutes"], "battery": round(100 * looks.on_battery(data)), "rest": looks.battery_minutes(data), "hasBattery": battery.there(), "spread": data["change"]["spread"], "speed": data["change"]["speed"] / 1000,
                "windows": sys.platform == "win32", "chromaProblem": chroma_connect.control_problem(),
                "chroma": data.get("lights", {}).get("chroma", {}).get("on") is not False,
                "auroraGG": data.get("lights", {}).get("steelseries", {}).get("prefer_gg") is True,
                "folder": str(self.bridge.store.folder), "login": desktop.starts_at_login(),
                "razer": self._has("chroma", "1532:"), "goliathus": scene.GOLIATHUS.id in ((self.bridge.frame or {}).get("lights") or {})
                or data.get("lights", {}).get("chroma", {}).get("link") is False,
                "chromaLink": data.get("lights", {}).get("chroma", {}).get("link") is not False, "titan": self._has("steelseries", "1038:"),
                "noIdle": (self.bridge.frame or {}).get("no_idle", ""),
                "version": __version__, "shortcuts": data["app"].get("shortcuts", True), "taken": ", ".join((self.bridge.frame or {}).get("shortcuts_taken", ())),
                "backups": [time.strftime("%d %b %Y, %H:%M:%S", time.localtime(at)) for at, _ in self.bridge.store.backups()]}

    def _has(self, driver, vendor):
        """Whether this computer has something for a driver, so that only its owner sees its settings."""
        frame = self.bridge.frame or {}
        return (any(light["by"] == driver for light in (frame.get("lights") or {}).values())
                or any(str(id).startswith(vendor) for id in [*(frame.get("why") or {}), *(found.id for found in self.bridge.found)])
                or driver in self.bridge.store.data.get("lights", {}))  # set once: it can always be set back

    @Slot(bool)
    def setShortcuts(self, on):
        self.bridge._edit("Keyboard shortcuts on" if on else "Keyboard shortcuts off", lambda data: data["app"].update(shortcuts=on))

    @Slot(int)
    def restore(self, index):
        kept = self.bridge.store.backups()
        if 0 <= index < len(kept):
            self.bridge._do(self.bridge.store.restore, kept[index][1])
            self.changed.emit()

    @Slot()
    def quit(self):
        """Close the window and the lights."""
        ipc.send("quit")
        self.bridge.closing = True

    @Slot(int)
    def setIdle(self, minutes):
        self.bridge._edit("When the lights go off", lambda data: data["app"].update(idle_minutes=minutes))

    @Slot(int)
    def setBattery(self, percent):
        self.bridge._edit("How bright the lights are on battery", lambda data: data["app"].update(battery=percent))

    @Slot(int)
    def setRest(self, minutes):
        self.bridge._edit("When the lights on a battery go off", lambda data: data["app"].update(battery_minutes=minutes))

    @Slot(bool)
    def setSpread(self, on):
        self.bridge._edit("How a change goes over the desk", lambda data: data["change"].update(spread=on))

    @Slot(float, str)
    def setSpeed(self, metres, drag):
        self.bridge._edit("Speed of a change", lambda data: data["change"].update(speed=round(metres * 1000)), drag)

    @Slot(bool)
    def setLogin(self, on):
        try:
            desktop.start_at_login(on)
        except OSError as error:
            self.bridge.say(f"Could not change it: {error.strerror}")
        self.changed.emit()

    @Slot(bool)
    def setChromaControl(self, on):
        saved = self.bridge._edit("Ask V4 Lighting to control Razer" if on else "Give the Razer lights back to Synapse",
                                  lambda data: data.setdefault("lights", {}).setdefault("chroma", {}).update(on=on))
        if saved and on:
            if problem := chroma_connect.control_problem():
                self.bridge.say(problem)
            self.changed.emit()

    @Slot(bool)
    def setChromaLink(self, on):
        self.bridge._edit("Light the Goliathus" if on else "Leave the Goliathus to Razer",
                          lambda data: data.setdefault("lights", {}).setdefault("chroma", {}).update(link=on))

    @Slot(bool)
    def setAuroraGG(self, on):
        self.bridge._edit("Use the active SteelSeries GG profile during Aurora" if on else "Studio renders the Titan's Aurora",
                          lambda data: data.setdefault("lights", {}).setdefault("steelseries", {}).update(prefer_gg=on))

    # The app in front

    @Slot()
    def look(self):
        """Which apps have a window now. Asked when the page opens, not all the time."""
        try:
            self.focus = self.focus or focus.watch()
            self.open, self.trouble = self.focus[1](), ""
        except RuntimeError as error:
            self.trouble = str(error)
        self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def apps(self):
        """The rules, by name; and the apps that have a window and no rule yet, or why they are not known."""
        rules = self.bridge.store.data["rules"]
        named = {look["name"].casefold() for look in self.bridge.store.data["looks"]}
        taken = {app.casefold() for app in rules}
        return {"trouble": self.trouble, "open": sorted((a for a in self.open if a.casefold() not in taken), key=str.casefold),
                "rules": [{"app": app, "look": rule.get("look", ""), "gone": bool(rule.get("look")) and rule["look"].casefold() not in named, "devices": len(rule.get("devices", {}))}
                          for app, rule in sorted(rules.items(), key=lambda one: one[0].casefold())]}

    @Slot(str, str)
    def setRule(self, app, look):
        """Show this profile while the app is in front. What the rule says about single devices stays."""
        app = app.strip()[:255]
        if app:
            self.bridge._edit(f"Profile for {app}", lambda data: data["rules"].setdefault(app, {}).update(look=look))

    @Slot(str)
    def removeRule(self, app):
        self.bridge._edit(f"No rule for {app}", lambda data: data["rules"].pop(app, None))

    # One device

    def _told(self, id, found):
        facts = ((self.bridge.frame or {}).get("devices") or {}).get(id)
        if facts is None:
            return [["Serial number", found.serial or UNKNOWN]] if found else []
        rows = [["Serial number", facts.get("serial") or (found.serial if found else "") or UNKNOWN], ["Firmware", facts.get("firmware") or UNKNOWN]]
        if facts.get("layout", -1) >= 0:
            name = detect.LAYOUTS.get(facts["layout"])
            rows.append(["Key layout", f"code {facts['layout']:02X}" + (f", {name} in OpenRazer's list" if name else "")])
        rows += [[name, show(facts["settings"][key]) if facts["settings"][key] is not None else UNKNOWN] for key, (name, show) in SAID.items() if key in facts.get("settings", {})]
        return rows + ([["Changes of its light left today", str(facts["changes left"])]] if "changes left" in facts else [])

    @Property("QVariantList", notify=changed)
    def facts(self):
        """Of the device `about`, in groups that say where they come from: [{title, rows: [[name, value], ...]}]."""
        id, bridge = self.about, self.bridge
        found, light = next((f for f in bridge.found if f.id == id), None), bridge._lit().get(id)
        read = (((bridge.frame or {}).get("devices") or {}).get(id) or {}).get("read")
        groups = [(f"Answered by the device{f' at {read}' if read else ''}", self._told(id, found)),
                  ("From its USB description", [list(fact) for fact in found.facts] if found else []),
                  ("From the light itself, or as said", [[name, f"{value} ({source})"] for name, value, source in bridge.lamps.known.get(id, {}).get("facts", ())]),
                  ("How V4 Lighting lights it", [["Driver", light["by"]], ["Its control", light["proof"]], ["Places of its lights", WHERE.get(light["map"], light["map"])],
                                                 ["At most", f"{light['fps']} pictures a second"]] if light else []),
                  ("From lists, not from the device", [[name, f"{value} ({source})"] for name, value, source in detect.published(id)])]
        return [{"title": title, "rows": rows} for title, rows in groups if rows]

    @Property(str, notify=changed)
    def name(self):
        return self.bridge.name(self.about) if self.about else ""

    @Slot(str)
    def tell(self, id):
        self.about = id
        self.changed.emit()

    @Slot()
    def copy(self):
        """As text for a question to somebody else, so without what tells this one device from others."""
        QGuiApplication.clipboard().setText("\n".join([self.name, *(line for group in self.facts for line in (
            "", group["title"], *(f"  {name}: {value}" for name, value in group["rows"] if not PRIVATE.search(name))))]))
        self.bridge.say("Copied, without the serial number", trouble=False)
