"""Pretended Twinkly lights: REST on TCP 80, discovery on UDP 5555, real time frames on UDP 7777.

    fake_twinkly.py ADDRESS gen1|gen2old|gen2|rgbw [leds=N fps=N fw=... layout=none|2d|3d mode=movie brightness=100 on=1 name=... movie=1
                    rtend=3 expires=14400 port=80 login=0 silent=0 lose=0 slow=0]

login=1: someone else logs in now. on=0: someone chose mode off, on=1: the mode before it. movie=0: no movie is there.
Documents of the xled project (Twinkly publishes none): protocol_details.rst (discovery, login, frame and datagram formats, modes) and
rest_api.rst (paths, fields, codes, from which firmware on). gen1 is family D with firmware 2.3.8, gen2old F 2.4.6, gen2 F 2.8.3, rgbw G 2.8.3.
Where they are silent or contradict themselves:
- a login ends the old token at once (protocol_details), not only verify (rest_api). A token does nothing but verify until it is verified
- real time mode ends rtend seconds after the last frame, or after its start. The lights are dark until the first frame
- each part of a frame shows at once ("immediately displayed"); parts must come in order 0, 1, ... and be 900 bytes, but for the last one
- no highest frame rate is documented, so none is watched. Version 2 may hold several whole frames, the last one is shown
- the answer to GET led/layout/full has no code, for none is listed. layout=none answers source linear with no coordinates
- "OK" in the answer to discover is 79 75 in decimal numbers, the page writes 0x79 0x75
- effect, movie, playlist and demo stand still here, each with its own colors; white of RGBW adds to red, green and blue
Not here: WHEREAREYOU, music, mic, scan for networks.
"""
import base64
import colorsys
import hashlib
import json
import math
import os
import socket
import sys
import time

from fake_govee import Fake, Wrong, say

KINDS = {"gen1": ("D", "2.3.8", 105, 25, 1), "gen2old": ("F", "2.4.6", 250, 30.3, 2), "gen2": ("F", "2.8.3", 250, 24, 3), "rgbw": ("G", "2.8.3", 210, 24, 3)}
MODES = ("off", "color", "demo", "movie", "rt", "effect", "playlist")
FREE = ("POST login", "GET gestalt", "GET fw/version", "GET status")
ZERO = "00000000-0000-0000-0000-000000000000"
OK, ERROR, VALUE, MISSING, JSON, KEY = 1000, 1001, 1101, 1103, 1104, 1105


def rc4(key, data):
    box, j, i, out = list(range(256)), 0, 0, bytearray()
    for n in range(256):
        j = (j + box[n] + key[n % len(key)]) % 256
        box[n], box[j] = box[j], box[n]
    j = 0
    for byte in data:
        i = (i + 1) % 256
        j = (j + box[i]) % 256
        box[i], box[j] = box[j], box[i]
        out.append(byte ^ box[(box[i] + box[j]) % 256])
    return bytes(out)


def prove(challenge, mac):
    """challenge-response: shows that the light knows the secret"""
    key = bytes(a ^ mac[i % 6] for i, a in enumerate(b"evenmoresecret!!"))
    return hashlib.sha1(rc4(key, challenge)).hexdigest()


class Twinkly(Fake):
    def __init__(self, address, kind):
        self.kind, (self.family, firmware, leds, fps, self.version) = kind, KINDS[kind]
        self.mac = b"\x5c\xcf" + socket.inet_aton(address)
        self.id = "Twinkly_" + self.mac[3:].hex().upper()
        super().__init__(address, {"leds": leds, "fps": fps, "fw": firmware, "layout": "2d", "mode": "movie", "brightness": 100, "on": 1, "name": self.id,
                                   "movie": 1, "rtend": 3, "expires": 14400, "port": 80, "login": 0})
        self.each = 4 if self.family == "G" else 3
        self.token = self.proof = self.end = self.expected = self.new = self.own_layout = None
        self.verified, self.until, self.outdated = False, 0, set()  # outdated: tokens that ended without a login of their owner
        self.last, self.frame, self.film, self.color, self.effect = "movie", b"", b"", (1, 0, 0), 0
        self.dim, self.saturation, self.movies, self.playlist, self.current = "enabled", {"value": 100, "mode": "enabled"}, [], [], 0
        self.timer = {"time_on": -1, "time_off": -1}
        self.config, self.strings = {"frame_delay": 40, "leds_number": leds, "frames_number": 1}, None
        self.born = time.monotonic()

    # the state
    def change(self, name, value):
        v = self.values
        if name == "mode" and value not in MODES:
            raise SystemExit(f"modes: {MODES}")
        if name == "on":
            return self.change("mode", self.last if value else "off")
        if name == "login":
            if self.token:
                self.outdated.add(self.token)
            self.token, self.verified, self.until = os.urandom(8), True, math.inf
            return
        v[name] = value
        if name == "mode":
            v["on"] = int(value != "off")
            if value not in ("off", "rt"):
                self.last = value
            self.frame, self.expected = b"", 0
            if self.end:
                self.end.cancel()
                self.end = None
            if value == "rt":
                self.alive()

    def alive(self):
        if self.end:
            self.end.cancel()
        if hasattr(self, "loop"):
            self.end = self.loop.call_later(self.values["rtend"], self.back)

    def back(self):
        self.change("mode", "movie")
        self.look()

    def hears(self):
        heard = super().hears()
        if not heard:
            self.expected = None  # a part of a frame may be missing now, by no fault of the sender
        return heard

    def raw(self, data):
        """Colors, 0 to 1, of bytes in the order of this light"""
        data = data[:self.values["leds"] * self.each].ljust(self.values["leds"] * self.each, b"\0")
        for at in range(0, len(data), self.each):
            *white, r, g, b = data[at:at + self.each]
            yield tuple(min(255, c + sum(white)) / 255 for c in (r, g, b))

    def picture(self):
        v, leds = self.values, self.values["leds"]
        mode = v["mode"]
        if mode == "off" or mode == "movie" and not v["movie"]:
            shown = [(0, 0, 0)] * leds
        elif mode == "color":
            shown = [self.color] * leds
        elif mode == "rt" or mode == "movie" and self.film:
            shown = self.raw(self.frame if mode == "rt" else self.film)
        else:
            start = {"movie": 0, "demo": .1, "playlist": .2, "effect": .3 + .05 * self.effect}[mode]
            shown = [colorsys.hsv_to_rgb((start + i % 4 / 4) % 1, 1, 1) for i in range(leds)]
        level = v["brightness"] / 100 if self.dim == "enabled" else 1
        full = self.saturation["value"] / 100 if self.saturation["mode"] == "enabled" else 1
        return [tuple(level * (sum(c) / 3 * (1 - full) + x * full) for x in c) for c in shown]

    def state(self):
        return {"kind": self.kind, "version": self.version, "token": self.token and base64.b64encode(self.token).decode(), "verified": self.verified,
                "movies": self.movies, "timer": self.timer}

    async def start(self):
        await self.serve(self.values["port"], self.web)
        self.udp = self.listen(5555, lambda data, sender: self.discover(data, sender, False))
        self.listen_broadcast(5555, lambda data, sender: self.discover(data, sender, True))
        self.listen(7777, self.datagram)
        if self.values["mode"] == "rt":
            self.alive()

    def discover(self, data, sender, broadcast):
        say("got", "discover", {"bytes": data.hex()})
        if data != b"\x01discover" or not broadcast:
            raise Wrong("not 01 and discover as a broadcast")
        self.later(0, self.udp.sendto, socket.inet_aton(self.address)[::-1] + b"OK" + self.id.encode() + b"\0", sender)

    # real time
    def datagram(self, data, sender):
        size = self.values["leds"] * self.each
        head = {1: 10, 2: 10, 3: 12}[self.version]
        say("got", "frame", {"version": data[0] if data else None, "token": data[1:9].hex(), "header": data[9:head].hex(), "body": data[head:].hex()})
        body = data[head:]
        if len(data) < head or data[0] != self.version:
            raise Wrong(f"this light takes datagrams of version {self.version}: {data[:12].hex()}")
        if data[1:9] in self.outdated:
            return
        if data[1:9] != self.token or not self.verified:
            raise Wrong("a frame with a token that is not valid")
        if self.values["mode"] != "rt":
            raise Wrong(f"a frame in mode {self.values['mode']}")
        if self.version == 1:
            if data[9] != self.values["leds"] or len(body) != size:
                raise Wrong(f"{data[9]} lights in {len(body)} bytes, there are {self.values['leds']}")
            self.frame = body
        elif self.version == 2:
            if data[9] or not body or len(body) % size:
                raise Wrong(f"byte 9 is {data[9]}, and {len(body)} bytes are not whole frames of {size}")
            self.frame = body[-size:]
        else:
            part, parts = data[11], math.ceil(size / 900)
            if any(data[9:11]) or part >= parts or len(body) != min(900, size - 900 * part):
                raise Wrong(f"bytes 9 and 10 are {data[9:11].hex()}, part {part} of {parts} has {len(body)} bytes")
            if self.expected not in (None, part):
                say("wrong", f"part {part} came, part {self.expected} was next")
            self.expected = (part + 1) % parts
            whole = self.frame.ljust(size, b"\0")
            self.frame = whole[:900 * part] + body + whole[900 * part + len(body):]
        self.alive()

    # REST
    def reply(self, status, value):
        if self.family == "D":
            return status, value, {"Connection": "close"}
        return status, value, {"Server": "esp-httpd/0.5", "Transfer-Encoding": "chunked"}

    def web(self, method, path, headers, body):
        key = f"{method} {path.removeprefix('/xled/v1/')}"
        binary = key in ("POST led/movie/full", "POST movies/full", "POST led/rt/frame", "POST fw/0/update", "POST fw/1/update")
        m = None
        try:
            if not binary and body:
                m = json.loads(body)
        except ValueError:
            pass
        say("got", "http", {"method": method, "path": path, "body": body.hex() if m is None and body else m})

        def wrong(why, status=200, value=None):
            return Wrong(why, *self.reply(status, value))
        if not path.startswith("/xled/v1/"):
            raise wrong(f"no such path: {path}", 404, b"Resource not found.")
        if key not in FREE:
            text = headers.get("x-auth-token", "")
            token = self.token and base64.b64encode(self.token).decode()
            if token and text == token and time.monotonic() > self.until:
                self.outdated.add(self.token)
                self.token = None
            if text in (base64.b64encode(t).decode() for t in self.outdated):
                return self.reply(401, b"Invalid Token.")
            if not text or text != token or not self.verified and key != "POST verify":
                raise wrong(f"{key} with a token that is missing, unknown or not verified", 401, b"Invalid Token.")
        if not binary and body and not isinstance(m, dict):
            raise wrong(f"{key}: not a JSON object", value={"code": JSON})
        if binary and headers.get("content-type") != "application/octet-stream":
            raise wrong(f"{key}: Content-Type is not application/octet-stream", value={"code": ERROR})
        try:
            answer = self.ask(key, m, body)
        except Wrong as why:
            raise wrong(f"{key}: {why.args[0]}", value={"code": why.args[1]}) from None
        if answer is None:
            raise wrong(f"{key} does not exist in firmware {self.values['fw']} of family {self.family}", 404, b"Resource not found.")
        return self.reply(200, {"code": OK, **answer} if "nocode" not in answer else answer["nocode"])

    def fields(self, m, must=(), **may):
        """Checks a JSON object. may: name -> type, or (lowest, highest) of a whole number, or tuple of texts"""
        if not isinstance(m, dict):
            raise Wrong("needs a JSON object", JSON)
        for name, value in m.items():
            if name not in may:
                raise Wrong(f"unknown key {name}", KEY)
            want = may[name]
            if not (type(value) is want if isinstance(want, type) else value in want if isinstance(want[0], str)
                    else type(value) is int and want[0] <= value <= want[1]):
                raise Wrong(f"{name} is {value!r}, not {want}", VALUE)
        if missing := [n for n in must if n not in m]:
            raise Wrong(f"without {missing}", MISSING)
        return m

    def ask(self, key, m, body):
        """Answer without code, or None if there is no such request for this firmware"""
        v, fw = self.values, tuple(map(int, self.values["fw"].split(".")))
        big = (0, 1 << 31)
        frame = v["leds"] * self.each

        def film():
            if not body or len(body) % frame:
                raise Wrong(f"{len(body)} bytes are not whole frames of {frame}", VALUE)
            return len(body) // frame
        if key == "POST login":
            try:
                challenge = base64.b64decode(self.fields(m, ["challenge"], challenge=str)["challenge"], validate=True)
            except ValueError:
                challenge = b""
            if len(challenge) != 32:
                raise Wrong("the challenge is not 32 bytes in base64", VALUE)
            self.token, self.verified, self.until = os.urandom(8), False, time.monotonic() + v["expires"]
            self.proof = prove(challenge, self.mac)
            return {"authentication_token": base64.b64encode(self.token).decode(), "authentication_token_expires_in": v["expires"],
                    "challenge-response": self.proof}
        if key == "POST verify":
            if self.fields(m or {}, **{"challenge-response": str}).get("challenge-response", self.proof) != self.proof:
                raise Wrong("another challenge-response", ERROR)
            self.verified = True
            return {}
        if key in ("GET status", "POST logout", "GET led/reset", "GET led/reset2"):  # logout "doesn't work"
            return {}
        if key == "GET fw/version":
            return {"version": v["fw"]}
        if key == "GET gestalt":
            up = time.monotonic() - self.born
            mac = ":".join("%02x" % b for b in self.mac)
            info = {"product_name": "Twinkly", "device_name": v["name"], "hw_id": self.mac[3:].hex(), "mac": mac, "number_of_led": v["leds"],
                    "led_profile": "RGBW" if self.each == 4 else "RGB", "frame_rate": v["fps"]}
            if self.family == "D":  # bytes_per_led is 4 for them, although their frames have 3
                return {**info, "product_version": "2", "hardware_version": "6", "bytes_per_led": 4, "flash_size": 16, "led_type": 6, "led_version": "1",
                        "product_code": "TW105SEUP06", "rssi": -50, "uptime": str(int(up)), "uuid": ZERO, "max_supported_led": 255,
                        "base_leds_number": v["leds"], "movie_capacity": 719, "copyright": "LEDWORKS 2017"}
            return {**info, "fw_family": self.family, "hardware_version": "100", "bytes_per_led": self.each, "flash_size": 64,
                    "led_type": 12 if self.each == 4 else 14, "product_code": "TWW210SPP" if self.each == 4 else "TWS250STP", "uptime": str(int(up * 1000)),
                    "uuid": "E103C5A3-3398-4B77-AE1A-9D8998A5EB62", "max_supported_led": 1200 if fw >= (2, 4, 22) else 510, "movie_capacity": 992,
                    "copyright": "LEDWORKS 2018", **({"wire_type": 4} if self.each == 4 else {}), **({"measured_frame_rate": v["fps"]} if fw >= (2, 5, 6) else {})}
        if key == "GET device_name":
            return {"name": v["name"]}
        if key == "POST device_name":
            if len(self.fields(m, ["name"], name=str)["name"]) > 32:
                raise Wrong("longer than 32", MISSING)
            v["name"] = m["name"]
            say("stored", "device name")
            return {"name": v["name"]}
        if key == "POST echo":
            return {"json": m}
        if key == "GET timer":
            now = time.localtime()
            timer = {"time_now": now.tm_hour * 3600 + now.tm_min * 60 + now.tm_sec, **self.timer}
            return timer if fw >= (2, 5, 6) or self.family == "D" and fw >= (2, 3, 8) else {"nocode": timer}
        if key == "POST timer":
            self.fields(m, ["time_now", "time_on", "time_off"], time_now=(0, 86399), time_on=(-1, 86399), time_off=(-1, 86399))
            self.timer = {n: m[n] for n in self.timer}
            say("stored", "timer")
            return {}
        if key == "GET led/layout/full":
            return {"nocode": self.own_layout or self.layout()}
        if key == "POST led/layout/full":
            self.fields(m, ["coordinates", "source"], aspectXY=big, aspectXZ=big, coordinates=list, source=("linear", "2d", "3d"), synthesized=bool)
            if not all(isinstance(c, dict) and set(c) == set("xyz") and all(type(n) in (int, float) for n in c.values()) for c in m["coordinates"]):
                raise Wrong("coordinates are not all x, y, z", VALUE)
            self.own_layout = {"aspectXY": 0, "aspectXZ": 0, "synthesized": False, "uuid": ZERO, **m}
            say("stored", "layout")
            return {"parsed_coordinates": len(m["coordinates"])}
        if key == "DELETE led/layout/full":
            self.own_layout = None
            say("stored", "layout deleted")
            return {}
        if key == "GET led/mode":
            return {"mode": v["mode"], **({"shop_mode": 0} if fw >= (2, 4, 21) else {})}
        if key == "POST led/mode":
            modes = [n for n in MODES if (n != "color" or fw >= (2, 7, 1)) and (n != "playlist" or fw >= (2, 5, 6))]
            self.fields(m, ["mode"], mode=tuple(modes), effect_id=(0, self.effects(fw) - 1))
            if "effect_id" in m and m["mode"] != "effect":
                raise Wrong("effect_id is only for mode effect", KEY)
            if m["mode"] == "movie" and not v["movie"]:
                raise Wrong("no movie has been set", JSON)  # documented: 1104
            if m["mode"] == "playlist" and not self.playlist:
                raise Wrong("no playlist has been set", ERROR)
            self.effect = m.get("effect_id", self.effect)
            self.change("mode", m["mode"])
            return {}
        if key == "GET led/color" and fw >= (2, 7, 1):
            hue, saturation, value = colorsys.rgb_to_hsv(*self.color)
            return {"hue": round(hue * 360) % 360, "saturation": round(saturation * 255), "value": round(value * 255),
                    **dict(zip(("red", "green", "blue"), (round(c * 255) for c in self.color)))}
        if key == "POST led/color" and fw >= (2, 7, 1):
            byte = (0, 255)
            if "hue" in (m or {}):
                self.fields(m, ["hue", "saturation", "value"], hue=(0, 359), saturation=byte, value=byte)
                self.color = colorsys.hsv_to_rgb(m["hue"] / 360, m["saturation"] / 255, m["value"] / 255)
            else:
                self.fields(m, ["red", "green", "blue"], red=byte, green=byte, blue=byte)
                self.color = tuple(m[n] / 255 for n in ("red", "green", "blue"))
            return {}
        if key == "GET led/effects":
            count = self.effects(fw)
            return {"effects_number": count, **({"unique_ids": [self.effect_id(i) for i in range(count)]} if fw >= (2, 5, 6) else {})}
        if key == "GET led/effects/current":
            return {"effect_id": self.effect, **({"unique_id": self.effect_id(self.effect)} if fw >= (2, 5, 6) else {})}
        if key == "POST led/effects/current":
            self.effect = self.fields(m, ["effect_id"], effect_id=(0, self.effects(fw) - 1))["effect_id"]
            return {}
        if key == "GET led/config":
            return {"strings": self.strings or [{"first_led_id": 0, "length": v["leds"]}]}
        if key == "POST led/config":
            self.strings = self.fields(m, ["strings"], strings=list)["strings"]
            say("stored", "led config")
            return {}
        if key == "POST led/movie/full":
            count, self.film, v["movie"] = film(), body[:frame], 1
            say("stored", "movie")
            return {"frames_number": count}
        if key == "GET led/movie/config":
            return {**self.config, "loop_type": 0, "sync": {"mode": "none"} if fw >= (2, 5, 6) else {"mode": "none", "slave_id": "", "master_id": ""}}
        if key == "POST led/movie/config":
            self.config = dict(self.fields(m, ["frame_delay", "leds_number", "frames_number"], frame_delay=big, leds_number=(0, v["leds"]), frames_number=big))
            say("stored", "movie config")
            return {}
        if key.partition(" ")[2] in ("led/out/brightness", "led/out/saturation") and fw >= {"D": (2, 3, 5), "F": (2, 4, 2), "G": (2, 4, 21)}[self.family]:
            bright = key.endswith("brightness")
            old = {"value": v["brightness"], "mode": self.dim} if bright else self.saturation
            if key.startswith("GET"):
                return old
            if key.startswith("POST"):
                self.fields(m, mode=("enabled", "disabled"), type=("A", "R"), value=(-100, 100) if (m or {}).get("type") == "R" else big)
                if not {"mode", "value"} & set(m):
                    raise Wrong("without mode and value", MISSING)
                value = m.get("value", old["value"]) + (old["value"] if m.get("type") == "R" and "value" in m else 0)
                new = {"value": min(max(value, 0), 100), "mode": m.get("mode", old["mode"])}
                if bright:
                    v["brightness"], self.dim = new["value"], new["mode"]
                else:
                    self.saturation = new
                return {}
        if key == "POST led/rt/frame":
            if v["mode"] != "rt" or len(body) != frame:
                raise Wrong(f"{len(body)} bytes in mode {v['mode']}, a frame has {frame}", ERROR)
            self.frame = body
            self.alive()
            return {}
        if key == "GET network/status":
            return {"mode": 1, "station": {"ssid": "home", "ip": self.address, "gw": "0.0.0.0", "mask": "255.255.255.0"},
                    "ap": {"ssid": self.id, "channel": 11, "ip": "0.0.0.0", "enc": 0}}
        if key in ("POST network/status", "POST mqtt/config", "POST led/driver_params", "POST fw/update", "POST fw/0/update", "POST fw/1/update"):
            say("stored", key[5:])
            return {"sha1sum": hashlib.sha1(body).hexdigest()} if key.endswith(("0/update", "1/update")) else {}
        return self.lists(key, m, body, film, big) if fw >= (2, 5, 6) else None

    def lists(self, key, m, body, film, big):
        """Movies and playlist, from firmware 2.5.6 on"""
        v = self.values
        key = key.replace("led/movies", "movies").replace("led/playlist", "playlist")  # both are written for .../current
        if key == "GET movies":
            free = 992 - sum(f["frames_number"] for f in self.movies)
            return {"movies": self.movies, "available_frames": free, "max_capacity": 992}
        if key == "DELETE movies":
            if v["mode"] in ("movie", "playlist"):
                raise Wrong("not in mode movie or playlist", ERROR)
            self.movies, self.playlist, self.film, v["movie"] = [], [], b"", 0
            say("stored", "movies deleted")
            return {}
        if key == "POST movies/new":
            names = ("name", "unique_id", "descriptor_type", "leds_per_frame", "frames_number", "fps")
            self.new = self.fields(m, names, name=str, unique_id=str, descriptor_type=("rgbw_raw" if self.each == 4 else "rgb_raw",),
                                   leds_per_frame=(v["leds"], v["leds"]), frames_number=(1, 992), fps=big)
            say("stored", "movie entry")
            return {}
        if key == "POST movies/full":
            if not self.new or film() != self.new["frames_number"]:
                raise Wrong("without movies/new before it, or another number of frames", ERROR)
            self.movies.append({"id": len(self.movies), **self.new})
            self.new, self.film, self.current, v["movie"] = None, body[:v["leds"] * self.each], len(self.movies) - 1, 1
            say("stored", "movie")
            return {}
        if key in ("GET movies/current", "GET playlist/current"):
            one = self.movies[self.current] if self.movies else {"id": 0, "unique_id": "00000000-0000-0000-0000-800000000000", "name": ""}
            return {n: one[n] for n in ("id", "unique_id", "name")}
        if key in ("POST movies/current", "POST playlist/current"):
            self.current = self.fields(m, ["id"], id=(0, max(0, len(self.movies) - 1)))["id"]
            return {}
        if key == "GET playlist":
            return {"entries": self.playlist}
        if key == "POST playlist":
            self.playlist = self.fields(m, ["entries"], entries=list)["entries"]
            say("stored", "playlist")
            return {}
        if key == "DELETE playlist":
            self.playlist = []
            say("stored", "playlist deleted")
            return {}
        if key == "GET summary":
            return {"led_mode": {"mode": v["mode"], "shop_mode": 0}, "timer": {"time_now": 0, **self.timer},
                    "music": {"enabled": 1, "active": 0, "current_driverset": 1},
                    "filters": [{"filter": "brightness", "config": {"value": v["brightness"], "mode": self.dim}}, {"filter": "saturation", "config": self.saturation}],
                    "group": {"mode": "none"}, "layout": {"uuid": ZERO}}
        return None

    @staticmethod
    def effects(fw):
        return 15 if fw >= (2, 5, 6) else 5

    @staticmethod
    def effect_id(number):
        return ZERO[:-2] + "%02X" % (number + 1)

    def layout(self):
        kind, leds = self.values["layout"], self.values["leds"]
        points = []
        for i in range(leds if kind != "none" else 0):
            if kind == "2d":  # hangs down in columns of 10, down and up again
                column, row = divmod(i, 10)
                points.append((-1 + 2 * column / max(1, (leds - 1) // 10), 1 - (row if column % 2 == 0 else 9 - row) / 9, 0))
            else:  # around a cone, from the ground to its top
                up = i / max(1, leds - 1)
                points.append(((1 - up) * math.cos(i * .6), up, (1 - up) * math.sin(i * .6)))
        return {"aspectXY": 0, "aspectXZ": 0, "coordinates": [dict(zip("xyz", (round(c, 4) for c in p))) for p in points],
                "source": "linear" if kind == "none" else kind, "synthesized": False, "uuid": ZERO}


if __name__ == "__main__":
    if sys.argv[2] not in KINDS:
        sys.exit(f"kinds: {', '.join(KINDS)}")
    Twinkly(sys.argv[1], sys.argv[2]).run(sys.argv[3:])
