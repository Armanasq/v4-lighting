"""The lighting service: one background process that renders and owns the devices."""
import contextlib
import faulthandler
import functools
import json
import logging
import math
import os
import signal
import sys
import threading
import time
from base64 import b64encode
from dataclasses import asdict
from pathlib import Path

from ..core import calibration, desk, ipc, looks, regions, room, scene, secrets, settings, signals, switching, vendor_profiles
from ..core.color import rgb
from ..core.keys import key_reader
from ..core.store import Store
from ..devices.hub import Hub, chosen, give_back
from ..devices.network import bluetooth
from ..engine import inputs, keytest
from ..engine.native import EngineError
from ..engine.player import Player
from ..system import awake, battery, focus, former, pointer, screen, sensors, setup, steelseries_gg
from . import diary, games, keeper, power_windows, programs, saving, sleep, tray
from .change import Change

OVERRIDE = ipc.RUNTIME / "override"
TRYING = 3  # seconds after the window's last word, see calibration.Session.keep()
ENDING = 10  # seconds that another service may need to let its lights go
ENDED = []  # not empty once the system has asked this one to end
NOTICED = .002  # seconds that a light must be later than planned: laying the picture out anew holds every light up for a moment
USUAL = [scene.BLACKWIDOW_V4, scene.GOLIATHUS]  # shown while no light is connected
FAILING = 5   # so many steps that fail one after another, and the lights are opened anew
HANGING = 60  # seconds without a finished step, and the service ends itself to be started again, see keeper.py
STILL = 2     # seconds of the same picture after which it is drawn more seldom
CALM = 10     # seconds of the same picture after which the service rests between two steps. No pattern pauses that long and then moves by itself
REST = .2     # seconds between two steps then. A strip that stores what stays for 2 s is told again after 1 s and a step, so no longer
LOOK, POST = .1, .05  # seconds between two looks at which lights are connected, and at what the window and other programs left
TOLD = 1      # seconds after which the window's view is written anew, also while nobody reads it
RESTING = 10  # seconds without a key or the mouse in which a light that follows the pointer is still drawn as often as can be
QUIET = 60    # seconds of silence after which an effect that follows sound no longer keeps the lights on


def outputs(devices):
    """The devices, and for a strip that is lit as one also what its controller gets."""
    return devices + [scene.one(device) for device in devices if device.together]


@functools.lru_cache(maxsize=64)
def dimmed(level):
    """What bytes.translate() makes of a frame this bright, 0 to 1. The same few come with every picture."""
    return bytes(round(v * level) for v in range(256))


class Hotkeys:
    """Global shortcuts. On Linux, GNOME runs `v4lighting.py --select` instead."""
    def __init__(self):
        self.user, self.on, self.taken = None, False, []  # taken: what another app holds, for the settings page
        if sys.platform != "win32":
            return
        import ctypes
        import ctypes.wintypes
        self.user, self.message, self.byref = ctypes.windll.user32, ctypes.wintypes.MSG(), ctypes.byref
        self.actions = {number: (7, 48 + number, style) for style, (number, *_) in settings.STYLES.items()}
        self.actions.update({0: (7, 48, "off"), 8: (7, 56, "msi-aurora"), 9: (2, 0x5D, "next"), 10: (7, 57, "saver")})

    def set(self, on):
        """Claim the shortcuts, or give them back to the other programs."""
        if not self.user or on == self.on:
            return
        self.on, self.taken = on, []
        for number, (modifiers, key, style) in self.actions.items():
            if not on:
                self.user.UnregisterHotKey(None, 100 + number)
            elif not self.user.RegisterHotKey(None, 100 + number, modifiers | 0x4000, key):
                logging.warning("The shortcut for %s is used by another app", style)
                self.taken.append(style)

    def poll(self):
        while self.user and self.user.PeekMessageW(self.byref(self.message), None, 0, 0, 1):
            if self.message.message == 0x312:
                style = self.actions[self.message.wParam - 100][2]
                if style == "saver":
                    awake.begin()
                    continue
                try:
                    store = Store()
                    if style == "msi-aurora":
                        originals = {look["original"] for look in store.data["looks"]}
                        style = next((name for name in ("msi-aurora", "aurora-all", "steel") if name in originals), style)
                    store.choose(style)
                except (ValueError, OSError) as error:  # OSError: a full disk, or another process that holds the file
                    logging.warning("Shortcut %s: %s", style, error)


class Service:
    def __init__(self, code=""):
        self.code = code  # which version of the app this is, see turn()
        self.live, self.engine, self.hotkeys = ipc.Live(), None, Hotkeys()
        self.tray = None  # the icon in the notification area, made by run(): a check that only steps the service shows none
        self.trouble, self.retry = "", 0.  # why there is no engine, and when to try again
        self.scene = ipc.Live("scene")  # the connected devices with all their lights, for the window
        self.away, self.door = None, threading.Lock()  # since when the computer is about to sleep, sleeps or ends; held while a hub is made
        self.battery, self.fed = False, set()  # whether the computer runs on its battery, and the lights that live on that
        self.elsewhere = False  # another user is at the computer: the lights are theirs
        self.heard = time.monotonic()  # when an effect that follows sound last heard any
        self.shown_last, self.changed_at = None, 0.  # the colors of the last step, and when they were other ones
        self.looked = self.opened = -math.inf  # when the lights and the notes for this service were last looked at
        self.there = None  # the ids of the lights then
        self.told, self.left = -math.inf, 0.  # when the window's view was last written, and for how long nobody had used the computer at the last step
        self.hub, self.devices, self.connected = None, None, None  # connected: as the hub has them, devices: with the pieces of strips
        self.change, self.single = Change(), set()  # single: the lights that every change wears out
        self.presses = ipc.Presses()
        self.points, self.shape, self.turn = ipc.Live("points"), None, 0.  # the lights as the effects see them, for the window
        self.test = ipc.Live("test")  # the color that the key test wants to see
        self.mesh, self.net = ipc.Live("mesh"), ""  # the mesh that the window shows live, "desk" or "room", as {"on", "stamp"}; and which one is
        self.identified, self.alone = ("", -math.inf), ""  # a device id and when it was asked to blink, and which light of it if not all
        self.asked = {}, -math.inf  # what the user tries on the calibration page, and when he did, see calibration.Session.keep()
        self.measured, self.stamp = calibration.load(), calibration.stamp()
        self.idle = inputs.idle_reader()
        self.pointer, self.screen = pointer.Pointer(), screen.Screen()
        self.lock, self.shut = None, False  # who says whether the screen is locked, only while a pattern asks, and what Windows says by itself
        self.sensors, self.readings, self.lit = sensors.Sensors(), {}, frozenset()  # lit: the ids of the lights that the hub has
        self.programs = programs.Programs(lambda: ([device for device in self.devices if device.id in self.lit], self.single, self.data, self.readings))
        self.games, self.diary = games.Games(), diary.Diary()
        self.saving = saving.Saving()
        self.store = Store()
        self.data, self.app, self.by = self.store.data, "", ""  # the app whose rule applies, and the profile that comes by itself
        self.switching, self.held, self.deaf = switching.Switching(), None, ""  # held: gives the keys that are down. deaf: why it can't
        self.ready, self.status, self.check = False, "Connecting...", 0
        self.asleep, self.fix, self.notified = False, None, False
        self.resting = set()  # the lights on a battery that are dark, as nobody uses the computer
        self.rules, self.old_rules = None, False  # when the installed system rules were last changed, and whether they are of an older version
        self.ruled = -math.inf  # when that was looked up
        self.focus = self.seen = self.front = None
        self.chosen = self.data["showing"]["at"]
        self.manual = time.time() - self.chosen < 5  # a choice that just started this service
        if self.manual:
            self.switching.choose()
        try:
            self.override = OVERRIDE.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            self.override = ""
        self.arrange(USUAL)

    @staticmethod
    def lighting_options(data, app="", by=""):
        """What the drivers are told while `app` is in front and the profile `by` came by itself."""
        options = data.get("lights", {})
        if sys.platform != "win32":
            return options
        steel = options.get("steelseries", {})
        selected = (looks.find(data, looks.rule_for(data, app).get("look")) or looks.find(data, by)
                    or (None if data["showing"]["off"] else looks.find(data, data["showing"]["look"])))
        # GG can only play its own profile: once the user changes something, the laptop's lights are ours to draw.
        if (steel.get("prefer_gg") is True and selected and selected.get("original") in ("steel", "aurora-all", "msi-aurora")
                and vendor_profiles.unchanged(selected)):
            return {**options, "steelseries": {**steel, "native_profile": True}}
        return options

    def refresh(self, now):
        """Pick up edited looks, a new choice and the app in front."""
        self.hotkeys.set(self.data["app"].get("shortcuts", True))
        self.hotkeys.poll()
        self.programs.switch(self.data["app"].get("programs") is True)
        self.games.switch(self.data["app"].get("games") is True)
        if self.tray:
            self.tray.follow(self.data)
        by, strong = self.come(now)
        if now < self.check and by == self.by:
            return
        self.check = now + .1
        if ipc.receive("again") and self.hub:  # the window was opened, or its user searches
            self.hub.again()
        before = self.data, self.app, self.by
        self.by = by
        if self.store.refresh():
            self.data, showing = self.store.data, self.store.data["showing"]
            if showing["at"] != self.chosen:  # choosing the same look again counts too
                self.chosen, self.manual = showing["at"], True
                self.switching.choose()
                if self.hub:  # it can't say what it shows, so a choice made again is sent to it again
                    self.hub.ask(setup.MOUSE_ID, lambda light: getattr(light, "again", lambda: None)())
                    self.hub.again()
                logging.info("Selected %s", "off" if showing["off"] else showing["look"])
        self.follow()
        self.app = self.front if self.front and self.front != self.override and not strong and looks.rule_for(self.data, self.front) else ""
        if self.by != before[2]:
            logging.info("%s", f"Showing {self.by}, which came by itself" if self.by else "The profile that came by itself goes")
        if self.app != before[1]:
            logging.info("%s", f"Showing the rule for {self.app}" if self.app else "Showing the user's choice again")
        stamp = calibration.stamp()
        if stamp != self.stamp:
            self.measured, self.stamp = calibration.load(), stamp
        if self.data is not before[0] or (self.app, self.by) != before[1:]:
            self.changed_at = now  # so that the change begins at the usual pace
            options = self.lighting_options(self.data, self.app, self.by)
            if options != self.lighting_options(*before) and not (self.hub and self.hub.adopt(options)):
                self.release()  # a new hub with the new options
            self.arrange(self.connected)

    def come(self, now):
        """What switching.py says now. The keys that are down are read only while a profile has a shortcut and this user is at the computer."""
        self.switching.take(self.data)
        if not self.switching.listens() or self.elsewhere:
            self.held, self.deaf = None, ""
        elif not self.held and not self.deaf:
            try:
                self.held = key_reader()
            except RuntimeError as error:
                self.deaf = str(error)
                logging.warning("Shortcuts of profiles are off. %s", error)
        return self.switching.step(self.readings, self.held() if self.held else (), now)

    def note(self, name):
        """What the window left for this service under this name, or None. Not looked for in each step, as that takes a tenth of its time."""
        return ipc.collect(name) if self.opens else None

    def listen(self, now):
        """What the calibration page asks for."""
        text = self.note(calibration.REQUEST)
        if text:
            self.asked = calibration.tried(text), now
        if self.asked[0].get("start"):
            self.hub.ask(self.asked[0]["device"], lambda light: light.start())
            self.asked = {}, -math.inf

    def adjust(self):
        """Pass on what the page of a device asks for about the settings that it keeps itself, {"device": id, "read": true} or {"device", "set", "value"},
        see devices/controls.py. A change only if the user agreed for this device: "lights": {"stores": {"on": [its id]}} in looks.json."""
        text = self.note("adjust")
        try:
            message = json.loads(text) if text else None
        except (ValueError, RecursionError):
            message = None
        id = message.get("device") if isinstance(message, dict) else None
        if isinstance(id, str):
            may = id in chosen(self.data.get("lights", {}), "stores")
            self.hub.ask(id, lambda light: getattr(light, "adjust", lambda *_: None)(message, may))

    def wonder(self):
        """Pass on what the page of an effect asks for, see engine/made.py."""
        text = self.note("wonder")
        try:
            message = json.loads(text) if text else None
        except (ValueError, RecursionError):
            message = None
        if isinstance(message, dict):
            self.engine.ask(message)

    def trying(self, kind, now):
        """What the user tries now for {"device": id, kind: a number}, or {}."""
        return self.asked[0] if kind in self.asked[0] and now - self.asked[1] < TRYING else {}

    def lead(self, id):
        """Seconds that a light is late: as its driver says, and as the user has seen."""
        tried = self.trying("delay", time.monotonic())
        delay = tried["delay"] if tried.get("device") == id else calibration.value(self.measured, id, "delay") or 0
        return (self.hub.lead(id) if self.hub else 0.) + delay / 1000

    def match(self, now):
        """All lights go on and off together while the user compares one with the others. {} if he doesn't, or no longer."""
        return {device.id: bytes((255 if (now + self.lead(device.id.removesuffix(scene.ONE))) % 2 < 1 else 0,)) * 3 * device.rows * device.columns
                for device in outputs(self.devices) if device.id not in self.single} if self.trying("delay", now) else {}

    def keep_step(self, now, lights):
        """Let the engine keep to the clock of a light that runs a rainbow of its own, if it was measured. Returns what the window shows of it."""
        tried = self.trying("red", now)
        for id, light in lights.items():
            clock = light["clock"] and calibration.leading(self.measured, id, light["clock"], tried.get("red") if tried.get("device") == id else None)
            if clock:
                self.engine.follow(now, clock)
                return {"device": id, "name": light["name"], "seconds": clock["round"], "assumed": calibration.assumed(self.measured, id)}
        self.engine.follow(now, None)
        return None

    def follow(self):
        """Keep track of the app in front, and of the one in which the user chose a style by hand."""
        if not self.data["rules"]:
            self.front = self.seen = None
            self.manual = False
            return
        if not self.focus:
            try:
                self.focus = focus.watch()[0]
            except RuntimeError as error:
                logging.warning("App rules are off. %s", error)
                self.focus = lambda: None
        seen, before = self.focus() or "", self.seen
        self.seen = seen
        if self.front is None or seen == before != self.front:  # twice, as nothing is in front between two windows
            self.front = seen
            if seen != self.override:
                self.keep_manual("")
        if self.manual:
            self.manual = False
            self.keep_manual(self.front)

    def keep_manual(self, app):
        """On disk too, so a restarted service does not undo a choice made by hand."""
        if app != self.override:
            self.override = app
            with contextlib.suppress(OSError):
                settings.write(OVERRIDE, app)

    def arrange(self, devices):
        """Where the devices that are switched on stand on the desk: {id: (device, place)}."""
        if devices != self.connected:
            self.connected, self.devices = devices, [scene.pieces(device) for device in devices]
            self.scene.publish({"devices": [asdict(device) for device in self.devices]})
        devices = self.devices
        self.places = desk.places(self.data["desk"], devices)
        self.leads = {device.id: self.lead(device.id) for device in devices}
        if not self.engine and time.monotonic() >= self.retry:
            self.retry = time.monotonic() + 3
            try:
                self.engine, self.trouble = Player(), ""
                self.engine.told = self.idle is not None
            except EngineError as error:
                self.trouble = str(error)
                logging.warning("%s", error)
        if self.engine:
            self.engine.afresh = self.data["change"]["spread"]
            self.engine.arrange(self.data, devices, self.leads, self.app, self.net, self.by)
            self.show_points()

    def show_points(self):
        """Tell the window where every light is for the engine and how fast a wave goes there, whenever that changes."""
        shape = {"devices": self.engine.geometry(), "still": sorted(self.single), "desk": room.desk_at(self.data)}
        if shape != self.shape:
            self.shape, self.turn = shape, time.monotonic()
            self.points.publish({**shape, "turn": self.turn})

    def show_net(self, now):
        """Take in the nodes of the mesh while the window asks for them, and leave them out 3 s after it stopped or crashed."""
        try:
            request = self.mesh.read()
            net = request["on"] if request["on"] in regions.MESH and abs(now - request["stamp"]) < 3 else ""  # it may have asked since this step began
        except (TypeError, KeyError):
            net = ""
        if net != self.net:
            self.net = net
            self.arrange(self.connected)

    def net_facts(self, frames):
        """For the window: which mesh, and base64 of the color of each node in the order of regions.mesh(), or why there is none."""
        colors, (mesh, _, nodes) = frames.pop(scene.NET, b""), self.engine.net
        return {"on": self.net, "apart": self.data.get("mesh", {}).get(self.net, regions.MESH[self.net][0]), "count": len(nodes),
                "colors": b64encode(colors).decode(), **({} if colors else {"why": "own" if mesh else "many"})}

    def connect(self):
        if self.away and time.monotonic() > self.away + sleep.LONGEST:  # that clock stands still in a sleep
            logging.info("Nobody said that the computer woke")
            self.back()
        now = time.monotonic()
        there = self.hub and tuple(self.hub.workers)
        # Until one is found it looks in every step: the light is waited for. A new one at once too, else the window shows it before its name
        if there and self.ready and there == self.there and now < self.looked + LOOK:
            return
        self.looked, self.there = now, there
        if not self.hub:
            with self.door:
                self.hub = Hub(self.lighting_options(self.data, self.app, self.by), **({"resting": True} if self.away else {}))
        self.ready, status, self.fix = self.hub.status()
        if status != self.status:
            self.status = status
            logging.info("%s", status)
            self.notify()
        devices = self.hub.devices or USUAL
        if devices != self.connected or any(abs(self.lead(name) - lead) > NOTICED for name, lead in self.leads.items()):
            self.arrange(devices)

    def renewal(self):
        """Whether what gives access to the lights has a newer version, None while that is not known. Found out on a thread, as it takes longer than a picture may."""
        if time.monotonic() < self.ruled + 1:  # it reads eight files
            return self.old_rules
        self.ruled, stamp = time.monotonic(), setup.installed()
        if stamp != self.rules:
            def ask():
                old = bool(setup.outdated())
                if self.rules == stamp:  # else it was changed meanwhile, and another one asks
                    self.old_rules = old
            self.rules, self.old_rules = stamp, None
            threading.Thread(target=ask, daemon=True).start()
        return self.old_rules

    def notify(self):
        """Without a window open, say once that the lights need setting up."""
        if not self.fix or self.notified or sys.platform == "win32":
            return
        window = ipc.single_instance("Window")
        if window:
            window.close()
            self.notified = True
            setup.notify(f"{self.status}. Open V4 Lighting to fix it.")

    def watch_lock(self, on):
        if on and not self.lock:
            self.lock = screen.Lock().__enter__()
        elif not on and self.lock:
            self.lock.__exit__()
            self.lock = None

    def locked(self):
        return bool(self.shut or self.lock and self.lock.on)

    def release(self):
        self.watch_lock(False)
        self.pointer.close()
        self.screen.close()
        if self.hub:
            self.hub.close()
            self.lit = frozenset()
            self.hub, self.change = None, Change()  # when they are lit again, that starts from the dark
            logging.info("Released the lights")

    def leave(self):
        """The computer is about to sleep or to be switched off. On the thread of sleep.py; when this returns, it does."""
        with self.door:
            self.away, hub = time.monotonic(), self.hub
        if hub:
            hub.rest(True, sleep.WAIT)

    def back(self):
        with self.door:
            self.away, hub = None, self.hub
        if hub:
            hub.rest(False)

    def switched(self, away):
        """Another user took the screen, or this one came back. On the thread of power_windows.py."""
        logging.info("Another user is at the computer" if away else "Back at the computer")
        self.elsewhere = away

    def charge(self):
        """Not on the thread that draws: some computers take their time to say it."""
        while True:
            self.battery = battery.running()
            time.sleep(battery.EVERY)

    def finish(self, frames, now):
        """Dim each device as asked, and darken it where it is switched off on the Desk page. The one to identify blinks, or
        only some lights of it: "id" or "id" and on the next line the number of a light, or of the first and the last as "3-12".
        A light that changes wear out gets one color that depends only on the settings, whatever else goes on."""
        name = self.note("identify")
        if name:
            name, _, self.alone = name.partition("\n")
            self.identified = name, now
        color, found, self.meant = desk.blink(now - self.identified[1]), {}, {}
        for device in outputs(self.devices):
            name = device.id.removesuffix(scene.ONE)
            if name in self.single:
                steady, self.meant[device.id] = self.engine.lasting(device.id) if device.id in self.places else (0, None)
                found[device.id] = bytes(rgb(steady)) * (device.rows * device.columns)
                continue
            level = 0 if self.asleep or name in self.resting else self.engine.shown[name][2] * (looks.on_battery(self.data) if self.battery and name in self.fed else 1)
            found[device.id] = frames[device.id].translate(dimmed(level))
            if name not in self.places or color is not None and name == self.identified[0]:
                found[device.id] = bytes(rgb(color if name == self.identified[0] and color else 0)) * (device.rows * device.columns)
                if self.alone and name == device.id:
                    first, _, last = self.alone.partition("-")
                    some = range(int(first), int(last or first) + 1) if first.isdecimal() and (last or first).isdecimal() else ()
                    lit = {3 * (led.row * device.columns + led.column) + k for i, led in enumerate(device.leds) if i in some for k in range(3)}
                    found[device.id] = bytes(v if i in lit else 0 for i, v in enumerate(found[device.id]))
            elif not self.asleep and name not in self.resting and name in self.engine.meant:
                self.meant[name] = self.engine.meant[name]
        return found

    def step(self):
        now = time.monotonic()
        self.opens = now >= self.opened + POST - .001
        if self.opens:
            self.opened = now
        self.refresh(now)
        if not self.engine:
            self.arrange(self.connected)
        self.saving.step(now, self.idle, self.data, self.battery, self.elsewhere or bool(self.away), self.engine.hand)
        frame = {**self.who(now), "asleep": False, "devices": {}, "lights": {}, "ready": False, "follows": None}
        if not self.engine:
            self.live.publish({**frame, "status": self.trouble, "fix": "compiler"})
            return .05
        shown, happened = not (self.engine.off or self.elsewhere or self.asleep), self.programs.events()
        wanted = (self.engine.followed if shown else set()) | (set() if self.elsewhere or self.data["showing"]["off"] else self.switching.signals())
        self.sensors.want(filter(signals.computer, wanted))
        self.readings = {**self.programs.readings(now), **self.games.readings(now), **{name: signals.reading(name, value, self.sensors.about.get(name)) for name, value in self.sensors.values.items()}}
        frame.update(signals=self.readings, interface=self.programs.trouble, games=self.games.trouble)
        if self.elsewhere:
            self.release()
            self.live.publish({**frame, "status": "Another user is at the computer"})
            return .5
        keys, points = self.presses.take()
        for place in keys:
            self.engine.press(place)
        for point in points:
            self.engine.touch(point)
        for name in happened:
            self.engine.event(name)
        # What each device shows, for the window: {id: [name of the look, mode]}. "rule" is the app it is for.
        frame["shown"] = {name: [look["name"] if look else "", mode] for name, (look, mode, _) in self.engine.shown.items()}
        frame["rule"], frame["by"], frame["deaf"] = self.app, self.by, self.deaf
        request = self.test.read()
        testing = keytest.testing(request, now)
        off, spreads = self.engine.off and not testing, self.data["change"]["spread"]
        if off and not (self.hub and spreads):
            self.release()
            ipc.collect("identify"), ipc.collect(calibration.REQUEST), ipc.collect("adjust"), ipc.collect("wonder")  # nothing lights up now, and later it would come as a surprise
            self.diary.step(now, self.data["app"].get("remember") is True, self.idle() if self.idle else 0., self.engine, self.screen)
            self.live.publish({**frame, "status": "Released"})
            return self.calm()
        self.connect()
        self.show_net(now)
        self.listen(now)
        self.adjust()
        self.wonder()
        sound = self.engine.sources.get("sound")
        if not sound or sound.peak:
            self.heard = now
        playing = bool(sound) and now - self.heard < QUIET  # an effect that hears nothing is no reason to stay lit
        idle = self.left = self.idle() if self.idle else 0.
        limit = self.data["app"]["idle_minutes"] * 60
        self.asleep = bool(limit and not playing and idle > limit and not testing and not self.engine.shows("awake"))
        # For the Devices page. Serial numbers in "devices" are private: never log them.
        lights = self.hub.lights()
        self.lit = frozenset(lights)
        self.fed = {id for id, light in lights.items() if light["fed"]}
        # ponytail: the use of the computer counts, not that of each device, so a mouse that lies there while the user types stays lit
        limit = looks.battery_minutes(self.data) * 60
        self.resting = {id for id, light in lights.items() if light["battery"]} if limit and not playing and idle > limit and not testing else set()
        single = {id for id, light in lights.items() if light["steady"]}  # of now: after "off" the same devices come back to a new hub
        if single != self.single:
            self.single = single
            self.show_points()
        frame.update(asleep=self.asleep, devices=self.hub.facts(), lights=lights, testing=testing)
        self.engine.saver = None if testing else self.saving.layer
        follows = self.keep_step(now, lights)
        self.watch_lock(self.engine.locks)
        self.engine.locked = self.locked()
        frames = self.engine.frames(now, idle, self.readings, self.programs.painted(now), None if self.asleep else lambda: self.pointer.read(now), lambda: self.screen.seen)
        pointed = bool(self.engine.pointed) and not self.asleep
        if not pointed:
            self.pointer.close()
        self.diary.step(now, self.data["app"].get("remember") is True, idle, self.engine, self.screen, frames)
        self.screen.want(self.engine.looking and not self.asleep or self.diary.looks)
        if day := self.engine.day:
            frame["day"] = day
        frame["pointer"], frame["screen"] = self.pointer.trouble, self.screen.trouble
        # The light whose rainbow all others keep to, instead of to the seconds of their look: {"device", "name", "seconds", "assumed"} or None
        frame["follows"] = follows if self.engine.led else None
        net = frames.get(scene.NET)
        frames = self.finish(frames, now)
        if net:
            level = 0 if self.asleep else self.data["app"]["brightness"] / 100
            frames[scene.NET] = net.translate(dimmed(level))
        if not testing:
            shows = {device.id: self.engine.shown[device.id][0]["name"] if device.id in self.places and not off and self.engine.shown[device.id][0] else ""
                     for device in self.devices if device.id in lights and device.id not in self.single}
            if scene.NET in frames:
                shows[scene.NET] = "" if off else self.engine.looks["desk"]["name"]
            if not spreads:  # what the next change starts from, if that goes through the room again
                self.change.shows, self.change.last, self.change.going = shows, dict(frames), {}
        if spreads and not testing:
            # ponytail: a strip whose controller has one color (scene.ONE) changes at once and only its picture spreads; add it if one is used
            frames = self.change.spread(frames, shows, now, self.engine, self.data["change"]["speed"], self.leads)
            for id in self.change.going:  # no effect of its own that comes near the look, but one that the user chose for the light goes on
                if id in self.meant:
                    self.meant[id] = {**self.meant[id], "pattern": ""}
        if self.engine.net and not testing and not off:
            frame["mesh"] = self.net_facts(frames)
        for id, frame_ in self.match(now).items():
            frames[id] = frame_
            self.meant.pop(id, None)
        for device in self.devices if testing else ():
            if device.id == request["device"] and device.id not in self.single:
                frames[device.id] = keytest.frame(request, device)
                self.meant.pop(device.id, None)
        ones = {id.removesuffix(scene.ONE): frames.pop(id) for id in list(frames) if id.endswith(scene.ONE)}
        self.hub.draw({**frames, **ones}, self.meant)
        if not (self.live.watched() or now - self.told >= TOLD or off):
            return self.pace(now, frames, bool(keys or points or sound or pointed and idle < RESTING))
        self.told = now
        frame.update(points=self.turn, touches=[(point, at) for point, at in self.engine.touches if now - at < 10])
        status, fix = self.status, self.fix or getattr(sound, "fix", None)
        if not fix and steelseries_gg.stopped():
            fix, status = "gg", "SteelSeries GG is closed, so the laptop's lights are not drawn"
        old, slow = self.renewal(), bluetooth.hurry()
        if old is not None and (old or slow) and self.ready and not fix:  # last, as all works without it. Both are offered at once, not one after the other
            fix = "renew-link" if old and slow else "renew" if old else "link"
            status = "Your lights work, and " + " and ".join([
                *["there is a newer version of the rule that gives access to the lights"] * old, *["moving patterns could run smoother on your Bluetooth lights"] * slow])
        # "colors" has every device of the "scene" message, light by light.
        frame.update(ready=self.ready, status=status, why=self.hub.dark(), info=" ".join(filter(None, (s.info for s in self.engine.sources.values()))),
                     colors={id: b64encode(colors).decode() for id, colors in frames.items()}, fix=fix)
        if sound:
            frame.update(bands=[round(float(v), 3) for v in sound.bands], peak=sound.peak, hears=sound.open)
        if self.hotkeys.taken:
            frame["shortcuts_taken"] = self.hotkeys.taken
        if not self.idle:
            frame["no_idle"] = inputs.NO_IDLE
        self.live.publish(frame)
        if off and self.change.over(now):
            self.release()
            return .05
        return self.pace(now, frames, bool(keys or points or sound or pointed and idle < RESTING))

    def pace(self, now, frames, awake):
        """Seconds until the next step. A picture that stands still is drawn more seldom, which saves power; a press or a change
        is still answered in a twentieth of a second."""
        if awake or frames != self.shown_last:
            self.shown_last, self.changed_at = frames, now
        still = now - self.changed_at
        return self.calm() if still > CALM else max(.05, 1 / self.hub.fps) if still > STILL else 1 / self.hub.fps

    def calm(self):
        """Seconds until the next step when nothing moves. What is looked at in each step, and news() does not see, needs the usual pace."""
        return .05 if self.live.watched() or self.held or self.programs.over or self.games.over else REST

    def news(self):
        """Something that is another one as soon as a step has something to do: a note or an edited file, a key, a window, another picture on the screen."""
        def changed(path):
            try:
                return os.stat(path).st_mtime_ns
            except OSError:
                return 0
        keys = self.engine and self.engine.sources.get("keys")
        return changed(ipc.RUNTIME), self.saving.live.memory[:48], changed(self.store.path), bool(keys and keys.pressed), self.live.watched(), self.screen.seen and self.screen.seen.number, self.locked()

    def rest(self, seconds, before):
        """Wait, but no longer than until there is other news than `before`, or somebody comes back to the computer. It looks 20 times a second,
        which costs next to nothing."""
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            time.sleep(min(.05, left))
            if self.news() != before or self.left > RESTING and self.idle and self.idle() < self.left:
                self.check, self.opened = 0., -math.inf  # the next step looks at it, however short ago that was done
                return

    def who(self, now):
        """What every frame says about the service that made it, also to a window of another version or copy."""
        return {"stamp": now, "code": self.code, "folder": str(settings.FOLDER), "release": ipc.RELEASE}

    def display_ended(self):
        """From whichever thread noticed, and the process ends after this. The hub stays, closed, so that no new one opens the lights meanwhile."""
        logging.info("The display ended")
        if self.hub:
            self.hub.close()

    def run(self):
        self.kept = inputs.before_display_ends(self.display_ended)
        threading.Thread(target=give_back, daemon=True).start()
        if sleep.ours():
            sleep.watch(self.leave, self.back)
        if sleep.ours() or sys.platform == "win32" and not ipc.INSTANCE:  # a check does not listen to the real computer
            power_windows.watch(self.leave, self.back, self.switched, lambda: ENDED.append(True), lambda on: setattr(self, "shut", on))
            threading.Thread(target=self.charge, daemon=True).start()
        if not ipc.INSTANCE:  # a check shows no icon on the real desktop
            self.tray = tray.Tray()
            self.tray.follow(self.data)  # before the first step, which may take long while the engine is built
        try:
            self.loop()
        finally:
            with contextlib.suppress(OSError):
                ipc.send("ending")  # see turn()
            if self.tray:
                self.tray.close()
            if self.engine:
                self.engine.close()
            self.release()

    def loop(self):
        """Step until the service is asked to end. A step that fails is logged and tried again: a fault in one device or file
        must not leave all lights off. A step that never ends is ended by the watchdog, and keeper.py starts the service anew."""
        failures, said, watched, dump = 0, "", 0., None
        with contextlib.suppress(OSError):
            dump = open(settings.data() / "service-errors.log", "a", encoding="utf-8")
        try:
            while (why := ipc.collect("quit")) is None and not ENDED:
                start = time.monotonic()
                news = self.news() if start > self.changed_at + STILL else None  # before the step, so that nothing that comes during it waits
                try:
                    pause = self.step()
                    failures = 0
                except Exception as error:
                    failures += 1
                    pause = min(.1 * 2 ** min(failures, 9), 10)
                    if repr(error) != said:
                        said = repr(error)
                        logging.exception("A step of the lights failed. Trying again")
                    if failures >= FAILING:
                        self.recover(error)
                        failures = 0
                        pause = 5
                if dump and self.ready and start - watched > HANGING / 6:  # not before: the first start may have to build the engine
                    watched = start
                    faulthandler.dump_traceback_later(HANGING, exit=True, file=dump)
                pause = max(.001, pause - (time.monotonic() - start))
                self.rest(pause, news) if not failures and .05 < pause <= REST else time.sleep(pause)  # after a fault it waits in full
            logging.info("Asked to end: %s", why or ("by the system" if ENDED else "no reason given"))
        finally:
            faulthandler.cancel_dump_traceback_later()
            if dump:
                dump.close()

    def recover(self, error):
        """Open everything anew after a fault that stays, and tell the window."""
        with contextlib.suppress(Exception):
            self.release()
        self.hub = None
        with contextlib.suppress(Exception):
            if self.engine:
                self.engine.close()
        self.engine, self.connected = None, None
        with contextlib.suppress(Exception):
            self.arrange(USUAL)
        with contextlib.suppress(Exception):
            self.live.publish({**self.who(time.monotonic()), "asleep": False, "devices": {}, "lights": {}, "ready": False, "follows": None,
                               "status": f"The lights stopped with an error and are started again: {error!r}"[:200]})


def alone():
    """The lock that a user has once, whatever the runtime folder is, or None while another service of his holds it. The one in the runtime folder is not
    enough: that folder can be emptied under a running service, and a start by cron, su or ssh can have another one."""
    try:
        lock = ipc.single_instance("Service", secrets.folder())
        if lock and not ipc.WINDOWS:
            lock.truncate(0)
            lock.write(str(ipc.RUNTIME))
            lock.flush()
        return lock
    except OSError:
        return True  # a home that can't be written, or has no locks, is no reason to stay dark


def ask_other():
    """Ask the service that holds alone() to end, in the runtime folder that it listens to."""
    with contextlib.suppress(OSError, ValueError):
        place = Path((secrets.folder() / "Service.lock").read_text(encoding="utf-8"))
        if place.is_absolute():
            place.mkdir(mode=0o700, exist_ok=True)
            (place / "quit").touch()


def turn(mine):
    """The locks that the one running service holds, or None if one with the same files goes on, or one of another copy of the app that is not
    older than this one: the window then says so and the user chooses. Any other goes on with its old code: it is asked to end and gives its
    lights back first. Only once, so two copies of the app never keep taking turns.
    One that is about to end keeps the lock until its lights are let go, which takes seconds: this one waits for it, whatever its files are."""
    live, begin, lock = ipc.Live(), time.monotonic(), None
    for wait in range(300):
        ending = any((ipc.RUNTIME / name).exists() for name in ("quit", "ending"))
        lock = lock or ipc.single_instance("Controller")
        if lock:
            whole = alone()
            if whole:
                ipc.receive("ending")
                return lock, whole
            if wait == 5:  # not at once, as below
                ask_other()
            time.sleep(.1)
            continue
        other = live.read() or {}
        same = other.get("code") == mine
        another = not same and other.get("folder") not in (None, str(settings.FOLDER)) and other.get("release", 0) >= ipc.RELEASE
        if another and not ending:
            return None
        if same and (not ending or time.monotonic() > begin + ENDING):
            return None
        if wait == 5 and not same:  # not at once: one that starts at this moment has yet to say what it is
            ipc.send("quit", "a service with other files, as after an update, takes over")
        time.sleep(.1)


def run():
    keeper.log_to(settings.data())  # first, so whatever fails from here on is written down
    sys.excepthook = lambda kind, error, trace: logging.critical("The lighting service failed", exc_info=(kind, error, trace))
    threading.excepthook = lambda said: logging.error("A part of the lighting service failed", exc_info=(said.exc_type, said.exc_value, said.exc_traceback))
    if ipc.elevated():
        logging.error("Not started: V4 Lighting was opened as administrator. Open it normally.")
        return
    mine = ipc.code()
    lock = turn(mine)
    if not lock:
        return
    ipc.Live().publish({"stamp": 0, "code": mine, "folder": str(settings.FOLDER), "release": ipc.RELEASE})  # the first picture can take a minute, if the engine has to be built
    ipc.receive("quit")  # one from before. From now on it counts, also while the first start still builds the engine

    def end(*_):  # so logging out still releases the lights
        ENDED.append(True)
        sys.exit()  # Python drops this one if it is just in a __del__, and then the loop sees the note
    signal.signal(signal.SIGTERM, end)
    logging.info("Service started")
    former.end()  # before our drivers look for their devices
    try:
        Service(mine).run()
    except KeyboardInterrupt:
        pass
    except Exception:
        logging.exception("Service stopped")
        raise
    logging.info("Service ended")
