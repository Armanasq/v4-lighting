"""The lighting service: one background process that renders and owns the devices."""
import logging
import signal
import sys
import time
from logging.handlers import RotatingFileHandler

from ..core import ipc, settings
from ..devices.outputs import NotReady, connect
from ..engine import inputs
from ..engine.effects import Engine
from ..system import setup

RETRY = 3  # seconds between attempts to reach the lights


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
        self.devices = {}  # what the devices say about themselves; private, never logged

    def refresh(self, now):
        """Pick up a new selection or edited settings."""
        self.hotkeys.poll()
        if now < self.check:
            return
        self.check = now + .1
        style = settings.selected()
        if style != self.style:
            logging.info("Selected %s", style)
            self.style, self.retry = style, 0
        try:
            stamp = settings.CONFIG.stat().st_mtime_ns
            if stamp != self.stamp:
                self.stamp = stamp
                self.data, problems = settings.read()
                if problems:
                    logging.warning("Ignored invalid settings: %s", ", ".join(problems))
        except (OSError, ValueError) as error:
            logging.warning("Kept the previous settings: %s", error)
        limit = self.data["app"]["idle_minutes"] * 60
        self.asleep = bool(limit and self.idle and self.style != "music" and self.idle() > limit)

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
        self.engine.select(self.style, now)
        for place in self.presses.take()[0]:
            self.engine.press(place)
        frame = {"style": self.style, "stamp": now, "asleep": self.asleep, "devices": self.devices}
        if self.style == "off":
            self.release()
            self.live.publish({**frame, "ready": False, "status": "Released"})
            return .05
        self.connect(now)
        grid, pad = self.engine.frame(self.data, now, self.output.lead if self.output else 0)
        level = 0 if self.asleep else self.data["app"]["brightness"] / 100
        if level != 1:
            grid = [[tuple(round(v * level) for v in color) for color in row] for row in grid]
            pad = tuple(round(v * level) for v in pad)
        self.draw(grid, pad)
        source = self.engine.source
        frame.update(ready=bool(self.output), status=self.status, pad=pad, info=source.info if source else "",
                     keys=[[r << 16 | g << 8 | b for r, g, b in row[:22]] for row in grid[:6]])
        if self.style == "music":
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
