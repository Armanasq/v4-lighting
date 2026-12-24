"""The lighting service: one background process that renders and owns the devices."""
import logging
import signal
import sys
import time
from logging.handlers import RotatingFileHandler

from ..core import ipc, settings
from ..devices.hub import Hub
from ..engine import inputs
from ..engine.effects import Engine
from ..system import setup

RAZER_GRIDS = (8, 23), (6, 22)  # frames in which every key has the row and column of core/layout.py


def spread(device, grid, pad):
    """The frame of one device. ponytail: goes when the engine draws desk positions, as then every light has its own."""
    if device.kind != "keyboard":
        return bytes(pad) * (device.rows * device.columns)
    if (device.rows, device.columns) in RAZER_GRIDS:
        return b"".join(bytes(color) for row in grid[:device.rows] for color in row[:device.columns])
    frame = bytearray(device.rows * device.columns * 3)
    for led in device.leds:  # the color at the same place of a Razer keyboard
        x, y = led.points[0]
        at = 3 * (led.row * device.columns + led.column)
        frame[at:at + 3] = bytes(grid[min(5, int(6 * y / device.height))][min(21, int(22 * x / device.width))])
    return bytes(frame)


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
        self.hub, self.ready, self.status, self.check = None, False, "Connecting...", 0
        self.asleep, self.fix, self.notified = False, None, False

    def refresh(self, now):
        """Pick up a new selection or edited settings."""
        self.hotkeys.poll()
        if now < self.check:
            return
        self.check = now + .1
        style = settings.selected()
        if style != self.style:
            logging.info("Selected %s", style)
            self.style = style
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

    def connect(self):
        if not self.hub:
            self.hub = Hub(self.data.get("lights"))  # {backend: options}, such as the address of OpenRGB
        self.ready, status, self.fix = self.hub.status()
        if status != self.status:
            self.status = status
            logging.info("%s", status)
            self.notify()
        size = next(((d.rows, d.columns) for d in self.hub.devices if (d.rows, d.columns) in RAZER_GRIDS), None)
        if size and size != (self.engine.rows, self.engine.columns):
            self.engine.resize(*size)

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

    def step(self):
        now = time.monotonic()
        self.refresh(now)
        self.engine.select(self.style, now)
        for place in self.presses.take()[0]:
            self.engine.press(place)
        frame = {"style": self.style, "stamp": now, "asleep": self.asleep}
        if self.style == "off":
            self.release()
            self.live.publish({**frame, "ready": False, "status": "Released", "devices": {}, "lights": {}})
            return .05
        self.connect()
        devices = self.hub.devices
        # facts and lights are for the Devices page. Serial numbers in them are private: never log them.
        frame.update(devices=self.hub.facts(), lights=self.hub.lights())
        grid, pad = self.engine.frame(self.data, now, max((self.hub.lead(d.id) for d in devices if d.kind != "keyboard"), default=0.))
        level = 0 if self.asleep else self.data["app"]["brightness"] / 100
        if level != 1:
            grid = [[tuple(round(v * level) for v in color) for color in row] for row in grid]
            pad = tuple(round(v * level) for v in pad)
        self.hub.draw({device.id: spread(device, grid, pad) for device in devices})
        source = self.engine.source
        frame.update(ready=self.ready, status=self.status, pad=pad, info=source.info if source else "",
                     keys=[[r << 16 | g << 8 | b for r, g, b in row[:22]] for row in grid[:6]])
        if self.style == "music":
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
