#!/usr/bin/env python3
"""Checks the Nanoleaf lights of v4/devices/network/nanoleaf.py against pretended ones:  python3 tests/network_nanoleaf_check.py

The lights are support/fake_nanoleaf.py. Someone else wrote it from Nanoleaf's documents, without seeing the driver, so agreement means
that two readers of the documents agree. It does not show that a real light does. The network is support/small_net.py; nothing leaves
this computer.

Pass criteria, written before the first run:
search    finds each light with its name and port
pairing   without the button it is refused with what to do and nothing is kept; with it the light can be added, and only once per press
bytes     the frame for the three panels of Nanoleaf's example has its bytes, apart from our own fade of 0.1 s
place     the panels lie as positionData says, with y up; the controller of Shapes is not one of them; turned by 90 degrees counter-clockwise
          the first panel of Canvas, the one furthest right, is the one furthest down
color     each panel and each LED of a strip has exactly the color that was drawn for it; brightness is never touched; no "on" for one that is on
pace      with a picture that moves 40 times a second, never more than ten frames in any second, and more than 70 in 10 s; a strip of
          300 LEDs gets no more packets than that either; a still picture only comes again every 2 s
lost      a lost frame arrives within 3 s although the picture stands still; a silent light is "Off or unreachable" within 25 s, then lit again
user      what the user chooses in Nanoleaf's app meanwhile is what the light shows after release(); switched off there, it stays off
user too  (added on 25 December 2026) a scene chosen in the app stays, and a light switched off stays off, also when the connection is lost and comes back
says      (added on 25 December 2026) within 6 s the app says of both what was done there: a choice in another app, and switched off
crash     (added on 25 December 2026) killed, and the computer started again: the lights still get back what they showed before us; what the user
          chose while the app was dead is what they keep
back      release() gives back the effect, a color, a white and off, and also after kill -9 and one more run
strict    the light never saw a request or frame that the documents do not allow, and stored nothing. Only the lights, and in a search
          the group and the broadcast address, got packets
packets   (added on 25 December 2026) the limit of ten a second holds for packets: 300 LEDs drawn 3 times without a pause leave as 6 packets,
          each at least 0.1 s after the one before
stranger  (added on 25 December 2026) something else that has taken over the address, with another hardware address, never gets the key, neither
          when a light starts nor when it comes back, nor when its lights are listed again; the light says so
removed   (added on 25 December 2026) removing a light ends its key in the light, after the light has back what it showed; one that can't be reached
          is removed all the same, and the answer says that its key stays valid there
private   neither the key nor the address nor the serial number is logged or in the id
"""
import json
import logging
import subprocess
import sys
import time

from support import searches, small_net
from network_check import Recorder, Runner, check, failed, helper, wait  # noqa: E402

from v4.devices import network  # noqa: E402
from v4.devices.network import nanoleaf  # noqa: E402

log = []
logging.basicConfig(level=logging.DEBUG, format="%(message)s", handlers=[type("Keep", (logging.Handler,), {"emit": lambda self, record: log.append(record.getMessage())})()])


def still(*color):
    return lambda count, size: bytes(color) * (size // 3)


def spread(count, size, shift=0):
    """Another color for each light."""
    return b"".join(bytes(((i * 37 + shift) % 256, (i * 91 + 60) % 256, (i * 13 + 5) % 256)) for i in range(size // 3))


def frames(lamp, since=0., until=1e99):
    return [line for line in lamp.lines("got", since) if line[2] == "frame" and line[0] < until]


def http(lamp, since=0.):
    return [line[3] for line in lamp.lines("got", since) if line[2] == "http"]


class Socket:
    def __init__(self):
        self.times = []

    def send(self, data):
        self.data = data
        self.times.append(time.monotonic())


light = nanoleaf.Light({"family": "nanoleaf", "id": "x", "name": "x", "count": 3, "length": 60, "parts": [374, 651, 235]})
light.udp, light.packets, light.on = Socket(), 1, True
light.show(bytes((255, 0, 255, 255, 255, 0, 0, 255, 255)))
example = bytes.fromhex("0003 0176 FF00FF00 000C 028B FFFF0000 0080 00EB 00FFFF00 01C3")  # with fades of 12, 128 and 451
ours = bytearray(example)
for at in (8, 16, 24):
    ours[at:at + 2] = b"\0\1"
check("bytes: Nanoleaf's example", light.udp.data == bytes(ours), light.udp.data.hex(" "))

many = nanoleaf.Light({"family": "nanoleaf", "id": "x", "name": "x", "count": 300, "length": 5000, "parts": list(range(300))})
many.udp, many.packets, many.on = Socket(), 2, True
for _ in range(3):
    many.show(bytes(900))
gaps = [b - a for a, b in zip(many.udp.times, many.udp.times[1:])]
check("packets: ten a second", len(gaps) == 5 and min(gaps) >= .1, f"{min(gaps):.3f} s at least")

lamps = {"canvas": small_net.Lamp("nanoleaf", 11, "canvas", "brightness=60", "name=Wall"), "shapes": small_net.Lamp("nanoleaf", 12, "shapes", "hue=200", "sat=50"),
         "panels": small_net.Lamp("nanoleaf", 13, "panels", "ct=2700", "on=0"), "strip": small_net.Lamp("nanoleaf", 14, "strip", "zones=300", "select=Forest")}
recorder = Recorder()
recorder.take()
found = {f["address"]: f for f in helper(do="search")["found"]}
asked = recorder.take()
check("search finds them", {a: (f["name"], f["port"], f["added"]) for a, f in found.items()} == {
    lamp.address: (name, 16021, False) for lamp, name in zip(lamps.values(), ("Wall", "Pretended shapes", "Pretended panels", "Pretended strip"))}, found)
odd = searches.wrong(recorder.last, small_net.SUBNET + "255")
check("a search asks only what is documented", not odd, odd or asked)
said = helper(do="add", family="nanoleaf", address=lamps["canvas"].address)
check("pairing: refused without the button", said.get("error") == nanoleaf.HINT and not network.store.doors(), said.get("error"))
ids, entries = {}, {}
for name, lamp in lamps.items():
    lamp.set("button=1")
    said = helper(do="add", family="nanoleaf", address=lamp.address)
    one, = said.get("choose") or sys.exit(f"  FAIL {name}: {said}")
    helper(do="choose", family="nanoleaf", address=lamp.address, ids=[one["id"]])
    ids[name] = one["id"]
    entries[name] = next(entry for entry in network.store.lights() if entry["id"] == ids[name])
check("pairing: with it", [entries[n]["count"] for n in lamps] == [6, 4, 6, 300] and all(len(lamp.state()["tokens"]) == 1 for lamp in lamps.values()), [entries[n]["count"] for n in lamps])
check("private: ids", not any(entry["serial"] in entry["id"] or entry["address"] in entry["id"] for entry in entries.values()))


class Web:
    def __init__(self, layout):
        self.layout = layout

    def ask(self, *what):
        return {"manufacturer": "Nanoleaf", "serialNo": "S1", "panelLayout": self.layout}


layout = [{"panelId": n, "x": x, "y": y, "o": 0, "shapeType": kind} for n, x, y, kind in ((46095, 250, 100, 3), (9489, 150, 100, 2), (19479, 150, 250, 2), (0, 9, 9, 12))]
up, turned = (nanoleaf.About(Web({"globalOrientation": {"value": angle}, "layout": {"positionData": layout}}), "12345678").panels() for angle in (0, 90))
check("place", up == {46095: [375., -150.], 9489: [225., -150.], 19479: [225., -375.]} and max(turned, key=lambda n: turned[n][1]) == 46095, (up, turned))
check("place: no controller", 0 not in entries["shapes"]["parts"] and entries["canvas"]["parts"] == [46095, 9489, 22817, 31391, 26038, 19479])


def shown(name, picture):
    """Whether the light shows this, at the brightness that the user gave it."""
    now = lamps[name].state()
    return now["on"] == 1 and now["show"] == "".join("%02x" % int(c / 255 * now["brightness"] / 100 * 255 + .5) for c in picture)


def asked_for(lamp, what, since=0.):
    return [one for one in http(lamp, since) if what in json.dumps(one["body"])]


keys = "colorMode", "select", "on", "brightness", "hue", "sat", "ct"
start = {name: {key: lamp.state()[key] for key in keys} for name, lamp in lamps.items()}
recorder.take()
runner = Runner()
for name in lamps:
    runner.pictures[ids[name]] = spread
wait(lambda: len(runner.lights) == len(lamps), 3)
lights = {name: runner.lights[ids[name]] for name in lamps}
for name in lamps:
    size = 3 * entries[name]["count"]
    check(f"color: {name}", wait(lambda: shown(name, spread(0, size)), 5), lamps[name].state()["show"][:48])
check("color: on only for the one that was off", [len(asked_for(lamp, '"on"')) for lamp in lamps.values()] == [0, 0, 1, 0])
check("only the lights get packets", (seen := recorder.take()) <= {who for lamp in lamps.values() for who in (lamp.address, "ARP " + lamp.address)}, seen)
for name in ("canvas", "strip"):
    runner.pictures[ids[name]] = lambda count, size: spread(count, size, 3 * count)
time.sleep(2)
lamps["panels"].set("silent=1")
mark = time.monotonic()
time.sleep(10)
for name, least in (("canvas", 70), ("strip", 70)):
    times = [line[0] for line in frames(lamps[name], mark, mark + 10)]
    most = max(sum(at <= other < at + 1 for other in times) for at in times)
    check(f"pace: moving, {name}", most <= 10 and len(times) > least, f"{len(times)} in 10 s, at most {most} in one second")
check("pace: still", 4 <= len(frames(lamps["shapes"], mark, mark + 10)) <= 6, len(frames(lamps["shapes"], mark, mark + 10)))
check("lost: silence is noticed", wait(lambda: lights["panels"].state == "Off or unreachable", 25 + mark - time.monotonic()), f"{time.monotonic() - mark:.1f} s")
lamps["panels"].set("silent=0")
for name in ("canvas", "strip"):
    lamps[name].set("lose=1")
    runner.pictures[ids[name]] = still(9, 250, 9)
check("lost: arrives after all", wait(lambda: shown("canvas", [9, 250, 9] * 6) and shown("strip", [9, 250, 9] * 300), 3))
check("lost: lit again by itself", wait(lambda: lights["panels"].state == "Lit" and shown("panels", spread(0, 18)), 35))
check("color: brightness is not touched", not any(asked_for(lamp, "brightness") for lamp in lamps.values()))

said = [(name, line[2]) for name, lamp in lamps.items() for kind in ("wrong", "stored") for line in lamp.lines(kind)]
check("strict: nothing that the documents do not allow", not said, said[:3])
mark = time.monotonic()
lamps["shapes"].set("hue=77")   # the user chooses a color in Nanoleaf's app
lamps["canvas"].set("on=0")     # and switches this one off
lights["shapes"].looked = lights["canvas"].looked = 0.
states = "Shows what was chosen in another app", "Switched off"
seen = wait(lambda: (lights["shapes"].state, lights["canvas"].state) == states, 6)
check("user: the app says what was done elsewhere", seen, (lights["shapes"].state, lights["canvas"].state))
check("user: switched off", lights["canvas"].state == "Switched off" and not lamps["canvas"].state()["on"], lights["canvas"].state)
time.sleep(1)
runner.close()
start["shapes"].update(hue=77)
start["canvas"].update(on=0)


def wrong(names=tuple(lamps)):
    now = {name: {key: lamps[name].state()[key] for key in keys} for name in names}
    return {name: now[name] for name in names if any(now[name][key] != start[name][key] for key in keys[:4]) or now[name]["colorMode"] == "hs"
            and (now[name]["hue"], now[name]["sat"]) != (start[name]["hue"], start[name]["sat"]) or now[name]["colorMode"] == "ct" and now[name]["ct"] != start[name]["ct"]}


check("back, and user: all as before", not wrong(), wrong())
late = [line for name, lamp in lamps.items() for kind in ("wrong", "stored") for line in lamp.lines(kind, mark) if (name, line[2]) != ("shapes", "a frame, but extControl is not active")]

code = ("import sys, time; sys.path[:0] = ['.', 'tests']; import network_check as n; r = n.Runner(); "
        f"r.pictures.update(dict.fromkeys({[ids[n] for n in ('strip', 'panels', 'shapes')]!r}, lambda c, s: bytes((0, 0, 99)) * (s // 3))); time.sleep(60)")
process = subprocess.Popen([sys.executable, "-c", code])
lit = wait(lambda: shown("strip", [0, 0, 99] * 300) and shown("panels", [0, 0, 99] * 6) and shown("shapes", [0, 0, 99] * 4), 9)
process.kill()
process.wait()
left = len(wrong()) == 3
runner = Runner()
runner.pictures.update(dict.fromkeys((ids[n] for n in ("strip", "panels", "shapes")), still(1, 200, 3)))
wait(lambda: shown("strip", [1, 200, 3] * 300) and shown("panels", [1, 200, 3] * 6) and shown("shapes", [1, 200, 3] * 4), 6)
time.sleep(.5)
runner.close()
check("back: after a kill", lit and left and not wrong(), wrong())
some = "strip", "panels", "shapes"
for chosen in (False, True):
    lit = small_net.crash([ids[n] for n in some], (0, 0, 99), lambda: all(shown(n, [0, 0, 99] * entries[n]["count"]) for n in some), True)
    if chosen:
        lamps["shapes"].set("select=Forest")
    runner = Runner()
    runner.pictures.update(dict.fromkeys((ids[n] for n in some), still(1, 200, 3)))
    lit = lit and wait(lambda: all(shown(n, [1, 200, 3] * entries[n]["count"]) for n in some), 6)
    time.sleep(.5)
    runner.close()
    if chosen:
        check("crash: what its user chose since then stays", lit and lamps["shapes"].state()["select"] == "Forest" and not wrong(["strip", "panels"]), lamps["shapes"].state()["select"])
    else:
        check("crash: and a reboot, all have back what they showed", lit and not wrong(), wrong())
said = late + [line for lamp in lamps.values() for kind in ("wrong", "stored") for line in lamp.lines(kind, mark) if "extControl is not active" not in str(line)]
check("strict: also afterwards", not said, said[:3])
keyring = [network.store.key(entry["door"])["key"] for entry in entries.values()]
check("private: key, address and serial number are not logged", log and not any(secret in str(log) for entry in entries.values() for secret in (entry["serial"], entry["address"], *keyring)), log[:3])

runner = Runner()
runner.pictures.update(dict.fromkeys((ids["shapes"], ids["canvas"]), still(5, 5, 200)))
lit = wait(lambda: shown("shapes", [5, 5, 200] * 4) and shown("canvas", [5, 5, 200] * 6), 6)
time.sleep(1)
one, two = (runner.lights[ids[name]] for name in ("shapes", "canvas"))
lamps["shapes"].set("select=Forest")
lamps["canvas"].set("on=0")
time.sleep(.2)
one.looked = two.looked = 0.
time.sleep(5)
chosen = lamps["shapes"].state()["select"], lamps["canvas"].state()["on"]
for name in ("shapes", "canvas"):
    lamps[name].set("silent=1")
one.looked = two.looked = 0.
lost = wait(lambda: one.state == two.state == "Off or unreachable", 15)
for name in ("shapes", "canvas"):
    lamps[name].set("silent=0")
wait(lambda: one.online and two.online, 15)
time.sleep(3)
later = lamps["shapes"].state()["select"], lamps["canvas"].state()["on"]
runner.close()
ended = lamps["shapes"].state()["select"], lamps["canvas"].state()["on"]
check("user too: a scene and off stay", lit and lost and chosen == later == ended == ("Forest", 0), (chosen, later, ended))

# Removing two lights that are lit: one that answers, one that does not
runner = Runner()
runner.pictures.update(dict.fromkeys((ids["strip"], ids["panels"]), still(5, 5, 200)))
lit = wait(lambda: shown("strip", [5, 5, 200] * 300) and shown("panels", [5, 5, 200] * 6), 6)
said = helper(do="remove", id=ids["strip"])
now = lamps["strip"].state()
check("removed: the key is ended", lit and not now["tokens"] and "problem" not in said and ids["strip"] not in [one["id"] for one in said["lights"]], said.get("problem", now["tokens"]))
check("removed: it has back what it showed", now["select"] == start["strip"]["select"], now["select"])
lamps["panels"].set("silent=1")
said = helper(do="remove", id=ids["panels"])
check("removed: also one that is off", "key" in said.get("problem", "") and ids["panels"] not in [one["id"] for one in said["lights"]] and entries["panels"]["door"] not in network.store.doors(), said.get("problem"))
runner.close()

# Something else takes over the addresses of the other two: another light with another hardware address, that knows no key
for name in ("canvas", "shapes"):
    lamps[name].process.kill()
runner = Runner()  # it starts while nothing is there
runner.pictures.update(dict.fromkeys((ids["canvas"], ids["shapes"]), still(5, 5, 200)))
time.sleep(1)
small_net.run(*small_net.THERE, "ip", "link", "set", "lan1", "address", "02:00:00:00:00:99")
small_net.run("ip", "neigh", "flush", "dev", "lan0")
others = [small_net.Lamp("nanoleaf", 11, "canvas"), small_net.Lamp("nanoleaf", 12, "shapes")]
wait(lambda: all("Another" in runner.lights[ids[name]].state for name in ("canvas", "shapes")), 12)
states = [runner.lights[ids[name]].state for name in ("canvas", "shapes")]
runner.close()
listed = helper(do="add", family="nanoleaf", address=lamps["canvas"].address)
got = [line for other in others for line in other.lines("got") if any(key in str(line) for key in keyring)]
check("stranger: never gets the key", not got and all("Another" in state for state in states) and "Another" in listed.get("error", ""), (len(got), states, listed.get("error")))
recorder.stop = True
small_net.end("Nanoleaf", failed)
