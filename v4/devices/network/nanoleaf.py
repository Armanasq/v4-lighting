"""Nanoleaf panels, lines, strips and lamps through Nanoleaf's own Open API: a key over HTTP, then a stream of colors over UDP.

Sources: "Nanoleaf Light Panels Open API Documentation" (3.2.6.2 and 5.7 streaming, 3.3 layout) and "Nanoleaf Matter WiFi Essentials
Open API Documentation", nanoleaf.atlassian.net/wiki/spaces/nlapid. The stream is started with the command "display", which shows
without saving. It "must not" be faster than ten frames per second, and brightness counts in every mode, so it stays as the user set it.
The light has no encryption: its key is a part of the address of every request. It can't prove who it is before it has the key: its serial
number is told only to those who have one, and the id in its mDNS answer can be repeated by anyone. So its hardware address is compared
each time a connection is made, before anything is sent. Whoever copies that address too is not noticed.
"""
import json
import math
import re
import struct
import sys
import time

from . import net, store
from .wled import MILLIMETRES, SIZE  # noqa: F401, the same guess for strips
from ..base import WRITTEN
from .light import CHOSEN, OFF, NetworkLight

NAME, SERVICE, PORT, NEEDS = "Nanoleaf", "_nanoleafapi._tcp.local", 16021, ("address", "button")
HINT = ("Hold the power button of the light for 5 to 7 seconds until its LED flashes, or press Connect to API in the settings of the light "
        "in the Nanoleaf app. Then add it within 30 seconds.")
WARNING = ("These lights have no encryption, so whoever listens to your network or " + (
    "takes over the address of the light" if sys.platform == "win32" else "copies the hardware address of the light") + " can get its key.")
STRANGER = "Another device has the address of this light now. Remove the light and add it again"
SOURCE = "the light"
RATE = 9.       # frames per second. Ten are the limit, and a network can bring them closer together
ONE_PACKET = 180  # lights in one frame, so that it fits into one packet of a network
UNIT = 1.5      # millimetres: a Shapes hexagon has a side of 67 units and of 10 cm
DARK = 1, 12, 16, 19, 20  # shape types without a light: rhythm, controllers, connectors
_KEY = re.compile("[A-Za-z0-9]{8,100}")


def found(service):
    """Without a serial, so that no stranger who uses its name gets the key sent to another address."""
    return {"name": service["name"], "serial": ""}


def neighbor(address):
    """The hardware address behind a local address that was just used, or "". ponytail: Windows needs SendARP() of iphlpapi for this."""
    try:
        with open("/proc/net/arp", encoding="ascii") as file:
            lines = [line.split() for line in file][1:]
    except OSError:
        return ""
    return next((line[3] for line in lines if line[0] == address and int(line[2], 16) & 2), "")  # 2: it answered


class Web(net.Http):
    """The web interface of one light, that sends nothing if another device has its address."""
    def __init__(self, address, port, key):
        super().__init__(address, port)
        self.known = key.get("hardware")

    def connect(self, timeout):
        super().connect(timeout)  # opens the connection and sends nothing yet
        if self.known and neighbor(self.address) != self.known:
            self.close()
            raise net.Refused(STRANGER)


def pair(address, port, token=""):
    """(door, key). Works only for 30 seconds after the button was pressed."""
    web = net.Http(address, port)
    try:
        key = net.text(net.part(web.ask("POST", "/api/v1/new")).get("auth_token"), 100)
        if not _KEY.fullmatch(key):
            raise ValueError("The light did not give a key")
        return "nanoleaf:" + About(web, key).serial, {"key": key, "hardware": neighbor(address)}
    except net.Refused:
        raise net.Refused(HINT) from None
    finally:
        web.close()


def unpair(address, port, key):
    """Ends the key in the light. Returns what the user should know if that did not work, or ""."""
    web = Web(address, port, key)
    try:
        web.ask("DELETE", "/api/v1/" + key["key"])
    except net.TROUBLE as error:
        if not isinstance(error, net.Refused) or str(error) == STRANGER:  # otherwise the light does not know this key any more
            return "The light could not be reached, so its key stays valid there until you reset it"
    finally:
        web.close()
    return ""


class About:
    """What a light tells about itself."""
    def __init__(self, web, key):
        if not _KEY.fullmatch(key):
            raise net.Refused("The key for this light is missing. Add it again")
        self.web, self.path = web, f"/api/v1/{key}/"
        self.said = net.part(web.ask("GET", self.path))
        self.serial = net.text(self.said.get("serialNo"), 40)
        if self.said.get("manufacturer") != "Nanoleaf" or not self.serial:
            raise ValueError("This is not a Nanoleaf light")

    def panels(self):
        """{number: place in millimetres, y down} of the panels, or of the LEDs of a strip, which have no place."""
        layout = net.part(self.said, "panelLayout")
        if not layout:
            try:
                count = net.part(self.web.ask("GET", self.path + "length")).get("numLEDs")
            except net.Refused:
                raise
            except ValueError:  # only strips know this path
                count = 1
            return dict.fromkeys(range(int(net.number(count, 1, store.MOST))))
        turn = -math.radians(net.number(net.part(layout, "globalOrientation").get("value"), 0, 360, 0))
        found = {}
        for panel in net.part(layout, "layout", "positionData", kind=list)[:1000]:
            if net.part(panel).get("shapeType") not in DARK:
                x, y = (UNIT * net.number(net.part(panel).get(axis), -30000, 30000) for axis in "xy")
                place = [round(x * math.cos(turn) - y * math.sin(turn), 1), -round(x * math.sin(turn) + y * math.cos(turn), 1)]
                found.setdefault(int(net.number(panel.get("panelId"), 0, 65535)), place)
        if not found:
            raise ValueError("No panel is connected to it")
        return found

    def shows(self):
        """(on, kind of color, name of the effect)"""
        state, effect = net.part(self.said, "state"), net.part(self.said, "effects").get("select")
        if "panelLayout" not in self.said:
            try:
                effect = self.web.ask("GET", self.path + "effects/select")
            except json.JSONDecodeError as error:  # the document shows it without quotes
                effect = error.doc
        return net.part(state, "on").get("value") is True, net.text(state.get("colorMode")), net.text(effect, 200)


def lights(address, port, door, key):
    web = Web(address, port, key)
    try:
        about = About(web, key["key"])
        panels = about.panels()
    finally:
        web.close()
    name, model, version = (net.text(about.said.get(field), 40) for field in ("name", "model", "firmwareVersion"))
    entry = {"id": store.ident("nanoleaf", about.serial), "family": "nanoleaf", "address": address, "port": port, "door": door, "count": len(panels),
             "length": max(60, round(len(panels) * MILLIMETRES)), "name": name or "Nanoleaf", "serial": about.serial, "firmware": version,
             "parts": list(panels)}
    if None not in panels.values() and len(panels) > 1:
        entry["points"] = list(panels.values())
        entry["length"] = max(60, round(max(max(line) - min(line) for line in zip(*panels.values()))))
    entry["facts"] = [[key, value] for key, value in (("Name", name), ("Model", model), ("Panels" if "points" in entry else "Lights", str(len(panels))),
                                                      ("Firmware", version), ("Serial number", about.serial)) if value]
    return [entry]


class Light(NetworkLight):
    proof = WRITTEN
    fps, rate, repeat, keep, delay = 40, RATE, 1, 2, .05  # the middle of a change of 0.1 s
    web = udp = None
    settle = 1  # seconds until it is asked whether it shows our colors, so that a change by someone else is noticed from then on
    spoke = 0.  # when the last packet left
    ours = None  # the kind of color and the effect that it tells while it shows the stream

    def open(self):
        address = self.entry["address"]
        self.web = Web(address, self.entry["port"], self.key)
        about = self._about()
        if list(about.panels()) != self.entry["parts"]:
            raise net.Refused("Its panels have changed. Add it again")
        self.packets = -(-self.entry["count"] // ONE_PACKET)
        self.rate = RATE / self.packets
        return self._state(about)

    def _state(self, about):
        self.on, mode, effect = about.shows()
        state = net.part(about.said, "state")
        return {"on": self.on, "mode": mode, "effect": effect, **{
            name: net.number(net.part(state, name).get("value"), 0, 10000, 0) for name in ("hue", "sat", "ct")}}

    def _start(self):
        """Begin the stream, which nothing saves."""
        said = net.part(self.web.ask("PUT", self.path + "effects", {"write": {"command": "display", "animType": "extControl", "extControlVersion": "v2"}}))
        self.udp = net.udp(self.entry["address"], int(net.number(said.get("streamControlPort"), 1, 65535, 60222)))
        self.ours = self._about().shows()[1:]

    def _about(self):
        about = About(self.web, net.text(self.key.get("key"), 100))
        if self.entry["door"] != "nanoleaf:" + about.serial:
            raise net.Refused("Another light has this address now. Add it again")
        self.path = about.path
        return about

    def check(self):
        start = time.monotonic()
        about = self._about()
        self.measured(time.monotonic() - start)
        state, before = self._state(about), self.recall()
        if not state["on"] and self.known.on and before and self._streams(state):
            state = {**before, "on": False}  # switched off elsewhere. When it is switched on there again, it should not show the end of our stream
            self.restore(state)
        return state

    def _streams(self, state):
        return (state["mode"], state["effect"]) == self.ours or "extcontrol" in state["effect"].lower()

    def away(self, state):
        return OFF if not state["on"] else "" if self._streams(state) else CHOSEN

    def shows(self, state, frame):
        return self._streams(state)

    def show(self, frame):
        if not self.udp:
            self._start()
        for start in range(0, len(self.entry["parts"]), ONE_PACKET):
            parts = self.entry["parts"][start:start + ONE_PACKET]
            time.sleep(max(0., self.spoke + 1 / RATE - time.monotonic()))  # the limit is one of packets, also of those of one picture
            self.udp.send(struct.pack(">H", len(parts)) + b"".join(
                struct.pack(">H3BBH", number, *frame[3 * i:3 * i + 3], 0, self.packets) for i, number in enumerate(parts, start)))
            self.spoke = time.monotonic()
        if not self.on:
            self._set(on=True)
            self.on = True

    def _set(self, **values):
        self.web.ask("PUT", self.path + "state", {name: {"value": value} for name, value in values.items()})

    def restore(self, before):
        if not before["on"]:
            self._set(on=False)
        if before["mode"] == "hs":
            self._set(hue=before["hue"], sat=before["sat"])
        elif before["mode"] == "effect" and not before["effect"].startswith("*"):
            self.web.ask("PUT", self.path + "effects", {"select": before["effect"]})
        else:  # a white, or a picture that some app showed without saving it: nobody can call that back
            self._set(ct=before["ct"] or 4000)
        if not before["on"]:
            self._set(on=False)  # nobody says whether a color switches it on

    def shut(self):
        for one in (self.web, self.udp):
            if one:
                one.close()
        self.web = self.udp = None
