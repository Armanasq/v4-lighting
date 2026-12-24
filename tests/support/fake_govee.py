"""Pretended Govee light with the LAN switch on, and what all four fake_*.py lights have in common (class Fake).

    fake_govee.py ADDRESS MODEL [on=1 brightness=100 r=255 g=255 b=255 kelvin=0 pace=0.1 stale=0 silent=0 lose=0 slow=0]

stale: a temperature that it still tells while it shows a color, as in the guide's example of an answer (red with 7200 K)

Document: Govee's own LAN guide, chapter 3 (govee_guide.md). It says: scan goes to 239.255.255.250 port 4001, its answer to port 4002
of the asker; control goes to port 4003 of the light; value ranges; only devStatus is answered; a colorTemInKelvin of 0 means r, g, b
count, any other is turned into r, g, b by the light. It does not say, so this is chosen here:
- the answer to devStatus goes to port 4002 of the asker as well
- brightness and colorwc leave a light that is off dark; a message that is wrong in any way changes nothing
- a scan that is not sent to the group is not answered
- pace: the guide names no rate. All four commands count, for it calls all four "control commands"

Standard output is one JSON list per line: [time.monotonic(), "ready"|"got"|"show"|"wrong"|"stored"|"state", ...].
Standard input takes lines name=value, and state=1.
"""
import asyncio
import ipaddress
import json
import math
import re
import socket
import struct
import subprocess
import sys
import threading
import time


def say(kind, *values):
    print(json.dumps([time.monotonic(), kind, *values]), flush=True)


class Wrong(Exception):
    """The documents do not allow this message."""


def number(text):
    return float(text) if "." in text else int(text)


def kelvin_rgb(kelvin):
    """Color of a black body, 0..1 (Tanner Helland's fit). No maker documents its own, so compare it loosely."""
    t = kelvin / 100
    red = 255 if t <= 66 else 329.698727446 * (t - 60) ** -.1332047592
    green = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -.0755148492
    blue = 255 if t >= 66 else 0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    return tuple(min(max(c, 0), 255) / 255 for c in (red, green, blue))


class Fake:
    """values: name -> number or text, changed by arguments and by standard input."""

    def __init__(self, address, values):
        self.address, self.values, self.seen = address, {"silent": 0, "lose": 0, "slow": 0, **values}, None

    # what a light fills in
    def picture(self):
        return []

    def change(self, name, value):
        self.values[name] = value

    async def start(self):
        pass

    def state(self):
        return {}

    # what they share
    def set(self, line):
        name, sign, text = line.strip().partition("=")
        if name == "state":
            return say("state", {**self.values, **self.state(), "show": self.hex()})
        if not sign or name not in self.values:
            raise SystemExit(f"unknown value: {line!r}, there are {sorted(self.values)}")
        self.change(name, text if isinstance(self.values[name], str) else number(text))

    def hex(self):
        return "".join("%02x%02x%02x" % tuple(min(max(int(c * 255 + .5), 0), 255) for c in light) for light in self.picture())

    def look(self):
        """Says "show" if a person would see a change."""
        new = self.hex()
        if self.seen not in (None, new):
            say("show", new)
        self.seen = new

    def hears(self):
        """False if this message is lost on its way."""
        if self.values["lose"]:
            self.values["lose"] -= 1
            return False
        return not self.values["silent"]

    def later(self, seconds, act, *args):
        self.loop.call_later(seconds + self.values["slow"], act, *args)

    def listen(self, port, take, to=None, group=False):
        """Calls take(data, sender). to: a group or a broadcast address instead of the own one, for Linux gives a socket with
        an address only what was sent to that address."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((to or self.address, port))
        if group:
            sock.setsockopt(socket.IPPROTO_IP, 49, 0)  # IP_MULTICAST_ALL: only from the interface that has the address
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(to) + socket.inet_aton(self.address))
        sock.setblocking(False)

        def ready():
            data, sender = sock.recvfrom(65535)
            if self.hears():
                try:
                    take(data, sender)
                except Wrong as why:
                    say("wrong", why.args[0])
                self.look()
        self.loop.add_reader(sock, ready)
        return sock

    def listen_broadcast(self, port, take):
        for card in json.loads(subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True, check=True).stdout):
            for one in card["addr_info"]:
                if one.get("local") == self.address:
                    own = str(ipaddress.ip_interface(f"{self.address}/{one['prefixlen']}").network.broadcast_address)
                    for to in {own, "255.255.255.255"} - {self.address}:
                        self.listen(port, take, to)
                    return
        self.listen(port, take, "255.255.255.255")  # an address of 127.0.0.0/8 that no card lists

    def announce(self, service, port, text):
        """Answers mDNS questions for the service (RFC 6762) with PTR, SRV, TXT and A in one packet."""
        def name(dotted):
            return b"".join(bytes([len(p)]) + p.encode() for p in dotted) + b"\0"
        kind, host = service.split("."), [self.name.replace(" ", "-"), "local"]
        full = [self.name, *kind]

        def record(who, sort, data, unique=0x8000):
            return name(who) + struct.pack(">HHIH", sort, 1 | unique, 120, len(data)) + data
        records = (record(kind, 12, name(full), 0) + record(full, 33, struct.pack(">3H", 0, 0, port) + name(host))
                   + record(full, 16, b"".join(bytes([len(t)]) + t.encode() for t in text))
                   + record(host, 1, socket.inet_aton(self.address)))

        def take(data, sender):
            if len(data) < 12 or data[2] & 0x80:
                return
            at, asked = 12, False
            for _ in range(struct.unpack_from(">H", data, 4)[0]):
                labels, back = [], None
                while at < len(data) and data[at]:
                    if data[at] >= 0xC0:
                        back, at = back or at + 1, (data[at] & 0x3F) << 8 | data[at + 1]
                        if back - 1 <= at:
                            return
                        continue
                    labels.append(data[at + 1:at + 1 + data[at]].decode("utf-8", "replace").lower())
                    at += 1 + data[at]
                at = (back or at) + 1
                sort = int.from_bytes(data[at:at + 2], "big")
                at += 4
                asked |= sort in (12, 255) and labels == [k.lower() for k in kind]
            if not asked:
                return
            say("got", "mdns", {"service": service, "from": sender[1]})
            legacy = sender[1] != 5353
            question = name(kind) + struct.pack(">2H", 12, 1) if legacy else b""  # RFC 6762 6.7: the question and the id come back
            answer = data[:2] if legacy else b"\0\0"
            answer += struct.pack(">5H", 0x8400, int(legacy), 1, 0, 3) + question + records
            self.later(0, sock.sendto, answer, sender if legacy else ("224.0.0.251", 5353))
        sock = self.listen(5353, take, "224.0.0.251", group=True)
        answers = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  # answers leave from the own address, not from the group's
        answers.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        answers.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(self.address))
        answers.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        answers.bind((self.address, 5353))
        sock = answers

    async def serve(self, port, handle):
        """HTTP/1.1. handle(method, path, headers, body) -> (status, object, bytes or None[, more headers])"""
        async def one(reader, writer):
            try:
                while head := await reader.readuntil(b"\r\n\r\n"):
                    first, *lines = head.decode("latin-1").split("\r\n")[:-2]
                    method, path, _ = first.split(" ")
                    headers = {k.strip().lower(): v.strip() for k, _, v in (line.partition(":") for line in lines)}
                    body = await reader.readexactly(int(headers.get("content-length", 0)))
                    if not self.hears():
                        continue
                    try:
                        status, value, *more = handle(method, path, headers, body)
                    except Wrong as why:
                        say("wrong", why.args[0])
                        status, value, *more = why.args[1:] or (400, None)
                    self.look()
                    data = value if isinstance(value, bytes) else b"" if value is None else json.dumps(value).encode()
                    extra = {**({"Content-Type": "application/json"} if data else {}), **(more[0] if more else {})}
                    if "Transfer-Encoding" in extra:
                        data = b"%x\r\n%s\r\n" % (len(data), data) * bool(data) + b"0\r\n\r\n"
                    else:
                        extra["Content-Length"] = len(data)
                    if self.values["slow"]:
                        await asyncio.sleep(self.values["slow"])
                    writer.write((f"HTTP/1.1 {status} {'OK' if status < 300 else 'Error'}\r\n"
                                  + "".join(f"{k}: {v}\r\n" for k, v in extra.items()) + "\r\n").encode() + data)
                    await writer.drain()
                    if "close" in (headers.get("connection", "").lower(), extra.get("Connection")):
                        break
            except (asyncio.IncompleteReadError, ConnectionError):
                pass
            except (ValueError, asyncio.LimitOverrunError) as why:
                say("wrong", f"not HTTP: {why}")
            writer.close()
        await asyncio.start_server(one, self.address, port, reuse_address=True, limit=1 << 26)

    def run(self, lines):
        async def forever():
            self.loop = asyncio.get_running_loop()
            for line in lines:
                self.set(line)
            await self.start()
            self.look()
            say("ready")

            def order(line):
                try:
                    self.set(line)
                except (SystemExit, ValueError) as why:
                    print(why, file=sys.stderr, flush=True)
                self.look()

            def read():
                for line in sys.stdin:
                    self.loop.call_soon_threadsafe(order, line)
            threading.Thread(target=read, daemon=True).start()
            await asyncio.Event().wait()
        try:
            asyncio.run(forever())
        except KeyboardInterrupt:
            pass


class Govee(Fake):
    def __init__(self, address, model):
        super().__init__(address, {"on": 1, "brightness": 100, "r": 255, "g": 255, "b": 255, "kelvin": 0, "pace": .1, "stale": 0})
        self.model, self.last = model, -math.inf
        self.id = ":".join("%02X" % b for b in b"\x1f\x80\xc5\x32" + socket.inet_aton(address))

    def change(self, name, value):
        self.values[name] = value
        if name in ("r", "g", "b"):
            self.values["kelvin"] = 0
        elif name == "kelvin" and value:
            self.values.update(zip("rgb", (int(c * 255 + .5) for c in kelvin_rgb(value))))

    def picture(self):
        v = self.values
        return [tuple(v["on"] * v["brightness"] / 100 * v[c] / 255 for c in "rgb")]

    async def start(self):
        self.answers = self.listen(4003, self.control)
        self.listen(4001, self.scan, "239.255.255.250", group=True)
        self.listen(4001, self.not_group)

    def read(self, data):
        try:
            message = json.loads(data)
        except ValueError:
            message = None
        if not isinstance(message, dict) or not isinstance(message.get("msg"), dict):
            say("got", "?", {"bytes": data.hex()})
            raise Wrong("not a JSON object with msg")
        inner = message["msg"]
        say("got", str(inner.get("cmd")), inner.get("data"))
        if set(message) != {"msg"} or set(inner) != {"cmd", "data"} or not isinstance(inner["data"], dict):
            raise Wrong(f"fields other than msg: cmd, data: {data.decode()}")
        return inner["cmd"], inner["data"]

    def not_group(self, data, sender):
        self.read(data)
        raise Wrong("port 4001 is only for the group 239.255.255.250")

    def scan(self, data, sender):
        command, value = self.read(data)
        if command != "scan" or value != {"account_topic": "reserve"}:
            raise Wrong(f"only scan with account_topic reserve belongs to port 4001: {command} {value}")
        self.answer(sender, "scan", {"ip": self.address, "device": self.id, "sku": self.model, "bleVersionHard": "3.01.01",
                                     "bleVersionSoft": "1.03.01", "wifiVersionHard": "1.00.10", "wifiVersionSoft": "1.02.03"})

    def answer(self, sender, command, data):
        message = json.dumps({"msg": {"cmd": command, "data": data}}).encode()
        self.later(0, self.answers.sendto, message, (sender[0], 4002))

    def control(self, data, sender):
        gap, self.last = time.monotonic() - self.last, time.monotonic()
        command, value = self.read(data)
        if gap < self.values["pace"]:
            raise Wrong(f"{command} came {gap:.3f} s after the one before it and is lost")

        def field(where, name, low, high, also=()):
            if type(where.get(name)) is not int or not (low <= where[name] <= high or where[name] in also):
                raise Wrong(f"{command}: {name} is {where.get(name)!r}, not a whole number from {low} to {high}")
            return where[name]

        def only(where, *names):
            if not isinstance(where, dict) or set(where) != set(names):
                raise Wrong(f"{command}: needs exactly the fields {names}: {where}")
        v = self.values
        if command == "turn":
            only(value, "value")
            v["on"] = field(value, "value", 0, 1)
        elif command == "brightness":
            only(value, "value")
            v["brightness"] = field(value, "value", 1, 100)
        elif command == "colorwc":
            only(value, "color", "colorTemInKelvin")
            only(value["color"], "r", "g", "b")
            color = [field(value["color"], c, 0, 255) for c in "rgb"]
            kelvin = field(value, "colorTemInKelvin", 2000, 9000, also=(0,))
            v.update(zip("rgb", color))
            self.change("kelvin", kelvin)
        elif command == "devStatus":
            only(value)
            self.answer(sender, command, {"onOff": v["on"], "brightness": v["brightness"], "color": {c: v[c] for c in "rgb"},
                                          "colorTemInKelvin": v["kelvin"] or v["stale"]})
        else:
            raise Wrong(f"unknown command {command} on port 4003")


if __name__ == "__main__":
    if not re.fullmatch("[HR][0-9A-Z]{4}", sys.argv[2]):
        sys.exit("not a Govee model: " + sys.argv[2])
    Govee(sys.argv[1], sys.argv[2]).run(sys.argv[3:])
