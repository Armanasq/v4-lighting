"""Pretended LIFX device: bulb, strip, tiles, Candle, Ceiling or switch.

    fake_lifx.py ADDRESS PRODUCT [fw=3.70 zones=16 tiles=1 user_x=0,1 user_y=0,0 place=RightSideUp,RotatedLeft label=... power=1
                 hue=0 saturation=0 brightness=65535 kelvin=3500 effect=0 silent=0 lose=0 slow=0]

place is one of PLACES for each tile. hue, saturation, brightness and power are the 16 bit numbers of the messages (power=1 is on).
Documents, all of LIFX (lan.developer.lifx.com, and github.com/LIFX):
- header, reserved bytes, source 0 and 1: "What is in a LIFX message", "Encoding a LIFX packet"
- which message gets which answer, discovery, acknowledgement first: "Communicating with a device", "Querying the device for data",
  "Information messages", "Changing a device" (State after Set shows what was before the change)
- sizes: public-protocol/protocol.yml; which product and firmware has which messages: products/products.json, copied to PRODUCTS
- order of zones, orientation: "Lightstrip...", "Tiles"; hue, kelvin: "Representing Color with HSBK"; end colors: "Waveforms"
Chosen here, for they do not say it:
- a message for another kind of device is acknowledged but has no other answer (a switch: StateUnhandled); a malformed one has none
- a request that arrives while the answer of an earlier one is due is dropped. The same request again after 0.25 s is fine
- only a SetEffect message with type OFF ends a firmware effect. While it runs a fixed rainbow is shown
- LightState of a device with zones tells zone 0; every StateMultiZone has 8 real zones, also those after end_index
- frame buffers: 2 if there are more than 64 zones, otherwise 1. The Candle has 5 x 6 zones, the Ceilings 8 x 8 and 16 x 8
"""
import colorsys
import socket
import struct
import sys
import time

from fake_govee import Fake, Wrong, kelvin_rgb, say

# product: name, features, kelvin, [(firmware from which on, features added, kelvin)], width and height of a tile
PRODUCTS = {
    10: ("LIFX White 800", (), (2700, 6500), [], None),
    27: ("LIFX (A19)", ("color",), (2500, 9000), [((2, 80), (), (1500, 9000))], None),
    31: ("LIFX Z", ("color", "multizone"), (2500, 9000), [], None),
    32: ("LIFX Z", ("color", "multizone"), (2500, 9000), [((2, 77), ("extended_multizone",), (2500, 9000)), ((2, 80), (), (1500, 9000))], None),
    38: ("LIFX Beam", ("color", "multizone"), (2500, 9000), [((2, 77), ("extended_multizone",), (2500, 9000)), ((2, 80), (), (1500, 9000))], None),
    55: ("LIFX Tile", ("color", "matrix", "chain"), (2500, 9000), [], (8, 8)),
    57: ("LIFX Candle Color", ("color", "matrix"), (2500, 9000), [((3, 50), (), (1500, 9000))], (5, 6)),
    70: ("LIFX Switch", ("relays", "buttons"), None, [], None),
    176: ("LIFX Ceiling", ("color", "matrix"), (1500, 9000), [((4, 148), (), (1000, 10000))], (8, 8)),
    201: ("LIFX Ceiling 13x26", ("color", "matrix"), (1500, 9000), [((4, 148), (), (1000, 10000))], (16, 8)),
}
PLACES = {"RightSideUp": (12, -1000, 9), "UpsideDown": (12, 1000, 9), "RotatedRight": (1000, 12, 9), "RotatedLeft": (-1000, 12, 9),
          "FaceDown": (12, 9, 1000), "FaceUp": (12, 9, -1000), "invalid": (-1, -1, -1)}
COLOR = "hue:H saturation:H brightness:H kelvin:H"
WAVE = f"reserved6:s transient:? {COLOR} period:I cycles:f skew_ratio:h waveform:B"
# type: name, needed feature, fields. ? must be 0 or 1, s is bytes. Everything from 101 to 149 needs a light.
MESSAGES = {
    2: ("GetService", "", ""), 14: ("GetHostFirmware", "", ""), 16: ("GetWifiInfo", "", ""), 18: ("GetWifiFirmware", "", ""),
    20: ("GetPower", "", ""), 21: ("SetPower", "", "level:H"), 23: ("GetLabel", "", ""), 24: ("SetLabel", "", "label:32s"),
    32: ("GetVersion", "", ""), 34: ("GetInfo", "", ""), 38: ("SetReboot", "", ""), 48: ("GetLocation", "", ""),
    49: ("SetLocation", "", "location:16s label:32s updated_at:Q"), 51: ("GetGroup", "", ""),
    52: ("SetGroup", "", "group:16s label:32s updated_at:Q"), 58: ("EchoRequest", "", "echoing:64s"),
    101: ("GetColor", "light", ""), 102: ("SetColor", "light", f"reserved6:s {COLOR} duration:I"), 103: ("SetWaveform", "light", WAVE),
    116: ("GetLightPower", "light", ""), 117: ("SetLightPower", "light", "level:H duration:I"),
    119: ("SetWaveformOptional", "light", WAVE + " set_hue:? set_saturation:? set_brightness:? set_kelvin:?"),
    120: ("GetInfrared", "infrared", ""), 122: ("SetInfrared", "infrared", "brightness:H"),
    142: ("GetHevCycle", "hev", ""), 143: ("SetHevCycle", "hev", "enable:? duration_s:I"), 145: ("GetHevCycleConfiguration", "hev", ""),
    146: ("SetHevCycleConfiguration", "hev", "indication:? duration_s:I"), 148: ("GetLastHevCycleResult", "hev", ""),
    501: ("SetColorZones", "multizone", f"start_index:B end_index:B {COLOR} duration:I apply:B"),
    502: ("GetColorZones", "multizone", "start_index:B end_index:B"), 507: ("GetMultiZoneEffect", "multizone", ""),
    508: ("SetMultiZoneEffect", "multizone", "instanceid:I type:B reserved6:2s speed:I duration:Q reserved7:4s reserved8:4s parameters:32s"),
    510: ("SetExtendedColorZones", "extended_multizone", "duration:I apply:B zone_index:H colors_count:B colors:656s"),
    511: ("GetExtendedColorZones", "extended_multizone", ""),
    701: ("GetDeviceChain", "matrix", ""), 703: ("SetUserPosition", "matrix", "tile_index:B reserved6:2s user_x:f user_y:f"),
    707: ("Get64", "matrix", "tile_index:B length:B reserved6:s x:B y:B width:B"),
    715: ("Set64", "matrix", "tile_index:B length:B fb_index:B x:B y:B width:B duration:I colors:512s"),
    716: ("CopyFrameBuffer", "matrix", "tile_index:B length:B src_fb_index:B dst_fb_index:B src_x:B src_y:B dst_x:B dst_y:B width:B height:B "
          "duration:I reserved1:s"),
    718: ("GetTileEffect", "matrix", "reserved0:s reserved1:s"),
    719: ("SetTileEffect", "matrix", "reserved0:s reserved1:s instanceid:I type:B speed:I duration:Q reserved2:4s reserved3:4s skyType:B "
          "reserved4:3s cloudSaturationMin:B reserved5:3s reserved6:24s palette_count:B palette:128s"),
    816: ("GetRPower", "relays", "relay_index:B"), 817: ("SetRPower", "relays", "relay_index:B level:H"),
    909: ("GetButtonConfig", "buttons", ""), 910: ("SetButtonConfig", "buttons", "haptic_duration_ms:H backlight_on_color:8s backlight_off_color:8s"),
}
ALWAYS_ANSWERED = {58}  # and everything that is named Get
NO_STATE = {38, 703, 715, 716}


def colors(data):
    return [list(c) for c in struct.iter_unpack("<4H", data)]


def pack(zones, count):
    return b"".join(struct.pack("<4H", *z) for z in zones[:count]).ljust(count * 8, b"\0")


class Lifx(Fake):
    def __init__(self, address, product):
        super().__init__(address, {"fw": "3.70", "zones": 16, "tiles": 1, "user_x": "", "user_y": "", "place": "", "label": f"Pretended {product}",
                                   "power": 65535, "hue": 0, "saturation": 0, "brightness": 65535, "kelvin": 3500, "effect": 0})
        self.product, (_, self.base, self.kelvin, self.upgrades, self.size) = product, PRODUCTS[product]
        self.serial = b"\xd0\x73\xd5" + socket.inet_aton(address)[1:]
        self.name = f"LIFX device {self.serial[-1]}"
        self.location, self.group = (bytes([i]) * 16 + name.ljust(32, b"\0") + struct.pack("<Q", 1700000000 * 10**9)
                                     for i, name in ((1, b"Home"), (2, b"Desk")))
        self.waiting, self.born = [], time.monotonic()  # waiting: (time of the answer, time of arrival, type and payload)
        self.zones, self.pending, self.relays = [], {}, [0] * 4
        self.no_effect = struct.pack("<4x B 54x", 0) if "multizone" in self.base else bytes(186)
        self.running = self.no_effect
        self.buttons = struct.pack("<H", 50) + bytes(16)
        self.change("fw", "4.112" if product > 170 else "3.70")

    # the state
    def change(self, name, value):
        v = self.values
        v[name] = value
        if name == "fw":
            self.firmware = tuple(map(int, value.split(".")))
            has = [u for u in self.upgrades if self.firmware >= u[0]]
            self.features = {*self.base, *(f for u in has for f in u[1]), *(["light"] if self.kelvin else [])}
            self.range = has[-1][2] if has else self.kelvin
        elif name == "power":
            v["power"] = 65535 if value else 0
        elif name == "effect":
            if value and not self.features & {"multizone", "matrix"}:
                raise SystemExit("this product has no firmware effects")
            if value and self.running[4] == 0 or not value:
                kind = bytes([value and (1 if "multizone" in self.base else 2)])
                self.running = self.no_effect[:4] + kind + self.no_effect[5:]
        if name in ("hue", "saturation", "brightness", "kelvin"):
            for zone in self.zones:
                zone[("hue", "saturation", "brightness", "kelvin").index(name)] = value
        if name in ("fw", "zones", "tiles", "user_x", "user_y", "place"):
            if v["tiles"] > (5 if "chain" in self.base else 1) or not 0 < v["zones"] < 256:
                raise SystemExit("too many tiles or zones")
            split = {n: v[n].split(",") if v[n] else [] for n in ("user_x", "user_y", "place")}

            def one(n, i, other):
                return split[n][i] if i < len(split[n]) else other
            self.chain = [[float(one("user_x", i, i)), float(one("user_y", i, 0)), PLACES[one("place", i, "RightSideUp")]] for i in range(v["tiles"])]
            self.each = self.size[0] * self.size[1] if self.size else 0
            count = v["tiles"] * self.each if self.size else v["zones"] if "multizone" in self.base else 1 if self.kelvin else 0
            self.buffers = 2 if self.each > 64 else 1
            new = [v["hue"], v["saturation"], v["brightness"], v["kelvin"]]
            self.zones = (self.zones + [new[:] for _ in range(count)])[:count]
            self.hidden = [[[0, 0, 0, 3500] for _ in range(count)] for _ in range(self.buffers - 1)]

    def picture(self):
        if self.values["effect"]:
            zones = [[i * 65536 // len(self.zones), 65535, 65535, 3500] for i in range(len(self.zones))]
        else:
            zones = self.zones
        shown = []
        for hue, saturation, brightness, kelvin in zones:
            s = saturation / 65535 if "color" in self.features else 0
            level = brightness / 65535 if self.values["power"] else 0
            full = colorsys.hsv_to_rgb(hue / 65536, 1, 1)
            shown.append(tuple(level * (s * c + (1 - s) * w) for c, w in zip(full, kelvin_rgb(kelvin))))
        return shown

    def state(self):
        return {"product": self.product, "serial": self.serial.hex(), "features": sorted(self.features), "colors": self.zones,
                "chain": self.chain, "relays": self.relays, "running": self.running.hex()}

    async def start(self):
        self.sock = self.listen(56700, lambda data, sender: self.take(data, sender, False))
        self.listen_broadcast(56700, lambda data, sender: self.take(data, sender, True))
        if self.firmware >= (4, 110):
            self.announce("_lifx._udp.local", 56700, [f"id={self.serial.hex()}", "fw=%d.%d" % self.firmware, f"p={self.product}"])

    # a message
    def take(self, data, sender, broadcast):
        def need(right, why):
            if not right:
                raise Wrong(f"{why}: {data[:36].hex()} + {len(data) - 36} bytes")
        if len(data) < 36:
            say("got", "?", {"bytes": data.hex()})
        need(len(data) >= 36, "shorter than a header")
        size, frame, source, target, reserved, flags, sequence, reserved2, kind, reserved3 = struct.unpack("<HHI8s6sBB8sHH", data[:36])
        tagged, payload = frame >> 13 & 1, data[36:]
        name, feature, fields = MESSAGES.get(kind, ("?", "", ""))
        head = {"type": kind, "tagged": tagged, "source": source, "target": target.hex(), "res_required": flags & 1, "ack_required": flags >> 1 & 1,
                "sequence": sequence}
        names = [f.split(":") for f in fields.split()]
        form = "<" + "".join("1s" if t == "s" else "B" if t == "?" else t for _, t in names)
        fits = name != "?" and struct.calcsize(form) == len(payload)
        m = dict(zip([n for n, _ in names], struct.unpack(form, payload))) if fits else {"bytes": payload.hex()}
        for n in ("colors", "palette"):
            if n in m:
                m[n] = colors(m[n])
        say("got", name, {**head, **{n: (x.split(b"\0")[0].decode("utf-8", "replace") if n == "label" else x.hex()) if isinstance(x, bytes) else x
                                     for n, x in m.items() if not n.startswith("reserved")}})
        need(size == len(data), "size is not the size of the message")
        need(frame & 0xFFF == 1024, "protocol is not 1024")
        need(frame >> 12 & 1, "addressable is not 1")
        need(frame >> 14 == 0, "origin is not 0")
        need(source > 1, "source 0 and 1 are reserved")
        need(not (any(reserved) or any(reserved2) or reserved3 or flags & 0xFC or any(target[6:])), "reserved bits are not 0")
        if tagged or not any(target):
            need(not any(target), "tagged, but with a target")
            need(kind == 2 or tagged, "to no target, but not tagged")
            need(kind == 2 or broadcast, "tagged, but not broadcast")
        elif target[:6] != self.serial:
            need(broadcast, "for another device")
            return
        need(name != "?", f"unknown type {kind}")
        need(fits, f"{name} has {struct.calcsize(form)} bytes of payload")
        need(not any(any(x) for n, x in m.items() if n.startswith("reserved")), "reserved bytes are not 0")
        need(all(m[n] < 2 for n, t in names if t == "?"), "a BoolInt is not 0 or 1")
        # one request at a time
        now, same = time.monotonic(), (kind, payload)
        self.waiting = [w for w in self.waiting if w[0] > now]
        need(all(w[2] == same and now - w[1] >= .25 for w in self.waiting), f"{name} overlaps with a request that is not answered yet")
        is_get = name.startswith("Get") or kind in ALWAYS_ANSWERED
        if not is_get and not flags & 3:
            say("wrong", f"{name} asks for no answer, so nobody knows whether it arrived")
        answers = [(45, b"")] if flags & 2 else []
        due = .005
        if feature and feature not in self.features:
            if "relays" in self.features:
                answers.append((223, struct.pack("<H", kind)))
            self.send(answers, sender, source, sequence, due, same)
            raise Wrong(f"{name} is not for product {self.product} with firmware {self.values['fw']}, it needs {feature}")
        before = self.answer(kind, m)
        if not is_get:
            self.obey(kind, name, m)
        if is_get or flags & 1 and kind not in NO_STATE:
            answers += self.answer(kind, m) if kind in (24, 49, 52, 817, 910) else before
        self.send(answers, sender, source, sequence, due, same)

    def send(self, answers, sender, source, sequence, due, same):
        now = time.monotonic()
        if answers:
            self.waiting.append((now + due + self.values["slow"], now, same))
        for kind, payload in answers:
            data = struct.pack("<HHI8s6xBB8xHH", 36 + len(payload), 0x1400, source, self.serial + b"\0\0", 0, sequence, kind, 0) + payload
            self.later(due, self.sock.sendto, data, sender)

    def rows(self, tile, x, y, width, count=64):
        """Places in self.zones of a rectangle of a tile, None for what is beyond its edge."""
        across, down = self.size
        return [tile * self.each + (y + i // width) * across + x + i % width if x + i % width < across and y + i // width < down else None
                for i in range(count)]

    def rectangle(self, m, where="", height=1):
        x, y, width, last = m[where + "x"], m[where + "y"], m["width"], m["tile_index"] + max(m["length"], 1)
        if m["tile_index"] >= len(self.chain) or not width or x + width > self.size[0] or y + height > self.size[1]:
            raise Wrong(f"beyond the {len(self.chain)} tiles of {self.size}: { {n: v for n, v in m.items() if n != 'colors'} }")
        return x, y, width, min(last, len(self.chain))

    def answer(self, kind, m):
        """[(type, payload)] of the State messages"""
        v, zones = self.values, self.zones
        label = v["label"].encode()[:32].ljust(32, b"\0")
        version = struct.pack("<3I", 1, self.product, 0)
        firmware = struct.pack("<QQHH", 1600000000 * 10**9, 0, self.firmware[1], self.firmware[0])
        if kind == 2:
            return [(3, struct.pack("<BI", service, 56700)) for service in (1, 5)]
        if kind in (14, 18):
            return [(kind + 1, firmware)]
        if kind == 16:
            return [(17, struct.pack("<f10x", 1e-5))]
        if kind in (20, 21, 116, 117):
            return [(22 if kind < 100 else 118, struct.pack("<H", v["power"]))]
        if kind in (23, 24):
            return [(25, label)]
        if kind == 32:
            return [(33, version)]
        if kind == 34:
            return [(35, struct.pack("<3Q", time.time_ns(), int((time.monotonic() - self.born) * 1e9), 0))]
        if kind in (48, 49):
            return [(50, self.location)]
        if kind in (51, 52):
            return [(53, self.group)]
        if kind == 58:
            return [(59, m["echoing"])]
        if kind in (101, 102, 103, 119):
            return [(107, struct.pack("<4H2xH", *zones[0], v["power"]) + label + bytes(8))]
        if kind in (501, 502):
            first, last, count = m["start_index"], m["end_index"], len(zones)
            if first > last or first >= count or count <= last < 255:
                raise Wrong(f"zones {first} to {last} of {count} (only 255 may stand for the last one)")
            last = min(last, count - 1)
            if first == last:
                return [(503, bytes([count, first]) + pack(zones[first:], 1))]
            return [(506, bytes([count, i]) + pack(zones[i:], 8)) for i in range(first, last + 1, 8)]
        if kind in (507, 508):
            return [(509, self.running)]
        if kind in (510, 511):
            return [(512, struct.pack("<HHB", len(zones), i, min(82, len(zones) - i)) + pack(zones[i:], 82)) for i in range(0, len(zones), 82)]
        if kind == 701:
            tiles = b"".join(struct.pack("<3h2xffBBB", *place, x, y, *self.size, self.buffers) + version + firmware + bytes(4) for x, y, place in self.chain)
            return [(702, b"\0" + tiles.ljust(880, b"\0") + bytes([len(self.chain)]))]
        if kind == 707:
            x, y, width, last = self.rectangle(m)
            return [(711, bytes([t, 0, x, y, width]) + pack([[0] * 4 if i is None else zones[i] for i in self.rows(t, x, y, width)], 64))
                    for t in range(m["tile_index"], last)]
        if kind in (718, 719):
            return [(720, b"\0" + self.running)]
        if kind in (816, 817):
            if m["relay_index"] >= len(self.relays):
                raise Wrong(f"relay {m['relay_index']} of {len(self.relays)}")
            return [(818, struct.pack("<BH", m["relay_index"], self.relays[m["relay_index"]]))]
        if kind in (909, 910):
            return [(911, self.buttons)]
        return []

    def obey(self, kind, name, m):
        v = self.values

        def good(used):
            for color in used:
                if not self.range[0] <= color[3] <= self.range[1]:
                    raise Wrong(f"{name}: kelvin {color[3]} is not in {self.range}")
            return [list(c) for c in used]

        def level():
            if m["level"] not in (0, 65535):
                raise Wrong(f"{name}: level {m['level']} is neither 0 nor 65535")
            return m["level"]
        if "level" in m and kind != 817:
            v["power"] = level()
        elif kind == 24:
            v["label"] = m["label"].split(b"\0")[0].decode("utf-8", "replace")
            say("stored", "label")
        elif kind in (49, 52):
            data = m["location" if kind == 49 else "group"] + m["label"] + struct.pack("<Q", m["updated_at"])
            self.location, self.group = (data, self.group) if kind == 49 else (self.location, data)
            say("stored", "location" if kind == 49 else "group")
        elif kind in (102, 103, 119):
            wanted = [m[n] for n in ("hue", "saturation", "brightness", "kelvin")]
            use = [m.get("set_" + n, 1) for n in ("hue", "saturation", "brightness", "kelvin")]
            if use[3]:
                good([wanted])
            if m.get("waveform", 0) > 4:
                raise Wrong(f"{name}: waveform {m['waveform']}")
            if not (m.get("transient") or m.get("waveform") in (1, 3)):  # these end where they began
                self.zones = [[w if u else z for w, u, z in zip(wanted, use, zone)] for zone in self.zones]
        elif kind in (501, 510):
            if m["apply"] > 2:
                raise Wrong(f"{name}: apply {m['apply']}")
            if kind == 501:
                new = {i: c for i in range(m["start_index"], min(m["end_index"], len(self.zones) - 1) + 1)
                       for c in good([[m[n] for n in ("hue", "saturation", "brightness", "kelvin")]])}
            else:
                first, count = m["zone_index"], m["colors_count"]
                if count > 82 or first + count > len(self.zones) or not count and m["apply"] != 2:
                    raise Wrong(f"{name}: {count} colors from zone {first} of {len(self.zones)}")
                new = dict(enumerate(good(m["colors"][:count]) if m["apply"] != 2 else [], first))
            if m["apply"] != 2:  # APPLY_ONLY: what was sent before
                self.pending.update(new)
            if m["apply"]:
                for i, color in self.pending.items():
                    if i < len(self.zones):
                        self.zones[i] = color
                self.pending = {}
        elif kind in (508, 719):
            if m["type"] not in ((0, 1) if kind == 508 else (0, 2, 3, 5) if self.product > 170 and self.firmware >= (4, 4) else (0, 2, 3)):
                raise Wrong(f"{name}: type {m['type']}")
            if m.get("palette_count", 0) > 16 or m.get("skyType", 0) > 2:
                raise Wrong(f"{name}: palette_count or skyType")
            if kind == 508:
                self.running = struct.pack("<IB2xIQ8x", m["instanceid"], m["type"], m["speed"], m["duration"]) + m["parameters"]
            else:
                self.running = (struct.pack("<IBIQ8xB3xB27xB", m["instanceid"], m["type"], m["speed"], m["duration"], m["skyType"],
                                            m["cloudSaturationMin"], m["palette_count"]) + pack(m["palette"], 16))
            v["effect"] = int(m["type"] > 0)
        elif kind == 703:
            if m["tile_index"] >= len(self.chain):
                raise Wrong(f"{name}: tile {m['tile_index']} of {len(self.chain)}")
            self.chain[m["tile_index"]][:2] = m["user_x"], m["user_y"]
            say("stored", "user position")
        elif kind in (715, 716):
            if not m["length"] or m["tile_index"] + m["length"] > len(self.chain):
                raise Wrong(f"{name}: {m['length']} tiles from tile {m['tile_index']} of {len(self.chain)}")
            buffers = [self.zones, *self.hidden]
            if max(m.get(n, 0) for n in ("fb_index", "src_fb_index", "dst_fb_index")) >= self.buffers:
                raise Wrong(f"{name}: there are {self.buffers} frame buffers")
            for tile in range(m["tile_index"], m["tile_index"] + m["length"]):
                if kind == 715:
                    x, y, width, _ = self.rectangle(m)
                    pairs = [(i, c) for i, c in zip(self.rows(tile, x, y, width), m["colors"]) if i is not None]
                    good(c for _, c in pairs)
                    for i, color in pairs:
                        buffers[m["fb_index"]][i] = list(color)
                else:
                    count = m["width"] * m["height"]
                    here, there = (self.rows(tile, *self.rectangle(m, n, m["height"])[:3], count) for n in ("src_", "dst_"))
                    if not count:
                        raise Wrong(f"{name}: nothing to copy")
                    for i, color in zip(there, [list(buffers[m["src_fb_index"]][i]) for i in here]):
                        buffers[m["dst_fb_index"]][i] = color
        elif kind == 817:
            self.relays[m["relay_index"]] = level()
        elif kind == 910:
            if m["haptic_duration_ms"] > 500:
                raise Wrong(f"{name}: haptic_duration_ms {m['haptic_duration_ms']}")
            self.buttons = struct.pack("<H", m["haptic_duration_ms"]) + m["backlight_on_color"] + m["backlight_off_color"]
            say("stored", "button config")


if __name__ == "__main__":
    if sys.argv[2] not in map(str, PRODUCTS):
        sys.exit(f"products: {', '.join(f'{p} {PRODUCTS[p][0]}' for p in PRODUCTS)}")
    Lifx(sys.argv[1], int(sys.argv[2])).run(sys.argv[3:])
