"""Every Razer device that OpenRazer reports, through its service. Used only where OpenRazer is already installed.

A device with a frame ("matrix") is drawn freely. One without it, such as a DeathAdder Chroma, has only named lights,
and OpenRazer's driver stores each of their colors in the mouse's memory (VARSTORE in razermouse_driver.c). That memory
wears out, so those lights get a color only after it has stood still, and never an animation. A frame is not stored, but the built-in
effect that hands a device with a frame back is (VARSTORE in the drivers of nearly all), so that is counted, see ../wear.py.
"""
import logging
import threading
import time

from ...core.scene import BLACKWIDOW_V4, GOLIATHUS, Device, Led
from .. import base, shapes, wear
from ..base import PROGRAM, Light
from .razer import device_rows

KINDS = {"keyboard": "keyboard", "mouse": "mouse", "mousemat": "mousepad", "headset": "headset", "keypad": "keypad"}
OWN = {device.id: device for device in (BLACKWIDOW_V4, GOLIATHUS)}
ZONES = ("logo", "scroll_wheel", "left", "right", "backlight")
STILL, STORE_GAP = 2, 10  # seconds a color must stand still, and between two that are stored
AGAIN = 1  # seconds until an unchanged frame is sent again, in case Fn keys changed the effect
_lock = threading.RLock()  # the service answers one call at a time anyway
_manager, _synced, _open = None, False, 0
_ids = {}  # see base.keep_ids(). Serial numbers are private: never log them
_nothing = None  # the service, its devices and those that other drivers have, when there was nothing for this one


class Failed(OSError):
    pass


def _call(function, *arguments):
    from dbus import DBusException
    try:
        with _lock:
            return function(*arguments)
    except DBusException as error:
        raise Failed(f"OpenRazer: {error.get_dbus_name()}") from None


class MatrixLight(Light):
    feed, fps = "maker", 30
    proof = PROGRAM  # OpenRazer's own service, with simulated devices

    def __init__(self, razer, id):
        self.razer, self.matrix = razer, razer.fx.advanced
        size, kind = (self.matrix.rows, self.matrix.cols), KINDS.get(str(razer.type), "other")
        own = OWN.get(id)
        self.device = own if own and (own.rows, own.columns) == size else shapes.matrix(id, str(razer.name), kind, *size)
        self.map = "published" if self.device is own else "assumed"
        self.shown, self.sent = None, 0.
        self._facts = {"firmware": str(razer.firmware_version), "serial": str(razer.serial)}

    def facts(self):
        return self._facts

    def draw(self, frame):
        now = time.monotonic()
        if frame == self.shown and now - self.sent < AGAIN:
            return
        self.shown, self.sent = frame, now
        if self.device is BLACKWIDOW_V4:
            frame = device_rows(frame)
        columns = self.device.columns
        for i in range(len(frame) // 3):
            self.matrix.matrix[divmod(i, columns)] = tuple(frame[3 * i:3 * i + 3])
        _call(self.matrix.draw)

    def release(self):
        """Hand the device back with a built-in effect, so it doesn't freeze on the last frame. Dark, once its changes of a day are used up."""
        try:
            log = f"changes-{self.device.id.replace(':', '-')}.json"
            if len(wear.changes(log)) >= wear.MOST:
                logging.info("%s stays dark: OpenRazer would store the effect that hands it back, and its changes of today are used up", self.device.name)
                return self.draw(bytes(self.device.rows * self.device.columns * 3))
            wear.changes(log, 1)
            fx = self.razer.fx
            for light in [fx] if fx.has("spectrum") else [getattr(fx.misc, zone) for zone in ZONES]:
                if light and getattr(light, "spectrum", None):
                    try:
                        _call(light.spectrum)
                    except NotImplementedError:
                        pass  # this light has no such effect
        except OSError:
            pass  # the service is already gone
        finally:
            _release_sync()


class StoredLight(Light):
    """Named lights without a frame. See the top of this file."""
    feed, one_color = "maker", True
    fps = 2
    proof = PROGRAM
    state = "Shows only colors that stand still: the device stores each one"

    def __init__(self, razer, id):
        fx = razer.fx
        zones = [zone for zone in ZONES if fx.has(("scroll" if zone == "scroll_wheel" else zone) + "_static")]
        self.setters = [getattr(fx.misc, zone).static for zone in zones] or [fx.static]
        kind = KINDS.get(str(razer.type), "other")
        width, height = shapes.BODIES[kind]
        spots = [shapes.spot(zone) for zone in zones or [""]]
        self.device = Device(id, str(razer.name), kind, width, height, 1, len(spots),
                             tuple(Led(0, i, ((x * width, y * height),)) for i, (x, y) in enumerate(spots)))
        self.razer, self.asked = razer, 0.
        self.worn = wear.Still(f"changes-{id.replace(':', '-')}.json")
        self.last, self.since, self.stored, self.wrote = None, 0., None, -STORE_GAP
        self._facts = {"firmware": str(razer.firmware_version), "serial": str(razer.serial)}

    def facts(self):
        return self._facts

    def draw(self, frame):
        now = time.monotonic()
        if frame != self.last:
            self.last, self.since = frame, now
        if now - self.asked >= AGAIN:  # nothing else would notice that it was unplugged
            self.asked = now
            _call(self.razer._dbus_interfaces["device"].getVidPid)
        if frame == self.stored or now - self.since < STILL or now - self.wrote < STORE_GAP:
            return
        why = self.worn.used()
        self.state = why or StoredLight.state
        if why:
            return
        self.worn.goes()  # not through Light.give(), as only draw() notices that it was unplugged
        for i, static in enumerate(self.setters):
            if self.stored is None or self.stored[3 * i:3 * i + 3] != frame[3 * i:3 * i + 3]:
                _call(static, *frame[3 * i:3 * i + 3])
        self.stored, self.wrote = frame, now

    def release(self):
        _release_sync()


def _release_sync():
    global _open, _synced
    _open -= 1
    if _open <= 0 and _synced:
        try:
            _call(setattr, _manager, "sync_effects", True)
        except OSError:
            return  # tried again when the service is back and released next time
        _synced = False


def find(known, options):
    global _manager, _synced, _open, _nothing
    try:
        import dbus
        from openrazer.client import DaemonNotFound, DeviceManager
    except ImportError:
        return []
    try:
        with _lock:
            bus = dbus.SessionBus()
            # Asking for the service would start it. Do that only if nothing else is lit, as it takes over the devices.
            if known and not bus.name_has_owner("org.razer"):
                return []
            serials = dbus.Interface(bus.get_object("org.razer", "/org/razer"), "razer.devices").getDevices()
            now = bus.get_name_owner("org.razer"), [str(s) for s in serials], set(known)
            if now == _nothing:  # each DeviceManager asks every device for its firmware and more, between the colors that others send it
                return []
            if _manager is None or [d.serial for d in _manager.devices] != [str(s) for s in serials] or not _open:
                _manager = DeviceManager()
            lights, there = [], {(f"{int(razer._vid):04x}:{int(razer._pid):04x}", str(razer.serial)): razer for razer in _manager.devices}
            base.keep_ids(_ids, {one: one[0] for one in there})
            for one, razer in there.items():
                id = _ids[one]
                if id in known:
                    continue
                if razer.fx.advanced:
                    lights.append(MatrixLight(razer, id))
                elif razer.fx.has("static") or any(razer.fx.has(zone + "_static") for zone in ("logo", "scroll", "backlight")):
                    lights.append(StoredLight(razer, id))
            if lights and _manager.sync_effects:  # with this on, OpenRazer copies each effect to the other devices
                _synced, _manager.sync_effects = True, False
            _open += len(lights)
            _nothing = None if lights else now
            return lights
    except (DaemonNotFound, dbus.DBusException):
        _manager = None
        return []
