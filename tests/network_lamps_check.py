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
WiZ also: a daily rhythm goes on, and a lamp that was off has its own color again when it is switched on, not our last one.
Bluetooth ("radio"): while one light gets its pictures or any is connecting, nothing listens for an absent one, unless the user searches;
that one is lit without listening while BlueZ still knows it from the search.
A test starts when the lamp is reached, shows each color, and leaves a lamp that can't get its own light back white, not dark.
Added again, a light keeps what the user set, and lights move with their bridge.
ELK-BLEDOM and relatives: found although they send no number of a maker; each model gets its own bytes and nothing but on and colors; one that
lacks the characteristic gets nothing.
What all families share ("shared"), each number written before its first run:
  - two colors are never closer than 0.98 s, counted at the lamp: also when it takes 3 s to connect, when its Light is made anew, and between
    the last color and the hand-back
  - a color that is not confirmed or that follows a lost connection goes out at most 8 times, with growing pauses, then once an hour with a new
    connection, and the user reads it;
    if the lamp says that it shows the color, it is not sent again at all
  - a lamp that someone else switches off, or on which a scene is chosen, gets nothing more within 2 s and the user reads why, also after a
    lost connection, until it is switched on there again or the lights are switched on here
  - what it showed before survives a reboot (an empty runtime folder), only the user can read it, and it is gone once the lamp has it back; if
    the lamp was changed since, that is what it gets back
  - its length is changed ten times in 2 s and then three times more, 5 s apart ("length"): it never shows its own light meanwhile or is dark, gets at
    most a color per second and a connection per 3 s. A strip whose changes are counted gets nothing for ten changes. Removed right after a
    change, or let go as the lights are switched off, a lamp has its own light back
  - Home Assistant and Hue ("bridges"), what their real programs in network_check.py can't be made to do: a light that is switched off while our
    call is under way is off again within 3 s and stays so; a late "off" of our own black, a late "on" before it, or "off" for a very dark color, stops nothing; a
    light reported off with the context of our own call, which is how Home Assistant writes a pressed wall switch, is left alone; after a new
    start of Home Assistant one that is off is lit, but not one that a user switched off; one lamp or area of Hue gets no more than 2
    questions in 10 s while it is lit
Yeelight, Kasa and Elgato (support/fake_lamps_tcp.py, also written without the drivers): colors as the sources describe them; at most 60 messages in any minute to a
Yeelight, and never set_default; nothing that a source does not send; a Kasa's place of the home is written nowhere; a white Elgato light gets only a brightness.
  - "keeps" unknown ("kept", numbers written before the first run): nothing during a minute of a moving picture, one color 5 s after it stands
    still, and one with one more connection; a test is only green; 39 changes a day and one for the hand-back, an effect of its own counts as one. Once
    its user lets it, 9 to 11 colors in 10 s, uncounted; and as at first when he takes that back
  - what spares the lights themselves ("safety"), each number written before its first run: a group of Home Assistant with a member that can only be
    switched is neither added nor lit, however deep that is; black in a picture is the least brightness, and "off" only after 10 s of it, 12 times a day
    and light at most, also after a new start, but at once (2.5 s) if the user switches it off; a light that is off is not lit for black; all groups
    together get one call a second, also at the end; DDP, E1.31 and Art-Net end with black, three times; the pause after errors grows until a
    connection has held; bulbs come with a word about closed lamps
  - a web answer that drips is given up within 2 x timeout + 0.5 s, also with "Connection: close"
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
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARTS = ("shared", "wiz", "magichome", "models", "sp6xx", "elk", "radio", "kept", "length", "words", "bridges", "yeelight", "kasa", "elgato", "safety")
if os.environ.get("V4_ALONE") != "yes":  # each part in a network of its own. Most of their time is waiting, so five at once don't disturb each other
    def part(name):
        done = subprocess.run(["unshare", "-rn", "--kill-child", sys.executable, __file__, name], env={**os.environ, "V4_ALONE": "yes"},
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(done.stdout, end="", flush=True)
        return done.returncode
    with ThreadPoolExecutor(5) as pool:
        bad = [name for name, code in zip(sys.argv[1:] or PARTS, pool.map(part, sys.argv[1:] or PARTS)) if code]
    print(f"Lamps check: {'FAIL in ' + ', '.join(bad) if bad else 'PASS'}")
    sys.exit(bool(bad))
sys.path[:0] = [str(ROOT), str(ROOT / "tests/support")]
folder = tempfile.TemporaryDirectory()
os.environ.update(XDG_CONFIG_HOME=folder.name + "/config", XDG_RUNTIME_DIR=folder.name)
os.makedirs(folder.name + "/config")

import fake_lamps_net as fake  # noqa: E402
import fake_lamps_tcp as fake_tcp  # noqa: E402
from v4.devices import hub, network, power, wear  # noqa: E402
from v4.devices.products import families  # noqa: E402
from v4.devices.network import light as light_module, bluetooth, elgato, elk, kasa, magichome, manage, net, sp6xx, store, wiz, yeelight  # noqa: E402

power.STRIP, power.PLUG = 100, 10 ** 6  # a supply that is large enough. What a smaller one does is in power_check.py

for one in "wiz", "elk":
    families()[one]["keeps"] = False  # as if the user had let each show moving pictures. "kept" has what they get before that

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


def make(number, moving=True):
    lamp = network.make(next(entry for entry in store.lights() if entry["id"] == number))
    lamp.look = LOOK
    lamp.careful(moving)  # as if the user lets it, where nobody knows whether it stores each color. "kept" is about the others
    return lamp


def changes(lamp):
    return len(wear.changes(lamp.worn.file))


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
    places = [path.name for path in keys if path.is_file() and KEY.encode() in path.read_bytes()]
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
    asleep = {"state": False, "temp": 2700, "dimming": 30}
    lamp.pilot = {"mac": lamp.mac, "sceneId": 0, **asleep}
    light = make(number)
    until(light, (0, 0, 255), lambda: near(stand(), (0, 0, 1), .01))
    light.release()
    check("off, and with its own white for when it is switched on", {key: lamp.pilot.get(key) for key in (*asleep, "b")} == {**asleep, "b": None}, lamp.pilot)
    rhythm, take = {"state": True, "sceneId": 14, "speed": 100, "dimming": 100, "schdPsetId": 9}, lamp._set

    def resumes(params):  # README.md L168 and L405: "on" and nothing else is the rhythm of the room
        if params != {"state": True}:
            lamp.pilot.pop("schdPsetId", None)
            return take(params)
        lamp.pilot = {"mac": lamp.mac, **rhythm}
    lamp._set, lamp.pilot = resumes, {"mac": lamp.mac, **rhythm}
    light = make(number)
    until(light, (0, 0, 255), lambda: near(stand(), (0, 0, 1), .01))
    light.release()
    check("gives back a daily rhythm", lamp.pilot == {"mac": lamp.mac, **rhythm}, lamp.pilot)
    lamp._set = take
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
    lamp = magic(pattern=0x41, red=9, green=200, blue=30)
    light = make(manage.add("magichome", HERE(2))["added"])
    until(light, (255, 0, 0), lambda: near(lamp.shown(), (1, 0, 0), .01))
    light.release()
    time.sleep(.1)
    check("41 is a static color too, and comes back", [lamp.state[key] for key in ("red", "green", "blue")] == [9, 200, 30], lamp.state)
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
    """Hours in a moment, for lights that wait for minutes. It goes on where the last one ended: light.py keeps when a light got its last color,
    and with a clock that went back, the same light in a later part waited for minutes."""
    ended = 5e8

    def __enter__(self):
        self.now, self.real = Clock.ended, (time.monotonic, time.time, time.sleep, time.clock_gettime)
        time.monotonic = time.time = lambda: self.now
        time.clock_gettime = lambda _: self.now
        time.sleep = lambda seconds: setattr(self, "now", self.now + max(0, seconds))

    def __exit__(self, *_):
        time.monotonic, time.time, time.sleep, time.clock_gettime = self.real
        Clock.ended = self.now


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
    check("a radio that is off is told once, not for each family", manage.search()["problem"] == str(bluetooth.Off()))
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
        light = make(number, moving=False)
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
        light = make(number, moving=False)
        check("a new start: what it shows already is not sent again", run(light, 900, (90, 0, 0)) == [] and light.state == "Lit", light.state)
        most = sum(len(run(light, 301, (n + 1, n % 2, 0))) for n in range(60))
        check("at most 40 changes a day, the last one for its own effect", 30 < most < 40 and changes(light) == 39 and "used up" in light.state, (most, changes(light)))
        light.shut()
        light = make(number, moving=False)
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
        light = make(number, moving=False)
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
        def slow(*what, **how):
            time.sleep(6 if what[2] == "Connect" else 0)
            return bluez.call(*what, **how)
        bluetooth._call, start = slow, len(lamp.heard)
        told = manage.test(number)
        got = [data[4:7] for _, data in lamp.heard[start:] if data[2] == 5]
        want = [bytes(color).translate(light_module.LINEAR) for color in ((200, 0, 0), (0, 200, 0), (0, 0, 200), (200, 200, 200))]
        check("a test after a slow connection: red, green, blue, and white that stays, as nobody can give its own light back", got == want, (got, told["tested"]))
        check("the window says so", "white after a test" in told["families"]["elk"]["warning"] and "by its name only" in told["families"]["elk"]["warning"])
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


def part_kept():
    families()["elk"]["keeps"] = "unknown"  # as the product list says it where nobody has data
    lamp = fake.Elk("ELK-BLEDOM")
    Bluez(["AA:BB:CC:12:34:56", "ELK-BLEDOM", None, lamp])
    colors = lambda: [data[4:7] for _, data in lamp.heard if data[2] == 5]  # noqa: E731
    found = manage.search()["found"]
    with Clock():
        number = manage.add("elk", found[0]["address"])["added"]
        light = make(number)
        light.careful()
        paint(light, 60, rainbow)
        check("a moving picture: nothing", light.one_color and not colors() and light.state.startswith("Follows in "), (colors(), light.state))
        paint(light, 4.9, lambda t: (200, 100, 0))
        early = len(colors())
        paint(light, .3, lambda t: (200, 100, 0))
        check("a still one: after 5 s", (early, len(colors())) == (0, 1) and near(lamp.shown(), linear((200, 100, 0)), .01) and light.state == "Lit", (early, colors(), light.state))
        paint(light, 600, lambda t: (200, 100, 0))
        check("and no more", len(colors()) == 1 and changes(light) == 1, (len(colors()), changes(light)))
        light.careful(moving=True)
        paint(light, 10, rainbow)
        check("its user lets it: 9 to 11 colors in 10 s, uncounted", 9 <= len(colors()) - 1 <= 11 and changes(light) == 1 and light.state == "Lit", (len(colors()) - 1, changes(light), light.state))
        light.careful()
        paint(light, 1, lambda t: (0, 9, 200))
        start = len(colors())
        paint(light, 60, rainbow)
        check("he takes that back: nothing again", len(colors()) == start, len(colors()) - start)
        light.tested = time.monotonic()
        paint(light, 10, lambda t: (0, 9, 200))
        got = colors()[start:]
        check("a test is green, and then the old one at once", got == [bytes(color).translate(light_module.LINEAR) for color in ((0, 200, 0), (0, 9, 200))], got)
        light.play, light.entry = lambda own: played.append(own), {**light.entry, "own": {"effect": 1, "speed": 5, "brightness": 255}}
        played, made = [], changes(light)
        paint(light, 4, lambda t: (0, 9, 200))
        early = len(played)
        paint(light, 9, lambda t: (0, 9, 200))
        check("an effect of its own: after 5 s, and it counts", (early, len(played), changes(light)) == (0, 1, made + 1), (early, len(played), made, changes(light)))
        del light.entry["own"]
        for n in range(60):
            paint(light, 7, lambda t: (4 * n, 200 - 100 * (n % 2), 0))
        check("39 changes a day", changes(light) == 39 and "used up" in light.state, (changes(light), light.state))
        light.release()
        check("nothing went to it at the end, so none is counted", changes(light) == 39, changes(light))
        start = len(colors())
        told = manage.test(number)
        check("a test when all are used up", len(colors()) == start and "used up" in told["tested"]["state"], (len(colors()) - start, told["tested"]))
    check("no message was wrong", not lamp.wrong, lamp.wrong[:3])


def closest(times):
    return min((b - a for a, b in zip(times, times[1:])), default=99)


def reboot():
    """What is left after a power cut: the user's files, but nothing that a program or the runtime folder held."""
    getattr(light_module, "_known", {}).clear()
    for file in light_module.ipc.RUNTIME.glob("*"):
        file.unlink()


def part_shared():
    red, green, blue = (255, 0, 0), (0, 255, 0), (0, 0, 255)

    # 1: at most one color per second for each lamp
    lamp, address = fake.Elk("ELK-BLEDOM"), "AA:BB:CC:12:34:56"
    bluez = Bluez([address, "ELK-BLEDOM", None, lamp])
    number = manage.add("elk", elk.nearby(3)[0]["address"])["added"]

    def slow(*what, **how):
        time.sleep(3 if what[2] == "Connect" else 0)
        return bluez.call(*what, **how)
    colors = lambda since=0.: [at for at, data in lamp.heard if data[2] == 5 and at >= since]  # noqa: E731
    with Clock():
        bluetooth._call = slow
        light = make(number)
        paint(light, 12, rainbow)
        check("ELK, 3 s to connect: a second between two colors", len(colors()) > 7 and closest(colors()) >= .98, closest(colors()))
        light.gone = True  # as after a new name: the hub lets it go and gets another one
        light.release()
        bluetooth._call = bluez.call
        light = make(number)
        paint(light, 5, rainbow)
        check("also when its Light is made anew", closest(colors()) >= .98, closest(colors()))

        # 2, A: a color that stands still
        begin, faults, states = time.monotonic(), 0, set()
        while time.monotonic() < begin + 7200:  # a flaky one: the connection ends every few seconds
            bluez.open.clear()
            faults += 1
            for _ in range(5):
                paint(light, 1, lambda t: green)
                states.add(light.state)
        sent = [at - begin for at in colors(begin + 1)]
        first = [at for at in sent if at < 3600]
        check(f"a still picture and {faults} lost connections in 2 hours: at most 8 colors in the first, with growing pauses, then one an hour",
              0 < len(first) <= 8 and first[-1] - first[-2] > 4 * (first[2] - first[1]) > 0 and len(sent) - len(first) <= 2, [round(at) for at in sent][:20])
        check("then the user reads it", light_module.UNSURE in states, states)
        count = len(colors())
        paint(light, 3, lambda t: blue)
        check("another color goes out", len(colors()) == count + 1 and light.state == "Lit" and lamp.color == blue, (light.state, lamp.color))
        light.release()
    manage.remove(number)

    wiz_lamp = fake.Wiz(HERE(2), EVERYBODY, state={"state": True, "sceneId": 0, "r": 9, "g": 200, "b": 30, "dimming": 64})
    number = manage.add("wiz", HERE(2))["added"]
    colors = lambda: [at for at, method, _ in wiz_lamp.heard if method == "setPilot"]  # noqa: E731
    shows = lambda color: near([wiz_lamp.pilot.get(c, 0) / 255 * wiz_lamp.pilot["dimming"] / 100 for c in "rgb"], linear(color), .01)  # noqa: E731
    light = make(number)
    until(light, red, lambda: shows(red))
    light.release()
    check("WiZ: a second between the last color and the hand-back", len(colors()) == 2 and closest(colors()) >= .98, closest(colors()))
    light = make(number)
    until(light, red, lambda: shows(red))
    check("and until the first of the next Light", closest(colors()) >= .98, closest(colors()))

    take, datagram = wiz_lamp._set, wiz_lamp._datagram

    def quiet(data, send, everybody):
        datagram(data, send if b"setPilot" not in data else lambda answer: None, everybody)
    wiz_lamp._datagram = quiet
    count = len(colors())
    paint(light, 12, lambda t: green)
    check("WiZ confirms nothing but shows it: sent once", len(colors()) == count + 1 and shows(green), len(colors()) - count)
    wiz_lamp._set = lambda params: None  # it doesn't even take it
    count, light_module.TRIES = len(colors()), 3
    paint(light, 20, lambda t: blue)
    check("WiZ never takes it: 4 times, then the user reads it", len(colors()) == count + 4 and "sent" in light.state, (len(colors()) - count, light.state))
    light_module.TRIES = 7
    wiz_lamp._set, wiz_lamp._datagram = take, datagram
    paint(light, 2, lambda t: red)
    count = len(colors())
    wiz_lamp.silent = True
    until(light, red, lambda: not light.online, 20)
    wiz_lamp.silent = False
    check("WiZ is back and still shows it: not sent again", until(light, red, lambda: light.online, 12) and paint(light, 3, lambda t: red) is None
          and len(colors()) == count, len(colors()) - count)
    light.release()

    # B: whoever switches it off elsewhere wants it off
    magic_lamp = fake.MagicHome(HERE(3), EVERYBODY, 0x33, 9, {"red": 9, "green": 200, "blue": 30})
    other = manage.add("magichome", HERE(3))["added"]
    bodies = {"WiZ": (number, wiz_lamp, colors, lambda **now: wiz_lamp.pilot.update(now), {"state": False}, {"state": True},
                      {"state": True, "sceneId": 4}, lambda: wiz_lamp.pilot["state"]),
              "Magic Home": (other, magic_lamp, lambda: [at for at, data in magic_lamp.heard if data[:1] in (b"\x41", b"\x71", b"\x38", b"\x61")],
                             lambda **now: magic_lamp.state.update(now), {"power": False}, {"power": True}, {"pattern": 0x2A, "speed": 5},
                             lambda: magic_lamp.state["power"])}
    for name, (number, lamp, got, change, off, on, scene, lit) in bodies.items():
        for picture, frame in ("a moving picture", rainbow), ("a still one", lambda t: red):
            light = make(number)
            paint(light, 5, frame)
            change(**off)
            begin = time.monotonic()
            paint(light, 7, frame)
            late = [round(at - begin, 1) for at in got() if at > begin + 2]
            check(f"{name}, {picture}: switched off elsewhere, it stays off and says so", not lit() and not late and light.state == "Switched off",
                  (lit(), late, light.state))
            lamp.silent = True
            until(light, frame(0), lambda: not light.online, 20)
            lamp.silent = False
            until(light, frame(0), lambda: light.online, 12)
            paint(light, 5, frame)
            check("also after a lost connection", light.online and not lit() and light.state == "Switched off", (lit(), light.state))
            change(**on)
            count = len(got())
            paint(light, 5, frame)
            check("switched on there, it is lit again", len(got()) > count and light.state == "Lit", (len(got()) - count, light.state))
            change(**off)
            paint(light, 4, frame)
            light.release()
            check("not touched at the end", not lit())
            light = make(number)
            paint(light, 3, frame)
            check("the lights switched on here: lit", lit() and light.state == "Lit", light.state)
            lamp.silent = True
            until(light, frame(0), lambda: not light.online, 20)
            change(**off)
            lamp.silent = False
            until(light, frame(0), lambda: light.online, 12)
            paint(light, 3, frame)
            check("switched off while it was not reachable: stays off", not lit() and light.state == "Switched off", (lit(), light.state))
            change(**on)
            paint(light, 4, frame)
            change(**scene)
            begin = time.monotonic()
            paint(light, 6, frame)
            late = [round(at - begin, 1) for at in got() if at > begin + 2]
            check("a scene chosen elsewhere stays, and it says so", not late and "another app" in light.state, (late, light.state))
            light.release()
            check("also at the end", all((getattr(lamp, "pilot", None) or lamp.state)[key] == value for key, value in scene.items()))
            change(**{"sceneId": 0, "r": 9, "g": 200, "b": 30, "dimming": 64} if name == "WiZ" else {"pattern": 0x61, "red": 9, "green": 200, "blue": 30})

    # D: what it showed before outlives a reboot
    kept = lambda: [path for path in Path(folder.name + "/config").rglob("*") if path.is_file() and path.name.startswith(("before", "sent"))]  # noqa: E731
    for name, (number, lamp, got, change, *_, lit) in bodies.items():
        now = lambda: [(getattr(lamp, "pilot", None) or lamp.state).get(key) for key in ("r", "g", "b", "red", "green", "blue")]  # noqa: E731
        original = now()
        light = make(number)
        paint(light, 5, rainbow)
        check(f"{name}: what it showed is in private files", kept() and all(stat.S_IMODE(path.stat().st_mode) == 0o600 for path in kept()), kept())
        light.shut()
        reboot()
        light = make(number)
        until(light, green, lambda: light.online and light.sent)
        light.release()
        time.sleep(.2)  # nothing confirms the last message of Magic Home
        check("killed, and a reboot: it gets back what it showed", now() == original, (now(), original))
        check("then the files are gone", not kept(), kept())
        light = make(number)
        paint(light, 3, rainbow)
        light.shut()
        reboot()
        change(**{"r": 1, "g": 2, "b": 199, "w": 0, "dimming": 100} if name == "WiZ" else {"red": 1, "green": 2, "blue": 199})
        light = make(number)
        until(light, green, lambda: light.online and light.sent)
        light.release()
        time.sleep(.2)  # nothing confirms the last message of Magic Home
        check("changed by the user since then: gets that back", [v for v in now() if v is not None][:3] == [1, 2, 199], now())
    for one in wiz_lamp, magic_lamp:
        check("no message was wrong", not one.wrong, one.wrong[:3])
        one.stop()

    # the same for the SP548E, which strip_same_check.py can't see: what it says after a kill in each of its ways, and after a change by its user
    entry = {"id": "banlanx:1", "family": "banlanx", "address": "AA:BB:CC:12:34:56", "port": 0, "name": "SP548E", "count": 1, "zone": 100, "length": 5000}
    said = {"firmware": "V3", "power": 1, "mode": 1, "effect": 1, "brightness": 255, "color": [255, 0, 0], "speed": 4, "pieces": []}
    own = {"effect": 9, "speed": 7, "brightness": 100}
    for title, more, sent, shown in (("one color", {}, bytes(red), said), ("the brackets of a color are no JSON", {}, b"[[[", {**said, "color": list(b"[[[".translate(light_module.LINEAR))}),
                                     ("pieces", {"pieces": True}, bytes(red) * 100, {**said, "mode": 7, "speed": 10}), ("its own effect", {}, own, {**said, "mode": 3, **own})):
        reboot()
        strip = network.make({**entry, **more})
        strip.remember({**said, "effect": 5})
        for _ in range(11):
            strip.note(json.dumps(sent).encode() if sent is own else sent, sent is own)
        reboot()
        good = network.make({**entry, **more})
        good.remember(shown)
        first = good.recall()["effect"]
        reboot()
        good = network.make({**entry, **more})
        good.remember({**shown, "power": 0})
        check(f"SP548E, {title}: the file counts while it shows ours, not after a change", first == 5 and good.recall()["power"] == 0, (first, good.recall()))
        good.forget()

    # C: an answer that drips, for ever
    with socket.create_server((HERE(7), 0)) as server:
        def drip(head):
            peer, _ = server.accept()
            with peer:
                try:
                    peer.recv(1000)
                    peer.sendall(head)
                    for _ in range(100):
                        peer.sendall(b" ")
                        time.sleep(.1)
                except OSError:
                    pass
        for title, head in (("kept open", b"HTTP/1.1 200 OK\r\nContent-Length: 90\r\n\r\n"), ("Connection: close", b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n"),
                            ("Connection: close with a length", b"HTTP/1.0 200 OK\r\nContent-Length: 90\r\n\r\n"), ("no end of its head", b"HTTP/1.1 200 OK\r\nA: ")):
            threading.Thread(target=drip, args=(head,), daemon=True).start()
            web, begin = net.Http(HERE(7), server.getsockname()[1]), time.monotonic()
            try:
                web.ask("GET", "/", timeout=.5)
                said = "an answer"
            except net.TROUBLE as error:
                said = str(error)
            web.close()
            took = time.monotonic() - begin
            check(f"a dripping answer, {title}: given up in time", took < 1.5 and "slowly" in said, (round(took, 1), said))

    # a question of the search needs something to ask for
    asked, real = [], light_module.net.socket.socket.sendto
    socket.socket.sendto = lambda self, data, goal: asked.append((goal, data)) or len(data)
    try:
        from v4.devices.network import discovery, govee
        discovery.search({"govee": govee}, .1)
    finally:
        socket.socket.sendto = real
    check("a family without mDNS asks nothing there", asked and not [goal for goal, _ in asked if goal[1] == 5353], [goal for goal, _ in asked])


def part_radio():
    """In real time, as the lights have threads of their own."""
    busy, absent, other = (fake.Elk("ELK-BLEDOM") for _ in range(3))
    addresses = [f"AA:BB:CC:12:34:0{i}" for i in range(3)]
    here, bluez = [addresses[0], "ELK-BLEDOM", None, busy], Bluez([addresses[0], "ELK-BLEDOM", None, busy], [addresses[1], "ELK-BLEDOM", None, absent])
    number = next(item["address"] for item in elk.nearby(1) if item["serial"] == addresses[1])
    manage.add("elk", number)
    bluez.devices, bluez.heard = [here], False  # that one is switched off now
    overlaps, scans, moving = [], [], [False]

    def call(path, interface, method, *what, **how):
        if method == "StartDiscovery":
            scans.append(moving[0])
        if method == "Connect":
            overlaps.append(bluez.searching)
            for _ in range(10):
                time.sleep(.1)
                overlaps.append(bluez.searching)
        return bluez.call(path, interface, method, *what, **how)
    bluetooth._call = call
    running, light = [True], make(number)

    def look():
        while running[0]:
            light.draw(bytes((255, 0, 0)))
            light.retry = min(light.retry, time.monotonic() + .5)
            time.sleep(.05)
    thread = threading.Thread(target=look, daemon=True)
    thread.start()
    time.sleep(1)
    check("an absent light is listened for", bluez.searching and scans)
    bluez.heard = True
    begin = time.monotonic()
    link = bluetooth.Link(addresses[0], "fff3", notes=False)
    check("but not during the Connect of another", overlaps and not any(overlaps), overlaps)
    data = elk.message(("ELK-BLEDOM", None), (1, 2, 3))
    for _ in range(10):  # it gets its first pictures
        link.send(data, sure=False)
        time.sleep(.05)
    moving[0], during = True, 0
    begin, count = time.monotonic(), len(scans)
    while time.monotonic() < begin + 8:
        link.send(data, sure=False)
        during += bluez.searching
        time.sleep(.05)
    check("nor while another gets its pictures", not during and len(scans) == count, (during, scans))
    check("and the user reads how to have it looked for", "Search" in light.state, light.state)

    def stream():
        while moving[0]:
            link.send(data, sure=False)
            time.sleep(.05)
    streaming = threading.Thread(target=stream, daemon=True)
    streaming.start()
    bluez.devices.append([addresses[1], "ELK-BLEDOM", None, absent])  # switched on again
    count = len(scans)
    check("the user's search listens all the same", len(elk.nearby(2)) == 2 and len(scans) == count + 1, scans)
    end = time.monotonic() + 6
    while not light.online and time.monotonic() < end:
        time.sleep(.1)
    check("after it, the light is lit without another one", light.online and len(scans) == count + 1, (light.state, scans))
    moving[0] = running[0] = False
    thread.join()
    streaming.join()
    light.release()
    bluez.devices.pop()
    time.sleep(2.5)
    running[0], light = True, make(number)  # the other still has its connection, but its picture stands still
    thread = threading.Thread(target=look, daemon=True)
    thread.start()
    time.sleep(1)
    check("a picture that stands still doesn't keep it from being looked for", bluez.searching, light.state)
    for _ in range(10):
        link.send(data, sure=False)
        time.sleep(.05)
    check("which ends when that picture moves", not bluez.searching)
    running[0] = False
    thread.join()
    link.close()
    check("nothing listens any more", not bluez.searching and not bluetooth._listeners)


def part_length():
    """The user corrects the length of a strip, with the hub as it runs."""
    lamp = fake.MagicHome(HERE(6), EVERYBODY, 0x33, 9, {"red": 9, "green": 200, "blue": 30, "power": False})  # lamps that no other part has
    number, opened, family = manage.add("magichome", HERE(6))["added"], [], magichome.Light
    connect = family.open
    family.open = lambda self: opened.append(time.monotonic()) or connect(self)
    lights, begin, done, dark = hub.Hub({}, {"network": network.find}), time.monotonic(), 0, []
    moments = [8 + .2 * n for n in range(10)] + [15, 20, 25]
    while (now := time.monotonic() - begin) < 30:
        lights.draw({number: bytes(rainbow(now))})
        if done < len(moments) and now >= moments[done]:
            done += 1
            manage.adjust(number, length=1000 + done)
        if now > 6 and (not lamp.state["power"] or [lamp.state[name] for name in ("red", "green", "blue")] == [9, 200, 30]):
            dark.append(round(now))
        time.sleep(1 / 30)
    got = [at - begin for at, data in lamp.heard if data[:1] in (b"\x41", b"\x71")]
    late = [at - begin for at in opened if at - begin > 6]
    check("a new length, 13 times: it never shows its own light and is never dark", not dark, sorted(set(dark)))
    check("at most a color per second", closest(got[1:]) >= .98 and len(got) <= 31, (closest(got[1:]), len(got)))  # the first is ON and the color
    check("the new length is there, and at most a connection per 3 s", lights.devices[0].width == 1013 and len(late) <= 5 and closest(late) >= 2.9, late)  # two for the ten
    manage.adjust(number, length=900)
    manage.remove(number)
    end = time.monotonic() + 8
    while lamp.state["power"] and time.monotonic() < end:
        lights.draw({number: bytes((255, 0, 0))})
        time.sleep(1 / 30)
    check("changed and then removed, it has its own light back", not lamp.state["power"] and lamp.state["green"] == 200, lamp.state)
    lights.close()
    number = manage.add("magichome", HERE(6))["added"]
    light = make(number)
    until(light, (255, 0, 0), lambda: lamp.state["power"])
    light.gone = True  # changed, and before it is drawn again the lights are switched off
    light.release()
    time.sleep(.3)
    check("changed as the lights go off: its own light back", not lamp.state["power"], lamp.state)
    family.open = connect
    lamp.stop()

    own = {"mode": 3, "effect": 5, "color_level": 77, "rgb": (9, 200, 30), "power": True, "speed": 3}
    strip = fake.Sp6xx(0x23, state=own)
    Bluez(["AA:BB:CC:12:99:00", "SP634E", b"\x23\x10", strip])
    with Clock():
        number = manage.add("sp6xx", sp6xx.nearby(3)[0]["address"])["added"]
        light, asked = make(number, moving=False), lambda: len([1 for _, data in strip.heard if data[1] != 2])
        paint(light, 70, lambda t: (90, 0, 0))
        count, made, wrong = asked(), changes(light), 0
        for n in range(10):
            light.gone = True
            with suppress(OSError):
                light.draw(bytes((90, 0, 0)))
            light.release()
            light = make(number, moving=False)
            paint(light, 5, lambda t: (90, 0, 0))
            wrong += not near(strip.shown(), linear((90, 0, 0)), .02)
        check("a strip that counts its changes: ten new lengths change nothing", not wrong and asked() == count and changes(light) == made == 1,
              (wrong, asked() - count, changes(light)))
        light.release()
        check("and its own effect is back at the end", {key: strip.state[key] for key in own} == own, strip.state)


def part_words():
    """What manage.py and net.py do with names and with what the user has set."""
    odd = "a\u202eb\u200ec\u2066d\u061ce\u2028f\x1b[31m\x00g\u200fh\ufeffi"
    said = net.text(odd)
    check("a name has no control characters or direction marks", not [c for c in said if not c.isprintable()] and said.replace(" ", "") == "abcdef[31mghi", ascii(said))
    entry = {"id": "banlanx:1", "family": "banlanx", "address": "AA:BB:CC:12:34:56", "port": 0, "name": "SP548E", "count": 1, "zone": 100, "length": 5000,
             "facts": [["Name", "SP548E"]]}
    plain = {"id": "wled:1", "family": "wled", "address": HERE(2), "port": 80, "name": "WLED", "count": 60, "length": 1000, "facts": [["Name", "WLED"]]}
    old = network.banlanx.lights, network.wled.lights
    network.banlanx.lights = lambda *_: [json.loads(json.dumps(entry))]
    network.wled.lights = lambda *_: [json.loads(json.dumps(plain))]
    try:
        for family, one, address in ("banlanx", entry, "banlanx:1"), ("wled", plain, HERE(2)):
            manage.add(family, address)
            manage.rename(one["id"], "Mine")
            manage.adjust(one["id"], length=2345)
            if family == "banlanx":
                manage.play(one["id"], 9)
            before = manage._entry(one["id"])
            manage.add(family, address)
            after = manage._entry(one["id"])
            check(f"{family} added again keeps its name, length and effect", after == before and after["length"] == 2345, (before, after))
        plain["facts"].append(["Length", "0.60 m", "the light"])  # one that tells its length
        plain["length"] = 600
        manage.add("wled", HERE(2))
        check("unless it tells its length itself", manage._entry("wled:1")["length"] == 600, manage._entry("wled:1"))
    finally:
        network.banlanx.lights, network.wled.lights = old
    hue, pair, listed = network.hue, network.hue.pair, network.hue.lights
    hue.pair = lambda address, port, token: ("hue:1", {"key": "k", "pin": "p"})
    hue.lights = lambda address, port, door, key: []
    try:
        manage.add("hue", HERE(3))
        store.put({"id": "hue:a", "family": "hue", "address": HERE(3), "port": 443, "name": "Lamp", "count": 1, "length": 60, "door": "hue:1", "ref": "x", "mode": "color"})
        manage.add("hue", HERE(4))
        check("a bridge added at a new address takes its lights along", manage._entry("hue:a")["address"] == HERE(4), manage._entry("hue:a"))
    finally:
        hue.pair, hue.lights = pair, listed


class Home:
    """The other end of a WebSocket to Home Assistant with one light, in the words of its websocket_api/messages.py and commands.py."""
    last, seen = None, None
    others = []  # states of more lights, which never change
    mode = "rgb"

    def __init__(self, *_):
        Home.last, self.arrived, self.calls, self.follows = self, [{"type": "auth_required"}, {"type": "auth_ok", "ha_version": "2026.12.3"}], [], None
        self.hold, self.held, self.contexts, self.states = False, [], 0, []  # every state it had, with who caused it

    def full(self):
        return {"entity_id": "light.one", "state": self.on, "attributes": dict(self.about), "context": dict(self.who)}

    def change(self, on, who=None, **about):
        """`who` is a context; the light itself reports with the last one, as helpers/entity.py does."""
        old, was = dict(self.about), self.on
        Home.on, Home.who = on, who or self.who
        Home.about = {"supported_color_modes": ["rgb"], **({**old, **about} if on == "on" else {}), "color_mode": self.mode if on == "on" else None}
        self.states.append((time.monotonic(), on))
        if self.follows and (was != on or old != self.about):
            new = {"a": {k: v for k, v in self.about.items() if old.get(k, self) != v}, "c": self.who["id"], **({"s": on} if was != on else {})}
            gone = [k for k in old if k not in self.about]
            self.arrived.append({"id": self.follows, "type": "event", "event": {"c": {"light.one": {"+": new, **({"-": {"a": gone}} if gone else {})}}}})

    def send(self, text):
        message = json.loads(text)
        kind, number = message["type"], message.get("id")
        if kind == "get_states":
            self.arrived.append({"id": number, "type": "result", "success": True, "result": [self.full(), *self.others]})
        elif kind == "subscribe_entities":
            self.follows = number
            self.arrived += [{"id": number, "type": "result", "success": True, "result": None},
                             {"id": number, "type": "event", "event": {"a": {"light.one": {"s": self.on, "a": dict(self.about), "c": self.who["id"]}}}}]
        elif kind == "call_service":
            self.contexts += 1
            self.calls.append((time.monotonic(), message["service"], message["service_data"], message["target"]["entity_id"]))
            answer = {"id": number, "type": "result", "success": True, "result": {"context": {"id": f"ours{self.contexts}"}}}
            self.held.append((message, answer))
            if not self.hold:
                self.work()

    def work(self):
        """Do the calls that were held back."""
        while self.held:
            message, answer = self.held.pop(0)
            values = message["service_data"]
            who = {"id": answer["result"]["context"]["id"], "parent_id": None, "user_id": "u"}
            if message["target"]["entity_id"] == "light.one":
                self.react(message["service"] == "turn_on", who, values)
            self.arrived.append(answer)

    def react(self, on, who, values):
        self.change("on" if on else "off", who, **({k: values[k] for k in ("brightness", "rgb_color") if k in values} if on else {}))

    def receive(self, timeout):
        if not self.arrived:
            time.sleep(min(timeout, .01))
        return json.dumps(self.arrived.pop(0)) if self.arrived else None

    def close(self):
        pass


def part_bridges():
    from v4.devices.network import homeassistant, hue
    other = {"id": "theirs", "parent_id": None, "user_id": "u"}
    itself = {"id": "new", "parent_id": None, "user_id": None}
    entry = {"id": "homeassistant:1", "family": "homeassistant", "address": HERE(2), "port": 8123, "name": "One", "count": 1, "length": 60, "mode": "color",
             "door": "homeassistant:x", "ref": "light.one"}
    moving = lambda t: (int(60 * t) % 200 + 50, 200, 90)  # noqa: E731
    old, homeassistant.WebSocket = homeassistant.WebSocket, Home

    def lit():
        """Our light on a new Home Assistant, after 3.3 s of a moving picture."""
        light_module._known.clear()
        Home.on, Home.about, Home.who = "on", {"color_mode": "rgb", "brightness": 9, "rgb_color": [9, 9, 9], "supported_color_modes": ["rgb"]}, itself
        lamp = homeassistant.Light(entry, {"token": "x"})
        lamp.careful(moving=True)
        paint(lamp, 3.3, moving)
        return lamp, Home.last

    def off_for(lamp, home, seconds=5):
        """Whether it is told and off within 3 s, and no color comes after that."""
        paint(lamp, 3, moving)
        done, told = len(home.states), (lamp.state, Home.on)
        paint(lamp, seconds - 3, moving)
        return told == ("Switched off", "off") and len(home.states) == done, (told, home.states[-4:])
    try:
        lamp, home = lit()
        home.change("off")  # with the context of our last call
        check("a wall switch, told with the context of our own call", *off_for(lamp, home))
        home.change("on", itself, brightness=80, rgb_color=[1, 2, 3])
        paint(lamp, 4, moving)
        check("and lit again once it is on", lamp.state == "Lit" and Home.about["rgb_color"] != [1, 2, 3], (lamp.state, Home.about))
        lamp.release()

        lamp, home = lit()
        home.hold, before = True, len(home.calls)
        while len(home.calls) == before:
            paint(lamp, .1, moving)
        home.change("off", other)
        home.work()
        home.hold = False
        crossed = Home.on
        check("one that is switched off while our call is under way", crossed == "on" and off_for(lamp, home)[0], (crossed, lamp.state, home.states[-4:]))
        home.change("on", other, brightness=80, rgb_color=[1, 2, 3])
        again = until(lamp, (0, 200, 90), lambda: lamp.state == "Lit")
        paint(lamp, .3, moving)
        home.change("off")
        good, told = off_for(lamp, home)
        check("and once more, soon after it was lit again", again and good, (again, told))
        lamp.release()

        lamp, home = lit()
        before = len(home.calls)
        while len(home.calls) == before:
            paint(lamp, .1, moving)
        later = threading.Timer(max(0, home.calls[-1][0] + .87 - time.monotonic()), home.change, ("off", other))
        later.start()
        paint(lamp, .95, moving)
        check("one that is switched off in the moment before a call", *off_for(lamp, home))
        lamp.release()

        lamp, home = lit()
        home.change("off", other)
        lamp.release()
        check("or right before the lights end", Home.on == "off", home.states[-3:])

        lamp, home = lit()
        blinks = lambda t: (0, 200, 0) if t % 4 < 2 else (0, 0, 0)  # noqa: E731
        late, plain = [], home.react

        def react(on, who, values):  # "off" comes after our next color
            if on and late:
                late.clear()
                home.change("off")
            if on:
                plain(on, who, values)
            else:
                late.append(who)
        home.react = react
        paint(lamp, 12, blinks)
        check("a late report of our own black stops nothing", lamp.state == "Lit" and sum(on == "off" for _, on in home.states) >= 2, (lamp.state, home.states))
        lamp.release()

        lamp, home = lit()
        slow, plain = [], home.react

        def react(on, who, values):  # "on" comes together with our next black
            if on:
                slow.append((who, values))
            else:
                plain(True, *slow.pop()) if slow else None
                plain(False, who, values)
        home.react = react
        paint(lamp, 9, lambda t: (0, 200, 0) if t % 4 < 2 else (0, 0, 0))
        check("nor a late report of the color before it", lamp.state == "Lit" and sum(on == "off" for _, on in home.states) >= 2, (lamp.state, home.states))
        lamp.release()

        lamp, home = lit()
        plain = home.react
        home.react = lambda on, who, values: plain(on and values["brightness"] > 3, who, values)
        paint(lamp, 9, lambda t: (2, 1, 0) if t % 5 < 2.5 else (0, 200, 0))
        check("a lamp that calls a very dark color off is lit again", lamp.state == "Lit" and Home.on == "on", (lamp.state, home.states))
        lamp.release()

        for who, name, left in (itself, "after a new start of Home Assistant one that is off is lit", False), (other, "but not one that a user switched off", True):
            lamp, home = lit()
            Home.on, Home.about, Home.who = "off", {"supported_color_modes": ["rgb"]}, who

            def gone(timeout):
                raise ConnectionError
            home.receive = gone
            paint(lamp, 6, moving)
            check(name, Home.last is not home and (lamp.state, Home.on) == (("Switched off", "off") if left else ("Lit", "on")), (lamp.state, Home.on))
            lamp.release()
    finally:
        homeassistant.WebSocket = old

    asked = []

    class Bridge:
        """One lamp and one area, as aiohue models them. Without packets nothing ends here, as only its answers matter."""
        users, lock, area, lamp = 1, threading.Lock(), {"id": "a", "status": "inactive", "light_services": []}, {"on": {"on": True}, "dimming": {"brightness": 50.}}
        silent = False
        join = classmethod(lambda cls, *_: cls())

        def list(self, path):
            asked.append((time.monotonic(), path))
            if self.silent:
                raise TimeoutError
            return [{**(self.area if path.startswith("ent") else self.lamp), "id": path.partition("/")[2]}]

        def ask(self, method, path, body=None, **how):
            asked.append((time.monotonic(), body))
            if "action" in body:
                Bridge.area = {**self.area, "status": "active" if body["action"] == "start" else "inactive",
                               "active_streamer": {"rid": "ours"} if body["action"] == "start" else None}
            else:
                Bridge.lamp = {**self.lamp, **{k: v for k, v in body.items() if k in ("on", "dimming", "color")}}

        def leave(self):
            pass

    class Channel:
        def __init__(self, *_):
            pass

        def send(self, data):
            pass

        def close(self):
            pass
    Bridge.web = type("Web", (), {"reply": {}, "ask": lambda self, *_, **__: None})()
    kept = hue.Bridge, hue.dtls.Channel, hue.net.udp, light_module.LOOK, hue.Light.settle
    hue.Bridge, hue.dtls.Channel, light_module.LOOK, hue.Light.settle = Bridge, Channel, 15, 15
    hue.net.udp = lambda *_: type("Sock", (), {"close": lambda self: None})()
    ref = "00000000-0000-0000-0000-00000000000"
    try:
        for mode, n in ("color", 1), ("area", 2):
            light_module._known.clear()
            one = {"id": f"hue:{n}", "family": "hue", "address": HERE(3), "port": 443, "name": "One", "count": 1, "length": 60, "mode": mode, "door": "hue:1",
                   "ref": ref + str(n), **({"parts": [0]} if mode == "area" else {})}
            lamp = hue.Light(one, {"key": "k", "stream": "00" * 16})
            lamp.careful(moving=True)
            paint(lamp, 5, moving)
            asked.clear()
            paint(lamp, 10, moving)
            questions = [what for _, what in asked if isinstance(what, str)]
            check(f"Hue, {mode}: at most 2 questions in 10 s", lamp.state == "Lit" and len(questions) <= 2, (lamp.state, questions))
            if mode == "area":
                Bridge.silent = True
                paint(lamp, 11, moving)
                Bridge.silent, Bridge.area = False, {**Bridge.area, "status": "inactive", "active_streamer": None}
                paint(lamp, 6, moving)
                check("a stream that ran out while the bridge was silent starts again", (lamp.state, Bridge.area["status"]) == ("Lit", "active"), (lamp.state, Bridge.area))
                Bridge.area = {**Bridge.area, "active_streamer": {"rid": "theirs"}}
                asked.clear()
                paint(lamp, 7, moving)
                check("one that someone else took over is left to him", lamp.state == "Switched off" and not [w for _, w in asked if not isinstance(w, str)], (lamp.state, asked))
                Bridge.silent = True
                paint(lamp, 8, moving)
                told, Bridge.silent = lamp.state, False
                paint(lamp, 4, moving)
                check("also after a lost connection", (told, lamp.state) == ("Off or unreachable", "Switched off") and not [w for _, w in asked if not isinstance(w, str)],
                      (told, lamp.state, asked))
                lamp.release()
                check("also at the end", not [w for _, w in asked if not isinstance(w, str)], asked)
            else:
                sent = [what for _, what in asked if isinstance(what, dict)]
                check("no color of a lamp that is lit says that it should be on", len(sent) > 30 and not [what for what in sent if "on" in what], sent[:2])
                Bridge.lamp = {**Bridge.lamp, "on": {"on": False}}
                lamp.release()
                check("one that is switched off right before the lights end stays off", not Bridge.lamp["on"]["on"], asked[-2:])
    finally:
        hue.Bridge, hue.dtls.Channel, hue.net.udp, light_module.LOOK, hue.Light.settle = kept


def part_yeelight():
    lamp = fake_tcp.Yeelight(HERE(2), EVERYBODY, state={"power": "on", "color_mode": "2", "ct": "3500", "bright": "60"})
    white = fake_tcp.Yeelight(HERE(3), EVERYBODY, model="mono", support="get_prop set_default set_power toggle set_bright start_cf stop_cf set_scene cron_add cron_get cron_del")
    look_for("yeelight", (lamp, white)[:1])
    says("a white lamp is not added", "no colors", manage.add, "yeelight", HERE(3))
    says("nobody there: the words name the setting", "LAN Control", manage.add, "yeelight", HERE(4))
    number = manage.add("yeelight", HERE(2))["added"]
    colors = lambda: sum(method in ("set_scene", "set_power") for _, method, _ in lamp.heard)  # noqa: E731
    check("not lit by being added", not colors())
    dark = [yeelight.scene(bytes(color)) for color in ((1, 0, 0), (0, 0, 0), (0, 128, 64))]  # by hand: a brightness is 1 to 100, never 0; 128 of 255 is 50 %
    check("the darkest color has brightness 1", dark == [("set_scene", ["color", 0xFF0000, 1]), ("set_power", ["off", "smooth", 300]), ("set_scene", ["color", 0x00FF80, 50])], dark)

    def stand():  # the specification: "rgb" and "bright" are apart; a program that says both means the color as on a screen
        now = lamp.state
        if now["power"] != "on":
            return fake.BLACK
        rgb = int(now["rgb"])
        return linear([(rgb >> move & 255) * int(now["bright"]) / 100 for move in (16, 8, 0)])
    life(number, lamp, lambda: {key: lamp.state[key] for key in ("power", "color_mode", "ct", "bright")} == {"power": "on", "color_mode": "2", "ct": "3500", "bright": "60"},
         colors, stand, (HERE(2),), .06)
    begin = lamp.heard[0][0]
    check("never more than 60 messages in a minute", max(sum(at <= other < at + 60 for other, *_ in lamp.heard) for at, *_ in lamp.heard) <= 60 or time.monotonic() - begin < 60)
    for name, state in (("a color", {"power": "on", "color_mode": "1", "rgb": "65280", "bright": "30"}), ("a hue", {"power": "on", "color_mode": "3", "hue": "200", "sat": "70", "bright": "9"}),
                        ("off", {"power": "off", "color_mode": "2", "ct": "2700", "bright": "20"})):
        lamp.state.update(state)
        light = make(number)
        check(f"lit from {name}", until(light, (0, 0, 255), lambda: near(stand(), (0, 0, 1), .01)), (light.state, stand()))
        light.release()
        time.sleep(.2)
        check(f"gives back {name}", {key: lamp.state[key] for key in state} == state, lamp.state)
    left_alone(number, lamp, colors, stand, lambda: lamp.change(power="off"), lambda: lamp.change(power="on"), lambda: lamp.change(color_mode="2", ct="4000"))
    light = make(number)
    check("lit once more", until(light, (0, 255, 0), lambda: near(stand(), (0, 1, 0), .01), 6) and (paint(light, 5, lambda t: (0, 255, 0)) or light.known.on), light.state)
    lamp.change(color_mode="2", ct="4000")
    start = colors()
    light.show(bytes((255, 0, 0)))  # as if the frame had been on its way already
    check("also in the moment before a color goes out", colors() == start and light.state == light_module.CHOSEN, (light.state, colors() - start))
    light.release()
    stored = {method for _, method, _ in lamp.heard} - {"get_prop", "set_scene", "set_power", "M-SEARCH * HTTP/1.1", None}
    check("nothing but the search, get_prop, set_scene and set_power", not stored and not lamp.wrong, (stored, lamp.wrong[:2]))
    lamp.stop()
    white.stop()
    garbage("Yeelight", yeelight.SEARCH, socket.SOCK_DGRAM, lambda address: yeelight.lights(address, yeelight.PORT), [
        b"HTTP/1.1 200 OK\r\nLocation: yeelight://10.213.78.7:55443\r\nid: 0x1\r\nsupport: get_prop set_rgb set_scene set_power\r\n"])
    garbage("Yeelight messages", yeelight.PORT, socket.SOCK_STREAM, lambda address: yeelight.Lamp(address, yeelight.PORT), [
        b'{"id":1,"result":["on","9","1","1700","5","1","1","0"]}\r\n', b'{"method":"props","params":{"power":5}}\r\n'])


def left_alone(number, lamp, colors, stand, off, on, scene):
    """Someone else switches it off, on again, and chooses a white or an effect."""
    light = make(number)
    picture = lambda t: (0, 0, 255) if t % 2 < 1 else (255, 0, 0)  # noqa: E731
    paint(light, 5, picture)
    off()
    paint(light, 2.5, picture)
    start = colors()
    paint(light, 3, picture)
    check("switched off elsewhere it stays off, and the user reads why", colors() == start and lamp.shown() == fake.BLACK and light.state == light_module.OFF, (light.state, colors() - start))
    on()
    check("switched on there it is lit again", until(light, (0, 255, 0), lambda: near(stand(), (0, 1, 0), .01), 6), light.state)
    paint(light, 4, picture)
    scene()
    paint(light, 2.5, picture)
    start = colors()
    paint(light, 3, picture)
    check("what was chosen elsewhere stays", colors() == start and light.state == light_module.CHOSEN, (light.state, colors() - start))
    light.release()


def part_kasa():
    families()["kasa"]["keeps"] = False  # as if its user had let it; what holds before that is in part_kept()
    own = {"on_off": 1, "mode": "normal", "hue": 0, "saturation": 0, "color_temp": 3500, "brightness": 40}
    lamp = fake_tcp.Kasa(HERE(2), EVERYBODY, state=own)
    strip = fake_tcp.Kasa(HERE(3), EVERYBODY, model="KL430(US)", strip=True)
    white = fake_tcp.Kasa(HERE(4), EVERYBODY, model="KL110(US)", color=False)
    busy = fake_tcp.Kasa(HERE(5), EVERYBODY, model="KL430(US)", strip=True, effect=True)
    found = [item for item in manage.search()["found"] if item["family"] == "kasa"]
    check("search finds those with colors", sorted(item["address"] for item in found) == [HERE(2), HERE(3), HERE(5)], found)
    says("a white lamp is not added", "no colors", manage.add, "kasa", HERE(4))
    is_color = lambda params: any("on_off" in str(part) for part in (params if isinstance(params, (list, tuple)) else [params]))  # noqa: E731

    def shown_of(one):
        def stand():
            now = one.state
            return linear([255 * v for v in colorsys.hsv_to_rgb(now["hue"] / 360, now["saturation"] / 100, now["brightness"] / 100)]) if now["on_off"] == 1 else fake.BLACK
        return stand

    def count(one):
        return lambda: sum(is_color(params) for _, _, params in one.heard)
    number = manage.add("kasa", HERE(2))["added"]
    check("not lit by being added", not count(lamp)())
    life(number, lamp, lambda: {key: lamp.state[key] for key in ("on_off", "color_temp", "brightness")} == {"on_off": 1, "color_temp": 3500, "brightness": 40}, count(lamp), shown_of(lamp),
         (HERE(2),), .08)
    files = b"".join(path.read_bytes() for path in Path(folder.name).rglob("*") if path.is_file())
    check("the place of the home is written nowhere", b"latitude" not in files and b"longitude" not in files and "latitude" not in log.getvalue())
    for name, state in (("a color", {**own, "hue": 200, "saturation": 80, "color_temp": 0}), ("off", {**own, "on_off": 0, "hue": 20, "saturation": 90, "color_temp": 0})):
        lamp.state.update(state)
        light = make(number)
        check(f"lit from {name}", until(light, (0, 0, 255), lambda: near(shown_of(lamp)(), (0, 0, 1), .01)), light.state)
        light.release()
        time.sleep(.2)
        check(f"gives back {name}", {key: lamp.state[key] for key in state} == state, lamp.state)
    left_alone(number, lamp, count(lamp), shown_of(lamp), lambda: lamp.state.update(on_off=0), lambda: lamp.state.update(on_off=1), lambda: lamp.state.update(color_temp=2700))
    light = make(manage.add("kasa", HERE(3))["added"])
    for color in COLORS[:5]:
        check(f"a strip shows {color}", until(light, color, lambda: near(shown_of(strip)(), linear(color), .08)), shown_of(strip)())
    light.release()
    light = make(manage.add("kasa", HERE(5))["added"])
    paint(light, 2, lambda t: (255, 0, 0))
    check("a strip that runs an effect is left alone, with words", not count(busy)() and "effect" in light.state, light.state)
    light.release()
    check("no message was wrong", not (lamp.wrong or strip.wrong or white.wrong or busy.wrong), (lamp.wrong + strip.wrong + white.wrong + busy.wrong)[:3])
    for one in (lamp, strip, white, busy):
        one.stop()
    good = kasa.hide({"system": {"get_sysinfo": {"mic_type": "IOT.SMARTBULB", "is_color": 1, "deviceId": "0" * 40, "light_state": {"on_off": 1}}}})
    garbage("Kasa", kasa.PORT, socket.SOCK_STREAM, lambda address: kasa.lights(address, kasa.PORT), [len(good).to_bytes(4, "big") + good, b"\xff\xff\xff\xff" + good])


def part_elgato():
    families()["elgato"]["keeps"] = False  # as if its user had let it; what holds before that is in part_kept()
    strip = fake_tcp.Elgato(HERE(2), EVERYBODY, state={"on": 1, "hue": 120.0, "saturation": 50.0, "brightness": 30})
    key = fake_tcp.Elgato(HERE(3), EVERYBODY, product="Elgato Key Light", state={"on": 1, "temperature": 213, "brightness": 20})
    colors = lambda one=strip: sum(what.startswith("PUT") for _, what, _ in one.heard)  # noqa: E731

    def stand():
        now = strip.state
        return linear([255 * v for v in colorsys.hsv_to_rgb(now["hue"] / 360, now["saturation"] / 100, now["brightness"] / 100)]) if now["on"] and "hue" in now else fake.BLACK
    number = manage.add("elgato", HERE(2))["added"]
    check("not lit by being added", not colors())
    life(number, strip, lambda: dict(strip.state) == {"on": 1, "hue": 120.0, "saturation": 50.0, "brightness": 30}, colors, stand, (HERE(2),), .08)
    for name, state in (("a white", {"on": 1, "temperature": 200, "brightness": 50}), ("off", {"on": 0, "hue": 20.0, "saturation": 90.0, "brightness": 40})):
        strip.state.clear()
        strip.state.update(state)
        light = make(number)
        check(f"lit from {name}", until(light, (0, 0, 255), lambda: near(stand(), (0, 0, 1), .01)), light.state)
        light.release()
        time.sleep(.2)
        check(f"gives back {name}", dict(strip.state) == state, strip.state)
    left_alone(number, strip, colors, stand, lambda: strip.state.update(on=0), lambda: strip.state.update(on=1),
               lambda: (strip.state.clear(), strip.state.update(on=1, temperature=200, brightness=50)))
    number = manage.add("elgato", HERE(3))["added"]
    light = make(number)
    paint(light, 2.5, lambda t: (255, 0, 0))
    check("a white light: as bright as the picture, in its own white", dict(key.state) == {"on": 1, "temperature": 213, "brightness": 100}, key.state)
    paint(light, 2.5, lambda t: (0, 51, 0))
    check("and as dark", key.state["brightness"] == 20 and key.state["temperature"] == 213, key.state)
    paint(light, 2.5, lambda t: (0, 0, 0))
    check("black is off", key.state["on"] == 0, key.state)
    light.release()
    check("and has its own light back", dict(key.state) == {"on": 1, "temperature": 213, "brightness": 20}, key.state)
    check("no message was wrong", not strip.wrong and not key.wrong, (strip.wrong + key.wrong)[:3])
    strip.stop()
    key.stop()
    garbage("Elgato", elgato.PORT, socket.SOCK_STREAM, lambda address: elgato.lights(address, elgato.PORT), [
        b'HTTP/1.1 200 OK\r\nContent-Length: 68\r\n\r\n{"productName":"Elgato Light Strip","serialNumber":"A","lights":[{}]}'])


def part_safety():
    from v4.devices import wear
    from v4.devices.network import homeassistant, pixels
    itself, moving = {"id": "new", "parent_id": None, "user_id": None}, lambda t: (int(60 * t) % 200 + 50, 200, 90)
    kept, homeassistant.WebSocket = (homeassistant.WebSocket, light_module.PATIENCE, light_module.LOOK, getattr(homeassistant, "DARK", None)), Home
    homeassistant.Light.keeps = False  # as if the user had let each show moving pictures, as above
    key = {"token": "x" * 30, "tls": False}

    def state(name, modes, **about):
        return {"entity_id": name, "state": "on", "context": itself, "attributes": {"friendly_name": name[6:].title(), "supported_color_modes": modes, "brightness": 9, **about}}

    def opened(entry, key):
        lamp = homeassistant.Light(entry, key)
        lamp.careful(moving=True)  # as in make(): this is about a light whose user lets it have moving pictures
        return lamp

    def home(on="on", others=(), number="safety", **about):
        """A light on a new Home Assistant."""
        light_module._known.clear()
        Home.on, Home.who, Home.others = on, itself, list(others)
        Home.about = {"supported_color_modes": ["rgb"], **({"color_mode": "rgb", "brightness": 90, "rgb_color": [9, 9, 9]} if on == "on" else {}), **about}
        return opened({"id": f"homeassistant:{number}", "family": "homeassistant", "address": HERE(2), "port": 8123, "name": "One", "count": 1, "length": 60,
                                    "mode": "color", "door": "homeassistant:x", "ref": "light.one"}, key)

    def offs():
        return [round(at - begin, 1) for at, what, *_ in Home.last.calls if what == "turn_off" and at >= begin]
    fan, lamp_ = state("light.fan", ["onoff"]), state("light.lamp", ["rgb"])
    try:
        # A group with a relay in it
        store.set_key("homeassistant:x", {**key, "address": HERE(2), "port": 8123})
        offered = {entry["name"]: entry["id"] for entry in manage.add("homeassistant", HERE(2))["choose"]} if home(friendly_name="One") else None
        manage.choose("homeassistant", HERE(2), [offered["One"]])
        check("a single light is added", len(store.lights()) == 1, store.lights())
        manage.remove(offered["One"])
        store.set_key("homeassistant:x", {**key, "address": HERE(2), "port": 8123})
        for what, others, about in (("with a relay", [fan, lamp_], {"entity_id": ["light.lamp", "light.fan"]}),
                                    ("with a relay in a group in it", [fan, state("light.inner", ["rgb"], entity_id=["light.fan", "light.one"])], {"entity_id": ["light.inner"]}),
                                    ("with something that Home Assistant does not know, called Fan", [], {"entity_id": ["light.Fan"]}),
                                    ("of one maker with a relay", [fan], {"group_entities": ["light.fan"]})):
            lamp = home(others=others, friendly_name="One", **about)
            says(f"a group {what} is not added", "Fan", manage.choose, "homeassistant", HERE(2), [offered["One"]])
            paint(lamp, 1.5, moving)
            check("nor lit if it was added before", "Fan" in lamp.state and not Home.last.calls, (lamp.state, Home.last.calls))
            lamp.release()
        lamp = home(others=[fan, lamp_], entity_id=["light.lamp"])
        paint(lamp, 2, moving)
        good, one = lamp.state == "Lit", Home.last
        one.change("on", itself, entity_id=["light.lamp", "light.fan"])
        paint(lamp, .2, moving)
        before = len(one.calls)
        paint(lamp, 3, moving)
        check("a group without one is lit, until it gets one", good and "Fan" in lamp.state and len(one.calls) == before, (good, lamp.state, one.calls[-3:]))
        lamp.release()

        # Black is not off
        lamp, begin = home(), time.monotonic()
        lamp.look = LOOK
        paint(lamp, 13.5, lambda t: (0, 200, 0) if t % 4 < 2 else (0, 0, 0))
        dark = [values for _, what, values, _ in Home.last.calls if what == "turn_on" and values.get("brightness") == 1]
        check("a picture that blinks never switches a light off", not offs() and len(dark) >= 2 and lamp.state == "Lit", (offs(), len(dark), lamp.state))
        begin = time.monotonic()
        paint(lamp, 13, lambda t: (0, 0, 0))
        check("one that stays black does after 10 s, once", len(offs()) == 1 and 10 <= offs()[0] < 12.5 and Home.on == "off", offs())
        count = lamp.request.replace("test", "offs") + ".json"
        check("and that is counted", len(wear.changes(count)) == 1, wear.changes(count))
        paint(lamp, 2, moving)
        check("then it is lit again", Home.on == "on" and Home.about["brightness"] == 200, (Home.on, Home.about))
        lamp.shut()  # killed
        homeassistant.DARK = 1
        if len(wear.changes(count)) < 12:
            wear.changes(count, 12 - len(wear.changes(count)))
        lamp = opened(lamp.entry, key)
        lamp.look, begin = LOOK, time.monotonic()
        paint(lamp, 6, lambda t: (0, 0, 0))
        check("after 12 on a day the picture does not switch it off any more, also after a new start", not offs() and Home.about.get("brightness") == 1, (offs(), Home.about))
        homeassistant.DARK = 10.
        lamp.look, begin = None, time.monotonic()
        paint(lamp, 4, lambda t: (0, 0, 0))
        check("but the user does, at once", len(offs()) == 1 and offs()[0] < 2.5 and Home.on == "off", offs())
        lamp.release()
        check("at the end it shows what it showed before the kill", Home.on == "on" and Home.about["brightness"] == 90, (Home.on, Home.about))
        lamp = home("off")
        lamp.look, begin = LOOK, time.monotonic()
        paint(lamp, 3, lambda t: (0, 0, 0))
        check("a light that is off is not lit for black", not [c for c in Home.last.calls if c[1] == "turn_on"] and Home.on == "off", Home.last.calls)
        paint(lamp, 2, moving)
        begin = time.monotonic()
        lamp.release()
        check("one that was off is off at once when the lights are switched off", Home.on == "off" and len(offs()) == 1 and time.monotonic() - begin < 1.5, offs())
        check("which counts too", len(wear.changes(count)) >= 14, len(wear.changes(count)))

        # A lamp of the Zigbee kind, whose color Home Assistant tells back by another way than ours, some steps off
        Home.mode = "xy"
        lamp = home(color_mode="xy", xy_color=[.3, .3], rgb_color=[200, 210, 220])
        lamp.draw(bytes((255, 0, 0)))
        one = Home.last
        one.react = lambda on, who, values: one.change("on" if on else "off", who, brightness=values.get("brightness"), xy_color=[.6, .3],
                                                       rgb_color=[max(0, v - 9) for v in values.get("rgb_color", ())])
        paint(lamp, 4, lambda t: (0, 200, 100))
        sent = len(one.calls)
        lamp.shut()
        reboot()
        lamp = opened(lamp.entry, key)
        paint(lamp, 3, lambda t: (9, 200, 9))
        lamp.release()
        check("after a kill and a reboot, a lamp of the Zigbee kind gets back what it showed", Home.last.calls[-1][2] == {"brightness": 90, "xy_color": [.3, .3]},
              (Home.last.calls[-1], sent))
        Home.mode = "rgb"

        # Groups of a radio network
        lamp = home(others=[state(f"light.g{n}", ["rgb"], color_mode="rgb", rgb_color=[1, 2, 3], **about) for n, about in enumerate(
            ({"is_hue_group": True}, {"is_deconz_group": True}, {"group_entities": ["light.lamp"]}))] + [lamp_], entity_id=["light.lamp"])
        four = [lamp, *(opened({**lamp.entry, "id": f"homeassistant:g{n}", "ref": f"light.g{n}"}, key) for n in range(3)),
                opened({**lamp.entry, "id": "homeassistant:lamp", "ref": "light.lamp"}, key)]
        threads = [threading.Thread(target=paint, args=(one, 14, moving)) for one in four]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        calls = [(at, who) for at, _, _, who in Home.last.calls]
        groups, single = [at for at, who in calls if who != "light.lamp"], [at for at, who in calls if who == "light.lamp"]
        shares = [sum(who == one.entry["ref"] for _, who in calls) for one in four[:4]]
        check("four groups get one call a second, all together", len(groups) > 9 and min(b - a for a, b in zip(groups, groups[1:])) > .97 and min(shares) >= 2,
              (len(groups), shares, [round(b - a, 2) for a, b in zip(groups, groups[1:])]))
        check("and a lamp beside them its own", len(single) >= 11, len(single))
        before = len(Home.last.calls)
        threads = [threading.Thread(target=one.release) for one in four]
        begin = time.monotonic()
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        ends = [at for at, _, _, who in Home.last.calls[before:] if who != "light.lamp"]
        check("also when they are given back, all in time", len(ends) == 4 and min(b - a for a, b in zip(ends, ends[1:])) > .97 and time.monotonic() - begin < 5,
              [round(at - begin, 2) for at in ends])

        # A controller that keeps the last picture
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as taker:
            taker.bind((HERE(6), 0))
            taker.settimeout(.1)
            for mode in pixels.MODES:
                lamp = pixels.Light({**pixels.lights(HERE(6), taker.getsockname()[1], mode=mode, count=2)[0]})
                paint(lamp, .5, lambda t: (255, 255, 255) * 2)
                with suppress(TimeoutError):
                    while True:
                        taker.recv(2000)
                lamp.release()
                got = []
                with suppress(TimeoutError):
                    while True:
                        got.append(taker.recv(2000))
                black = [packet[-6:] == bytes(6) for packet in got]
                ended = [packet[112] & 0x40 for packet in got] if mode == "sacn" else []
                check(f"{mode}: black three times at the end", black[:3] == [True] * 3 and all(black) and (mode != "sacn" or [bool(e) for e in ended] == [False] * 3 + [True] * 3),
                      (black, ended))

        # A link that comes and goes
        class Flaps(light_module.NetworkLight):
            opened, holds = [], 1.

            def open(self):
                self.opened.append(time.monotonic())

            def show(self, frame):
                if time.monotonic() - self.opened[-1] > self.holds:
                    raise OSError
        light_module.PATIENCE, light_module.STEADY = (1, 8), 3
        lamp = Flaps({"id": "wled:flaps", "family": "wled", "name": "One", "count": 1, "length": 60})
        paint(lamp, 16, moving)
        pauses = [b - a - 1 for a, b in zip(lamp.opened, lamp.opened[1:])]
        check("the pause grows while a link holds only for a second", len(pauses) >= 3 and all(p >= .9 * 2 ** n for n, p in enumerate(pauses[:4])), [round(p, 1) for p in pauses])
        lamp.holds = 5
        lamp.opened.clear()
        until(lamp, (1, 2, 3), lambda: len(lamp.opened) == 1, 9)
        begin = time.monotonic()
        paint(lamp, 7.5, moving)
        check("and begins again once it has held", len(lamp.opened) == 2 and lamp.opened[1] - begin < 6.5, [round(at - begin, 1) for at in lamp.opened])
    finally:
        homeassistant.Light.keeps = "unknown"
        homeassistant.WebSocket, light_module.PATIENCE, light_module.LOOK, homeassistant.DARK = kept
    for family in "hue", "homeassistant", "lifx", "wiz", "govee", "magichome", "elk":
        said = manage.lights()["families"][family]["warning"]
        check(f"{family}: the user reads about closed lamps", "closed lamp" in said and said.endswith("."), said)


if __name__ == "__main__":
    alone()
    logging.basicConfig(stream=log, level=logging.DEBUG)
    light_module.LOOK, light_module.NetworkLight.settle, light_module.PATIENCE = 2, 2, (1, 2)  # so that a lamp is missed within seconds
    fake.selfcheck()
    for name in sys.argv[1:]:
        print(name)
        globals()["part_" + name]()
        for entry in store.lights():
            manage.remove(entry["id"])
    print(f"  {sum(results)} of {len(results)} in {sys.argv[1:]}")
    sys.exit(not all(results))
