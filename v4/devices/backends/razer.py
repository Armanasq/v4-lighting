"""The app's own driver (native/v4hid.c), straight to the BlackWidow V4 and Goliathus. Needs no other software.

Only these two: the driver checks each device and every byte it sends, and other models are not tested.
"""
import ctypes
import os
import time

from ...core.scene import BLACKWIDOW_V4, GOLIATHUS
from ...system import setup
from ..base import TESTED, Light, NotReady
from ..controls import Controls

DEVICES = {"keyboard": BLACKWIDOW_V4, "pad": GOLIATHUS}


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


class RazerLight(Light):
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

    def facts(self):
        return self._facts

    def draw(self, frame):
        if self.device is BLACKWIDOW_V4:
            frame = device_rows(frame)
        error = self.driver.v4_frame(self.handle, frame, len(frame))
        if error:
            raise OSError(-error, os.strerror(-error))

    def release(self):
        self.driver.v4_release(self.handle)
        self.driver.v4_close(self.handle)
        self.handle = None


def find(known, options):
    plugged = setup.light_nodes()
    nodes = {name: plugged[name] for name, device in DEVICES.items() if name in plugged and device.id not in known}
    if not nodes:
        return []
    if not all(os.access(node, os.R_OK | os.W_OK) for node in nodes.values()):
        raise NotReady("V4 Lighting needs permission to control the lights", "access")
    driver, lights, problem = load(), [], None
    for name, node in nodes.items():
        try:
            lights.append(RazerLight(driver, node, DEVICES[name]))
        except NotReady as error:
            problem = error  # the other device still works without it
    if problem and not lights:
        raise problem
    return lights
