"""WLED on ESP8266 and ESP32, the firmware of most self-built and many sold LED strips.

Sources: kno.wled.ge "JSON API", "UDP realtime" and "DDP"; WLED 0.15.1 wled00/udp.cpp and e131.cpp; 3waylabs.com/ddp.
Real-time packets take over the strip and end by themselves: each carries the seconds after which WLED goes back
to what it did before. Nothing is ever written to its settings, presets or state; over HTTP it is only asked for
/json/info, and once, when it is added, for /json/cfg: json.cpp L1088 sends that file as it is, and cfg.cpp L807-830 says what each
output has as "type" and "order". WLED puts the colors in that order itself, so they go to it as red, green, blue.
"""
import struct

from . import net, store
from ..base import PROGRAM
from .light import NetworkLight

NAME, SERVICE, PORT, NEEDS = "WLED", "_wled._tcp.local", 80, ("address",)
HINT = "WLED lights need no pairing. The address is shown in the WLED app."
WARNING = ("If this computer crashes or loses its power, the light keeps the last picture for up to 10 s. With more than 489 LEDs the light's own "
           "setting decides: 2.5 s, unless you change it in WLED under Config, Sync Interfaces, Realtime, Timeout. If WLED switches your power "
           "supply with a relay, enter 10000 ms there, so that a short loss of Wi-Fi does not wear the relay out.")
SOURCE = "WLED on the light"
SIZE = "assumed, for 60 LEDs per metre, until you set it on the desk"
# After the last packet WLED returns to normal. If it is off itself, that switches the relay of its power supply (button.cpp, handleIO()), and a
# relay stands about 100,000 switchings: with 2 s each short loss of Wi-Fi was one.
SECONDS = 10
ONE_PACKET = 489   # LEDs in one DNRGB packet; more go over DDP, which shows all parts at once
DDP_PORT, DDP_DATA = 4048, 1440  # bytes in a packet: 480 LEDs, as the specification advises
MILLIMETRES = 1000 / 60  # between two LEDs until the user enters the length: 60 per metre is the most common


ORDERS = "GRB", "RGB", "BRG", "RBG", "BGR", "GBR"  # const.h L344-349. The upper half of the byte is about white
TYPES = {22: "WS281x", 24: "WS2811, 400 kHz", 27: "APA106", 30: "SK6812 RGBW", 31: "TM1814", 50: "WS2801", 51: "APA102", 52: "LPD8806"}  # const.h L290-320


def ddp(frame, number):
    """The packets of one frame. Only the last one carries "push", so all LEDs change together."""
    for start in range(0, len(frame), DDP_DATA):
        data = frame[start:start + DDP_DATA]
        last = start + DDP_DATA >= len(frame)
        yield struct.pack(">BBBBIH", 0x41 if last else 0x40, number, 0x0B, 1, start, len(data)) + data


def found(service):
    return {"name": service["name"], "serial": service["text"].get("mac", "")}


def _info(address, port):
    """(what WLED says about itself, its hardware address, its number of LEDs)"""
    web = net.Http(address, port)
    try:
        info = web.ask("GET", "/json/info", limit=1 << 16)
    finally:
        web.close()
    mac = net.text(net.part(info).get("mac"), 20)
    if not mac or "count" not in net.part(info, "leds"):
        raise ValueError("This is not a WLED light")
    return info, mac, int(net.number(info["leds"]["count"], 1, store.MOST))


def _outputs(address, port):
    """[name, value] of the LED chip and the order of colors that its user has set in WLED, or nothing if it does not tell, as with a PIN."""
    web = net.Http(address, port)
    try:
        outputs = [one for one in net.part(web.ask("GET", "/json/cfg", limit=1 << 16), "hw", "led", "ins", kind=list) if isinstance(one, dict)]
    except net.TROUBLE:
        return []
    finally:
        web.close()
    chips = [TYPES[one["type"]] for one in outputs if type(one.get("type")) is int and one["type"] in TYPES]
    orders = [ORDERS[one["order"] & 15] for one in outputs if type(one.get("order")) is int and 0 <= one["order"] & 15 < len(ORDERS)]
    return [[name, ", ".join(dict.fromkeys(said))] for name, said in (("LED chip", chips), ("Color order", orders)) if said]


def lights(address, port):
    info, mac, count = _info(address, port)
    version, matrix = net.text(info.get("ver"), 40), net.part(info, "leds", "matrix")
    product = " ".join(filter(None, (net.text(info.get(key), 30) for key in ("brand", "product"))))
    entry = {"id": store.ident("wled", mac), "family": "wled", "address": address, "port": port, "count": count,
             "name": net.text(info.get("name"), default="WLED"), "length": max(10, round(count * MILLIMETRES)),
             "serial": mac, "firmware": version, "sync": int(net.number(info.get("udpport"), 1, 65535, 21324))}
    if matrix:
        columns, rows = (int(net.number(matrix.get(side), 1, store.MOST)) for side in "wh")
        if columns * rows == count:
            entry.update(rows=rows, length=max(10, columns * 10))
    entry["facts"] = [[name, value] for name, value in (
        ("Name", entry["name"]), ("Product", product), ("Firmware", version), ("Chip", net.text(info.get("arch"), 30)),
        ("LEDs", str(count)), ("Matrix", f"{count // entry['rows']} x {entry['rows']}" if "rows" in entry else ""),
        ("Hardware address", mac)) if value] + _outputs(address, port)
    return [entry]


class Light(NetworkLight):
    feed = "user"
    fps, rate, keep, repeat = 60, 70., .8, 1
    proof = PROGRAM
    settle = 1  # seconds until it is asked whether it shows our colors
    udp = pixels = None

    def open(self):
        address, count = self.entry["address"], self.entry["count"]
        info, mac, now = _info(address, self.entry["port"])
        if store.ident("wled", mac) != self.entry["id"]:  # the router gave the address to another one
            raise net.Refused("Another light has this address now. Search again")
        if now != count:
            raise net.Refused(f"It has {now} LEDs now, not {count}. Add it again")
        # Above 0 it limits itself to that many mA, as its user has set there. What they said here counts too
        limited = "amps" not in self.entry and net.number(info["leds"].get("maxpwr"), 0, 1 << 20, 0) > 0
        self.feed = "maker" if limited else "user"
        self.take(self.entry)
        self.delay = .003 + 30e-6 * count  # a WS2812 takes 30 us per LED to load
        self.measured(net.reachable(address, self.entry["port"]))
        self.udp = net.udp(address, self.entry["sync"])
        self.pixels = net.udp(address, DDP_PORT) if count > ONE_PACKET else None
        self.number, self.shows = 0, False

    def check(self):
        if self.shows:  # the short question: a long answer would hold up the frames
            self.measured(net.reachable(self.entry["address"], self.entry["port"]))
        else:
            self.shows = _info(self.entry["address"], self.entry["port"])[0].get("live") is True
            self.state = "Lit" if self.shows else 'Ignores live colors. Allow "Receive UDP realtime" in its Sync settings'

    def show(self, frame):
        if self.pixels:
            self.number = self.number % 15 + 1
            for packet in ddp(frame, self.number):
                self.pixels.send(packet)
        else:
            self.udp.send(bytes((4, SECONDS, 0, 0)) + frame)

    def restore(self, before):
        self.udp.send(bytes((2, 0)))  # ends real-time mode at once, also DDP

    def shut(self):
        for sock in (self.udp, self.pixels):
            if sock:
                sock.close()
        self.udp = self.pixels = None
