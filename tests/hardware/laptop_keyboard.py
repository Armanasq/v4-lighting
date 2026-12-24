#!/usr/bin/env python3
"""Try the driver of the laptop's own lights on the real ones, one careful step at a time. The keyboard takes about
2 minutes, the rear lights about 4.

    /usr/bin/python3 tests/hardware/laptop_keyboard.py read         ask the keyboard for its version, change nothing
    /usr/bin/python3 tests/hardware/laptop_keyboard.py              read, one key, one color, all keys, release
    /usr/bin/python3 tests/hardware/laptop_keyboard.py rear read    the same for the rear lights (1038:1146)
    /usr/bin/python3 tests/hardware/laptop_keyboard.py rear         read, one zone, one color, all, each zone, release

Do them in this order: the keyboard's report is known from other laptops, that of the rear lights only from relatives.
Close V4 Lighting first (python3 v4lighting.py --quit). Every step waits for your answer; any answer other than y ends
the test. It sends only what the app itself sends: a version query, and colors that the controller forgets.
No effect, and nothing that is stored.

If the keys stay dark, first try the laptop's own brightness key (Fn and the keyboard light key).
What brings the laptop's own lights back is a restart: this driver knows no other documented and harmless way.

Pass criteria, written before the first run. The first miss ends the test:
 found     /sys shows board MS-17Q2, 1038:113a and 1038:1146
 version   the controller answers, and its minor version is the last part of the USB release in /sys, a second source
           (OpenRGB issue 6035: USB 1.02, firmware 1.2). For the rear lights that this holds too is likely, not known
 usb       after every picture and every answer both controllers are in /sys with the same address and release: none
           vanished or started again. If one is missing, nothing more is sent, not even the release
 release   you see all lights in the same soft white
 typing    the input devices of both are the same before and after (nothing was reset)
 speed     40 different pictures take at most 2.4 s, so 20 per second fit
Keyboard:
 one key   you see Q red and every other key dark
 color     you see all keys green, then all keys blue: the colors are not swapped, and no key is left out
 names     each key that sources disagree about lights alone when it is named
 sweep     one light runs through each row from left to right without jumping
Rear lights:
 one zone  you see one red place, every other light at the back and on the lid dark, and the keyboard as it was
 color     the same place turns green, then blue: the colors are not swapped
 all       you see every light at the back lit, with no dark gap
 walk      for each of the 29 zones, 0 to 28, you see exactly one place lit, and no place comes twice. A dark zone 0
           would mean that the controller also reads the zeros after the last zone
What you answer in the walk is printed at the end: it is the missing map for TITAN_REAR in v4/core/scene.py.
"""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from v4.core import ipc  # noqa: E402
from v4.core.layout_titan import KEYS  # noqa: E402
from v4.devices.backends import steelseries  # noqa: E402
from v4.devices.base import NotReady  # noqa: E402
from v4.system import setup  # noqa: E402

KINDS = steelseries.LaptopKeyboard, steelseries.RearLights
ZONES = 29
DOUBTFUL = {0x64: "the \\ key right of the space bar", 0xE4: "the right Ctrl key", 0xF0: "Fn", 0x66: "the power key"}


class Miss(Exception):
    pass


class Gone(Miss):
    pass


def check(what, ok, detail="", miss=Miss):
    print(f"{'PASS' if ok else 'FAIL'}  {what:<9} {detail}", flush=True)
    if not ok:
        raise miss(what)


def usb(node):
    """The folder of the USB device in /sys."""
    entry = node.parent if node.name == "node" else Path("/sys/class/hidraw") / node.name
    return (entry / "device").resolve().parents[1]


def identity(folder):
    try:
        return [(folder / name).read_text().strip() for name in ("devnum", "bcdDevice")]
    except OSError:
        return None


def inputs(folders):
    return [sorted(str(p.relative_to(folder)) for p in folder.glob("*/*/input/input*")) for folder in folders]


class Bench:
    def __init__(self, light, folders):
        self.light, self.folders, self.before = light, folders, [identity(folder) for folder in folders]

    def both_there(self):
        if [identity(folder) for folder in self.folders] != self.before:
            check("usb", False, "a controller vanished or started again", Gone)

    def show(self, colors):
        """A picture from {usage code or zone: (r, g, b)}; the other lights are dark."""
        frame = bytearray(self.light.device.columns * 3)
        for index, color in colors.items():
            frame[index * 3:index * 3 + 3] = bytes(color)
        self.light.draw(bytes(frame))
        self.both_there()

    def ask(self, question):
        answer = input(f"      {question} ").strip()
        self.both_there()
        return answer

    def see(self, what, question):
        check(what, self.ask(question + " [y/n]").lower() in ("y", "yes"), question)

    def speed(self, lights):
        start = time.monotonic()
        for i in range(40):
            self.show({light: (i * 6, 0, 255 - i * 6) for light in lights})
        took = time.monotonic() - start
        check("speed", took <= 2.4, f"40 pictures in {took:.2f} s")


def keyboard(bench):
    bench.show({0x14: (255, 0, 0)})
    bench.see("one key", "Is Q red and every other key dark?")
    bench.show(dict.fromkeys(KEYS, (0, 255, 0)))
    bench.see("color", "Are all keys green, with none left out?")
    # One source gives this logo the code e8 (M-Control-Releases v1.3.45). The driver doesn't send it until a second one does.
    print("NOTE  logo      " + bench.ask("Is there a CHERRY logo at the lower left of the palm rest, and what color is it now?"))
    bench.show(dict.fromkeys(KEYS, (0, 0, 255)))
    bench.see("color", "Are all keys blue?")
    for usage, name in DOUBTFUL.items():
        bench.show({usage: (255, 255, 255)})
        bench.see("names", f"Is only {name} lit?")
    print("      Now one light runs through the rows, from the back to the front.", flush=True)
    for usage in sorted(KEYS, key=lambda u: (round(KEYS[u][2] / 6), KEYS[u][1])):
        bench.show({usage: (255, 255, 255)})
        time.sleep(.05)
    bench.see("sweep", "Did it run from left to right in each row, without jumping?")
    bench.speed(KEYS)


def rear(bench):
    middle = ZONES // 2
    bench.show({middle: (255, 0, 0)})
    bench.see("one zone", "Is one place red, all other lights at the back and on the lid dark, and the keyboard as before?")
    for name, color in ("green", (0, 255, 0)), ("blue", (0, 0, 255)):
        bench.show({middle: color})
        bench.see("color", f"Is the same place {name} now?")
    bench.show(dict.fromkeys(range(ZONES), (255, 255, 255)))
    bench.see("all", "Is every light at the back lit, with no dark gap?")
    print("NOTE  lid       " + bench.ask("Is the logo on the lid lit too?"))
    print("      Now one zone after the other. Say where it is, such as: left exhaust, second from the left. n if none is lit, or two.")
    places = {}
    for zone in range(ZONES):
        bench.show({zone: (255, 255, 255)})
        answer = bench.ask(f"Zone {zone}, where is it?")
        check("walk", answer.lower() not in ("", "n", "no"), f"zone {zone}: {answer}")
        same = next((earlier for earlier, place in places.items() if place.lower() == answer.lower()), None)
        if same is not None:
            check("walk", bench.ask(f"The same words as for zone {same}. Is it another place? [y/n]").lower() in ("y", "yes"), f"zone {zone} has its own place")
        places[zone] = answer
    bench.speed(range(ZONES))
    print("NOTE  map       " + "; ".join(f"{zone} {place}" for zone, place in places.items()))


def main():
    lock = ipc.single_instance("Controller")
    if not lock:
        sys.exit("V4 Lighting is running. Close it first: python3 v4lighting.py --quit")
    is_rear, other = "rear" in sys.argv[1:], KINDS["rear" not in sys.argv[1:]]
    if set(sys.argv[1:]) - {"rear", "read"}:
        sys.exit(__doc__)
    nodes, light, colored = setup.light_nodes(), None, False
    try:
        check("found", all(kind.node in nodes for kind in KINDS) and steelseries.BOARD.read_text().strip() in steelseries.BOARDS,
              "MS-17Q2 with 1038:113a and 1038:1146")
        folders = [usb(nodes[kind.node]) for kind in KINDS]
        check("found", all(map(identity, folders)), "both have an address and a release in /sys")
        before, release = inputs(folders), identity(folders[is_rear])[1]
        bench = Bench(None, folders)
        found = steelseries.find({other.device.id}, {"keyboard": True, "rear": True})
        check("version", found, "" if found else "it was not opened")
        light, = found
        bench.light = light
        bench.both_there()
        firmware = light.facts().get("firmware", "")
        check("version", re.fullmatch(r"\d+\.0*" + str(int(release[2:])), firmware), f"{light.device.name}: firmware {firmware}, USB release {release}")
        if "read" not in sys.argv[1:]:
            if bench.ask(f"The next step sends the first colors to the {light.device.name}. Go on? [y/n]").lower() not in ("y", "yes"):
                raise Miss("stopped before any color was sent")
            colored = True
            try:
                (rear if is_rear else keyboard)(bench)
            except (OSError, Gone):
                colored = False  # send nothing more to a controller that refused, or when one is missing
                raise
            light.release()
            light = None
            bench.see("release", "Are all these lights the same soft white?")
        time.sleep(.5)
        bench.both_there()
        check("usb", True, "both controllers were there all the time")
        after = inputs(folders)
        check("typing", before == after and any(before), f"{sum(map(len, after))} input devices unchanged")
    except (Miss, NotReady, OSError) as problem:
        print(f"STOP  {problem}. The rest was not tried.", flush=True)
        return 1
    finally:
        if light:
            light.release() if colored else light.close()
    print(("Rear lights" if is_rear else "Laptop keyboard") + ": PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
