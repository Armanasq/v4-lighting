"""Pretended Nanoleaf light: OpenAPI on TCP 16021, stream frames on UDP 60222 (Light Panels: 60221), mDNS _nanoleafapi._tcp.

    fake_nanoleaf.py ADDRESS canvas|panels|shapes|strip [token=already_paired zones=30 name=... fw=... on=1 brightness=100 hue=0 sat=0 ct=4000
                     colorMode=effect effects=Forest,Flames select=Forest button=0 silent=0 lose=0 slow=0]

button=1 opens the 30 s window for pairing. hue, sat, ct and select do what a user's app does, so they also set colorMode and end streaming.
Documents, both of Nanoleaf:
- canvas NL29, panels NL22, shapes NL42: "Nanoleaf Light Panels Open API Documentation" (nano_2789310530): 3.2.4 commands, 3.2.6.2 and 5.7
  streaming, 3.3 layout and shape types, 3.4 brightness counts in every mode, 3.6 discovery, 4 JSON, 5 endpoints, 6 wrong limits of ct
- strip NL72K1: "Nanoleaf Matter WiFi Essentials Open API Documentation" (nano_2296381472): other answers to GET state/..., /length, no layout
  and no list of effects, errors are 400. It names no highest rate, the other one does: 10 frames per second
Where they are silent or contradict themselves:
- 204 with a body (strip) cannot be, so it is 200. Its limits of brightness and ct differ from page to page: only what all allow is taken
- the port of Light Panels is 60222 in 3.2.6.2 and 60221 in 5.7. The answer to extControl tells it, here 60221
- the selected effect while streaming: *ExtControl*. Until the first frame, and in every mode while off, the lights are dark
- the window closes after one pairing. No request turns the light on but on. Several values in one PUT of state are taken
- the control square has shapeType 3 as in the table (the examples show 2); the Shapes Controller is in the layout and has no light
Not here: SSDP, events, touch, screen mirror.
"""
import collections
import colorsys
import json
import secrets
import struct
import sys
import time

from fake_govee import Fake, Wrong, kelvin_rgb, say

FLOW = "027842e4-e1d6-4a4c-a731-be74a1ebd4cf"
MODELS = {  # model, firmware, side length, [(id, x, y, o, shape type)]
    "canvas": ("NL29", "1.6.0", 100, [(46095, 250, 100, 0, 3), (9489, 150, 100, 0, 2), (22817, 50, 100, 0, 2), (31391, 0, 0, 180, 2),
                                      (26038, 50, 200, 0, 2), (19479, 150, 250, 180, 2)]),
    "panels": ("NL22", "1.5.0", 150, [(1, 100, 100, 0, 0), (2, 25, -29, 240, 0), (3, 174, -29, 120, 0), (4, 99, 13, 180, 0),
                                      (5, 99, -159, 0, 0), (6, 25, -116, 60, 0)]),
    "shapes": ("NL42", "9.2.0", 0, [(0, 0, 60, 0, 12), (4021, 0, 0, 0, 7), (60110, 116, 67, 60, 7), (17345, 116, -45, 0, 8), (533, 180, -80, 180, 9)]),
    "strip": ("NL72K1", "3.0.10", 0, []),
}
LIMITS = {"brightness": (0, 100), "hue": (0, 360), "sat": (0, 100), "ct": (1200, 6500)}
KEYS = {"command", "version", "duration", "animName", "newName", "animType", "animData", "colorType", "palette", "Palette", "brightnessRange",
        "transTime", "delayTime", "flowFactor", "explodeFactor", "windowSize", "direction", "loop", "pluginUuid", "pluginType", "pluginOptions",
        "extControlVersion", "hexPalette"}


class Nanoleaf(Fake):
    def __init__(self, address, kind):
        self.kind, (self.model, firmware, self.side, self.panels) = kind, MODELS[kind]
        super().__init__(address, {"token": "", "zones": 30, "name": f"Pretended {kind}", "fw": firmware, "on": 1, "brightness": 100, "hue": 0,
                                   "sat": 0, "ct": 4000, "colorMode": "effect", "effects": "Northern Lights,Flames,Forest", "select": "Northern Lights",
                                   "button": 0})
        self.tokens, self.window, self.port = set(), 0, 60221 if kind == "panels" else 60222
        self.stream, self.fixed, self.palette, self.times, self.orientation, self.rhythm = 0, None, [], collections.deque(), 0, 0
        self.effects, self.temporary = {}, None
        self.change("effects", self.values["effects"])
        self.change("select", self.values["select"])

    def change(self, name, value):
        v = self.values
        v[name] = value
        if name == "token" and value:
            self.tokens.add(value)
        elif name == "button" and value:
            self.window, v["button"] = time.monotonic() + 30, 0
        elif name in ("hue", "sat", "ct"):
            v.update(colorMode="ct" if name == "ct" else "hs", select="*Solid*")
            self.stream = 0
        elif name == "effects":
            self.effects = {n: self.effects.get(n) or {"animName": n, "animType": "plugin", "pluginType": "color", "pluginUuid": FLOW, "pluginOptions": [],
                            "colorType": "HSB", "palette": [{"hue": (sum(n.encode()) + 70 * i) % 360, "saturation": 100, "brightness": 100} for i in range(3)]}
                            for n in value.split(",")}
        elif name == "select":
            self.stream, v["colorMode"] = 0, "effect"
            if value in self.effects:
                self.fixed, self.palette = self.paint(self.effects[value])

    def paint(self, effect):
        """({panel: color} of a static or custom effect, or None, palette of any other)"""
        if effect["animType"] in ("custom", "static"):
            numbers, at, fixed = list(map(int, effect["animData"].split())), 1, {}
            for _ in range(numbers[0]):  # panel, count, count times R G B W T. The last one is where it ends
                panel, frames = numbers[at:at + 2]
                at += 2 + 5 * frames
                fixed[panel] = tuple(c / 255 for c in numbers[at - 5:at - 2])
                if frames < 1 or not all(0 <= c <= 1 for c in fixed[panel]):
                    raise ValueError("frames or color")
            if at != len(numbers) or set(fixed) - set(self.lights()):
                raise ValueError("another length, or panels that are not there")
            return fixed, []
        if effect["animType"] == "plugin" and not isinstance(effect["pluginUuid"], str):
            raise ValueError("pluginUuid")
        if "hexPalette" in effect:
            palette = [tuple(b / 255 for b in bytes.fromhex(c)) for c in effect["hexPalette"]]
            if any(len(c) != 3 for c in palette):
                raise ValueError("not 6 hexadecimal digits")
        else:
            for c in effect.get("palette", effect.get("Palette")):
                if not (0 <= c["hue"] < 360 and 0 <= c["saturation"] <= 100 and 0 <= c["brightness"] <= 100):
                    raise ValueError(f"palette color {c}")
            palette = [colorsys.hsv_to_rgb(c["hue"] % 360 / 360, c["saturation"] / 100, c["brightness"] / 100)
                       for c in effect.get("palette", effect.get("Palette"))]
        if not 0 < len(palette) <= 20:
            raise ValueError("a palette has 1 to 20 colors")
        return None, palette

    def lights(self):
        return list(range(self.values["zones"])) if self.kind == "strip" else [p[0] for p in self.panels if p[4] != 12]

    def picture(self):
        v, lights = self.values, self.lights()
        if v["colorMode"] == "hs":
            shown = [colorsys.hsv_to_rgb(v["hue"] % 360 / 360, v["sat"] / 100, 1)] * len(lights)
        elif v["colorMode"] == "ct":
            shown = [kelvin_rgb(v["ct"])] * len(lights)
        elif self.fixed is not None:
            shown = [self.fixed.get(i, (0, 0, 0)) for i in lights]
        else:
            shown = [self.palette[n % len(self.palette)] for n in range(len(lights))]
        return [tuple(c * v["on"] * v["brightness"] / 100 for c in color) for color in shown]

    def state(self):
        return {"kind": self.kind, "model": self.model, "tokens": sorted(self.tokens), "stream": self.stream, "lights": self.lights(),
                "window": max(0, self.window - time.monotonic()), "stored": sorted(self.effects)}

    async def start(self):
        self.name = self.values["name"]
        await self.serve(16021, self.web)
        for port in (60221, 60222):
            self.listen(port, lambda data, sender, port=port: self.frame(data, port))
        text = [f"srcvers={self.values['fw']}"]  # all that the document of the strip promises
        self.announce("_nanoleafapi._tcp.local", 16021, text if self.kind == "strip" else [f"md={self.model}", *text, "id=46:EC:1B:0D:67:32"])

    # streaming
    def frame(self, data, port):
        new, version = {}, self.stream or 2
        head, each = (1, 7) if version == 1 else (2, 8)
        count = int.from_bytes(data[:head], "big")
        fits = len(data) == head + count * each
        for at in range(head, len(data) - each + 1, each) if fits else ():
            panel, *numbers = struct.unpack_from(">7B" if version == 1 else ">HBBBBH", data, at)
            *frames, r, g, b, w, t = numbers
            if panel in new or frames not in ([], [1]):
                fits = False
            new[panel] = (r, g, b, w, t)
        say("got", "frame", {"port": port, "version": version, "nPanels": count, "panels": {str(p): c for p, c in new.items()}} if fits else {"port": port, "bytes": data.hex()})
        if port != self.port:
            raise Wrong(f"port {port}, streaming is on {self.port}")
        if not self.stream:
            raise Wrong("a frame, but extControl is not active")
        if not fits or not count:
            raise Wrong(f"not a frame of version {version}: {len(data)} bytes for {count} panels, or a panel twice, or nFrames is not 1")
        if self.kind != "strip":
            now = time.monotonic()
            self.times.append(now)
            while self.times[0] <= now - 1:
                self.times.popleft()
            if len(self.times) > 11:
                say("wrong", f"{len(self.times)} frames in a second, 10 are allowed")
        elif any(c[3] for c in new.values()):
            raise Wrong("the white byte of a strip is always 0")
        if set(new) - set(self.lights()):
            raise Wrong(f"no such lights: {sorted(set(new) - set(self.lights()))}")
        for panel, (r, g, b, _, _) in new.items():
            self.fixed[panel] = (r / 255, g / 255, b / 255)

    # HTTP
    def web(self, method, path, headers, body):
        try:
            value = json.loads(body) if body else None
            say("got", "http", {"method": method, "path": path, "body": value})
        except ValueError:
            say("got", "http", {"method": method, "path": path, "body": body.hex()})
            raise Wrong("not JSON", 400, None) from None
        path, _, query = path.partition("?")
        parts = path.strip("/").split("/")
        if parts[:2] != ["api", "v1"] or len(parts) < 3 or query:
            raise Wrong(f"no such path: {path}", 404, None)
        if parts[2] == "new":
            if method != "POST" or len(parts) > 3:
                raise Wrong("new is only for POST", 404, None)
            if time.monotonic() > self.window:
                return 403, None
            self.window = 0
            token = secrets.token_hex(16)
            self.tokens.add(token)
            return 200, {"auth_token": token}
        if parts[2] not in self.tokens:
            raise Wrong("a message with an unknown token", 401, None)
        rest = parts[3:]
        if method == "DELETE" and not rest:
            self.tokens.remove(parts[2])
            return 204, None
        if method == "GET":
            found = self.info()
            if self.kind == "strip" and rest and rest != ["state"]:
                if rest == ["length"]:
                    return 200, {"numLEDs": self.values["zones"]}
                if rest == ["effects", "select"]:
                    return 200, self.values["select"]
                if len(rest) == 2 and rest[0] == "state" and rest[1] in found["state"]:
                    limits = {"brightness": {"min": 1, "max": 100}, "ct": {"min": 2127, "max": 6535}}
                    one = found["state"][rest[1]]
                    return 200, {rest[1]: {**one, **limits.get(rest[1], {})} if isinstance(one, dict) else one}
                raise Wrong(f"no such path: {path}", 404, None)
            for step in rest:
                if not isinstance(found, dict) or step not in found:
                    raise Wrong(f"no such path: {path}", 404, None)
                found = found[step]
            return 200, found
        if method == "PUT" and rest == ["identify"]:
            return 204, None
        if method != "PUT" or not isinstance(value, dict) or not value:
            raise Wrong(f"{method} {path} with {value}", 400, None)
        if rest == ["state"]:
            return self.put_state(value)
        if rest == ["effects"] and len(value) == 1:
            if "select" in value:
                if value["select"] not in list(self.effects):
                    raise Wrong(f"no such effect: {value['select']}", 400 if self.kind == "strip" else 404, None)
                self.change("select", value["select"])
                return 204, None
            if isinstance(value.get("write"), dict):
                return self.write(value["write"])
        if self.kind != "strip" and rest == ["panelLayout"] and list(value) == ["globalOrientation"]:
            self.orientation = self.number("globalOrientation", value["globalOrientation"], (0, 360), self.orientation)
            say("stored", "global orientation")
            return 204, None
        if self.kind == "panels" and rest == ["rhythm", "rhythmMode"] and value in ({"rhythmMode": 0}, {"rhythmMode": 1}):
            self.rhythm = value["rhythmMode"]
            return 204, None
        raise Wrong(f"PUT {path} does not take {value}", 400 if rest and rest[0] in ("effects", "panelLayout", "rhythm") else 404, None)

    def number(self, name, value, limits, old):
        bad = 400 if self.kind == "strip" else 422
        allowed = [{"value"}] if self.kind == "strip" else [{"value"}, {"increment"}] + [{"value", "duration"}] * (name == "brightness")
        if not isinstance(value, dict) or set(value) not in allowed or any(type(n) is not int for n in value.values()):
            raise Wrong(f"{name} does not take {value}", 400, None)
        if "increment" in value:
            return min(max(old + value["increment"], limits[0]), limits[1])
        if not limits[0] <= value["value"] <= limits[1] or value.get("duration", 0) < 0:
            raise Wrong(f"{name} {value['value']} is not in {limits}", bad, None)
        return value["value"]

    def put_state(self, value):
        limits, new = {**LIMITS, **({"brightness": (1, 100), "ct": (2127, 6500)} if self.kind == "strip" else {})}, {}
        for name, one in value.items():
            if name == "on":
                if not isinstance(one, dict) or set(one) != {"value"} or type(one["value"]) is not bool:
                    raise Wrong(f"on does not take {one}", 400, None)
                new["on"] = int(one["value"])
            elif name in limits:
                new[name] = self.number(name, one, limits[name], self.values[name])
            else:
                raise Wrong(f"state has no {name} to write", 400, None)
        if "ct" in new and new.keys() & {"hue", "sat"}:
            raise Wrong("ct together with hue or sat", 400, None)
        for name, one in new.items():
            self.change(name, one)
        return 204, None

    def info(self):
        v, strip = self.values, self.kind == "strip"
        limits = {**LIMITS, **({"ct": (0, 100)} if self.model == "NL22" else {})}  # known issue of 1.5.0
        state = {n: {"value": v[n], "max": high, "min": low} for n, (low, high) in limits.items()}
        info = {"name": v["name"], "serialNo": "S18374A%04d" % int(self.address.split(".")[-1]), "manufacturer": "Nanoleaf", "firmwareVersion": v["fw"], "model": self.model,
                "state": {"on": {"value": bool(v["on"])}, **state, "colorMode": v["colorMode"]}}
        if strip:
            return {**info, "hardwareVersion": "1.1.0"}
        info["effects"] = {"select": v["select"], "effectsList": list(self.effects)}
        layout = [dict(zip(("panelId", "x", "y", "o", "shapeType"), p)) for p in self.panels]
        info["panelLayout"] = {"layout": {"numPanels": len(layout), "sideLength": self.side, "positionData": layout},
                               "globalOrientation": {"value": self.orientation, "max": 360, "min": 0}}
        if self.kind == "panels":
            info["rhythm"] = {"rhythmConnected": False, "rhythmActive": False, "rhythmId": 309, "hardwareVersion": "1.4", "firmwareVersion": "1.7-R",
                              "auxAvailable": False, "rhythmMode": self.rhythm, "rhythmPos": {"x": 299, "y": -86, "o": 300}}
        return info

    def write(self, m):
        command, name, kind, strip = m.get("command"), m.get("animName"), m.get("animType"), self.kind == "strip"

        def need(right, why, status=400):
            if not right:
                raise Wrong(f"{command}: {why}", status, None)
        need(not set(m) - KEYS, f"unknown fields {sorted(set(m) - KEYS)}")
        missing = 400 if strip else 404
        if command == "requestAll":
            return 200, {"animations": list(self.effects.values())}
        if command == "requestPlugins":
            return 200, [FLOW] if strip else {"plugins": [{"uuid": FLOW, "name": "Flow", "type": "color", "author": "Nanoleaf", "pluginConfig": []}]}
        if command in ("request", "delete", "rename"):
            need(name in list(self.effects), f"no such effect: {name}", missing)
            if command == "request":
                return 200, self.effects[name]
            need(command == "delete" or not strip and isinstance(m.get("newName"), str), "not possible here, or without newName")
            effect = self.effects.pop(name)
            if command == "rename":
                self.effects[m["newName"]] = {**effect, "animName": m["newName"]}
            say("stored", f"effect {name}: {command}")
            return 204, None
        need(command in ("add", "display") or command == "displayTemp" and not strip, "unknown command")
        if kind == "extControl":
            need(command == "display", "extControl is only for display")
            version = m.get("extControlVersion", "v1")
            need(version == "v2" or version == "v1" and self.kind == "panels", f"{self.model} does not stream with {version}")
            self.change("select", "*ExtControl*")
            self.stream, self.fixed = int(version[1]), {}
            self.times.clear()
            if self.kind == "panels":
                return 200, {"streamControlIpAddr": self.address, "streamControlPort": self.port, "streamControlProtocol": "udp"}
            return 204, None
        before = {n: self.values[n] for n in ("colorMode", "select")}, self.palette, self.fixed, self.stream
        if command == "displayTemp":
            need(type(m.get("duration")) is int and m["duration"] > 0, "without duration")
        if command == "displayTemp" and name in list(self.effects) and not kind:
            self.change("select", name)
        else:
            need(kind == "plugin" or not strip and kind in ("random", "flow", "wheel", "fade", "highlight", "explode", "custom", "static")
                 or kind == "solid" and command == "displayTemp", f"animType {kind}")
            need(command != "add" or isinstance(name, str) and name and name[0] != "*", "without a name, or with a reserved one")
            try:
                fixed, palette = self.paint(m)
            except (KeyError, TypeError, ValueError, IndexError, AttributeError) as why:
                raise Wrong(f"{command}: {type(why).__name__} {why} in {m}", 400, None) from None
            if command == "add":
                self.effects[name] = {n: x for n, x in m.items() if n != "command"}
                say("stored", f"effect {name}: add")
                return 204, None
            self.change("select", "*Dynamic*" if fixed is None else "*Static*")
            self.fixed, self.palette = fixed, palette
            if kind == "solid":
                self.values["select"] = "*Solid*"
        if self.temporary:
            self.temporary.cancel()
            self.temporary = None
        if command == "displayTemp":
            def back():
                self.temporary = None
                self.values.update(before[0])
                self.palette, self.fixed, self.stream = before[1:]
                self.look()
            self.temporary = self.loop.call_later(m["duration"], back)
        return 204, None


if __name__ == "__main__":
    if sys.argv[2] not in MODELS:
        sys.exit(f"kinds: {', '.join(MODELS)}")
    Nanoleaf(sys.argv[1], sys.argv[2]).run(sys.argv[3:])
