"""Govee lights over Wi-Fi, with Govee's own "LAN API": one color for the whole light.

Source: app-h5.govee.com/user-manual/wlan-guide, "How to use the LAN API". A light listens to a scan sent to the group
239.255.255.250, port 4001, and to commands on port 4003. It answers on port 4002 of this computer, whatever port was used to ask.
Only three commands are ever sent to it: turn, colorwc and the question devStatus. Its brightness stays as the user set it.
Stored: not known. The guide does not say whether a light keeps each color in its memory, and has no live mode, so it gets few.
The guide names no pace. Projects that use it lose commands that follow each other within 0.12 to 0.25 s, so there is a gap.
A light does not say who it is when it is asked for its state, so if the router gives its address to another Govee light, that one
is lit until the user presses Search. Govee's app can run scenes that the state does not tell, so they can't be given back.
"""
import json
import socket
import sys
import threading
import time

from . import discovery, net, store
from ..base import WRITTEN
from .light import CLOSED, OFF, NetworkLight

NAME, PORT, NEEDS = "Govee", 4003, ("address",)
HINT = "In the Govee Home app open the light, its settings, and switch on LAN Control. Then press Search."
WARNING = ("Slow: one color per second. Nobody has published whether these lights store every color in their memory, so prefer calm pictures. "
           "A color that you choose in Govee's app meanwhile is replaced by the next one from here, as the light does not say who chose it. " + CLOSED)
SOURCE = "the light"
GROUP, ANSWERS = ("239.255.255.250", 4001), 4002
GAP = .25       # seconds between two messages
BLACK_BODY = [(2000, (255, 137, 14)), (3000, (255, 180, 107)), (4500, (255, 219, 186)), (6500, (255, 249, 253)), (9000, (214, 225, 255))]  # as sRGB
_answers = threading.Lock()  # only one program, and one light of ours, can listen on that port


def message(command, **data):
    return json.dumps({"msg": {"cmd": command, "data": data}}, separators=(",", ":")).encode()


PROBE = *GROUP, message("scan", account_topic="reserve"), ANSWERS


def _data(answer, command):
    """What a light said, or {} if this is something else."""
    said = net.part(net.parse(answer), "msg")
    return net.part(said, "data") if said.get("cmd") == command else {}


def heard(answer):
    said = _data(answer, "scan")
    number, model = net.text(said.get("device"), 40), net.text(said.get("sku"), 20)
    return {"name": f"Govee {model}".strip(), "serial": number, "firmware": net.text(said.get("wifiVersionSoft"), 20)} if number else None


def lights(address, port):
    """A light tells its model and number only in answer to a scan, so the whole network is asked, as in a search."""
    item = next((item for item in discovery.search({"govee": sys.modules[__name__]}, 2) if item["address"] == address), None)
    if not item:
        raise ValueError("No Govee light answers at this address. " + HINT)
    return [{"id": store.ident("govee", item["serial"]), "family": "govee", "address": address, "port": port, "name": item["name"], "count": 1,
             "length": 60, "serial": item["serial"], "firmware": item["firmware"],
             "facts": [[name, value] for name, value in (("Model", item["name"]), ("Wi-Fi firmware", item["firmware"]), ("Number", item["serial"])) if value]}]


def status(address, port):
    """{"on", "color", "kelvin"} of a light."""
    with _answers, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("", ANSWERS))
        except OSError:
            raise net.Refused("Another program on this computer uses port 4002, on which Govee lights answer") from None
        sock.sendto(message("devStatus"), (address, port))
        end = time.monotonic() + .8
        while (left := end - time.monotonic()) > 0:
            sock.settimeout(left)
            answer, (source, _) = sock.recvfrom(4096)
            said = _data(answer, "devStatus") if source == address else {}
            if said:
                color = net.part(said, "color")
                return {"on": net.number(said.get("onOff"), 0, 1) == 1, "color": [int(net.number(color.get(c), 0, 255)) for c in "rgb"],
                        "kelvin": int(net.number(said.get("colorTemInKelvin"), 0, 20000, 0))}
    raise TimeoutError("The light does not answer")


def white(color, kelvin):
    """Whether a light that tells both shows the white of this temperature. The guide: for any temperature but 0 "the device will convert the
    color temperature value into the color value of red, green and blue", so what it tells as r, g, b must then be near that white."""
    if not kelvin or min(color) == max(color):  # no hue that speaks against the temperature
        return kelvin > 0
    low, high = next((pair for pair in zip(BLACK_BODY, BLACK_BODY[1:]) if kelvin <= pair[1][0]), BLACK_BODY[-2:])
    part = (kelvin - low[0]) / (high[0] - low[0])
    return all(abs(a + part * (b - a) - c) < 60 for a, b, c in zip(low[1], high[1], color))


class Light(NetworkLight):
    proof = WRITTEN
    rate, calm, delay, asks = 1., 6, .05, True
    udp, spoke = None, 0.

    def _pause(self):
        time.sleep(max(0., self.spoke + GAP - time.monotonic()))

    def _send(self, command, **data):
        self._pause()
        self.udp.send(message(command, **data))
        self.spoke = time.monotonic()

    def _status(self):
        self._pause()
        start = time.monotonic()
        try:
            said = status(self.entry["address"], self.entry["port"])
        finally:
            self.spoke = time.monotonic()  # not before: it may have waited for the port
        self.measured(time.monotonic() - start)
        return said

    def open(self):
        self.udp = net.udp(self.entry["address"], self.entry["port"])
        self.spoke = time.monotonic()  # it may just have been given back, by another run even
        self.found = self._status()
        self.on = self.found["on"]
        return self.found

    def _color(self, color, kelvin=0):
        self._send("colorwc", color=dict(zip("rgb", color)), colorTemInKelvin=kelvin)

    def show(self, frame):
        if any(frame):
            if not self.on or self.known.tries:
                self._send("turn", value=1)
            self._color(frame)
        else:
            self._send("turn", value=0)
        self.on = any(frame)
        self.looked = time.monotonic() - 14  # no command is confirmed, so ask in a second whether it arrived

    def check(self):
        now = self._status()
        self.on = now["on"]
        self.again = int(self.sent is not None and not self.shows(now, self.sent) and self.known.tries < 2)  # some may tell another color
        return now

    def away(self, state):
        return "" if state["on"] else OFF  # a white chosen in Govee's app can't be told from an old temperature beside our color, see white()

    def shows(self, state, frame):
        return state["on"] == any(frame) and (not state["on"] or state["color"] == list(frame))

    def restore(self, before):
        color = [min(255, max(0, int(v))) for v in before["color"]]
        kelvin = min(9000, max(2000, before["kelvin"])) if white(color, before["kelvin"]) else 0
        for _ in range(2):  # a command can be lost
            if self.known.frame is not None or before != self.found:  # otherwise nothing was changed
                self._send("turn", value=1) if before["on"] and not self.on else None
                self._color(color, kelvin)
            if not before["on"]:
                self._send("turn", value=0)
            now = self._status()
            if now["on"] == before["on"] and (kelvin and now["kelvin"] == kelvin or now["color"] == color):
                break

    def shut(self):
        if self.udp:
            self.udp.close()
            self.udp = None
