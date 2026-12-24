"""The lighting service: one background process that renders and owns the devices."""
import contextlib
import logging
import math
import signal
import sys
import time
from base64 import b64encode
from dataclasses import asdict
from logging.handlers import RotatingFileHandler

from ..core import desk, ipc, scene, settings
from ..core.color import rgb
from ..devices.hub import Hub
from ..engine import inputs, keytest
from ..engine.effects import RAZER_GRIDS, Engine, spread
from ..engine.native import EngineError
from ..engine.player import Player
from ..system import focus, setup

OVERRIDE = ipc.RUNTIME / "override"
USUAL = [scene.BLACKWIDOW_V4, scene.GOLIATHUS]  # shown while no light is connected


class Hotkeys:
    """Global shortcuts. On Linux, GNOME runs `v4lighting.py --select` instead."""
    def __init__(self):
        self.user = None
        if sys.platform != "win32":
            return
        import ctypes
        import ctypes.wintypes
        self.user, self.message, self.byref = ctypes.windll.user32, ctypes.wintypes.MSG(), ctypes.byref
        self.actions = {number: (7, 48 + number, style) for style, (number, *_) in settings.STYLES.items()}
        self.actions.update({0: (7, 48, "off"), 8: (2, 0x5D, "next")})
        for number, (modifiers, key, style) in self.actions.items():
            if not self.user.RegisterHotKey(None, 100 + number, modifiers | 0x4000, key):
                logging.error("The shortcut for %s is used by another app", style)

    def poll(self):
        while self.user and self.user.PeekMessageW(self.byref(self.message), None, 0, 0, 1):
            if self.message.message == 0x312:
                settings.select(self.actions[self.message.wParam - 100][2])


def effects():
    try:
        return Player()
    except EngineError as error:
        logging.warning("Effects can't cross from device to device: %s", error)
        return Engine()


class Service:
    def __init__(self):
        self.live, self.engine, self.hotkeys = ipc.Live(), effects(), Hotkeys()
        self.scene = ipc.Live("scene")  # the connected devices with all their lights, for the window
        self.hub, self.devices = None, None
        self.presses = ipc.Presses()
        self.test = ipc.Live("test")  # what the key tester page wants to see
        self.identified = "", -math.inf  # a device id and when it was asked to blink
        self.idle = inputs.idle_reader()
        self.data, _ = settings.load()
        self.arrange(USUAL)
        self.style, self.stamp = settings.selected(), None
        self.ready, self.status, self.check = False, "Connecting...", 0
        self.asleep, self.fix, self.notified = False, None, False
        self.focus = self.seen = self.front = self.target = None
        self.look = self.style, self.data
        self.chosen = settings.stamp(settings.SELECTION)
        self.manual = time.time() - (self.chosen or 0) / 1e9 < 5  # a choice that just started this service
        try:
            self.override = OVERRIDE.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            self.override = ""

    def refresh(self, now):
        """Pick up a new selection or edited settings."""
        self.hotkeys.poll()
        if now < self.check:
            return
        self.check = now + .1
        style, chosen = settings.selected(), settings.stamp(settings.SELECTION)
        if chosen != self.chosen or style != self.style:  # choosing the same style again counts too
            self.chosen, self.manual = chosen, True
        if style != self.style:
            logging.info("Selected %s", style)
            self.style = style
        try:
            stamp = settings.stamp()
            if stamp != self.stamp:
                self.stamp = stamp
                before = self.data["lights"]
                self.data, problems = settings.read()
                if self.data["lights"] != before:
                    self.release()  # the hub starts again with the new options
                self.arrange(self.devices)
                if problems:
                    logging.warning("Ignored invalid settings: %s", ", ".join(problems))
        except (OSError, ValueError) as error:
            logging.warning("Kept the previous settings: %s", error)
        self.follow()
        self.look = self.decide()
        limit = self.data["app"]["idle_minutes"] * 60
        self.asleep = bool(limit and self.idle and self.look[0] != "music" and self.idle() > limit)

    def follow(self):
        """Keep track of the app in front, and of the one in which the user chose a style by hand."""
        if not self.data["apps"]:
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

    def decide(self):
        """The style and settings to draw: those of the rule for the app in front, or the user's own."""
        target = None
        if self.front and self.front != self.override:
            target = next((t for app, t in self.data["apps"].items() if app.casefold() == self.front.casefold()), None)
        found = settings.profile(self.data, target) if target else None
        if not found and target not in settings.STYLES:
            target = None
        if target != self.target:
            self.target = target
            logging.info("Showing %s", f"{target} for {self.front}" if target else f"{self.style} again")
        if found:
            return found["style"], {**self.data, found["style"]: found["settings"]}
        return target or self.style, self.data

    def arrange(self, devices):
        """Where the devices that are switched on stand on the desk: {id: (device, place)}."""
        if devices != self.devices:
            self.devices = devices
            self.scene.publish({"devices": [asdict(device) for device in devices]})
        self.places = desk.places(self.data["desk"], devices)
        self.leads = {device.id: self.hub.lead(device.id) if self.hub else 0. for device in devices}
        self.engine.arrange(self.data, devices, self.leads)

    def connect(self):
        if not self.hub:
            self.hub = Hub(self.data["lights"])
        self.ready, status, self.fix = self.hub.status()
        if status != self.status:
            self.status = status
            logging.info("%s", status)
            self.notify()
        devices = self.hub.devices or USUAL
        if devices != self.devices or any(self.hub.lead(name) != lead for name, lead in self.leads.items()):
            self.arrange(devices)

    def notify(self):
        """Without a window open, say once that the lights need setting up."""
        if not self.fix or self.notified or sys.platform == "win32":
            return
        window = ipc.single_instance("Window")
        if window:
            window.close()
            self.notified = True
            setup.notify(f"{self.status}. Open V4 Lighting to fix it.")

    def release(self):
        if self.hub:
            self.hub.close()
            self.hub = None
            logging.info("Released the lights")

    def finish(self, frames, now, testing):
        """Dim each device as asked, and darken it where it is switched off on the Desk page. The one to identify blinks."""
        name = ipc.collect("identify")
        if name:
            self.identified = name, now
        color, found = desk.blink(now - self.identified[1]), {}
        level = 1 if testing else 0 if self.asleep else self.data["app"]["brightness"] / 100
        for device in self.devices:
            own = 1 if testing else self.data["devices"].get(device.id, settings.DEVICE)["brightness"] / 100
            found[device.id] = frames[device.id].translate(bytes(round(v * level * own) for v in range(256)))
            if not testing and (device.id not in self.places or color is not None and device.id == self.identified[0]):
                found[device.id] = bytes(rgb(color if device.id == self.identified[0] and color else 0)) * (device.rows * device.columns)
        return found

    def step(self):
        now = time.monotonic()
        self.refresh(now)
        style, data = self.look
        self.engine.select(style, now)
        keys, points = self.presses.take()
        for place in keys:
            self.engine.press(place)
        for point in points:
            self.engine.touch(point)
        frame = {"style": style, "stamp": now, "asleep": self.asleep, "devices": {}, "lights": {}}
        if self.target:
            frame["rule"] = [self.front, self.target]
        request = self.test.read()
        testing = keytest.testing(request, now)
        if style == "off" and not testing:
            self.release()
            self.live.publish({**frame, "ready": False, "status": "Released"})
            return .05
        self.connect()
        # For the Devices page. Serial numbers in "devices" are private: never log them.
        frame.update(devices=self.hub.facts(), lights=self.hub.lights())
        if testing:  # full brightness, whatever the settings say
            grid, pad = keytest.led_frame(request, now, 8, 23)
            frames = {device.id: spread(device, grid, pad) for device in self.devices}
            frame.update(style="test", asleep=False)
        else:
            frames = self.engine.frames(data, now)
        frames = self.finish(frames, now, testing)
        self.hub.draw(frames)
        source = self.engine.source
        # "colors" has every device of the "scene" message, light by light. "keys" and "pad" are the first of each kind.
        frame.update(ready=self.ready, status=self.status, info=source.info if source else "",
                     colors={id: b64encode(colors).decode() for id, colors in frames.items()})
        grid, pad = [[(0, 0, 0)] * 22] * 7, (0, 0, 0)
        for device in reversed(self.devices):
            colors = frames[device.id]
            if (device.rows, device.columns) in RAZER_GRIDS:  # with the light bars in the seventh row
                grid = [[tuple(colors[3 * (r * device.columns + c):][:3]) or (0, 0, 0) for c in range(22)] for r in range(7)]
            elif device.kind == "mousepad":
                pad = tuple(colors[:3])
        frame.update(pad=pad, keys=[[r << 16 | g << 8 | b for r, g, b in row[:22]] for row in grid])
        if style == "music" and not testing:
            frame.update(bands=[round(float(v), 3) for v in source.bands], peak=source.peak)
        frame["fix"] = self.fix or getattr(source, "fix", None)
        self.live.publish(frame)
        return 1 / self.hub.fps

    def run(self):
        ipc.receive("quit")
        try:
            while not ipc.receive("quit"):
                start = time.monotonic()
                time.sleep(max(.001, self.step() - (time.monotonic() - start)))
        finally:
            self.engine.select(None)
            self.release()


def run():
    lock = ipc.single_instance("Controller")
    if not lock:
        return
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=[
        RotatingFileHandler(settings.FOLDER / "status.log", maxBytes=100000, backupCount=1, encoding="utf-8")])
    signal.signal(signal.SIGTERM, lambda *_: sys.exit())  # so logging out still releases the lights
    logging.info("Service started")
    try:
        Service().run()
    except KeyboardInterrupt:
        pass
    except Exception:
        logging.exception("Service stopped")
        raise
    logging.info("Service ended")
