"""TP-Link Kasa lamps and strips with colors, those that need no account: JSON over TCP, disguised with a fixed XOR.

Sources: python-kasa 44bf98c8c2b5 (GPL-3.0-or-later): kasa/transports/xortransport.py (the disguise and the 4 bytes of length before it),
kasa/discover.py L327-345 and L421-425 (the search), kasa/iot/iotbulb.py L284-429 (the state while on and off, and the color message),
kasa/iot/iotlightstrip.py L53-54 (the names for a strip), kasa/iot/iotdevice.py L745-763 (which device is what); OpenRGB a4d6ce2,
KasaSmartController.cpp and .h (GPL-2.0-or-later) by Devin Wendt. TP-Link describes none of it.

Sent are get_sysinfo and the one message that changes the light. No source says whether a lamp stores each color, and one that is off does tell
the color it will come back with, so it gets one per second at most. Lamps of the Tapo kind and newer firmware want the TP-Link account and do
not answer here. get_sysinfo also tells the place of the home if the Kasa app stored it: that is dropped and never written down.
ponytail: a strip shows one color, as both sources reach its zones only through effects.
"""
import json
import re
import socket
import struct
import time

from ..base import WRITTEN
from . import net, store
from .light import CHOSEN, OFF, NetworkLight, hsv

NAME, PORT, NEEDS = "TP-Link Kasa", 9999, ("address",)
HINT = "Kasa lamps and strips with colors (KL and LB models) that the Kasa app has set up need no pairing. Tapo lights do not work here."
WARNING = ("Slow: one color per second. Whether a lamp stores every color in its memory is not known, so it gets one still picture until you allow more. "
           "One that was off may show our last color when you switch it on.")
SOURCE = "Kasa light"
MOST = 1 << 16      # bytes of an answer
FADE = 300          # milliseconds
ABOUT = {"system": {"get_sysinfo": {}}}
LAMP = "smartlife.iot.smartbulb.lightingservice", "transition_light_state"
STRIP = "smartlife.iot.lightStrip", "set_light_state"
RANGES = {"hue": (0, 360), "saturation": (0, 100), "brightness": (0, 100), "color_temp": (0, 9000)}
_ID = re.compile(r"[0-9A-Fa-f]{12,60}")


def hide(message):
    """The disguise: each byte is mixed with the one before it as it was sent."""
    key, data = 0xAB, bytearray(json.dumps(message, separators=(",", ":")).encode())
    for i, value in enumerate(data):
        key = data[i] = key ^ value
    return bytes(data)


def reveal(data):
    return bytes(value ^ before for value, before in zip(data, b"\xAB" + data))


PROBE = "broadcast", PORT, hide(ABOUT), 0


def about(answer):
    """What a device says about itself, or {} if it is no lamp with colors."""
    said = net.part(answer, "system", "get_sysinfo")
    kind = said.get("type", said.get("mic_type"))
    return said if "smartbulb" in net.text(kind).lower() and said.get("is_color") == 1 and _ID.fullmatch(net.text(said.get("deviceId"), 64)) else {}


def heard(data):
    said = about(net.parse(reveal(data)))
    return {"name": net.text(said.get("alias"), default="Kasa light"), "serial": said["deviceId"]} if said else None


def color(frame):
    """The values for one color. A color with less than half a percent is dark."""
    hue, saturation, value = hsv(frame)
    level = round(100 * value)
    return {"on_off": 1, "hue": round(360 * hue) % 360, "saturation": round(100 * saturation), "color_temp": 0, "brightness": level} if level else {"on_off": 0}


class Lamp:
    """The messages to one lamp and its answers, over one kept connection."""
    def __init__(self, address, port):
        self.sock = socket.create_connection((net.local(address), port), 1.5)
        try:
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.said = self.about()
        except BaseException:
            self.close()
            raise

    def _read(self, count, end):
        data = b""
        while len(data) < count:
            self.sock.settimeout(max(.01, end - time.monotonic()))
            more = self.sock.recv(count - len(data))
            if not more:
                raise ConnectionResetError("The light closed the connection")
            data += more
        return data

    def ask(self, message):
        data, end = hide(message), time.monotonic() + 1.5
        self.sock.settimeout(1.5)
        self.sock.sendall(struct.pack(">I", len(data)) + data)
        size, = struct.unpack(">I", self._read(4, end))
        if size > MOST:
            raise ValueError("The answer is too long")
        return net.parse(reveal(self._read(size, end)))

    def about(self):
        said = about(self.ask(ABOUT))
        if not said:
            raise ValueError("This Kasa device has no colors")
        self.module, self.method = STRIP if "length" in said else LAMP
        return said

    def set(self, values):
        """`ignore_default`: without it a lamp that is off comes back with its own color instead of this one."""
        # A strip has no time for the change (iotbulb.py: "Light strips do not support this feature")
        more = {} if self.method == STRIP[1] else {"transition_period": FADE}
        answer = net.part(self.ask({self.module: {self.method: {**values, **more, "ignore_default": 1}}}), self.module, self.method)
        if answer.get("err_code") != 0:
            raise ValueError("The light refuses this")

    def close(self):
        self.sock.close()


def state(said):
    """What it shows. One that is off tells the color that it comes back with."""
    now = net.part(said, "light_state")
    on = now.get("on_off") == 1
    now = now if on else net.part(now, "dft_on_state")
    found = {name: int(net.number(now[name], *RANGES[name])) for name in RANGES if type(now.get(name)) in (int, float)}
    return {"on": on, "own": now.get("mode", "normal") != "normal" or net.part(said, "lighting_effect_state").get("enable") == 1, **found}


def lights(address, port):
    lamp = Lamp(address, port)
    lamp.close()
    said = lamp.said
    model, firmware = net.text(said.get("model"), 40), net.text(said.get("sw_ver"), 40)
    return [{"id": store.ident("kasa", said["deviceId"]), "family": "kasa", "address": address, "port": port, "count": 1, "length": 60,
             "name": net.text(said.get("alias"), default="Kasa light"), "serial": said["deviceId"], "firmware": firmware,
             "facts": [[key, value] for key, value in (("Model", model), ("Firmware", firmware)) if value]}]


class Light(NetworkLight):
    proof = WRITTEN
    rate, calm, asks = 1., 6, True
    delay = FADE / 2000
    lamp = None

    def open(self):
        self.lamp = Lamp(self.entry["address"], self.entry["port"])
        if store.ident("kasa", self.lamp.said["deviceId"]) != self.entry["id"]:
            raise net.Refused("Another light has this address now. Search again")
        before = state(self.lamp.said)
        if before["on"] and before["own"]:
            raise net.Refused("It runs an effect or a daily rhythm of its own. Stop that in the Kasa app")
        return before

    def check(self):
        start = time.monotonic()
        said = self.lamp.about()
        self.measured(time.monotonic() - start)
        return state(said)

    def away(self, state):
        return OFF if not state["on"] else CHOSEN if state["own"] or state.get("color_temp") else ""

    def shows(self, state, frame):
        wanted = color(frame)
        if not wanted["on_off"]:
            return not state["on"]
        return state["on"] and not state["own"] and all(state.get(name) == wanted[name] for name in RANGES)

    def show(self, frame):
        self.leaves()
        self.lamp.set(color(frame))

    def restore(self, before):
        own = {name: before[name] for name in (("color_temp", "brightness") if before.get("color_temp") else RANGES) if name in before}
        try:
            if own:
                self.lamp.set({"on_off": 1, **own})
        finally:
            if not before["on"]:
                self.lamp.set({"on_off": 0})

    def shut(self):
        if self.lamp:
            self.lamp.close()
            self.lamp = None
