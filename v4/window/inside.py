"""What a mouse or keyboard keeps itself: resolution, polling rate, sleep and so on, and the light that it shows without this app, of the device whose page is open.

The page gets it as I. The service asks the device, see devices/controls.py, and only what this window asks for: once when the page is opened, and
after that each change that the user has finished, never while something is dragged or typed. The device may store each of them for good, so
none is sent before the user has read that and agreed, for this one device: "lights": {"stores": {"on": [its id]}} in looks.json. Undo does not
know these values, as they are in the device and not in that file.

The light is one of the device's own effects. The page starts with the one that comes near the profile. Trying it stores nothing.
"""
import json
import re
import time

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..core import ipc

AGAIN = 5  # seconds until a device that did not answer is asked once more while its page is open
SLEEPS, WARNINGS = (1, 2, 3, 5, 10, 15), (5, 10, 15, 20, 25)  # minutes and percent to choose from
STAGES = 5
EFFECTS = {"static": "One color", "breathing_one": "Breathing", "breathing_two": "Breathing, two colors", "breathing_random": "Breathing, any colors", "spectrum": "Rainbow, all together",
           "wave": "Rainbow wave", "wheel": "Rainbow wheel", "starlight_one": "Stars", "starlight_two": "Stars, two colors", "starlight_random": "Stars, any colors",
           "reactive": "Where you press", "none": "Dark"}
WAYS = {"wave": ("To the right", "To the left"), "wheel": ("Turns right", "Turns left"), "reactive": ("For half a second", "For 1 second", "For 1.5 seconds", "For 2 seconds")}
STARS = "Fast", "Normal", "Slow"
WHEEL = {"wheel_free": "Wheel spins freely", "wheel_smart": "Free by itself when spun fast", "wheel_faster": "Scrolls faster when spun fast"}


def minutes(seconds):
    whole, rest = divmod(seconds, 60)
    return f"{whole} min {rest} s" if rest else f"{whole} minute{'s' * (whole != 1)}"


def resolution(pair):
    """One number if it is the same across and along."""
    return f"{pair[0]}" if pair[0] == pair[1] else f"{pair[0]} x {pair[1]}"


def ways(effect):
    return STARS if effect.startswith("starlight") else WAYS.get(effect, ())


def described(light):
    """An effect of the device itself, in words: "Rainbow wave, to the left"."""
    said = ways(light["effect"])
    colors = [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in light["colors"]]
    return ", ".join([EFFECTS[light["effect"]], *([said[light["option"] - 1].lower()] if said else []), *colors])


def charge(settings):
    """"Battery 50 %, charging" as far as it is known, or ""."""
    level = settings.get("battery")
    return f"Battery {level} %{', charging' if settings.get('charging') else ''}" if level is not None else ""


class Inside(QObject):
    changed = Signal()

    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge, self.id, self.asked, self.seen, self.heard = bridge, None, 0., None, None
        self.picked = None  # the light that the user puts together, or None while it is the one near the profile
        bridge.ticked.connect(self._follow)
        bridge.changed.connect(self.changed)

    def _facts(self):
        bridge = self.bridge
        return ((bridge.frame or {}).get("devices") or {}).get(bridge.device) or {} if bridge.device and bridge.device in bridge._lit() else {}

    def _follow(self):
        """Called about 30 times a second."""
        facts, id, now = self._facts(), self.bridge.device, time.monotonic()
        can, settings, told = facts.get("can") or {}, facts.get("settings") or {}, facts.get("told")
        if id != self.id:
            self.id, self.asked, self.heard, self.picked = id, 0., told, None  # an answer from before the page was opened is no news
        if can and (not self.asked or not can.keys() <= settings.keys() and now > self.asked + AGAIN):
            self.asked = now
            self._leave(read=True)
        if told != self.heard:
            self.heard = told
            if told and told["error"]:
                self.bridge.say(told["message"])
            elif told and told["set"] == "light":
                self.bridge.say("The device took it and shows it now. Later you see it whenever this app does not light it", False)
        if (id, facts) != self.seen:
            self.seen = id, facts
            self.changed.emit()

    def _leave(self, **message):
        ipc.leave("adjust", json.dumps({"device": self.bridge.device, **message}))

    def _set(self, name, value):
        if not self.now.get("agreed"):
            return
        if value != self._facts()["settings"].get(name):
            self._leave(set=name, value=value)

    def _agreed(self, data=None):
        said = (data or self.bridge.store.data).get("lights", {}).get("stores")
        on = said.get("on") if isinstance(said, dict) else None
        return [id for id in on if isinstance(id, str)] if isinstance(on, list) else []

    @Property("QVariantMap", notify=changed)
    def now(self):
        """What the device has, as text for the page, and what each can be. {} if it has nothing of it. What it did not tell is ""."""
        facts, id = self._facts(), self.bridge.device
        can, settings = facts.get("can") or {}, facts.get("settings") or {}
        if not can and not facts.get("effects"):
            return {}
        value = {name: settings.get(name) for name in can}
        stages, chosen = value.get("dpi_stages"), can.get("dpi") or can.get("dpi_stages") or [0, 0]
        rows = [name for name in can if name not in ("battery", "charging")]
        return {"agreed": id in self._agreed(), "light": self._light(facts), "has": rows, "silent": not any(value[name] is not None for name in rows), "charge": charge(settings), "battery": "battery" in can,
                "dpi": resolution(value["dpi"]) if value.get("dpi") else "", "least": chosen[0], "most": chosen[1],
                "stages": [resolution(stages[i:i + 2]) for i in range(1, len(stages), 2)] if stages else [], "active": stages[0] if stages else 0, "room": bool(stages) and len(stages) < 2 * STAGES,
                "rate": f"{value['polling_rate']} a second" if value.get("polling_rate") else "", "rates": [f"{rate} a second" for rate in can.get("polling_rate", ())],
                "sleep": minutes(value["sleep"]) if value.get("sleep") is not None else "", "sleeps": [minutes(60 * n) for n in SLEEPS],
                "warning": f"{value['low_battery']} %" if value.get("low_battery") is not None else "", "warnings": [f"{n} %" for n in WARNINGS],
                "wheel": [{"name": name, "label": label, "known": value[name] is not None, "on": bool(value[name])} for name, label in WHEEL.items() if name in can]}

    def _chosen(self):
        return self.picked or self._facts().get("near") or {"effect": "static", "option": 0, "colors": [[255, 255, 255]]}

    def _light(self, facts):
        """For the page: the light that the device may keep, or None if it can't."""
        if not facts.get("effects"):
            return None
        now, kept = self._chosen(), facts.get("light")
        said = ways(now["effect"])
        return {"effects": [label for name, label in EFFECTS.items() if name in facts["effects"]], "effect": EFFECTS[now["effect"]], "ways": list(said), "way": said[now["option"] - 1] if said else "",
                "colors": ["#%02x%02x%02x" % tuple(color) for color in now["colors"]], "same": bool(kept) and all(kept[key] == now[key] for key in now),
                "kept": f"Kept since {time.strftime('%d %B %Y', time.localtime(kept['at']))}: {described(kept)}" if kept else ""}

    def _pick(self, **change):
        self.picked = {**self._chosen(), **change}
        self.changed.emit()

    @Slot(str)
    def setEffect(self, label):
        name, now = next(name for name, its in EFFECTS.items() if its == label), self._chosen()
        about = self._facts().get("effects", {}).get(name)
        if about:
            self._pick(effect=name, option=min(1, about["options"]), colors=[*now["colors"], [255, 255, 255], [0, 80, 255]][:about["colors"]])

    @Slot(str)
    def setWay(self, label):
        said = ways(self._chosen()["effect"])
        if label in said:
            self._pick(option=said.index(label) + 1)

    @Slot(int, str)
    def setColor(self, number, color):
        colors = list(self._chosen()["colors"])
        if 0 <= number < len(colors) and re.fullmatch("#[0-9a-fA-F]{6}", color):
            colors[number] = list(bytes.fromhex(color[1:]))
            self._pick(colors=colors)

    @Slot(bool)
    def light(self, keep):
        """Let the device show the light for a moment, and keep it if the user wants that."""
        if self._facts().get("effects") and (not keep or self.now.get("agreed")):
            now = self._chosen()
            self._leave(**{key: now[key] for key in ("effect", "option", "colors")}, store=keep)

    @Slot(bool)
    def agree(self, on):
        id = self.bridge.device
        self.bridge._edit(f"{'Change' if on else 'Only show'} what {self.bridge.name(id)} keeps", lambda data: data.setdefault("lights", {}).update(
            stores={"on": [*(one for one in self._agreed(data) if one != id), *[id] * on]}))

    def _typed(self, text):
        """[across, along] from "800" or "800 x 600", or None after telling the user what can be typed."""
        numbers, now = [int(n) for n in re.findall(r"\d+", text)] if re.fullmatch(r"\s*\d{1,6}(\s*[x×,: ]\s*\d{1,6})?\s*", text) else [], self.now
        if not now:  # it was pulled out while something was typed
            return None
        if not numbers or not all(now["least"] <= n <= now["most"] for n in numbers):
            self.bridge.say(f"Enter a resolution from {now['least']} to {now['most']}, or two as in 800 x 600: across and along")
            return None
        return (numbers * 2)[:2]

    @Slot(str)
    def setDpi(self, text):
        if pair := self._typed(text):
            self._set("dpi", pair)

    @Slot(int, str)
    def setStage(self, number, text):
        """The resolution of one stage, from 1. One more than there are adds it, and "" takes it away."""
        stages = list(self._facts().get("settings", {}).get("dpi_stages") or ())
        pair = self._typed(text) if text else []
        if not stages or pair is None or not 1 <= number <= min(STAGES, len(stages) // 2 + bool(text)):
            return
        stages[2 * number - 1:2 * number + 1] = pair
        if len(stages) > 1:  # the last one stays
            active = stages[0] - (not text and number < stages[0])
            self._set("dpi_stages", [min(active, len(stages) // 2), *stages[1:]])

    @Slot(int)
    def useStage(self, number):
        stages = self._facts().get("settings", {}).get("dpi_stages")
        if stages and 1 <= number <= len(stages) // 2:
            self._set("dpi_stages", [number, *stages[1:]])

    @Slot(str)
    def setRate(self, text):
        self._set("polling_rate", int(text.split()[0]))

    @Slot(str)
    def setSleep(self, text):
        self._set("sleep", 60 * int(text.split()[0]))

    @Slot(str)
    def setWarning(self, text):
        self._set("low_battery", int(text.split()[0]))

    @Slot(str, bool)
    def setWheel(self, name, on):
        if name in WHEEL:
            self._set(name, int(on))
