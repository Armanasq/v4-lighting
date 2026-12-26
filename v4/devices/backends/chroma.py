"""Razer devices on Windows, through the Chroma REST service that comes with Razer Synapse.

Synapse only says that a whole kind of device exists ("the mouse"), so detect.search() tells which are plugged in.
Sizes and colors are those in Razer's "Chroma SDK REST Documentation" 4.0. The service works in Razer's own
key grid, the same as core/layout.py, so nothing is shifted here.

A Goliathus has no channel of its own: it is lit through Chroma Link, so every other Chroma Link device shows its color.
"lights": {"chroma": {"link": false}} in looks.json leaves it, and them, to Razer.
"""
import http.client
import json
import logging
import re
import threading
import time
from dataclasses import replace

from ...core.scene import BLACKWIDOW_V4, GOLIATHUS, Device, Led
from ...system.chroma_connect import control_problem
from .. import detect, shapes
from ..base import Light, NotReady

PORT, FRESH = 54235, 15  # seconds until the plugged in devices are looked up again
# kind: (path, effect, rows, columns, whether the colors are sent in rows)
GRIDS = {"keyboard": ("/keyboard", "CHROMA_CUSTOM", 6, 22, True), "mouse": ("/mouse", "CHROMA_CUSTOM2", 9, 7, True),
         "mousepad": ("/mousepad", "CHROMA_CUSTOM", 1, 20, False), "headset": ("/headset", "CHROMA_CUSTOM", 1, 5, False),
         "keypad": ("/keypad", "CHROMA_CUSTOM", 4, 5, True)}
LINK = ("/chromalink", "CHROMA_CUSTOM", 1, 1, False)  # 5 lights that are all the same one on a Goliathus
NO_PAD = re.compile(r"tenkeyless|\btkl\b|\bmini\b|\b(60|65|75)%|\bjoro\b", re.I)  # keyboards without a number pad, by their names
# Where a mouse can have lights, from RZLED2 in RzChromaSDKTypes.h: wheel, side strips, logo and front.
MOUSE = [(2, 3), (4, 3), (7, 3)] + [(row, column) for row in range(1, 8) for column in (0, 6)] + [(8, column) for column in range(1, 6)]
_session, _found, _looked, _lock = None, None, -FRESH, threading.Lock()


def _request(connection, verb, path, data):
    try:
        connection.request(verb, path, json.dumps(data), {"Content-Type": "application/json"})
        response = connection.getresponse()
        answer = json.loads(response.read(1 << 16))
        if response.status != 200 or not isinstance(answer, dict):
            raise ValueError(f"status {response.status}")
        return answer
    except (http.client.HTTPException, ValueError) as error:
        raise ConnectionError(f"Chroma refused {path}: {error!r}") from None


class Session:
    def __init__(self):
        info = dict(title="V4 Lighting", description="Lighting for all devices", author=dict(name="Local", contact="local"),
                    device_supported=[*GRIDS, "chromalink"], category="application")
        root = http.client.HTTPConnection("localhost", PORT, timeout=5)
        try:
            self.port = int(_request(root, "POST", "/razer/chromasdk", info)["sessionid"])
        except (OSError, ValueError, KeyError, TypeError):
            raise NotReady("Razer Synapse and Chroma are not running") from None
        finally:
            root.close()
        self.lights, self.beat, self.dead = 0, time.monotonic(), False

    def send(self, connection, verb, path, data):
        try:
            if verb == "PUT":
                now, late = time.monotonic(), False
                with _lock:
                    if now - self.beat >= 1:  # Chroma ends a session after 15 seconds without one
                        self.beat, late = now, True
                if late:
                    _request(connection, "PUT", "/chromasdk/heartbeat", {})
            answer = _request(connection, verb, "/chromasdk" + path, data)
        except OSError:
            self.dead = True
            raise
        if answer.get("result", 0) != 0:
            raise OSError(f"Chroma refused {path}: {answer.get('result')}")  # 1167: the device is gone


class ChromaLight(Light):
    feed = "maker"
    fps = 60

    def __init__(self, session, device, grid):
        self.session, self.device, (self.path, self.effect, _, _, self.in_rows) = session, device, grid
        self.map = "published" if device.id in (BLACKWIDOW_V4.id, GOLIATHUS.id) else "assumed"
        if grid is LINK:
            self.lead = .137  # it runs behind the others over Chroma Link
        self.connection = http.client.HTTPConnection("localhost", session.port, timeout=2)
        self.shown, self.sent = None, 0.

    def draw(self, frame):
        now = time.monotonic()
        if frame == self.shown and now - self.sent < 1:
            return
        colors = [r + 256 * g + 65536 * b for r, g, b in zip(frame[::3], frame[1::3], frame[2::3])]
        if self.path == LINK[0]:
            colors *= 5
        if self.in_rows:
            colors = [colors[i:i + self.device.columns] for i in range(0, len(colors), self.device.columns)]
        self.session.send(self.connection, "PUT", self.path, dict(effect=self.effect, param=colors))
        if self.shown is None:
            logging.info("%s: Chroma accepted a frame%s", self.device.name, ", as every Chroma Link device shows it" * (self.path == LINK[0]))
        self.shown, self.sent = frame, now

    def same(self, options):
        return options.get("on") is not False and not (self.path == LINK[0] and options.get("link") is False)

    def refused(self):
        if problem := control_problem():
            return NotReady(problem)

    def release(self):
        """End the shared SDK session once its last device is released."""
        with _lock:
            self.session.lights -= 1
            last = self.session.lights == 0
            if last:
                self.session.dead = True
        self.connection.close()
        if last:
            closing = http.client.HTTPConnection("localhost", self.session.port, timeout=3)
            try:
                self.session.send(closing, "DELETE", "", {})
                logging.info("Chroma SDK released to Razer Synapse and Chroma Studio")
            finally:
                closing.close()


def _devices():
    """[(device, grid)] for what is plugged in."""
    global _found, _looked
    if time.monotonic() - _looked >= FRESH:
        _looked = time.monotonic()
        try:
            _found = [found for found in detect.search() if found.id.startswith("1532:")]
        except Exception as error:
            logging.warning("Could not look up the Razer devices: %r", error)
            _found = None
    if _found is None:  # then try the two that the app was made for
        return [(_keyboard(BLACKWIDOW_V4.id, BLACKWIDOW_V4.name), GRIDS["keyboard"]), (GOLIATHUS, LINK)]
    devices = []
    for found in _found:
        kind = found.kind.lower()
        if found.id == GOLIATHUS.id:
            devices.append((GOLIATHUS, LINK))
        elif kind == "mousepad" and "goliathus" in found.name.lower():
            devices.append((shapes.matrix(found.id, found.name, kind, 1, 1), LINK))
        elif kind == "keyboard":
            devices.append((_keyboard(found.id, found.name), GRIDS[kind]))
        elif kind == "mouse":
            cells = shapes.grid(9, 7, *shapes.BODIES[kind])
            devices.append((Device(found.id, found.name, kind, *shapes.BODIES[kind], 9, 7,
                                   tuple(Led(r, c, (cells[7 * r + c],)) for r, c in MOUSE)), GRIDS[kind]))
        elif kind in GRIDS:
            devices.append((shapes.matrix(found.id, found.name, kind, *GRIDS[kind][2:4]), GRIDS[kind]))
    return devices


def _keyboard(id, name):
    if id != BLACKWIDOW_V4.id:
        board = shapes.matrix(id, name, "keyboard", 6, 22)
        if not NO_PAD.search(name):
            return board
        leds = tuple(led for led in board.leds if led.column < 18)  # where the number pad begins
        return replace(board, width=max(led.points[0][0] for led in leds) + 10, leds=leds)
    leds = tuple(led for led in BLACKWIDOW_V4.leds if led.row < 6 and led.column < 22)  # Chroma does not have the light bars
    return Device(id, BLACKWIDOW_V4.name, "keyboard", BLACKWIDOW_V4.width, BLACKWIDOW_V4.height, 6, 22, leds)


def find(known, options):
    global _session
    lights, paths, why = [], {}, options.get("why", {})
    devices = _devices()
    problem = "Controlled by Razer Synapse and Chroma Studio" if options.get("on") is False else control_problem()
    if problem:
        why.update({device.id: NotReady(problem) for device, _ in devices})
        return []
    for device, grid in devices:
        if grid is LINK and options.get("link") is False:
            why[device.id] = NotReady("Left to Razer: it can only be lit together with every other Chroma Link device")
            continue
        if grid[0] in paths:  # Chroma takes one picture for all of a kind
            if device.id != paths[grid[0]].id:
                why[device.id] = NotReady(f"Shows the same as the {paths[grid[0]].name}, as Razer Chroma lights all of a kind alike")
            continue
        paths[grid[0]] = device
        if device.id in known:
            continue
        if not _session or _session.dead:
            _session = Session()
        lights.append(ChromaLight(_session, device, grid))
        with _lock:
            _session.lights += 1
    return lights
