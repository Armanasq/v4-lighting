#!/usr/bin/env python3
"""Checks the Govee lights of v4/devices/network/govee.py against a pretended one:  python3 tests/network_govee_check.py

The light is support/fake_govee.py. Someone else wrote it from Govee's guide, without seeing the driver, so agreement means that two
readers of the guide agree. It does not show that a real light does. The network is support/small_net.py; nothing leaves this computer.

Pass criteria, written before the first run:
bytes     scan, colorwc, turn and devStatus are, byte for byte, the JSON of Govee's guide without its white space
search    finds the light with its model; an address without a light is refused with what to do, and nothing is saved; the text says
          "store every color"; the number of the light is in neither its id nor the log
color     what is drawn is what the light shows, exactly, within 3 s; black is off; brightness is never touched
pace      a picture that moves 30 times a second makes 9 to 11 changes in 10 s; one that stands still makes none in 10 s, and at most
          2 questions; two messages are never closer than 0.12 s, the least that the projects name
lost      a lost color arrives within 3 s although the picture stands still; a light that tells another color than it got is sent it at most
          3 times; one that is silent is "Off or unreachable" within 20 s and is lit again by itself
back      release() gives back a color, a white of 2700 K and off, also if one command is lost, and also after kill -9 and one more run
told both (added on 25 December 2026) the guide's own answer, red with 7200 K, is given back as red; a white is told as r, g, b too, "the device will
          convert the color temperature value", and is given back as its temperature: 2000 to 9000 K, by a black body's color
user      (added on 25 December 2026) switched off elsewhere while the picture stands still, the light stays off, says so, and is off at the end;
          a light that still tells an old temperature and lost a color is not taken for one that shows someone's choice
crash     (added on 25 December 2026) killed, and the computer started again: the light still gets back what it showed before us; what its user
          chose while the app was dead is what it keeps
flash     black and white 30 times a second change the light at most once per second
strict    the light never saw a message that the guide does not allow, and stored nothing. Only the light, and in a search the two groups, got packets
"""
import logging
import subprocess
import sys
import time

from support import searches, small_net
from support.fake_govee import kelvin_rgb
from network_check import Recorder, Runner, check, failed, helper, wait  # noqa: E402

from v4.devices import network  # noqa: E402
from v4.devices.network import govee  # noqa: E402

log = []
logging.basicConfig(level=logging.DEBUG, format="%(message)s", handlers=[type("Keep", (logging.Handler,), {"emit": lambda self, record: log.append(record.getMessage())})()])


def changes(lamp, since, until=1e99):
    return [line for line in lamp.lines("got", since) if line[2] in ("colorwc", "turn", "brightness") and line[0] < until]


def still(*color):
    return lambda count, size: bytes(color)


# The guide's own examples
check("bytes: scan", govee.PROBE == ("239.255.255.250", 4001, b'{"msg":{"cmd":"scan","data":{"account_topic":"reserve"}}}', 4002))
check("bytes: turn, devStatus, colorwc", [govee.message("turn", value=0), govee.message("devStatus"), govee.message("colorwc", color={"r": 0, "g": 12, "b": 8}, colorTemInKelvin=7200)]
      == [b'{"msg":{"cmd":"turn","data":{"value":0}}}', b'{"msg":{"cmd":"devStatus","data":{}}}', b'{"msg":{"cmd":"colorwc","data":{"color":{"r":0,"g":12,"b":8},"colorTemInKelvin":7200}}}'])

lamp = small_net.Lamp("govee", 11, "H6076", "r=10", "g=20", "b=30", "brightness=60", "pace=0.12")
recorder = Recorder()
recorder.take()
found = helper(do="search")["found"]
asked = recorder.take()
check("search finds it", [(f["family"], f["address"], f["port"], f["name"], f["added"]) for f in found] == [("govee", lamp.address, 4003, "Govee H6076", False)], found)
odd = searches.wrong(recorder.last, small_net.SUBNET + "255")
check("a search asks only what is documented", not odd, odd or asked)
said = helper(do="add", family="govee", address=small_net.SUBNET + "99")
check("an address without a light", "LAN Control" in said.get("error", "") and not helper(do="lights")["lights"], said.get("error"))
said = helper(do="add", family="govee", address=lamp.address)
number = said.get("added")
check("added", number and said["lights"][0]["count"] == 1 and "store every color" in said["families"]["govee"]["warning"], said.get("error", number))
check("the warning says that a color chosen in Govee's app is replaced", "Govee's app" in said["families"]["govee"]["warning"])
serial = network.store.lights()[0]["serial"]
check("its number is not in the id", serial.replace(":", "").lower() not in number.lower() and serial.count(":") == 7, number)

recorder.take()
runner = Runner()
runner.pictures[number] = still(200, 100, 0)
wait(lambda: number in runner.lights, 3)
light = runner.lights[number]
check("color: as drawn, at its own brightness of 60%", wait(lambda: lamp.lines("show") and lamp.lines("show")[-1][2] == "783c00", 3), lamp.lines("show")[-1:])
check("only the light gets packets", wait(lambda: light.state == "Lit", 3) and (seen := recorder.take()) <= {lamp.address, "ARP " + lamp.address}, light.state)
runner.pictures[number] = still(0, 0, 0)
check("color: black is off", wait(lambda: not lamp.state()["on"], 4))

# Three at the same time: one with a moving picture, one that stands still, one that falls silent.
calm, gone = (small_net.Lamp("govee", place, "H6046", "r=10", "g=20", "b=30", "pace=0.12") for place in (12, 13))
ids = {other: helper(do="add", family="govee", address=other.address)["added"] for other in (calm, gone)}
runner.pictures.update({ids[calm]: still(9, 99, 200), ids[gone]: still(3, 4, 200)})
runner.pictures[number] = lambda count, size: bytes((count * 9 % 250, 255 - count * 9 % 250, 40))
wait(lambda: lamp.state()["on"] and calm.state()["b"] == gone.state()["b"] == 200, 6)
time.sleep(2)
silent, start = runner.lights[ids[gone]], time.monotonic()
gone.set("silent=1")
time.sleep(10)
moved = [line for line in changes(lamp, start, start + 10)]
check("pace: a moving picture", 9 <= len(moved) <= 11 and {line[2] for line in moved} == {"colorwc"}, f"{len(moved)} in 10 s")
check("pace: a still picture", not changes(calm, start) and len(calm.lines("got", start)) <= 2, calm.lines("got", start))
check("lost: silence is noticed", wait(lambda: silent.state == "Off or unreachable", 20 + start - time.monotonic()), f"{time.monotonic() - start:.1f} s")
for _ in range(3):  # another light has the port for the answers, so a question of this one has to wait
    with govee._answers:
        time.sleep(1.3)
    time.sleep(.6)
gone.set("silent=0")
runner.pictures[ids[gone]] = still(33, 44, 55)
times = [line[0] for line in lamp.lines("got") if line[2] != "scan"]
check("pace: never close together", min(b - a for a, b in zip(times, times[1:])) >= .12, f"{min(b - a for a, b in zip(times, times[1:])):.3f} s at least")
runner.pictures[number] = lambda count, size: bytes([255 * (count % 2)] * 3)
time.sleep(1.5)
start = time.monotonic()
time.sleep(4)
flashes = lamp.lines("show", start)
check("flash", len(flashes) <= 5, f"{len(flashes)} changes in 4 s")

runner.pictures[number] = still(1, 2, 250)
wait(lambda: lamp.state()["b"] == 250, 4)
time.sleep(1.5)
lamp.set("lose=1")
runner.pictures[number] = still(250, 2, 1)
check("lost: the color arrives after all", wait(lambda: lamp.state()["r"] == 250, 3))
check("lost: lit again by itself", wait(lambda: silent.state == "Lit" and gone.state()["g"] == 44, 35))
time.sleep(1)
lamp.set("lose=1")
runner.close()
now = lamp.state()
check("back: its color", (now["on"], now["r"], now["g"], now["b"], now["brightness"], now["kelvin"]) == (1, 10, 20, 30, 60, 0), now)


def again(*before):
    """What the light shows after we lit it once more, when it began with these values."""
    for line in before:
        lamp.set(line)
    runner = Runner()
    runner.pictures[number] = still(200, 0, 0)
    lit = wait(lambda: lamp.state()["r"] == 200 and lamp.state()["on"], 6)
    runner.close()
    return lit, lamp.state()


lit, now = again("on=1", "kelvin=2700")
check("back: a white", lit and (now["on"], now["kelvin"]) == (1, 2700), now)
lit, now = again("r=5", "g=6", "b=7", "on=0")
check("back: off", lit and (now["on"], now["r"], now["g"], now["b"]) == (0, 5, 6, 7), now)

lamp.set("on=1")
runner = Runner()
runner.pictures[number] = still(0, 200, 0)
wait(lambda: lamp.state()["g"] == 200 and number in runner.lights and runner.lights[number].state == "Lit", 6)
time.sleep(1.5)  # until it has been seen that the color arrived
lamp.set("on=0")
time.sleep(.2)
runner.lights[number].looked = 0.
time.sleep(4)
off, said = not lamp.state()["on"], runner.lights[number].state
runner.close()
check("user: switched off, it stays off", off and not lamp.state()["on"] and "off" in said.lower(), said)
lamp.set("stale=7200")
runner = Runner()
runner.pictures[number] = still(200, 200, 200)
lit = wait(lambda: lamp.state()["b"] == 200 and number in runner.lights and runner.lights[number].known.on, 8)
time.sleep(1)
runner.lights[number].looked = time.monotonic()  # so that the next message is the color, which gets lost
lamp.set("lose=1")
runner.pictures[number] = still(9, 9, 200)
came = wait(lambda: (lamp.state()["r"], lamp.state()["b"]) == (9, 200), 6)
said = runner.lights[number].state
runner.close()
check("user: a lost color after a white is nobody's choice", lit and came and said == "Lit", (lit, came, said))
lit, now = again("on=1", "r=255", "g=0", "b=0")
check("told both: red stays red", lit and (now["r"], now["g"], now["b"], now["kelvin"]) == (255, 0, 0, 0), now)
lamp.set("stale=0")
whites = {kelvin: [int(255 * c + .5) for c in kelvin_rgb(kelvin)] for kelvin in range(2000, 9001, 100)}
check("told both: whites", all(govee.white(color, kelvin) for kelvin, color in whites.items()) and not any(
    govee.white(color, 7200) for color in ([255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 0], [0, 255, 255], [255, 0, 255], [255, 137, 14])))

lamp.set("on=1")
lamp.set("kelvin=2700")
code = ("import sys, time; sys.path[:0] = ['.', 'tests']; import network_check as n; r = n.Runner(); "
        f"r.pictures[{number!r}] = lambda c, s: bytes((0, 0, 99)); time.sleep(60)")
process = subprocess.Popen([sys.executable, "-c", code])
lit = wait(lambda: lamp.state()["b"] == 99, 8)
process.kill()
process.wait()
left = lamp.state()["b"] == 99
lit2, now = again()
check("back: after a kill", lit and left and lit2 and (now["on"], now["kelvin"]) == (1, 2700), now)

lamp.set("kelvin=2700")
lit, (lit2, now) = small_net.crash([number], (0, 0, 99), lambda: lamp.state()["b"] == 99, True), again()
check("crash: and a reboot, it has back what it showed", lit and lit2 and (now["on"], now["kelvin"]) == (1, 2700), now)
lit, (lit2, now) = small_net.crash([number], (0, 0, 99), lambda: lamp.state()["b"] == 99, True), again("r=5", "g=60", "b=7")
check("crash: what its user chose since then stays", lit and lit2 and [now[c] for c in "rgb"] == [5, 60, 7], now)

# A light that tells a color it was not given: some may round it
lamp.set("kelvin=2700")
runner = Runner()
runner.pictures[number] = still(77, 0, 0)
wait(lambda: lamp.state()["r"] == 77, 6)
light = runner.lights[number]
start = time.monotonic()
for _ in range(50):
    lamp.set("r=70")
    time.sleep(.1)
again_ = [line for line in changes(lamp, start) if line[2] == "colorwc"]
check("lost: no more than 2 repeats", 1 <= len(again_) <= 2, len(again_))
runner.close()

said = [line for one in (lamp, calm, gone) for kind in ("wrong", "stored") for line in one.lines(kind)]
check("strict: nothing that the guide does not allow", not said, said[:3])
check("strict: only three commands", {line[2] for line in lamp.lines("got")} == {"scan", "turn", "colorwc", "devStatus"}, {line[2] for line in lamp.lines("got")})
check("private: neither number nor address is logged", log and serial not in str(log) and lamp.address not in str(log), log[:3])
recorder.stop = True
small_net.end("Govee", failed)
