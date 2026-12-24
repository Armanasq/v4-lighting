#!/usr/bin/env python3
"""Try the driver of the laptop's own keyboard on the real one, one careful step at a time. Takes about 2 minutes.

    /usr/bin/python3 tests/hardware/laptop_keyboard.py read    ask for the firmware version, change nothing
    /usr/bin/python3 tests/hardware/laptop_keyboard.py         read, one key, one color, all keys, release

Close V4 Lighting first (python3 v4lighting.py --quit). Every step waits for your answer; any answer other than y ends
the test. It sends only what the app itself sends: a version query, and colors that the keyboard forgets.
No effect, nothing that is stored, and nothing to the rear lights (1038:1146).

If the keys stay dark, first try the laptop's own brightness key (Fn and the keyboard light key).
What brings the keyboard's own lights back is a restart: this driver knows no other documented and harmless way.

Pass criteria, written before the first run. The first miss ends the test:
 found     /sys shows board MS-17Q2 and 1038:113a, interface 0
 version   the keyboard answers, and its minor version is the last part of the USB release in /sys, a second source
           (OpenRGB issue 6035: USB 1.02, firmware 1.2)
 one key   you see Q red and every other key dark
 color     you see all keys green, then all keys blue: the colors are not swapped, and no key is left out
 names     each key that sources disagree about lights alone when it is named
 sweep     one light runs through each row from left to right without jumping
 speed     40 different pictures take at most 2.4 s, so 20 per second fit
 release   you see all keys in the same soft white
 typing    the input devices of the keyboard are the same before and after (nothing was reset)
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

setup.LIGHTS.update({("1038", number, "0"): "laptop-keyboard" for number in ("113a", "113A")})
DOUBTFUL = {0x64: "the \\ key right of the space bar", 0xE4: "the right Ctrl key", 0xF0: "Fn", 0x66: "the power key"}


class Miss(Exception):
    pass


def check(what, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {what:<9} {detail}", flush=True)
    if not ok:
        raise Miss(what)


def see(what, question):
    check(what, input(f"      {question} [y/n] ").strip().lower() in ("y", "yes"), question)


def picture(colors):
    """A frame from {usage code: (r, g, b)}; the other keys are dark."""
    frame = bytearray(256 * 3)
    for usage, color in colors.items():
        frame[usage * 3:usage * 3 + 3] = bytes(color)
    return bytes(frame)


def usb(node):
    """The folder of the USB device in /sys."""
    entry = node.parent if node.name == "node" else Path("/sys/class/hidraw") / node.name
    return (entry / "device").resolve().parents[1]


def inputs(folder):
    return sorted(str(p.relative_to(folder)) for p in folder.glob("*/*/input/input*"))


def steps(light):
    light.draw(picture({0x14: (255, 0, 0)}))
    see("one key", "Is Q red and every other key dark?")
    light.draw(picture(dict.fromkeys(KEYS, (0, 255, 0))))
    see("color", "Are all keys green, with none left out?")
    light.draw(picture(dict.fromkeys(KEYS, (0, 0, 255))))
    see("color", "Are all keys blue?")
    for usage, name in DOUBTFUL.items():
        light.draw(picture({usage: (255, 255, 255)}))
        see("names", f"Is only {name} lit?")
    print("      Now one light runs through the rows, from the back to the front.", flush=True)
    for usage in sorted(KEYS, key=lambda u: (round(KEYS[u][2] / 6), KEYS[u][1])):
        light.draw(picture({usage: (255, 255, 255)}))
        time.sleep(.05)
    see("sweep", "Did it run from left to right in each row, without jumping?")
    start = time.monotonic()
    for i in range(40):
        light.draw(picture({usage: (i * 6, 0, 255 - i * 6) for usage in KEYS}))
    took = time.monotonic() - start
    check("speed", took <= 2.4, f"40 pictures in {took:.2f} s")


def main():
    lock = ipc.single_instance("Controller")
    if not lock:
        sys.exit("V4 Lighting is running. Close it first: python3 v4lighting.py --quit")
    node = setup.light_nodes().get("laptop-keyboard")
    light, colored = None, False
    try:
        check("found", node and steelseries.BOARD.read_text().strip() in steelseries.BOARDS, "MS-17Q2 with 1038:113a" if node else "no 1038:113a")
        folder = usb(node)
        before, release = inputs(folder), (folder / "bcdDevice").read_text().strip()
        found = steelseries.find(set(), {"on": True})
        check("version", found, "" if found else "the keyboard was not opened")
        light, = found
        firmware = light.facts().get("firmware", "")
        check("version", re.fullmatch(r"\d+\.0*" + str(int(release[2:])), firmware), f"firmware {firmware}, USB release {release}")
        if sys.argv[1:] != ["read"]:
            if input("      The next step sends the first colors to the keyboard. Go on? [y/n] ").strip().lower() not in ("y", "yes"):
                raise Miss("stopped before any color was sent")
            colored = True
            try:
                steps(light)
            except OSError:
                colored = False  # send nothing more to a keyboard that refused
                raise
            light.release()
            light = None
            see("release", "Are all keys the same soft white?")
        time.sleep(.5)
        after = inputs(folder)
        check("typing", before == after and before, f"{len(after)} input devices unchanged")
    except (Miss, NotReady, OSError) as problem:
        print(f"STOP  {problem}. The rest was not tried.", flush=True)
        return 1
    finally:
        if light:
            light.release() if colored else light.close()
    print("Laptop keyboard: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
