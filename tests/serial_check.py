#!/usr/bin/env python3
"""Check the backend for light strips on a serial port, against tests/support/serial_strips.py: receivers that someone else wrote
from the firmware of such strips and not from the backend. A pseudo terminal is the port. No real port is opened: the backend
only sees names in a temporary folder.

Pass criteria, written before the first run:
 bytes     the 15 frames that were worked out by hand (without those for OpenRGB's way to count for Skydimo) come out byte for byte, for all four protocols
 nothing   without options, for a strip that is off, and for 13 wrong settings: no port is opened, not even one that is there, and
           nothing is sent. Settings that name nothing on this computer give no lights and no complaint
 start     a board that is reset by the opening gets no byte before it says that it listens, which it does after 1.1 s, then the first within
           a second, and whole frames only. One that says nothing gets the first after 3 to 3.5 s
 tape      a BlinkyTape whose first picture would begin at its third light shows the right one from the start, 255 as 254, and black at the end. 512
           lights are taken, 513 refused
 frames    through the hub: the strip shows what was drawn, in all three protocols; the receiver finds nothing wrong; "proof" says that
           nobody has tried it
 line      frames come no faster than the speed allows: 60 lights at 115200 baud are 186 bytes or 16.1 ms, and 1.8 ms on the strip, so
           55 in a second. 300 lights: 11. What the hub offers above that is left out, not queued
 too much  settings with a frame of more than 0.8 s are refused, and so are more lights than a protocol can take
 release   the last frame is dark and whole; what never got a frame gets no byte
 gone      unplugged after 0, 1, 5 or 40 frames, and in the middle of one: an error within a second; find() then gives the strip again
           when it is back
 stuck     a port that takes no more data: an error after its time and half a second
 busy      a second program, and one that has the port already: "another program uses it", in both directions
 private   the name of the port is in no message, no log, no id and no error, also with everything logged
 swapped   (added after a review) a strip on a bridge without a serial number of its own (none, 0001, 123456, 00000000) is lit where it was
           chosen. Afterwards another device of the same model in its place, one in another place, and one beside it that took
           over its name in by-id: none of these is opened, none gets a byte, and the user is asked. The name in by-id alone is never
           enough for such a bridge. A strip with a serial number is found again in another place, without a question
 again     the port of a strip is chosen again: choose() gives the same entry with another port and nothing else changed, the light has the same id
           in another socket, and is lit. Without that the strip gets no byte. An entry of an earlier version keeps the id that its light had,
           if it is known: that of the same socket, or that of a board with a serial number. Two entries never get one id, and two for one port
           open it once. A strip on a board with a serial number is not asked about because another device is there. A wrong "id" counts as none
 greets    (added after a review) with "greets", a board that never says that it is a strip gets no byte in 4 s, and the window says why; one that
           does say so gets its frames. Refused for Skydimo, which says nothing. A greeting before 5000 other bytes is not missed
"""
import fcntl
import io
import logging
import os
import pty
import shutil
import sys
import tempfile
import termios
import threading
import time
import tty
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from support import serial_strips as strips  # noqa: E402
from v4.devices import base, hub  # noqa: E402
from v4.devices.backends import serial  # noqa: E402

SECRET = "usb-Maker_Strip_SERIALNUMBER123-if00"
results, log = [], io.StringIO()
logging.basicConfig(stream=log, level=logging.DEBUG)
FOLDER = Path(tempfile.mkdtemp(prefix="v4-serial-"))
serial.PORTS, serial.PLACES, serial.TTYS = FOLDER / "by-id", FOLDER / "by-path", FOLDER / "tty"
for made in (serial.PORTS, serial.PLACES, serial.TTYS):
    made.mkdir()


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def usb(tty, number, place, plugs=iter(range(2, 1000))):
    """What Linux tells about a serial port in USB socket `place`: a new devnum each time that something is plugged in."""
    device = FOLDER / "sys" / place
    shutil.rmtree(device, ignore_errors=True)
    (device / f"{place}:1.0" / tty).mkdir(parents=True)
    for file, text in {"idVendor": "1a86", "idProduct": "7523", "busnum": "1", "devnum": next(plugs), "serial": number}.items():
        if text is not None:
            (device / file).write_text(f"{text}\n")
    (serial.TTYS / tty).mkdir(exist_ok=True)
    (serial.TTYS / tty / "device").unlink(missing_ok=True)
    (serial.TTYS / tty / "device").symlink_to(device / f"{place}:1.0" / tty)


class Board(threading.Thread):
    """A strip on the other end of a pseudo terminal. It is reset when it is made, as by the opening of the port."""
    def __init__(self, strip, boots=False, reads=True, number="SERIALNUMBER123", place="1-2", name=SECRET):
        super().__init__(daemon=True)
        self.strip, self.reads, self.first, self.raw, self.sent = strip, reads, None, bytearray(), 0
        self.master, self.slave = pty.openpty()
        tty.setraw(self.slave)
        os.set_blocking(self.master, False)
        self.port, self.place = serial.PORTS / name, serial.PLACES / f"pci-0000:00:14.0-usb-0:{place[2:]}:1.0-port0"
        usb(Path(os.ttyname(self.slave)).name, number, place)
        for link in (self.port, self.place):
            link.unlink(missing_ok=True)
            link.symlink_to(os.ttyname(self.slave))
        self.plugged, self.born = True, time.monotonic()
        if boots:
            strip.restart(self.born)
        self.start()

    def run(self):
        while self.plugged:
            now = time.monotonic()
            try:
                data = os.read(self.master, 65536) if self.reads else b""
            except BlockingIOError:
                data = b""
            if data and self.first is None:
                self.first = now
            self.raw += data
            self.strip.feed(data, now)
            if self.strip.sent:
                os.write(self.master, self.strip.sent)
                self.strip.sent.clear()
            time.sleep(.001)

    def fill(self, room):
        """Nobody reads, and only `room` more bytes fit: a pseudo terminal alone holds 22 kB."""
        os.set_blocking(self.slave, False)
        try:
            while True:
                os.write(self.slave, bytes(1000))
        except BlockingIOError:
            os.read(self.master, room) if room else None

    def unplug(self):
        self.plugged = False
        self.join()
        for end in (self.master, self.slave):
            os.close(end)
        for link in (self.port, self.place):
            if link.is_symlink() and not link.exists():  # another device may have the name by now
                link.unlink()


def options(protocol="adalight", count=2, speed=2000000, **more):
    return {"strips": [{"on": True, "port": str(serial.PORTS / SECRET), "protocol": protocol, "speed": speed, "count": count, "name": "Desk strip", **more}]}


def find(known=(), **settings):
    serial._later.clear()
    return serial.find(set(known), options(**settings))


def problem(job):
    try:
        return job()
    except (base.NotReady, OSError) as error:
        return error


def draw_until(light, frame, done, seconds):
    end = time.monotonic() + seconds
    while not done() and time.monotonic() < end:
        light.draw(frame)
        time.sleep(.002)
    return done()


def flat(colors):
    return bytes(part for color in colors for part in color)


# bytes
wrong = [(name, len(colors)) for name, vectors in strips.VECTORS.items() if name != "skydimo last index"
         for colors, data in vectors if serial.encode(name, flat(colors)) != data]
frames = sum(len(vectors) for name, vectors in strips.VECTORS.items() if name != "skydimo last index")
check("bytes", not wrong and frames == 15, f"{frames} frames, wrong: {wrong}")

# nothing
opened, really = [], os.open
os.open = lambda path, *more, **named: (opened.append(str(path)), really(path, *more, **named))[1]
board = Board(strips.Adalight(2))
good = options()["strips"][0]
BAD = [{"port": None}, {"port": "/dev/ttyUSB0"}, {"port": os.ttyname(board.slave)}, {"port": f"{serial.PORTS}/../{serial.PORTS.name}/{SECRET}"}, {"port": f"{serial.PORTS}/.."},
       {"protocol": "gcode"}, {"protocol": ["awa"]}, {"speed": 1200}, {"speed": "115200"}, {"count": 0}, {"count": True}, {"count": 5000}, {"port": ["x"]}]
answers = [problem(lambda: serial.find(set(), {"strips": [{**good, **bad}]})) for bad in BAD]
silent = [problem(lambda: serial.find(set(), o)) for o in ({}, {"strips": None}, {"strips": ["x", 5, None]}, {"strips": [{**good, "on": False}]}, {"strips": [{**good, "on": 1}]},
                                                          {"strips": [{**good, "port": "serial:000000000000"}]}, {"strips": [{**good, "port": f"{serial.PORTS}/other"}]})]
listed = serial.ports()
time.sleep(.05)
check("nothing", not opened and not board.raw and all(isinstance(a, base.NotReady) for a in answers) and silent == [[]] * 7 and list(listed.values()) == [str(board.port)],
      f"opened {opened}, answers {[str(a)[:70] for a in answers if not isinstance(a, base.NotReady)]}, {len(board.raw)} bytes; {answers[5]}")

# start: named by the id that stands for the port, which finds the same one
light, = find(port=next(iter(listed)))
os.open = really
rgb = [(1, 2, 3), (250, 0, 7)]
draw_until(light, flat(rgb), lambda: board.strip.frames, 4)
mute, mute_first = board, board.first and board.first - board.born
light.release()
board.unplug()
board = Board(strips.Adalight(2), boots=True)  # says "Ada" after 1.1 s
light, = find()
draw_until(light, flat(rgb), lambda: len(board.strip.frames) > 5, 4)
clean = not board.strip.wrong and board.strip.frames[-1][1] == rgb and 1.1 < board.first - board.born < 2.1
light.release()
board.unplug()
waited = []
for protocol in ("skydimo", "awa"):
    silent_board = Board(strips.MAKE[protocol](2))
    silent_board.strip.greeting = b""
    light, = find(protocol=protocol)
    begun = time.monotonic()
    draw_until(light, flat(rgb), lambda: silent_board.strip.frames, 5)
    waited.append(silent_board.first - begun)
    light.release()
    silent_board.unplug()
check("start", clean and mute_first and not mute.strip.wrong and all(3 <= w < 3.5 for w in waited),
      f"reset board: first byte after {board.first - board.born:.2f} s, wrong {board.strip.wrong[:2]}; silent ones after {[round(w, 2) for w in waited]} s")

# tape: its program does not set where the first picture begins, and has no value above 254
board = Board(strips.Blinkytape(3, first=2))
light, = find(protocol="blinkytape", count=3)
tape = [(1, 2, 3), (250, 0, 7), (255, 255, 0)]
draw_until(light, flat(tape), lambda: len(board.strip.frames) > 3, 5)
light.release()
time.sleep(.1)
pictures = [frame for _, frame in board.strip.frames]  # the first is that of the lone 255 at the start: nothing, from the wrong place on
serial.checked({**good, "protocol": "blinkytape", "count": 512})
most = problem(lambda: find(protocol="blinkytape", count=513))
check("tape", board.raw[:1] == b"\xff" and set(map(tuple, pictures[1:-1])) == {((1, 2, 3), (250, 0, 7), (254, 254, 0))} and pictures[-1] == [strips.BLACK] * 3
      and board.strip.wrong == ["count 2 for a strip of 3 lights"] and isinstance(most, base.NotReady) and "512" in str(most), f"{len(pictures)} pictures, {pictures[:2]}, wrong {board.strip.wrong[:2]}; 513 lights: {most}")
board.unplug()

# frames, line and release, through the hub, on a supply that gives enough for all of them
serial.START = .2
shown, speeds, dark, proofs, ids = [], {}, [], set(), []
for protocol, count, speed in (("adalight", 60, 115200), ("skydimo", 300, 115200), ("awa", 300, 2000000), ("adalight", 300, 115200)):
    board = Board(strips.MAKE[protocol](count))
    serial._later.clear()
    h = hub.Hub({"serial": options(protocol, count, speed, volts=5, amps=100, sure=100, plug=False)}, {"serial": serial.find})
    until = time.monotonic() + 3
    while not h.devices and time.monotonic() < until:
        time.sleep(.01)
    id, number, begun = h.devices[0].id, 0, time.monotonic()
    while time.monotonic() < begun + 1.6:
        number += 1
        h.draw({id: bytes((i * 7 + number * 3) & 255 for i in range(3 * count))})
        time.sleep(1 / 120)
    last = bytes((i * 7 + number * 3) & 255 for i in range(3 * count))
    ids += [id, *h.lights()]
    time.sleep(.3)
    times = [at for at, _ in board.strip.frames]
    speeds[protocol, count] = round((len(times) - 1) / (times[-1] - times[0]), 1)
    shown.append(flat(board.strip.frames[-1][1]) == last and not board.strip.wrong)
    proofs |= {(light["proof"], light["fps"], light["map"]) for light in h.lights().values()}
    h.close()
    time.sleep(.05)
    dark.append(board.strip.frames[-1][1] == [(0, 0, 0)] * count and not board.strip.waiting and not board.strip.wrong)
    board.unplug()
    print(f"      {protocol} {count}: {speeds[protocol, count]} frames in a second")
check("frames", all(shown) and {p for p, *_ in proofs} == {base.WRITTEN}, f"{shown}, {proofs}")
# By hand: 906 bytes at 115200 are 78.6 ms, and 9 ms on the strip: 11.4. AWA: 909 at 2000000 are 4.5 + 9 ms: 73, cut to 60
check("line", 40 <= speeds["adalight", 60] <= 56 and 8 <= speeds["adalight", 300] <= 11.5 and 8 <= speeds["skydimo", 300] <= 11.5 and 40 <= speeds["awa", 300] <= 74
      and {f for _, f, _ in proofs} == {55, 11, 60}, f"{speeds}")

# too much. By hand: 4096 lights at 115200 are 1.07 s, at 230400 0.53 + 0.12
opened_none = [isinstance(problem(lambda: find(protocol=p, count=c, speed=s)), base.NotReady) for p, c, s in (
    ("adalight", 4096, 115200), ("adalight", 4097, 4000000), ("awa", 3010, 4000000), ("skydimo", 1025, 4000000))]
check("too much", all(opened_none) and serial.checked({**good, "count": 4096, "speed": 230400}) and serial.checked({**good, "protocol": "awa", "count": 3009}), f"{opened_none}")

# release
board = Board(strips.Awa(2))
light, = find(protocol="awa")
light.release()
time.sleep(.05)
check("release", all(dark) and not board.raw, f"{dark}, unused: {len(board.raw)} bytes")
board.unplug()

# gone
slow, missed, back = 0., [], []
for after in (0, 1, 5, 40):
    board = Board(strips.Adalight(2))
    light, = find()
    light.state = "Lit"
    for _ in range(after):
        light.draw(flat(rgb))
    begun = time.monotonic()
    board.unplug()
    if not isinstance(problem(lambda: light.draw(flat(rgb))), OSError):
        missed.append(after)
    problem(light.release)
    slow = max(slow, time.monotonic() - begun)
    empty = find()
    board = Board(strips.Adalight(2))
    again = find()
    back.append(empty == [] and len(again) == 1)
    again[0].release()
    board.unplug()
board = Board(strips.Adalight(4000), reads=False)  # more than the line holds, so the frame waits in the middle
light, = find(count=4000)
light.state, error = "Lit", []
board.fill(4000)
drawing = threading.Thread(target=lambda: error.append(problem(lambda: light.draw(bytes(12000)))))
begun = time.monotonic()
drawing.start()
time.sleep(.1)
board.unplug()
drawing.join(3)
middle, gone = time.monotonic() - begun, error
problem(light.release)
check("gone", not missed and slow < 1 and all(back) and isinstance(error[0], OSError) and middle < 1, f"slowest {slow:.2f} s, in the middle {middle:.2f} s: {error}; not noticed after {missed}")

# stuck
board = Board(strips.Adalight(4000), reads=False)
light, = find(count=4000)
light.state = "Lit"
board.fill(0)
begun = time.monotonic()
error = problem(lambda: light.draw(bytes(12000)))
took = time.monotonic() - begun
board.reads = True
problem(light.release)
board.unplug()
check("stuck", isinstance(error, OSError) and light.takes + .4 < took < light.takes + .7, f"{error} after {took:.2f} s")

# busy
board = Board(strips.Adalight(2))
light, = find()
twice = problem(find)
theirs = problem(lambda: os.open(os.ttyname(board.slave), os.O_RDWR | os.O_NOCTTY))
light.release()
fcntl.ioctl(board.slave, termios.TIOCNXCL)  # a real port forgets this by itself, when the last one closes it
other = os.open(os.ttyname(board.slave), os.O_RDWR | os.O_NOCTTY)
fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
locked = problem(find)
os.close(other)
check("busy", all(isinstance(e, base.NotReady) and "another program" in str(e) for e in (twice, locked)) and (isinstance(theirs, OSError) or os.geteuid() == 0), f"{twice} | {locked} | {theirs}")
board.unplug()

# swapped
NAMELESS = "usb-1a86_USB_Serial-if00-port0"


def openings(job):
    """What the job says, and which ports it opened."""
    seen, real = [], os.open
    os.open = lambda path, *more, **named: (seen.append(str(path)), real(path, *more, **named))[1]
    try:
        return problem(job), [path for path in seen if "/pts/" in path or "/by-" in path]
    finally:
        os.open = real


def let_go(lights, board):
    for light in lights if isinstance(lights, list) else ():
        light.release()
        fcntl.ioctl(board.slave, termios.TIOCNXCL)  # see "busy"


problems = []
for number in (None, "0001", "123456", "00000000"):
    board = Board(strips.Adalight(2), number=number, name=NAMELESS)
    chosen, = serial.ports()
    by_name = openings(lambda: find(port=str(board.port)))
    let_go(by_name[0], board)
    light, = find(port=chosen)
    lit, id = draw_until(light, flat(rgb), lambda: board.strip.frames, 2), light.device.id
    let_go([light], board)
    # A second one beside it: udev lets the newer one have the name
    beside = Board(strips.Adalight(2), number=number, name=NAMELESS, place="1-3")
    light, = find(port=chosen)
    frames = len(board.strip.frames)
    still = draw_until(light, flat(rgb), lambda: len(board.strip.frames) > frames + 1, 2) and light.device.id == id
    let_go([light], board)
    board.unplug()
    asked = {"beside": (beside, *openings(lambda: find(port=chosen)))}
    let_go(asked["beside"][1], beside)
    beside.unplug()
    for case, place in ("same place", "1-2"), ("other place", "1-4"):
        other = Board(strips.Adalight(2), number=number, name=NAMELESS, place=place)
        asked[case] = other, *openings(lambda: find(port=chosen))
        let_go(asked[case][1], other)
        if case == "same place":
            anew, = find(port=next(iter(serial.ports())))
            still = still and anew.device.id == id  # so its place on the desk is kept
            let_go([anew], other)
        time.sleep(.02)
        other.unplug()
    if not isinstance(by_name[0], base.NotReady) or by_name[1] or not lit or not still:
        problems.append((number, str(by_name), lit, still))
    problems += [(number, case, str(said), ports, len(other.raw)) for case, (other, said, ports) in asked.items()
                 if ports or other.raw or not isinstance(said, base.NotReady) or "again" not in str(said)]
board = Board(strips.Adalight(2))
chosen, = serial.ports()
board.unplug()
quiet = problem(lambda: find(port=chosen))
board = Board(strips.Adalight(2), place="1-4")
moved = problem(lambda: find(port=chosen))
let_go(moved, board)
board.unplug()
check("swapped", not problems and quiet == [] and isinstance(moved, list) and len(moved) == 1, f"{problems or asked['same place'][1]}")

# again
wrong = []


def lit_ids(*strips, known=()):
    serial._later.clear()
    lights = problem(lambda: serial.find(set(known), {"strips": list(strips)}))
    found = [light.device.id for light in lights] if isinstance(lights, list) else lights
    for light in lights if isinstance(lights, list) else ():
        os.close(light.port)
    for plugged in there:
        fcntl.ioctl(plugged.slave, termios.TIOCNXCL)
    return found


def number_of(board):
    return next(number for number, port in serial.ports().items() if Path(port).resolve() == board.port.resolve() or Path(port).resolve() == board.place.resolve())


def expect(what, ok):
    if not ok:
        wrong.append(what)


new = {key: value for key, value in good.items() if key != "port"}
board = Board(strips.Adalight(2), number="0001", name=NAMELESS)
there = [board]
first = serial.choose(new, number_of(board), [])
old = {**new, "port": number_of(board)}
expect("new", lit_ids(first) == [first["id"]] and first["numbered"] is False and serial.unchosen([first]) == ([], []))
before, = lit_ids(old)  # as an earlier version called it
board.unplug()
board = Board(strips.Adalight(2), number="0001", name=NAMELESS, place="1-4")
there = [board]
said, asked = lit_ids(first), serial.unchosen([{"on": False}, first])
expect("asked", isinstance(said, base.NotReady) and not board.raw and asked == ([1], [number_of(board)]))
then = serial.choose(first, number_of(board), [])
expect("only the port", {**then, "port": 0} == {**first, "port": 0} and then["port"] != first["port"] and lit_ids(then) == [first["id"]])
second = serial.choose(new, number_of(board), [then])
expect("own ids", second["id"] != then["id"] and lit_ids(then, second) == [then["id"]] and lit_ids(then, second, known={then["id"]}) == [])
expect("wrong id", all(lit_ids({**then, "id": bad}) == [serial.ident(board.place)] for bad in ("serial:XYZ", 5, ["x"], "1532:0287", None)))
numbered = {**then, "port": "serial:000000000000", "numbered": True}
expect("not asked", lit_ids(numbered) == [] and serial.unchosen([numbered]) == ([], [number_of(board)]))
board.unplug()
board = Board(strips.Adalight(2), number="0001", name=NAMELESS)  # the first socket again
there = [board]
kept = serial.choose(old, number_of(board), [], lambda id: id == before)
expect("same socket", kept["id"] == before and lit_ids(kept) == [before])
board.unplug()
board = Board(strips.Adalight(2))
there = [board]
numbered = serial.choose({**new, "port": "serial:111111111111"}, number_of(board), [], lambda id: id == "serial:111111111111")
expect("board with a number", numbered["id"] == "serial:111111111111" and numbered["numbered"] is True and serial.choose(new, number_of(board), [])["id"] == number_of(board))
board.unplug()
check("again", not wrong, f"wrong: {wrong}")

# greets
serial.START = 3
board = Board(strips.Adalight(2))
board.strip.greeting = b""
light, = find(greets=True)
draw_until(light, flat(rgb), lambda: board.raw, 4)
why = light.state
light.release()
time.sleep(.02)
kept = len(board.raw)
board.unplug()
board = Board(strips.Adalight(2), boots=True)
light, = find(greets=True)
spoke = draw_until(light, flat(rgb), lambda: board.strip.frames, 3)
light.release()
board.unplug()
board = Board(strips.Awa(2))
board.strip.greeting = b""
light, = find(protocol="awa", greets=True)
os.write(board.master, b"Awa driver 10.\r\n" + b"x" * 4000)
os.write(board.master, b"x" * 1000) if light.ready() is not None else None
early = draw_until(light, flat(rgb), lambda: board.strip.frames, 1)
light.release()
none = problem(lambda: find(protocol="skydimo", greets=True))
let_go(none, board)
board.unplug()
check("greets", not kept and spoke and early and why not in ("Lit", "Starting") and isinstance(none, base.NotReady), f"{kept} bytes, {why!r}, {spoke}, {early}, {none}")
serial.START = .2

# private: also a port that can't be opened, with everything that the hub logs
(serial.PORTS / SECRET).write_text("not a port")
usb(SECRET, "SERIALNUMBER123", "1-2")
strange = problem(find)
(serial.PORTS / SECRET).chmod(0)
closed = problem(find)
direct = problem(lambda: serial.Strip("serial:0", *serial.checked(options()["strips"][0])))
h = hub.Hub({"serial": options()}, {"serial": serial.find})
time.sleep(.3)
told = str(h.status()) + str(h.lights())
h.close()
(serial.PORTS / SECRET).unlink()
said = log.getvalue() + told + "".join(map(str, (*answers, *silent, twice, locked, strange, closed, direct, error, *gone, *ids))) + next(iter(listed))
check("private", "SERIALNUMBER" not in said and str(serial.PORTS / "x")[:-1] + "usb" not in said and "Found Desk strip" in said and isinstance(strange, base.NotReady)
      and isinstance(closed, base.NotReady) and isinstance(direct, OSError) and len(ids) == 8 and "group" in str(closed), f"{len(log.getvalue().splitlines())} log lines; {strange} | {closed}")
shutil.rmtree(FOLDER)

print("Serial check:", "PASS" if all(results) else "FAIL")
sys.exit(not all(results))
