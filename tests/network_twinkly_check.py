#!/usr/bin/env python3
"""Checks the Twinkly lights of v4/devices/network/twinkly.py against pretended ones:  python3 tests/network_twinkly_check.py

The lights are support/fake_twinkly.py. Someone else wrote it from the documents of the xled project, without seeing the driver, so
agreement means that two readers of them agree. It does not show that a real light does. The network is support/small_net.py; nothing
leaves this computer.

Pass criteria, written before the first run:
bytes     the parts of a frame for 750 RGB LEDs are 900, 900 and 450 bytes, numbered from 0, as in the document
search    finds each light with its name; adding it says that Twinkly's app is logged out
place     the LEDs lie where the light says, the highest y at the top; without places it is a strip whose length is said to be assumed
color     each LED has exactly the color that was drawn for it, on every generation and with a white LED; brightness is never touched
pace      a picture that moves 60 times a second gives at least 80% of the rate that the light tells, by the usual time from
          one to the next (a computer that stands still for a moment may cost some: 70% must come), and never more than one frame above it
          in any second; a still picture comes again before the light goes back by itself
lost      a silent light is "Off or unreachable" within 25 s and is lit again by itself; a lost frame arrives within 1.5 s
login     it is renewed before it runs out, without a break
user      when another app logs in we say so and send nothing more, for at least the 40 s until the end of this check, and don't change what
          that app shows; switched off by its button the light stays off
user too  (added on 25 December 2026) an effect chosen at the light stays, and a light switched off stays off, also when the connection is lost
          and comes back; a light that went back to its movie for want of frames is lit again
says      (added on 25 December 2026) then the app says why: chosen in another app, or switched off
crash     (added on 25 December 2026) killed, and the computer started again: an effect or off that the user chose while the app was dead stays. The
          light itself went back to its movie, which can't be told from a chosen one: that stays too, and the warning says so
back      release() gives back the mode from before: movie, color, effect and off; also after kill -9 and one more run
strict    the light never saw a request or frame that the documents do not allow, and stored nothing; only login, verify and led/mode were ever
          changed. Only the lights, and in a search the group and the broadcast address, got packets
private   neither token nor address nor hardware address is logged or in the id
"""
import logging
import subprocess
import sys
import time

from support import searches, small_net
from network_check import Recorder, Runner, check, failed, helper, wait  # noqa: E402

from v4.devices import network  # noqa: E402
from v4.devices.network import twinkly  # noqa: E402

log = []
logging.basicConfig(level=logging.DEBUG, format="%(message)s", handlers=[type("Keep", (logging.Handler,), {"emit": lambda self, record: log.append(record.getMessage())})()])


def still(*color):
    return lambda count, size: bytes(color) * (size // 3)


def spread(count, size, shift=0):
    """Another color for each LED."""
    return b"".join(bytes(((i * 37 + shift) % 256, (i * 91 + 60) % 256, (i * 13 + 5) % 256)) for i in range(size // 3))


def http(lamp, since=0.):
    return [line[3] for line in lamp.lines("got", since) if line[2] == "http"]


def logins(lamp, since=0.):
    return sum(one["path"].endswith("/login") for one in http(lamp, since))


parts = twinkly.packets(3, bytes(range(8)), 750, bytes(2250))
check("bytes: parts of a frame", [(part[:12].hex(), len(part) - 12) for part in parts] == [("030001020304050607" + "0000" + n, size) for n, size in (("00", 900), ("01", 900), ("02", 450))])

lamps = {"first": small_net.Lamp("twinkly", 11, "gen1", "layout=none", "expires=60", "mode=off", "name=Tree"),
         "old": small_net.Lamp("twinkly", 12, "gen2old", "layout=3d", "mode=effect"), "new": small_net.Lamp("twinkly", 13, "gen2", "leds=400", "mode=color", "brightness=60"),
         "white": small_net.Lamp("twinkly", 14, "rgbw", "layout=none"), "shared": small_net.Lamp("twinkly", 15, "gen2")}
recorder = Recorder()
recorder.take()
found = {f["address"]: f for f in helper(do="search")["found"]}
asked = recorder.take()
check("search finds them", set(found) == {lamp.address for lamp in lamps.values()} and all(f["name"].startswith("Twinkly_") and f["port"] == 80 for f in found.values()), len(found))
odd = searches.wrong(recorder.last, small_net.SUBNET + "255")
check("a search asks only what is documented", not odd, odd or asked)
ids, entries, facts = {}, {}, {}
for name, lamp in lamps.items():
    said = helper(do="add", family="twinkly", address=lamp.address)
    ids[name] = said.get("added") or sys.exit(f"  FAIL {name}: {said}")
    entries[name] = next(entry for entry in network.store.lights() if entry["id"] == ids[name])
    facts[name] = next(shown["facts"] for shown in said["lights"] if shown["id"] == ids[name])
check("added", [entries[n]["count"] for n in lamps] == [105, 250, 400, 210, 250] and "logged out" in said["families"]["twinkly"]["hint"])
check("a second search knows them", all(f["added"] for f in helper(do="search")["found"]))
points = [led.points[0] for led in network.light.place(entries["new"]).leds]
check("place", min(points, key=lambda p: p[1] * 1000 + p[0]) == points[0] and points[9][1] > points[0][1] and points[9][1] == points[10][1] and points[399][0] > points[0][0], points[:2])
check("place: assumed for a strip", "assumed" in str([fact for fact in facts["first"] if fact[0] == "Length"]) and "assumed" in str(facts["new"]), facts["first"][-1])


def shown(name, picture):
    now = lamps[name].state()
    return now["mode"] == "rt" and now["show"] == "".join("%02x" % int(c / 255 * now["brightness"] / 100 * 255 + .5) for c in picture)


keys = "mode", "brightness"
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
check("only the lights get packets", (seen := recorder.take()) <= {who for lamp in lamps.values() for who in (lamp.address, "ARP " + lamp.address)}, seen)
runner.pictures[ids["new"]] = runner.pictures[ids["white"]] = lambda count, size: spread(count, size, 3 * count)
lamps["shared"].set("login=1")  # Twinkly's app
lamps["shared"].set("mode=effect")
lights["shared"].looked = 0.
taken = time.monotonic()
check("user: another app is noticed", wait(lambda: "Another app" in lights["shared"].state, 3), lights["shared"].state)
time.sleep(1)
lamps["old"].set("silent=1")
mark = time.monotonic()
time.sleep(8)
for name, each in (("new", 2), ("white", 1)):  # 1200 and 840 bytes
    times = [line[0] for line in lamps[name].lines("got", mark) if line[2] == "frame" and line[0] < mark + 8][::each]
    most, usual = max(sum(at <= other < at + 1 for other in times) for at in times), sorted(y - x for x, y in zip(times, times[1:]))[len(times) // 2]
    check(f"pace: moving, {name}", usual <= 1 / (.8 * 24) and .7 * 24 * 8 <= len(times) and most <= 25,
          f"{1000 * usual:.0f} ms from one to the next, {len(times) / 8:.1f} a second, at most {most}, told 24")
check("pace: still", lamps["first"].state()["mode"] == "rt" and 8 <= len([line for line in lamps["first"].lines("got", mark) if line[2] == "frame"]) <= 14)
check("lost: silence is noticed", wait(lambda: lights["old"].state == "Off or unreachable", 25 + mark - time.monotonic()), f"{time.monotonic() - mark:.1f} s")
lamps["old"].set("silent=0")
time.sleep(1.3)
lamps["first"].set("lose=1")
runner.pictures[ids["first"]] = still(9, 250, 9)
check("lost: arrives after all", wait(lambda: shown("first", [9, 250, 9] * 105), 1.5))
check("lost: lit again by itself", wait(lambda: lights["old"].state == "Lit" and shown("old", spread(0, 750)), 35))
lamps["white"].set("on=0")
lights["white"].looked = 0.
check("user: switched off", wait(lambda: lights["white"].state == "Switched off", 3))
mark = time.monotonic()
time.sleep(1.5)
check("user: stays off", lamps["white"].state()["mode"] == "off" and not [line for line in lamps["white"].lines("got", mark) if line[2] == "frame"])
check("login: renewed", wait(lambda: logins(lamps["first"]) == 3, 45) and shown("first", [9, 250, 9] * 105), logins(lamps["first"]))  # one was for adding it
time.sleep(max(0, taken + 40 - time.monotonic()))
late = [line for line in lamps["shared"].lines("got", taken + 2)]
check("user: the other app is left alone", not late and lamps["shared"].state()["mode"] == "effect", late[:2])
runner.close()
start["white"]["mode"], start["shared"]["mode"] = "off", "effect"


def wrong():
    now = {name: {key: lamp.state()[key] for key in keys} for name, lamp in lamps.items()}
    return {name: now[name] for name in lamps if now[name] != start[name]}


check("back, and user: all as before", not wrong(), wrong())
code = ("import sys, time; sys.path[:0] = ['.', 'tests']; import network_check as n; r = n.Runner(); "
        f"r.pictures.update(dict.fromkeys({[ids[n] for n in ('first', 'old', 'new')]!r}, lambda c, s: bytes((0, 0, 99)) * (s // 3))); time.sleep(60)")
process = subprocess.Popen([sys.executable, "-c", code])
lit = wait(lambda: all(shown(n, [0, 0, 99] * entries[n]["count"]) for n in ("first", "old", "new")), 9)
process.kill()
process.wait()
alone = wait(lambda: all(lamps[n].state()["mode"] == "movie" for n in ("first", "old", "new")), 5)
runner = Runner()
runner.pictures.update(dict.fromkeys((ids[n] for n in ("first", "old", "new")), still(1, 200, 3)))
wait(lambda: all(shown(n, [1, 200, 3] * entries[n]["count"]) for n in ("first", "old", "new")), 6)
runner.close()
check("back: after a kill", lit and alone and not wrong(), wrong())

runner = Runner()
runner.pictures.update(dict.fromkeys((ids[n] for n in ("first", "old", "new")), still(1, 200, 3)))
lit = wait(lambda: all(shown(n, [1, 200, 3] * entries[n]["count"]) for n in ("first", "old", "new")), 6)
time.sleep(1)
one, two, three = (runner.lights[ids[n]] for n in ("first", "old", "new"))
lamps["first"].set("mode=effect")
lamps["old"].set("mode=off")
lamps["new"].set("mode=movie")
time.sleep(.2)
one.looked = two.looked = three.looked = 0.
time.sleep(3)
chosen = [lamps[n].state()["mode"] for n in ("first", "old", "new")]
check("says: why it is left alone", (one.state, two.state, three.state) == ("Shows what was chosen in another app", "Switched off", "Lit"), (one.state, two.state, three.state))
for n in ("first", "old", "new"):
    lamps[n].set("silent=1")
one.looked = two.looked = three.looked = 0.
lost = wait(lambda: {one.state, two.state, three.state} == {"Off or unreachable"}, 15)
time.sleep(3)
for n in ("first", "old", "new"):
    lamps[n].set("silent=0")
wait(lambda: one.online and two.online and three.online, 15)
time.sleep(2)
later = [lamps[n].state()["mode"] for n in ("first", "old", "new")]
runner.close()
ended = [lamps[n].state()["mode"] for n in ("first", "old")]
check("user too: an effect and off stay, a movie does not", lit and lost and chosen == later == ["effect", "off", "rt"] and ended == ["effect", "off"], (chosen, later, ended))
some = "first", "old", "new"
for n in some:
    lamps[n].set("mode=color")
lit = small_net.crash([ids[n] for n in some], (0, 0, 99), lambda: all(shown(n, [0, 0, 99] * entries[n]["count"]) for n in some), True)
fell = wait(lambda: all(lamps[n].state()["mode"] == "movie" for n in some), 5)
lamps["first"].set("mode=effect")
lamps["old"].set("mode=off")
runner = Runner()
runner.pictures.update(dict.fromkeys((ids[n] for n in some), still(1, 200, 3)))
lit2 = wait(lambda: all(shown(n, [1, 200, 3] * entries[n]["count"]) for n in some), 6)
runner.close()
now = [lamps[n].state()["mode"] for n in some]
check("crash: what its user chose since then stays", lit and fell and lit2 and now == ["effect", "off", "movie"], now)
check("crash: the warning says what a movie means", "movie" in getattr(twinkly, "WARNING", ""))
said = [(name, line[2]) for name, lamp in lamps.items() for kind in ("wrong", "stored") for line in lamp.lines(kind)]
check("strict: nothing that the documents do not allow", not said, said[:3])
changed = {one["path"] for lamp in lamps.values() for one in http(lamp) if one["method"] != "GET"}
check("strict: only the login and the mode", changed == {"/xled/v1/login", "/xled/v1/verify", "/xled/v1/led/mode"}, changed)
tokens = {line[3]["token"] for lamp in lamps.values() for line in lamp.lines("got") if line[2] == "frame"}
secrets = [*tokens, *(entry[key] for entry in entries.values() for key in ("serial", "address")), *(fact[1] for f in facts.values() for fact in f if fact[0] == "Hardware address")]
check("private", log and len(secrets) > 15 and not any(secret in str(log) + str(list(ids.values())) for secret in secrets), log[:2])
recorder.stop = True
small_net.end("Twinkly", failed)
