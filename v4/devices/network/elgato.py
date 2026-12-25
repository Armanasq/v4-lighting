"""Elgato lights in the Wi-Fi: Light Strip (color) and Key Light, Ring Light and relatives (white), through their web interface.

Sources: python-elgato bc4627d950c8 (MIT) by Franck Nijhof, src/elgato/elgato.py L399-472 (PUT /elgato/lights and the range of each value) and
models.py (the answers); OpenRGB a4d6ce2, ElgatoLightStripController.cpp L49-148 (GPL-2.0-or-later) by Monks and DomePlaysHD: a strip gets
stuck on its effects if a color comes too soon, so it waits 150 ms. Elgato describes none of it.

Sent are GET accessory-info, GET lights and PUT lights. No source says whether a light stores each color, so it gets one per second at most.
A white light shows only how bright the picture is, in the white that it has now.
"""
import time

from ..base import WRITTEN
from . import net, store
from .light import CHOSEN, OFF, NetworkLight, hsv

NAME, SERVICE, PORT, NEEDS = "Elgato", "_elg._tcp.local", 9123, ("address",)
HINT = "Elgato lights that are in your Wi-Fi need no pairing. The Light Strip shows colors, the others only how bright the picture is."
WARNING = ("Slow: one color per second. Whether these lights store every color in their memory is not known, "
           "so they get one still picture until you allow more.")
SOURCE = "Elgato light"
RANGES = {"brightness": (0, 100), "hue": (0, 360), "saturation": (0, 100), "temperature": (143, 344)}


def found(service):
    return {"name": service["name"], "serial": ""}  # what it announces is not the number that it tells later


def values(frame, white):
    """What shows one color. A white light gets only the brightness, and keeps its own white."""
    hue, saturation, value = hsv(frame)
    level = round(100 * value)
    if not level:
        return {"on": 0}
    return {"on": 1, "brightness": level, **({} if white else {"hue": round(360 * hue) % 360, "saturation": round(100 * saturation)})}


class Lamp:
    def __init__(self, address, port):
        self.http = net.Http(address, port)
        try:
            said = net.part(self.http.ask("GET", "/elgato/accessory-info"))
            self.serial, self.product = net.text(said.get("serialNumber"), 40), net.text(said.get("productName"), 60)
            self.name, self.firmware = net.text(said.get("displayName")), net.text(said.get("firmwareVersion"), 20)
            if not self.serial or "elgato" not in self.product.lower():
                raise ValueError("This is not an Elgato light")
            self.white = "strip" not in self.product.lower()
        except BaseException:
            self.close()
            raise

    def state(self):
        """What it shows, in numbers. One that runs a scene tells neither a color nor a white."""
        lamps = net.part(self.http.ask("GET", "/elgato/lights"), "lights", kind=list)
        if len(lamps) != 1 or not isinstance(lamps[0], dict):
            raise ValueError("This light has not one part but several, which is not supported")
        now, = lamps
        return {"on": now.get("on") in (1, True), **{name: net.number(now[name], *RANGES[name]) for name in RANGES if type(now.get(name)) in (int, float)}}

    def set(self, state):
        self.http.ask("PUT", "/elgato/lights", {"numberOfLights": 1, "lights": [state]})

    def close(self):
        self.http.close()


def lights(address, port):
    lamp = Lamp(address, port)
    try:
        lamp.state()
    finally:
        lamp.close()
    return [{"id": store.ident("elgato", lamp.serial), "family": "elgato", "address": address, "port": port, "count": 1, "length": 60,
             "name": lamp.name or lamp.product, "serial": lamp.serial, "firmware": lamp.firmware, "mode": "white" if lamp.white else "color",
             "facts": [[key, value] for key, value in (("Model", lamp.product), ("Firmware", lamp.firmware), ("Serial number", lamp.serial)) if value]}]


class Light(NetworkLight):
    proof = WRITTEN
    rate, calm, asks = 1., 6, True
    lamp = None

    def open(self):
        self.lamp = Lamp(self.entry["address"], self.entry["port"])
        if store.ident("elgato", self.lamp.serial) != self.entry["id"]:
            raise net.Refused("Another light has this address now. Search again")
        before = self.lamp.state()
        if before["on"] and not self._plain(before):
            raise net.Refused("It runs a scene. Choose a color in Elgato's app first")
        return before

    @staticmethod
    def _plain(state):
        return "temperature" in state or "hue" in state and "saturation" in state

    def check(self):
        start = time.monotonic()
        state = self.lamp.state()
        self.measured(time.monotonic() - start)
        return state

    def away(self, state):
        return OFF if not state["on"] else CHOSEN if not self._plain(state) or not self.lamp.white and "hue" not in state else ""

    def shows(self, state, frame):
        wanted = values(frame, self.entry.get("mode") == "white")
        if not wanted["on"]:
            return not state["on"]
        return state["on"] and all(abs(state.get(name, -9) - value) < 1 for name, value in wanted.items() if name != "on")

    def show(self, frame):
        self.leaves()
        self.lamp.set(values(frame, self.lamp.white))

    def restore(self, before):
        names = ("temperature",) if "temperature" in before else ("hue", "saturation")
        own = {name: before[name] for name in ("brightness", *names) if name in before}
        try:
            if own:
                self.lamp.set({"on": 1, **own})
        finally:
            if not before["on"]:
                self.lamp.set({"on": 0})

    def shut(self):
        if self.lamp:
            self.lamp.close()
            self.lamp = None
