"""The devices. Each output has rows, columns, fps, lead and name; draw() sends one frame."""
import http.client
import json
import os
import sys
import time


class NotReady(Exception):
    """The lights can't be reached. The message is shown to the user."""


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
            if not os.path.exists("/sys/module/razerkbd"):
                raise NotReady("Restart the computer to load the OpenRazer driver")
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

    def draw(self, grid, pad):
        for r, row in enumerate(grid):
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
    return Chroma() if sys.platform == "win32" else OpenRazer()
