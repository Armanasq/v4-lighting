"""Light strips on a serial port, with an Arduino, ESP32 or Pico, or ready-made ones like Skydimo: Adalight, AWA, Skydimo.

    "lights": {"serial": {"strips": [{"on": true, "port": "serial:0123456789ab", "protocol": "adalight",
                                      "speed": 115200, "count": 60, "name": "Behind the screen", "length": 1200}]}}

    python3 -m v4.devices.backends.serial    the ports of this computer, and what to write for each. It opens none

Behind a serial port can be anything, also a 3D printer or a machine, and nothing tells before something is sent to it. So
no port is ever looked for, opened or asked but one that the user has named here, and what does not look like a strip is
not noticed. The name of a port can hold a serial number: it is in no message, no log and no id. "port" can also be that
name, /dev/serial/by-id/..., but then it is in the file with the looks.

Sources (facts only; tests/support/serial_strips.py has them with commit and lines, from the side of the strip):
  Adalight  github.com/adafruit/Adalight, Arduino/LEDstream/LEDstream.pde. Dark after 15 s without a picture
  AWA       github.com/awawa-dev/HyperSerialESP32, include/main.h. Three sums at the end; a damaged picture is not shown
  Skydimo   no source of its maker. The number of lights is sent as HyperHDR's DriverSerialSkydimo.cpp and Skydimo's own
            program do; OpenRGB sends one less. Dark after about 1.5 s without a picture
None of them stores anything. All keep a picture only while they get it again, or for ever (AWA), so each frame is sent.
"""
import contextlib
import errno
import fcntl
import grp
import hashlib
import os
import re
import select
import struct
import termios
import time
from pathlib import Path

from ..base import Light, NotReady
from ..network.light import place

PORTS = Path("/dev/serial/by-id")
SPEEDS = {speed: getattr(termios, f"B{speed}") for speed in (
    115200, 230400, 460800, 500000, 921600, 1000000, 1500000, 2000000, 3000000, 4000000) if hasattr(termios, f"B{speed}")}
# {protocol: (the most lights, what the board says when it is ready)}. AWA: from 3010 on its buffer can overrun. Skydimo: its largest model
PROTOCOLS = {"adalight": (4096, b"Ada\n"), "awa": (3009, b"Awa driver"), "skydimo": (1024, None)}
START = 3    # seconds that a board has to say so. Opening the port resets many, and until then the bytes go to the program that loads new firmware
SLOWEST = .8  # seconds that a frame may take
STUCK = .5   # seconds more than a frame takes, after which the port counts as gone
LIGHT = 3e-5  # seconds that a strip needs for each light after a frame has come (WS2812)
FAST = 60    # frames per second are enough
RETRY = 30   # seconds before a port that could not be used is tried again
SPACE = 17   # millimetres between two lights if the user gives no length: 60 lights on a metre
_later = {}  # {what the user has set for a strip: (when it may be tried again, what the user is told until then)}


def ident(port):
    """A name for a port that gives no serial number away: they are short, so without a secret all could be tried."""
    try:
        secret = Path("/etc/machine-id").read_bytes()[:32]
    except OSError:
        secret = b""
    return f"serial:{hashlib.blake2b(str(port).encode(errors='replace'), key=secret, digest_size=6).hexdigest()}"


def ports():
    """{ident: port} of what is plugged in. Only the names are read."""
    return {ident(port): str(port) for port in sorted(PORTS.glob("*"))}


def encode(protocol, rgb):
    count = len(rgb) // 3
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
    if not isinstance(protocol, str) or protocol not in PROTOCOLS:
        raise ValueError(f"choose one of {', '.join(PROTOCOLS)}")
    if type(speed) is not int or speed not in SPEEDS:
        raise ValueError(f"choose one of the speeds {', '.join(map(str, SPEEDS))}")
    if type(count) is not int or not 1 <= count <= PROTOCOLS[protocol][0]:
        raise ValueError(f"enter 1 to {PROTOCOLS[protocol][0]} lights")
    if duration(protocol, speed, count) > SLOWEST:
        raise ValueError(f"{count} lights are too many for {speed} baud")
    if type(length) not in (int, float) or not 10 <= length <= 100000:
        length = max(10, count * SPACE)
    name = " ".join("".join(c if c.isprintable() else " " for c in name).split())[:60] if isinstance(name, str) else ""
    return port, protocol, speed, count, name or "LED strip", length


def duration(protocol, speed, count):
    """Seconds for one frame: ten bits on the line for each byte, then the strip's own time."""
    return 10 * len(encode(protocol, bytes(3 * count))) / speed + count * LIGHT


class Strip(Light):
    closing = 4  # a frame on its way, a dark one, and a port that is stuck
    state = "Starting"

    def __init__(self, id, port, protocol, speed, count, name, length):
        self.settings = port, protocol, speed, count, name, length
        self.protocol, self.device = protocol, place({"id": id, "name": name, "count": count, "length": length})
        self.takes = duration(protocol, speed, count)
        self.fps, self.lead = max(1, min(FAST, int(1 / self.takes))), min(.5, self.takes)
        try:
            self.port = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC)
        except OSError as error:
            raise OSError(error.errno, error.strerror) from None  # without the name of the port
        try:
            self.set_up(SPEEDS[speed])
        except (OSError, termios.error) as error:
            os.close(self.port)
            raise OSError(error.args[0], error.args[1]) from None
        self.started, self.free, self.heard = time.monotonic(), 0., b""

    def same(self, options):
        return self.settings in [settings for settings, _ in wanted(options)]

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
        for _ in range(64):
            try:
                said = os.read(self.port, 4096)
            except BlockingIOError:
                break
            if not said:
                raise OSError(errno.ENODEV, "unplugged")
            self.heard = (self.heard + said)[-64:]
        if self.state == "Starting":
            greeting = PROTOCOLS[self.protocol][1]
            if not (greeting and greeting in self.heard) and time.monotonic() < self.started + START:
                return False
            self.state = "Lit"
        return True

    def send(self, frame):
        """A frame is always sent to its end: the strip would take the next one for its rest."""
        time.sleep(max(0, min(self.takes, self.free - time.monotonic())))  # until the one before has left the line
        begun, data = time.monotonic(), memoryview(encode(self.protocol, frame))
        while data:
            if not select.select((), (self.port,), (), max(0, begun + self.takes + STUCK - time.monotonic()))[1]:
                raise OSError(errno.ETIMEDOUT, "it takes no more data")
            data = data[os.write(self.port, data):]
        self.free = begun + self.takes

    def draw(self, frame):
        if self.ready():
            self.send(frame)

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
    """(what the user has set, or None, and what is wrong with it) for each strip that is switched on."""
    strips = options.get("strips")
    for strip in strips if isinstance(strips, list) else ():
        if isinstance(strip, dict) and strip.get("on") is True:
            try:
                yield checked(strip), None
            except ValueError as error:
                yield None, error


def find(known, options):
    lights, problem, seen = [], None, set(known)
    for settings, error in wanted(options):
        if error:
            problem = NotReady(f"A strip on a serial port is not set up right: {error}")
            continue
        port, name = settings[0], settings[4]
        if not port:
            continue
        id = ident(port)
        until, before = _later.get(settings, (0, None))
        if id in seen:
            continue
        if time.monotonic() < until:
            problem = problem or before
            continue
        seen.add(id)
        try:
            group = os.stat(port).st_gid
        except OSError:
            continue  # not plugged in
        if not os.access(port, os.R_OK | os.W_OK):
            try:
                group = grp.getgrgid(group).gr_name
            except KeyError:
                pass
            problem = NotReady(f"{name}: only the group {group} may use this serial port. In a terminal: sudo usermod -aG {group} $USER   Then restart"
                               if group not in (0, "root") else f"{name}: only root may use this serial port")
            continue
        try:
            lights.append(Strip(id, *settings))
        except OSError as error:
            problem = NotReady(f"{name}: another program uses its serial port" if error.errno in (errno.EBUSY, errno.EAGAIN)
                               else f"{name} can't be used ({error.strerror})")
            _later[settings] = time.monotonic() + RETRY, problem
    if problem and not lights:
        raise problem
    return lights


if __name__ == "__main__":
    for number, port in ports().items():
        print(f"{number}  {port}")
