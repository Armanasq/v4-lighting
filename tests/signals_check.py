#!/usr/bin/env python3
"""Checks lights that follow the computer and other programs: from files like those of Linux, through the service, down to the bytes that made-up
lights get. No device is touched, and nothing of this computer's own load is judged.

    python3 tests/signals_check.py [part ...]

What each part must show stands in its docstring, written before its first run."""
import contextlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if "V4_CHECK" in os.environ:  # a part, see main()
    TMP = Path(os.environ["V4_CHECK"])
    os.environ.update(HOME=str(TMP), XDG_RUNTIME_DIR=str(TMP / "rt"), XDG_CONFIG_HOME=str(TMP / "config"), V4_HIDRAW=str(TMP / "hid"), V4_DATA=str(TMP / "app"),
                      XDG_SESSION_TYPE="x11", DBUS_SESSION_BUS_ADDRESS="unix:/nonexistent", PULSE_SERVER="unix:/nonexistent", V4_INSTANCE=TMP.name)
    for name in ("DISPLAY", "WAYLAND_DISPLAY"):
        os.environ.pop(name, None)
sys.path.insert(0, str(ROOT))
from v4.core import convert, ipc, looks, scene, secrets, settings, signals  # noqa: E402
from v4.core.layout import NAMES  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402
from v4.devices import hub  # noqa: E402
from v4.devices.base import Light  # noqa: E402
from v4.engine import player  # noqa: E402
from v4.service import loop, programs  # noqa: E402
from v4.system import sensors  # noqa: E402

KB, PAD = scene.BLACKWIDOW_V4, scene.GOLIATHUS
WHITE = {"pattern": "sync", "colors": [0xFFFFFF]}


class Seen(Light):
    """A light that remembers what it was given: [(when, frame), ...]."""
    feed = "maker"
    fps = 30

    def __init__(self, device):
        self.device, self.frames = device, []

    def draw(self, frame):
        self.frames.append((time.monotonic(), frame))

    def release(self):
        pass


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def linux():
    """Folders like /proc and /sys in place of the real ones, on Windows too."""
    sensors.WINDOWS, sensors.PROC, sensors.SYS = False, TMP / "proc", TMP / "sys"
    sensors.battery.sys = types.SimpleNamespace(platform="linux")
    return sensors.PROC, sensors.SYS


def serving(layers, *lights):
    """(the service with these lights and a profile of these layers, a function that lets it run for some seconds)"""
    (TMP / "app").mkdir(exist_ok=True)
    loop.Player.listen = lambda self, wanted: None
    loop.inputs.idle_reader = lambda: lambda: 0.
    loop.focus.watch = lambda: (lambda: "", None)
    hub._load = lambda: {"made up": lambda known, options: [light for light in lights if light.device.id not in known]}
    service = loop.Service()
    with loop.Store().edit("A profile", chosen=True) as data:
        looks.add(data, "Tried", layers)
        data["change"]["spread"] = False
        looks.show(data, "Tried")

    def run(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            time.sleep(max(.001, min(service.step(), .02)))
    end = time.monotonic() + 60
    while time.monotonic() < end and not all(light.frames for light in lights):
        run(.05)
    return service, run


@contextlib.contextmanager
def ticking(proc, busy, idle):
    """/proc/stat as time goes by: every tenth of a second so many more ticks in user and as many in system, and idle ones."""
    over = threading.Event()

    def write():
        count = 0
        while not over.wait(.1):
            count += 1
            put(proc / "new", f"cpu  {100 + busy * count} 0 {100 + busy * count} {800 + idle * count} 0 0 0 0 0 0\n")
            (proc / "new").replace(proc / "stat")
    thread = threading.Thread(target=write)
    thread.start()
    try:
        yield
    finally:
        over.set()
        thread.join()


def elsewhere(port):
    """Whether this port answers at another address of this computer too. 127.0.0.2 does if every address is listened on, and no check may reach a real one."""
    with socket.socket() as link:
        link.settimeout(2)
        return not link.connect_ex(("127.0.0.2", port))


PARTS = {}


def part(function):
    PARTS[function.__name__] = function
    return function


@part
def smoke():
    """The load of the processor, from a file like /proc/stat to a keyboard. proc(5): the first four numbers are the time in user, nice, system and
    idle. It starts at 100 0 100 800, and then grows by 50 0 50 300 every tenth of a second: of 400 ticks 100 are busy, so 25 %. A layer
    of white whose strength follows it, on black, gives 255 x .25 = 63.75, so byte 64 for each color of every key (engine.h: fading to black is
    exactly a scaling of the value). While the file stands still nobody knows the load, so the keys are dark. Nothing reads the
    file once the profile no longer follows it. (The first version let the file grow only once and saw 27: no time that passes is no load that
    is known, so the layer rightly went out again.)"""
    proc, _ = linux()
    put(proc / "stat", "cpu  100 0 100 800 0 0 0 0 0 0\ncpu0 1 1 1 1\n")
    keys = Seen(KB)
    service, run = serving([{**WHITE, "signal": {"name": "cpu", "as": "strength"}}], keys)
    run(.7)
    dark = not any(keys.frames[-1][1])
    with ticking(proc, 50, 300):
        run(1.5)
    seen = {bytes(keys.frames[-1][1][3 * (led.row * KB.columns + led.column):][:3]) for led in KB.leds}
    with loop.Store().edit("White", chosen=True) as data:
        looks.find(data, "Tried")["layers"] = [WHITE]
    run(.3)
    return dark and seen == {bytes([64] * 3)} and not service.sensors.names, f"dark at first: {dark}, then {[tuple(color) for color in seen]}, read on for {set(service.sensors.names)}"


def rows(name, count=10, pitch=10.):
    """A row of lights, one every `pitch` mm."""
    return Device(name, name, "other", pitch * count, 10., 1, count, tuple(Led(0, i, ((pitch * (i + .5), 5.),)) for i in range(count)))


def playing(layers, *placed, **changes):
    """A Player for these (device, x, angle) on a desk, with a profile of these layers."""
    loop.Player.listen = lambda self, wanted: None
    data = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    looks.add(data, "Tried", layers)
    looks.show(data, "Tried")
    data["desk"]["arrangements"]["My desk"]["devices"] = [{"id": device.id, "x": x, "y": 0., "angle": angle, "on": True} for device, x, angle in placed]
    data["devices"].update(changes)
    play = loop.Player()
    play.arrange(data, [device for device, *_ in placed], {})
    return play


def settled(play, start=100., **what):
    """The frames once the engine's fade is over."""
    for i in range(31):
        found = play.frames(start + i / 30, 0., **what)
    return found


def lit(frame):
    return [i for i in range(len(frame) // 3) if any(frame[3 * i:3 * i + 3])]


def at(value, name="cpu", low=0, high=100):
    return {name: {"value": value, "low": low, "high": high, "label": name, "unit": ""}}


@part
def files():
    """Every number of the computer, from files as the kernel's documentation has them, worked out by hand. MemTotal 16000000 kB, MemAvailable
    4000000: 75 %. An Intel chip whose package says 71000 and a core 75000: 71 degrees; an AMD one with Tctl 80000 and Tdie 70000: 70; without either
    the thermal zone x86_pkg_temp, 55000: 55. Of two graphics cards the one that is awake: 63 % and 48000: 48 degrees; the other sleeps and is not
    read, 99. Of the network the card, which has a device, and not the bridge over it: 5000000 bytes more in and 2500000 out in a second is
    60 Mbit/s. The battery 80 %, and not the 10 of a mouse. In empty folders nothing is there but the time of day, which
    comes from no file, and damaged files give nothing instead of an error. Asked for 3 s the thread reads at most 7 times, and not once more when nobody wants it."""
    proc, system = linux()
    sensors.battery.SUPPLIES = system / "class/power_supply"
    empty = {name: value for name, value in sensors.read(sensors.Linux(), sensors.NAMES).items() if name != "fullscreen"}     # that comes from the windows on the screen, where there is one
    put(proc / "meminfo", "MemTotal:       16000000 kB\nMemFree:         1000000 kB\nMemAvailable:    4000000 kB\n")
    chip = system / "class/hwmon/hwmon3"
    zone, supplies = system / "class/thermal/thermal_zone0", system / "class/power_supply"
    for path, text in {zone / "type": "x86_pkg_temp", zone / "temp": "55000", supplies / "BAT0/type": "Battery", supplies / "BAT0/capacity": "80",
                       supplies / "mouse/type": "Battery", supplies / "mouse/scope": "Device", supplies / "mouse/capacity": "10"}.items():
        put(path, text + "\n")
    source = sensors.Linux()
    warm = [source.cpu_temperature()]
    for name, said in (("coretemp", (("Package id 0", 71000), ("Core 0", 75000))), ("k10temp", (("Tctl", 80000), ("Tdie", 70000)))):
        put(chip / "name", name + "\n")
        for number, (label, value) in enumerate(said, 1):
            put(chip / f"temp{number}_label", label + "\n"), put(chip / f"temp{number}_input", f"{value}\n")
        warm.append(source.cpu_temperature())
    for card, state, load, heat in (("card0", "active", 63, 48000), ("card1", "suspended", 99, 99000)):
        there = system / "class/drm" / card / "device"
        put(there / "power/runtime_status", state + "\n"), put(there / "gpu_busy_percent", f"{load}\n"), put(there / "hwmon/hwmon5/temp1_input", f"{heat}\n")
    net, clock = system / "class/net", [50.]
    (net / "eth0/device").mkdir(parents=True)
    sensors.time = type("Clock", (), {"monotonic": staticmethod(lambda: clock[0]), "sleep": staticmethod(time.sleep)})

    def counted(received, sent):
        for name in ("eth0", "br0"):
            put(net / name / "statistics/rx_bytes", f"{received}\n"), put(net / name / "statistics/tx_bytes", f"{sent}\n")
    counted(1000, 2000)
    first = source.network()
    counted(5001000, 2502000)
    clock[0] += 1
    found = [round(source.memory()), *map(round, warm), source.gpu(), source.gpu_temperature(), first, round(source.network(), 6), source.battery()]
    for path in (proc / "meminfo", chip / "temp1_input", net / "eth0/statistics/rx_bytes", supplies / "BAT0/capacity", proc / "stat"):
        put(path, "cpu MemTotal: MemAvailable: \0 what")
    damaged = sensors.read(source, ("memory", "network", "battery", "cpu"))
    count, both = [], sensors.Sensors()
    sensors.Linux.memory = lambda self: count.append(1) or 5.
    both.want({"memory"})
    time.sleep(3)
    asked, said = len(count), both.values
    both.want(())
    time.sleep(.7)
    count.clear()
    time.sleep(1.2)
    good = (list(empty) == ["hour"] and 0 <= empty["hour"] < 24 and round(empty["hour"] * 12, 6) % 1 == 0 and found == [75, 55, 71, 70, 63, 48, None, 60, 80] and damaged == {} and 5 <= asked <= 7 and said == {"memory": 5.}
            and not count and both.values == {})
    return good, f"{found}, empty {empty}, damaged {damaged}, asked {asked} times in 3 s and {len(count)} after that"


@part
def windows():
    """The load of a graphics card from names as Windows gives them: two programs that keep one engine busy for 30 and 25 %, and another engine at 40: 55.
    What this computer can say itself is within what is possible: with its real files or calls, so on Windows this is where those are tried."""
    engines = {"pid_10_luid_0x0_0x9_phys_0_eng_0_engtype_3D": 30., "pid_20_luid_0x0_0x9_phys_0_eng_0_engtype_3D": 25., "pid_10_luid_0x0_0x9_phys_0_eng_5_engtype_Copy": 40.}
    busiest, names = sensors.busiest(engines), sensors.offered()
    source = sensors.reader()
    sensors.read(source, names)
    time.sleep(.5)
    said = sensors.read(source, names)
    possible = all(0 <= value <= {"network": 1e6, "cpu_temperature": 120, "gpu_temperature": 120}.get(name, 100) for name, value in said.items())
    return busiest == 55 and sensors.busiest({}) is None and {"cpu", "memory"} <= set(names) and possible, f"{busiest}, this computer offers {names}"


@part
def bar():
    """A bar goes over the desk and not over each device. Two rows of ten lights, 10 mm apart, with their middles 200 mm left and right of the middle
    of the desk: lights at -245 to -155 and at 155 to 245, 490 mm from first to last. At 50 % it ends at 0: all of the left row, none of the right (by device
    it would be five of each). At 90 % it ends at 196: also 155, 165, 175, 185 and 195, so five. With the right row turned around these are its last
    five. At 0 none, at 100 all, and so beyond both. From 60 to 80 degrees, 70 is the 50 % from before, and with both exchanged 65 is 75 %, which ends
    at 122.5: again the left row. A layer for the right row alone at 50 % lights five of it. The mousepad, one light whose middle is at 0 and that reaches from -460
    to 460, is lit from 50 % on. Under the bar the layer below shows."""
    left, right = rows("a:left"), rows("b:right")
    signal = {"name": "cpu", "as": "bar"}

    def shown(value, angle=0., **more):
        play = playing([{**WHITE, **{key: value for key, value in more.items() if key == "lights"}, "signal": {**signal, **{key: value for key, value in more.items() if key != "lights"}}}],
                       (left, -200., 0.), (right, 200., angle))
        found = settled(play, readings=at(value))
        return len(lit(found[left.id])), lit(found[right.id])
    five, every = [0, 1, 2, 3, 4], list(range(10))
    got = [shown(50), shown(90), shown(90, 180.), shown(0), shown(100), shown(250), shown(-9), shown(70, low=60, high=80), shown(65, low=80, high=60), shown(50, lights=[{"device": right.id}])]
    want = [(10, []), (10, five), (10, [5, 6, 7, 8, 9]), (0, []), (10, every), (10, every), (0, []), (10, []), (10, []), (0, five)]
    pad = [lit(settled(playing([{**WHITE, "signal": signal}], (PAD, 0., 0.)), readings=at(value))[PAD.id]) for value in (49, 50)]
    under = settled(playing([{"pattern": "sync", "colors": [0x0000FF]}, {**WHITE, "signal": signal}], (left, 0., 0.)), readings=at(50))[left.id]
    layers = under == b"\xff\xff\xff" * 5 + b"\0\0\xff" * 5
    return got == want and pad == [[], [0]] and layers, f"{'as worked out' if got == want else got}, mousepad at 49 and 50 %: {pad}, over blue: {layers}"


@part
def color():
    """Between the layer's colors: black, red and white at 0, 25, 50 and 100 % are black, 128 0 0 (half of 255 is 127.5), red and white. Above 80: a layer
    shows at 81 and not at 80, below 20 at 19 and not at 20. Without a reading neither it nor one that follows a signal shows. A way that this version does
    not know leaves the layer as it is. A change that would come within .5 s of the last one waits: the engine fades for .4 s and would never arrive."""
    row = rows("a:row")

    def shown(layer, readings):
        return tuple(settled(playing([layer], (row, 0., 0.)), readings=readings)[row.id][:3])
    ramp = {"pattern": "sync", "colors": [0, 0xFF0000, 0xFFFFFF], "signal": {"name": "cpu", "as": "color"}}
    ramps = [shown(ramp, at(value)) for value in (0, 25, 50, 100)]
    only = [any(shown({**WHITE, "only": {"name": "cpu", side: limit}}, at(value))) for side, limit, value in (("above", 80, 81), ("above", 80, 80), ("below", 20, 19), ("below", 20, 20))]
    nothing = [any(shown(layer, {})) for layer in (ramp, {**WHITE, "only": {"name": "cpu", "above": 0}}, {**WHITE, "signal": {"name": "cpu", "as": "bar"}})]
    later = shown({**WHITE, "signal": {"name": "cpu", "as": "spin"}}, {})
    play, taken = playing([{**WHITE, "signal": {"name": "cpu", "as": "strength"}}], (row, 0., 0.)), []
    for i in range(300):  # 5 s in which it changes with every picture
        play.frames(100 + i / 60, 0., at(i % 2 * 100))
        taken.append(play.drawn["desk"][2])
    good = (ramps == [(0, 0, 0), (128, 0, 0), (255, 0, 0), (255, 255, 255)] and only == [True, False, True, False] and not any(nothing) and later == (255, 255, 255)
            and 9 <= len(set(taken)) <= 11)
    return good, f"{ramps}, above and below {only}, without a reading {nothing}, a later way {later}, {len(set(taken))} changes in 5 s"


@part
def typing():
    """A change of a signal makes the engine fade for .4 s, and a key pressed in that time lights late. So while keys are pressed, five a second, changes
    wait for 2 s: in 10 s at most 6, and at least four of five presses reach half of their light within a twentieth of a second, as they all do without a signal."""
    glow, small = {"pattern": "glow", "colors": [0xFFFFFF], "seconds": .5}, {"pattern": "sync", "colors": [0xFF0000], "lights": [{"device": KB.id, "keys": ["Esc"]}]}

    def quick(layers):
        play, prompt, changes, places = playing(layers, (KB, 0., 0.)), 0, set(), [(3, column) for column in range(3, 11)]
        for i in range(600):
            now, press = 100 + i / 60, i // 12
            row, column = places[press % 8]
            if not i % 12:
                play.press((row, column))
            frame = play.frames(now, 0., at(30 + 40 * (int(now * 2) % 2)))[KB.id]
            changes.add(play.drawn["desk"][2])
            prompt += i % 12 == 3 and frame[3 * (row * KB.columns + column)] >= 128
        return prompt, len(changes)
    without, with_ = quick([glow]), quick([glow, {**small, "signal": {"name": "cpu", "as": "strength"}}])
    return without[0] == 50 and with_[0] >= 40 and with_[1] <= 6, f"of 50 presses {without[0]} in time without a signal, {with_[0]} with one, which changed {with_[1]} times"


@part
def kept():
    """The file: what a layer follows is kept as it is, also what this version does not know of it, and is not a change. What makes no sense costs that layer and
    is said. A file without any of it stays as it was, and a look for another computer keeps its signals."""
    data = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    layer = {"id": 1, **WHITE, "signal": {"name": "cs.health", "as": "spin", "new": [1, {"a": 2}]}, "only": {"name": "later", "above": 3, "until": 9}}
    looks.add(data, "New", [layer])
    again, problems = looks.clean(json.loads(json.dumps(data)))
    out = looks.exported(again, ["New"])["looks"][0]["layers"][0]
    bad = [{"signal": 5}, {"signal": {"name": "cpu"}}, {"signal": {"name": 1, "as": "bar"}}, {"signal": {"name": "cpu", "as": "bar", "low": "x"}},
           {"only": {"name": "cpu", "above": float("nan")}}, {"only": {}}, {"signal": {"name": "cpu", "as": ["bar"]}}]
    said = [looks.layer_problem({**WHITE, **entry}) for entry in bad]
    return not problems and out == layer and again == data and said == [next(iter(entry)) for entry in bad], f"problems {problems}, kept {out == layer}, damaged ones named {said}"


def switched(on):
    with loop.Store().edit("Programs") as data:
        data["app"]["programs"] = on
        data["app"]["brightness"] = 50


def told(run, message):
    """The answer to a message while the service runs."""
    answer = []

    def tell():
        try:
            answer.append(ipc.tell(message))
        except OSError as error:
            answer.append(error)
    thread = threading.Thread(target=tell)
    thread.start()
    while thread.is_alive():
        run(.02)
    return answer[0]


@part
def interface():
    """From a program to the bytes. Off until it is switched on: no socket. Then the socket has mode 0600, in a folder with 0700. All lights are at 50 %. A program
    colors W and A FF8000: they get 128 64 0 (half of 255 is 127.5), every other key stays dark, and .8 s after its second is over W is dark too. The
    signal "build" at 25 of 0 to 50 is half of white at 50 %: 64. A forgotten one leaves the keys dark. The list has the keyboard with its W, the profile and
    the signal. A light that wears out has only the three colors of the settings, red, red at 50 % and in the end green, and a program is told so. A chosen profile shows, and a second one at once is refused. Switched off again,
    the socket is gone and so is what programs said."""
    keys, slow = Seen(KB), Seen(rows("c:slow", 1))
    slow.one_color = True
    service, run = serving([{**WHITE, "signal": {"name": "build", "as": "strength"}, "lights": [{"device": KB.id, "keys": ["H"]}]}, {"pattern": "sync", "colors": [0xFF0000], "lights": [{"device": slow.device.id}]}], keys, slow)
    door = secrets.folder() / ipc.KEY if ipc.WINDOWS else ipc.RUNTIME / ipc.DOOR
    absent, off = not door.exists(), isinstance(told(run, {"do": "list"}), OSError)
    switched(True)
    run(1.)
    modes = [oct(path.stat().st_mode & 0o777) if os.name == "posix" else usual for path, usual in ((door, "0o600"), (door.parent, "0o700"))]
    key = lambda name: tuple(keys.frames[-1][1][3 * (NAMES[name][0] * KB.columns + NAMES[name][1]):][:3])  # noqa: E731
    colored = told(run, {"do": "color", "device": KB.id, "keys": {"W": "#FF8000", "A": "#ff8000"}, "seconds": 1})
    run(.8)
    during = key("W"), key("A"), key("S"), key("H")
    run(1.)
    after = key("W")
    told(run, {"do": "signal", "name": "build", "value": 25, "low": 0, "high": 50, "seconds": 1.5, "label": "The build", "unit": "files"})
    run(1.)
    signal, listed = key("H"), told(run, {"do": "list"})
    run(1.5)
    forgotten = key("H")
    refused = told(run, {"do": "color", "device": slow.device.id, "color": "#0000FF"})
    run(.3)
    with loop.Store().edit("Another") as data:
        looks.add(data, "Green", [{"pattern": "sync", "colors": [0x00FF00]}])
    chosen, again = told(run, {"do": "profile", "name": "Green"}), told(run, {"do": "profile", "name": "Tried"})
    run(1.)
    green = key("Q")
    told(run, {"do": "signal", "name": "build", "value": 1, "seconds": 100})
    switched(False)
    run(1.)
    gone = not door.exists() and isinstance(told(run, {"do": "list"}), OSError) and service.readings == {}
    device = next(one for one in listed["devices"] if one["id"] == KB.id)
    colors = list(dict.fromkeys(tuple(frame) for _, frame in slow.frames))
    lists = ("W" in device["keys"] and device["lights"] == len(KB.leds) and device["colorable"] and "Tried" in listed["profiles"]
             and listed["signals"]["build"] == {"value": 25, "low": 0, "high": 50, "label": "The build", "unit": "files"})
    good = (absent and off and modes == ["0o600", "0o700"] and colored == {"ok": True} and during == ((128, 64, 0), (128, 64, 0), (0, 0, 0), (0, 0, 0)) and after == (0, 0, 0)
            and signal == (64, 64, 64) and forgotten == (0, 0, 0) and lists and refused["ok"] is False and colors == [(255, 0, 0), (128, 0, 0), (0, 128, 0)] and chosen == {"ok": True, "profile": "Green"} and again["ok"] is False and green == (0, 128, 0) and gone)
    return good, (f"off {absent, off}, {modes}, W A S H {during}, later {after}, H {signal} then {forgotten}, list {lists}, {refused}, steady light {colors}, "
                  f"{chosen}, {again}, {green}, off again {gone}")


@part
def refuses():
    """Every message that is not right gets a reason and changes nothing: no JSON, no object, numbers that are none, are too large or too many, names with
    other signs, a signal of the computer itself, unknown devices, keys and lights, colors that are none, texts too long, and the 65th signal. A color
    for a day lasts 5 s at most, and no second one makes a first last longer."""
    known = programs.Programs(lambda: ([KB], set(), {"devices": {}, "looks": []}, {}))
    good_signal, good_color = {"do": "signal", "name": "a", "value": 1}, {"do": "color", "device": KB.id, "color": "#000001"}
    bad = [{}, {"do": 5}, {"do": ["signal"]}, {"do": "quit"}, *({**good_signal, **wrong} for wrong in (
        {"value": None}, {"value": "1"}, {"value": True}, {"value": float("nan")}, {"value": float("inf")}, {"value": 10 ** 400}, {"name": ""}, {"name": "A"}, {"name": "a" * 41}, {"name": "a\n"},
        {"name": None}, {"name": "cpu"}, {"low": 5, "high": 5}, {"seconds": 0}, {"seconds": 1e9}, {"label": "x" * 41}, {"label": "a\nb"}, {"unit": 5})), *({**good_color, **wrong} for wrong in (
            {"device": "x"}, {"device": ["x"]}, {"device": None}, {"color": "red"}, {"color": 5}, {"color": "#00000g"}, {"color": "#0000001"}, {"keys": {"Foo": "#000000"}}, {"keys": ["W"]}, {"lights": {"9999": "#000000"}},
            {"lights": {"-1": "#000000"}}, {"seconds": 86400}, {"seconds": -1})), {"do": "color", "device": KB.id}, {"do": "profile", "name": 5}, {"do": "profile", "name": "x" * 41}]
    passed = []
    for message in bad:
        try:
            known.answer(message)
            passed.append(message)
        except programs.Refused:
            pass
    clean = not known.given and not known.colors
    for number in range(80):
        with contextlib.suppress(programs.Refused):
            known.answer({**good_signal, "name": f"s{number}"})
    many, now = len(known.given), time.monotonic()
    known.answer({**good_color, "color": "#FFFFFF", "seconds": 5})
    known.answer({"do": "color", "device": KB.id, "keys": {"W": "#FF0000"}, "seconds": .5})
    held = [known.painted(now + after).get(KB.id, {}) for after in (.1, 1, 5.5)]
    colors = [(cells.get(NAMES["W"]), cells.get(NAMES["Q"])) for cells in held]
    return (not passed and clean and many == 64 and colors == [(0xFF0000, 0xFFFFFF), (None, 0xFFFFFF), (None, None)],
            f"{len(bad)} wrong ones, taken: {passed}, {many} signals, W and Q after .1, 1 and 5.5 s: {colors}")


@part
def hostile():
    """Twelve connections at once that send what they can for 6 s: garbage, a line without an end, lists in each other 20000 deep, thousands of good messages, lists
    of all devices without ever reading the answer, and connections that come and go. The keyboard, with a moving effect, gets at least 85 % of the pictures it
    got in the 6 s before, no gap is .1 s longer than the longest before, the memory of the service grows by less than 30 MB, and after that a program that behaves is
    answered. Speed is only judged with eight cores or more."""
    import resource
    keys = Seen(KB)
    service, run = serving([{"pattern": "wave", "seconds": 2}], keys)
    switched(True)
    run(1.5)

    def pictures(seconds):
        start = len(keys.frames)
        run(seconds)
        when = [at for at, _ in keys.frames[start:]]
        return len(when), max(b - a for a, b in zip(when, when[1:]))
    calm, memory = pictures(6), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    attack = """
import socket, sys, threading, time
path, end = sys.argv[1], time.time() + 6.5
def flood(text, read):
    while time.time() < end:
        try:
            link = socket.socket(socket.AF_UNIX); link.settimeout(1); link.connect(path)
            if read: threading.Thread(target=lambda: [None for _ in iter(lambda: link.recv(65536), b"")], daemon=True).start()
            while time.time() < end: link.sendall(text)
        except OSError: pass
        finally: link.close()
def knock():
    while time.time() < end:
        try:
            link = socket.socket(socket.AF_UNIX); link.settimeout(1); link.connect(path); link.close()
        except OSError: pass
color = b'{"do":"color","device":"%s","color":"#%%s"}\\n' % sys.argv[2].encode()
texts = [(bytes(range(1, 256)) * 100, True), (b"x" * 65536, True), (b"[" * 20000 + b"\\n", True), (b'{"do":"signal","name":"a","value":1}\\n' * 1000, True), (b'{"do":"list"}\\n' * 1000, False),
         ((color % b"FFFFFF" + color % b"000000") * 200, True), (b"{}\\n" * 10000, True), (b"\\n" * 60000, True), (b'{"do":"profile","name":"Tried"}\\n' * 500, True), (b'{"do":"list"}\\n' * 1000, True)]
threads = [threading.Thread(target=flood, args=text) for text in texts] + [threading.Thread(target=knock) for _ in range(2)]
[thread.start() for thread in threads]; [thread.join() for thread in threads]
"""
    rude = subprocess.Popen([sys.executable, "-c", attack, str(ipc.RUNTIME / ipc.DOOR), KB.id])
    under = pictures(6)
    rude.wait(30)
    run(1.)
    grown = (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - memory) / 1024
    answered = told(run, {"do": "list"})
    quick = (os.cpu_count() or 1) < 8 or under[0] >= .85 * calm[0] and under[1] < calm[1] + .1
    return (quick and grown < 30 and isinstance(answered, dict) and answered["ok"] is True and service.programs.thread.is_alive(),
            f"{calm[0]} pictures before and {under[0]} under attack, longest gap {calm[1]:.3f} and {under[1]:.3f} s, {grown:.0f} MB more, answered after that: {str(answered)[:80]}")


@part
def token():
    """The way for Windows, tried here: TCP on 127.0.0.1 alone, with a token in a file that only the user may read. Who sends no token, a wrong one, or a
    web page's request is hung up on without a word; who has it is answered. Each start has another token. Whoever reads the file may come at once: the port
    is open before the file is written."""
    tokens, early, write = [], [], secrets.write

    def written(name, data):
        with socket.socket() as link:
            early.append(not link.connect_ex(("127.0.0.1", data["port"])))
        write(name, data)
    secrets.write = written
    ipc.WINDOWS = True
    for _ in range(2):
        door = programs.Programs(lambda: ([], set(), {"devices": {}, "looks": []}, {}))
        door.switch(True)
        end = time.monotonic() + 5
        while time.monotonic() < end and not secrets.read(ipc.KEY).get("token"):
            time.sleep(.02)
        said = secrets.read(ipc.KEY)
        tokens.append(said["token"])
        mode = "" if os.name == "nt" else oct((secrets.folder() / ipc.KEY).stat().st_mode & 0o777)
        answers = []
        for first in (b'{"do": "list"}\n', b'{"token": "x"}\n', b'{"token": 5}\n', b"POST / HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n", json.dumps({"token": said["token"]}).encode() + b"\n"):
            with socket.create_connection(("127.0.0.1", said["port"]), 3) as link:
                link.sendall(first)
                try:
                    answers.append(link.recv(1000))
                except ConnectionError:
                    answers.append(b"")
        told_ = ipc.tell({"do": "signal", "name": "a", "value": 5})
        answers += [b"open"] * elsewhere(said["port"])
        thread = door.thread
        door.switch(False)
        thread.join(5)
    good = answers == [b"", b"", b"", b"", b'{"ok": true}\n'] and told_ == {"ok": True} and tokens[0] != tokens[1] and len(tokens[0]) == 64 and not secrets.read(ipc.KEY) and mode in ("", "0o600") and early == [True, True]
    return good, f"{answers}, open before the file {early}, {told_}, tokens differ: {tokens[0] != tokens[1]}, file {mode}, and gone after that"


@part
def command():
    """`v4lighting.py --signal build 40` sets the signal and says nothing, code 0. With the interface off, with no number, or for a signal of the computer it ends with
    another code and says why. The example in docs/COMMAND_LINE.md is answered with ok."""
    keys = Seen(KB)
    service, run = serving([WHITE], keys)

    def call(*words):
        done = subprocess.Popen([sys.executable, str(ROOT / "v4lighting.py"), "--signal", *words], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        while done.poll() is None:
            run(.05)
        return done.returncode, "".join(done.communicate())
    off = call("build", "40")
    switched(True)
    run(1.)
    on, value = call("build", "40"), service.programs.readings(time.monotonic())["build"]["value"]
    example = (ROOT / "docs/COMMAND_LINE.md").read_text(encoding="utf-8").partition("```python\n")[2].partition("```")[0].replace("/v4-lighting/", f"/{ipc.RUNTIME.name}/")
    said = subprocess.run([sys.executable, "-c", example], capture_output=True, text=True, timeout=10).stdout if os.name == "posix" else '{"ok": true}\n\n'  # it is for Linux
    wrong, own = call("build", "much"), call("cpu", "40")
    return said == '{"ok": true}\n\n' and on == (0, "") and value == 40 and off[0] and "Settings" in off[1] and wrong[0] and "number" in wrong[1] and own[0] and "computer itself" in own[1], f"{off}, {on}, {value}, {wrong[0]}, {own}, the example: {said!r}"


@part
def broken():
    """These checks can fail: with a strength that is not followed, a bar over each device by itself, no pause between changes, and a color that never ends,
    the parts for them must fail."""
    wrong = {"smoke": "full", "bar": "each", "color": "hasty", "refuses": "forever"}
    failed = []
    for name, how in wrong.items():
        folder = Path(tempfile.mkdtemp(dir=TMP, prefix="b"))
        (folder / "rt").mkdir(mode=0o700)
        done = subprocess.run([sys.executable, __file__, "--part", name], env={**os.environ, "V4_CHECK": str(folder), "V4_BROKEN": how}, capture_output=True, text=True, timeout=100)
        failed += [name] if done.stdout.startswith("FAIL") else []
    return failed == list(wrong), f"broken on purpose: {', '.join(wrong)}; noticed: {', '.join(failed)}"


def spoil(how):
    """One fault, for broken()."""
    whole = loop.Player.bar
    if how == "full":
        signals.drawn = lambda layer, *_: {key: value for key, value in layer.items() if key != "signal"}
    elif how == "each":
        loop.Player.bar = lambda self, group, layer, share: [part for device, _ in self.places.values() for part in whole(self, group, {**layer, "lights": [{"device": device.id}]}, share)]
    elif how == "hasty":
        player.PAUSE = 0
    elif how == "forever":
        programs.LEASE = 1e6


def main(parts=PARTS, script=__file__, title="Signals check"):
    wanted = sys.argv[1:] or list(parts)
    if set(wanted) - set(parts):
        sys.exit(f"Parts: {', '.join(parts)}")
    bad = []
    cache = os.environ.get("XDG_CACHE_HOME") or tempfile.mkdtemp(prefix="v4-signals-cache-")
    for name in wanted:
        folder = Path(tempfile.mkdtemp(prefix="v4s-"))
        (folder / "rt").mkdir(mode=0o700)
        try:
            done = subprocess.run([sys.executable, script, "--part", name], env={**os.environ, "V4_CHECK": str(folder), "XDG_CACHE_HOME": cache},
                                  capture_output=True, text=True, timeout=180)
            said = done.stdout.strip() or "FAIL  " + "\n".join(done.stderr.strip().splitlines()[-6:] or ["it said nothing"])
        except subprocess.TimeoutExpired:
            said = "FAIL  not over after 180 s"
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        bad += [] if said.startswith("PASS") else [name]
        print(f"{said[:6]}{name:<9} {said[6:]}", flush=True)
    print(f"{title}:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
    sys.exit(bool(bad))


if __name__ == "__main__":
    if sys.argv[1:2] != ["--part"]:
        main({name: run for name, run in PARTS.items() if name != "hostile" or os.name == "posix"})  # it attacks a Unix socket. For Windows' way see token
    spoil(os.environ.get("V4_BROKEN"))
    ok, detail = PARTS[sys.argv[2]]()
    print(f"{'PASS' if ok else 'FAIL'}  {detail}", flush=True)
    os._exit(0)
