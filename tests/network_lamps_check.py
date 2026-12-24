#!/usr/bin/env python3
"""Checks the drivers of lamps that get one color per second, on simulated ones:  python3 tests/network_lamps_check.py [part ...]

The lamps are those of support/fake_lamps_net.py, which was written from the sources by someone who had not seen the drivers. All runs in a
network namespace of its own ("unshare -rn"), with one made-up network card, so no packet can leave this computer and nothing is asked
that is really there. The app's own search, store and light code run as they are; the user's settings are not touched.

Pass criteria, for every kind of lamp:
  - Search finds it, and nothing but the question of the search reaches a lamp that was not added
  - a lamp shows the color of the picture, by the source's own words for each number, and says that no message was wrong for it
  - in 10 s of a moving picture it gets at most 11 colors, and none in 4 s of a picture that stands still
  - at the end it shows what it showed before, also if the app was killed meanwhile
  - it is lost when it stops answering and comes back by itself; another lamp at its address gets no color
  - no id, log line or list of lights for the window gives away an address; a key is only in the private file
  - whatever comes back from the network, only the errors that light.py expects are raised
WiZ: firmware 1.39.1 gets nothing but questions and is refused with words, also when it comes later; a light that wants a key gets no color
without one, and the words name the key; the signature is the one that the source's own test expects.
Magic Home: every color begins with 41 and none with 31, which stores it; each model gets its own form, and models without one are refused.
BanlanX SP63xE and SP64xE: one color, after it stood still for a minute, and five after the last change; 40 changes a day at most, also after
a new start. All Bluetooth lights are behind a simulated BlueZ that refuses what the real one refuses: a second search of the same program.
ELK-BLEDOM and relatives: found although they send no number of a maker; each model gets its own bytes and nothing but on and colors; one that
lacks the characteristic gets nothing.
"""
import colorsys
import io
import json
import logging
import os
import random
import re
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("V4_ALONE") != "yes":
    os.environ["V4_ALONE"] = "yes"
    os.execvp("unshare", ["unshare", "-rn", sys.executable, *sys.argv])
sys.path[:0] = [str(ROOT), str(ROOT / "tests/support")]
folder = tempfile.TemporaryDirectory()
os.environ.update(XDG_CONFIG_HOME=folder.name + "/config", XDG_RUNTIME_DIR=folder.name)
os.makedirs(folder.name + "/config")

import fake_lamps_net as fake  # noqa: E402
from v4.devices import network  # noqa: E402
from v4.devices.network import light as light_module, bluetooth, elk, magichome, manage, net, sp6xx, store, wiz  # noqa: E402

HERE, EVERYBODY = "10.213.78.{}".format, "10.213.78.255"
KEY = "00112233445566778899aabbccddeeff"
LOOK = {"pattern": "", "colors": (), "seconds": 6., "level": 1.}
COLORS = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 128, 0), (128, 0, 255), (90, 0, 0), (0, 30, 0), (255, 255, 255), (128, 128, 128),
          (255, 128, 128), (40, 40, 60)]
log, results = io.StringIO(), []


def alone():
    """A made-up network card. Stops if this is not a namespace of its own."""
    if [name for _, name in socket.if_nameindex()] not in (["lo"], ["lo", "v4a"]):
        sys.exit("Lamps check: FAIL, this is not a network of its own")
    for line in ("link set lo up", "link add v4a type dummy", "addr add 10.213.78.1/24 brd + dev v4a", "link set v4a up",
                 *(f"addr add {HERE(n)}/24 dev v4a" for n in range(2, 8))):
        subprocess.run(["ip", *line.split()], check=True)


def check(what, good, detail=""):
    results.append(bool(good))
    print(f"  {'ok  ' if good else 'FAIL'} {what}" + (f": {detail}" if detail != "" and not good else ""), flush=True)


def says(what, words, work, *arguments, **more):
    """The problem that the user would read."""
    try:
        check(what, False, f"no refusal but {work(*arguments, **more)}")
    except ValueError as error:
        check(what, words in str(error), error)


def make(number):
    lamp = network.make(next(entry for entry in store.lights() if entry["id"] == number))
    lamp.look = LOOK
    return lamp


def paint(lamp, seconds, picture):
    """The hub's part: a frame from picture(seconds) 30 times a second."""
    begin = time.monotonic()
    while (now := time.monotonic() - begin) < seconds:
        lamp.draw(bytes(picture(now)))
        time.sleep(1 / lamp.fps)


def until(lamp, color, good, seconds=4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        lamp.draw(bytes(color))
        if good():
            return True
        time.sleep(1 / lamp.fps)
    return False


def linear(color):
    return [v / 255 / 12.92 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4 for v in color]


def near(one, two, most):
    """Whether two lights are equal, as part of the brightest color. A dark one must be as right as a
    bright one, up to half a step of a byte."""
    return max(abs(a - b) for a, b in zip(one, two)) <= most * max(two) + .5 / 255


def rainbow(seconds):
    return [round(255 * v) for v in colorsys.hsv_to_rgb(seconds / 3 % 1, 1, 1)]


def look_for(family, serials):
    """Search, and that nobody got more than its question."""
    found = [item for item in manage.search()["found"] if item["family"] == family]
    check("search finds each once, none is added", len(found) == len(serials) and not any(item["added"] for item in found), found)
    return found


def private(entries, *secret):
    """What the window, the log and the ids say must not have any of `secret`, whatever way it is written."""
    said = json.dumps([entry["id"] for entry in entries]) + log.getvalue()
    leaks = [word for word in secret if word.lower() in said.lower()]
    check("ids and log give nothing away", not leaks and all(entry["id"] for entry in entries), leaks)


def life(number, lamp, before, colors, stand, private_words, most=.03):
    """What every lamp must do. `stand()` is what it shows in comparable form, `colors()` the number of colors it got."""
    light = make(number)
    for color in COLORS:
        check(f"shows {color}", until(light, color, lambda: near(stand(), linear(color), most)), (stand(), linear(color)))
    check("lit", light.state == "Lit" and light.online, light.state)
    until(light, (0, 0, 0), lambda: lamp.shown() == fake.BLACK)
    check("black is dark", lamp.shown() == fake.BLACK, lamp.shown())
    start = colors()
    paint(light, 10, rainbow)
    check("a moving picture: 9 to 11 colors in 10 s", 9 <= colors() - start <= 11, colors() - start)
    paint(light, 1.5, lambda t: (200, 100, 0))
    start = colors()
    paint(light, 4, lambda t: (200, 100, 0))
    check("a picture that stands still: none in 4 s", colors() == start, colors() - start)
    light.shut()  # killed: nothing is given back
    light = make(number)
    until(light, (0, 0, 255), lambda: near(stand(), (0, 0, 1), most))
    lamp.silent = True
    check("lost when it doesn't answer", until(light, (9, 9, 9), lambda: not light.online, 40), light.state)
    check("the user reads why", light.state == "Off or unreachable", light.state)
    lamp.silent = False
    check("comes back by itself", until(light, (0, 255, 0), lambda: light.online and near(stand(), (0, 1, 0), most), 12), light.state)
    light.release()
    time.sleep(.2)
    check("shows again what it showed before the kill", before(), getattr(lamp, "pilot", None) or lamp.state)
    check("no message was wrong", not lamp.wrong, lamp.wrong[:3])
    private(store.lights(), *private_words)


def garbage(what, port, kind, work, good):
    """Answers that are cut, mixed up or endless. `good` are right ones to start from."""
    random.seed(4)
    turn, running = [0], [True]

    def spoil():
        data = bytearray(random.choice(good))
        for _ in range(random.randrange(4)):
            data[random.randrange(len(data))] = random.randrange(256)
        return bytes(random.choice((data, data[:random.randrange(len(data))], b"[" * 3000, b"{}", b"\0", data * 3, os.urandom(40),
                                    b'{"method":"getSystemConfig","result":{"mac":5,"moduleName":[],"fwVersion":{}}}')))
    with socket.socket(socket.AF_INET, kind) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HERE(7), port))
        server.settimeout(.2)

        def serve():
            while running[0]:
                try:
                    if kind == socket.SOCK_DGRAM:
                        server.sendto(spoil(), server.recvfrom(2048)[1])
                    else:
                        server.listen()
                        peer, _ = server.accept()
                        with peer:
                            peer.settimeout(.2)
                            peer.recv(100)
                            peer.sendall(spoil())
                except OSError:
                    pass
        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        wrong, end = [], time.monotonic() + 5
        while time.monotonic() < end:
            turn[0] += 1
            try:
                work(HERE(7))
            except net.TROUBLE:
                pass
            except Exception as error:  # what the hub would not expect
                wrong.append(repr(error))
        running[0] = False
        thread.join()
    check(f"{what}: {turn[0]} damaged answers", not wrong and turn[0] > 9, (turn[0], wrong[:2]))


def part_wiz():
    def colors():
        return sum(method == "setPilot" for _, method, _ in lamp.heard)

    def stand():  # rgbcw.py: 128 of the white light goes with full colors
        now = lamp.pilot
        if not now.get("state"):
            return fake.BLACK
        return [(now.get(name, 0) / 255 + now.get("w", 0) / 128) * now["dimming"] / 100 for name in "rgb"]
    lamp = fake.Wiz(HERE(2), EVERYBODY, state={"state": True, "sceneId": 12, "speed": 80, "dimming": 47})
    white = fake.Wiz(HERE(3), EVERYBODY, module="ESP14_SHTW1C_01")
    stuck = fake.Wiz(HERE(4), EVERYBODY, firmware="1.39.1")
    signed = fake.Wiz(HERE(5), EVERYBODY, firmware="1.38.0", key=KEY)
    lamps = lamp, white, stuck, signed
    look_for("wiz", lamps)
    check("a search asks one thing", all({method for _, method, _ in one.heard} == {"registration"} for one in lamps))
    says("a white lamp is not added", "no colors", manage.add, "wiz", HERE(3))
    says("firmware 1.39.1 is refused with words", "1.39.1", manage.add, "wiz", HERE(4))
    check("and gets only questions", not stuck.wrong and {method for _, method, _ in stuck.heard} == {"registration", "getSystemConfig"}, stuck.heard)
    says("no key: the words name it", "udp_signing_key", manage.add, "wiz", HERE(5))
    says("a key that is none", "32 characters", manage.add, "wiz", HERE(5), token="hello")
    says("a wrong key", "does not accept the key", manage.add, "wiz", HERE(5), token=KEY[::-1])
    check("a wrong key is not kept", not store.doors(), len(store.doors()))
    signed.wrong.clear()
    with_key = manage.add("wiz", HERE(5), token=KEY)["added"]
    light = make(with_key)
    check("signed, it is lit", until(light, (0, 255, 0), lambda: near(signed.shown(), (0, 1, 0), .01)), light.state)
    manage.add("wiz", HERE(5))
    check("added again it needs no key", len(store.lights()) == 1 and store.key(store.lights()[0]["door"])["key"] == KEY)
    signed.now = lambda: time.time() + 300
    check("a wrong clock is told", until(light, (255, 0, 0), lambda: "clock" in light.state), light.state)
    signed.now = time.time
    light.shut()
    check("signed as in the source's test", not signed.wrong[1:] and signed.pilot["state"], signed.wrong)
    keys = Path(folder.name + "/config").rglob("*")
    places = [path.name for path in keys if path.is_file() and KEY in path.read_text()]
    check("the key is in the private file only", places == [store.KEYS], places)
    check("which only the user can read", stat.S_IMODE(next(Path(folder.name).rglob(store.KEYS)).stat().st_mode) == 0o600)
    private(store.lights(), KEY, signed.mac)
    manage.remove(with_key)
    check("removed with its key", not store.doors())

    number = manage.add("wiz", HERE(2))["added"]
    check("not lit by being added", not colors())
    life(number, lamp, lambda: {**lamp.pilot, "rssi": 0} == {"mac": lamp.mac, "rssi": 0, "src": "udp", "state": True, "sceneId": 12, "speed": 80,
                                                             "dimming": 47}, colors, stand, (lamp.mac, HERE(2)))
    for name, state in (("a white", {"state": True, "temp": 2700, "dimming": 30}), ("off", {"state": False}),
                        ("a color", {"state": True, "r": 9, "g": 200, "b": 30, "c": 0, "w": 7, "dimming": 64})):
        lamp.pilot = {"mac": lamp.mac, "sceneId": 0, **state}
        light = make(number)
        until(light, (0, 0, 255), lambda: near(stand(), (0, 0, 1), .01))
        light.release()
        time.sleep(.1)
        check(f"gives back {name}", {name: lamp.pilot.get(name) for name in state} == state, lamp.pilot)
    light = make(number)
    until(light, (0, 0, 255), lambda: near(stand(), (0, 0, 1), .01))
    lamp.firmware, light.online = "1.39.1", False
    start = colors()
    check("1.39.1 that comes later is refused", until(light, (255, 0, 0), lambda: "1.39.1" in light.state), light.state)
    check("and gets no color", colors() == start)
    lamp.firmware, lamp.mac, light.retry = "1.25.0", "a8bb50000000", 0
    check("another lamp at the address", until(light, (255, 0, 0), lambda: "Another light" in light.state), light.state)
    check("gets no color", colors() == start)
    for one in lamps:
        one.stop()
    good = [json.dumps({"method": "getSystemConfig", "result": {"mac": "a8bb50000001", "moduleName": "ESP01_SHRGB_03", "fwVersion": "1.2"}}).encode()]
    garbage("WiZ", wiz.PORT, socket.SOCK_DGRAM, lambda address: wiz.lights(address, wiz.PORT), good)


def magic(model=0x33, version=9, **state):
    return fake.MagicHome(HERE(2), EVERYBODY, model, version, state)


def part_magichome():
    def colors():
        return sum(data[:1] in (b"\x31", b"\x41") for _, data in lamp.heard)
    lamp, other = magic(red=9, green=200, blue=30), fake.MagicHome(HERE(3), EVERYBODY, 0xA3, 1)
    look_for("magichome", (lamp, other))
    check("a search asks one thing", {data for _, data in lamp.heard + other.heard} == {magichome.ASK})
    says("a model for LEDs one by one is not added", "A3", manage.add, "magichome", HERE(3))
    check("and gets only questions", {data for _, data in other.heard} == {magichome.ASK, b"\x81\x8a\x8b\x96"}, other.heard)
    number = manage.add("magichome", HERE(2))["added"]
    mac = store.lights()[0]["serial"]
    check("not lit by being added", not colors())
    check("a strip, as wide as the user says", manage.adjust(number, length=1200)["lights"][0]["kind"] == "strip")
    life(number, lamp, lambda: lamp.state["power"] and [lamp.state[name] for name in ("red", "green", "blue")] == [9, 200, 30], colors,
         lamp.shown, (mac, HERE(2)), most=.01)
    check("the red of the source's form", bytes.fromhex("41ff000000000f4f") in [data for _, data in lamp.heard])
    check("nothing was stored", not lamp.stored)
    lamp.stop()
    other.stop()


def part_models():
    """Every model of Magic Home in the versions where the source tells it apart, and what each can show."""
    for model, versions in {0x04: (5, 6), 0x06: (0, 1, 2), 0x07: (0, 2), 0x08: (0, 1, 2), 0x0E: (6, 7, 9), 0x1E: (6, 9), 0x25: (2,), 0x33: (3, 6, 9, 10),
                            0x35: (5, 7, 9), 0x44: (5, 9), 0x54: (1,)}.items():
        for version in versions:
            mode, whites = {0x25: 3, 0x06: 0x14}.get(model, 0x17), {"warm": 77, "color_mode": 0x0F}
            states = [("a white", {**whites, "power": True}), ("its own effect", {"pattern": 0x2A, "speed": 5, "power": True}),
                      ("off", {"power": False, "red": 5, "blue": 9, "color_mode": 0xF0})]
            if model in (0x08, 0x33):  # these have no white light
                states.pop(0)
            for name, state in states:
                lamp = magic(model, version, mode=mode, **state)
                light = make(manage.add("magichome", HERE(2))["added"])
                good = until(light, (255, 128, 0), lambda: near(lamp.shown(), linear((255, 128, 0)), .01))
                light.release()
                time.sleep(.1)
                back = {name: lamp.state[name] for name in state if name != "color_mode"} == {k: v for k, v in state.items() if k != "color_mode"}
                check(f"model {model:02X} version {version}: lit, gives back {name}", good and back and not lamp.wrong and not lamp.stored,
                      (good, light.state, state, lamp.state, lamp.wrong[:2]))
                manage.remove(light.entry["id"])
                lamp.stop()
    for model, version, mode in (0x35, 10, 0x17), (0x25, 2, 1), (0x21, 2, 1), (0x97, 1, 1), (0x45, 4, 1), (0xA1, 1, 1), (0x03, 1, 1), (0xB6, 1, 1):
        lamp = magic(model, version, mode=mode)
        try:
            manage.add("magichome", HERE(2))
            check(f"model {model:02X} is refused", False)
        except (ValueError, OSError) as error:
            check(f"model {model:02X} is refused with questions only", {data[:1] for _, data in lamp.heard} <= {b"H", b"\x81"}, (error, lamp.heard))
        lamp.stop()
    lamp = magic()
    light = make(manage.add("magichome", HERE(2))["added"])
    until(light, (255, 0, 0), lambda: near(lamp.shown(), (1, 0, 0), .01))
    begin, lamp._color, lamp.state["red"] = dict(lamp.state), lambda m: ({}, None), 0  # a lamp that ignores 41
    light.shut()
    light.online = False
    check("one that ignores the form is told", until(light, (0, 0, 255), lambda: "not stored" in light.state, 8), (light.state, begin))
    lamp._address = "10.213.77.1"
    light.shut()
    light.online, light.retry = False, 0
    check("another lamp at the address", until(light, (255, 0, 0), lambda: "Another light" in light.state), light.state)
    lamp.stop()
    garbage("the search", magichome.ASK_PORT, socket.SOCK_DGRAM, magichome._who, [b"10.213.78.7,B4E842000001,AK001-ZJ2145"])
    good = bytes.fromhex("81330061210a0119500004000000")
    good = [bytes((*good[:2], 0x23, *good[3:13], sum((*good[:2], 0x23, *good[3:13])) & 255))]
    garbage("the state", magichome.PORT, socket.SOCK_STREAM, lambda address: magichome.Lamp(address, magichome.PORT).close(), good)


class Bluez:
    """BlueZ for bluetooth.py: devices are [address, name, data of the maker or None, simulated light]."""
    def __init__(self, *devices):
        self.devices, self.searching, self.calls, self.heard, self.open, self.fail = devices, False, [], False, {}, False
        bluetooth._call = self.call

    def call(self, path, interface, method, values="()", timeout=5., want_fd=False):
        self.calls.append(method)
        if method == "GetManagedObjects":
            found = {"/org/bluez/hci0": {bluetooth.ADAPTER: {"Powered": True}}}
            for i, (address, name, data, lamp) in enumerate(self.devices):
                about = {"Address": address, "Name": name, "Connected": i in self.open, "ServicesResolved": i in self.open}
                if self.heard and not self.fail:  # it keeps the maker's data of what it once heard, but the strength only while it listens
                    about.update({} if data is None else {"ManufacturerData": {20563: data}}, **({"RSSI": -60} if self.searching else {}))
                found[f"/org/bluez/hci0/dev_{i:03}"] = {bluetooth.DEVICE: about}
                for n, uuid in enumerate(sorted(getattr(lamp, "characteristics", {"ffe1"}))):
                    handle = (getattr(lamp, "handle", None) or 40) + n
                    found[f"/org/bluez/hci0/dev_{i:03}/service0009/char{handle:04x}/{i:03}"] = {
                        bluetooth.CHARACTERISTIC: {"UUID": bluetooth.UUID.format(uuid), "Flags": []}}
            return [found]
        if self.fail:
            raise OSError("Bluetooth: Failed")
        if method == "StartDiscovery":
            if self.searching:
                raise OSError("Bluetooth: InProgress")
            self.searching = self.heard = True
        elif method == "StopDiscovery":
            self.searching = False
        elif method == "Connect":
            self.open[int(path[-3:])] = None
        elif method == "Disconnect":
            self.open.pop(int(path[-3:]), None)
        elif method == "AcquireNotify":
            self.open[int(path[-3:])], ours = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            return [ours.detach(), 512]
        elif method == "WriteValue":
            i = int(path[-3:])
            if i not in self.open:
                raise OSError("Bluetooth: NotConnected")
            lamp = self.devices[i][3]
            lamp.send(bytes(map(int, re.findall(r"byte (\d+)", values))), "request" in values)
            while (answer := lamp.receive(0)) is not None:
                if self.open[i]:
                    self.open[i].send(answer)
        return []


class Clock:
    """Hours in a moment, for lights that wait for minutes."""
    def __enter__(self):
        self.now, self.real = 5e8, (time.monotonic, time.time, time.sleep)
        time.monotonic = time.time = lambda: self.now
        time.sleep = lambda seconds: setattr(self, "now", self.now + max(0, seconds))

    def __exit__(self, *_):
        time.monotonic, time.time, time.sleep = self.real


def part_sp6xx():
    own = {"mode": 3, "effect": 5, "color_level": 77, "rgb": (9, 200, 30), "power": True, "speed": 3}
    strip, white = fake.Sp6xx(0x23, state=own), fake.Sp6xx(0x21)
    addresses = [f"AA:BB:CC:12:34:0{i}" for i in range(5)]
    bluez = Bluez([addresses[0], "SP634E", b"\x23\x10", strip], [addresses[1], "SP632E", b"\x21\x10", white], [addresses[2], "SP634E", b"\x23\x11", white],
                  [addresses[3], "SP548E", b"\x63\x10", white], [addresses[4], "Watch", None, white])
    found = manage.search()
    check("search: no trouble when all Bluetooth families listen at once", not found["problem"] and not bluez.searching
          and bluez.calls.count("StartDiscovery") == 1, (found["problem"], bluez.calls.count("StartDiscovery")))
    check("search finds one strip here and the other family's one", sorted(item["family"] for item in found["found"]) == ["banlanx", "sp6xx"], found["found"])
    with_radio, bluetooth._call = bluetooth._call, lambda *what, **how: [{}]
    check("a radio that is off is told once, not for each family", manage.search()["problem"] == "Bluetooth is off")
    bluetooth._call = with_radio
    check("no address in what is found", not any(address in json.dumps(found) for address in addresses))
    number = next(item["address"] for item in found["found"] if item["family"] == "sp6xx")
    colors = lambda: sum(data[1] in (0x50, 0x51, 0x52, 0x53) for _, data in strip.heard)  # noqa: E731
    before = {**strip.state}

    def run(light, seconds, color):
        """The moments, from now, when the strip got something that isn't a question."""
        begin, count = time.monotonic(), len(strip.heard)
        while time.monotonic() - begin < seconds:
            light.draw(bytes(color))
            time.sleep(1 / light.fps)
        return [round(at - begin) for at, data in strip.heard[count:] if data[1] != 2]
    with Clock():
        manage.add("sp6xx", number)
        check("not lit by being added", not colors() and strip.state == before)
        light = make(number)
        check("one color of the look", light.one_color and light.device.kind == "strip")
        check("the first color comes after a minute", run(light, 59, (255, 128, 0)) == [] and run(light, 4, (255, 128, 0)) != [])
        check("shows it", near(strip.shown(), linear((255, 128, 0)), .01), strip.shown())
        check("then nothing", run(light, 3600, (255, 128, 0)) == [])
        check("a look that changes each 50 s: nothing", not any(run(light, 50, (n, 0, 90)) for n in range(1, 40)))
        first = run(light, 200, (0, 0, 90))
        check("after an hour of rest a minute is enough", len(first) == 1 and 58 <= first[0] <= 62, first)
        second = run(light, 400, (90, 0, 0))
        check("the next one five minutes after it", len(second) == 1 and 298 <= 200 - first[0] + second[0] <= 302, (first, second))
        run(light, 5, (1, 90, 0))
        check("the wait is told", light.state == "Follows in 56 s", light.state)
        check("ready in time", run(light, 60, (1, 90, 0)) != [])
        run(light, 5, (90, 0, 0))
        check("a longer one too", light.state == "Follows in 5 minutes", light.state)
        check("a second look back within five minutes", run(light, 400, (90, 0, 0)) != [])
        run(light, 5, (1, 90, 0))
        run(light, 5, (90, 0, 0))
        check("and not told when the old look is back", light.state == "Lit", light.state)
        check("the pause between two messages", min(b - a for (a, _), (b, _) in zip(strip.heard[1:], strip.heard[2:])) > .39)
        count = len(strip.heard)
        light.tested = time.monotonic()
        run(light, 10, (90, 0, 0))
        got = [data for _, data in strip.heard[count:] if data[1] == 0x52]
        check("a test is one color and then the old one, at once", len(got) == 2 and near(strip.shown(), linear((90, 0, 0)), .02), got)
        light.shut()  # killed
        light = make(number)
        check("a new start: what it shows already is not sent again", run(light, 900, (90, 0, 0)) == [] and light.state == "Lit", light.state)
        most = sum(len(run(light, 301, (n + 1, n % 2, 0))) for n in range(60))
        check("at most 40 changes a day", 30 < most < 40 and len(light._changes()) == 40 and "used up" in light.state, (most, len(light._changes())))
        light.shut()
        light = make(number)
        check("also after a new start", run(light, 3600, (0, 90, 0)) == [], light.state)
        check("the next day it goes on", len(run(light, 90000, (0, 90, 0))) > 0, light.state)
        bluez.fail = True
        run(light, 60, (0, 90, 0))
        check("lost", light.state == "Off or unreachable" and not light.online, light.state)
        bluez.fail, bluez.open = False, {}
        check("back, and nothing is sent again", run(light, 400, (0, 90, 0)) == [] and light.online and light.state == "Lit", light.state)
        light.release()
        after = {key: strip.state[key] for key in own}
        check("shows its own effect again", after == own, after)
        count = colors()
        light = make(number)
        run(light, 30, (0, 0, 9))
        light.release()
        check("nothing is sent for half a minute of use", colors() == count)
        told = manage.test(number)
        count = [data[6:9] for _, data in strip.heard if data[1] == 0x52][-2:]
        check("a test without the service: green, then its own", near([v / 255 for v in count[0]], linear((0, 200, 0)), .01) and strip.state["mode"] == 3
              and {key: strip.state[key] for key in own} == own, (count, strip.state, told["tested"]))
        check("no message was wrong", not strip.wrong, strip.wrong[:3])
        private(store.lights(), *addresses)
        manage.remove(number)
        for model, (name, kinds) in sp6xx.MODELS.items():
            for kind in kinds:
                strip = fake.Sp6xx(model, type=kind, state={"mode": 1, "rgb": (1, 2, 3), "power": False})
                Bluez([f"AA:BB:CC:12:{model:02X}:{kind:02X}", name, bytes((model, 0x10)), strip])
                light = make(manage.add("sp6xx", sp6xx.nearby(3)[0]["address"])["added"])
                run(light, 400, (255, 128, 0))
                good = near(strip.shown(), linear((255, 128, 0)), .01)
                light.release()
                check(f"{name} with light {kind:02X}", good and not strip.wrong and strip.state["rgb"] == (1, 2, 3) and not strip.state["power"],
                      (light.state, strip.wrong[:2], strip.state))
                manage.remove(light.entry["id"])
        for kind in 0x81, 0x83, 0x82, 0x84, 0x8D, 0x33:
            strip = fake.Sp6xx(0x1F, type=kind)
            Bluez([addresses[0], "SP630E", b"\x1f\x10", strip])
            try:
                manage.add("sp6xx", sp6xx.nearby(3)[0]["address"])
                check(f"SP630E for light {kind:02X} without colors is refused", False)
            except ValueError as error:
                check(f"SP630E for light {kind:02X} without colors is refused", "without colors" in str(error) and len(strip.heard) == 1, error)
        random.seed(4)
        good, wrong = strip._answer(), []
        for _ in range(20000):
            data = bytearray(good)
            for _ in range(random.randrange(4)):
                data[random.randrange(len(data))] = random.randrange(256)
            try:
                sp6xx.state([bytes(data[:random.randrange(60)])] * random.choice((1, 1, 1, 2, 0)))
            except ValueError:
                pass
            except Exception as error:
                wrong.append(repr(error))
        check("20000 damaged answers", not wrong, wrong[:2])


def part_elk():
    lamp, address = fake.Elk("ELK-BLEDOM"), "AA:BB:CC:12:34:56"
    others = ["Watch", "MELK-OA10", "DMRRBA-007", "ELK-BTCW", "XSL-1", "LED LIGHT STRIP", "SP548E", ""]
    bluez = Bluez([address, "ELK-BLEDOM", None, lamp], *([f"AA:BB:CC:12:34:0{i}", name, None, lamp] for i, name in enumerate(others)))
    found = manage.search()
    check("search finds it without a maker's number, and nothing that speaks otherwise", [item["name"] for item in found["found"]] == ["ELK-BLEDOM"], found)
    check("no address in what is found, and nothing was sent", address not in json.dumps(found) and not lamp.heard and "Connect" not in bluez.calls)
    check("other lights don't see those without a number", bluetooth.seen(1) == [], bluetooth.seen(1))
    with Clock():
        number = manage.add("elk", found["found"][0]["address"])["added"]
        check("not lit by being added", not lamp.heard)
        light = make(number)
        for color in COLORS:
            check(f"shows {color}", until(light, color, lambda: near(lamp.shown(), linear(color), .01)), (lamp.shown(), linear(color)))
        until(light, (0, 0, 0), lambda: lamp.shown() == fake.BLACK)
        check("black is dark", lamp.shown() == fake.BLACK)
        check("on once", [data for _, data in lamp.heard].count(bytes.fromhex("7e0004f00001ff00ef")) == 1)
        check("the red of the source", bytes.fromhex("7e000503ff000000ef") in [data for _, data in lamp.heard])
        start = len(lamp.heard)
        paint(light, 10, rainbow)
        check("a moving picture: 9 to 11 colors in 10 s", 9 <= len(lamp.heard) - start <= 11, len(lamp.heard) - start)
        paint(light, 1.5, lambda t: (200, 100, 0))
        start = len(lamp.heard)
        paint(light, 60, lambda t: (200, 100, 0))
        check("a picture that stands still: none in a minute", len(lamp.heard) == start)
        bluez.open.clear()
        check("lost when the connection ends", until(light, (200, 100, 0), lambda: not light.online, 40), light.state)
        check("comes back by itself, on and with a color", until(light, (0, 255, 0), lambda: near(lamp.shown(), (0, 1, 0), .01), 12), light.state)
        start = len(lamp.heard)
        light.release()
        check("nothing is sent at the end", len(lamp.heard) == start and not bluez.open)
        check("no message was wrong, and it wasn't asked to notify", not lamp.wrong and "AcquireNotify" not in bluez.calls, lamp.wrong[:3])
        private(store.lights(), address)
        manage.remove(number)
        for (name, handle), (characteristic, *_) in elk.MODELS.items():
            for more in ("", "-1A2B") if name not in ("LEDBLE", "ELK-BLE") else ("",):
                lamp = fake.Elk(name + more, handle)
                Bluez([address, name + more, None if more else b"\x01", lamp])
                item, = elk.nearby(3)
                light = make(manage.add("elk", item["address"])["added"])
                good = until(light, (255, 128, 0), lambda: near(lamp.shown(), linear((255, 128, 0)), .01))
                light.release()
                check(f"{name + more}, characteristic {characteristic}, handle {handle}", good and not lamp.wrong and len(lamp.heard) == 2
                      and characteristic in lamp.characteristics, (light.state, lamp.wrong[:2], lamp.heard))
                manage.remove(light.entry["id"])
        lamp = fake.Elk("LEDBLE")
        lamp.characteristics = {"ffd9", "ffd5"}  # as those have it that led-ble knows
        bluez = Bluez([address, "LEDBLE-7F", None, lamp])
        says("a LEDBLE with the other protocol", "another language", manage.add, "elk", elk.nearby(3)[0]["address"])
        check("gets nothing and is let go", not lamp.heard and not bluez.open and not store.lights())


PARTS = {"wiz": part_wiz, "magichome": part_magichome, "models": part_models, "sp6xx": part_sp6xx, "elk": part_elk}
if __name__ == "__main__":
    alone()
    logging.basicConfig(stream=log, level=logging.DEBUG)
    light_module.LOOK, light_module.PATIENCE = 2, (1, 2)  # so that a lamp is missed within seconds
    fake.selfcheck()
    for name in sys.argv[1:] or PARTS:
        print(name)
        PARTS[name]()
        for entry in store.lights():
            manage.remove(entry["id"])
    print(f"Lamps check: {'PASS' if all(results) else 'FAIL'}, {sum(results)} of {len(results)}")
    sys.exit(not all(results))
