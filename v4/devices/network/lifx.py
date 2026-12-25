"""LIFX lamps, strips and tiles, with LIFX's own LAN protocol over UDP.

Source: lan.developer.lifx.com, and products.json of github.com/LIFX/products (6bf0f423f4a7) for what each product can do.
Some of these lamps start again and again when they get a request while they work on another one, so ask() sends one, waits for its
answer, and repeats it only after that did not come.
Stored: not known. LIFX does not say whether a lamp keeps each color in its memory, so it gets one color per second, which it fades
itself. It is never sent a name, group, place, Wi-Fi setting or firmware effect.
"""
import random
import re
import struct
import time

from . import net, store
from ..base import WRITTEN
from .light import CHOSEN, CLOSED, OFF, NetworkLight, hsv

NAME, SERVICE, PORT, NEEDS = "LIFX", "_lifx._udp.local", 56700, ("address",)
HINT = "LIFX lights need no pairing once they are in your Wi-Fi. If one is not found, its address is shown by your router."
WARNING = ("Slow: one color per second, faded. Nobody has published whether these lights store every color in their memory, so prefer calm pictures. "
           "A color that you choose in the LIFX app meanwhile is replaced by the next one from here. An effect is left alone. " + CLOSED)
SOURCE = "the light"
SIZE = "assumed, for 8 zones per metre, until you set it on the desk"
FADE = 1000     # milliseconds of each change
WAIT = .8       # seconds for an answer
ACK, WHITE = 45, 6500
SIZES = {3: 5, 15: 20, 33: 12, ACK: 0, 107: 52, 223: 2, 506: 66, 509: 59, 512: 661, 702: 882, 711: 517, 720: 187}  # bytes, from protocol.yml


def _products(ranges):
    return {n for part in ranges.split() for first, _, last in [part.partition("-")] for n in range(int(first), int(last or first) + 1)}


LIGHTS = _products("1-3 10-15 18-33 36-40 43-46 49-57 59-68 72 81-82 85-88 90-94 96-102 109-114 117-138 141-144 151-156 161-182 185-188 "
                   "191-192 201-208 211 213-225 229 259-276 279-283 300 317-318")
STRIPS = _products("31-32 38 56 117-120 141-144 151-152 161-162 203-208 211 213-214 279 300")
TILES = _products("55 57 68 137-138 171-174 176-177 185-186 201-202 215-222 229 263-268 275-276")
WHITES = _products("10-13 18-19 39 50-51 54 60-61 66-67 81-82 85-88 96 100-102 113-114 125-128 131-134")  # they have no color


def header(kind, size=0, source=2, target=bytes(6), number=0, ack=False):
    tagged = 0 if any(target) else 0x2000
    return struct.pack("<HHI8s6xBB8xHH", 36 + size, 0x1400 | tagged, source, target, 2 * ack, number, kind, 0)


PROBE = "broadcast", PORT, header(2), 0


def read(data):
    """(type, source, target, number, payload) of a message. A payload always has the size that LIFX documents for its type."""
    if len(data) < 36:
        raise ValueError("This is not a message of a LIFX light")
    size, frame, source, target, number, kind = struct.unpack_from("<HHI8s7xB8xH", data)
    payload = data[36:36 + SIZES.get(kind, 0)]
    if size != len(data) or frame & 0xFFF != 0x400 or len(payload) != SIZES.get(kind, 0):
        raise ValueError("This is not a message of a LIFX light")
    return kind, source, target[:6], number, payload


def heard(data):
    kind, _, target, _, payload = read(data)
    if kind != 3 or not any(target):
        return None
    service, port = struct.unpack("<BI", payload)
    return {"name": f"LIFX {target.hex()[-6:]}", "serial": target.hex(), "port": port} if service == 1 and 0 < port < 65536 else None


def found(service):
    number = service["text"].get("id", "").lower()
    return {"name": service["name"], "serial": number if re.fullmatch("[0-9a-f]{12}", number) else ""}


class Lamp:
    """The connection to one lamp, with one request at a time."""
    def __init__(self, address, port, serial=""):
        self.udp, self.source, self.number, self.target = net.udp(address, port), random.randrange(2, 1 << 32), 0, bytes(6)
        try:
            self.ask(2, answer=3)
            if serial and serial != self.target.hex():
                raise net.Refused("Another light has this address now. Search again")
        except BaseException:
            self.udp.close()
            raise

    def ask(self, kind, payload=b"", answer=ACK, enough=lambda first: 1):
        """The payloads that answer a request, as many as `enough` tells from the first one."""
        self.number = self.number % 255 + 1
        message = header(kind, len(payload), self.source, self.target, self.number, answer == ACK) + payload
        for _ in range(2):  # the second time only if it did not answer
            self.udp.send(message)
            found, end = [], time.monotonic() + WAIT
            while (left := end - time.monotonic()) > 0:
                self.udp.settimeout(left)
                try:
                    said, source, target, number, data = read(self.udp.recv(2048))
                except (TimeoutError, ValueError):
                    continue
                if (source, number) != (self.source, self.number) or any(self.target) and target != self.target:
                    continue
                if said == 223:
                    raise ValueError("The light does not know this message")
                if said == answer:
                    self.target = target
                    found.append(data)
                    if len(found) >= enough(found[0]):
                        return found
        raise TimeoutError("The light does not answer")

    def color(self):
        """([hue, saturation, brightness, kelvin], on, name), all of them numbers up to 65535"""
        *color, power, name = struct.unpack("<4H2xH32s8x", self.ask(101, answer=107)[0])
        return color, power > 0, name.split(b"\0")[0].decode("utf-8", "replace")

    def zones(self, mode):
        """The colors of all zones, in the order of the light."""
        if mode == "tiles":
            colors = []
            for tile, (width, height, *_) in enumerate(self.tiles()):
                for y in range(0, height, 64 // width):
                    data, = self.ask(707, bytes((tile, 1, 0, 0, y, width)), 711)
                    colors += _colors(data[5:])[:width * min(64 // width, height - y)]
            return colors
        if mode == "zones":
            return self._zones(511, b"", 512, "<HHB", lambda count: (count + 81) // 82)
        return self._zones(502, b"\0\xff", 506, "<BB", lambda count: (count + 7) // 8)

    def _zones(self, kind, payload, answer, head, enough):
        size, colors = struct.calcsize(head), {}
        for data in self.ask(kind, payload, answer, lambda first: enough(struct.unpack_from(head, first)[0])):
            count, start, *_ = struct.unpack_from(head, data)
            colors.update(enumerate(_colors(data[size:]), start))
        if not 0 < count <= 1000 or not set(range(count)) <= set(colors):
            raise ValueError("The light sent zones that make no sense")
        return [colors[i] for i in range(count)]

    def tiles(self):
        """[(width, height, x, y, way that is down)]"""
        data, = self.ask(701, answer=702)
        found = []
        for i in range(int(net.number(data[881], 1, 16))):
            *tilt, x, y, width, height, _ = struct.unpack_from("<3h2x2f3B", data, 1 + 55 * i)
            if not 0 < width <= 64 or not 0 < height <= 64:
                raise ValueError("The light sent sizes that make no sense")
            found.append((width, height, net.number(x, -1000, 1000), net.number(y, -1000, 1000), turned(*tilt)))
        return found

    def effect(self, mode):
        """True while it runs an effect of its own, which would hide our colors."""
        return {"tiles": lambda: self.ask(718, bytes(2), 720)[0][5], "zones": lambda: self.ask(507, answer=509)[0][4],
                "strip": lambda: self.ask(507, answer=509)[0][4]}.get(mode, bool)() > 0


def _colors(data):
    return [list(color) for color in struct.iter_unpack("<4H", data)]


def turned(x, y, z):
    """Which way is down on a tile, as (steps to the right, steps to the next row) on the tile itself.

    Its sensor tells how gravity pulls: an upright tile has a negative y, one that hangs upside down a positive y, one turned to the
    right a positive x and one turned to the left a negative x. If z is the largest it lies flat, and three times -1 means that it
    does not know: both count as upright.
    """
    flat = abs(z) >= abs(x) and abs(z) >= abs(y)
    if flat or x == y == 0:
        return 0, 1
    return (1 if x > 0 else -1, 0) if abs(x) > abs(y) else (0, 1 if y < 0 else -1)


def places(tiles):
    """The place of every light in millimetres, y down, in the order of the tiles' own numbers, which run along its rows. A tile has 8 x 8
    lights and is 200 mm wide, the unit of the places of the middles, which count upwards."""
    points = []
    for _, _, across, up, (right, below) in tiles:
        for number in range(64):
            u, v = number % 8 - 3.5, number // 8 - 3.5  # from the middle, along a row and to the next row
            points.append([200 * across + 25 * (u * below - v * right), 25 * (u * right + v * below) - 200 * up])
    return points


def lights(address, port):
    lamp = Lamp(address, port)
    try:
        maker, product, _ = struct.unpack("<3I", lamp.ask(32, answer=33)[0])
        minor, major = struct.unpack("<16xHH", lamp.ask(14, answer=15)[0])
        if maker != 1 or product not in LIGHTS:
            raise ValueError("This LIFX product has no light, or is too new for this version of the app")
        number = lamp.target.hex()
        name = net.text(lamp.color()[2], default="LIFX")
        entry = {"id": store.ident("lifx", number), "family": "lifx", "address": address, "port": port, "name": name, "count": 1, "length": 60,
                 "serial": number, "firmware": f"{major}.{minor}", "mode": "white" if product in WHITES else "color"}
        told = ""
        if product in STRIPS:
            each = product != 31 and (product not in (32, 38) or (major, minor) >= (2, 77))
            entry["mode"] = "zones" if each else "strip"
            zones = len(lamp.zones(entry["mode"]))
            entry.update(count=zones if each else 1, length=zones * 125)
            told = f"{zones} zones" + ("" if each else ", lit in one color")
            if not each:
                entry["zone"] = max(2, zones)
        elif product in TILES:
            tiles, entry["mode"] = lamp.tiles(), "tiles"
            count = entry["count"] = sum(width * height for width, height, *_ in tiles)
            told = f"{count} zones on {len(tiles)} " + ("tile" if len(tiles) == 1 else "tiles")
            if len(tiles) == 1:
                entry.update(rows=tiles[0][1], length=tiles[0][0] * 25)
            elif all(tile[:2] == (8, 8) for tile in tiles):
                xs, ys = zip(*places(tiles))
                entry.update(points=[list(point) for point in zip(xs, ys)], length=round(max(max(xs) - min(xs), max(ys) - min(ys))))
            else:
                raise ValueError("These tiles have a shape that this version of the app does not know")
        entry["facts"] = [[key, value] for key, value in (("Name", name), ("Product number", str(product)), ("Zones", told),
                                                          ("Firmware", entry["firmware"]), ("Serial number", number)) if value]
        return [entry]
    finally:
        lamp.udp.close()


class Light(NetworkLight):
    proof = WRITTEN
    rate, calm, asks = 1., 6, True
    delay = FADE / 2000  # the middle of a change
    lamp = None

    def open(self):
        self.mode = self.entry.get("mode", "color")
        self.lamp = Lamp(self.entry["address"], self.entry["port"], self.entry["serial"])
        self.color, self.on, _ = self.lamp.color()
        if self.lamp.effect(self.mode):
            raise net.Refused("It runs an effect of its own. Stop that in the LIFX app")
        before = {"on": self.on, "color": self.color, "effect": False}
        if self.mode in ("zones", "strip", "tiles"):
            before["zones"] = self.lamp.zones(self.mode)
            if len(before["zones"]) != self.entry["count"] and self.mode != "strip":
                raise net.Refused(f"It has {len(before['zones'])} zones now, not {self.entry['count']}. Add it again")
        if self.mode == "tiles":
            self.sizes = [tile[:2] for tile in self.lamp.tiles()]
        self.found = before
        return before

    def check(self):
        start = time.monotonic()
        color, self.on, _ = self.lamp.color()
        self.measured(time.monotonic() - start)
        state = {"on": self.on, "color": color, "effect": self.lamp.effect(self.mode)}
        if self.known.left and self.mode in ("zones", "strip", "tiles"):  # it may be ours again now, so it needs all to give back later
            state["zones"] = self.lamp.zones(self.mode)
        return state

    def away(self, state):
        return OFF if not state["on"] else CHOSEN if state["effect"] else ""

    def shows(self, state, frame):
        """None for zones that were not asked for: nobody says what a light with zones tells as its one color."""
        if self.mode in ("zones", "strip", "tiles") and "zones" not in state:
            return None
        told, colors = state.get("zones") or [state["color"]], self._colors(frame)
        return state["on"] and all(abs(a - b) < 700 or i == 0 and (abs(a - b) > 64800 or not wanted[1]) for color, wanted in zip(
            told, colors * len(told) if len(colors) == 1 else colors) for i, (a, b) in enumerate(zip(color[:3], wanted[:3])) if wanted[2] or i == 2)

    def _power(self, on):
        self.lamp.ask(117, struct.pack("<HI", 65535 * on, FADE * on))
        self.on = on

    def _send(self, colors):
        """Color each zone, or all of a light that takes one color."""
        fade = FADE
        if self.mode == "tiles":
            at = 0
            for tile, (width, height) in enumerate(self.sizes):
                rows = 64 // width
                for y in range(0, height, rows):
                    some = colors[at:at + width * min(rows, height - y)]
                    at += len(some)
                    self.lamp.ask(715, struct.pack("<6BI", tile, 1, 0, 0, y, width, fade) + _pack(some).ljust(512, b"\0"))
        elif self.mode == "zones":
            for at in range(0, len(colors), 82):
                some = colors[at:at + 82]
                self.lamp.ask(510, struct.pack("<IBHB", fade, at + 82 >= len(colors), at, len(some)) + _pack(some).ljust(656, b"\0"))
        elif len(colors) > 1:  # an old strip gets its zones back: one message for neighbours of the same color
            starts = [i for i, color in enumerate(colors) if not i or color != colors[i - 1]] + [len(colors)]
            for start, end in zip(starts, starts[1:]):
                self.lamp.ask(501, struct.pack("<BB4HIB", start, end - 1, *colors[start], fade, end == len(colors)))
        else:
            self.lamp.ask(102, struct.pack("<x4HI", *colors[0], fade))

    def _colors(self, frame):
        colors = []
        for i in range(0, len(frame), 3):
            hue, saturation, value = hsv(frame[i:i + 3])
            colors.append([0, 0, round(65535 * value), self.color[3]] if self.mode == "white" else
                          [round(65536 * hue) % 65536, round(65535 * saturation), round(65535 * value), WHITE])
        return colors

    def show(self, frame):
        self.leaves()
        self._send(self._colors(frame))
        if not self.on and any(frame):
            self._power(True)
        self.known.on = any(frame)  # it has confirmed all of that, so if it is off from now on, someone else did it

    def restore(self, before):
        if self.known.frame is None and before == self.found:  # nothing was changed
            return
        if not before["on"]:
            self._power(False)
        self._send(before.get("zones") or [before["color"]])

    def shut(self):
        if self.lamp:
            self.lamp.udp.close()
            self.lamp = None


def _pack(colors):
    return b"".join(struct.pack("<4H", *color) for color in colors)
