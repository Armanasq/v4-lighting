"""Any controller that takes plain pixels: DDP, E1.31 (sACN) or Art-Net. Falcon, ESPixelStick, QuinLED, xLights, WLED...

Sources: 3waylabs.com/ddp; ANSI E1.31-2018; Art-Net 4 specification by Artistic Licence. Packets go to one address,
never to a group or to everyone. These protocols have no answer: all that is known of a light comes from the user, and
the app can't tell whether it shows them.
"""
import socket
import struct
import sys
import time
import uuid

from . import net, store
from ..base import PROGRAM
from .light import NetworkLight
from .wled import MILLIMETRES, SIZE, ddp  # noqa: F401, SIZE is shown with the length

NAME, PORT, NEEDS = "Pixel controller", None, ("address", "mode", "count", "rows", "zigzag", "universe", "length")
HINT = "For controllers that take DDP, E1.31 (sACN) or Art-Net. Enter what is set in the controller: number of LEDs, and the first universe."
SOURCE = "you"
MODES = {"ddp": ("DDP", 4048, 0, 0), "sacn": ("E1.31", 5568, 1, 63999), "artnet": ("Art-Net", 6454, 0, 32767)}  # universes
SENDING = "Sending. This kind of light does not answer"
UNIVERSE = 510  # bytes: 170 whole LEDs


def sacn(data, universe, number, sender, end=False):
    count = len(data) + 1
    name = b"V4 Lighting".ljust(64, b"\0")
    return (struct.pack(">HH12sHI16s", 16, 0, b"ASC-E1.17\0\0\0", 0x7000 | 109 + count, 4, sender)
            + struct.pack(">HI64sBHBBH", 0x7000 | 87 + count, 2, name, 100, 0, number, 0x40 if end else 0, universe)
            + struct.pack(">HBBHHHB", 0x7000 | 10 + count, 2, 0xA1, 0, 1, count, 0) + data)


def artnet(data, universe, number):
    data += b"\0" * (len(data) % 2)
    return b"Art-Net\0" + struct.pack("<H", 0x5000) + struct.pack(">HBB", 14, number, 0) + struct.pack("<H", universe) + (
        struct.pack(">H", len(data)) + data)


def zigzag(frame, columns):
    """The frame for a matrix whose every second row is wired from right to left."""
    rows = [bytearray(frame[i:i + 3 * columns]) for i in range(0, len(frame), 3 * columns)]
    for row in rows[1::2]:
        for color in range(3):
            row[color::3] = row[color::3][::-1]
    return b"".join(rows)


def lights(address, port, mode="ddp", count=0, rows=1, zigzag=False, universe=1, length=0):
    if mode not in MODES:
        raise ValueError("Choose DDP, E1.31 or Art-Net")
    title, usual, first, last = MODES[mode]
    if type(count) is not int or type(rows) is not int or not (0 < count <= store.MOST and 0 < rows and count % rows == 0):
        raise ValueError(f"Enter 1 to {store.MOST} LEDs, and rows that divide them evenly")
    universe = universe if mode != "ddp" else 0
    if type(universe) is not int or not first <= universe <= last - (count - 1) // (UNIVERSE // 3) * (mode != "ddp"):
        raise ValueError(f"{title} has the universes {first} to {last}")
    return [{"id": store.ident("pixels", address, mode, universe), "family": "pixels", "address": address, "port": port or usual,
             "mode": mode, "count": count, "rows": rows, "zigzag": bool(zigzag), "universe": universe, "name": title + " pixels",
             "length": length or max(10, round(count / rows * (MILLIMETRES if rows == 1 else 10))),
             "facts": [["Protocol", title], ["LEDs", str(count)]] + ([["Universes", f"{universe} to {universe + (count - 1) // 170}"]]
                                                                     if mode != "ddp" else [])
                      + ([["Length", f"{length / 1000:.2f} m"]] if length else [])}]


class Light(NetworkLight):
    feed = "user"
    proof = PROGRAM
    fps, rate, keep, repeat = 40, 43., .9, 2  # E1.31 6.6: at most 44 frames/s; unchanged ones 3 times, then each 0.8 to 1 s
    udp = None

    def open(self):
        self.udp = net.udp(self.entry["address"], self.entry["port"])
        if sys.platform.startswith("linux"):
            self.udp.setsockopt(socket.IPPROTO_IP, 11, 1)  # IP_RECVERR: tell us when no computer has this address
        self.lit = self.state if self.failed else SENDING  # it takes some seconds until that is known
        self.since = time.monotonic()
        self.sender, self.number = uuid.uuid5(uuid.NAMESPACE_OID, self.entry["id"]).bytes, 0

    def show(self, frame, end=False):
        mode, first = self.entry["mode"], self.entry["universe"]
        if self.entry.get("zigzag"):
            frame = zigzag(frame, self.device.columns)
        if mode == "ddp":
            self.number = self.number % 15 + 1
            packets = ddp(frame, self.number)
        else:
            self.number = self.number % 255 + 1  # Art-Net: 0 would mean "not in order"
            parts = enumerate(frame[i:i + UNIVERSE] for i in range(0, len(frame), UNIVERSE))
            packets = [sacn(data, first + i, self.number, self.sender, end) if mode == "sacn"
                       else artnet(data, first + i, self.number) for i, data in parts]
        for packet in packets:
            self.udp.send(packet)
        if self.state != SENDING and time.monotonic() - self.since > 5:
            self.state = SENDING

    def restore(self, before):
        """Nobody knows what the lights showed before, and a controller may keep the last picture for ever (Art-Net 4: "Hold last state"). So
        that is black, three times as packets get lost."""
        if self.known.frame:
            black = bytes(len(self.known.frame))
            for _ in range(3):
                self.show(black)
                time.sleep(1 / self.rate)
            for _ in range(3 * (self.entry["mode"] == "sacn")):  # E1.31 6.2.6: the stream has ended
                self.show(black, end=True)

    def shut(self):
        if self.udp:
            self.udp.close()
            self.udp = None
