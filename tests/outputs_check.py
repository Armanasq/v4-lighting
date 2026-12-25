#!/usr/bin/env python3
"""Checks how frames get to the devices: devices/hub.py and the backends, in six sections at the same time.

    OPENRAZER_SRC=/path/to/openrazer /usr/bin/python3 tests/outputs_check.py

No real device or service is touched: OpenRazer runs on a private bus with its own fake device files, and the OpenRGB
and Chroma servers here are written from their published protocols, not from this app's code. To also try real OpenRGB
servers, name them: V4_OPENRGB=127.0.0.1:6742,... with the openrgb-python package on PYTHONPATH, which then reads the
colors back. Without that the check says SKIP. USB itself is not tested, so real devices may differ in timing.

Pass criteria, written before the first run:
openrazer (the real daemon; BlackWidow V4, Basilisk V3, Firefly V2 and a DeathAdder Essential without a frame)
  quiet     while other drivers have all four, five searches ask the devices for their facts once, not each time: on the real keyboard those
            questions came every 3 s between its colors and mixed up the answers. One that becomes free is found by the next search
  found     four devices: a keyboard of 8x23, a mouse of 1x11, a mousepad of 1x19, a mouse with 2 lights
  frames    random colors arrive in each device file as row, first, last column and colors; H of the V4 at 3,8
  stored    3 s of animation write nothing to the DeathAdder, whose colors are stored; a still color is written once
  lost      the daemon is killed: no light left within 3 s; started again: all four within 12 s
  release   afterwards the devices with a frame have Spectrum, and effect sync is on again as it was
service (the whole service with the same four devices)
  scene     the window gets every device with its lights as v4.core.scene has them, and the colors of each light
  one       a mouse to identify blinks white alone; a mousepad switched off on the desk goes dark alone
openrgb
  bytes     for protocols 1 to 6: Direct mode and colors arrive with exactly the bytes the protocol describes
  back      release restores the mode, or the colors, that the server had; a device never drawn on gets nothing
  usb       a device at /dev/hidrawN gets its USB id; it is not taken if it is known; one without Direct mode is not used
  shared    a device whose USB number is in products/shared.json gets no packet in 2 s of drawing, in a server that this app did not
            start, and the reason is said; its neighbour is lit. Known by its hidraw node, by the path that Windows gives, or by
            OpenRGB's name for it. When only a place is given that tells no number, it is left alone as long as one of those numbers
            is connected, but not memory and others on another bus; from another computer it is, unless OpenRGB's name for it is known
  bad       garbage, silence, a packet of 4 GB of which 100 MB come, a million devices, an answer cut short, a matrix larger than its bytes
            and a closed connection each give a message within 3 s and less than 20 MB more memory
  changed   after the server says its list changed no device gets another's colors, and drawing goes on within 1 s
  real      real servers: random colors on every device read back the same with openrgb-python, before and after
chroma
  grids     keyboard 6x22, mouse 9x7, mousepad 20, headset 5, keypad 4x5, Goliathus 5 equal colors; blue-green-red
            numbers; H at row 3, column 7 (RZKEY_H is 0x0307)
  session   a heartbeat at least every 2 s, one session, ended once at the end
  absent    one kind refused with 1167 (not connected): the others go on. Nothing on the port: Synapse is not running
hub (simulated lights)
  ten       ten keyboards of 5 ms per frame: each at least 28 of 30 frames/s, and handing over a frame takes under 1 ms
  skew      lights of 1 to 15 ms per frame finish within 3 ms of each other (median)
  apart     one light that needs 2 s and one that hangs: the others keep 28 frames/s, the two say "Not responding",
            the slow one skips to the newest frame, and close returns within 2.5 s
  patient   a light with closing = 5 that needs 3 s to be handed back is finished when close returns, after 3.0 to 3.5 s
  handback  a light that fails and needs .5 s to be handed back is opened again after that, not before; if the hub closes meanwhile,
            close waits for it
  failing   a light that fails always is tried again at once, then after 6 s, not more; the rest is not disturbed
  unplug    a light leaves while drawing and comes back: drawn again within 4 s
  twice     the first backend gets a device that two see, even if it needs 1 s longer to find it; the same without USB id
  finder    a backend that hangs while looking, or raises nonsense, does not keep others from being lit
  shapes    every light of every generic shape lies on its device and in its frame
  private   no serial number of any light in the log
moving (made-up lights of which nobody knows whether they store each color, written before the first run)
  careful   2 s of moving colors: nothing is sent, and the light says when it follows. One of a family that stores nothing gets each
  allowed   "moving" in looks.json names one of the two of a model: from then on that one gets each frame, without being opened again, and the other
            none. One that is known to store each color gets none, whatever "moving" says
  back      taken out again: nothing is sent; what stands still for a moment is sent once and counted

wear (backends/hid.py with a keyboard that may store every color, its driver replaced by a stub; the clock runs 20000 times as fast)
  tries     every message times out, for a day: at most 3 tries, each with one hand-back, then none. The light and the status line say so
  a day     the same while the lights go off and on every 10 minutes, for two days: at most 40 colors and hand-backs in any 24 hours
  profiles  it works, and two profiles take turns every 10 minutes for two days: the same limit, and the light says that it is reached
  untouched off again before its first color, 50 times: nothing is sent, not even to hand it back
  no count  a file of changes that is damaged counts as a day that is used up, and is as good as new a day later. Changes from the future, as
            the clock was wrong, count as made now, also once
"""
import base64, bisect, http.server, io, json, logging, os, random, re, resource, shutil, socket, statistics, struct, sys, tempfile
import threading, time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
import smoke_test as base
from smoke_test import check, wait
from v4.core.scene import BLACKWIDOW_V4, Device, Led
from v4.devices import shapes
from v4.devices.base import Light, NotReady
from v4.devices.hub import Hub

SECTIONS = ("openrazer", "service", "openrgb", "chroma", "hub", "wear", "moving")
log = io.StringIO()


def noise(device, seed=1):
    return random.Random(f"{device.id}{seed}").randbytes(device.rows * device.columns * 3)


def draw(hub, seconds, frames=None, rate=30):
    """Hand frames to the hub like the service does. Returns the seconds each call took."""
    took, end, number = [], time.monotonic() + seconds, 0
    while time.monotonic() < end:
        number += 1
        frame = frames(number) if callable(frames) else frames or {d.id: noise(d, number) for d in hub.devices}
        start = time.perf_counter()
        hub.draw(frame)
        took.append(time.perf_counter() - start)
        time.sleep(1 / rate)
    return took


FILES = {"1532:0287": "0003:1532:0287.0001", "1532:0099": "0003:1532:0099.0001", "1532:0c04": "0003:1532:0C04.0001"}
SIZES = {"1532:0287": ("keyboard", 8, 23), "1532:0099": ("mouse", 1, 11), "1532:0c04": ("mousepad", 1, 19), "1532:006e": ("mouse", 1, 2)}


def content(id):
    return (base.TMP / "dev" / FILES[id] / "matrix_custom_frame").read_bytes()


def start_openrazer():
    """OpenRazer's own daemon with four of its own fake devices. Returns the daemon and a function that asks it."""
    from openrazer._fake_driver import FakeDevice
    from openrazer.client import DeviceManager
    for name in ("dev", "run", "log"):
        (base.TMP / name).mkdir()
    for spec in ("razerblackwidowv4", "razerbasiliskv3", "razerfireflyv2", "razerdeathadderessential"):
        FakeDevice(spec, tmp_dir=str(base.TMP / "dev"))
    daemon = base.start_daemon()

    def manager():
        try:
            found = DeviceManager()
            return found if len(found.devices) == 4 else None
        except Exception:
            return None
    if not wait(manager, 15):
        sys.exit("FAIL  the OpenRazer daemon did not start\n" + (base.TMP / "daemon.txt").read_text()[-800:])
    return daemon, manager


def service():
    from v4.core import ipc, scene
    start_openrazer()
    shutil.copytree(base.HERE, base.APP, ignore=shutil.ignore_patterns(".git", "__pycache__", "status.log*", "style.txt", "profiles.json"))
    (base.APP / "style.txt").write_text("ice")
    base.app("--service")
    live, plan = ipc.Live(), ipc.Live("scene")
    ice = bytes(base.ICE)

    def shown():
        frame = live.read() or {}
        return {id: base64.b64decode(colors) for id, colors in frame.get("colors", {}).items()} if len(frame.get("lights", ())) == 4 else {}
    lit = wait(lambda: len(shown()) == 4 and content("1532:0c04")[3:] == ice * 19, 10)
    devices = {d.id: d for d in map(scene.device_from, (plan.read() or {"devices": []})["devices"])}
    check("scene", lit and {id: (d.kind, d.rows, d.columns) for id, d in devices.items()} == SIZES and devices["1532:0287"] == BLACKWIDOW_V4
          and wait(lambda: shown() == {id: ice * (rows * columns) for id, (_, rows, columns) in SIZES.items()}, 2), f"{len(devices)} devices, {sorted(shown())}")  # it spreads over the desk
    ipc.leave("identify", "1532:0099")
    blink = wait(lambda: content("1532:0099")[3:] == b"\xff" * 33, 1)
    others = content("1532:0c04")[3:] == ice * 19 and all(c == base.ICE for c in zip(*[iter(content("1532:0287")[-54:])] * 3))
    dark = wait(lambda: content("1532:0099")[3:] == bytes(33), 1)

    def off(data):
        entry = {"id": "1532:0c04", "x": 0, "y": 0, "angle": 0, "on": False}
        data["desk"] = {"current": "A", "arrangements": {"A": {"width": 1400, "depth": 700, "devices": [entry]}}}
    base.edit(off)
    gone = wait(lambda: content("1532:0c04")[3:] == bytes(57), 2)
    rest = content("1532:0287")[-54:] == ice * 18
    check("one", blink and others and dark and gone and rest, f"mouse white {blink}, dark {dark}, others lit {others}; pad off {gone}, keyboard lit {rest}")
    base.run("--quit")
    text = (base.APP / "status.log").read_text()
    if "Traceback" in text or "XX00000" in text:
        check("log", False, text[-800:])


def openrazer():
    from v4.devices.backends import openrazer as backend
    daemon, manager = start_openrazer()
    files, want = FILES, SIZES
    mouse = base.TMP / "dev/0003:1532:006E.0001"
    manager().sync_effects = True
    import openrazer.client as client
    built, really = [], client.DeviceManager
    client.DeviceManager = lambda: (built.append(1), really())[1]
    none = [backend.find(set(want), {}) for _ in range(5)]
    asked, free = len(built), backend.find(set(want) - {"1532:0c04"}, {})
    client.DeviceManager = really
    check("quiet", none == [[]] * 5 and asked <= 1 and [light.device.id for light in free] == ["1532:0c04"], f"asked {asked} times in 5 searches, then found {[light.device.id for light in free]}")
    for light in free:
        light.release()
    hub = Hub(backends={"openrazer": backend.find})
    wait(lambda: len(hub.devices) == 4, 6)
    got = {d.id: (d.kind, d.rows, d.columns) for d in hub.devices}
    check("found", got == want, f"{got}")
    frames = {d.id: noise(d) for d in hub.devices}
    hub.draw(frames)
    expected = {}
    for id in files:
        _, rows, columns = want[id]
        lines = [frames[id][r * columns * 3:(r + 1) * columns * 3] for r in range(rows)]
        if rows == 8:
            lines = [bytes(3) + line[:-3] for line in lines[:6]] + lines[6:]
        expected[id] = b"".join(bytes((r, 0, columns - 1)) + line for r, line in enumerate(lines))
    same = wait(lambda: all(content(id) == data for id, data in expected.items()), 2)
    keys = content("1532:0287")
    h = keys[3 * 72 + 3 + 3 * 8:][:3] == frames["1532:0287"][(3 * 23 + 7) * 3:][:3]
    check("frames", same and h, f"{', '.join(str(len(d)) for d in expected.values())} bytes, H at 3,8 {h}")

    def zones():
        return [(mouse / f"{zone}_matrix_effect_static").read_bytes() for zone in ("logo", "scroll")]
    writes, really = [], backend._call
    backend._call = lambda f, *a: (writes.append(a) if len(a) == 3 else None, really(f, *a))[1]
    draw(hub, 3)
    moving, empty = len(writes), zones() == [b"", b""]
    still = {d.id: bytes((9, 8, 7)) * (d.rows * d.columns) for d in hub.devices}
    draw(hub, 4, still)
    check("stored", moving == 0 and empty and len(writes) == 2 and zones() == [bytes((9, 8, 7))] * 2,
          f"{moving} writes while moving, {len(writes)} for two lights when still, {zones()}")
    backend._call = really

    daemon.kill()
    daemon.wait()
    draw(hub, 1.5, still)
    gone = wait(lambda: not hub.devices, 1.5)
    base.start_daemon()
    start = time.monotonic()
    while len(hub.devices) < 4 and time.monotonic() - start < 12:
        draw(hub, .1, still)
    back = time.monotonic() - start
    draw(hub, .5, still)
    check("lost", gone and len(hub.devices) == 4 and content("1532:0c04")[3:] == bytes((9, 8, 7)) * 19, f"gone {gone}, back after {back:.1f} s")

    for id in files:
        (base.TMP / "dev" / files[id] / "matrix_effect_spectrum").write_bytes(b"")
    hub.close()
    ends = [bool((base.TMP / "dev" / name / "matrix_effect_spectrum").read_bytes()) for name in files.values()]
    check("release", all(ends) and wait(lambda: manager().sync_effects, 2), f"spectrum {ends}, sync {manager().sync_effects}")


# An OpenRGB server, from Documentation/OpenRGBSDK.md in OpenRGB.

def text(value):
    return struct.pack("<H", len(value) + 1) + value.encode() + b"\0"


def mode(name, version, flags, colors, color_mode):
    return (text(name) + (struct.pack("<i", 77) if version < 6 else b"") + struct.pack("<3I", flags, 0, 100)
            + (struct.pack("<2I", 0, 50) if version >= 3 else b"") + struct.pack("<3I", 1, 1, 60)
            + (struct.pack("<I", 40) if version >= 3 else b"") + struct.pack("<2I", 0, color_mode)
            + struct.pack(f"<H{len(colors)}I", len(colors), *colors))


def zone(name, version, kind, count, cells=None):
    data = text(name) + struct.pack("<4I", kind, count, count, count)
    if cells:
        flat = [0xFFFFFFFF if c is None else c for row in cells for c in row]
        table = struct.pack(f"<2I{len(flat)}I", len(cells), len(cells[0]), *flat)
        data += struct.pack("<H", len(table)) + table
    else:
        data += struct.pack("<H", 0)
    if version >= 4:
        data += struct.pack("<H", 1) + text("part") + struct.pack("<3I", 1, 0, count)
        if version >= 6:
            data += struct.pack("<HI", 0, 0)
    if version >= 5:
        data += struct.pack("<I", 0)
    if version >= 6:
        data += struct.pack("<iH", -1, 0) + text("")
    return data


def controller(version, kind=5, name="Test Board", serial="PRIVATE77", location="nowhere", modes=None, active=0, colors=(1, 2, 3)):
    modes = modes or [mode("Rainbow", version, 1, [0x0000FF], 2), mode("Direct", version, 0x20, [], 1)]
    data = (struct.pack("<i", kind) + text(name) + text("Maker") + text("About") + text("v9") + text(serial)
            + text(location) + struct.pack("<Hi", len(modes), active) + b"".join(modes) + struct.pack("<H", 2)
            + zone("Keys", version, 2, 2, [[0, None], [None, 1]]) + zone("Logo", version, 0, 1) + struct.pack("<H", 3)
            + b"".join(text(f"L{i}") + (struct.pack("<I", i) if version < 6 else b"") for i in range(3))
            + struct.pack("<H3I", 3, *colors))
    if version >= 5:
        data += struct.pack("<HI", 0, 0)
    if version >= 6:
        data += text("") + struct.pack("<I", 0)
    return struct.pack("<I", len(data) + 4) + data


def packet(device, kind, data=b"", size=None):
    return b"ORGB" + struct.pack("<3I", device, kind, len(data) if size is None else size) + data


class OpenRGBServer:
    def __init__(self, version=5, devices=1, answer=None, make=controller):
        self.version, self.devices, self.answer, self.make = version, devices, answer, make
        self.got, self.sockets = [], []
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.address = f"127.0.0.1:{self.listener.getsockname()[1]}"
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            try:
                connection = self.listener.accept()[0]
            except OSError:
                return
            self.sockets.append(connection)
            threading.Thread(target=self.serve, args=(connection,), daemon=True).start()

    def serve(self, connection):
        def take(size):
            data = b""
            while len(data) < size:
                part = connection.recv(size - len(data))
                if not part:
                    raise OSError
                data += part
            return data
        try:
            while True:
                head = take(16)
                device, kind, size = struct.unpack("<4x3I", head)
                self.got.append((device, kind, take(size)))
                reply = self.answer(self, device, kind) if self.answer else None
                if reply is None:
                    number = [device - 1000 if self.version >= 6 else device]
                    reply = {40: lambda: packet(0, 40, struct.pack("<I", self.version)),
                             0: lambda: packet(0, 0, struct.pack("<I", self.devices) + (struct.pack(
                                 f"<{self.devices}I", *range(1000, 1000 + self.devices)) if self.version >= 6 else b"")),
                             1: lambda: packet(device, 1, self.make(self.version, name=f"Test Board {number[0]}"))}.get(kind, lambda: b"")()
                connection.sendall(reply)
        except OSError:
            connection.close()

    def close(self):
        self.listener.close()
        for connection in self.sockets:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def writes(self):
        return [entry for entry in self.got if entry[1] >= 1000]


def openrgb():
    from v4.devices.backends import openrgb as backend
    wrong = []
    for version in range(1, 7):
        server = OpenRGBServer(version, 2)
        first, second = backend.find(set(), {"address": server.address})
        frame = bytes(range(10, 19))
        first.draw(frame)
        number = 1000 if version >= 6 else 0
        direct = struct.pack("<i", 1) + mode("Direct", version, 0x20, [], 1)
        leds = struct.pack("<H", 3) + b"".join(frame[i:i + 3] + b"\0" for i in (0, 3, 6))
        want = [(number, 1101, struct.pack("<I", len(direct) + 4) + direct), (number, 1050, struct.pack("<I", len(leds) + 4) + leds)]
        wait(lambda: len(server.writes()) == 2, 1)
        if server.writes() != want:
            wrong.append(f"version {version}: {server.writes()}")
        server.got.clear()
        second.release()
        first.release()
        wait(server.writes, 1)
        time.sleep(.05)
        rainbow = struct.pack("<i", 0) + mode("Rainbow", version, 1, [0x0000FF], 2)
        if server.writes() != [(number, 1101, struct.pack("<I", len(rainbow) + 4) + rainbow)]:
            wrong.append(f"version {version} back: {server.writes()}")
        server.close()
    check("bytes", not [w for w in wrong if "back" not in w], wrong[:1] or "protocols 1 to 6")
    was_direct = OpenRGBServer(make=lambda v, **more: controller(v, active=1, **more))
    light, = backend.find(set(), {"address": was_direct.address})
    light.draw(bytes(9))
    light.release()
    wait(lambda: len(was_direct.writes()) == 2, 1)
    colors = [entry[2][6:] for entry in was_direct.writes()]
    check("back", not wrong and colors == [bytes(12), struct.pack("<3I", 1, 2, 3)], wrong[:1] or "mode, or colors; nothing for one not drawn on")

    hid = Path(os.environ["V4_HIDRAW"]) / "hidraw9/device"
    hid.mkdir(parents=True)
    (hid / "uevent").write_text("DRIVER=x\nHID_ID=0003:0000046D:0000C33F\nHID_NAME=Thing\n")

    def makes(version, name):
        return controller(version, name=name, location="HID: /dev/hidraw9", modes=[mode("Custom", version, 0x20, [], 1)] if name[-1] == "1" else None)
    server = OpenRGBServer(devices=2, make=makes)
    ids = [light.device.id for light in backend.find(set(), {"address": server.address})]
    check("usb", ids == ["046d:c33f"] and not backend.find({"046d:c33f"}, {"address": server.address}), f"{ids}")
    server.close()

    (hid.parents[1] / "hidraw8/device").mkdir(parents=True)
    danger = hid.parents[1] / "hidraw8/device/uevent"
    said, wrong = {"node": "HID: /dev/hidraw8", "Windows": r"HID: \\?\hid#vid_16d2&pid_1f11&mi_00#7&1", "place": "HID: 0001:0005:00", "name": "?", "bus": "I2C: Bus 1, Address 0x50"}, []

    def tried(what, close, remote=False, name="Board"):
        """The numbers of the devices that got something from a hub, of 0, `what`, and 1, a keyboard next to it. And what is said."""
        danger.write_text(f"HID_ID=0003:0000{'258A:00001007' if close else '046D:0000C330'}\nHID_PHYS=usb-1/input0\n")
        server = OpenRGBServer(devices=2, make=lambda version, name: controller(
            version, name=names[int(name[-1])], location=said[what] if name[-1] == "0" else "HID: /dev/hidraw9"))
        names, backend.HERE = (name, "HyperX Alloy Elite 2"), () if remote else ("127.0.0.1",)
        hub = Hub({"openrgb": {"address": server.address}}, {"openrgb": backend.find})
        end = time.monotonic() + (3 if what == "node" else 1)
        while time.monotonic() < end:
            draw(hub, .1)
            hub.wake["openrgb"].set()  # look again at once
        got, problem = {device for device, *_ in server.writes()}, str(hub.problems.get("openrgb", ""))
        hub.close()
        server.close()
        return got, problem
    for case, want in ((("node", True), {1}), (("node", False), {0, 1}), (("Windows", False), {1}), (("place", True), {1}), (("place", False), {0, 1}),
                       (("name", False, False, "ZET Fury Pro"), {1}), (("bus", True), {0, 1}), (("node", True, True), {1}), (("node", True, True, "HyperX Alloy Elite 2"), {0, 1})):
        got, problem = tried(*case)
        if got != want or case == ("node", True) and "stopped one from moving the pointer" not in problem:
            wrong.append((*case, got, problem))
    backend.HERE = ("localhost", "127.0.0.1")
    danger.unlink()  # unplugged
    check("shared", not wrong, wrong or "9 devices, each with a neighbour that is lit")

    def once(kind, reply):
        return lambda server, device, asked: reply(server, device) if asked == kind else None

    def flood(server, device):
        server.sockets[-1].sendall(packet(device, 1, b"", 0xFFFFFFFF))
        for _ in range(100):
            server.sockets[-1].sendall(bytes(1 << 20))
        return b""
    # The matrix of Test Board's first zone starts with its size of 24 bytes and says 2 by 2.
    cells = struct.pack("<H2I", 24, 2, 2)
    bad = {"garbage": once(40, lambda s, d: b"HTTP/1.1 400 Bad Request\r\n\r\n" * 9), "silence": lambda *_: b"",
           "4 GB": once(1, lambda s, d: flood(s, d)), "millions": once(0, lambda s, d: packet(0, 0, struct.pack("<I", 10 ** 6))),
           "cut short": once(1, lambda s, d: packet(d, 1, struct.pack("<I", 104) + controller(5)[4:104])),
           "matrix": once(1, lambda s, d: packet(d, 1, controller(5).replace(cells, struct.pack("<H2I", 24, 65000, 65000)))),
           "closed": once(0, lambda s, d: s.close() or b"")}
    memory, bad_ones, answers = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, [], []
    assert cells in controller(5)
    for name, answer in bad.items():
        server, start = OpenRGBServer(answer=answer), time.monotonic()
        try:
            backend.find(set(), {"address": server.address})
            bad_ones.append(f"{name}: accepted")
        except NotReady:
            answers.append(f"{name} {time.monotonic() - start:.1f} s")
            if time.monotonic() - start > 3:
                bad_ones.append(f"{name}: slow")
        except Exception as error:  # a program that crashes on bad input is what this looks for
            bad_ones.append(f"{name}: {error!r}")
        server.close()
    grown = (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - memory) / 1024
    check("bad", not bad_ones and grown < 20, f"{bad_ones or ', '.join(answers)}, {grown:.0f} MB more")

    server = OpenRGBServer(devices=3)
    hub = Hub({"openrgb": {"address": server.address}}, {"openrgb": backend.find})
    wait(lambda: len(hub.devices) == 3, 3)
    color = {f"openrgb:test-board-{i}": bytes((50 + i,)) * 9 for i in range(3)}
    draw(hub, .3, color)
    # Number 0 is unplugged, so what was 1 is 0 now.
    server.devices, server.make = 2, lambda v, name: controller(v, name=f"Test Board {int(name[-1]) + 1}")
    server.got.clear()
    server.sockets[-1].sendall(packet(0, 100))
    start = time.monotonic()
    draw(hub, .2, color)
    ok = wait(lambda: draw(hub, .05, color) and {(d, data[6]) for d, kind, data in [w for w in server.writes() if w[1] == 1050][-2:]} == {(0, 51), (1, 52)}, 1)
    asked = next((i for i, entry in enumerate(server.got) if entry[1] == 40), 0)
    early = [e for e in server.got[:asked] if e[1] == 1050]
    wrong = [e for e in server.got[asked:] if e[1] == 1050 and e[2][6] != 51 + e[0]]
    check("changed", ok and len(early) <= 3 and not wrong, f"right again after {time.monotonic() - start:.2f} s, {len(early)} frames were on their way")
    server.close()
    hub.close()

    addresses = [a for a in os.environ.get("V4_OPENRGB", "").split(",") if a]
    if not addresses:
        return print("SKIP  real      no real OpenRGB server named in V4_OPENRGB")
    from openrgb import OpenRGBClient
    for address in addresses:
        host, port = address.split(":")

        def colors():
            client = OpenRGBClient(host, int(port), "check")
            found = {d.name: [(c.red, c.green, c.blue) for c in d.colors] for d in client.devices}
            client.disconnect()
            return found
        before, lights = colors(), backend.find(set(), {"address": address})
        want = {light.device.name: list(zip(*[iter(noise(light.device))] * 3)) for light in lights}
        for light in lights:
            light.draw(noise(light.device))
        same = lights and len(want) == len(before) and wait(lambda: colors() == want, 2)
        version = backend._client.version
        for light in lights:
            light.release()
        check("real", same and wait(lambda: colors() == before, 2), f"{address}, protocol {version}: {', '.join(f'{n} {len(c)}' for n, c in want.items())}")


def chroma():
    from v4.devices import detect
    from v4.devices.backends import chroma as backend
    requests, refuse = [], set()

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def answer(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((time.monotonic(), self.command, self.path, data))
            body = json.dumps({"sessionid": port, "uri": "x"} if self.path == "/razer/chromasdk"
                              else {"result": 1167 if self.path in refuse else 0}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        do_POST = do_PUT = do_DELETE = answer

        def log_message(self, *_):
            pass
    kinds = {"1532:0287": ("BlackWidow V4", "Keyboard"), "1532:0099": ("Razer Basilisk V3", "Mouse"),
             "1532:0c04": ("Razer Firefly V2", "Mousepad"), "1532:0c02": ("Goliathus Extended Chroma", "Mousepad"),
             "1532:0527": ("Razer Kraken Ultimate", "Headset"), "1532:022b": ("Razer Tartarus V2", "Keypad"), "046d:c33f": ("Other", "Keyboard")}
    detect.search = lambda: [detect.Found(id, "", name, kind, "USB", "PRIVATE77") for id, (name, kind) in kinds.items()]
    with socket.create_server(("127.0.0.1", 0)) as free:
        backend.PORT = free.getsockname()[1]
    try:
        backend.find(set(), {})
        message = "no error"
    except NotReady as error:
        message = str(error)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = backend.PORT = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    hub = Hub(backends={"chroma": backend.find})
    wait(lambda: len(hub.devices) == 6, 3)
    frames = {d.id: noise(d) for d in hub.devices}
    if "1532:0287" in frames:
        keys = bytearray(frames["1532:0287"])
        keys[(3 * 22 + 7) * 3:][:3], frames["1532:0287"] = b"", bytes(keys[:(3 * 22 + 7) * 3]) + b"\1\2\3" + bytes(keys[(3 * 22 + 7) * 3 + 3:])
    draw(hub, 3.5, frames)

    def number(id, light):
        r, g, b = frames[id][3 * light:3 * light + 3]
        return b << 16 | g << 8 | r
    want = {"/keyboard": ("CHROMA_CUSTOM", [[number("1532:0287", r * 22 + c) for c in range(22)] for r in range(6)]),
            "/mouse": ("CHROMA_CUSTOM2", [[number("1532:0099", r * 7 + c) for c in range(7)] for r in range(9)]),
            "/mousepad": ("CHROMA_CUSTOM", [number("1532:0c04", i) for i in range(20)]),
            "/headset": ("CHROMA_CUSTOM", [number("1532:0527", i) for i in range(5)]),
            "/keypad": ("CHROMA_CUSTOM", [[number("1532:022b", r * 5 + c) for c in range(5)] for r in range(4)]),
            "/chromalink": ("CHROMA_CUSTOM", [number("1532:0c02", 0)] * 5)}
    got = {path[len("/chromasdk"):]: (data["effect"], data["param"]) for _, verb, path, data in requests if verb == "PUT" and "effect" in data}
    h = got.get("/keyboard", ("", [[0] * 22] * 6))[1][3][7]
    check("grids", got == want and h == 0x030201, f"{sorted(got)}, H {h:06x}")
    refuse.add("/chromasdk/mouse")
    count = len(requests)
    draw(hub, 1.5)
    after = {path for _, _, path, _ in requests[count + 5:]}
    others = {"/chromasdk" + path for path in want if path != "/mouse"}
    check("absent", others <= after and "1532:0099" not in hub.lights() and "Synapse" in message, f"5 others go on; {message!r}")
    hub.close()
    beats = [at for at, _, path, _ in requests if path.endswith("heartbeat")]
    gap = max((b - a for a, b in zip([requests[0][0], *beats], beats)), default=99)
    ends = [verb for _, verb, path, _ in requests if verb in ("POST", "DELETE")]
    check("session", gap < 2 and ends == ["POST", "DELETE"] and requests[-1][1] == "DELETE", f"heartbeat every {gap:.1f} s, {ends}")


class Fake(Light):
    """A light that takes `work` seconds for a frame. `fail` can be set to an exception."""
    def __init__(self, id, work=.005, name=None, fps=30, size=(8, 23)):
        self.device = Device(id, name or f"Light {id}", "keyboard", 100, 50, *size, (Led(0, 0, ((1, 1),)),))
        self.work, self.fps, self.fail, self.ends, self.frames, self.released = work, fps, None, [], [], 0

    def draw(self, frame):
        if self.fail:
            raise self.fail
        time.sleep(self.work)
        self.ends.append(time.monotonic())
        self.frames.append(frame)

    def release(self):
        self.released += 1

    def facts(self):
        return {"firmware": "1.0", "serial": f"PRIVATE77{self.device.id}"}


def giving(*lights):
    return lambda known, options: [light for light in lights if light.device.id not in known]


def rates(lights, seconds):
    return [sum(1 for end in light.ends if end > light.ends[-1] - seconds) / seconds if light.ends else 0 for light in lights]


def hub():
    # Each part has a hub and backends with names of its own, so the parts can run at the same time.
    def ten():
        lights = [Fake(f"t{i}") for i in range(10)]
        hub = Hub(backends={"ten": giving(*lights)})
        wait(lambda: len(hub.devices) == 10)
        frame = {light.device.id: noise(light.device) for light in lights}
        took = draw(hub, 4, frame, 31)
        hub.close()
        slowest, call = min(rates(lights, 3)), statistics.median(took) * 1000
        check("ten", slowest >= 28 and call < 1 and all(light.released == 1 for light in lights),
              f"slowest {slowest:.1f} frames/s, {call:.2f} ms to hand over (longest {max(took) * 1000:.1f})")

    def skew():
        def spread(quick):
            from v4.devices import hub as module
            module.QUICK, before = quick, module.QUICK
            lights = [Fake(f"s{i}", work) for i, work in enumerate((.001, .003, .006, .010, .015))]
            hub = Hub(backends={"skew": giving(*lights)})
            wait(lambda: len(hub.devices) == 5)
            numbers = {}
            draw(hub, 2.5, lambda n: {light.device.id: n.to_bytes(4, "big") + bytes(548) for light in lights})
            hub.close()
            module.QUICK = before
            for light in lights:
                for end, frame in zip(light.ends, light.frames):
                    numbers.setdefault(frame[:4], []).append(end)
            whole = [max(ends) - min(ends) for ends in numbers.values() if len(ends) == 5]
            return statistics.median(whole) * 1000, len(whole)
        without, _ = spread(0)
        with_it, frames = spread(.02)
        check("skew", with_it <= 3 and frames >= 50, f"{with_it:.1f} ms over {frames} frames; {without:.1f} ms if they all started together")

    def apart():
        quick, slow, hung = [Fake(f"q{i}") for i in range(3)], Fake("slow", 2), Fake("hung", 60)
        hub = Hub(backends={"apart": giving(*quick, slow, hung)})
        wait(lambda: len(hub.devices) == 5)
        draw(hub, 5, lambda n: {light.device.id: n.to_bytes(4, "big") + bytes(548) for light in (*quick, slow, hung)}, 31)
        time.sleep(.4)  # "slow" begins a frame every 2 s, and one second into it, now, its state changes
        states = {id: light["state"] for id, light in hub.lights().items()}
        numbers = [int.from_bytes(frame[:4], "big") for frame in slow.frames]
        start = time.monotonic()
        hub.close()
        closed = time.monotonic() - start
        rate = min(rates(quick, 3))
        check("apart", rate >= 28 and states["hung"] == states["slow"] == "Not responding" and states["q0"] == "Lit"
              and numbers[1] - numbers[0] > 50 and closed < 2.5 and quick[0].released == 1,
              f"{rate:.1f} frames/s, {states['slow']}, frames {numbers} on the slow one, closed in {closed:.1f} s")

    def failing():
        opened, good = [], Fake("good")

        def find(known, options):
            lights = giving(good)(known, options)
            if "broken" not in known:
                broken = Fake("broken")
                broken.fail = OSError(5, "no")
                opened.append((time.monotonic(), broken))
                lights.append(broken)
            return lights
        hub = Hub(backends={"failing": find})
        wait(lambda: len(hub.devices) == 2)
        draw(hub, 8.5, None, 31)
        gaps = [b[0] - a[0] for a, b in zip(opened, opened[1:])]
        rate = min(rates([good], 6))
        hub.close()
        check("failing", len(gaps) == 2 and gaps[0] < .5 and gaps[1] >= 6 and rate >= 28 and all(light.released == 1 for _, light in opened),
              f"opened again after {', '.join(f'{gap:.1f}' for gap in gaps)} s; the other had {rate:.1f} frames/s")

    def unplug():
        plugged, one, two = [True], Fake("u1"), Fake("u2")
        hub = Hub(backends={"unplug": lambda known, options: giving(*([one, two] if plugged[0] else [two]))(known, options)})
        wait(lambda: len(hub.devices) == 2)
        draw(hub, .5)
        plugged[0], one.fail = False, OSError(19, "No such device")
        draw(hub, 1)
        gone, one.fail, plugged[0], start = [d.id for d in hub.devices] == ["u2"], None, True, time.monotonic()
        back = wait(lambda: draw(hub, .05) and one.ends[-1] > start, 4)
        check("unplug", gone and back, f"drawn again after {one.ends[-1] - start:.1f} s")
        hub.close()

    def twice():
        best, other = Fake("1532:0099", name="Basilisk V3"), Fake("1532:0099", name="Razer Basilisk V3")
        named, pair = Fake("openrgb:razer-basilisk-v3", name="Razer Basilisk V3"), [Fake("1:1", name="Twin"), Fake("1:1#2", name="Twin")]

        def late(known, options):
            if not known:
                time.sleep(1)
            return giving(best)(known, options)
        hub = Hub(backends={"a": late, "b": giving(other, *pair), "c": giving(named)})
        wait(lambda: all(event.is_set() for event in hub.looked.values()))
        draw(hub, .3)
        by = {id: light["by"] for id, light in hub.lights().items()}
        check("twice", by == {"1532:0099": "a", "1:1": "b", "1:1#2": "b"} and not other.ends and not named.ends and named.released == 1
              and "openrgb:razer-basilisk-v3" in hub._known("c"), f"{by}")
        hub.close()

    def finder():
        stuck, good = threading.Event(), Fake("f")

        def nonsense(known, options):
            raise ZeroDivisionError("nonsense")
        hub = Hub(backends={"stuck": lambda *_: stuck.wait(30) and [], "nonsense": nonsense, "good": giving(good)})
        start = time.monotonic()
        lit = wait(lambda: hub.devices, 7)
        check("finder", lit and hub.status() == (True, "Light f", None), f"lit after {time.monotonic() - start:.1f} s, {hub.status()}")
        stuck.set()
        hub.close()

    def forms():
        wrong = []
        for kind in shapes.BODIES:
            for size in ((1, 1), (1, 20), (6, 22), (9, 7), (4, 5)):
                device = shapes.matrix("x", "x", kind, *size)
                places = [(led.row, led.column) for led in device.leds]
                if (len(set(places)) != len(places) or not all(r < size[0] and c < size[1] for r, c in places) or not places
                        or not all(0 <= x <= device.width and 0 <= y <= device.height for led in device.leds for x, y in led.points)):
                    wrong.append((kind, size))
        h = next(led.points[0] for led in shapes.matrix("x", "x", "keyboard", 6, 22).leds if (led.row, led.column) == (3, 7))
        check("shapes", not wrong and h[0] < 220, wrong or f"{len(shapes.BODIES) * 5} shapes, H of a generic keyboard {h[0]:.0f} mm from the left")

    def patient():
        class Slow(Fake):
            closing = 5

            def release(self):
                time.sleep(3)
                super().release()
        light = Slow("p")
        hub = Hub(backends={"patient": giving(light)})
        wait(lambda: hub.devices)
        start = time.monotonic()
        hub.close()
        took = time.monotonic() - start
        check("patient", light.released == 1 and 3 <= took <= 3.5, f"released {light.released}, closed in {took:.1f} s")

    def handback():
        opened = []

        class Slow(Fake):
            def release(self):
                time.sleep(.5)
                self.released = time.monotonic()

        def find(known, options):
            if "h" in known:
                return []
            opened.append((time.monotonic(), Slow("h")))
            return [opened[-1][1]]
        hub = Hub(backends={"handback": find})
        for count in (1, 2):
            wait(lambda: len(opened) == count and hub.devices)
            opened[-1][1].fail = OSError(5, "no")
            draw(hub, .2)
        first, second = opened[0][1], opened[1]
        hub.close()
        check("handback", len(opened) == 2 and first.released and second[0] >= first.released and second[1].released,
              f"opened again {second[0] - first.released:.2f} s after it was handed back")

    parts = [threading.Thread(target=part) for part in (patient, handback, apart, failing, unplug, twice, finder, forms)]
    for part in parts:
        part.start()
    for part in parts:
        part.join()
    ten()
    skew()
    check("private", "PRIVATE77" not in log.getvalue() and "Found " in log.getvalue(), f"{len(log.getvalue().splitlines())} log lines")


def moving():
    from v4.devices import wear as worn
    worn.STILL = .5
    lights = {id: Fake(id) for id in ("1234:0001", "1234:0001#2", "1234:0002", "1234:0003")}
    one, two, kept, free = lights.values()
    for light, keeps in (one, "unknown"), (two, "unknown"), (kept, True), (free, False):
        light.belongs({"keeps": keeps, "power": "maker"})
    hub = Hub(backends={"made up": giving(*lights.values())})
    wait(lambda: len(hub.devices) == 4)

    def paint(seconds, color=None):
        before, end, n = [len(light.frames) for light in lights.values()], time.monotonic() + seconds, 0
        while time.monotonic() < end:
            n += 1
            hub.draw({id: bytes(color or (n % 250, 9, 9)) * 184 for id in lights})
            time.sleep(1 / 31)
        return [len(light.frames) - count for light, count in zip(lights.values(), before)]
    got, told = paint(2), [light["state"] for light in hub.lights().values()]
    check("careful", got[:3] == [0, 0, 0] and got[3] > 20 and told == ["Follows in 1 s"] * 3 + ["Lit"] and [light["steady"] for light in hub.lights().values()] == [True] * 3 + [False], (got, told))
    took = hub.adopt({"moving": {"on": ["1234:0001#2", "1234:0002", 5]}})
    got = paint(2)
    told = [light["state"] for light in hub.lights().values()]
    check("allowed", took and got[0] == got[2] == 0 and got[1] > 20 and told[1] == "Lit" != told[0] and not any(light.released for light in lights.values()), (took, got))
    took = [hub.adopt({"moving": said}) for said in ({}, {"on": "1234:0001"}, "x", None)]
    paint(.1)
    got, still = paint(2), paint(2, (1, 2, 3))
    check("back", all(took) and got[:3] == [0, 0, 0] and still[:3] == [1, 1, 1] and len(worn.changes("changes-1234-0001#2.json")) == 1, (took, got, still))
    hub.close()
    check("handed back", [len(worn.changes(f"changes-{id.replace(':', '-')}.json")) for id in lights] == [2, 2, 2, 0], "the hand-back counts too")


def wear():
    import errno
    from types import SimpleNamespace
    from v4.devices import hub as hubs
    from v4.devices import wear as worn
    from v4.devices.backends import hid
    FAST, HOUR, epoch = 20000, 3600, time.time()
    clock = SimpleNamespace(monotonic=lambda: time.monotonic() * FAST, time=lambda: epoch + time.monotonic() * FAST, sleep=lambda seconds: time.sleep(max(0, seconds) / FAST),
                            strftime=time.strftime, localtime=time.localtime)
    hubs.time = hid.time = worn.time = clock
    hubs.LOOK = .002  # real seconds, 40 s on that clock

    class Stub:
        """A driver as hid.load() returns it. `sent`: when a color or a hand-back went out."""
        def __init__(self, answer):
            self.answer, self.sent, self.shown = answer, [], None
            for name, value in (("hl_open", 1), ("hl_lights", 1), ("hl_place", -errno.EOPNOTSUPP), ("hl_version", 0), ("hl_close", 0)):
                setattr(self, name, lambda *_, value=value: value)

        def hl_frame(self, _, rgb, length):
            if rgb == self.shown:
                return 0  # as in hid_light.h
            self.shown = None if self.answer else rgb
            return self.send()

        def hl_release(self, _):
            self.shown = None
            return self.send()

        def send(self):
            self.sent.append(clock.time())
            time.sleep(.0001)
            return self.answer
    stubs = {f"feed:000{i}": Stub(answer) for i, answer in enumerate((-errno.ETIMEDOUT, -errno.ETIMEDOUT, 0, 0))}
    ids, opening = list(stubs), threading.local()
    hid.load = lambda name: stubs[opening.id]

    def find(id):
        def look(known, options):
            opening.id = id
            return [] if id in known else [hid.HidLight(id, {"family": "via", "name": "Keyboard", "kind": "keyboard", "proof": "written"}, "", "")]
        return look

    def run(id, hours, change=None, color=lambda n: b"\x10\x20\x30"):
        """Light it for some hours. With `change`, the lights go off and on again so many hours after another."""
        hub, begin, n, told = Hub(backends={f"wear {id}": find(id)}), clock.monotonic(), 0, set()
        while (now := clock.monotonic() - begin) < hours * HOUR:
            if change and now > (n + 1) * change * HOUR:
                n += 1
                hub.close()
                hub = Hub(backends={f"wear {id}": find(id)})
            hub.draw({id: color(int(now // (HOUR / 6)))})
            told |= {re.sub(r"\d+ (s|minutes)$", "", light["state"]) for light in hub.lights().values()} | {hub.status()[1]}
            time.sleep(.0002)
        hub.close()
        return told

    def most(sent):
        late = .03 * FAST  # a color goes out 5 to 16 real ms after it was counted, as the file is written first
        return max((bisect.bisect_left(sent, at + 24 * HOUR - late) - i for i, at in enumerate(sent)), default=0)
    said, parts = {}, []
    for id, arguments in zip(ids, ((24,), (48, 1 / 6), (48, None, lambda n: bytes((n % 2 * 100, 50, 50))))):
        parts.append(threading.Thread(target=lambda id=id, arguments=arguments: said.update({id: run(id, *arguments)})))
        parts[-1].start()
    for part in parts:
        part.join()
    sent = {id: stub.sent for id, stub in stubs.items()}
    told = [text for text in said[ids[0]] if "3 times" in text]
    check("tries", 2 <= len(sent[ids[0]]) <= 6 and len(told) == 2 and all("off and on" in text for text in told), f"{len(sent[ids[0]])} in a day; {told}")
    check("a day", 20 < most(sent[ids[1]]) <= 40, f"at most {most(sent[ids[1]])} in 24 h, {len(sent[ids[1]])} in 48 h")
    check("profiles", 20 < most(sent[ids[2]]) <= 40 and any("used up" in text for text in said[ids[2]]), f"at most {most(sent[ids[2]])} in 24 h; {sorted(said[ids[2]])}")
    for _ in range(50):
        hub = Hub(backends={"untouched": find(ids[3])})
        wait(lambda: hub.devices)
        hub.close()
    check("untouched", not stubs[ids[3]].sent, f"{len(stubs[ids[3]].sent)} sent")

    from v4.core import secrets
    day, got = worn.DAY, {}
    for name, text in {"none": None, "cut": '{"changes": [17', "empty": "", "no list": '{"changes": 5}', "odd": '{"changes": [1, "x", null, 999990.0]}', "future": '{"changes": [2000000.0, 3000000.0]}'}.items():
        if text is not None:
            (secrets.folder() / "changes-t.json").write_text(text)
        got[name] = [len(worn.changes("changes-t.json", now=at)) for at in (1e6, 1e6 + day - 1, 1e6 + day + 1)]
        (secrets.folder() / "changes-t.json").unlink(missing_ok=True)
    full = [worn.MOST, worn.MOST, 0]
    check("no count", got == {"none": [0, 0, 0], "cut": full, "empty": full, "no list": full, "odd": full, "future": [2, 2, 0]}, got)


def section(name):
    logging.basicConfig(level=logging.DEBUG, stream=log)
    base.TMP = Path(tempfile.mkdtemp(prefix=f"v4outputs-{name}-"))
    base.APP = base.TMP / "app"
    (base.TMP / "rt").mkdir(mode=0o700)
    os.environ.pop("DISPLAY", None)
    os.environ.update(XDG_CONFIG_HOME=str(base.TMP / "cfg"), XDG_SESSION_TYPE="x11", PULSE_SERVER="unix:/nonexistent", XDG_RUNTIME_DIR=str(base.TMP / "rt"), V4_HIDRAW=str(base.TMP / "hid"), XDG_CACHE_HOME=str(base.TMP / "cache"))
    from v4.core import ipc
    if ipc.RUNTIME != base.TMP / "rt/v4-lighting":  # something imported it before the line above, and it is the folder of the app in use
        sys.exit(f"FAIL  this check would write to {ipc.RUNTIME}")
    try:
        globals()[name]()
    finally:
        for process in base.processes:
            process.kill()
            process.wait()
        for folder in (base.TMP / "dev").glob("*"):
            folder.chmod(0o700)
        shutil.rmtree(base.TMP)
    if name != "hub" and "PRIVATE77" in log.getvalue():
        check("private", False, "a serial number was logged")
    sys.stdout.flush()
    os._exit(not base.results or not all(base.results))  # some simulated lights hang on purpose


if __name__ == "__main__":
    if os.environ.get("V4_PRIVATE_BUS"):  # never without it: the bus of the user has the service that drives the real devices
        section(sys.argv[1])
    if not (base.SRC / "pylib/openrazer/_fake_driver").is_dir():
        sys.exit("Set OPENRAZER_SRC to an OpenRazer source checkout.")
    os.environ["PYTHONPATH"] = os.pathsep.join([str(base.SRC / "pylib"), str(base.SRC / "daemon"), os.environ.get("PYTHONPATH", "")])
    base.SECTIONS = tuple(sys.argv[1:]) or SECTIONS
    sys.exit(base.main(__file__, "Outputs check"))
