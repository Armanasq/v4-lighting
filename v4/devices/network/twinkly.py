"""Twinkly lights with their own Wi-Fi: every LED in real time.

Source: xled-docs.readthedocs.io, "Protocol details" and "REST API", worked out by the xled project; Twinkly itself publishes nothing.
In real-time mode nothing is saved, and it ends by itself some seconds after the last frame. Brightness stays as the user set it.
Only one program can be logged in at a time. When Twinkly's app logs in, its user wants the lights, so they are left alone for a while.
"""
import base64
import os
import re
import struct
import time

from . import net, store
from ..base import WRITTEN
from .light import CHOSEN, OFF, NetworkLight

NAME, PORT, NEEDS = "Twinkly", 80, ("address",)
HINT = "Twinkly lights need no pairing. Only one app can use them at a time, so Twinkly's own app is logged out while they are lit from here."
WARNING = "If this computer crashes or loses its power while they are lit, these lights play their movie from then on, whatever they showed before."
SOURCE = "the light"
SIZE = "assumed, for 8 cm between two LEDs, until you set it on the desk"
PROBE = "broadcast", 5555, b"\x01discover", 0
FRAMES = 7777   # the UDP port of real-time mode
AWAY = 300      # seconds for which the lights belong to another app that logged in
TAKEN = "Another app, such as Twinkly's own, is using it. Trying again in 5 minutes"


def heard(data):
    if data[4:6] != b"OK":
        return None
    name = net.text(data[6:].split(b"\0")[0].decode("utf-8", "replace"), 40)
    number = re.fullmatch("Twinkly_([0-9A-F]{6})", name)
    return {"name": name or "Twinkly", "serial": number[1] if number else ""}


class Web:
    """The web interface of one light."""
    def __init__(self, address, port):
        self.http = net.Http(address, port)
        about = self.ask("GET", "gestalt")
        self.mac = net.text(about.get("mac"), 20).upper()
        if not re.fullmatch("[0-9A-F]{2}(:[0-9A-F]{2}){5}", self.mac):
            raise ValueError("This is not a Twinkly light")
        self.serial = self.mac.replace(":", "")[-6:]  # as it calls itself when it is searched
        self.about, self.count = about, int(net.number(about.get("number_of_led"), 1, store.MOST))
        self.white = about.get("led_profile") == "RGBW"
        if about.get("led_profile") not in ("RGB", "RGBW"):
            raise ValueError("Only Twinkly lights in full color are supported, not those with two kinds of white")
        self.version = net.text(self.ask("GET", "fw/version").get("version"), 20)
        first = about.get("fw_family", "D") == "D"
        numbers = [int(n) for n in re.findall("[0-9]+", self.version)]
        self.format = 1 if first else 2 if numbers < [2, 4, 14] else 3
        if first and self.count > 255:
            raise ValueError("It has more LEDs than its kind of real-time mode can address")

    def ask(self, method, path, body=None):
        said = net.part(self.http.ask(method, "/xled/v1/" + path, body, limit=1 << 20))
        if said.get("code", 1000) != 1000:
            raise ValueError("The light refuses this")
        return said

    def login(self):
        """Throws out whoever was logged in. Returns the seconds for which it lasts."""
        said = self.ask("POST", "login", {"challenge": base64.b64encode(os.urandom(32)).decode()})
        text = net.text(said.get("authentication_token"), 40)
        self.token = base64.b64decode(text, validate=True)
        if len(self.token) != 8:
            raise ValueError("The light sent a key that makes no sense")
        self.http.headers["X-Auth-Token"] = text
        self.ask("POST", "verify", {"challenge-response": net.text(said.get("challenge-response"), 60)})
        return net.number(said.get("authentication_token_expires_in"), 60, 1e7, 14400)


def packets(form, token, count, colors):
    """The datagrams of one frame."""
    if form == 1:
        return [b"\1" + token + bytes((count,)) + colors]
    if form == 2:
        return [b"\2" + token + b"\0" + colors]
    return [b"\3" + token + struct.pack(">HB", 0, at // 900) + colors[at:at + 900] for at in range(0, len(colors), 900)]


def lights(address, port):
    web = Web(address, port)
    try:
        web.login()
        layout = web.ask("GET", "led/layout/full")
    finally:
        web.http.close()
    name = net.text(web.about.get("device_name"), default="Twinkly")
    entry = {"id": store.ident("twinkly", web.serial), "family": "twinkly", "address": address, "port": port, "name": name, "count": web.count,
             "length": min(20000, max(80, web.count * 80)), "serial": web.serial, "firmware": web.version}
    places = net.part(layout, "coordinates", kind=list)
    facts = [["Name", name], ["Product", net.text(web.about.get("product_code"), 40)], ["LEDs", f"{web.count} {web.about['led_profile']}"],
             ["Firmware", web.version], ["Hardware address", web.mac]]
    if layout.get("source") in ("2d", "3d") and len(places) == web.count > 1:  # seen from the front
        entry["points"] = [[1000 * net.number(net.part(place).get("x"), -100, 100), -1000 * net.number(net.part(place).get("y"), -100, 100)] for place in places]
        entry["length"] = 1500
        facts += [["Places", "as Twinkly's app measured them"], ["Size", "1.5 m", "assumed, for it does not tell its size"]]
    entry["facts"] = [fact for fact in facts if fact[1]]
    return [entry]


class Light(NetworkLight):
    proof = WRITTEN
    fps, keep = 60, .8
    settle = 1  # seconds until it is asked for its mode, so that a change by someone else is noticed from then on
    web = udp = None

    def open(self):
        address = self.entry["address"]
        self.web = web = Web(address, self.entry["port"])
        if store.ident("twinkly", web.serial) != self.entry["id"]:
            raise net.Refused("Another light has this address now. Search again")
        if web.count != self.entry["count"]:
            raise net.Refused(f"It has {web.count} LEDs now, not {self.entry['count']}. Add it again")
        self.rate = net.number(web.about.get("frame_rate"), 1, 60, 20)
        self.delay = 1 / self.rate
        self._login()
        self.udp = net.udp(address, FRAMES)
        return self._state()

    def _state(self):
        state = {"mode": net.text(self._ask("GET", "led/mode").get("mode"), 20)}
        if state["mode"] == "effect":
            state["effect_id"] = int(net.number(self._ask("GET", "led/effects/current").get("effect_id"), 0, 1000))
        self.live = state["mode"] == "rt" and self.sent is not None  # otherwise show() starts it, also if it ended because no frame came through
        return state

    def _login(self):
        self.until = time.monotonic() + self.web.login() / 2

    def _ask(self, *what):
        try:
            return self.web.ask(*what)
        except net.Refused:
            self.forget()  # what it shows now is what its user chose there
            raise net.Refused(TAKEN) from None

    def lost(self, error):
        super().lost(error)
        if str(error) == TAKEN:
            self.retry = time.monotonic() + AWAY

    def check(self):
        start = time.monotonic()
        state = self._state()
        self.measured(time.monotonic() - start)
        if start > self.until:
            self._login()
        return state

    def away(self, state):
        """It goes back to its movie by itself when no frame comes, so that is nobody's choice."""
        return OFF if state["mode"] == "off" else "" if state["mode"] in ("rt", "movie", "") else CHOSEN

    def shows(self, state, frame):
        return None if state["mode"] == "movie" else state["mode"] == "rt"

    def show(self, frame):
        if not self.live:
            self._ask("POST", "led/mode", {"mode": "rt"})
            self.live = True
        if self.web.white:
            parts = [(min(frame[i:i + 3]), frame[i:i + 3]) for i in range(0, len(frame), 3)]
            frame = bytes(v for white, color in parts for v in (white, *(c - white for c in color)))
        for packet in packets(self.web.format, self.web.token, self.web.count, frame):
            self.udp.send(packet)

    def restore(self, before):
        self._ask("POST", "led/mode", {**before, "mode": "movie" if before["mode"] in ("rt", "") else before["mode"]})

    def shut(self):
        if self.web:
            self.web.http.close()
        if self.udp:
            self.udp.close()
        self.web = self.udp = None
