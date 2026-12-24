"""The app's own driver (native/v4hid.c), straight to Razer devices. Needs no other software.

The BlackWidow V4 and Goliathus were tried on real ones. The others come from OpenRazer's source (see
tests/support/make_razer.py), get only colors, and stay dark until the user asks for them (untried.py). Where OpenRazer has such a device, it keeps it: see setup.light_nodes().
The driver checks each device and every byte it sends, with a list of its own.
"""
import ctypes
import os
import time

from ...core.scene import BLACKWIDOW_V4, GOLIATHUS
from ...system import setup
from .. import products, shapes, untried
from ..base import TESTED, WRITTEN, Light, NotReady
from ..controls import Controls

UNTRIED = {setup.UNTRIED + id[5:]: product for id, found in products.products().items() for product in found if "protocol" in product}


def _device(product):
    """The shape that backends/openrazer.py gives it, which has the same two numbers."""
    kind = {"laptop": "keyboard"}.get(product["kind"], product["kind"])
    return shapes.matrix(product["id"], product["name"], kind if kind in ("keyboard", "keypad", "mouse", "mousepad", "headset") else "other",
                         product["protocol"]["rows"], product["protocol"]["columns"])


DEVICES = {"keyboard": BLACKWIDOW_V4, "pad": GOLIATHUS, **{name: _device(product) for name, product in UNTRIED.items()}}


def device_rows(frame):
    """The frame as the BlackWidow V4 itself counts it. In its key rows column 0 has no light and every key
    is one column further right than in core/layout.py. The light bars, in row 6, are not shifted.
    Sources that agree: OpenRGB's razer_blackwidow_v4_layout, and razerdash, which lit each light of a real one."""
    row = BLACKWIDOW_V4.columns * 3
    return b"".join(bytes(3) + frame[r * row:(r + 1) * row - 3] for r in range(6)) + frame[6 * row:]


def load():
    try:
        driver = ctypes.CDLL(str(setup.build_driver()))
    except setup.SetupError as error:
        raise NotReady(str(error), "compiler") from None
    driver.v4_open.restype = ctypes.c_void_p
    driver.v4_open.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
    driver.v4_frame.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    driver.v4_serial.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    for function in (driver.v4_release, driver.v4_close, driver.v4_version, driver.v4_status, driver.v4_layout):
        function.argtypes = [ctypes.c_void_p]
    return driver


class RazerColors(Light):
    """A model that gets only colors. Its frames are not answered, so only a missing device ends it."""

    def __init__(self, driver, node, device, product):
        error = ctypes.c_int()
        self.driver, self.device = driver, device
        self.proof = TESTED if product["proof"] == "tested" else WRITTEN
        self.fps = min(30, 1e6 / (product["protocol"]["pause"] * (device.rows + 1)))
        self.handle = driver.v4_open(str(node).encode(), ctypes.byref(error))
        if not self.handle:
            raise NotReady(f"{device.name} did not answer ({os.strerror(-error.value)})")
        version = driver.v4_version(self.handle)
        self._facts = {"firmware": f"{version >> 8}.{version & 255}" if version > 0 else "", "serial": ""}

    def facts(self):
        return self._facts

    def draw(self, frame):
        error = self.driver.v4_frame(self.handle, frame, len(frame))
        if error:
            raise OSError(-error, os.strerror(-error))

    def release(self):
        self.driver.v4_release(self.handle)
        self.driver.v4_close(self.handle)
        self.handle = None


class RazerLight(RazerColors):
    """`controls` has the device's own features: brightness, Game Mode and so on. Reach it with Hub.ask()."""
    map = "published"
    proof = TESTED  # both of its models, see docs/HARDWARE.md

    def __init__(self, driver, node, device):
        error = ctypes.c_int()
        self.driver, self.device = driver, device
        self.handle = driver.v4_open(str(node).encode(), ctypes.byref(error))
        if not self.handle:
            raise NotReady(f"The device did not answer ({os.strerror(-error.value)})")
        self.controls = Controls(driver, self.handle, int(device.id[5:], 16))
        try:
            self._facts = self._ask()
        except OSError as error:
            driver.v4_close(self.handle)
            raise NotReady(f"The device did not answer ({error.strerror})") from None

    def _ask(self):
        version, serial = self.driver.v4_version(self.handle), ctypes.create_string_buffer(23)
        known = self.driver.v4_serial(self.handle, serial) == 0
        return {"firmware": f"{version >> 8}.{version & 255}" if version > 0 else "",
                "serial": serial.value.decode("ascii", "replace") if known else "",
                "layout": self.driver.v4_layout(self.handle),  # negative: it doesn't tell
                "settings": self.controls.read(), "read": time.strftime("%H:%M")}

    def draw(self, frame):
        super().draw(device_rows(frame) if self.device is BLACKWIDOW_V4 else frame)


def find(known, options):
    plugged = setup.light_nodes()
    nodes = {name: plugged[name] for name, device in DEVICES.items() if name in plugged and device.id not in known}
    refused = {name: no for name in nodes if name in UNTRIED and (no := untried.refusal(UNTRIED[name], options))}
    nodes = {name: node for name, node in nodes.items() if name not in refused}
    if not nodes:
        for no in refused.values():
            raise no
        return []
    open_ones = {name: node for name, node in nodes.items() if os.access(node, os.R_OK | os.W_OK)}
    problem = NotReady("V4 Lighting needs permission to control the lights", "access") if len(open_ones) < len(nodes) else None
    driver, lights = load() if open_ones else None, []
    for name, node in open_ones.items():
        try:
            lights.append(RazerColors(driver, node, DEVICES[name], UNTRIED[name]) if name in UNTRIED else RazerLight(driver, node, DEVICES[name]))
        except NotReady as error:
            problem = problem or error  # the other devices still work without it
    if problem and not lights:
        raise problem
    return lights
