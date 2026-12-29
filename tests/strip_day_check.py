#!/usr/bin/env python3
"""Checks how often a BanlanX SP548E stores something in its memory, which wears out:  python3 tests/strip_day_check.py

The strip and the clock of strip_same_check.py, so no Bluetooth is touched. It stores what stands for 2 s after the last message to it (measured
with colors on a real one, and read in the dump of its firmware, see banlanx.py); here also if that is what it has stored already, as nobody knows.
Pass criteria, written before the first run, for at most 40 a day:
 colors    without pieces, another still color each 5 s for 8 h: at most 30 stored, and yet the strip shows each color, also the last
 effects   looks that it shows with effects of its own, another each 5 s for 8 h: at most 30 stored; then the colors come from us, and the state says so
 switched  with pieces, off and on each minute for 8 h: at most 40 stored. Then it keeps its own light, and the state says why
 next day  25 h later it is lit again
 pieces    another picture each 3 s for an hour: nothing is stored
 length    with pieces, its length changed 60 times in 5 minutes: it is lit after each"""
import random
import sys

import strip_same_check as same
from v4.devices import network, wear
from v4.devices.network import banlanx, bluetooth, manage

clock, strip, results = same.clock, same.strip, []
bluetooth._call = same.call
wear._boot = lambda: ("one start", clock[0])
same.logging.disable(same.logging.CRITICAL)
write, told, stored = strip.write, [None], [0]


def tick():
    if told[0] is not None and clock[0] - told[0] >= 2:
        told[0], stored[0] = None, stored[0] + 1


def heard(data):
    tick()
    write(data)
    if data[1] != 2:
        told[0] = clock[0]


strip.write = heard
same.heard[0] = True
number = banlanx.nearby(3)[0]["address"]
manage.add("banlanx", number)


def check(name, passed, detail):
    results.append(bool(passed))
    print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}", flush=True)


def fresh(pieces):
    """The strip as somebody left it, and its light."""
    network._running.clear()
    clock[0] += 25 * 3600
    strip.table = (6, 255, 0, 0, 6, 0, 255, 0) + (0,) * 48 if pieces else None
    strip.now.update(power=1, mode=3, effect=5, level=200, color=(9, 8, 7), speed=4)
    manage.adjust(number, length=4350, spacing=50, near=False)
    lamp = lit()
    if pieces:
        draw(lamp, (0, 0, 0), 1)
        lamp = lit()
    told[0], stored[0] = None, 0
    return lamp


def lit():
    network._running.clear()
    return network.find(set(), {})[0]


def draw(lamp, color, seconds, look=None):
    end = clock[0] + seconds
    lamp.look = look or {"pattern": "", "colors": (), "seconds": 6., "level": 1.}
    while clock[0] < end:
        begin = clock[0]
        try:
            lamp.draw(bytes(color) * (lamp.device.rows * lamp.device.columns))
        except OSError:
            break
        clock[0] = max(clock[0], begin + .25)
        tick()


def some():
    return [random.randrange(256) for _ in range(3)]


def on_strip(color):
    return bytes(strip.now["color"]) == bytes(color).translate(banlanx.LINEAR) and strip.now["mode"] == 1


random.seed(1)
lamp, wrong = fresh(False), 0
for _ in range(8 * 720):
    color = some()
    draw(lamp, color, 5)
    wrong += not on_strip(color)
check("colors", stored[0] <= 30 and not wrong, f"{stored[0]} stored of {8 * 720}, {wrong} not shown")
lamp.release()

lamp = fresh(False)
manage.adjust(number, near=True)
lamp = lit()
states = set()
for i in range(8 * 720):
    draw(lamp, color := some(), 5, {"pattern": "wave", "colors": ((0xFF0000, 0x00FF00)[i % 2], 0x0000FF), "seconds": 6., "level": 1.})
    states.add(lamp.state)
check("effects", stored[0] <= 30 and on_strip(color) and len(states) == 2, f"{stored[0]} stored of {8 * 720}; at the end it shows our color: {on_strip(color)}; {states}")
lamp.release()

lamp, states = fresh(True), []
for _ in range(8 * 60):
    draw(lamp, some(), 30)
    states.append(lamp.state)
    lamp.release()
    lamp.shut()
    end = clock[0] + 30
    while clock[0] < end:
        clock[0] += .5
        tick()
    lamp = lit()
check("switched", stored[0] <= 40 and "used up" in states[-1] and strip.now["mode"] == 3 and states.count("Lit") >= 30,
      f"{stored[0]} stored; lit {states.count('Lit')} times, then {states[-1]!r}, and it shows mode {strip.now['mode']}")
clock[0] += 25 * 3600
draw(lamp, (200, 100, 0), 10)
check("next day", lamp.state == "Lit" and strip.now["mode"] == 7, lamp.state)
lamp.release()

lamp = fresh(True)
draw(lamp, some(), 5)
told[0], stored[0] = None, 0
for _ in range(1200):
    draw(lamp, some(), 3)
check("pieces", stored[0] == 0, f"{stored[0]} stored of 1200")
# When the connection breaks, the strip stores the last picture. Each is counted, and once the 40 of a day are used up it is reached again only every 10 minutes:
# in 8 hours with a break each 60 s at most 40 + 48, not 400
lamp.release()
lamp = fresh(True)
draw(lamp, some(), 5)
told[0], stored[0], counted, end = None, 0, len(wear.changes(lamp.worn.file)), clock[0] + 8 * 3600
while clock[0] < end:
    draw(lamp, some(), 60)
    strip.there = False
    for _ in range(40):  # draw() ends when the strip is lost, but the hub goes on
        draw(lamp, some(), .25)
    strip.there = True
losses = len(wear.changes(lamp.worn.file)) - counted
check("breaks", 40 <= stored[0] <= 90 and abs(losses - stored[0]) <= 2, f"{stored[0]} stored, {losses} counted")
lamp.release()
lamp = fresh(True)
draw(lamp, some(), 5)
dark = 0
for i in range(60):
    draw(lamp, some(), 5)
    dark += lamp.state != "Lit" or strip.now["mode"] != 7
    manage.adjust(number, length=4000 + 10 * i)
    network.find({number}, {})  # as the hub looks
    draw(lamp, some(), 1)  # it is let go
    lamp.release()
    lamp = lit()
check("length", not dark, f"dark {dark} of 60 times; {lamp.state}")
print("Strip day check:", "PASS" if all(results) else "FAIL")
sys.exit(not all(results))
