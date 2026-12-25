"""Philips Hue through its bridge: entertainment areas as a fast stream, single lamps with the normal interface.

Source: developers.meethue.com, "CLIP API v2", "Entertainment API" and "Application design guidance". The bridge
passes on 25 changes/s of a stream (sent at up to 50/s against loss) and ends the stream 10 s after its last packet.
Of the normal interface it takes about 10 lamp commands per second in total.
The certificate is made by the bridge itself, so it is pinned when the user presses the button for pairing.
What lamps show after a stream depends on a setting of the user, so what they showed before is given back here.

A lamp stays off if someone switches it off elsewhere: brightness and color without "on" do not switch it on (as openHAB's users found:
such a command "may not have effect"), so "on" is only sent until it was seen lit. Of an area no source says what the bridge tells of a
lamp that is switched off during a stream. Only the end of the stream can be told: "status" and "active_streamer" in aiohue's model.
"""
import re
import struct
import time

from . import dtls, net, store
from ..base import PROGRAM
from .light import CLOSED, LOOK, OFF, NetworkLight

NAME, SERVICE, PORT, NEEDS = "Philips Hue bridge", "_hue._tcp.local", 443, ("address", "button")
HINT = "Press the round button on the bridge, then add it within 30 seconds."
WARNING = ("A lamp of an entertainment area that is switched off elsewhere may come on again, as the bridge does not tell us. End the stream in "
           "the Hue app, or add its lamps one by one. Those stay off, unless the picture itself goes black in between. " + CLOSED)
SOURCE = "the Hue bridge"
METRES = 3000   # millimetres across an entertainment area, whose coordinates run from -1 to 1
TOTAL = 9.      # commands/s to single lamps of one bridge
ENDS = 10       # seconds without packets after which the bridge ends a stream
_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_KEY = re.compile(r"[A-Za-z0-9-]{8,100}")


def found(service):
    return {"port": PORT, "name": service["name"], "serial": service["text"].get("bridgeid", "").lower()}


def _about(ask):
    config = net.part(ask("GET", "/api/config", limit=1 << 16))
    number = net.text(config.get("bridgeid"), 20).lower()
    if not re.fullmatch(r"[0-9a-f]{16}", number):
        raise ValueError("This is not a Hue bridge")
    return number, net.text(config.get("name"), default="Hue bridge"), net.text(config.get("swversion"), 40)


def pair(address, port, token=""):
    """(door, key). Works only for some seconds after the button was pressed."""
    web = net.Http(address, port, tls=True)
    try:
        number, _, _ = _about(web.ask)
        answer = web.ask("POST", "/api", {"devicetype": "v4_lighting#computer", "generateclientkey": True})
    finally:
        web.close()
    first = answer[0] if isinstance(answer, list) and answer else None
    if net.part(first, "error").get("type") == 101:
        raise net.Refused(HINT)
    key, stream = (net.text(net.part(first, "success").get(name), 100) for name in ("username", "clientkey"))
    if not _KEY.fullmatch(key) or not re.fullmatch("[0-9A-Fa-f]{32}", stream):
        raise ValueError("The bridge did not give a key")
    return "hue:" + number, {"key": key, "stream": stream, "pin": web.seen}


class Bridge(net.Shared):
    """The one connection to a bridge. Its lamps take turns, which also keeps the total below what it can take."""
    def __init__(self, door, address, port, key):
        super().__init__()
        if not key.get("pin"):
            raise net.Refused("The key for this bridge is missing. Add it again")
        self.web = net.Http(address, port, True, key["pin"], {"hue-application-key": key["key"]})
        if door != "hue:" + _about(self.ask)[0]:
            self.close()
            raise net.Refused("Another bridge has this address now. Search again")

    def ask(self, *what, **how):
        with self.lock:
            return self.web.ask(*what, **how)

    def list(self, path):
        items = net.part(self.ask("GET", "/clip/v2/resource/" + path, limit=1 << 20), "data", kind=list)
        return [item for item in items[:300] if isinstance(item, dict) and _ID.fullmatch(net.text(item.get("id"), 40))]

    def close(self):
        self.web.close()


def lights(address, port, door, key):
    bridge, result = Bridge.join(door, address, port, key), []
    try:
        number, _, version = _about(bridge.ask)
        common = {"family": "hue", "address": address, "port": port, "door": door, "firmware": version}
        for area in bridge.list("entertainment_configuration"):
            parts, points = [], []
            for channel in net.part(area, "channels", kind=list)[:20]:
                place = net.part(channel, "position")
                parts.append(int(net.number(net.part(channel).get("channel_id"), 0, 255)))
                points.append([net.number(place.get("x"), -1, 1) * METRES / 2, -net.number(place.get("y"), -1, 1) * METRES / 2])
            if parts:
                size = max(max(line) - min(line) for line in zip(*points))
                name = net.text(net.part(area, "metadata").get("name") or area.get("name"), default="Entertainment area")
                result.append({**common, "id": store.ident("hue", number, area["id"]), "mode": "area", "ref": area["id"],
                               "name": name, "count": len(parts), "parts": parts, "points": points, "length": max(100, round(size)),
                               "facts": [["Name", name], ["Kind", "entertainment area, fast"], ["Lamps or parts", str(len(parts))],
                                         ["Bridge software", version]]})
        for lamp in bridge.list("light"):
            if "dimming" in lamp:
                name = net.text(net.part(lamp, "metadata").get("name"), default="Hue lamp")
                mode = "color" if "color" in lamp else "white"
                result.append({**common, "id": store.ident("hue", number, lamp["id"]), "ref": lamp["id"], "count": 1, "mode": mode,
                               "length": 60, "name": name, "facts": [["Name", name], ["Kind", "single lamp, slow"], ["Light", mode],
                                                                     ["Bridge software", version]]})
    finally:
        bridge.leave()
    return result


def xy(rgb):
    """The CIE color of an sRGB one."""
    r, g, b = (v / 255 / 12.92 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4 for v in rgb)
    x, y, z = (.4124 * r + .3576 * g + .1805 * b, .2126 * r + .7152 * g + .0722 * b, .0193 * r + .1192 * g + .9505 * b)
    return {"x": round(x / (x + y + z), 4), "y": round(y / (x + y + z), 4)}


def _state(lamp):
    """What to send to a lamp so that it shows again what it shows now."""
    before = {"on": {"on": net.part(lamp, "on").get("on") is True}}
    if "dimming" in lamp:
        before["dimming"] = {"brightness": net.number(net.part(lamp, "dimming").get("brightness"), 0, 100, 100)}
    warm, color = net.part(lamp, "color_temperature").get("mirek"), net.part(lamp, "color", "xy")
    if warm is not None:  # null while it shows a color
        before["color_temperature"] = {"mirek": net.number(warm, 50, 1000)}
    elif color:
        before["color"] = {"xy": {k: net.number(color.get(k), 0, 1) for k in "xy"}}
    return before


class Light(NetworkLight):
    feed = "maker"
    proof = PROGRAM
    bridge = channel = udp = streamer = None
    heard = 0.      # when the bridge last said that the stream is ours, on a clock that also counts sleep

    def __init__(self, entry, key=None):
        self.area = entry["mode"] == "area"
        self.keeps = False if self.area else "unknown"  # the stream is made for moving pictures; of single lamps nobody says it
        super().__init__(entry, key)
        self.path = f"{'entertainment_configuration' if self.area else 'light'}/{entry['ref']}"
        if self.area:
            self.fps, self.rate, self.keep, self.delay, self.settle = 50, 60., .5, .05, 1  # fps decides; `rate` only stops bursts
            self.header = b"HueStream\2\0\0\0\0\0\0" + entry["ref"].encode()
        else:
            self.delay, self.calm, self.slow = .15, 4, True

    def _put(self, path, body, **how):
        self.bridge.ask("PUT", "/clip/v2/resource/" + path, body, **how)

    def _here(self):
        start = time.monotonic()
        here = self.bridge.list(self.path)
        if not here:
            raise net.Refused("The bridge does not have this light any more. Remove it")
        self.measured(time.monotonic() - start)
        return here[0]

    def _streams(self, area):
        """Whether the stream is still ours. If not, someone else ended it, unless the bridge was silent for so long that it can have run out."""
        streamer = net.text(net.part(area, "active_streamer").get("rid"), 100)
        self.streamer = self.streamer or streamer
        if area.get("status") == "active" and streamer == self.streamer:
            self.heard = time.time()
            return True
        if time.time() - self.heard < ENDS:
            self.leave(OFF)
        return False

    def open(self):
        self.bridge = Bridge.join(self.entry["door"], self.entry["address"], self.entry["port"], self.key)
        here = self._here()
        if not self.area:
            return {self.entry["ref"]: _state(here)}
        if self.known.frame is not None:  # the connection was lost
            self._streams(here)
        if self.known.left:
            return None
        lamps = {net.text(net.part(service).get("rid"), 40) for service in net.part(here, "light_services", kind=list)[:20]}
        before = {lamp["id"]: _state(lamp) for lamp in self.bridge.list("light") if lamp["id"] in lamps}
        try:
            dtls.library()
        except OSError as error:
            raise net.Refused(f"Fast light is not possible here: {error}. Add its lamps one by one") from None
        with self.bridge.lock:
            self.bridge.web.ask("GET", "/auth/v1", limit=1 << 16)
            name = net.text(self.bridge.web.reply.get("hue-application-id"), 100, self.key["key"])
        self.remember(before)  # the stream can fail after it has already begun
        self._put(self.path, {"action": "start"}, timeout=3)
        try:
            self.udp = net.udp(self.entry["address"], 2100)
            self.channel = dtls.Channel(self.udp, name.encode(), bytes.fromhex(self.key["stream"]))
        except net.TROUBLE:
            self._put(self.path, {"action": "stop"})
            raise
        self.streamer, self.heard = None, time.time()
        return before

    def away(self, state):
        return "" if self.area or net.part(state, self.entry["ref"], "on").get("on") is True else OFF

    def shows(self, state, frame):
        lamp, top = net.part(state, self.entry["ref"]), max(frame)
        if self.area or not lamp:
            return None  # which of its lamps has which color is not known here
        color = net.part(lamp, "color", "xy")
        return lamp["on"]["on"] == (top > 0) and (not top or abs(lamp["dimming"]["brightness"] - top / 2.55) < 1 and (
            self.entry["mode"] != "color" or bool(color) and all(abs(color[k] - v) < .02 for k, v in xy(frame).items())))

    def check(self):
        here = self._here()
        if not self.area:
            return {self.entry["ref"]: _state(here)}
        self.looked -= LOOK - 5  # so that no silence of ENDS seconds can hide between two answers
        if not self._streams(here) and not self.known.left:
            raise OSError("The stream has ended")

    def show(self, frame):
        if self.area:
            colors = b"".join(struct.pack("BBBBBBB", part, r, r, g, g, b, b)  # 8 bits twice are the same in 16
                              for part, r, g, b in zip(self.entry["parts"], frame[0::3], frame[1::3], frame[2::3]))
            self.channel.send(self.header + colors)
            return
        self.rate = min(4., TOTAL / max(1, self.bridge.users))
        top = max(frame)
        body = {"dynamics": {"duration": round(1000 / self.rate)}}
        if not top or not self.known.on:
            body["on"] = {"on": top > 0}
            self.looked = min(self.looked, time.monotonic() - LOOK + 2)  # see soon that it is lit
        if top:
            body["dimming"] = {"brightness": round(top / 2.55, 1)}
            if self.entry["mode"] == "color":
                body["color"] = {"xy": xy(frame)}
        self.leaves()
        self._put(self.path, body)

    def restore(self, before):
        if self.area:
            self.channel.close()
            self.channel = None
            self._put(self.path, {"action": "stop"})
        elif self.known.on and self.away(self.check()):
            return  # someone switched it off since the last look
        for lamp, state in before.items():
            if _ID.fullmatch(lamp):
                if not state["on"]["on"]:  # it takes brightness and color only while it is on
                    state = {"on": state["on"]}
                self._put("light/" + lamp, state)

    def shut(self):
        for name in ("channel", "udp"):
            if getattr(self, name):
                getattr(self, name).close()
                setattr(self, name, None)
        if self.bridge:
            self.bridge.leave()
            self.bridge = None
