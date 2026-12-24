"""The devices. Each output has rows, columns, fps, lead and name; draw() sends one frame."""
import ctypes
import http.client
import json
import os
import sys
import time

from ..system import setup
from .base import NotReady
from .controls import Controls


def device_rows(grid):
    """The frame as the BlackWidow V4 itself counts it. In its key rows column 0 has no light and every key
    is one column further right than in core/layout.py. The light bars, in row 6, are not shifted.
    Sources that agree: OpenRGB's razer_blackwidow_v4_layout, and razerdash, which lit each light of a real one."""
    return [[(0, 0, 0), *row[:-1]] for row in grid[:6]] + list(grid[6:])


class Direct:
    """The app's own driver (native/v4hid.c), straight to the devices. Needs no other software."""
    rows, columns, fps, lead = 8, 23, 30, 0.

    def __init__(self):
        nodes = setup.light_nodes()
        if "keyboard" not in nodes:
            raise NotReady("No BlackWidow V4 is plugged in")
        if not all(os.access(node, os.R_OK | os.W_OK) for node in nodes.values()):
            raise NotReady("V4 Lighting needs permission to control the lights", "access")
        self.driver = self.load()
        self.keyboard = self.pad = None
        self.keyboard = self._open(nodes["keyboard"])
        if "pad" in nodes:
            try:
                self.pad = self._open(nodes["pad"])
            except NotReady:
                pass  # the keyboard still works without it
        self.name = "BlackWidow V4" + (" + Goliathus" if self.pad else "")

    @staticmethod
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

    def _open(self, node):
        error = ctypes.c_int()
        device = self.driver.v4_open(str(node).encode(), ctypes.byref(error))
        if not device:
            raise NotReady(f"The device did not answer ({os.strerror(-error.value)})")
        return device

    def _check(self, error):
        if error:
            raise OSError(-error, os.strerror(-error))

    def identity(self):
        """{USB id: facts} from the devices themselves. Serial numbers are private: show them, never log them."""
        found = {}
        for number, device in (("1532:0287", self.keyboard), ("1532:0c02", self.pad)):
            if device:
                version, serial = self.driver.v4_version(device), ctypes.create_string_buffer(23)
                known = self.driver.v4_serial(device, serial) == 0
                product = int(number[5:], 16)
                found[number] = {"firmware": f"{version >> 8}.{version & 255}" if version > 0 else "",
                                 "serial": serial.value.decode() if known else "",
                                 "layout": self.driver.v4_layout(device),  # negative: it doesn't tell
                                 "settings": Controls(self.driver, device, product).read(),
                                 "read": time.strftime("%H:%M")}
        return found

    def draw(self, grid, pad):
        data = bytes(value for row in device_rows(grid) for color in row for value in color)
        self._check(self.driver.v4_frame(self.keyboard, data, len(data)))
        if self.pad:
            self._check(self.driver.v4_frame(self.pad, bytes(pad), 3))

    def close(self):
        for device in filter(None, (self.keyboard, self.pad)):
            self.driver.v4_release(device)
            self.driver.v4_close(device)


class OpenRazer:
    fps, lead = 30, 0.

    def __init__(self):
        try:
            from openrazer.client import DaemonNotFound, DeviceManager
        except ImportError:
            raise NotReady("OpenRazer is not installed") from None
        try:
            self.manager = DeviceManager()
            devices = self.manager.devices
        except DaemonNotFound:
            raise NotReady("The OpenRazer service is not running") from None
        self.keyboard = next((d for d in devices if d.name.lower().strip().endswith("blackwidow v4")), None)
        if self.keyboard is None or self.keyboard.fx.advanced is None:
            raise NotReady("OpenRazer does not see a BlackWidow V4")
        self.matrix = self.keyboard.fx.advanced
        self.rows, self.columns = self.matrix.rows, self.matrix.cols
        self.pad = next((d for d in devices if "goliathus" in d.name.lower() and d.fx.advanced
                         and (d.fx.advanced.rows, d.fx.advanced.cols) == (1, 1)), None)
        self.name = "BlackWidow V4" + (" + Goliathus" if self.pad else "")
        # With sync on, OpenRazer copies each effect to the other devices.
        self.synced = self.manager.sync_effects
        if self.synced:
            self.manager.sync_effects = False

    def identity(self):
        return {f"{d._vid:04x}:{d._pid:04x}": {"firmware": str(d.firmware_version), "serial": str(d.serial)}
                for d in (self.keyboard, self.pad) if d}

    def draw(self, grid, pad):
        for r, row in enumerate(device_rows(grid)):
            for c, color in enumerate(row):
                self.matrix.matrix[r, c] = color
        self.matrix.draw()
        if self.pad:
            self.pad.fx.advanced.matrix[0, 0] = pad
            self.pad.fx.advanced.draw()

    def close(self):
        """Hand the devices back with a built-in effect, so they don't freeze on the last frame."""
        try:
            if self.synced:
                self.manager.sync_effects = True
            self.keyboard.fx.spectrum()
            if self.pad:
                self.pad.fx.spectrum()
        except Exception:
            pass  # the service is already gone


class Chroma:
    rows, columns, fps, lead = 6, 22, 60, .137  # the pad runs behind the keyboard over Chroma Link
    name = "Razer Chroma"

    def __init__(self):
        info = dict(title="V4 Lighting", description="Keyboard and mousepad lighting",
                    author=dict(name="Local", contact="local"),
                    device_supported=["keyboard", "chromalink"], category="application")
        root = http.client.HTTPConnection("localhost", 54235, timeout=2)
        try:
            root.request("POST", "/razer/chromasdk", json.dumps(info), {"Content-Type": "application/json"})
            port = int(json.load(root.getresponse())["sessionid"])
        except (OSError, http.client.HTTPException, ValueError, KeyError):
            raise NotReady("Razer Synapse and Chroma are not running") from None
        finally:
            root.close()
        self.connection = http.client.HTTPConnection("localhost", port, timeout=2)
        self.heartbeat = time.monotonic()

    def identity(self):
        return {}  # Synapse does not tell

    def _send(self, verb, path, data):
        self.connection.request(verb, "/chromasdk" + path, json.dumps(data), {"Content-Type": "application/json"})
        response = self.connection.getresponse()
        body = response.read()
        if response.status != 200 or json.loads(body).get("result", 0) != 0:
            raise OSError(f"Chroma refused {path}: {response.status} {body[:80]!r}")

    def draw(self, grid, pad):
        if time.monotonic() - self.heartbeat >= 1:
            self._send("PUT", "/heartbeat", {})
            self.heartbeat = time.monotonic()
        self._send("PUT", "/keyboard", dict(effect="CHROMA_CUSTOM", param=[[r + 256 * g + 65536 * b for r, g, b in row]
                                                                          for row in grid]))
        self._send("PUT", "/chromalink", dict(effect="CHROMA_CUSTOM", param=[pad[0] + 256 * pad[1] + 65536 * pad[2]] * 5))

    def close(self):
        try:
            self._send("DELETE", "", {})
        except Exception:
            pass
        self.connection.close()


def connect():
    if sys.platform == "win32":
        return Chroma()
    try:
        return Direct()
    except NotReady as error:
        try:
            return OpenRazer()  # already set up on some computers; never required
        except NotReady:
            raise error from None
