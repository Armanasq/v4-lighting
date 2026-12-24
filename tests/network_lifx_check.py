#!/usr/bin/env python3
"""Checks the LIFX lights of v4/devices/network/lifx.py against pretended ones:  python3 tests/network_lifx_check.py

The lights are support/fake_lifx.py. Someone else wrote it from LIFX's documents, without seeing the driver, so agreement means that
two readers of the documents agree. It does not show that a real light does. The network is support/small_net.py; nothing leaves this
computer.

Pass criteria, written before the first run:
bytes     header and SetColor are the 49 bytes that LIFX works out in "Encoding a packet"
search    finds each light with its name; a switch is refused, and nothing is saved for it; the text says "store every color";
          the serial number is in neither the id nor the log
color     every zone of each kind has the color that was drawn for it, by LIFX's own formula for hue, saturation, brightness; a white
          lamp gets the brightness and its own white; black is dark; no power message to a light that is on
place     the first LED of a tile that hangs upside down is at its lower right corner, turned left at the left below, turned right at the
          right above (LIFX's rotated_index), and a tile with a higher user_y is further up
pace      a picture that moves 30 times a second makes 9 to 11 changes in 10 s, each fading for a second; a still one makes none
one       no light ever gets a request while it works on another one, also when it takes 0.3 s, or an answer is lost
lost      a lost message arrives within 3 s although the picture stands still; a silent light is "Off or unreachable" within 20 s
effect    a light that runs an effect of its own is left alone and says so; when the effect ends it is lit within 35 s
back      release() gives back every zone, the white and off, also after kill -9 and one more run
user      (added on 25 December 2026) switched off elsewhere it stays off, also when the connection is lost and comes back, and at the end
crash     (added on 25 December 2026) killed, and the computer started again: bulb, white, zones and tiles still get back what they showed
          before us; what the user chose while the app was dead is what a light keeps
chosen    (added on 25 December 2026) an effect that the user starts while we light the light goes on, and the light says why
flash     black and white 30 times a second change the light at most once per second
damaged   (added on 25 December 2026) 200 random answers and every shorter length of an answer of each type raise only what net.TROUBLE names, in
          Add and in the service; one byte more than documented is ignored
turned    (added on 25 December 2026) LEDs 0 and 1 of a tile of 200 mm lie where they do by hand: 25 mm apart, 87.5 mm from the middle; upright
          at the upper left with 1 to the right of 0, turned right at the upper right with 1 below, upside down at the lower right with 1 to
          the left, turned left at the lower left with 1 above; lying flat counts as upright
strict    the lights never saw a message that the documents do not allow, none was stored, and only the types that are listed below. Only
          the lights, and in a search the group and the broadcast address, got packets
"""
import colorsys
import logging
import random
import struct
import subprocess
import sys
import time

from support import searches, small_net
from network_check import Recorder, Runner, check, failed, helper, wait  # noqa: E402

from v4.devices import network  # noqa: E402
from v4.devices.network import lifx  # noqa: E402

log = []
logging.basicConfig(level=logging.DEBUG, format="%(message)s", handlers=[type("Keep", (logging.Handler,), {"emit": lambda self, record: log.append(record.getMessage())})()])
SETS = "SetColor", "SetLightPower", "SetColorZones", "SetExtendedColorZones", "Set64"
ALLOWED = {*SETS, "GetService", "GetVersion", "GetHostFirmware", "GetColor", "GetColorZones", "GetExtendedColorZones", "GetMultiZoneEffect",
           "GetDeviceChain", "Get64", "GetTileEffect", "mdns"}


def changes(lamp, since, until=1e99):
    return [line for line in lamp.lines("got", since) if line[2] in SETS and line[0] < until]


def still(*color):
    return lambda count, size: bytes(color) * (size // 3)


def spread(count, size, shift=0):
    """Another color for each LED."""
    return b"".join(bytes(((i * 37 + shift) % 256, (i * 91 + 60) % 256, (i * 13 + 5) % 256)) for i in range(size // 3))


def hsbk(rgb, kelvin=6500):
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    return [int(round(0x10000 * h * 360 / 360)) % 0x10000, int(round(0xFFFF * s)), int(round(0xFFFF * v)), kelvin]


def shown(lamp, picture, size):
    return lamp.state()["colors"] == [hsbk(picture[i:i + 3]) for i in range(0, 3 * size, 3)]


green = lifx.header(102, 13, 2, bytes.fromhex("d073d5001337"), 1, True) + struct.pack("<x4HI", 21845, 65535, 65535, 3500, 0)
check("bytes: header and SetColor", green.hex() == "3100001402000000d073d500133700000000000000000201000000000000000066000000" + "005555ffffffffac0d00000000", green.hex())

hands = {(12, -1000, 9): ((-87.5, -87.5), (-62.5, -87.5)), (1000, 12, 9): ((87.5, -87.5), (87.5, -62.5)), (12, 1000, 9): ((87.5, 87.5), (62.5, 87.5)),
         (-1000, 12, 9): ((-87.5, 87.5), (-87.5, 62.5)), (12, 9, 1000): ((-87.5, -87.5), (-62.5, -87.5)), (-1, -1, -1): ((-87.5, -87.5), (-62.5, -87.5))}
lie = {tilt: tuple(tuple(p) for p in lifx.places([(8, 8, 0, 0, lifx.turned(*tilt))])[:2]) for tilt in hands}
check("turned: worked out by hand", lie == hands, {tilt: lie[tilt] for tilt in hands if lie[tilt] != hands[tilt]})


class Damaged:
    """A light whose answers have the documented length, but for one type. Sizes: public-protocol/protocol.yml of LIFX."""
    sizes = {3: 5, 15: 20, 33: 12, 45: 0, 107: 52, 506: 66, 509: 59, 512: 661, 702: 882, 711: 517, 720: 187}
    answers = {2: 3, 14: 15, 32: 33, 101: 107, 502: 506, 507: 509, 511: 512, 701: 702, 707: 711, 718: 720}
    product, bad, change = 27, None, None

    def __init__(self, *_):
        self.waiting = []

    def settimeout(self, seconds):
        pass

    def close(self):
        pass

    def good(self, kind):
        """A sound answer, so that the driver goes on to the next question."""
        body = bytearray(self.sizes[kind])
        if kind == 3:
            body[:] = struct.pack("<BI", 1, 56700)
        elif kind == 15:
            body[:] = struct.pack("<16xHH", 0, 4)
        elif kind == 33:
            body[:] = struct.pack("<3I", 1, self.product, 0)
        elif kind in (506, 512):
            body[:4] = b"\x08\0\0\0" if kind == 506 else b"\x08\0\0\0"
            if kind == 512:
                body[4] = 8
        elif kind == 702:
            struct.pack_into("<3h2x2f3B", body, 1, 0, -1000, 0, 0, 0, 8, 8, 1)
            body[881] = 1
        return bytes(body)

    def send(self, data):
        _, _, source, _, number, kind = struct.unpack_from("<HHI8s7xB8xH", data)
        kind = self.answers.get(kind, 45)
        body = self.good(kind)
        if kind == self.bad:
            body = Damaged.change(body)
        self.waiting = [struct.pack("<HHI8s6xBB8xHH", 36 + len(body), 0x1400, source, b"\xd0\x73\xd5\0\0\x01\0\0", 0, number, kind, 0) + body]

    def recv(self, size):
        if not self.waiting:
            raise TimeoutError
        return self.waiting.pop()


def tried(product, bad=None, change=None):
    """The errors that adding this product and lighting it raise, beyond those that the app expects."""
    Damaged.product, Damaged.bad, Damaged.change = product, bad, change
    try:
        entry, = lifx.lights("10.0.0.7", 56700)
        light = lifx.Light(entry)
        try:
            before = light.open()
            light.show(bytes(3 * light.device.rows * light.device.columns))
            light.check()
            light.restore(before)
        finally:
            light.shut()
    except lifx.net.TROUBLE as error:
        return type(error).__name__
    except Exception as error:
        return "BAD " + type(error).__name__
    return "fine"


real, lifx.net.udp, lifx.WAIT, own = lifx.net.udp, Damaged, .0005, random.Random(1)
ended = {(product, kind, what, tried(product, kind, change)) for product in (27, 31, 38, 55) for kind in Damaged.sizes for what, change in [
    *((f"{n} bytes", lambda body, n=n: body[:n]) for n in (range(Damaged.sizes[kind]) if Damaged.sizes[kind] < 100 else own.sample(range(Damaged.sizes[kind]), 40))),
    *((f"random {i}", lambda body, i=i: random.Random(i).randbytes(len(body))) for i in range(200))]}
bad = sorted({(kind, error) for _, kind, _, error in ended if error.startswith("BAD")})
check("damaged: only errors that the app expects", not bad and all(tried(p) == "fine" for p in (27, 31, 38, 55)), bad or f"{len(ended)} tried")
longer = {tried(product, kind, lambda body: body + b"x") for product in (27, 31, 38, 55) for kind in Damaged.sizes}
check("damaged: a longer answer", longer == {"fine"}, longer)
lifx.net.udp, lifx.WAIT = real, .8

lamps = {"bulb": small_net.Lamp("lifx", 11, 27, "label=Desk", "hue=1000", "saturation=2000", "brightness=30000", "slow=0.03"),
         "beam": small_net.Lamp("lifx", 12, 38, "zones=100"),
         "old": small_net.Lamp("lifx", 13, 31, "zones=20"),
         "tiles": small_net.Lamp("lifx", 14, 55, "tiles=4", "user_x=0,1,2,0", "user_y=0,0,0,1", "place=UpsideDown,RotatedLeft,RotatedRight,RightSideUp"),
         "candle": small_net.Lamp("lifx", 15, 57), "ceiling": small_net.Lamp("lifx", 16, 201), "white": small_net.Lamp("lifx", 17, 10, "power=0", "kelvin=2700"),
         "busy": small_net.Lamp("lifx", 19, 38, "effect=1", "zones=5"), "gone": small_net.Lamp("lifx", 20, 27)}
switch = small_net.Lamp("lifx", 18, 70)
recorder = Recorder()
recorder.take()
found = {f["address"]: f for f in helper(do="search")["found"]}
asked = recorder.take()
check("search finds them", set(found) == {lamp.address for lamp in (*lamps.values(), switch)} and all(f["name"].startswith("LIFX") and f["port"] == 56700 for f in found.values()), len(found))
odd = searches.wrong(recorder.last, small_net.SUBNET + "255")
check("a search asks only what is documented", not odd, odd or asked)
said = helper(do="add", family="lifx", address=switch.address)
check("a switch is refused", "no light" in said.get("error", "") and not helper(do="lights")["lights"], said.get("error"))
ids, entries = {}, {}
for name, lamp in lamps.items():
    said = helper(do="add", family="lifx", address=lamp.address)
    ids[name] = said.get("added") or sys.exit(f"  FAIL {name}: {said}")
    entries[name] = next(entry for entry in network.store.lights() if entry["id"] == ids[name])
check("added", "store every color" in said["families"]["lifx"]["warning"] and entries["bulb"]["name"] == "Desk"
      and [entries[n]["count"] for n in lamps] == [1, 100, 1, 256, 30, 128, 1, 5, 1], [entries[n]["count"] for n in lamps])
check("its number is not in the id", not any(entries[n]["serial"] in ids[n] for n in lamps) and len(entries["bulb"]["serial"]) == 12)
points = [tuple(led.points[0]) for led in network.light.place(entries["tiles"]).leds]
corner = {}  # of each tile, the number of the LED that is seen in its upper left corner
for tile in range(4):
    corner[tile] = min(range(64), key=lambda i: sum(points[tile * 64 + i]))
check("place: tiles", corner == {0: 63, 1: 7, 2: 56, 3: 0}
      and max(p[0] for p in points[:64]) < min(p[0] for p in points[64:128]) and max(p[1] for p in points[192:]) < min(p[1] for p in points[:64]), corner)

# Zones of different colors to give back, and a white in the first tile. Only the user's own app would do that.
for name in ("beam", "old", "tiles", "ceiling"):
    lamp, own = lamps[name], lifx.Light(entries[name])
    own.open()
    before = [[(i * 700) % 65536, 65535 if i // 3 % 2 else 0, 20000 + 100 * i, 2500 + i // 3] for i in range(len(lamp.state()["colors"]))]
    own._send(before)
    own.shut()
    check(f"made ready: {name}", lamp.state()["colors"] == before)
start = {name: {key: value for key, value in lamp.state().items() if key in ("colors", "power")} for name, lamp in lamps.items()}
mark = time.monotonic()

recorder.take()
runner = Runner()
for name in lamps:
    runner.pictures[ids[name]] = spread
runner.pictures[ids["white"]] = still(100, 50, 0)
wait(lambda: len(runner.lights) == len(lamps), 3)
lights = {name: runner.lights[ids[name]] for name in lamps}
for name in ("bulb", "beam", "tiles", "candle", "ceiling"):
    size = entries[name]["count"]
    check(f"color: {name}", wait(lambda: shown(lamps[name], spread(0, 3 * size), size), 5), lamps[name].state()["colors"][:3])
check("color: old strip, one color", wait(lambda: lamps["old"].state()["colors"] == [hsbk(spread(0, 3))] * 20, 5), lamps["old"].state()["colors"][:2])
check("color: white", wait(lambda: lamps["white"].state()["colors"] == [[0, 0, round(65535 * 100 / 255), 2700]] and lamps["white"].state()["power"], 5), lamps["white"].state()["colors"])
check("color: no power message to a light that is on", not any(line[2] == "SetLightPower" for name in lamps if name != "white" for line in lamps[name].lines("got", mark)))
check("only the lights get packets", (seen := recorder.take()) <= {who for lamp in lamps.values() for who in (lamp.address, "ARP " + lamp.address)}, len(seen))
check("effect: left alone", "effect of its own" in lights["busy"].state and not changes(lamps["busy"], 0), lights["busy"].state)
lamps["busy"].set("effect=0")
ended = time.monotonic()

runner.pictures[ids["bulb"]] = lambda count, size: bytes((count * 9 % 250, 255 - count * 9 % 250, 40))
runner.pictures[ids["beam"]] = lambda count, size: spread(count, size, 9 * count)
time.sleep(2)
lamps["bulb"].set("slow=0.3")
lamps["gone"].set("silent=1")
mark = time.monotonic()
time.sleep(10)
for name, each in (("bulb", 1), ("beam", 2)):  # a message has room for 82 zones
    moved = changes(lamps[name], mark, mark + 10)
    check(f"pace: moving, {name}", 9 * each <= len(moved) <= 11 * each and all(line[3].get("duration") == 1000 for line in moved), f"{len(moved)} in 10 s")
check("pace: still", not any(changes(lamps[name], mark) for name in ("old", "tiles", "candle", "ceiling", "white")))
check("lost: silence is noticed", wait(lambda: lights["gone"].state == "Off or unreachable", 20 + mark - time.monotonic()), f"{time.monotonic() - mark:.1f} s")
lamps["gone"].set("silent=0")
lamps["bulb"].set("slow=0.03")
runner.pictures[ids["bulb"]] = lambda count, size: bytes([255 * (count % 2)] * 3)
time.sleep(1.5)
mark = time.monotonic()
time.sleep(4)
flashes = changes(lamps["bulb"], mark)
check("flash", len(flashes) <= 5, f"{len(flashes)} changes in 4 s")
runner.pictures[ids["bulb"]] = still(0, 0, 0)
check("color: black is dark", wait(lambda: lamps["bulb"].state()["show"] == "000000" and lamps["bulb"].state()["power"], 4), lamps["bulb"].state()["show"])
time.sleep(1.2)
for name in ("bulb", "tiles"):
    lamps[name].set("lose=1")
    runner.pictures[ids[name]] = still(9, 250, 9)
check("lost: arrives after all", wait(lambda: all(lamps[n].state()["colors"][-1] == hsbk((9, 250, 9)) for n in ("bulb", "tiles")), 3))
check("effect: lit after it", wait(lambda: changes(lamps["busy"], ended), 35 + ended - time.monotonic()) and lights["busy"].state == "Lit", f"{time.monotonic() - ended:.1f} s")
check("lost: lit again by itself", wait(lambda: lights["gone"].state == "Lit", 20))
time.sleep(1)
for name in ("bulb", "ceiling"):
    lamps[name].set("lose=1")
runner.close()


def back(name):
    now = lamps[name].state()
    return all(now[key] == value for key, value in start[name].items())


check("back: all as before", all(map(back, lamps)), [name for name in lamps if not back(name)])

code = ("import sys, time; sys.path[:0] = ['.', 'tests']; import network_check as n; r = n.Runner(); "
        f"r.pictures.update(dict.fromkeys({[ids[n] for n in ('beam', 'white', 'old')]!r}, lambda c, s: bytes((0, 0, 99)) * (s // 3))); time.sleep(60)")
process = subprocess.Popen([sys.executable, "-c", code])
lit = wait(lambda: lamps["beam"].state()["colors"][0] == lamps["old"].state()["colors"][-1] == hsbk((0, 0, 99)) and lamps["white"].state()["power"], 9)
process.kill()
process.wait()
left = not back("beam") and not back("white") and not back("old")
runner = Runner()
runner.pictures.update(dict.fromkeys((ids[n] for n in ("beam", "white", "old")), still(1, 200, 3)))
wait(lambda: lamps["old"].state()["colors"][0] == lamps["beam"].state()["colors"][0] == hsbk((1, 200, 3)), 6)
time.sleep(.5)
runner.close()
check("back: after a kill", lit and left and all(map(back, lamps)), [name for name in lamps if not back(name)])

some = "bulb", "white", "beam", "old", "tiles"


def dead(names):
    """Lit by an app that is killed, before the computer starts again."""
    return small_net.crash([ids[n] for n in names], (0, 0, 99), lambda: all(lamps[n].state()["colors"][-1] == hsbk((0, 0, 99)) or n == "white" and not back(n) for n in names), True)


def once(names):
    """Lit by the next run, which ends as it should."""
    runner = Runner()
    runner.pictures.update(dict.fromkeys((ids[n] for n in names), still(1, 200, 3)))
    lit = wait(lambda: all(lamps[n].state()["colors"][-1] == hsbk((1, 200, 3)) for n in names if n != "white"), 8)
    time.sleep(.5)
    runner.close()
    return lit


lit = dead(some) and once(some)
check("crash: and a reboot, all have back what they showed", lit and all(map(back, some)), [name for name in some if not back(name)])
lit = dead(["bulb", "beam"])
for name in ("bulb", "beam"):
    lamps[name].set("hue=12345")
lit = lit and once(["bulb", "beam"])
check("crash: what its user chose since then stays", lit and all(color[0] == 12345 for n in ("bulb", "beam") for color in lamps[n].state()["colors"]), [lamps[n].state()["colors"][0] for n in ("bulb", "beam")])

runner = Runner()
runner.pictures[ids["busy"]] = still(1, 200, 3)
lit = wait(lambda: ids["busy"] in runner.lights and runner.lights[ids["busy"]].known.on, 6)
lamps["busy"].set("effect=1")
time.sleep(.2)
mark, runner.lights[ids["busy"]].looked = time.monotonic(), 0.
runner.pictures[ids["busy"]] = still(200, 1, 3)
said = wait(lambda: "another app" in runner.lights[ids["busy"]].state, 4) and runner.lights[ids["busy"]].state
time.sleep(2)
runner.close()
check("chosen: an effect goes on, and the light says so", lit and said and not changes(lamps["busy"], mark), (said, changes(lamps["busy"], mark)[:2]))
lamps["busy"].set("effect=0")

runner = Runner()
runner.pictures[ids["gone"]] = still(1, 200, 3)
wait(lambda: lamps["gone"].state()["colors"][0] == hsbk((1, 200, 3)) and ids["gone"] in runner.lights, 6)
time.sleep(1)
light = runner.lights[ids["gone"]]
lamps["gone"].set("power=0")
lamps["gone"].set("silent=1")
light.looked = 0.
lost = wait(lambda: light.state == "Off or unreachable", 12)
lamps["gone"].set("silent=0")
back_ = wait(lambda: light.online, 12)
time.sleep(3)
off, said = not lamps["gone"].state()["power"], light.state
runner.close()
check("user: switched off, it stays off", lost and back_ and off and not lamps["gone"].state()["power"] and "off" in said.lower(), said)

said = [(name, line[2]) for name, lamp in (*lamps.items(), ("switch", switch)) for kind in ("wrong", "stored") for line in lamp.lines(kind)]
check("strict and one: nothing that the documents do not allow", not said, said[:3])
types = {line[2] for lamp in (*lamps.values(), switch) for line in lamp.lines("got")}
check("strict: only the listed types", types <= ALLOWED, types - ALLOWED)
check("private: neither number nor address is logged", log and not any(entry["serial"] in str(log) or entry["address"] in str(log) for entry in entries.values()), log[:2])
recorder.stop = True
small_net.end("LIFX", failed)
