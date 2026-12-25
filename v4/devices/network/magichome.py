"""Magic Home (Zengge, LEDENET) Wi-Fi controllers and lamps, sold under some 60 names, over TCP.

Source: github.com/lightinglibs/flux_led, commit cea6348fc676, LGPL, so only facts were taken: scanner.py L60-136 and L162-171 (search),
protocol.py L240-275 (state), L1056-1114 (8 bytes for a color), L1261-1268 (an effect with its brightness), L1353-1384 (9 bytes),
base_device.py L1160-1180 (the byte that chooses colors or whites), models_db.py L658-1370 (the models and versions).

A color goes out only in the form whose first byte is 41, "persistence false" there; 31 would store each one. MODELS has only those that
take this form. Left out: 01 to 03 and those for LEDs one by one (A1 to A7), white ones, B6, Christmas lights and 35 from version 10,
which want other messages, and 45, 81 and others that the source calls unknown. Nobody says how often a color may come; the only number
is 2 a second for A3 with a weak network chip (signalrgb-magichome-bridge, README.md L131-137). So one per second goes out.
An effect of its own comes back at full brightness if the model has a brightness for effects: these models don't tell the old one. (That
it is in the red byte, base_device.py L714-720, holds only for A2 and A3, L174-177.) 41 is a static color as 61 is, L747.
ponytail: white is mixed from red, green and blue; a lamp's own white light stays dark while we light it.
"""
import re
import socket
import time

from . import net, store
from .light import CHOSEN, CLOSED, LINEAR, OFF as SWITCHED_OFF, NetworkLight

NAME, PORT, NEEDS = "Magic Home", 5577, ("address",)
HINT = "Magic Home lights that their app has set up need no pairing."
WARNING = ("Slow: one color per second. It gets the message that does not store a color, as far as others found out, but no maker "
           "confirms that, so prefer calm pictures. An effect of its own that it was running comes back at full brightness. " + CLOSED)
SOURCE = "the controller"
SIZE = "assumed, the controller does not report it, until you set it on the desk"
ASK, ASK_PORT = b"HF-A11ASSISTHREAD", 48899
PROBE = "broadcast", ASK_PORT, ASK, ASK_PORT
# model: (what it is, whether it always takes colors and whites together, version from which its effects have a brightness).
MODELS = {0x04: ("Controller RGB&W", True, 999), 0x06: ("Controller RGBW", False, 2), 0x07: ("Controller RGBCW", False, 2),
          0x08: ("Controller RGB with microphone", True, 2), 0x0E: ("Floor lamp RGBCW", False, 9), 0x1E: ("Ceiling light RGBCW", False, 9),
          0x25: ("Controller RGB/WW/CW", True, 999), 0x33: ("Controller RGB", True, 9), 0x35: ("Bulb RGBCW", False, 9),
          0x44: ("Bulb RGBW", False, 999), 0x54: ("Downlight RGBW", False, 999)}
LONG = 0x07, 0x0E, 0x1E, 0x25, 0x35   # their colors have a byte more, for a second white
LAMPS = 0x0E, 0x1E, 0x35, 0x44, 0x54  # one lamp, the others light a strip
COLORS, WHITES, BOTH = 0xF0, 0x0F, 0x00
STATICS, EFFECTS = (0x61, 0x41), range(0x25, 0x39)
_MAC = re.compile(r"[0-9a-f]{12}")


def _summed(*values):
    return bytes((*values, sum(values) & 255))


QUERY, ON, OFF = _summed(0x81, 0x8A, 0x8B), _summed(0x71, 0x23, 0x0F), _summed(0x71, 0x24, 0x0F)


def heard(data):
    """The answer "address,hardware address,module". Other things have the same Wi-Fi modules, but not with ZJ in the name."""
    parts = net.text(data.decode("ascii", "replace")).split(",")
    if len(parts) < 3 or "-ZJ" not in parts[2] or not _MAC.fullmatch(parts[1].lower()):
        return None
    return {"name": "Magic Home light", "serial": parts[1].lower()}


def _who(address):
    """The hardware address of the light there, asked in the same way as in a search, but of this one only."""
    with net.udp(address, ASK_PORT, bind=ASK_PORT) as sock:  # old ones answer only to this port
        for _ in range(3):
            sock.send(ASK)
            try:
                found = heard(sock.recv(200))
            except TimeoutError:
                continue
            if found:
                return found["serial"]
            raise ValueError("This is not a Magic Home light")
    raise TimeoutError("The light does not answer")


def message(model, color, whites=(0, 0), choice=COLORS):
    """The bytes of a color that is not stored."""
    values = *color, *whites[:2 if model in LONG else 1]
    if model not in MODELS or len(color) != 3 or not all(type(v) is int and 0 <= v <= 255 for v in values) or choice not in (COLORS, WHITES, BOTH):
        raise ValueError("This message is not allowed")
    return _summed(0x41, *values, BOTH if MODELS[model][1] else choice, 0x0F)


class Lamp:
    """The connection to one light."""
    def __init__(self, address, port):
        self.sock = socket.create_connection((net.local(address), port), 1.5)
        try:
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.now = self.state()
            self.model, self.version = self.now[1], self.now[10]
            kind = self.now[4] & 15
            if self.model not in MODELS or self.model == 0x35 and self.version >= 10 or self.model == 0x25 and not 3 <= kind <= 7:
                raise net.Refused(f"This Magic Home model ({self.model:02X}, version {self.version}) has no colors or speaks a form that is "
                                  "not supported")
            self.together = self.model in (0x06, 0x07) and kind in (4, 5)  # set up to light colors and whites at once
        except BaseException:
            self.sock.close()
            raise

    def state(self):
        """The 14 bytes of its state. Newer ones also send it unasked, and an answer to ON or OFF may come before it."""
        self.sock.settimeout(1.5)
        data, end = b"", time.monotonic() + 1.5
        self.sock.sendall(QUERY)
        while time.monotonic() < end and len(data) < 1000:
            more = self.sock.recv(200)
            if not more:
                raise ConnectionError("The connection has ended")
            data += more
            for at in range(len(data) - 13):
                found = data[at:at + 14]
                if found[0] == 0x81 and found[2] in (0x23, 0x24) and sum(found[:13]) & 255 == found[13]:
                    return found
        raise TimeoutError("The light does not answer")

    def color(self, color, whites=(0, 0), choice=COLORS):
        self.sock.sendall(message(self.model, color, whites, BOTH if self.together else choice))

    def effect(self, pattern, delay):
        """One of its own effects, at the end only: whether it stores that is not known."""
        if pattern not in EFFECTS or not 1 <= delay <= 31:
            raise ValueError("This message is not allowed")
        dimmed = self.version >= MODELS[self.model][2]
        self.sock.sendall(_summed(0x38, pattern, delay, 100) if dimmed else _summed(0x61, pattern, delay, 0x0F))

    def close(self):
        self.sock.close()


def lights(address, port):
    mac = _who(address)
    lamp = Lamp(address, port)
    lamp.close()
    kind, code = MODELS[lamp.model][0], f"{lamp.model:02X}"
    return [{"id": store.ident("magichome", mac), "family": "magichome", "address": address, "port": port, "name": "Magic Home light",
             "count": 1, **({"length": 60} if lamp.model in LAMPS else {"length": 5000, "zone": 100}),
             "serial": mac, "firmware": str(lamp.version), "facts": [
                 ["Model code", code], ["Model", kind, "flux_led's list of models"], ["Firmware", str(lamp.version)], ["Hardware address", mac]]}]


class Light(NetworkLight):
    curve = LINEAR
    rate, calm, asks = 1., 6, True
    settle = 4      # seconds until it is asked whether it shows our colors: it fades to them
    lamp = None

    def open(self):
        if store.ident("magichome", _who(self.entry["address"])) != self.entry["id"]:
            raise net.Refused("Another light has this address now. Search again")
        self.lamp = Lamp(self.entry["address"], self.entry["port"])
        now = self.first = self.lamp.now
        self.on, self.obeys = now[2] == 0x23, False
        return self._state(now)

    @staticmethod
    def _state(now):
        return {"on": now[2] == 0x23, "pattern": now[3], "speed": now[5], "color": list(now[6:9]), "whites": [now[9], now[11]], "choice": now[12]}

    def check(self):
        start = time.monotonic()
        now = self.lamp.state()
        self.measured(time.monotonic() - start)
        self.on = now[2] == 0x23
        if self.sent and not self.obeys:  # nobody has tried this form on every model
            same = (now[3], now[6:9]) == (self.first[3], self.first[6:9])
            self.obeys = not same or now[6:9] == self.sent.translate(LINEAR)
            self.state = "Lit" if self.obeys else "Does not take colors that are not stored, so it can't be lit"
        return self._state(now)

    def away(self, state):
        return SWITCHED_OFF if not state["on"] else CHOSEN if state["pattern"] not in STATICS else ""

    def shows(self, state, frame):
        return state["on"] and state["pattern"] in STATICS and state["color"] == list(frame.translate(LINEAR))

    def show(self, frame):
        if not self.on:
            self.lamp.sock.sendall(ON)
            self.on = True
        self.lamp.color(tuple(frame.translate(LINEAR)))

    def restore(self, before):
        """`before` is from a file, and message() and effect() check it like everything else. What it showed can't be given back if that
        was a pattern made in the app or music."""
        color, whites, choice = before["color"], before["whites"], before["choice"]
        if before["pattern"] in STATICS:
            if choice not in (COLORS, WHITES):  # old ones don't say it
                choice = WHITES if any(whites) and not any(color) else COLORS
            self.lamp.color(color, whites, choice)
        elif before["pattern"] in EFFECTS:
            self.lamp.effect(before["pattern"], min(max(before["speed"], 1), 31))
        if not before["on"]:
            self.lamp.sock.sendall(OFF)

    def shut(self):
        if self.lamp:
            self.lamp.close()
            self.lamp = None
