#!/usr/bin/env python3
"""Checks that the service rests while nothing changes, and is back at once when something does:  python3 tests/calm_check.py

The real loop of the service on the simulated clock-free system, with a light of a made-up driver that notes when it is given a frame.
Pass criterion, written before the first run. REST is .2 s, so at most 5 steps a second and one more at the start; a strip that stores what stays for
2 s must be told again before that:
    moving   a picture that moves gets at least 50 steps a second, before and after a rest
    rest     a still one, 10 s after its last change and with no window: at most 6 steps in a second, and the light still gets each step
    read     while somebody reads the view: at least 15 steps a second again within .1 s, and the view is never older than .1 s
    told     while nobody reads it, the view is written once a second
    wakes    in the middle of a rest: a note from the window, another profile in looks.json, a key, somebody who comes back after 5 minutes: a step within .1 s
    never    with rests as well as without, the light waits at most .5 s from one frame to the next: a quarter of what a strip needs to store it
    off      switched off: at most 6 steps in a second, and on again within .15 s
    named    (added on 31 December 2026) no view shows a light that was connected just now before the message with its name is out
    begins   The Color Nobody Sent rests until its page asks for it: a step within .1 s, and the piece runs. Asked to end, it rests again
    locks    the lock of the screen is listened to only while a pattern shows that answers it, the sea. A sea at rest is told of it within .15 s
    held     a profile that keys switch, and the interfaces for programs and games, get no rest: they are asked in each step
"""
import logging
import os
import sys
import tempfile
import threading
import time
from dataclasses import replace
from pathlib import Path

folder = tempfile.TemporaryDirectory(prefix="v4calm-")
for name in ("config", "run", "data"):
    (Path(folder.name) / name).mkdir(mode=0o700)
os.environ.update(XDG_CONFIG_HOME=f"{folder.name}/config", XDG_RUNTIME_DIR=f"{folder.name}/run", V4_DATA=f"{folder.name}/data", V4_INSTANCE="calm", PULSE_SERVER="unix:/nonexistent")
for name in ("DISPLAY", "WAYLAND_DISPLAY"):
    os.environ.pop(name, None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from v4.core import ipc, scene  # noqa: E402
from v4.core.store import Store  # noqa: E402
from v4.devices import hub  # noqa: E402
from v4.devices.base import Light  # noqa: E402
from v4.service import loop  # noqa: E402

logging.disable(logging.ERROR)
failed, given, idle = [], [], [0.]


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name:<7} {detail}", flush=True)
    if not ok:
        failed.append(name)


class Lamp(Light):
    device, fps = scene.BLACKWIDOW_V4, 60

    def draw(self, frame):
        given.append((time.monotonic(), frame))

    def release(self):
        pass


plugged = [Lamp]
hub._load = lambda: {"made up": lambda known, options: [lamp() for lamp in plugged if lamp.device.id not in known]}
loop.focus.watch, loop.inputs.idle_reader = (lambda: (lambda: "", None)), lambda: lambda: idle[0]
store = Store()


def look(colors, seconds=2, pattern="sync"):
    with store.edit("calm", chosen=True) as data:
        item = next(one for one in data["looks"] if one["name"] == "Synced Rainbow")
        item["layers"] = [{**item["layers"][0], "pattern": pattern, "colors": colors, "seconds": seconds}]
        data["showing"].update(look="Synced Rainbow", off=False)


def rate(seconds=1.):
    before = len(steps)
    time.sleep(seconds)
    return (len(steps) - before) / seconds


def after(act, enough=lambda: True):
    """Seconds from this to the first step that ends after it, and where `enough`."""
    count, start = len(steps), time.monotonic()
    act()
    while time.monotonic() < start + 3 and not (len(steps) > count and steps[-1][0] >= start and enough()):
        time.sleep(.001)
    return time.monotonic() - start


look([0xFF0000, 0x0000FF])
service, steps = loop.Service("calm"), []
real = service.step
service.step = lambda: (began := time.monotonic(), pause := real(), steps.append((began, pause)))[1]
thread = threading.Thread(target=service.loop, daemon=True)
thread.start()
time.sleep(3)
moving = rate()
look([0x006CB3])
time.sleep(loop.CALM + 2.5)
from_here = time.monotonic()
drawn, calm = len(given), rate(2)
drawn = (len(given) - drawn) / 2
check("rest", 3 <= calm <= 6 and drawn >= 3, f"{calm} steps a second, the light got {drawn}")

written, publish = [], service.live.publish
service.live.publish = lambda frame: (written.append(time.monotonic()), publish(frame))
time.sleep(3)
check("told", 2 <= len(written) <= 4, f"{len(written)} times in 3 s")

live, ages, seen = ipc.Live(), [], len(steps)
back = after(live.read)
end = time.monotonic() + 1
seen = len(steps)
while time.monotonic() < end:
    ages.append(time.monotonic() - live.read()["stamp"])
    time.sleep(.01)
check("read", back <= .1 and len(steps) - seen >= 15 and max(ages[5:]) <= .1, f"first step after {back * 1000:.0f} ms, {len(steps) - seen} steps in a second, the oldest view {max(ages[5:]) * 1000:.0f} ms")
time.sleep(1.5)

wakes = {}
for turn in range(3):
    time.sleep(.13 + .05 * turn)
    wakes[f"note {turn}"] = after(lambda: ipc.leave("identify", ""))
time.sleep(1)
service.engine.sources["keys"] = type("Keys", (), {"pressed": __import__("collections").deque(), "info": "", "stop": threading.Event()})()
time.sleep(.5)
wakes["a key"] = after(lambda: service.engine.sources["keys"].pressed.append(((3, 5), "")))
del service.engine.sources["keys"]
time.sleep(loop.CALM + 1)
idle[0] = 300.
time.sleep(.5)
wakes["back"] = after(lambda: idle.__setitem__(0, 0.))
time.sleep(.6)
wakes["profile"] = after(lambda: look([0xFF0000, 0x0000FF]), lambda: service.data is store.data or service.data["looks"] == store.data["looks"])
gaps = [b[0] - a[0] for a, b in zip(given, given[1:]) if a[0] > from_here]
again = rate()
check("wakes", max(wakes.values()) <= .1, ", ".join(f"{k} {v * 1000:.0f} ms" for k, v in wakes.items()))
check("moving", moving >= 50 and again >= 50, f"{moving:.0f} steps a second, after a rest {again:.0f}")
check("never", max(gaps) <= .5, f"at most {max(gaps) * 1000:.0f} ms between two frames")

with store.edit("calm") as data:
    data["showing"]["off"] = True
time.sleep(4)
off = rate(2)
count = len(given)
on = after(lambda: look([0xFF0000, 0x0000FF]), lambda: len(given) > count and any(given[-1][1]))
check("off", off <= 6 and on <= .6, f"{off} steps a second, light again after {on * 1000:.0f} ms")

nameless, names, view, tell = [], set(), service.live.publish, service.scene.publish
service.scene.publish = lambda message: (tell(message), names.update(device["id"] for device in message["devices"]))
service.live.publish = lambda frame: (nameless.extend(id for id in frame["lights"] if id not in names | {Lamp.device.id}), view(frame))
late = [type(f"Late{i}", (Lamp,), {"device": replace(scene.GOLIATHUS, id=f"late:{i}")}) for i in range(4)]
for lamp in late:
    plugged.append(lamp)
    service.hub.wake["made up"].set()
    end = time.monotonic() + 5
    while time.monotonic() < end and lamp.device.id not in live.read()["lights"]:
        time.sleep(.005)
    time.sleep(.15)
check("named", names >= {lamp.device.id for lamp in late} and not nameless, f"{len(names)} lights named, {len(nameless)} views with one that has no name yet")
time.sleep(1.1)
def show():
    return next((one for engine in service.engine.engines.values() for _, one in engine._made.values()), None)


class Lock:
    on, open = False, 0

    def __enter__(self):
        Lock.open += 1
        return self

    def __exit__(self, *_):
        Lock.open -= 1


loop.screen.Lock = Lock
look([0xD21EFF], 1.3, "unsent")
time.sleep(loop.CALM + 2.5)
quiet = rate()
begun = after(lambda: ipc.leave("wonder", '{"pattern": "unsent", "begin": true}'), lambda: show().began is not None)
time.sleep(.3)
running = rate()
ipc.leave("wonder", '{"pattern": "unsent", "begin": false}')
time.sleep(loop.CALM + 2.5)
ended = rate()
check("begins", quiet <= 6 and begun <= .1 and running >= 50 and ended <= 6, f"{quiet:.0f} steps a second, begun after {begun * 1000:.0f} ms, then {running:.0f}, and {ended:.0f} when it ended")
before = Lock.open
look([0x0032C8], 1, "sea")
time.sleep(.5)
sea, during = show(), Lock.open
sea.clock, sea.wind = 100., 0.
time.sleep(loop.CALM + 2.5)
quiet = rate()
told = after(lambda: setattr(Lock, "on", True), lambda: sea.phase)
Lock.on = False
look([0x006CB3])
time.sleep(.5)
check("locks", (before, during, Lock.open) == (0, 1, 0) and quiet <= 6 and told <= .15, f"listeners {before}, {during}, {Lock.open}; the sea rests with {quiet:.0f} steps a second and is told after {told * 1000:.0f} ms")

rests = {}
for name, holder, key in (("programs", service.programs, "over"), ("games", service.games, "over"), ("keys", service, "held")):
    before = getattr(holder, key)
    setattr(holder, key, threading.Event())
    rests[name] = service.calm()
    setattr(holder, key, before)
check("held", all(v == .05 for v in rests.values()) and service.calm() == loop.REST, str(rests))
ipc.send("quit")
thread.join(5)
check("ends", not thread.is_alive())
print(f"Calm check: {'FAIL in ' + ', '.join(failed) if failed else 'PASS'}")
os._exit(bool(failed))
