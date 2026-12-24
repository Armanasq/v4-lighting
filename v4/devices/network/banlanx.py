"""The BanlanX SP548E over Bluetooth, a controller for strips whose LEDs can be addressed one by one.

Sources: the UniLED integration for Home Assistant (MIT, github.com/monty68/uniled, lib/ble/banlanx_6xx.py) and its
fork github.com/Bojumbo/banlanx (lib/sptech_model.py, lib/net/sp53x_54xe.py) for the messages and model codes. That
long answers come in numbered parts was read from an SP548E with firmware V3.0.19. The code is our own.

The known messages give the whole strip one color, or start an effect of the controller itself; none sets single LEDs.
Whether it stores each color in its memory is not known, so colors are sent only when they really change and
rarely. message() is the only way out and lets nothing pass that changes how the controller is set up: number and kind
of LEDs, order of colors, what happens at power-on, names, Wi-Fi, firmware.
"""
import time

from . import bluetooth, net, store
from ..base import TESTED
from .light import NetworkLight

NAME, PORT, NEEDS = "BanlanX SP548E", None, ()
HINT = "Connects over Bluetooth without pairing. The BanlanX app on a phone can't be connected at the same time."
SOURCE = "the controller"
SIZE = "assumed, the controller does not report it, until you set it on the desk"
MAKER, MODELS, SPI_RGB = 20563, {0x63: "SP548E", 0x69: "SP548E"}, 0x06
CHARACTERISTIC = "ffe1"
WARNING = "It may store every color in its memory, which wears it out. Prefer a still color or one of its own effects."
QUERY, POWER, BRIGHTNESS, COLOR, MODE, SPEED = 0x02, 0x50, 0x51, 0x52, 0x53, 0x54
SOLID, DYNAMIC = 1, 3          # modes
ASKS = 4
COLORS = "red", "green", "blue", "yellow", "cyan", "purple", "white"
_PAIRS = [f"{a} and {b}" for i, a in enumerate(COLORS) for b in COLORS[i + 1:]]
EFFECTS = (  # of DYNAMIC, counted from 1
    *("Rainbow " + name for name in ("flow", "meteor", "comet", "segments", "wave", "jump", "stars", "spin")),
    *("Fire " + name for name in ("red and yellow", "red and purple", "green and yellow", "green and cyan", "blue and purple",
                                  "blue and cyan")),
    *("Comet " + c for c in COLORS), *("Meteor " + c for c in COLORS), *("Snake fading " + p for p in _PAIRS),
    *("Wave " + c for c in COLORS), *("Wave " + p for p in _PAIRS), *("Stars " + c for c in COLORS),
    *(f"Stars on {c}" for c in COLORS[:-1]), *(f"White stars on {c}" for c in COLORS), *("Breathing " + c for c in COLORS),
    *("Stacking " + c for c in COLORS), "Stack in all colors",
    *("Stack " + p for p in ("red and green", "green and blue", "blue and yellow", "yellow and cyan", "cyan and purple",
                             "purple and white")),
    *("Snake " + p for p in ("red, blue and white", "green, yellow and white", "red, green and white", "red and yellow",
                             "red and white", "green and white")),
    *("Spinning comet " + c for c in COLORS), *("Spinning dot " + c for c in COLORS), *("Spinning segment " + c for c in COLORS),
    "Gradient")
BYTE = range(256)
ALLOWED = {QUERY: (range(1, 2),), POWER: (range(2),), BRIGHTNESS: (range(1), BYTE), COLOR: (BYTE,) * 4, SPEED: (range(1, 11),)}


def message(command, *values, known=()):
    """The bytes of one allowed message. `known` is the (mode, effect) that the controller itself has reported."""
    if command == MODE:
        good = len(values) == 2 and all(type(v) is int for v in values) and (
            values in ((SOLID, 1), known) or values[0] == DYNAMIC and 0 < values[1] <= len(EFFECTS))
    else:
        limits = ALLOWED.get(command, ())
        good = limits and len(values) == len(limits) and all(type(v) is int and v in limit for v, limit in zip(values, limits))
    if not good:
        raise ValueError("This message is not allowed")
    return bytes((0x53, command, 0, 1, 0, len(values), *values))


def state(parts):
    """What the answer to QUERY says. ValueError if it is not one from an SPI RGB controller, whole and in order."""
    if not parts or any(len(p) < 6 or p[:3] != bytes((0x53, QUERY, 0)) or p[5] != len(p) - 6 or p[3] != len(parts) or p[4] != i
                        for i, p in enumerate(parts)):
        raise ValueError("The controller gave an unknown answer")
    data, chunks = b"".join(p[6:] for p in parts), {}
    if not data or data[0] > 1:
        raise ValueError("The controller gave an unknown answer")
    at, width = 1, data[0] + 1
    while at < len(data):
        start = at + 1 + width
        size = int.from_bytes(data[at + 1:start], "big")
        chunks[data[at]] = data[start:start + size]
        at = start + size
    about, now = chunks.get(1, b""), chunks.get(3, b"")
    if at != len(data) or len(about) < 17 or len(now) < 26 or about[10] != SPI_RGB:
        raise ValueError("The controller gave an unknown answer")
    now = now[2:]
    return {"firmware": net.text(about[2:10].decode("ascii", "replace"), 10), "power": int(now[1] > 0), "mode": now[4], "effect": now[5],
            "brightness": now[7], "color": list(now[9:12]), "speed": now[14]}


class Controller:
    def __init__(self, address):
        self.link, self.known, self.took = bluetooth.Link(address, CHARACTERISTIC), (), 0.  # seconds the last whole answer took

    def send(self, command, *values):
        self.link.send(message(command, *values, known=self.known))

    def state(self):
        """Ask, and ask again when a part of the answer was lost: on a real one that happened to 10 of 53 answers of 15 parts."""
        for _ in range(ASKS):
            while self.link.receive(0) is not None:
                pass  # left over
            start = time.monotonic()
            self.send(QUERY, 1)
            parts, end = [], start + 1  # the slowest whole answer took 0.26 s
            while not parts or len(parts[-1]) > 5 and parts[-1][4] + 1 < parts[-1][3]:  # until the last part
                part = self.link.receive(end - time.monotonic())
                if part is None:
                    break
                parts.append(part)
            if parts and (len(parts[0]) < 6 or len(parts) >= parts[0][3]):
                found = state(parts)
                self.known, self.took = (found["mode"], found["effect"]), time.monotonic() - start
                return found
        raise TimeoutError("Bluetooth: no answer")

    def close(self):
        self.link.close()


def _mine(device):
    return device["maker"] == MAKER and len(device["data"]) > 1 and device["data"][0] in MODELS


def _ident(device):
    return store.ident("banlanx", device["address"])


def nearby(seconds):
    """[{"address", "name", "serial"}], where the address is only our id for it: the real one stays in here."""
    return [{"address": _ident(d), "name": net.text(d["name"], default=NAME), "serial": d["address"]}
            for d in bluetooth.seen(seconds) if _mine(d)]


def lights(number, port=None):
    def wanted(devices):
        return [d for d in devices if _mine(d) and _ident(d) == number]
    found = wanted(bluetooth.seen(5, wanted))
    if not found:
        raise OSError("not in range")
    device = found[0]
    controller = Controller(device["address"])
    try:
        now = controller.state()
    finally:
        controller.close()
    name = net.text(device["name"], default=NAME)
    return [{"id": number, "family": "banlanx", "address": device["address"], "port": 0, "name": name, "count": 1, "zone": 100,
             "length": 5000, "firmware": now["firmware"], "facts": [
                 ["Name", name], ["Model code", f"{device['data'][0]:02X}"], ["Model", MODELS[device["data"][0]], "UniLED's list of model codes"],
                 ["Firmware", now["firmware"]], ["Lights", "SPI RGB strip"], ["Number of LEDs", "not reported"]]}]


class Light(NetworkLight):
    proof = TESTED
    rate = 2.      # colors per second at most, see above
    calm = 6       # a change of less than this in every channel is not sent
    delay = .05
    controller = None

    def open(self):
        self.controller = Controller(self.entry["address"])
        before = self.controller.state()
        self.measured(self.controller.took)  # not the asking again: that would plan its colors up to 0.5 s too early
        self.solid, self.speed = False, before["speed"]
        return before

    def check(self):
        self.controller.state()

    def show(self, frame):
        if not self.solid:
            self.controller.send(POWER, 1)
            self.controller.send(MODE, SOLID, 1)
            self.solid = True
        self.controller.send(COLOR, *frame, 255)

    def play(self, own):
        """An effect of the controller itself, so far tried only on a pretended one. It runs without us, and this sends a few messages once."""
        self.solid, self.speed = False, own["speed"]
        self.controller.send(POWER, 1)
        self.controller.send(MODE, DYNAMIC, own["effect"])
        self.controller.send(SPEED, own["speed"])
        self.controller.send(BRIGHTNESS, 0, own["brightness"])

    def restore(self, before):
        """`before` is from a file, and message() checks it like everything else."""
        send = self.controller.send
        self.controller.known = before["mode"], before["effect"]
        send(MODE, SOLID, 1)  # it takes a color only in this mode
        send(COLOR, *before["color"], before["brightness"])
        if before["mode"] != SOLID:
            send(MODE, before["mode"], before["effect"])
        if self.speed != before["speed"]:
            send(SPEED, before["speed"])
        send(POWER, before["power"])

    def shut(self):
        if self.controller:
            self.controller.close()
            self.controller = None
