#!/usr/bin/env python3
"""Checks that no strip gets more than its supply can give, as far as its user has said:  /usr/bin/python3 tests/power_check.py

Everything is made up and runs in a folder of its own: no device, no network, no service. All numbers were worked out by hand before the first
run, in mA. What a strip takes: its lights when dark (2 each at 12 V, 1 at 5 V), and for each color 20 per light, or what is left of the
seller's watts.

  real      87 pieces, 12 V 5 A, 10 W on each of 4.35 m, no small plug: white takes 43.5 W / 12 V = 3625 of 4000. Each frame goes out as it came
  plug      the same through the small plug, or if nobody says: 3000. (3000 - 174) / 3451 x 255 = 208.8: white goes out as 208, 2988.9 mA. A gray
            of 200 takes 2880.7 and goes out as it came
  small     the same on 2 A: 1600. (1600 - 174) / 3451 x 255 = 105.4: 105, 1595 mA. With the driver's curve the greatest value that it makes at most 105
  leds      60 lights, 5 V 2 A: (1600 - 60) / 3600 x 255 = 109.1: 109, 1598.8 mA. All red takes 1260: as it came
  unknown   nobody has said anything. 60 on a serial port: (400 - 60) / 3600 x 255 = 24. 87 pieces on the network: (680 - 174) / 5220 x 255 = 24.7: 24. The real
            strip with its watts and not its supply: 37
  dark      600 lights on 0.5 A take 600 when dark, more than 400: nothing but black
  random    500 made-up strips and pictures: never over the limit, and a second time changes nothing
  length    the real strip, and nobody has told how long it is: its watts for each metre say nothing, so it counts 20 mA for each color, and it asks:
            (4000 - 174) / 5220 x 255 = 186.9: 186. On a serial port the same. The width of a matrix is not the length of its strips
  crowd     100 lights, 5 V 1.5 A, 12 W a metre, saved as 5 cm long: 0.12 A for white, so nothing would be dimmed. No strip has 2000 lights a metre, so the
            length does not count and it asks for it: (1200 - 100) / 6000 x 255 = 46.75: 46, 1182.4 mA. The same strip with its real 1.87 m on 5 A,
            3000 through the small plug, by hand in both ways. By the seller: 12 x 1.87 / 5 V = 4488 for white and, as nobody says less, for each full color:
            (3000 - 100) / 4388 x 255 = 168.5: 168. By its LEDs: 100 x 60 + 100 = 6100 for white, (3000 - 100) / 6000 x 255 = 123.25: 123; red is 2100, never dimmed.
            The way that allows less counts: white 123 and 2994.1 mA, red 168 and 2990.9 mA. Until 31 December this said 168 for white, which is wrong: at 168
            its LEDs may take 100 + 6000 x 168 / 255 = 4052.9 mA, as an LED takes its 20 mA for each color whatever is printed about the strip
  typed     what the user of the two strips here had really typed on 31 December, as nobody can answer "watts per metre". The desk strip: 12 V, 15 A, 5 W a metre, 4.35 m,
            not over the plug. With 20 chips a metre a strip takes at least 8 W, so its 87 chips count, 87 x 60 + 174 = 5394 mA (until then: 1812.5, half of the truth, and no limit). 15 A is
            more than 1.5 times that, so 3 A count until it is confirmed: (3000 - 174) / 5220 x 255 = 138.05: 138, 2998.9 mA. Confirmed: 12 A, all of it. With the true 5 A and 10 W:
            3625 of 4000, all of it. The strip behind the monitor: 5 V 5 A, 1.58 W a metre, 112 LEDs on 1.87 m, which take at least 4.8 W a metre: 112 x 60 + 112 = 6832 mA and not 591, so
            (4000 - 112) / 6720 x 255 = 147.5: 147, 58 %. Both are asked again, in words, and each question ends with one click or a right number
  kinds     12 V, not over the plug, no watts typed. COB with 720 LEDs a metre: the most that such strips take, 21 W: 21 x 4350 / 12 = 7612.5 mA, of 4000 (4000 - 174) / 7438.5 x 255 =
            131.2: 131. 10 W typed: 3625. 72 W, more than any: it counts, and it is asked if that is for the roll. WS2815, 60 LEDs a metre, 1 m: 20 mA for each LED, 1200 + 120 mA,
            and red the same, as its three colors are in a row (measured by others: 51 W for red, 49 W for white, 300 LEDs)
  pace      from white to dark at once; back to white in steps of at most 4
  odd       answers that make no sense count as none
  ways      each way to a light ends in the limit: a frame of the hub, the test of a lamp, manage.test(), an effect of a controller's own, a serial strip; a
            Light that says nothing about what feeds it counts as unknown: (680 - 87) / 5220 x 255 = 28; one of a maker gets each frame as it came
  told      the hub says that a strip is dimmed, and what to tell. With other answers it goes on without being opened again, and says nothing
  answers   feed() saves them, refuses what can't be, and adding the strip again keeps them. In a file edited by hand a wrong one counts as none and
            its strip stays; an entry that makes no sense at all is not lit, and is still in the file after the next change
"""
import os
import random
import sys
import tempfile
import time
from pathlib import Path

TMP = tempfile.TemporaryDirectory(prefix="v4power-")
for name in ("HOME", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR", "XDG_CACHE_HOME", "XDG_DATA_HOME", "LOCALAPPDATA"):  # LOCALAPPDATA: the user's own files on Windows
    os.environ[name] = str(Path(TMP.name) / name)
    Path(os.environ[name]).mkdir(mode=0o700)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from v4.core.scene import Device, Led  # noqa: E402
from v4.devices import hub, network, power  # noqa: E402
from v4.devices.base import Light  # noqa: E402
from v4.devices.network import banlanx, light, manage, store  # noqa: E402
try:
    from v4.devices.backends import serial  # noqa: E402
except ImportError:  # strips on a serial port are for Linux
    serial = None

results = []
WHITE = lambda count: b"\xff" * 3 * count  # noqa: E731
STRIP = {"volts": 12, "amps": 5, "watts": 10, "length": 4350, "plug": False}


def check(name, good, detail=""):
    results.append(good)
    print(f"{'PASS' if good else 'FAIL'}  {name:9} {detail}", flush=True)


def supply(count=87, usual=power.STRIP, curve=power.PLAIN, **changes):
    said = {key: value for key, value in {**STRIP, **changes}.items() if value is not None}
    return power.Supply(said, count, usual, curve)


def white(its, count=87):
    """(the value as which full white goes out, the mA of that)"""
    out = its.dim(WHITE(count))
    return out[0], round(its.draws(out), 1), len(set(out)) == 1


dice = random.Random(1)
pictures = [WHITE(87), b"\xff\0\0" * 87, bytes(261), dice.randbytes(261), bytes(n % 256 for n in range(261))]
check("real", round(supply().draws(WHITE(87)), 1) == 3625 and all(supply(curve=curve).dim(one) == one for one in pictures for curve in (power.PLAIN, light.LINEAR)), "3625 mA of 4000")
gray, got = bytes([200]) * 261, [white(supply(plug=plug)) for plug in (True, None)]
check("plug", got == [(208, 2988.9, True)] * 2 and supply(plug=None).dim(gray) == gray and round(supply().draws(gray), 1) == 2880.7, got)
small, curved = white(supply(amps=2)), supply(amps=2, curve=light.LINEAR).dim(WHITE(87))[0]
check("small", small == (105, 1595., True) and light.LINEAR[curved] <= 105 < light.LINEAR[curved + 1], f"{small}, with the curve {curved} -> {light.LINEAR[curved]}")
leds = dict(volts=5, amps=2, watts=None, length=None)
got = white(supply(60, **leds), 60)
check("leds", got == (109, 1598.8, True) and supply(60, **leds).dim(b"\xff\0\0" * 60) == b"\xff\0\0" * 60, got)
none = dict.fromkeys(STRIP)
got = white(power.Supply({}, 60, power.USB), 60)[0], white(power.Supply({"zone": 87}, 87, power.STRIP))[0], white(supply(amps=None, plug=None))[0]
check("unknown", got == (24, 24, 37), got)
dark = power.Supply({"volts": 5}, 600, power.USB)
check("dark", not any(dark.dim(WHITE(600))) and dark.says() == "Dimmed: tell which power supply it has", dark.says())
wrong = 0
for _ in range(500):
    count, curve = dice.randint(1, 300), dice.choice((power.PLAIN, light.LINEAR))
    its = power.Supply({"volts": dice.choice(power.VOLTS), "amps": dice.choice((.5, 1, 2, 3, 10)), "length": 1000, **({"watts": dice.randint(4, 30)} if dice.random() < .5 else {})}, count, .5, curve)
    out = its.dim(bytes(dice.choice((0, 255, dice.randrange(256))) for _ in range(3 * count)), 255)
    wrong += its.step > 0 and its.draws(out) > its.may + 1e-6 or its.dim(out, 255) != out and its.step > 0
check("random", not wrong, f"{wrong} wrong of 500")
its = supply(amps=2)
its.dim(bytes(261))
steps = [its.dim(one)[0] for one in [WHITE(87)] + [gray[:3] * 87] * 2]
its.dim(WHITE(87))
back = [its.dim(b"\x40" * 261)[0] for _ in range(60)]
check("pace", steps[0] == 105 and back[0] <= 27 and max(b - a for a, b in zip(back, back[1:])) <= 2 and back[-1] == 64, f"{steps}, {back[:3]}..{back[-1]}")
odd = power.checked({"volts": 13, "amps": float("nan"), "watts": "10", "plug": 1}), power.checked({"volts": True, "amps": -1, "watts": 1e9}), power.checked(STRIP)
check("odd", odd == ({}, {}, {key: STRIP[key] for key in ("volts", "amps", "watts", "plug")}), odd)


# The ways to a light

class Lamp(banlanx.Light):
    """The driver of the real strip without its controller."""
    shown, played_, opened, last, pieces = [], [], 0, None, False

    def open(self):
        Lamp.opened, Lamp.last = Lamp.opened + 1, self

    def show(self, frame):
        Lamp.shown.append(frame)

    def play(self, own):
        Lamp.played_.append(own)

    restore = check = lambda self, *_: None


class Silent(Light):
    """Says nothing about what feeds it."""
    def __init__(self, id, feed=None):
        self.device, self.frames = Device(id, id, "strip", 100, 10, 1, 87, tuple(Led(0, i, ((i, 5.),)) for i in range(87))), []
        self.feed = feed

    def draw(self, frame):
        self.frames.append(frame)

    def release(self):
        pass


banlanx.Light = Lamp
banlanx.lights = lambda number, port=None: [{"id": number, "family": "banlanx", "address": "AA:BB:CC:12:34:56", "port": 0, "name": "Strip", "count": 1, "zone": 87, "length": 4350, "facts": [["Length", "4.35 m", "entered by you"]]}]
number = manage.add("banlanx", "banlanx:1")["added"]


def shown(work, seconds=.4):
    Lamp.shown.clear()
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        work()
        time.sleep(1 / 31)
    return max((max(frame) for frame in Lamp.shown), default=0)


limit = max(v for v in range(256) if light.LINEAR[v] <= 24)  # one color for 87 pieces of which nobody has said anything, with the curve of the driver
red = max(v for v in range(256) if light.LINEAR[v] <= 74)  # (680 - 174) / 1740 x 255 = 74.2. While the hub gives white, a test is no brighter than that
silent, maker = Silent("silent"), Silent("maker", "maker")
lights = hub.Hub(backends={"network": network.find, "made up": lambda known, options: [one for one in (silent, maker) if one.device.id not in known]})
end = time.monotonic() + 8
while len(lights.devices) < 3 and time.monotonic() < end:
    time.sleep(.05)
frames = {one.id: WHITE(one.rows * one.columns) for one in lights.devices}
got = {"hub": shown(lambda: lights.draw(frames))}
got["silent"], got["maker"] = max(map(max, silent.frames)), {*maker.frames} == {WHITE(87)}
said = {id: one["power"] for id, one in lights.lights().items()}
Lamp.last.tested = time.monotonic()
got["test"] = shown(lambda: lights.draw(frames), 4.2)
manage.play(number, 1)
look = {"pattern": "", "colors": (), "seconds": 6., "level": 1.}
shown(lambda: lights.draw(frames, {number: look}), 5)
got["own"] = max((one["brightness"] for one in Lamp.played_), default=None)
manage.play(number)
opened = Lamp.opened
manage.feed(number, volts=12, amps=5, watts=10, plug=False)
shown(lambda: lights.draw(frames), 5)
free, after = shown(lambda: lights.draw(frames), 1), lights.lights()[number]
again = Lamp.opened - opened
manage.feed(number, volts=12, amps=5, watts=10)
shown(lambda: lights.draw(frames), 4)
plug = lights.lights()[number]["power"]
lights.close()
manage.feed(number)
got["alone"] = shown(lambda: manage.test(number), .1)
check("ways", got == {"hub": limit, "silent": 28, "maker": True, "test": limit, "own": 24, "alone": red}, f"{got}, white {limit}, red {red}")
check("told", said == {number: "Dimmed: tell which power supply it has", "silent": "Dimmed: tell which power supply it has", "maker": ""} and after["power"] == "" and after["state"] == "Lit"
      and Lamp.shown and not again and plug == "Dimmed: tell whether its current goes through the small plug", f"{said}; {after['power']!r}, opened again {again}; {plug!r}")

sent = []
entry = {"on": True, "port": "", "protocol": "adalight", "speed": 921600, "count": 60, "length": 1000}
for more, value in (({}, 24), ({"volts": 5, "amps": 2}, 109), ({"volts": 5, "amps": 5, "plug": False}, 255), ({"volts": 5, "amps": 5}, 208)) if serial else ():
    _, port = os.openpty()
    serial.ports = lambda: {"serial:0123456789ab": os.ttyname(port)}
    strip = serial.Strip("serial:1", *serial.checked({**entry, "port": "serial:0123456789ab", **more}))
    strip.ready, strip.send = lambda: True, sent.append
    strip.give(WHITE(60))
    # 5 A at 5 V: (4000 - 60) / 3600 is more than all, and through the small plug (3000 - 60) / 3600 x 255 = 208.3
    results.append(sent[-1] == bytes([value]) * 180)
if serial:
    check("serial", all(results[-4:]), [one[0] for one in sent])
else:
    print("SKIP  serial: strips on a serial port are for Linux")

short = supply(length=None)
values = {**entry, "port": "serial:0123456789ab", "volts": 12, "amps": 5, "watts": 10}  # nothing is plugged in there
fed = [dict(serial.checked({**values, "length": length})[-1]) for length in (1000, None)] if serial else []
known = [light.measured({"facts": facts, "rows": rows}) for facts, rows in (([], 1), ([["Length", "1 m"]], 1), ([["Length", "1 m"]], 4))]
check("length", white(short)[0] == 186 and short.asks == "tell how long it is" and ["length" in one for one in fed] == ([True, False] if serial else []) and known == [False, True, False], f"{white(short)}, {fed}, {known}")
lcd = dict(volts=5, watts=12, plug=True)
wrong, right = supply(100, amps=1.5, length=50, **lcd), supply(100, amps=5, length=1870, **lcd)
red = bytes((255, 0, 0)) * 100
red_at = right.fits(red)
got = white(wrong, 100), wrong.asks, white(right, 100), right.asks, (red_at, round(right.draws(red, red_at), 1)), right.most()
check("crowd", got == ((46, 1182.4, True), "tell how long it is", (123, 2994.1, True), "", (168, 2990.9), 123), got)

typed_desk, typed_lcd = dict(amps=15, watts=5), dict(volts=5, amps=5, watts=1.58, length=1870)
got = [(*white(supply(**{**typed_desk, **more}))[:2], [key for key, _ in supply(**{**typed_desk, **more}).odd]) for more in ({}, {"sure": 15}, {"sure": 5}, {"amps": 5, "watts": 10})]
lcd_ = supply(112, **typed_lcd)
check("typed", got == [(138, 2998.9, ["amps", "watts"]), (255, 5394., ["watts"]), (138, 2998.9, ["amps", "watts"]), (255, 3625., [])] and (*white(lcd_, 112)[:2], [key for key, _ in lcd_.odd], lcd_.says(), lcd_.most()) == (147, 3985.9, ["watts"], "Dimmed: look at its power supply again", 147)
      and "6.8 A" in lcd_.tells() and "58 %" in lcd_.tells() and "15 A" in supply(**typed_desk).odd[0][1] and "3 A" in supply(**typed_desk).tells(), f"{got}, {lcd_.tells()} {lcd_.odd} {supply(**typed_desk).tells()} {supply(**typed_desk).odd}")
cob = [supply(density=720, watts=watts) for watts in (None, 10, 72)]
wide = supply(60, watts=None, chipset="WS2815", length=1000)
check("kinds", (white(cob[0])[0], round(cob[0].full, 1), cob[1].full, [len(one.odd) for one in cob], cob[2].full, round(wide.full), round(wide.draws(b"\xff\0\0" * 60))) == (131, 7612.5, 3625, [0, 0, 1], 26100, 1320, 1320), f"{[one.tells() for one in cob]}, {wide.tells()}")

told = {}
for name, answers in {"volts": {"volts": 9}, "amps": {"amps": 0}, "watts": {"watts": 1000}, "plug": {"plug": "yes"}}.items():
    try:
        told[name] = manage.feed(number, **answers) and None
    except ValueError as error:
        told[name] = str(error)
manage.feed(number, volts=24, amps=2.5, plug=True)
manage.add("banlanx", number)
kept, = (one["supply"] for one in manage.lights()["lights"])
check("answers", all(told.values()) and kept == {"volts": 24, "amps": 2.5, "plug": True}, f"{told}, {kept}")

file = store.secrets.read(store.LIGHTS)
strange = {**file["lights"][0], "id": "banlanx:strange", "count": "many"}
store.secrets.write(store.LIGHTS, {**file, "lights": [{**file["lights"][0], "plug": None, "volts": "12"}, strange, 7]})
by_hand = [(one["id"] == file["lights"][0]["id"], one["supply"]) for one in manage.lights()["lights"]]
manage.feed(number, amps=3)
check("answers", by_hand == [(True, {"amps": 2.5})] and strange in (rest := store.secrets.read(store.LIGHTS)["lights"]) and 7 in rest and len(rest) == 3, f"{by_hand}, {rest}")

print(f"\nPower check: {'PASS' if all(results) else 'FAIL'}, {sum(map(bool, results))} of {len(results)}")
sys.stdout.flush()
os._exit(not all(results))
