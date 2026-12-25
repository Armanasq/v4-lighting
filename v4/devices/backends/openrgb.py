"""Lights of many brands through OpenRGB, over its network protocol (Documentation/OpenRGBSDK.md there).

Protocol versions 1 to 6. A server that is running is used. If none is and the user has switched this on, the app
starts one: "lights": {"openrgb": {"on": true}}, and "memory": true to let it search the memory and the motherboard too.
system/openrgb.py has the words to show next to these switches, RISK and MEMORY. Only devices with a "Direct" mode are
used: OpenRGB defines it as the one that is not stored in the device (Documentation/Common-Modes.md).
A device whose USB number is in products/shared.json gets nothing, whoever started OpenRGB: see danger().
What the server sends is not trusted: sizes are checked before anything is read, and every answer has a deadline.
"""
import re
import select
import socket
import struct
import threading
import time
from pathlib import Path

from ...core.scene import BLACKWIDOW_V4, TITAN_KEYBOARD, TITAN_REAR, Device, Led
from ...system import openrgb, setup
from .. import base, shapes, untried
from ..base import PROGRAM, Light, NotReady, first
from ..products import dangers, left_alone, others
from .razer import device_rows

HEADER = struct.Struct("<4sIII")  # "ORGB", device, packet, size of what follows
COUNT, DATA, VERSION, NAME, LIST_CHANGED, SET_LEDS, SET_MODE = 0, 1, 40, 50, 100, 1050, 1101
NEWEST = 6
PACKET, DEVICES, LEDS = 1 << 20, 64, 4096  # the most bytes in a packet, devices, and lights in a device
ANSWER, AGAIN = 2, 1  # seconds for an answer, and until an unchanged frame is sent again
KINDS = {4: "strip", 5: "keyboard", 6: "mouse", 7: "mousepad", 8: "headset", 18: "keypad", 19: "keyboard"}
PLAIN = (0, 1)  # types of zone without a matrix: single, linear
HERE = ("localhost", "127.0.0.1")
USB, NOT_USB = Path("/sys/bus/usb/devices"), re.compile(r"(I2C|PCI|IP|TCP|UDP|DDP|E1\.31):")  # how the place of a device on another bus begins
LEFT = {TITAN_KEYBOARD.id, TITAN_REAR.id}  # built in, and a wrong command can end them for good: see docs/HARDWARE.md
_client, _before = None, {}  # {id: how the device was before it was first drawn on}


class Reader:
    """Takes values from the front of a packet. ValueError if it ends too early."""
    def __init__(self, data):
        self.data, self.at = data, 0

    def numbers(self, form):
        size = struct.calcsize("<" + form)
        if self.at + size > len(self.data):
            raise ValueError("a packet ends too early")
        self.at += size
        return struct.unpack_from("<" + form, self.data, self.at - size)

    def number(self, form="I"):
        return self.numbers(form)[0]

    def text(self):
        text = self.numbers(f"{self.number('H')}s")[0].split(b"\0")[0].decode(errors="replace")
        return re.sub(r"\s+", " ", "".join(c if c.isprintable() else " " for c in text)).strip()[:80]

    def list(self, read):
        return [read() for _ in range(self.number("H"))]

    def mode(self, version):
        """(name, flags, color mode, the mode as it was sent)"""
        start, name = self.at, self.text()
        if version < 6:
            self.number()
        numbers = self.numbers("11I" if version >= 3 else "8I")
        self.list(self.number)
        return name, numbers[0], numbers[-1], self.data[start:self.at]

    def cells(self):
        """{light: (row, column)} and the size of a matrix, if there is one."""
        size = self.number("H")
        if not size:
            return {}, 0, 0
        rows, columns = self.numbers("2I")
        if size != 8 + 4 * rows * columns:
            raise ValueError(f"a matrix of {rows} x {columns} in {size} bytes")
        return {light: divmod(i, columns) for i, light in enumerate(self.numbers(f"{rows * columns}I"))
                if light != 0xFFFFFFFF}, rows, columns

    def zone(self, version):
        """(name, number of lights, cells, rows, columns)"""
        name = self.text()
        kind, *_, count = self.numbers("4I")
        cells = self.cells()
        if kind in PLAIN:
            cells = {}, 0, 0  # OpenRGB 0.9 sends one zone's matrix with the others too
        if version >= 4:
            self.list(lambda: self.segment(version))
        if version >= 5:
            self.number()
        if version >= 6:
            self.number()
            self.list(lambda: self.mode(version))
            self.text()
        return name, count, *cells

    def segment(self, version):
        self.text()
        self.numbers("3I")
        if version >= 6:
            self.cells()
            self.number()

    def led(self, version):
        self.text()
        if version < 6:
            self.number()


class Found:
    """A device in OpenRGB's list."""
    def __init__(self, number, data, version, local):
        read = Reader(data)
        if read.number() != len(data):
            raise ValueError("a device of the wrong size")
        self.number, self.kind = number, KINDS.get(read.number(), "other")
        self.name = read.text() or "Unnamed device"
        _vendor, _description, self.firmware, self.serial, location = (read.text() for _ in range(5))
        count, self.active = read.numbers("Hi")
        self.modes = [read.mode(version) for _ in range(count)]
        self.zones = read.list(lambda: read.zone(version))
        self.size = len(read.list(lambda: read.led(version)))
        self.colors = read.list(read.number)
        self.direct = next((i for i, (name, flags, *_) in enumerate(self.modes) if name == "Direct" and flags & 0x20), None)
        self.usable = (self.direct is not None and 0 < self.size <= LEDS and 0 <= self.active < len(self.modes)
                       and sum(zone[1] for zone in self.zones) == self.size)
        self.location, self.usb = location, _usb(location, local)
        self.id = local and self.usb or "openrgb:" + (re.sub(r"[^a-z0-9]+", "-", self.name.lower()).strip("-") or "device")


def _usb(location, local=True):
    """vendor:product, or "". OpenRGB only says where a device is plugged in, which tells the number on this computer, and always from Windows."""
    match = re.search(r"vid_(\w{4})&pid_(\w{4})", location, re.I)  # Windows
    if match:
        return f"{match[1]}:{match[2]}".lower()
    if not local:
        return ""
    try:
        match = re.search(r"/dev/(hidraw\d+)$", location)
        if match:
            text = (setup.HIDRAW / match[1] / "device/uevent").read_text(errors="replace")
            return ":".join(re.search(r"^HID_ID=\w+:0000(\w{4}):0000(\w{4})$", text, re.M).groups()).lower()
        match = re.fullmatch(r"HID: (\d+-[\d.]+)(:[\d.]+)?", location)
        if match:
            folder = USB / match[1]
            return f"{(folder / 'idVendor').read_text().strip()}:{(folder / 'idProduct').read_text().strip()}"
    except (OSError, AttributeError):
        pass  # unplugged just now
    return ""


def danger(found, local):
    """Why nothing may be sent to this device, or "". If its place doesn't tell the USB number, it is left alone when it could be a bad one."""
    why = left_alone().get(found.name) or dangers().get(found.usb)
    if why or found.usb or NOT_USB.match(found.location):
        return why or ""
    if not local:  # what is connected there can't be seen, only whether OpenRGB has this name, and so not for a bad number
        if found.name in left_alone("openrgb_before"):
            return left_alone("openrgb_before")[found.name]
        known = any(found.name == name and any(key.startswith("openrgb") for key in by) for entries in others().values() for name, *_, by in entries)
        return "" if known else "OpenRGB on another computer does not say which USB number it has, and a few numbers must not get colors"
    places = [f"/dev/{entry.name}" for entry in setup.HIDRAW.glob("hidraw*")] + [f"HID: {entry.name}" for entry in USB.glob("*-*")]
    near = next((number for number in map(_usb, places) if number in dangers()), None)
    return f"OpenRGB does not say its USB number, and it could be {near}, which is connected. {dangers()[near]}" if near else ""


def shape(found, id):
    """OpenRGB says which lights are neighbours but not where they are, so this is only a sensible place for each."""
    if id == BLACKWIDOW_V4.id and found.size == 156 and [z[1:2] + z[3:] for z in found.zones] == [(138, 6, 23), (9, 0, 0), (9, 0, 0)]:
        return BLACKWIDOW_V4  # its 138 cells and two bars of 9 are the first 6 rows and 18 places of the app's own frame
    width, height = shapes.BODIES[found.kind]
    leds, first = [], 0
    strips = [zone for zone in found.zones if not zone[2] and zone[1] > 1]
    main = any(zone[2] for zone in found.zones)
    for zone in found.zones:
        name, count, cells, rows, columns = zone
        if cells:
            points = {light: ((column + .5) * width / columns, (row + .5) * height / rows)
                      for light, (row, column) in cells.items() if light < count}
        elif count == 1:
            x, y = shapes.spot(name)
            points = {0: (x * width, y * height)}
        elif len(strips) == 1 and not main:
            points = dict(enumerate(shapes.line(found.kind, count, width, height)))
        else:  # one below the other, or along the front of a device that also has a matrix
            y = height if main else (strips.index(zone) + .5) * height / len(strips)
            points = {i: ((i + .5) * width / count, y) for i in range(count)}
        leds += [Led(0, first + light, (point,)) for light, point in sorted(points.items())]
        first += count
    return Device(id, found.name, found.kind, width, height, 1, found.size, tuple(leds))


class Client:
    def __init__(self, host, port):
        self.local, self.lock, self.lights, self.address = host in HERE, threading.Lock(), 0, f"{host}:{port}"
        self.socket = socket.create_connection((host, port), timeout=1)
        self.socket.settimeout(ANSWER)
        self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.buffer, self.changed, self.leaving = bytearray(), False, False
        try:
            self._send(0, VERSION, struct.pack("<I", NEWEST))
            self.version = min(NEWEST, *struct.unpack("<I", self._answer(0, VERSION, 4)))
            if not self.version:
                raise ValueError("protocol version 0")
            self._send(0, NAME, b"V4 Lighting\0")
            self._send(0, COUNT)
            read = Reader(self._answer(0, COUNT))
            count = read.number()
            if count > DEVICES:
                raise ValueError(f"{count} devices")
            numbers = read.numbers(f"{count}I") if self.version >= 6 else range(count)
            self.found, times = [], {}
            for number in numbers:
                self._send(number, DATA, struct.pack("<I", self.version))
                found = Found(number, self._answer(number, DATA), self.version, self.local)
                times[found.id] = times.get(found.id, 0) + 1
                if times[found.id] > 1:
                    found.id += f"#{times[found.id]}"
                self.found.append(found)
        except BaseException:
            self.socket.close()
            raise

    def _send(self, device, packet, data=b""):
        self.socket.sendall(HEADER.pack(b"ORGB", device, packet, len(data)) + data)

    def _packets(self, deadline):
        """What has arrived. Waits until the deadline for more, or not at all without one."""
        while True:
            while len(self.buffer) >= HEADER.size:
                magic, device, packet, size = HEADER.unpack_from(self.buffer)
                if magic != b"ORGB" or size > PACKET:
                    raise ValueError(f"not an OpenRGB packet, or one of {size} bytes")
                if len(self.buffer) < HEADER.size + size:
                    break
                data = bytes(self.buffer[HEADER.size:HEADER.size + size])
                del self.buffer[:HEADER.size + size]
                self.changed |= packet == LIST_CHANGED
                yield device, packet, data
            wait = max(0, deadline - time.monotonic()) if deadline else 0
            if not select.select([self.socket], [], [], wait)[0]:
                return
            data = self.socket.recv(1 << 16)
            if not data:
                raise ConnectionError("OpenRGB closed the connection")
            self.buffer += data

    def _answer(self, device, packet, size=None):
        for got in self._packets(time.monotonic() + ANSWER):
            if got[:2] == (device, packet) and size in (None, len(got[2])):
                return got[2]
        raise TimeoutError("no answer")

    def check(self):
        """OSError if the list of devices is no longer the one that was read, so that no device gets another's colors."""
        try:
            for _ in self._packets(None):
                pass
        except ValueError as error:
            raise ConnectionError(str(error)) from None
        if self.changed or self.socket.fileno() < 0:
            raise ConnectionError("OpenRGB has a new list of devices")

    def send(self, device, *packets):
        with self.lock:
            self.check()
            for packet, data in packets:
                self._send(device, packet, struct.pack("<I", len(data) + 4) + data)


def _leds(frame):
    count = len(frame) // 3
    data = bytearray(4 * count)
    for i in range(3):
        data[i::4] = frame[i::3]
    return SET_LEDS, struct.pack("<H", count) + data


def _usable(before):
    """Whether this is (mode, [color, ...]), as it was read from a file."""
    return (isinstance(before, list) and len(before) == 2 and type(before[0]) is int and before[0] >= 0 and isinstance(before[1], list)
            and all(type(color) is int and 0 <= color < 1 << 32 for color in before[1]))


class OpenRGBLight(Light):
    proof = PROGRAM  # OpenRGB's own server, with its simulated devices

    def __init__(self, client, found):
        self.client, self.found = client, found
        self.device = shape(found, found.id)
        self.map = "published" if self.device is BLACKWIDOW_V4 else "assumed"
        self.shown, self.sent = None, 0.

    def facts(self):
        return {"firmware": self.found.firmware, "serial": self.found.serial}

    def _name(self):
        return f"openrgb {self.client.address} {self.found.id}"

    def _mode(self, number):
        return SET_MODE, struct.pack("<i", number) + self.found.modes[number][3]

    def draw(self, frame):
        if self.client.leaving:
            raise ConnectionError("OpenRGB was switched off")
        now = time.monotonic()
        if frame == self.shown and now - self.sent < AGAIN:
            return
        packets = [_leds(device_rows(frame)[:3 * self.found.size] if self.device is BLACKWIDOW_V4 else frame)]
        if self.shown is None:
            found = self.found
            if found.id not in _before:
                old = base.recall(self._name()) if found.active == found.direct else None  # then it may show our colors, from a run that was killed
                _before[found.id] = old if _usable(old) else (found.active, found.colors)
                base.remember(self._name(), _before[found.id])
            if found.active != found.direct:
                packets.insert(0, self._mode(found.direct))
        self.client.send(self.found.number, *packets)
        self.shown, self.sent = frame, now

    def release(self):
        """Back to the mode and colors that OpenRGB showed before."""
        try:
            mode, colors = _before.get(self.found.id, (0, ()))
            if self.shown is not None and mode < len(self.found.modes):
                packets = []
                if self.found.modes[mode][2] == 1 and len(colors) == self.found.size:  # a color for each light
                    packets.append(_leds(b"".join(struct.pack("<I", color)[:3] for color in colors)))
                if mode != self.found.direct:
                    packets.insert(0, self._mode(mode))
                self.client.send(self.found.number, *packets)
                _before.pop(self.found.id, None)
                base.forget(self._name())
        finally:
            self.client.lights -= 1
            if not self.client.lights:
                self.client.socket.close()


def _start(memory, others):
    """Start OpenRGB's server. Always ends in what the window should say meanwhile."""
    if not openrgb.program():
        raise NotReady("OpenRGB is not installed. It covers devices of many other brands", "openrgb")
    try:
        problem = openrgb.start(memory, lambda: setup.build_driver("no_smbus"), others)
    except setup.SetupError as error:
        raise NotReady(str(error), "compiler") from None
    raise NotReady(problem or "OpenRGB is starting")


def _leave():
    """Stop the server if this app started it, after its lights got their own colors back. Returns whether it did."""
    global _client
    running = openrgb.ours()
    if _client and running:
        _client.leaving = True
        until = time.monotonic() + ANSWER
        while _client.lights and time.monotonic() < until:
            time.sleep(.02)
        _client.socket.close()  # before the server does, or its port stays blocked for a minute
        _client = None
    openrgb.stop()
    return bool(running)


def find(known, options):
    global _client
    on, others = options.get("on") is True, untried.names(options)
    if (not on or options.get("address") or openrgb.left_out() not in (None, others)) and _leave():  # or it has to start again without others
        return []  # for a moment something may still answer there
    address = str(options.get("address") or f"localhost:{openrgb.PORT}")
    host, _, port = address.rpartition(":")
    if not host or not port.isdigit() or not 0 < int(port) < 65536:
        raise NotReady(f"The address of OpenRGB should look like localhost:6742, not {address[:60]}")
    if _client:
        try:
            with _client.lock:
                _client.check()
        except OSError:
            _client.socket.close()
            _client = None
    try:
        if not _client or _client.address != address:
            _client = Client(host, int(port))
            _client.address = address
    except ConnectionRefusedError:
        if not options.get("address"):
            if on:
                _start(options.get("memory") is True, others)
            return []  # not in use
        raise NotReady(f"No OpenRGB server answers at {address}") from None
    except ValueError as error:
        raise NotReady(f"What answers at {address} does not talk like OpenRGB ({error})") from None
    except OSError:
        raise NotReady(f"OpenRGB at {address} does not answer") from None
    ours = openrgb.left_out() is not None
    asked = [found for found in _client.found if ours and found.usb in options.get("untried", ())]  # our own drivers have these
    unknown = [found for found in asked if found.name not in untried.learned.get(found.usb, ())]
    if unknown:  # this OpenRGB is newer than products/others.json. It starts again without them, once for each name
        for found in unknown:
            untried.learned.setdefault(found.usb, set()).add(found.name)
        _leave()
        return []
    new = [(found, danger(found, _client.local)) for found in _client.found
           if found.usable and found.id not in known and found.id not in LEFT and found not in asked]
    lights = [OpenRGBLight(_client, found) for found, why in new if not why]
    _client.lights += len(lights)
    dark = {found.id: NotReady(f"Nothing is sent to the {found.name}: {why}") for found, why in new if why}
    options.get("why", {}).update(dark)
    if dark and not lights:
        raise first(dark)
    if on and not _client.lights:
        if openrgb.allowed():
            raise NotReady("OpenRGB is running and found no lights that this app can use")
        raise NotReady("OpenRGB is running, but has no permission to open lights", "openrgb-access")
    return lights
