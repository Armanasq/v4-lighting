"""Keyboards, mice, strips and cases of any maker that follow the HID LampArray standard, which Windows calls Dynamic
Lighting, through the app's own driver (native/lamparray.c).

The device itself says how many lights it has, where they are, which key each one is and how fast it can go. A model
that V4 Lighting has its own driver for, or knows to be a risk, is left to that.

    python3 -m v4.devices.backends.lamparray    what the connected ones say. It changes no light
"""
import ctypes
import os
import time

from ...core.layout import USAGES
from ...core.scene import DEVICES, Device, Led
from ...system import setup
from ..base import PROGRAM, Light, NotReady, first, keep_ids
from ..detect import shown
from ..products import families

COLUMNS = 23  # keys keep their places of core/layout.py in the frame, so keys and key names work; other lights follow
KINDS = {1: "keyboard", 2: "mouse", 8: "headset", 11: "headset"}  # LampArrayKind, HID Usage Tables 26.2.1
RETRY = 30  # seconds before a device that did not answer is asked again
FAST = 60   # frames per second are enough, even if it takes more
_later = {}  # {node: (when it may be asked again, what the user is told until then)}
_open = set()  # nodes in use
_ids = {}  # {(USB number, node): its id}, see keep_ids()


def load():
    try:
        driver = ctypes.CDLL(str(setup.build_driver("lamparray")))
    except setup.SetupError as error:
        raise NotReady(str(error), "compiler") from None
    driver.la_open.restype = ctypes.c_void_p
    driver.la_open.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_int)]
    driver.la_info.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int32)]
    driver.la_lamp.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_int32)]
    driver.la_frame.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    driver.la_release.argtypes = driver.la_close.argtypes = [ctypes.c_void_p]
    return driver


def shape(id, name, info, lamps):
    """The device as it describes itself, and the place in the frame of each lamp. From um to mm.

    ponytail: seen from above, so lamps that differ only in height share a place."""
    _, width, height, _, kind, _ = info
    # A body smaller than the places of its lights is a mistake in the device; the lights count.
    width = max(width, *(lamp[0] for lamp in lamps), 10_000) / 1000
    height = max(height, *(lamp[1] for lamp in lamps), 10_000) / 1000
    points, cells, extra = {}, [], 6 * COLUMNS
    for x, y, _, _, _, key, _ in lamps:
        cell = USAGES.get(key) if kind == 1 else None  # other kinds may not name keys (26.8.3)
        if cell is None:
            cell, extra = divmod(extra, COLUMNS), extra + 1
        cells.append(cell)
        points.setdefault(cell, []).append((x / 1000, y / 1000))  # several lamps under one key have one color
    if kind != 1:
        points = {(row - 6, column): at for (row, column), at in points.items()}
        cells = [(row - 6, column) for row, column in cells]
    leds = tuple(Led(*cell, tuple(at)) for cell, at in sorted(points.items()))
    columns = COLUMNS if kind == 1 or len(cells) > COLUMNS else len(cells)
    return Device(id, name, KINDS.get(kind, "other"), width, height, max(row for row, _ in cells) + 1, columns, leds), cells


class LampArray(Light):
    map = "device"
    proof = PROGRAM  # Microsoft's example of such a device, see tests/lamparray_check.py

    def __init__(self, driver, id, name, node):
        self.driver, error = driver, ctypes.c_int()
        self.node = node
        self.handle = driver.la_open(str(node).encode(), ctypes.byref(error))
        if not self.handle:
            raise OSError(-error.value, os.strerror(-error.value))
        self.info, lamps = (ctypes.c_int32 * 6)(), []
        driver.la_info(self.handle, self.info)
        for i in range(self.info[0]):
            lamp = (ctypes.c_int32 * 7)()
            driver.la_lamp(self.handle, i, lamp)
            lamps.append(tuple(lamp))
        self.device, cells = shape(id, name, self.info, lamps)
        self.belongs(families()["lamparray"])
        self.places = [3 * (row * self.device.columns + column) for row, column in cells]
        self.fps = max(1, min(FAST, int(1e6 / max(self.info[5], 1))))
        self.lead = min(.5, max(lamp[4] for lamp in lamps) / 1e6)

    def draw(self, frame):
        colors = b"".join([frame[i:i + 3] for i in self.places])
        error = self.driver.la_frame(self.handle, colors, len(colors))
        if error:
            raise OSError(-error, os.strerror(-error))

    def release(self):
        self.driver.la_release(self.handle)
        self.driver.la_close(self.handle)
        self.handle = None
        _open.discard(self.node)


def _numbered():
    """The connected ones with an id for each, also if there are two of one model."""
    there = setup.lamp_arrays()
    keep_ids(_ids, {(number, node): number for number, _, node in there})
    return [(number, _ids[number, node], shown(name), node) for number, name, node in there]


def find(known, options):  # also for a number of products/shared.json: there only the maker's commands are the danger, see products/README.md
    new = [light for light in _numbered() if light[0] not in DEVICES and light[1] not in known and light[3] not in _open]
    if not new:
        return []
    lights, why = [], options.get("why", {})
    for _, id, name, node in new:
        if not os.access(node, os.R_OK | os.W_OK):
            why[id] = NotReady("V4 Lighting needs permission to control the lights", "access")
            continue
        until, before = _later.get(node, (0, None))
        if time.monotonic() < until:
            why[id] = before
            continue
        try:
            lights.append(LampArray(load(), id, name, node))
            _open.add(node)
        except OSError as error:
            why[id] = NotReady(f"{name} did not say where its lights are ({error.strerror})")
            _later[node] = time.monotonic() + RETRY, why[id]
    if why and not lights:
        raise first(why)
    return lights


if __name__ == "__main__":
    for _, id, name, node in _numbered():
        light = LampArray(load(), id, name, node)
        print(f"{name} ({id}): {light.info[0]} lamps, {light.device.width:g} x {light.device.height:g} mm, "
              f"{light.info[5] / 1000:g} ms between updates")
        for led in light.device.leds:
            print(f"  row {led.row} column {led.column}: " + ", ".join(f"{x:g} x {y:g} mm" for x, y in led.points))
        light.driver.la_close(light.handle)
