"""Light strips on a serial port, with an Arduino, ESP32 or Pico, or ready-made ones like Skydimo and BlinkyTape.

    "lights": {"serial": {"strips": [{"on": true, "port": "serial:0123456789ab", "protocol": "adalight",
                                      "speed": 115200, "count": 60, "name": "Behind the screen", "length": 1200,
                                      "id": "serial:0a1b2c3d4e5f", "numbered": false,
                                      "volts": 5, "amps": 4, "watts": 18, "plug": false,     what feeds it, see power.py
                                      "order": "GRB", "chipset": "WS2812B"}]}}     only if red shows as green; the second is a note

    python3 -m v4.devices.backends.serial    the ports of this computer, and what to write for each. It opens none

Behind a serial port can be anything, also a 3D printer or a machine, and nothing tells before something is sent to it. So
no port is ever looked for, opened or asked but one that the user has named here, and what does not look like a strip is
not noticed. The name of a port can hold a serial number: it is in no message, no log and no id. "port" can also be that
name, /dev/serial/by-id/..., but then it is in the file with the looks.

Many bridges (CH340) have no serial number, or all the same one. Nothing then tells a strip from a printer with such a bridge, and
udev gives both one name in by-id. So for these the number stands for one socket and for one time of being plugged in: after
that, also after a restart, the user has to choose the port again, see choose(). Only "port" and "numbered" (whether the board has a serial
number of its own) change then: "id" stays, and by it the light keeps its place, its profile and its regions. Entries of earlier versions have
none, and go by the id of their port. "greets": true sends nothing before the board has said that it is a
strip. The Adalight sketch of Adafruit says so each second while it waits; AWA only when it starts, so only where opening the port resets it.

Sources (facts only; tests/support/serial_strips.py has them with commit and lines, from the side of the strip):
  Adalight  github.com/adafruit/Adalight, Arduino/LEDstream/LEDstream.pde. Dark after 15 s without a picture
  AWA       github.com/awawa-dev/HyperSerialESP32, include/main.h. Three sums at the end; a damaged picture is not shown
  Skydimo   no source of its maker. The number of lights is sent as HyperHDR's DriverSerialSkydimo.cpp and Skydimo's own
            program do; OpenRGB sends one less. Dark after about 1.5 s without a picture
  BlinkyTape  github.com/Blinkinlabs/BlinkyTape_Arduino, examples/ProductionSketch/SerialLoop.cpp, the program that each one is sold with.
            255 ends a picture, so the brightest value is 254. It takes 512 lights. After the first byte its own pattern is gone until it is
            plugged in again. OpenRGB (a4d6ce2, BlinkyTapeController.cpp, by Matt Mets, who makes them) sends the same, but for any number of
            lights, and without the 255 at the start, so its first picture can begin at any light
None of them stores anything. All keep a picture only while they get it again, or for ever (AWA, BlinkyTape), so each frame is sent.
"""
import contextlib
import errno
import fcntl
import grp
import hashlib
import os
import re
import secrets
import select
import struct
import termios
import time
from pathlib import Path

from ...core import ipc
from .. import power
from ..base import ORDERS, Light, NotReady, ordered
from ..network.light import NetworkLight, place, request, trial
from ..products import families

PORTS, PLACES, TTYS = Path("/dev/serial/by-id"), Path("/dev/serial/by-path"), Path("/sys/class/tty")
SPEEDS = {speed: getattr(termios, f"B{speed}") for speed in (
    115200, 230400, 460800, 500000, 921600, 1000000, 1500000, 2000000, 3000000, 4000000) if hasattr(termios, f"B{speed}")}
# {protocol: (the most lights, what the board says when it is ready)}. AWA: from 3010 on its buffer can overrun. Skydimo: its largest model
PROTOCOLS = {"adalight": (4096, b"Ada\n"), "awa": (3009, b"Awa driver"), "skydimo": (1024, None), "blinkytape": (512, None)}
START = 3    # seconds that a board has to say so. Opening the port resets many, and until then the bytes go to the program that loads new firmware
SLOWEST = .8  # seconds that a frame may take
STUCK = .5   # seconds more than a frame takes, after which the port counts as gone
LIGHT = 3e-5  # seconds that a strip needs for each light after a frame has come (WS2812)
RETRY = 30   # seconds before a port that could not be used is tried again
SPACE = 17   # millimetres between two lights if the user gives no length: 60 lights on a metre
_later = {}  # {"port" of a strip, and what the user has set for it: (when it may be tried again, what the user is told until then)}


def ident(*what):
    """A name for a port that gives no serial number away: they are short, so without a secret all could be tried."""
    try:
        secret = Path("/etc/machine-id").read_bytes()[:32]
    except OSError:
        secret = b""
    text = " ".join(map(str, what)).encode(errors="replace")
    return f"serial:{hashlib.blake2b(text, key=secret, digest_size=6).hexdigest()}"


def plugged(port):
    """(whether its serial number is its own, when it was plugged in) for a port of a USB device, or None. From /sys, so nothing is opened."""
    inside = (TTYS / port.resolve().name / "device").resolve()
    for device in (inside, *inside.parents):
        try:
            when = [(device / file).read_text().strip() for file in ("busnum", "devnum")]  # Linux counts on with each device
            serial = (device / "serial").read_text(errors="replace").strip() if (device / "serial").exists() else ""
            # 0001 is in every new CP2102, and others have 0 or 123456
            own = len(serial) >= 6 and len(set(serial)) >= 4 and serial.upper() not in "0123456789ABCDEF"
            return own, (Path("/proc/sys/kernel/random/boot_id").read_text().strip(), *when)
        except OSError:
            continue  # not the USB device yet, or just unplugged
    return None


def ports():
    """{what the user writes for it: port} of what is plugged in. No port is opened."""
    found, seen = {}, set()
    for port in (*sorted(PORTS.glob("*")), *sorted(PLACES.glob("*"))):
        known = plugged(port)
        if known and known[0] == (port.parent == PORTS) and port.resolve() not in seen:  # newer versions of udev give a place two names
            seen.add(port.resolve())
            found[ident(port) if known[0] else ident(port, *known[1])] = str(port)
    return found


def own_id(strip):
    """The id that an entry has itself, or "". """
    id = strip.get("id")
    return id if isinstance(id, str) and re.fullmatch(r"serial:[0-9a-f]{12}", id) else ""


def choose(strip, number, others, known=lambda id: False):
    """The entry `strip` for the port with this number of ports(). Its light keeps its id. `others`: the other entries, `known`: whether an id
    has a place or a profile, for entries of earlier versions: their light had the id of the port, which was its number if the board has one."""
    port = ports().get(number, "")
    before, used = strip.get("port"), {own_id(other) or other.get("port") for other in others}
    ids = own_id(strip), before if isinstance(before, str) and known(before) else "", ident(port) if port else ""
    id = next((id for id in ids if id and id not in used), "") or f"serial:{secrets.token_hex(6)}"
    return {**strip, "port": number, "id": id, "numbered": Path(port).parent == PORTS}


def unchosen(strips):
    """The strips whose port has to be chosen again, by their place in the list, and the numbers of the ports that it could be: something without
    a serial number of its own is plugged in, and nobody has said what it is."""
    there, strips = ports(), [strip if isinstance(strip, dict) else {} for strip in strips]
    chosen = [strip.get("port") for strip in strips]
    free = [number for number, port in there.items() if Path(port).parent == PLACES and number not in chosen]
    return [at for at, strip in enumerate(strips) if free and strip.get("on") is True and strip.get("numbered") is not True
            and isinstance(strip.get("port"), str) and strip["port"].startswith("serial:") and strip["port"] not in there], free


def encode(protocol, rgb):
    count = len(rgb) // 3
    if protocol == "blinkytape":
        return rgb.replace(b"\xff", b"\xfe") + b"\xff"
    if protocol == "skydimo":
        return b"Ada\0" + struct.pack(">H", count) + rgb
    high, low = divmod(count - 1, 256)
    head = (b"Awa" if protocol == "awa" else b"Ada") + bytes((high, low, high ^ low ^ 0x55))
    if protocol == "adalight":
        return head + rgb
    first = second = third = 0
    for at, value in enumerate(rgb):
        first = (first + value) % 255
        second = (second + first) % 255
        third += value ^ at & 255
    third %= 255
    return head + rgb + bytes((first, second, 0xAA if third == 0x41 else third))  # an "A" there would look like the next frame


def checked(strip):
    """What the user has set, or ValueError with what is wrong. Nothing in the file is trusted."""
    port, protocol, speed, count, name = (strip.get(key) for key in ("port", "protocol", "speed", "count", "name"))
    length = strip.get("length")
    if isinstance(port, str) and re.fullmatch(r"serial:[0-9a-f]{12}", port):
        port = ports().get(port)  # None: not plugged in
    elif not isinstance(port, str) or Path(port).parent != PORTS or Path(port).name == "..":
        raise ValueError(f"choose its port in {PORTS}")
    elif os.path.lexists(port) and port not in ports().values():
        raise ValueError("it has no serial number of its own, so its name can stand for another device. Use the number from: python3 -m v4.devices.backends.serial")
    if not isinstance(protocol, str) or protocol not in PROTOCOLS:
        raise ValueError(f"choose one of {', '.join(PROTOCOLS)}")
    if type(speed) is not int or speed not in SPEEDS:
        raise ValueError(f"choose one of the speeds {', '.join(map(str, SPEEDS))}")
    if type(count) is not int or not 1 <= count <= PROTOCOLS[protocol][0]:
        raise ValueError(f"enter 1 to {PROTOCOLS[protocol][0]} lights")
    if duration(protocol, speed, count) > SLOWEST:
        raise ValueError(f"{count} lights are too many for {speed} baud")
    fed = power.checked(strip)
    if type(length) not in (int, float) or not 10 <= length <= 100000:
        length = max(10, count * SPACE)
    else:
        fed["length"] = length  # a guess would make the watts for each metre one too
    if unsure := power.guesses(strip):
        fed["guess"] = unsure
    if strip.get("chipset") in tuple(power.CHIPS):
        fed["chipset"] = strip["chipset"]
    name = " ".join("".join(c if c.isprintable() else " " for c in name).split())[:60] if isinstance(name, str) else ""
    greets = strip.get("greets") is True
    if greets and not PROTOCOLS[protocol][1]:
        raise ValueError(f"a strip with {protocol} never says that it is one")
    order = strip.get("order")
    if order is not None and order not in ORDERS:
        raise ValueError(f"choose one of the orders {', '.join(ORDERS)}")
    if wrong := power.clash(strip.get("chipset") if isinstance(strip.get("chipset"), str) else "", fed.get("volts")):
        raise ValueError(wrong)
    return port, protocol, speed, count, name or "LED strip", length, greets, order, tuple(sorted(fed.items()))


def duration(protocol, speed, count):
    """Seconds for one frame: ten bits on the line for each byte, then the strip's own time."""
    return 10 * len(encode(protocol, bytes(3 * count))) / speed + count * LIGHT


class Strip(Light):
    closing = 4  # a frame on its way, a dark one, and a port that is stuck
    state = "Starting"

    tested = trial = None  # since when a test shows, and what it tries

    def __init__(self, id, port, protocol, speed, count, name, length, greets, order=None, fed=()):
        self.settings, self.order, self.request = (port, protocol, speed, count, name, length, greets, order, fed), order, request(id)
        self.protocol, self.device = protocol, place({"id": id, "name": name, "count": count, "length": length})
        self.belongs(families()["serial-strips"])
        self.supply = power.Supply(dict(fed), count, power.USB)
        self.takes = duration(protocol, speed, count)
        self.fps, self.lead = max(1, min(self.fps, int(1 / self.takes))), min(.5, self.takes)
        try:
            self.port = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError as error:
            raise OSError(error.errno, error.strerror) from None  # without the name of the port
        try:
            self.set_up(SPEEDS[speed])
        except (OSError, termios.error) as error:
            os.close(self.port)
            raise OSError(error.args[0], error.args[1]) from None
        self.started, self.free, self.heard, self.greets, self.greeted = time.monotonic(), 0., b"", greets, False

    def same(self, options):
        return self.settings in [settings for _, settings, _ in wanted(options)]

    def set_up(self, speed):
        fcntl.flock(self.port, fcntl.LOCK_EX | fcntl.LOCK_NB)  # not while another program uses it...
        fcntl.ioctl(self.port, termios.TIOCEXCL)               # ...nor the other way round
        *_, signs = termios.tcgetattr(self.port)
        signs[termios.VMIN], signs[termios.VTIME] = 1, 0
        # Bytes as they are, 8 bits, no flow control. Without HUPCL the board is not reset again by closing it.
        wanted = [0, 0, termios.CS8 | termios.CREAD | termios.CLOCAL, 0, speed, speed, signs]
        termios.tcflush(self.port, termios.TCIOFLUSH)
        termios.tcsetattr(self.port, termios.TCSANOW, wanted)
        if termios.tcgetattr(self.port)[4:6] != [speed, speed]:
            raise OSError(errno.EINVAL, "this port can't go that fast")

    def ready(self):
        """Whether the board listens. Empties what it says, or it could get stuck on that."""
        greeting = PROTOCOLS[self.protocol][1]
        for _ in range(64):
            try:
                said = os.read(self.port, 4096)
            except BlockingIOError:
                break
            if not said:
                raise OSError(errno.ENODEV, "unplugged")
            self.heard += said
            self.greeted |= bool(greeting) and greeting in self.heard
            self.heard = self.heard[-64:]
        if self.state != "Lit" and not self.greeted:
            if time.monotonic() < self.started + START:
                return False
            if self.greets:
                self.state = "It has not said that it is a light strip, so nothing is sent to it"
                return False
        self.state = "Lit"
        return True

    def send(self, frame):
        """A frame is always sent to its end: the strip would take the next one for its rest."""
        time.sleep(max(0, min(self.takes, self.free - time.monotonic())))  # until the one before has left the line
        begun, data = time.monotonic(), encode(self.protocol, frame)
        if self.protocol == "blinkytape" and not self.free:
            data = b"\xff" + data  # its program does not set where a picture begins before the first 255
        data = memoryview(data)
        while data:
            if not select.select((), (self.port,), (), max(0, begun + self.takes + STUCK - time.monotonic()))[1]:
                raise OSError(errno.ETIMEDOUT, "it takes no more data")
            data = data[os.write(self.port, data):]
        self.free = begun + self.takes

    def draw(self, frame):
        if self.ready():
            if ipc.receive(self.request):  # from manage.test(), as for a light of the network
                self.tested, self.trial = time.monotonic(), trial(self.request)
            if self.tested is not None and (shown := NetworkLight.test(self, time.monotonic() - self.tested)):
                return self.send(ordered(self.dimmed(shown), self.trial if self.trial in ORDERS else self.order))
            self.send(ordered(frame, self.order))

    def release(self):
        """Dark: none has an effect of its own to go back to."""
        try:
            if self.free:  # otherwise it never got anything
                self.send(bytes(3 * self.device.columns))
                time.sleep(self.takes + .05)
        finally:
            with contextlib.suppress(termios.error):
                termios.tcflush(self.port, termios.TCOFLUSH)  # closing waits up to 30 s for what a stuck port still has
            os.close(self.port)


def wanted(options):
    """(its place in the list, what the user has set, or None, and what is wrong with it) for each strip that is switched on."""
    strips = options.get("strips")
    for at, strip in enumerate(strips) if isinstance(strips, list) else ():
        if isinstance(strip, dict) and strip.get("on") is True:
            try:
                yield at, checked(strip), None
            except ValueError as error:
                yield at, None, error


def find(known, options):
    lights, problem, seen, why = [], None, set(known), options.get("why", {})
    strips = options.get("strips") if isinstance(options.get("strips"), list) else []
    used = {strip["port"] for strip in strips if isinstance(strip, dict) and isinstance(strip.get("port"), str) and own_id(strip) in seen}
    again = unchosen(strips)[0] if strips else ()
    for at, settings, error in wanted(options):
        if error:
            problem = NotReady(f"A strip on a serial port is not set up right: {error}")
            continue
        port, name = settings[0], settings[4]
        if not port:
            if at in again:
                problem = NotReady(f"{name}: a device without a serial number was plugged in, and it could be another one. If it is the strip, choose its port again "
                                   "under Add lights")
            continue
        id, number = own_id(strips[at]) or ident(port), strips[at]["port"]
        until, before = _later.get((number, *settings), (0, None))
        if id in seen or number in used:
            continue
        if time.monotonic() < until:
            problem = why[id] = before
            continue
        seen.add(id)
        used.add(number)
        try:
            group = os.stat(port).st_gid
        except OSError:
            continue  # not plugged in
        if not os.access(port, os.R_OK | os.W_OK):
            try:
                group = grp.getgrgid(group).gr_name
            except KeyError:
                pass
            problem = why[id] = NotReady(f"{name}: only the group {group} may use this serial port. In a terminal: sudo usermod -aG {group} $USER   Then restart"
                               if group not in (0, "root") else f"{name}: only root may use this serial port")
            continue
        try:
            lights.append(Strip(id, *settings))
        except OSError as error:
            problem = why[id] = NotReady(f"{name}: another program uses its serial port" if error.errno in (errno.EBUSY, errno.EAGAIN)
                               else f"{name} can't be used ({error.strerror})")
            _later[(number, *settings)] = time.monotonic() + RETRY, problem
    if problem and not lights:
        raise problem
    return lights


if __name__ == "__main__":
    for number, port in ports().items():
        print(f"{number}  {port}")
