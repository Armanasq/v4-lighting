"""The app's own driver (native/v4hid.c), straight to Razer devices. Needs no other software.

The BlackWidow V4 and Goliathus were tried on real ones. The others come from OpenRazer's source (see
tests/support/make_razer.py), get only colors, and stay dark until the user asks for them (untried.py). Where OpenRazer has such a device, it keeps it: see setup.light_nodes().
The driver checks each device and every byte it sends, with a list of its own.
"""
import ctypes
import itertools
import os
import time
from dataclasses import replace
from functools import partial

from ...core.scene import BLACKWIDOW_V4, GOLIATHUS
from ...system import setup
from .. import products, shapes, untried
from ..base import TESTED, WRITTEN, Light, NotReady, first
from ..controls import Controls

UNTRIED = {setup.UNTRIED + id[5:]: product for id, found in products.products().items() for product in found if "protocol" in product}

PAUSE = .25, 5.  # seconds until the next frame after an answer that is not "done", twice as many each time, up to the second
AGAIN = 20  # seconds until a picture that stands still goes to a device with a battery again. It may have slept meanwhile
# REPLY_* in native/v4hid.c. 0 only says that there is no answer yet. "Asleep or busy" also stands for no answer at all.
ANSWERS = {0: None, 2: None, 3: "Refuses the colors", 5: "Does not know these commands"}
_ids = {}  # {node: id}: of two of one model the second keeps its own when the first is unplugged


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
    """A model that gets only colors. Only a missing device ends it. What it said to a frame is read each time, as OpenRazer does: that sends
    nothing. One that is busy, asleep or says no gets fewer and fewer frames until it takes one: questions of others got lost in the frames of
    another program (OpenRazer issue 2290). The two models that were tried don't do this."""

    def __init__(self, driver, node, device, product, options):
        error = ctypes.c_int()
        self.driver, self.device = driver, device
        self.belongs(products.families()["razer"])
        self.proof = TESTED if product["proof"] == "tested" else WRITTEN
        self.fps = min(self.fps, 1e6 / (product["protocol"]["pause"] * (device.rows + 1)))
        self.handle = driver.v4_open(str(node).encode(), ctypes.byref(error))
        if not self.handle:
            raise NotReady(f"{device.name} did not answer ({os.strerror(-error.value)})")
        version = driver.v4_version(self.handle)
        self._facts = {"firmware": f"{version >> 8}.{version & 255}" if version > 0 else "", "serial": ""}
        self.state, self.battery, self.shown, self.sent, self.pause = None, product.get("battery", False), None, 0., 0.
        self.refused = partial(untried.refusal, product, options)

    def facts(self):
        return self._facts

    def draw(self, frame):
        now = time.monotonic()
        if now < self.sent + self.pause:
            return False
        if self.battery and frame == self.shown and (now < self.sent + AGAIN or not any(frame)):
            return False
        self._frame(frame)
        self.sent = time.monotonic()
        self.state = ANSWERS.get(self.driver.v4_status(self.handle), "Asleep or busy")
        self.pause = min(max(2 * self.pause, PAUSE[0]), PAUSE[1]) if self.state else 0.
        self.shown = None if self.state else frame

    def _frame(self, frame):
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
        self.belongs(products.families()["razer"])
        self.handle = driver.v4_open(str(node).encode(), ctypes.byref(error))
        if not self.handle:
            raise NotReady(f"The device did not answer ({os.strerror(-error.value)})")
        self.controls = Controls(driver, self.handle, int(device.id[5:9], 16))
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
        self._frame(device_rows(frame) if self.device.id.startswith(BLACKWIDOW_V4.id) else frame)


def find(known, options):
    plugged = {node: name for name, node in setup.all_light_nodes() if name in DEVICES}  # not the light bar of a laptop
    for gone in _ids.keys() - plugged.keys():
        del _ids[gone]
    for node, name in plugged.items():
        if node not in _ids:
            id = DEVICES[name].id
            _ids[node] = next(one for one in itertools.chain([id], (f"{id}#{n}" for n in itertools.count(2))) if one not in _ids.values())
    nodes = {node: name for name in DEVICES for node, its in plugged.items() if its == name and _ids[node] not in known}
    lights, why = [], options.get("why", {})
    for node, name in nodes.items():
        refused = untried.refusal(UNTRIED[name], options) if name in UNTRIED else None
        if refused or not os.access(node, os.R_OK | os.W_OK):
            why[_ids[node]] = refused or NotReady("V4 Lighting needs permission to control the lights", "access")
            continue
        device = DEVICES[name] if _ids[node] == DEVICES[name].id else replace(DEVICES[name], id=_ids[node])
        try:
            driver = load()
            lights.append(RazerColors(driver, node, device, UNTRIED[name], options) if name in UNTRIED else RazerLight(driver, node, device))
        except NotReady as error:
            why[_ids[node]] = error  # the other devices still work without it
    if why and not lights:
        raise first(why)
    return lights
