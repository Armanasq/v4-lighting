"""The keyboard and the rear lights of the MSI Titan GT77HX 13V, through the app's own driver (native/steelseries.c).

The keyboard's controller (SteelSeries KLC, USB 1038:113a) is in many MSI laptops, but each has its own keys, and older
ones understand other commands. So only this laptop's board is accepted. The rear lights have a second one (ALC, 1038:1146).
What is proven about each and what is not stands at the top of the driver.

Its built-in effects are left out on purpose: a bad one has ended the backlight of two such laptops for good
(github.com/Askannz/msi-perkeyrgb/issues/24). The app draws effects itself.
"""
import ctypes
import os
import sys
import time
from pathlib import Path

from ...core.scene import TITAN_KEYBOARD, TITAN_REAR
from ...system import setup
from ..base import TESTED, Light, NotReady, first
from ..products import families

BOARD = Path("/sys/class/dmi/id/board_name")
BOARDS = {"MS-17Q2"}  # Titan GT77HX 13V
RETRY = 30  # seconds before a controller that did not answer is asked again


def load():
    try:
        driver = ctypes.CDLL(str(setup.build_driver("steelseries")))
    except setup.SetupError as error:
        raise NotReady(str(error), "compiler") from None
    driver.steel_open.restype = ctypes.c_void_p
    driver.steel_open.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    driver.steel_frame.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    for function in (driver.steel_release, driver.steel_close, driver.steel_version):
        function.argtypes = [ctypes.c_void_p]
    return driver


class LaptopLight(Light):
    node: str  # its name in setup.LIGHTS
    switch: str  # its option

    def __init__(self, node):
        self.driver, error = load(), ctypes.c_int()
        self.handle = self.driver.steel_open(str(node).encode(), int(self.device.id[-4:], 16), ctypes.byref(error))
        if not self.handle:
            raise OSError(-error.value, os.strerror(-error.value))
        self.belongs(families()["steelseries-laptop"])

    def facts(self):
        version = self.driver.steel_version(self.handle)
        return {"firmware": f"{version >> 8}.{version & 255}"} if version > 0 else {}

    def draw(self, frame):
        error = self.driver.steel_frame(self.handle, frame, len(frame))
        if error:
            raise OSError(-error, os.strerror(-error))

    def release(self):
        """All soft white. The laptop's own lights come back when the computer starts again."""
        self.driver.steel_release(self.handle)
        self.close()

    def same(self, options):
        return options.get(self.switch) is True

    def close(self):
        """Close it and leave its lights as they are."""
        self.driver.steel_close(self.handle)
        self.handle = None


class LaptopKeyboard(LaptopLight):
    device, node, switch = TITAN_KEYBOARD, "laptop-keyboard", "keyboard"
    proof = TESTED


class RearLights(LaptopLight):
    device, node, switch = TITAN_REAR, "laptop-bar", "rear"


_next_try = {}


def find(known, options):
    """Each only after the user switched it on: "lights": {"steelseries": {"keyboard": true, "rear": true}}. First
    tests/hardware/laptop_keyboard.py tries the real one step by step, with the user watching."""
    if sys.platform == 'win32':
        from . import gamesense
        return gamesense.find(known, options)

    nodes = setup.light_nodes()
    wanted = [kind for kind in (LaptopKeyboard, RearLights)
              if options.get(kind.switch) is True and kind.node in nodes and kind.device.id not in known]
    try:
        if not wanted or BOARD.read_text().strip() not in BOARDS:
            return []
    except OSError:
        return []
    lights, why = [], options.get("why", {})
    for kind in wanted:
        if not os.access(nodes[kind.node], os.R_OK | os.W_OK):
            why[kind.device.id] = NotReady("V4 Lighting needs permission to control the lights", "access")
        elif time.monotonic() < _next_try.get(kind, (0, None))[0]:
            why[kind.device.id] = _next_try[kind][1]
        else:
            try:
                lights.append(kind(nodes[kind.node]))
            except OSError as error:
                why[kind.device.id] = NotReady(f"The {kind.device.name} did not answer ({error.strerror})")
                _next_try[kind] = time.monotonic() + RETRY, why[kind.device.id]
    if why and not lights:  # otherwise at the next look, so that one problem does not cost the other light
        raise first(why)
    return lights
