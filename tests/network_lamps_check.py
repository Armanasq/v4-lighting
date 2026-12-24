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
"""
import colorsys
import io
import json
import logging
import os
import random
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
from v4.devices.network import light as light_module, manage, net, store, wiz  # noqa: E402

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
    """Whether two lights are equal, as part of the brightest color. A dark one must be as right as a bright one."""
    return max(abs(a - b) for a, b in zip(one, two)) <= most * max(two) + .001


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


PARTS = {"wiz": part_wiz}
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
