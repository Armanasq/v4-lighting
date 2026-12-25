"""WiZ lamps and strips with colors (by Philips and others), through JSON messages over UDP.

Source: github.com/sbidy/pywizlight, commit e5a45481383e, MIT: pywizlight/discovery.py L15-61 (search), bulb.py L218-222 and L895-936
(setPilot), L61-62 (the least brightness), bulblibrary.py L150-183 (what a module's name says), rgbcw.py (how much of the white
light goes with a color), utils.py L29-48 and README.md "Signed requests" (the key of newer firmware). WiZ describes none of it itself.

Sent are getSystemConfig, getPilot and setPilot, the message that all apps change the color with. No source says whether a lamp stores
each color, so it gets one per second at most. Firmware 1.39.1 stops answering until its power is cut (issue 222), so it is only asked
who it is. What it showed before comes back: a daily rhythm by "on" and nothing else (README.md L168, L405), and one that was off is given
its own color before it goes off, so that it is not ours when it is switched on again. If it tells none, ours stays its latest.
ponytail: a light of several segments shows one color; bulb.py's "elm" would light each, when someone has one to try it.
"""
import base64
import hashlib
import hmac
import json
import re
import time

from . import net, store
from .light import CHOSEN, CLOSED, LINEAR, OFF, NetworkLight

NAME, PORT, NEEDS = "WiZ", 38899, ("address",)
HINT = "WiZ lights that the WiZ app has set up need no pairing. Some with newer firmware want a key, and say so."
WARNING = ("Slow: one color per second. Whether a lamp stores every color in its memory is not known, so prefer calm pictures. "
           "One that was off may show our last color when you switch it on. " + CLOSED)
SOURCE = "WiZ light"
PROBE = "broadcast", PORT, (b'{"method":"registration","params":{"phoneMac":"AAAAAAAAAAAA","register":false,"phoneIp":"1.2.3.4",'
                            b'"id":"1"}}'), PORT
LEAST = 10       # percent of brightness that every lamp can show; below it the color itself gets darker
WHITE = 128      # of 255: the white light as bright as the colors, as in rgbcw.py
STUCK = "1.39.1"
KEYLESS = ("This light's firmware wants a key. The WiZ app can export your home for local integration as a file. Add the light again "
           "with the udp_signing_key from it")
_MAC, _KEY = re.compile(r"[0-9a-f]{12}"), re.compile(r"[0-9a-fA-F]{32}")


def heard(data):
    mac = net.text(net.part(net.parse(data), "result").get("mac"), 20).lower()
    return {"name": "WiZ light", "serial": mac} if _MAC.fullmatch(mac) else None


def pilot(color):
    """The values of setPilot for one color. The white part of a color comes from the lamp's white light."""
    light = color.translate(LINEAR)
    top, white = max(light), min(light)
    if not top:
        return {"state": False}
    percent = 100 * top / 255
    full = max(percent, LEAST) / 100 * 255
    r, g, b = (round(255 * (v - white) / full) for v in light)
    return {"state": True, "r": r, "g": g, "b": b, "w": round(WHITE * white / full), "dimming": max(LEAST, round(percent))}


class Lamp:
    """The messages to one lamp and its answers."""
    def __init__(self, address, port, key=None):
        self.sock, self.key = net.udp(address, port), None
        try:
            about, signs = self._ask("getSystemConfig")
            self.mac = net.text(about.get("mac"), 20).lower()
            self.module, self.firmware = net.text(about.get("moduleName"), 40), net.text(about.get("fwVersion"), 40)
            if not _MAC.fullmatch(self.mac):
                raise ValueError("This is not a WiZ light")
            kind = (self.module.split("_") + [""])[1]
            if "RGB" not in kind or "DH" in kind:  # two heads would answer with two states
                raise net.Refused("This WiZ device has no colors, or two lamps in one, which is not supported")
            if self.firmware == STUCK:
                raise net.Refused(f"Firmware {STUCK} of WiZ stops until its power is cut when a program lights it. Update it in the WiZ app")
            if signs:
                if not key:
                    raise net.Refused(KEYLESS)
                self.key = bytes.fromhex(key)
            self.now = self.ask("getPilot")
        except BaseException:
            self.sock.close()
            raise

    def _ask(self, method, params=None, again=True):
        """(its answer, whether it signs its answers)"""
        message = {"method": method, "params": params or {}}
        if self.key:
            message["params"] = {**message["params"], "sigTs": int(time.time())}
            text = json.dumps(message["params"], separators=(",", ":")).encode()
            message.update(env="pro", hmac=base64.b64encode(hmac.new(self.key, text, hashlib.sha256).digest()).decode())
        self.sock.settimeout(0)
        try:
            for _ in range(100):  # answers that came too late
                self.sock.recv(4096)
        except BlockingIOError:
            pass
        self.sock.send(json.dumps(message, separators=(",", ":")).encode())
        end = time.monotonic() + .8
        while (left := end - time.monotonic()) > 0:
            self.sock.settimeout(left)
            try:
                answer = net.parse(self.sock.recv(4096))
            except TimeoutError:
                break
            if not isinstance(answer, dict) or answer.get("method") != method:
                continue
            code = net.part(answer, "error").get("code")
            if code == -32605:
                raise net.Refused("This light does not accept the key, or the clock of this computer is wrong. Add it again with the right key")
            if code == -32602 and "hmac" in answer and not self.key:
                raise net.Refused(KEYLESS)
            if "error" in answer:
                raise ValueError("The light refuses this")
            return net.part(answer, "result"), "hmac" in answer
        if again:
            return self._ask(method, params, False)
        raise TimeoutError("The light does not answer")

    def ask(self, method):
        return self._ask(method)[0]

    def set(self, **values):
        try:
            self._ask("setPilot", values, False)
        except TimeoutError:  # it may well have changed, so no hurry to send it again
            raise net.Busy("The light did not confirm") from None

    def close(self):
        self.sock.close()


def lights(address, port, token=""):
    """`token` is the udp_signing_key of the user's WiZ app, for a light that signs its answers."""
    if token and not (isinstance(token, str) and _KEY.fullmatch(token)):
        raise ValueError("The key of WiZ has 32 characters, 0 to 9 and a to f")
    known = next((store.key(door) for door, place in store.doors().items() if door.startswith("wiz:") and place == (address, port)), None)
    lamp = Lamp(address, port, token or (known or {}).get("key"))
    lamp.close()
    entry = {"id": store.ident("wiz", lamp.mac), "family": "wiz", "address": address, "port": port, "count": 1, "length": 60,
             "name": "WiZ light", "serial": lamp.mac, "firmware": lamp.firmware,
             "facts": [["Module", lamp.module], ["Firmware", lamp.firmware], ["Hardware address", lamp.mac]]}
    if lamp.key:
        entry["door"] = "wiz:" + lamp.mac
        store.set_key(entry["door"], {"key": lamp.key.hex(), "address": address, "port": port})
    return [entry]


class Light(NetworkLight):
    rate, calm, asks = 1., 6, True
    lamp = None

    def open(self):
        self.lamp = Lamp(self.entry["address"], self.entry["port"], self.key.get("key"))
        if store.ident("wiz", self.lamp.mac) != self.entry["id"]:
            raise net.Refused("Another light has this address now. Search again")
        return self._state(self.lamp.now)

    def _state(self, now):
        before = {"state": now.get("state") is True, "dimming": int(net.number(now.get("dimming"), 1, 100, 100))}
        if net.number(now.get("sceneId"), 1, 10000, 0):
            before["sceneId"] = int(now["sceneId"])
            before["rhythm"] = "schdPsetId" in now  # bulb.py L459-461: then the scene is only the one of this hour
            if net.number(now.get("speed"), 10, 200, 0):
                before["speed"] = int(now["speed"])
        elif net.number(now.get("temp"), 1000, 10000, 0):
            before["temp"] = int(now["temp"])
        elif any(name in now for name in "rgbcw"):
            before.update({name: int(net.number(now.get(name), 0, 255, 0)) for name in "rgbcw"})
        return before

    def check(self):
        start = time.monotonic()
        now = self.lamp.ask("getPilot")
        self.measured(time.monotonic() - start)
        return self._state(now)

    def away(self, state):
        return OFF if not state["state"] else CHOSEN if "sceneId" in state or "temp" in state else ""

    def shows(self, state, frame):
        return pilot(frame).items() <= state.items()

    def show(self, frame):
        self.leaves()
        self.lamp.set(**pilot(frame))

    def restore(self, before):
        allowed = ("dimming", "sceneId", "speed", "temp", *"rgbcw")
        color = {name: before[name] for name in allowed if name in before}
        try:
            if before["state"] or len(color) > 1:  # one that is off may tell only its brightness
                self.lamp.set(**{"state": True, **({} if before.get("rhythm") else color)})
        finally:
            if not before["state"]:
                self.lamp.set(state=False)

    def shut(self):
        if self.lamp:
            self.lamp.close()
            self.lamp = None
