"""Yeelight lamps and strips with colors, through JSON lines over TCP, which the maker describes itself.

Sources: "Yeelight WiFi Light Inter-Operation Specification" at www.yeelight.com/download/Yeelight_Inter-Operation_Spec.pdf (search 3.1,
messages 4.1, properties table 4-2); python-yeelight 0.7.17 (BSD) by Stavros Korokithakis, main.py L522-560: the search also works when it is
sent to one lamp; OpenRGB a4d6ce2, YeelightController.cpp L195-251 (GPL-2.0-or-later) by Adam Honse: a lamp takes only hue and saturation from
its color, and the brightness goes beside it.

Sent are the search, get_prop, set_scene with a color, a white or a hue, and set_power "off". The maker says that a lamp keeps its state over
a power cut only with set_default, which is never sent; but the Yeelight app has a setting that saves by itself, so it still gets one color
per second at most. That is also what the maker allows: 60 messages a minute. A lamp tells every change by itself, so it is rarely asked.
ponytail: music mode has no such limit, but needs an open port on this computer; the light at the back of a ceiling lamp stays as it is.
"""
import json
import re
import socket
import time

from ..base import WRITTEN
from . import net, store
from .light import CHOSEN, OFF, NetworkLight

NAME, PORT, NEEDS = "Yeelight", 55443, ("address",)
HINT = 'Switch on "LAN Control" for this light in the Yeelight app first. After that it needs no pairing.'
WARNING = ("Slow: one color per second, as Yeelight allows no more. If the Yeelight app is set to keep the last state of the light, "
           "it may store every color, so prefer calm pictures then.")
SOURCE = "Yeelight"
SEARCH = 1982
PROBE = ("239.255.255.250", SEARCH, b'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1982\r\nMAN: "ssdp:discover"\r\nST: wifi_bulb\r\n\r\n', 0)
FADE = 300          # milliseconds; the least is 30
ASK = 14            # seconds between questions, since a lamp tells changes by itself
MOST = 1 << 16      # bytes of a line
TOLD = "power", "bright", "color_mode", "ct", "rgb", "hue", "sat", "flowing"
RANGES = {"bright": (1, 100), "color_mode": (1, 3), "ct": (1700, 6500), "rgb": (0, 0xFFFFFF), "hue": (0, 359), "sat": (0, 100), "flowing": (0, 1)}
_ID = re.compile(r"0x[0-9a-f]{1,16}")


def headers(data):
    """What a lamp says about itself in the answer to the search, or {}."""
    lines = data[:4096].decode("utf-8", "replace").split("\r\n")
    if not lines[0].startswith("HTTP/1.1 200"):
        return {}
    said = {name.strip().lower(): net.text(value, 400) for name, colon, value in (line.partition(":") for line in lines[1:]) if colon}
    return said if _ID.fullmatch(said.get("id", "").lower()) and said.get("location", "").startswith("yeelight://") else {}


def heard(data):
    said = headers(data)
    if not said or "set_rgb" not in said.get("support", "").split():
        return None
    return {"name": net.text(said.get("name"), default="Yeelight"), "serial": said["id"].lower(), "port": _port(said)}


def _port(said):
    port = said["location"].rpartition(":")[2].strip("/")
    return int(port) if port.isascii() and port.isdigit() and 0 < int(port) < 65536 else PORT


def scene(color):
    """The message that shows one color, also on a lamp that is off."""
    top = max(color)
    if not top:
        return "set_power", ["off", "smooth", FADE]
    r, g, b = (round(255 * v / top) for v in color)
    return "set_scene", ["color", r << 16 | g << 8 | b, max(1, round(100 * top / 255))]


def ask_who(address):
    """The answer of one lamp to the search."""
    sock = net.udp(address, SEARCH)
    try:
        for _ in range(2):
            sock.send(PROBE[2])
            try:
                if said := headers(sock.recv(4096)):
                    return said
            except TimeoutError:
                pass
    finally:
        sock.close()
    raise TimeoutError("The light does not answer")


class Lamp:
    """The messages to one lamp. Between answers it tells what has changed, which `now` collects."""
    def __init__(self, address, port):
        self.sock = socket.create_connection((net.local(address), port), 1.5)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buffer, self.number, self.now, self.asked = b"", 0, {}, 0.
        try:
            self.ask()
        except BaseException:
            self.close()
            raise

    def _lines(self, end):
        """All messages that come until `end`; with 0 those that are there."""
        while True:
            while b"\n" in self.buffer:
                line, _, self.buffer = self.buffer.partition(b"\n")
                if line.strip():
                    message = net.parse(line)
                    if isinstance(message, dict):
                        yield message
            left = end - time.monotonic()
            self.sock.settimeout(max(0., left))
            try:
                data = self.sock.recv(4096)
            except (BlockingIOError, TimeoutError):
                return
            if not data:
                raise ConnectionResetError("The light closed the connection")
            self.buffer += data
            if len(self.buffer) > MOST:
                raise ValueError("The answer is too long")

    def _told(self, message):
        if message.get("method") == "props":
            self.now.update({key: value for key, value in net.part(message, "params").items() if key in TOLD})

    def hear(self):
        for message in self._lines(0):
            self._told(message)

    def send(self, method, params):
        self.number = self.number % 1000000 + 1
        self.hear()
        self.sock.settimeout(1.5)
        self.sock.sendall(json.dumps({"id": self.number, "method": method, "params": params}, separators=(",", ":")).encode() + b"\r\n")
        for message in self._lines(time.monotonic() + 1.5):
            self._told(message)
            if message.get("id") == self.number and ("result" in message or "error" in message):
                if "error" in message:
                    if "quota" in net.text(net.part(message, "error").get("message")).lower():
                        raise net.Busy("The light allows no more messages this minute")
                    raise ValueError("The light refuses this")
                return net.part(message, "result", kind=list)
        raise TimeoutError("The light does not answer")

    def ask(self):
        self.asked = time.monotonic()
        values = self.send("get_prop", list(TOLD))
        if len(values) != len(TOLD):
            raise ValueError("The light sent something else than what it was asked")
        self.now = dict(zip(TOLD, values))

    def close(self):
        self.sock.close()


def state(now):
    """What it shows, in numbers. Its own words are all text, and empty for what it does not have."""
    found = {"on": now.get("power") == "on"}
    for name, (low, high) in RANGES.items():
        value = str(now.get(name, ""))
        if value.isascii() and value.isdigit() and low <= int(value) <= high:
            found[name] = int(value)
    return found


def lights(address, port):
    try:
        said = ask_who(address)
    except OSError:
        raise ValueError('No Yeelight answers there. Switch on "LAN Control" for it in the Yeelight app') from None
    port, number, support = _port(said), said["id"].lower(), said.get("support", "").split()
    if not {"set_rgb", "set_scene", "set_power", "get_prop"} <= set(support):
        raise ValueError("This Yeelight has no colors")
    Lamp(address, port).close()
    model, firmware = net.text(said.get("model"), 40), net.text(said.get("fw_ver"), 20)
    name = net.text(said.get("name"), default="Yeelight")
    return [{"id": store.ident("yeelight", number), "family": "yeelight", "address": address, "port": port, "count": 1, "length": 60,
             "name": name, "serial": number, "firmware": firmware,
             "facts": [[key, value] for key, value in (("Model", model), ("Firmware", firmware), ("Number", number)) if value]}]


class Light(NetworkLight):
    proof = WRITTEN
    rate, calm, asks = .9, 6, True     # 54 colors and 5 questions a minute
    delay = FADE / 2000
    lamp = None

    def open(self):
        if store.ident("yeelight", ask_who(self.entry["address"])["id"].lower()) != self.entry["id"]:
            raise net.Refused("Another light has this address now. Search again")
        self.lamp = Lamp(self.entry["address"], self.entry["port"])
        before = state(self.lamp.now)
        if before["on"] and before.get("flowing"):
            raise net.Refused("It runs an effect of its own. Stop that in the Yeelight app")
        return before

    def check(self):
        if time.monotonic() - self.lamp.asked >= ASK:
            start = time.monotonic()
            self.lamp.ask()
            self.measured(time.monotonic() - start)
        else:
            self.lamp.hear()
        return state(self.lamp.now)

    def away(self, state):
        return OFF if not state["on"] else CHOSEN if state.get("flowing") or state.get("color_mode") == 2 else ""

    def shows(self, state, frame):
        method, params = scene(frame)
        if method == "set_power":
            return not state["on"]
        return state["on"] and (state.get("color_mode"), state.get("rgb"), state.get("bright")) == (1, params[1], params[2])

    def show(self, frame):
        self.lamp.hear()  # it tells at once what someone else does, also in the moment since check()
        why = self.away(state(self.lamp.now))
        if why and self.known.on:
            return self.leave(why)
        self.leaves()
        self.lamp.send(*scene(frame))

    def restore(self, before):
        mode, bright = before.get("color_mode"), before.get("bright", 100)
        color = {1: ["color", before.get("rgb")], 2: ["ct", before.get("ct")], 3: ["hsv", before.get("hue"), before.get("sat")]}.get(mode, [None])
        try:
            if None not in color:
                self.lamp.send("set_scene", [*color, bright])
        finally:
            if not before["on"]:
                self.lamp.send("set_power", ["off", "smooth", FADE])

    def shut(self):
        if self.lamp:
            self.lamp.close()
            self.lamp = None
