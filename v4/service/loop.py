"""The lighting service: one background process that renders and owns the devices."""
import contextlib
import logging
import signal
import sys
import time
from logging.handlers import RotatingFileHandler

from ..core import ipc, settings
from ..devices.outputs import NotReady, connect
from ..engine import inputs
from ..engine.effects import Engine
from ..system import focus, setup

RETRY = 3  # seconds between attempts to reach the lights
OVERRIDE = ipc.RUNTIME / "override"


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


class Service:
    def __init__(self):
        self.live, self.engine, self.hotkeys = ipc.Live(), Engine(), Hotkeys()
        self.presses = ipc.Presses()
        self.idle = inputs.idle_reader()
        self.data, _ = settings.load()
        self.style, self.stamp = settings.selected(), None
        self.output, self.status, self.retry, self.check = None, "Connecting...", 0, 0
        self.asleep, self.fix, self.notified = False, None, False
        self.focus = self.seen = self.front = self.target = None
        self.look = self.style, self.data
        self.chosen = settings.stamp(settings.SELECTION)
        self.manual = time.time() - (self.chosen or 0) / 1e9 < 5  # a choice that just started this service
        try:
            self.override = OVERRIDE.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            self.override = ""
        self.devices = {}  # what the devices say about themselves; private, never logged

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
                self.data, problems = settings.read()
                if problems:
                    logging.warning("Ignored invalid settings: %s", ", ".join(problems))
        except (OSError, ValueError) as error:
            logging.warning("Kept the previous settings: %s", error)
        self.follow()
        before, self.look = self.look[0], self.decide()
        if self.look[0] != before:
            self.retry = 0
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

    def connect(self, now):
        if self.output or now < self.retry:
            return
        self.retry = now + RETRY
        try:
            self.output = connect()
            self.devices = self.output.identity()
        except Exception as error:
            status = str(error) if isinstance(error, NotReady) else "The lights did not respond"
            if status != self.status:
                logging.warning("%s (%r)", status, error)
            self.status, self.fix = status, getattr(error, "fix", None)
            self.notify()
            return
        self.status, self.fix = self.output.name, None
        self.engine.resize(self.output.rows, self.output.columns)
        logging.info("Connected to %s, %dx%d", self.status, self.output.rows, self.output.columns)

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
        if self.output:
            self.output.close()
            self.output = None
            logging.info("Released the lights")

    def draw(self, grid, pad):
        if not self.output:
            return
        try:
            self.output.draw(grid, pad)
        except Exception as error:
            logging.warning("Lost the lights, reconnecting: %r", error)
            self.release()
            self.status = "Reconnecting..."
            self.retry = time.monotonic() + RETRY

    def step(self):
        now = time.monotonic()
        self.refresh(now)
        style, data = self.look
        self.engine.select(style, now)
        for place in self.presses.take()[0]:
            self.engine.press(place)
        frame = {"style": style, "stamp": now, "asleep": self.asleep, "devices": self.devices}
        if self.target:
            frame["rule"] = [self.front, self.target]
        if style == "off":
            self.release()
            self.live.publish({**frame, "ready": False, "status": "Released"})
            return .05
        self.connect(now)
        grid, pad = self.engine.frame(data, now, self.output.lead if self.output else 0)
        level = 0 if self.asleep else self.data["app"]["brightness"] / 100
        if level != 1:
            grid = [[tuple(round(v * level) for v in color) for color in row] for row in grid]
            pad = tuple(round(v * level) for v in pad)
        self.draw(grid, pad)
        source = self.engine.source
        frame.update(ready=bool(self.output), status=self.status, pad=pad, info=source.info if source else "",
                     keys=[[r << 16 | g << 8 | b for r, g, b in row[:22]] for row in grid[:6]])
        if style == "music":
            frame.update(bands=[round(float(v), 3) for v in source.bands], peak=source.peak)
        frame["fix"] = self.fix or getattr(source, "fix", None)
        self.live.publish(frame)
        return 1 / (self.output.fps if self.output else 30)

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
