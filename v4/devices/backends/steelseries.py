"""The keyboard of the MSI Titan GT77HX 13V, through the app's own driver (native/steelseries.c).

The controller (SteelSeries KLC, USB 1038:113a) is in many MSI laptops, but each has its own keys, and older
ones understand other commands. So only this laptop's board is accepted.

Its built-in effects are left out on purpose: a bad one has ended the backlight of two such laptops for good
(github.com/Askannz/msi-perkeyrgb/issues/24). The app draws effects itself. The rear lights (1038:1146) have no
published protocol, so nothing is sent to it.
"""
import ctypes
import os
import time
from pathlib import Path

from ...core.scene import TITAN_KEYBOARD
from ...system import setup
from ..base import Light, NotReady

BOARD = Path("/sys/class/dmi/id/board_name")
BOARDS = {"MS-17Q2"}  # Titan GT77HX 13V
RETRY = 30  # seconds before a keyboard that did not answer is asked again


def load():
    try:
        driver = ctypes.CDLL(str(setup.build_driver("steelseries")))
    except setup.SetupError as error:
        raise NotReady(str(error), "compiler") from None
    driver.klc_open.restype = ctypes.c_void_p
    driver.klc_open.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
    driver.klc_frame.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    for function in (driver.klc_release, driver.klc_close, driver.klc_version):
        function.argtypes = [ctypes.c_void_p]
    return driver


class LaptopKeyboard(Light):
    device = TITAN_KEYBOARD
    fps = 20  # as SteelSeries' own software

    def __init__(self, node):
        self.driver, error = load(), ctypes.c_int()
        self.handle = self.driver.klc_open(str(node).encode(), ctypes.byref(error))
        if not self.handle:
            raise OSError(-error.value, os.strerror(-error.value))

    def facts(self):
        version = self.driver.klc_version(self.handle)
        return {"firmware": f"{version >> 8}.{version & 255}"} if version > 0 else {}

    def draw(self, frame):
        error = self.driver.klc_frame(self.handle, frame, len(frame))
        if error:
            raise OSError(-error, os.strerror(-error))

    def release(self):
        """All keys soft white. The keyboard's own lights come back when the computer starts again."""
        self.driver.klc_release(self.handle)
        self.close()

    def close(self):
        """Close it and leave its lights as they are."""
        self.driver.klc_close(self.handle)
        self.handle = None


_next_try = 0.


def find(known, options):
    """Only after the user switched it on ("lights": {"steelseries": {"on": true}}). This driver has run on a simulated
    keyboard only: tests/hardware/laptop_keyboard.py tries the real one step by step, with the user watching."""
    global _next_try
    if options.get("on") is not True:
        return []
    node = setup.light_nodes().get("laptop-keyboard")
    if not node or TITAN_KEYBOARD.id in known:
        return []
    try:
        if BOARD.read_text().strip() not in BOARDS:
            return []
    except OSError:
        return []
    if not os.access(node, os.R_OK | os.W_OK):
        raise NotReady("V4 Lighting needs permission to control the lights", "access")
    if time.monotonic() < _next_try:
        return []
    try:
        return [LaptopKeyboard(node)]
    except OSError as error:
        _next_try = time.monotonic() + RETRY
        raise NotReady(f"The laptop's keyboard did not answer ({error.strerror})") from None
