"""The settings that are not about one profile or one device, under the name `O`, and everything known about one device.

Serial numbers and addresses are private: they are shown on the page of facts, and neither logged nor copied."""
import copy
import json
import locale
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QKeySequence

from .. import __version__
from ..core import ipc, kept, looks, pictures, scene, settings
from ..devices import detect
from ..system import battery, chroma_connect, desktop, focus, gamefiles
from .inside import WHEEL, minutes, resolution

UNKNOWN = "not reported"
PRIVATE = re.compile("serial|address|key$|token", re.IGNORECASE)
SAID = {"brightness": ("Brightness inside it", lambda v: f"{round(v / 2.55)} %"), "polling_rate": ("Polling rate", lambda v: f"{v} per second"),
        "dpi": ("Resolution", lambda v: f"{resolution(v)} DPI"), "sleep": ("Sleeps after", minutes), "low_battery": ("Battery low at", lambda v: f"{v} %"),
        "battery": ("Battery", lambda v: f"{v} %"), "charging": ("Charging", lambda v: "yes" if v else "no"),
        "dpi_stages": ("Stages of the resolution", lambda v: ", ".join(resolution(v[i:i + 2]) for i in range(1, len(v), 2)) + f". Number {v[0]} is in use"),
        **{name: (label, lambda v: "on" if v else "off") for name, label in WHEEL.items()},
        "game_mode": ("Game Mode", lambda v: "on" if v else "off"), "macro_light": ("Macro light", lambda v: "on" if v else "off")}
WHERE = {"device": "told by the device", "published": "published for this model", "assumed": "assumed"}
PROJECT = "https://github.com/Armanasq/v4-lighting"
LINKS = {"project": PROJECT, "documentation": PROJECT + "#readme", "releases": PROJECT + "/releases",
         "problem": PROJECT + "/issues/new?template=bug_report.yml", "device": PROJECT + "/issues/new?template=device_report.yml"}
LARGEST = 50_000_000  # bytes of a settings file that is read
# What this computer's user has agreed to for its own hardware: a file from elsewhere, or an older one, does not change it
AGREED = ("lights", "untried"), ("lights", "moving"), ("lights", "stores"), ("seen",), ("app", "programs"), ("app", "games"), ("app", "remember")


def read_settings(path):
    """The data of a file that holds all settings, checked. Raises ValueError with the reason, or OSError."""
    if path.stat().st_size > LARGEST:
        raise ValueError("The file is too large to be a settings file.")
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, RecursionError):
        raw = None
    if not isinstance(raw, dict) or not isinstance(raw.get("looks"), list):
        raise ValueError("This is not a settings file of V4 Lighting.")
    if not isinstance(raw.get("app"), dict) or not isinstance(raw.get("desk"), dict):
        raise ValueError("This file holds profiles only. Load it on the Profiles page.")
    if type(raw.get("version")) is int and raw["version"] > looks.VERSION:
        raise ValueError("This file is from a newer V4 Lighting. Update this one first.")
    carried = {"pictures": raw.pop("pictures", None), "looks": raw["looks"]}  # files of their own, see core/pictures.py
    data, problems = looks.clean(raw)
    if problems:
        raise ValueError("The file is damaged: " + ", ".join(problems[:3]))
    pictures.bring(carried)
    return data


def _take(data, found):
    """Replace all of `data` with `found`, except what AGREED names."""
    kept = []
    for path in AGREED:
        holder = data
        for key in path[:-1]:
            holder = holder.get(key, {})
        kept.append((path, copy.deepcopy(holder[path[-1]]) if path[-1] in holder else None))
    # else the edit would keep what a look of the same name was before as what "Reset to default" brings back
    mine = {look["name"]: (look["layers"], look["tempo"]) for look in data["looks"]}
    data.clear()
    data.update(copy.deepcopy(found))
    for look in data["looks"]:
        if "default" not in look and mine.get(look["name"], (look["layers"], look["tempo"])) != (look["layers"], look["tempo"]):
            look["default"] = {"layers": copy.deepcopy(look["layers"]), "tempo": look["tempo"]}
    for path, value in kept:
        holder = data
        for key in path[:-1]:
            holder = holder.setdefault(key, {})
        if value is None:
            holder.pop(path[-1], None)
        else:
            holder[path[-1]] = value


def _defaults(data):
    """What the Settings page sets, as on a new installation. Profiles, desk, room and devices stay."""
    data["app"].update(idle_minutes=0, shortcuts=True, tray=True)
    for key in "battery", "battery_minutes", "programs", "games", "remember":
        data["app"].pop(key, None)
    data["change"].update(looks.CHANGE)
    data["desk"].update(unit="cm")
    for driver, keys in (("chroma", ("on", "link")), ("steelseries", ("prefer_gg",))):
        for key in keys:
            data.get("lights", {}).get(driver, {}).pop(key, None)


class Settings(QObject):
    changed = Signal()
    gameFilesChanged = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.about, self.focus, self.open, self.trouble = bridge, "", None, (), ""
        self.part, self.found, self.report = "general", None, None  # found: of a file that waits for a yes; report: that is being made
        self.asked, self.games = None, False  # the files of the games as last looked at, see gameFiles, and whether games were switched on then
        bridge.changed.connect(self._switched)  # also by Undo
        bridge.changed.connect(self.changed)
        bridge.gear.connect(self.changed)
        bridge.ticked.connect(self._reported)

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
                "tray": data["app"].get("tray", True) is not False, "unit": data["desk"]["unit"],
                "programs": data["app"].get("programs") is True, "programsTrouble": (self.bridge.frame or {}).get("interface", ""),
                "games": data["app"].get("games") is True, "gamesTrouble": (self.bridge.frame or {}).get("games", ""),
                "remember": data["app"].get("remember") is True, "kept": kept.any_kept(),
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
        ipc.send("quit", "Quit was chosen in the window")
        self.bridge.closing = True

    @Property(str, notify=changed)
    def section(self):
        """The part of the page that was open last."""
        return self.part

    @Slot(str)
    def openSection(self, name):
        self.part = name
        self.changed.emit()

    @Slot(bool)
    def setTray(self, on):
        self.bridge._edit("Icon in the notification area on" if on else "Icon in the notification area off", lambda data: data["app"].update(tray=on))

    @Slot(bool)
    def setPrograms(self, on):
        self.bridge._edit("Let other programs in" if on else "Keep other programs out", lambda data: data["app"].update(programs=on))

    @Slot(bool)
    def setGames(self, on):
        if on:
            try:
                gamefiles.access()  # before the service looks for it
            except OSError as error:
                return self.bridge.say(f"Could not save: {error.strerror or error}")
        self.bridge._edit("Let games send their values" if on else "Games send nothing", lambda data: data["app"].update(games=on))

    @Slot(bool)
    def setRemember(self, on):
        self.bridge._edit("The lights remember the days" if on else "The lights remember nothing new", lambda data: data["app"].update(remember=on))

    @Slot()
    def forgetDays(self):
        try:
            kept.forget()
            self.bridge.say("All of it is deleted")
        except OSError as error:
            self.bridge.say(f"Could not delete it: {error.strerror or error}")
        self.changed.emit()

    def _switched(self):
        on = self.bridge.store.data["app"].get("games") is True
        if on != self.games:
            self.games = on
            self.lookForGames()

    @Property("QVariantList", notify=gameFilesChanged)
    def gameFiles(self):
        """What gamefiles.state() says of each game, with its key, while games are switched on. Steam's folders are read only then."""
        if self.bridge.store.data["app"].get("games") is not True:
            return []
        if self.asked is None:
            try:
                self.asked = [{"key": game, **gamefiles.state(game)} for game in gamefiles.GAMES]
            except OSError:
                return []
        return self.asked

    def _game_file(self, work, game, done):
        if game in gamefiles.GAMES:
            try:
                work(game)
                self.bridge.say(done)
            except (OSError, ValueError) as error:
                self.bridge.say(f"{getattr(error, 'strerror', None) or error}")
            self.lookForGames()

    @Slot()
    def lookForGames(self):
        self.asked = None
        self.gameFilesChanged.emit()

    @Slot(str)
    def writeGameFile(self, game):
        self._game_file(gamefiles.write, game, "Written. Start the game again so that it reads the file.")

    @Slot(str)
    def removeGameFile(self, game):
        self._game_file(gamefiles.remove, game, "Removed.")

    @Slot(str)
    def copyGameText(self, game):
        if game in gamefiles.GAMES:
            QGuiApplication.clipboard().setText(gamefiles.text(game))
            self.bridge.say("Copied.")

    @Property("QVariantList", notify=changed)
    def shortcuts(self):
        """[[what it does, keys]] of the shortcuts that work in every app, see service/loop.py and system/desktop.py."""
        data = self.bridge.store.data
        by_original = {look["original"]: look["name"] for look in reversed(data["looks"])}
        chosen = {number: looks.find(data, style) or looks.find(data, by_original.get(style)) for style, (number, *_) in settings.STYLES.items()}
        rows = [[found["name"], f"Ctrl+Alt+Shift+{number}"] for number, found in chosen.items() if found]
        if sys.platform == "win32":
            name = next((by_original[style] for style in ("msi-aurora", "aurora-all", "steel") if style in by_original), None)
            rows += [[name, "Ctrl+Alt+Shift+8"]] if name else []
        return rows + [["Next profile", "Ctrl+Menu"], ["Screen saver", "Ctrl+Alt+Shift+9"], ["Lights off", "Ctrl+Alt+Shift+0"]]

    @Property("QVariantList", constant=True)
    def ownKeys(self):
        """[[what it does, keys]] of the shortcuts of this window, see Main.qml."""
        native = lambda key: QKeySequence(key).toString(QKeySequence.NativeText)  # noqa: E731
        return [["Undo", native(QKeySequence.Undo)], ["Do again", native(QKeySequence.Redo)], ["Search the profiles", native(QKeySequence.Find)],
                ["Brightness of all lights", "Ctrl+Up, Ctrl+Down"], ["Settings", "Ctrl+,"], ["Back", "Esc"]]

    # Backup

    @Property(str, notify=changed)
    def exportName(self):
        return time.strftime("v4-lighting-settings-%Y-%m-%d.json")

    @Slot(QUrl)
    def exportTo(self, url):
        """All profiles and settings in one file. Keys of network lights are not in the settings, so not in the file."""
        store, path = self.bridge.store, Path(url.toLocalFile())
        store.refresh()
        try:
            if path.name.casefold() in ("looks.json", "history.json") and path.parent.resolve() == store.folder.resolve():
                raise ValueError("this file is in use by the app. Choose another name")
            settings.write(path, json.dumps({**store.data, **pictures.carried(store.data["looks"])}, indent=1, ensure_ascii=False))
        except (OSError, ValueError) as error:
            self.bridge.say(f"Could not save: {getattr(error, 'strerror', None) or error}")
            return
        self.bridge.say(f"Saved {path.name}", trouble=False)

    @Slot(QUrl, result=str)
    def readFile(self, url):
        """Check a settings file and keep it for takeFile(). Returns the question to ask, or "" and says why."""
        path, self.found = Path(url.toLocalFile()), None
        try:
            self.found = read_settings(path)
        except (OSError, ValueError) as error:
            self.bridge.say(f"Could not import: {getattr(error, 'strerror', None) or error}")
            return ""
        count = len(self.found["looks"])
        return (f"All profiles and settings are replaced by those in {path.name}, which has {count} profile{'s' * (count != 1)}. "
                "A backup of what you have now is made first, and Undo brings it back.")

    def _replace(self, text, change):
        """One edit that replaces much at once: only with a copy of what is there now."""
        store = self.bridge.store
        store.refresh()
        store.back_up(0)
        try:
            now = store.path.read_bytes()
            kept = any(path.read_bytes() == now for _, path in store.backups())
        except OSError:
            kept = False
        if not kept:
            self.bridge.say("No backup could be made, so nothing was changed.")
            return False
        return self.bridge._edit(text, change, chosen=True)

    @Slot()
    def takeFile(self):
        found, self.found = self.found, None
        if found and self._replace("Import settings", lambda data: _take(data, found)):
            self.bridge.say("Imported", trouble=False)

    @Slot()
    def restoreDefaults(self):
        if self._replace("Restore the default settings", _defaults):
            self.bridge.say("The default settings are back", trouble=False)

    # Files and links, opened only when clicked

    @Slot()
    def openFolder(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.bridge.store.folder))):
            self.bridge.say("The system could not open the folder.")

    @Slot(str)
    def visit(self, name):
        if not QDesktopServices.openUrl(QUrl(LINKS[name])):
            self.bridge.say(f"No browser opened. The address is {LINKS[name]}")

    @Slot(str, result=str)
    def document(self, name):
        """The license or the notices that came with this copy, as plain text."""
        path = settings.FOLDER / ("LICENSE" if name == "license" else "THIRD-PARTY-NOTICES.md")
        if name != "license" and ipc.FROZEN:  # beside the program, see packaging/windows/build.py
            path = Path(sys.executable).parent / "licenses" / path.name
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return f"This copy of the app came without the file. It is at {PROJECT}."
        if name != "license":  # Markdown as words: links as their text and address, tables as lines
            text = re.sub(r"\[([^\]]+)\]\((http[^)]*)\)", r"\1 (\2)", text)
            text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
            text = re.sub(r"(?m)^\|[-| ]+\|$\n|^#+ |^\| What \|.*$\n", "", text)
            text = re.sub(r"(?m)^\| (.*) \|$", lambda row: row[1].replace(" | ", ", ") + "\n", text)
        return text

    @Slot()
    def copyReport(self):
        """What `--diagnose` prints, in a process of its own as it takes a while, then to the clipboard."""
        if self.report:
            return
        said = []

        def work():
            try:
                done = subprocess.run(ipc.command("--diagnose"), stdin=subprocess.DEVNULL, capture_output=True, timeout=90,
                                      env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                                      creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
                try:
                    said.append(done.stdout.decode("utf-8") if not done.returncode else "")
                except UnicodeDecodeError:  # the ready-built program may not heed PYTHONIOENCODING
                    said.append(done.stdout.decode(locale.getpreferredencoding(False), "replace"))
            except (OSError, subprocess.SubprocessError):
                said.append("")
        self.report = threading.Thread(target=work, daemon=True), said
        self.report[0].start()
        self.bridge.say("Making the problem report...", trouble=False)

    def _reported(self):
        if not self.report or self.report[0].is_alive():
            return
        text, self.report = "".join(self.report[1]).replace("\r\n", "\n").strip(), None
        if not text:
            self.bridge.say("The problem report could not be made.")
            return
        QGuiApplication.clipboard().setText(text)
        self.bridge.say("The problem report is copied. Read it before you send it.", trouble=False)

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
        said = [(title, [row for row in rows if str(row[1]).strip()]) for title, rows in groups]
        return [{"title": title, "rows": rows} for title, rows in said if rows]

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
