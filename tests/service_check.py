#!/usr/bin/env python3
"""Checks what happens around the lights while the service runs: they come and go, are slow or two alike, it is started, stopped or killed at a
bad moment. Real service, hub and engine with made-up lights, each part in a process and folders of its own. No device is touched.

    python3 tests/service_check.py [part ...]

What each part must show stands in its docstring, written before its first run."""
import errno
import fcntl
import os
import re
import select
import shutil
import subprocess
import sys
import tempfile
import termios
import threading
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if "V4_CHECK" in os.environ:  # a part, see main()
    TMP = Path(os.environ["V4_CHECK"])
    os.environ.update(HOME=str(TMP), XDG_RUNTIME_DIR=str(TMP / "rt"), XDG_CONFIG_HOME=str(TMP / "config"), V4_HIDRAW=str(TMP / "hid"),
                      XDG_SESSION_TYPE="x11", DBUS_SESSION_BUS_ADDRESS="unix:/nonexistent", PULSE_SERVER="unix:/nonexistent")
    for name in ("DISPLAY", "WAYLAND_DISPLAY"):
        os.environ.pop(name, None)
sys.path.insert(0, str(ROOT))
from v4.core import convert, ipc, looks, scene, settings  # noqa: E402
from v4.core.scene import Device, Led  # noqa: E402
from v4.devices import hub, products, shapes  # noqa: E402
from v4.devices.base import Light, NotReady  # noqa: E402
from v4.engine import player  # noqa: E402
from v4.service import loop  # noqa: E402

KB, PAD = scene.BLACKWIDOW_V4.id, scene.GOLIATHUS.id
WHITE, RED = b"\xff\xff\xff", b"\xff\0\0"


class Seen(Light):
    """A light that remembers what it was given: [(when, frame), ...]."""
    feed = "maker"
    def __init__(self, device, fps=30, steady=False):
        self.device, self.fps, self.one_color, self.frames, self.gone = device, fps, steady, [], 0

    def draw(self, frame):
        self.frames.append((time.monotonic(), frame))

    def release(self):
        self.gone += 1


def one(id, fps=30):
    return Seen(shapes.matrix(id, f"Light {id}", "mouse", 1, 1), fps)


def strip(id, count, pitch=10):
    return Device(id, f"Strip {id}", "strip", pitch * count, 10, 1, count, tuple(Led(0, i, ((pitch * (i + .5), 5.),)) for i in range(count)))


def data():
    found = looks.clean(convert.convert(settings.clean({"sync": {}})[0], "sync")[0])[0]
    for name, color in (("White", 0xFFFFFF), ("Red", 0xFF0000)):
        looks.add(found, name, [{"pattern": "sync", "colors": [color]}])
    looks.add(found, "Wave", [{"pattern": "wave", "seconds": 5}])
    found["change"]["spread"] = False
    return found


def giving(*lights):
    return lambda known, options: [light for light in lights if light.device.id not in known]


def serving(*lights):
    """(the service with these lights, a function that changes the looks, one that lets the service run for some seconds)"""
    settings.FOLDER = TMP / "app"
    settings.FOLDER.mkdir(exist_ok=True)
    loop.Store.__init__.__defaults__ = (settings.FOLDER,)
    loop.Player.listen = lambda self, wanted: None
    loop.inputs.idle_reader = lambda: lambda: 0.
    loop.focus.watch = lambda: (lambda: "", None)
    hub._load = lambda: {"made up": giving(*lights)}
    service, window, start = loop.Service(), loop.Store(), data()

    def edit(change):
        with window.edit("A change", chosen=True) as saved:
            change(saved)

    def run(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            time.sleep(max(.001, min(service.step(), .02)))
    edit(lambda saved: (saved.update(looks=start["looks"], change=start["change"]), looks.show(saved, "White")))
    end = time.monotonic() + 10
    while time.monotonic() < end and not all(light.frames for light in lights):
        run(.05)
    return service, edit, run


PARTS = {}


def part(function):
    PARTS[function.__name__] = function
    return function


@part
def own():
    """The keyboard has a look of its own, red, the mousepad shows what the keyboard shows, and a strip goes with the desk, white. The service
    goes on; keyboard and mousepad are red and the strip is white. The other way round, a white keyboard under a red desk, the same."""
    keyboard, pad, line = Seen(scene.BLACKWIDOW_V4), Seen(scene.GOLIATHUS), Seen(strip("s", 20))
    service, edit, run = serving(keyboard, pad, line)
    told = []
    for desk, its in (("White", "Red"), ("Red", "White")):
        edit(lambda saved: (looks.show(saved, desk), looks.set_device(saved, KB, mode="own", look=its), looks.set_device(saved, PAD, mode="mirror")))
        run(1.5)
        told.append([light.frames[-1][1][-3:] for light in (keyboard, pad, line)])
    service.release()
    return told == [[RED, RED, WHITE], [WHITE, WHITE, RED]], f"keyboard, mousepad, strip: {told}"


@part
def many():
    """More than one engine takes (32 devices, 4096 points): the keyboard, matrices of 64 x 64 and 60 x 60, a strip of 60 m with 60 lights and 40
    lamps. The service goes on and every light of each is lit, also while the window asks for the mesh of the desk. It is one picture: under a
    wave over the whole desk, lamps in two corners and all others between them, each lamp and the smaller matrix have exactly the color
    that they have with only the keyboard and the corners there."""
    def matrix(n):
        return Device(f"m{n}", f"Matrix {n}", "other", 640, 640, n, n, tuple(Led(r, c, ((10 * c + 5., 10 * r + 5.),)) for r in range(n) for c in range(n)))
    lamps = [shapes.matrix(f"l:{i}", f"Lamp {i}", "mouse", 1, 1) for i in range(40)]  # narrow: a wide one shows what is beside the things on it
    lights = [Seen(device) for device in (scene.BLACKWIDOW_V4, matrix(64), matrix(60), strip("long", 60, 1000), *lamps)]
    service, edit, run = serving(*lights)
    run(1)
    ipc.Live("mesh").publish({"on": "desk", "stamp": time.monotonic()})
    run(.3)
    dark = [light.device.id for light in lights if {light.frames[-1][1][3 * (led.row * light.device.columns + led.column):][:3] for led in light.device.leds} != {WHITE}]
    service.release()
    found, devices = data(), [light.device for light in lights if light.device.id not in ("m64", "long")]
    looks.show(found, "Wave")
    corners = {"l:0": (-650, -300), "l:39": (650, 300), KB: (0, 0), "m60": (0, 0)}
    found["desk"]["arrangements"]["My desk"].update(width=1400, depth=700, devices=[
        {"id": device.id, "on": True, **dict(zip("xy", corners.get(device.id, (30 * i - 600, 13 * i - 250)))), "angle": 0} for i, device in enumerate(devices)])
    whole, apart, now = player.Player(), [], time.monotonic()
    whole.arrange(found, devices, {})
    together = whole.frames(now)
    for device in devices[1:]:
        few = player.Player()
        few.arrange(found, [d for d in devices if d.id in (KB, "l:0", "l:39", device.id)], {})
        if few.frames(now)[device.id] != together[device.id]:
            apart.append(device.id)
    return not dark and not apart and len(set(together[lamp.id] for lamp in lamps)) > 10 and set(together) == {d.id for d in devices}, \
        f"{len(lights)} devices, {len(whole.engines)} engines; not lit: {dark}; another picture than with few: {apart}"


@part
def switched():
    """A backend that needs 1 s to look, and five hubs one after another, .1 s each, as if the user pressed a switch five times: on, off, on, off,
    and on at the end; and the same with off at the end. A search that waited while its hub was closed opens nothing any more: with "on" at the
    end the device is opened by the first search, which had begun, and by the last hub; with "off" only by the first. It is never open twice at
    once, and what was opened by a closed hub is handed back before it is opened again."""
    def press(answers):
        events, now = [], [0]

        class Device_(Seen):
            def release(self):
                time.sleep(.1)
                now[0] -= 1
                events.append("back")

        def find(known, options):
            time.sleep(1)
            if not options.get("on") or "d:1" in known:
                return []
            now[0] += 1
            events.append("open" if now[0] == 1 else "open twice")
            return [Device_(shapes.matrix("d:1", "Device", "mouse", 1, 1))]
        for on in answers:
            last = hub.Hub({"slow": {"on": on}}, backends={"slow": find})
            time.sleep(.1)
            if len(hubs) < len(answers) - 1:
                last.close()
            hubs.append(last)
        time.sleep(7)
        lit = len(last.devices)
        last.close()
        hubs.clear()
        return events, lit
    hubs = []
    on, off = press((True, False, True, False, True)), press((True, False, True, True, False))
    return on == (["open", "back", "open", "back"], 1) and off == (["open", "back"], 0), f"on at the end {on}, off at the end {off}"


@part
def slow_end():
    """A light needs 4 s for a frame when the hub closes, which waits 2 s for it. The next hub does not open the device before the first has let
    it go, and then does within 5 s."""
    events = []

    class Heavy(Seen):
        def draw(self, frame):
            time.sleep(work[0])

        def release(self):
            events.append("back")

    def find(known, options):
        if "d:1" in known:
            return []
        events.append("open")
        return [Heavy(shapes.matrix("d:1", "Device", "mouse", 1, 1))]
    work = [4]
    first = hub.Hub({}, backends={"heavy": find})
    time.sleep(.5)
    first.draw({"d:1": bytes(3)})
    time.sleep(.2)
    first.close()
    second = hub.Hub({}, backends={"heavy": find})
    work[0] = 0
    time.sleep(7.5)
    lit = len(second.devices)
    second.close()
    return events == ["open", "back", "open", "back"] and lit == 1, f"{events}, lit again {lit}"


@part
def twins():
    """Two alike, on ports 0 and 1, through each backend that numbers them itself: hid, lamparray and openrazer. Port 0 is unplugged: the other
    stays lit, once, under its own name. The first comes back on port 2, and then the second goes and comes back on port 0: each time
    both are lit, no port by two drivers at once and none left out. All within 5 s each."""
    import types
    from v4.devices.backends import hid, lamparray, openrazer
    from v4.system import setup
    ports, wrong, told = {}, [], []

    class Twin(Seen):
        def __init__(self, id, port):
            super().__init__(shapes.matrix(id, "Twin", "mouse", 1, 1))
            self.port = port

        def draw(self, frame):
            if self.port not in ports:
                raise OSError(19, "No such device")
    number = next(id for id, found in products.products().items() if len(found) == 1 and "release" not in str(found[0].get("match", ""))
                  and products.families()[found[0]["family"]]["driver"] == "backends.hid" and found[0].get("release") is None)
    product = products.products()[number][0]
    setup.interfaces = lambda keys=False: [] if keys else [(number, product["interface"], "", node) for node in map(ports.get, sorted(ports))]
    setup.declared = lambda **_: []
    setup.lamp_arrays = lambda: [("1234:5678", "Twin", node) for node in map(ports.get, sorted(ports, reverse=True))]
    hid.untried.refusal = lambda *_: None
    hid.HidLight = lambda id, product, node, *_: Twin(id, int(node.name))
    lamparray.load = lambda: None

    class Array(Twin):
        def __init__(self, driver, id, name, node):
            super().__init__(id, int(node.name))
            self.node = node

        def release(self):
            lamparray._open.discard(self.node)
    lamparray.LampArray = Array
    quiet = types.SimpleNamespace(has=lambda what: False, advanced=True)

    class Manager:
        sync_effects = False

        def __init__(self):
            self.devices = [types.SimpleNamespace(serial=str(port), _vid=0x1532, _pid=0x99, fx=quiet) for port in sorted(ports)]
    bus = types.SimpleNamespace(name_has_owner=lambda _: True, get_object=lambda *_: None, get_name_owner=lambda _: ":1")
    sys.modules["dbus"] = types.SimpleNamespace(SessionBus=lambda: bus, DBusException=type("DBusException", (Exception,), {}), Interface=lambda *_: types.SimpleNamespace(
        getDevices=lambda: sorted(map(str, ports))))
    sys.modules["openrazer"] = types.ModuleType("openrazer")
    sys.modules["openrazer.client"] = types.SimpleNamespace(DaemonNotFound=type("DaemonNotFound", (Exception,), {}), DeviceManager=Manager)
    openrazer.MatrixLight = lambda razer, id: Twin(id, int(razer.serial))

    def plug(port):
        ports[port] = TMP / str(port)
        ports[port].touch()
    for name, backend in (("hid", hid), ("lamparray", lamparray), ("openrazer", openrazer)):
        ports.clear()
        plug(0), plug(1)
        lights = hub.Hub({}, backends={name: backend.find})

        def lit():
            return {worker.id: worker.light.port for worker in list(lights.workers.values())}

        def until():
            end, now = time.monotonic() + 5, None
            while time.monotonic() < end:
                lights.draw({device.id: bytes(3) for device in lights.devices})
                time.sleep(.03)
            now = lit()
            told.append(f"{name} {sorted(now.values())}")
            if sorted(now.values()) != sorted(ports):
                wrong.append((name, sorted(ports), now))
            return now
        first = until()
        del ports[0]
        second = until()
        if not second.items() <= first.items():
            wrong.append((name, "another name", first, second))
        plug(2), until()
        del ports[1]
        until()
        plug(0), until()
        lights.close()
    return not wrong, f"{wrong or '; '.join(told)}"


@part
def one_fails():
    """Two USB lights with drivers of their own, and the driver of the second can't be built: the first is opened once and stays lit. And a light
    that is gone just when it is asked about itself: its backend goes on looking and lights what it finds next, within 5 s."""
    from v4.devices.backends import hid
    from v4.system import setup
    opened, families = [], products.families()
    first, second = (next((id, found[0]) for id, found in products.products().items() if len(found) == 1 and found[0].get("release") is None
                     and families[found[0]["family"]]["driver"] == "backends.hid" and found[0]["family"] == family)
                     for family in list(dict.fromkeys(found[0]["family"] for found in products.products().values() if len(found) == 1 and found[0].get("release") is None
                                                      and families[found[0]["family"]]["driver"] == "backends.hid"))[:2])
    nodes = [(id, product["interface"], "", TMP / str(i)) for i, (id, product) in enumerate((first, second))]
    for *_, node in nodes:
        node.touch()
    setup.interfaces, setup.declared, hid.untried.refusal = lambda keys=False: [] if keys else nodes, lambda **_: [], lambda *_: None

    def opening(id, product, node, *_):
        if product["id"] == second[0]:
            raise NotReady("The light driver needs a C compiler to be built", "compiler")
        opened.append(one(id))
        return opened[-1]
    hid.HidLight = opening

    class Leaves(Seen):
        def facts(self):
            raise OSError(19, "No such device")
    looks_, good = [], one("good")

    def find(known, options):
        looks_.append(1)
        return [Leaves(good.device)] if len(looks_) == 1 else giving(good)(known, options)
    lights = hub.Hub({}, backends={"hid": hid.find, "leaves": find})
    time.sleep(6)
    lit = sorted(lights.lights())
    lights.close()
    return len(opened) == 1 and lit == sorted([first[0], "good"]), f"opened {len(opened)} times, lit {lit}"


@part
def slow():
    """Only a light that takes 2 frames a second: the service still makes at least 25 pictures a second for the window (counted by the pause it asks
    for, not by the clock of a busy computer), and the light gets no more than its 2. Beside a light of 30, one of 20 gets no more than 20 and
    the one of 30 no more than 38 (its own pause is .8 of a frame, so that it never misses one)."""
    def rate(light, seconds):
        begin = light.frames[-1][0]
        run(seconds)
        return (len([at for at, _ in light.frames if at > begin]) - 1) / (light.frames[-1][0] - begin)
    lazy = one("lazy", 2)
    service, edit, run = serving(lazy)
    pause = max(service.step() for _ in range(3))
    alone = rate(lazy, 5)
    service.release()
    fast, middle = one("fast", 30), one("middle", 20)
    service, edit, run = serving(fast, middle)
    run(1)
    begin = len(fast.frames), time.monotonic()
    beside = rate(middle, 5)
    usual = (len(fast.frames) - begin[0]) / (time.monotonic() - begin[1])
    service.release()
    return pause <= 1 / 25 and alone <= 2.05 and beside <= 20.5 and usual <= 38, \
        f"a picture every {1000 * pause:.0f} ms; the slow light got {alone:.1f}, the one of 20 {beside:.1f}, the one of 30 {usual:.1f} frames a second"


@part
def display():
    """The X server ends under the running service, as when the user logs out: the lights are handed back and the service ends, within 5 s.
    Otherwise they would keep the last picture for ever. Both while it only asks how long nobody typed, and while it also listens to the keys."""
    if not shutil.which("Xvfb"):
        return None, "needs Xvfb"
    told = []
    for keys in (False, True):
        said = TMP / f"said{keys}"
        r, w = os.pipe()
        server = subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "640x480x24", "-nolisten", "tcp"], pass_fds=[w], stderr=subprocess.DEVNULL)
        display_ = ":" + os.read(r, 16).decode().strip()
        code = f"""
import os, sys
sys.path[:0] = {[str(ROOT / "tests"), str(ROOT)]!r}
from pathlib import Path
import service_check as c
listen, idle = c.loop.Player.listen, c.loop.inputs.idle_reader
light = c.one("x:1")
service, edit, run = c.serving(light)
service.release()
c.loop.Player.listen, c.loop.inputs.idle_reader = listen, idle
if {keys}:
    edit(lambda saved: (c.looks.add(saved, "Keys", [{{"pattern": "ripple"}}]), c.looks.show(saved, "Keys")))
os.environ["DISPLAY"] = {display_!r}
said = Path({str(said)!r})
light.frames.clear()
light.draw = lambda frame: said.exists() or said.write_text("lit")
light.release = lambda: said.write_text("let go")
c.loop.run()
"""
        child = subprocess.Popen([sys.executable, "-c", code], env={**os.environ, "V4_CHECK": str(TMP)}, stderr=subprocess.PIPE, text=True)
        end = time.monotonic() + 30
        while time.monotonic() < end and not said.exists():
            time.sleep(.1)
        time.sleep(1)
        before = said.exists() and said.read_text()
        server.terminate()
        server.wait()
        try:
            child.wait(10)
            ended = True
        except subprocess.TimeoutExpired:
            ended = False
            child.kill()
        told.append((before, said.exists() and said.read_text(), ended))
    return told == [("lit", "let go", True)] * 2, f"before, after, ended: {told}"


@part
def again():
    """The real service process, started again while the one before lets its lights go, which takes 3 s: after "quit", after SIGTERM, with
    "quit" not even read yet, and after a SIGTERM that comes while an object is freed, where Python drops what a handler raises. Each time the new one lights them, and only after they were let go. A second start while one simply runs
    ends within 5 s and changes nothing. After SIGKILL the next start lights them too."""
    events = TMP / "events"
    code = f"""
import os, sys, time
sys.path[:0] = {[str(ROOT / "tests"), str(ROOT)]!r}
import service_check as c
light = c.one("x:1")
def say(word):
    with open({str(events)!r}, "a") as file:
        file.write(word + chr(10))
def release():
    time.sleep(3)
    say("back")
light.closing, light.release = 5, release
light.draw = lambda frame: light.frames or (light.frames.append(1), say("lit"))
c.settings.FOLDER = c.TMP / "app"
c.settings.FOLDER.mkdir(exist_ok=True)
c.loop.Store.__init__.__defaults__ = (c.settings.FOLDER,)
c.loop.Player.listen = lambda self, wanted: None
c.loop.focus.watch = lambda: (lambda: "", None)
c.hub._load = lambda: {{"made up": c.giving(light)}}
class Freed:
    def __del__(self):
        time.sleep(.5)
step = c.loop.Service.step
if os.environ.get("V4_FREEING"):
    c.loop.Service.step = lambda self: (Freed(), step(self))[1]
c.loop.run()
"""
    children = []

    def start(**more):
        children.append(subprocess.Popen([sys.executable, "-c", code], env={**os.environ, "V4_CHECK": str(TMP), **more}, stderr=subprocess.DEVNULL))
        return children[-1]

    def reached(*words):
        end = time.monotonic() + 40
        while time.monotonic() < end:
            if events.exists() and events.read_text().split() == list(words):
                return True
            time.sleep(.05)
        return False
    try:
        now, so_far, told = start(), ["lit"], []
        told.append(("first", reached(*so_far)))
        second = start()
        try:
            second.wait(20)
        except subprocess.TimeoutExpired:
            pass
        told.append(("second ends", second.poll() == 0 and reached(*so_far)))
        for how in ("quit", "term", "quit at once"):
            if how == "term":
                now.terminate()
            else:
                ipc.send("quit")
            if how != "quit at once":
                time.sleep(1)
            now, so_far = start(), [*so_far, "back", "lit"]
            told.append((how, reached(*so_far)))
        now.kill()
        now.wait()
        now = start(V4_FREEING="1")
        told.append(("kill", reached(*so_far, "lit")))
        time.sleep(.7)
        now.terminate()
        told.append(("term while freeing", reached(*so_far, "lit", "back")))
    finally:
        for child in children:
            child.kill()
            child.wait()
    return all(good for _, good in told), f"{told}, {events.read_text().split() if events.exists() else 'nothing'}"


@part
def alone():
    """The service is started again while one runs: that one goes on, the new one ends. It is started after the runtime folder was emptied, and from
    a session with another runtime folder: the new one lights only after the old one let the lights go, and then the old one is gone. Never two at
    once. One that has the same files but does not end, as if it hung, keeps the lights: the new one gives up after about 30 s. A settings folder
    that can't be written is no reason to stay dark."""
    code = """if 1:
        import sys, time
        sys.path.insert(0, sys.argv[1])
        from v4.core import ipc
        from v4.service import loop
        lock = loop.turn("same")
        print(time.monotonic() if lock else "none", flush=True)
        if not lock:
            sys.exit()
        ipc.Live().publish({"stamp": time.monotonic(), "code": "same"})
        while sys.argv[2] == "hangs" or not ipc.receive("quit"):
            time.sleep(.02)
        time.sleep(1)  # the lights are let go
        print(time.monotonic(), flush=True)"""
    app, running = os.environ.get("V4_APP") or str(ROOT), []

    def start(rt="rt", how="", config="config"):
        (TMP / rt).mkdir(mode=0o700, exist_ok=True)
        running.append(subprocess.Popen([sys.executable, "-c", code, app, how], stdout=subprocess.PIPE, text=True,
                                        env={**os.environ, "XDG_RUNTIME_DIR": str(TMP / rt), "XDG_CONFIG_HOME": str(TMP / config)}))
        return running[-1]

    def begins(program):
        said = program.stdout.readline().strip()
        return None if said == "none" else float(said)

    def over(old, begin):
        """The old one ended before the new one began."""
        try:
            return old.wait(3) == 0 and float(old.stdout.readline()) <= begin
        except subprocess.TimeoutExpired:
            return False
    try:
        first = start()
        told = {"first": begins(first) is not None}
        told["again"] = begins(start()) is None and first.poll() is None
        shutil.rmtree(TMP / "rt/v4-lighting")
        second = start()
        told["emptied"] = over(first, begins(second))
        third = start("rt2")
        told["other session"] = over(second, begins(third))
        fourth = start("rt3", "hangs")
        told["back"] = over(third, begins(fourth))
        begin = time.monotonic()
        told["one that hangs"] = begins(start("rt4")) is None and fourth.poll() is None and time.monotonic() - begin > 20
        (TMP / "closed").mkdir()
        (TMP / "closed").chmod(0o500)
        told["not writable"] = begins(start("rt5", config="closed")) is not None
    finally:
        for program in running:
            program.kill()
    return all(told.values()), f"{told}"


@part
def locked():
    """Each of the four drivers for hidraw nodes refuses one that a copy of it has open, with EBUSY, also with this copy in another process, and
    before it asks the device anything. When the copy is gone, it goes on to look at what the node is. A program that does not ask for the lock
    opens the node all the time."""
    import ctypes
    from v4.system import setup
    if os.environ.get("V4_APP"):
        setup.PACKAGE = Path(os.environ["V4_APP"]) / "v4"
    node, told = TMP / "node", {}
    node.touch()
    for name, function, between in (("v4hid", "v4_open", ()), ("steelseries", "steel_open", (0x113a,)), ("lamparray", "la_open", ()), ("via", "hl_open", (0,))):
        opening, error = getattr(ctypes.CDLL(str(setup.build_driver(name))), function), ctypes.c_int()
        opening.restype = ctypes.c_void_p
        more = (None, 0) if name == "via" else ()

        def tried():
            error.value = 0
            return (opening(str(node).encode(), *between, ctypes.byref(error), *more), error.value)
        other = subprocess.Popen([sys.executable, "-c", "import fcntl, sys; f = open(sys.argv[1]); fcntl.flock(f, fcntl.LOCK_EX); print(1, flush=True); sys.stdin.read()",
                                  str(node)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        other.stdout.readline()
        first = tried()
        open(node, "r+b").close()
        other.communicate()
        told[name] = first, tried()
    return all(one == (None, -errno.EBUSY) and two[0] is None and two[1] not in (0, -errno.EBUSY) for one, two in told.values()), f"{told}"


@part
def later():
    """What the user asked of a light while all are off is not done when they go on again: "Test" and the delay tried on the calibration page. And the
    switch that lets a change go through the room, switched on again after another look was chosen without it, shows nothing of the old look."""
    from v4.core import calibration
    pad, keyboard = Seen(scene.GOLIATHUS), Seen(scene.BLACKWIDOW_V4)
    service, edit, run = serving(keyboard, pad)

    def since(change, seconds=1.5):
        begin = len(pad.frames)
        change()
        run(seconds)
        return [frame.hex() for frame in dict.fromkeys(frame for _, frame in pad.frames[begin:])]
    edit(lambda saved: saved["change"].update(spread=True))
    run(1.5)
    edit(lambda saved: (saved["change"].update(spread=False), looks.show(saved, "Red")))
    end = time.monotonic() + 5
    while pad.frames[-1][1] != RED and time.monotonic() < end:  # it fades for 0.4 s, and longer on a slow computer
        run(.05)
    switch = since(lambda: edit(lambda saved: saved["change"].update(spread=True)))
    edit(lambda saved: (saved["change"].update(spread=False), saved["showing"].update(off=True)))
    run(.3)
    ipc.leave("identify", PAD)
    ipc.leave(calibration.REQUEST, '{"device": "%s", "delay": 300}' % PAD)
    run(.3)
    on = since(lambda: edit(lambda saved: looks.show(saved, "White")))
    service.release()
    return set(switch) <= {RED.hex()} and set(on) == {WHITE.hex()}, f"mousepad after the switch {switch}, after on {on}"


@part
def hastened():
    """A light that can't be reached is tried again at once when the window asks for it, and when a look is chosen, also the same one again. Not for
    another change of the settings."""
    pad, tries = Seen(scene.GOLIATHUS), []
    pad.hasten = lambda: tries.append(1)
    service, edit, run = serving(pad)

    def other():
        with loop.Store().edit("Speed") as saved:  # what a single device shows would count as a choice, see store._shows()
            saved["change"]["speed"] = 700
    told = [len(tries)]
    for act in (lambda: ipc.send("again"), lambda: edit(lambda saved: looks.show(saved, "White")), lambda: edit(lambda saved: looks.show(saved, "White")),
                other):
        act()
        run(.4)
        told.append(len(tries))
    service.release()
    return [now - told[0] for now in told] == [0, 1, 2, 3, 3], f"tries {told}"


@part
def killed():
    """The service is killed while a light that Linux drives shows red, is started again, and lets it go: it shows
    what it had before the first start, and not the red. The same once more after a normal end, with another color set in between by
    somebody else: that one comes back, not an older one."""
    from v4.devices.backends import kernel
    folder = TMP / "leds"
    folder.mkdir()
    for name, text in (("multi_index", "red green blue"), ("multi_intensity", "9 8 7"), ("max_brightness", "255")):
        (folder / name).write_text(text)

    def light():
        return kernel.KernelLight("054c:0df2", [folder / "multi_intensity"])
    told = []
    for _ in range(2):
        light().draw(RED)
        lit, again = (folder / "multi_intensity").read_text(), light()
        again.draw(RED)
        again.release()
        told.append((lit, (folder / "multi_intensity").read_text()))
        (folder / "multi_intensity").write_text("3 2 1")
    return told == [("255 0 0", "9 8 7"), ("255 0 0", "3 2 1")], f"{told}"


class Chips:
    """Stands for the C drivers of backends/hid.py: what was done to each device, {node: ["open", frame, ..., "back", "close"]}."""
    def __init__(self, *plugged):
        from v4.devices.backends import hid
        self.done, self.open, self.outputs = {id: [] for id in plugged}, {}, {}
        hid.connected = lambda: [(id, products.products()[id], id, "0100") for id in self.done]
        hid.load = lambda name: self
        hid.untried.running = lambda *_: []  # not one that runs on this computer
        hid.os = types.SimpleNamespace(access=lambda *_: True, strerror=os.strerror, R_OK=4, W_OK=2)

    def hl_open(self, node, release, error, outputs, count):
        id, product = node.decode(), products.products()[node.decode()][0]
        shape = product.get("shape") or products.families()[product["family"]].get("shape")
        lights = shape[0] * shape[1] if shape else sum(outputs[:count])
        if not lights:
            error._obj.value = -errno.ENODATA
            return None
        self.done[id].append("open")
        self.open[len(self.open) + 1] = id, lights
        return len(self.open)

    def hl_lights(self, handle):
        return self.open[handle][1]

    def hl_version(self, handle):
        return 0

    def hl_place(self, handle, light, place):
        return -errno.EOPNOTSUPP

    def hl_frame(self, handle, frame, size):
        done = self.done[self.open[handle][0]]
        if done[-1] != frame:  # as native/hid_light.h does
            done.append(frame)
        return 0

    def hl_release(self, handle):
        self.done[self.open[handle][0]].append("back")

    def hl_close(self, handle):
        self.done[self.open[handle][0]].append("close")

    def opened(self):
        return [self.done[id].count("open") for id in self.done]

    def lit(self, id):
        """How many lights it shows a frame on now, or 0."""
        last = self.done[id][-1:] or [b""]
        return len(last[0]) // 3 if isinstance(last[0], bytes) else 0


class Cable:
    """A serial strip on a pseudo terminal, whose bytes are thrown away."""
    def __init__(self, name):
        from v4.devices.backends import serial
        serial.PORTS, serial.plugged = TMP / "ports", lambda port: (True, ("1", "1", "2"))
        serial.PORTS.mkdir(exist_ok=True)
        self.master, self.slave = os.openpty()
        os.set_blocking(self.master, False)
        (serial.PORTS / name).symlink_to(os.ttyname(self.slave))
        self.entry = {"on": True, "port": serial.ident(serial.PORTS / name), "protocol": "adalight", "speed": 2000000, "count": 3, "name": name, "length": 100}
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        while True:
            if select.select([self.master], [], [], .05)[0]:
                os.read(self.master, 65536)
            fcntl.ioctl(self.slave, termios.TIOCNXCL)  # a real port allows that again when it is closed


def counted(module):
    """The find() of a backend, and [the id of each light that it opened]."""
    opened, find = [], module.find

    def finding(known, options):
        lights = find(known, options)
        opened.extend(light.device.id for light in lights)
        return lights
    return finding, opened


@part
def options():
    """A mainboard that waits for its number of lights, a keyboard, a second one that is not chosen yet, two serial strips, and a Bluetooth strip.
    Each change of what the user sets for one of them opens that one anew, within 5 s, and no other: the number of lights entered (1), another
    number (2), a strip gets another name (3), the second keyboard is chosen (4), and not any more (5), the other strip is switched off (6).
    Until the first number is entered the message that asks for it stays, seen for 7 s."""
    from v4.devices.backends import hid, serial
    board, keys, other = "048d:5702", "31e3:1200", "2516:003b"
    chips, cables, bluetooth = Chips(board, keys, other), [Cable("one"), Cable("two")], one("ble:strip")
    (ports, on_ports), radio = counted(serial), []

    def radio_find(known, options):
        new = [light for light in (bluetooth,) if light.device.id not in known]
        radio.extend(new)
        return new
    service, edit, run = serving()
    hub._load = lambda: {"hid": hid.find, "serial": ports, "network": radio_find}
    first, second = (cable.entry for cable in cables)
    edit(lambda saved: saved.update(lights={"untried": {"on": [board, keys]}, "serial": {"strips": [first, second]}}))

    def until(done, seconds=5):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not done():
            run(.05)
        met = done()
        run(1)  # for one that is opened without need
        return met and done()

    def count():
        return chips.opened(), [on_ports.count(cable.entry["port"]) for cable in cables], len(radio)
    told, start = [until(lambda: count() == ([0, 1, 0], [1, 1], 1), 12)], count()
    run(3)  # as long as others were found at the same look it waits for the next one
    asked = []
    for _ in range(14):
        run(.5)
        asked.append("Enter how many" in str(service.hub.problems.get("hid")))

    def change(what, wanted, seconds=5):
        edit(lambda saved: what(saved["lights"]))
        told.append(until(lambda: count() == wanted[0] and wanted[1](), seconds) or count())
    change(lambda l: l.update(hid={"outputs": {board: [4]}}), (([1, 1, 0], [1, 1], 1), lambda: chips.lit(board) == 4))
    change(lambda l: l["hid"]["outputs"].update({board: [8, 2]}), (([2, 1, 0], [1, 1], 1), lambda: chips.lit(board) == 10))
    change(lambda l: l["serial"]["strips"][0].update(name="Shelf"), (([2, 1, 0], [2, 1], 1), lambda: "Shelf" in {d.name for d in service.hub.devices}))
    change(lambda l: l["untried"]["on"].append(other), (([2, 1, 1], [2, 1], 1), lambda: other in service.hub.workers))
    change(lambda l: l["untried"]["on"].remove(other), (([2, 1, 1], [2, 1], 1), lambda: chips.done[other][-1] == "close" and other not in service.hub.workers))
    change(lambda l: l["serial"]["strips"][1].update(on=False), (([2, 1, 1], [2, 1], 1), lambda: second["port"] not in service.hub.workers))
    service.release()
    return start == ([0, 1, 0], [1, 1], 1) and all(asked) and all(ok is True for ok in told), \
        f"after each change (boards and keyboards, strips, Bluetooth) opened as wanted, or: {told}, asked for the number {sum(asked)} of {len(asked)} times"


@part
def laptop():
    """The rear lights of the laptop are switched on: they are lit within 8 s, and its keyboard, which would flash white, is not opened again.
    Then the keyboard is switched off: only it is handed back, once."""
    from v4.devices.backends import steelseries
    done = []

    def open_(light, node):
        done.append(f"open {light.switch}")
    for name, stand_in in (("__init__", open_), ("draw", lambda light, frame: None), ("facts", lambda light: {}),
                           ("release", lambda light: done.append(f"back {light.switch}"))):
        setattr(steelseries.LaptopLight, name, stand_in)
    (TMP / "board").write_text(next(iter(steelseries.BOARDS)))
    (TMP / "node").touch()
    steelseries.BOARD, steelseries.setup.light_nodes = TMP / "board", lambda: {"laptop-keyboard": TMP / "node", "laptop-bar": TMP / "node"}
    service, edit, run = serving()
    hub._load, told = lambda: {"steelseries": steelseries.find}, []
    for options in ({"keyboard": True}, {"keyboard": True, "rear": True}, {"keyboard": False, "rear": True}):
        edit(lambda saved: saved.update(lights={"steelseries": options}))
        run(8)
        told.append(list(done))
    return told == [["open keyboard"], ["open keyboard", "open rear"], ["open keyboard", "open rear", "back keyboard"]], f"{told}"


@part
def asleep():
    """The computer sleeps 100 s and wakes (only the clocks say so). A board and a light of the kernel forgot what they were told and show their
    own color: within 6 s both show ours again, without a failure being counted. Each was handed back first, so that at the end the light of
    the kernel gets the color from before the start. A keyboard that may store colors gets one frame for that, after 5 still seconds. Not
    opened anew: a mouse and a strip by Bluetooth, which look after themselves. Without a sleep nothing is opened anew in 7 s."""
    from v4.devices.backends import hid, kernel
    board, keeps, pad = "048d:5702", "2516:003b", "054c:0df2"
    chips, folder = Chips(board, keeps), TMP / "leds"
    folder.mkdir()
    for name, text in (("multi_index", "red green blue"), ("multi_intensity", "9 8 7"), ("max_brightness", "255")):
        (folder / name).write_text(text)
    hid.setup.kernel_lights = lambda: {(pad, "one"): [folder / "multi_intensity"]}
    (leds, on_leds), others = counted(kernel), {"msi_mouse": one("04d9:a31c"), "network": one("ble:strip")}
    opened = {name: [] for name in others}

    def finding(name):
        def find(known, options):
            new = [others[name]] if others[name].device.id not in known else []
            opened[name].extend(new)
            return new
        return find
    service, edit, run = serving()
    slept = [5.]
    hub._slept = lambda: slept[0]
    hub._load = lambda: {"msi_mouse": finding("msi_mouse"), "hid": hid.find, "kernel": leds, "network": finding("network")}
    edit(lambda saved: saved.update(lights={"untried": {"on": [board, keeps, pad]}, "hid": {"outputs": {board: [4]}}}))

    def count():
        return chips.opened(), len(on_leds), [len(times) for times in opened.values()]

    def color():
        return (folder / "multi_intensity").read_text()
    run(9)
    calm, frames, white = count(), sum(isinstance(a, bytes) for a in chips.done[keeps]), color()
    slept[0] += 100
    (folder / "multi_intensity").write_text("0 0 64")
    run(6)
    awake, again = count(), color()
    run(5)
    done, late = chips.done[board], count()
    order = [a for a in done if isinstance(a, str)]
    kept = sum(isinstance(a, bytes) for a in chips.done[keeps]) - frames
    failed = {id: times for id, (_, times, *_) in service.hub.failed.items() if times}
    service.release()
    told = (calm, white, frames, awake, again, late, order, chips.lit(board), kept, failed, color())
    return (calm == ([1, 1], 1, [1, 1]) and white == "255 255 255" == again and awake == late == ([2, 2], 2, [1, 1]) and order == ["open", "back", "close", "open"]
            and frames == kept == 1 and not failed and color() == "9 8 7"), f"{told}"


@part
def battery():
    """A mouse on radio (0b05:197f), one on a cable, and a keyboard on radio that may store each color, all with a still white picture. In 3 s the
    mouse on radio gets at most one message, the one on a cable all of them (20 or more). 599 s without a key or the mouse: all are white. After
    601 s the mouse on radio is dark within 2 s, the others stay as they are, and with the next key it is white again. The user sets 0: white after
    three hours. 30: white after 601 s, dark after 1801. Text in place of the number counts as 10. All go off together after 5 minutes if that is
    set, as before. And each product with a name that says radio is in the list as one on a battery."""
    from v4.devices.backends import hid
    radio, wired, keeps = "0b05:197f", "0b05:197b", "1038:1630"
    chips, calls, idle = Chips(radio, wired, keeps), {}, [0.]
    draw = chips.hl_frame

    def counted_(handle, frame, size):
        id = chips.open[handle][0]
        calls[id] = calls.get(id, 0) + 1
        return draw(handle, frame, size)
    chips.hl_frame = counted_
    service, edit, run = serving()
    service.idle, hub._load = lambda: idle[0], lambda: {"hid": hid.find}
    edit(lambda saved: saved.update(lights={"untried": {"on": [radio, wired, keeps]}, "hid": {"outputs": {id: [3] for id in (radio, wired, keeps)}}}))
    run(14)
    steady = [chips.lit(id) for id in (radio, wired, keeps)]
    calls.clear()
    run(3)
    few, told = (calls.get(radio, 0), calls.get(wired, 0)), []

    def white():
        return [isinstance(chips.done[id][-1], bytes) and set(chips.done[id][-1]) == {255} for id in (radio, wired, keeps)]

    def after(seconds, **app):
        if app:
            edit(lambda saved: saved["app"].update(app))
        idle[0] = seconds
        run(2)
        told.append(white())
    after(599.), after(601.), after(0.)
    after(10800., battery_minutes=0), after(601., battery_minutes=30), after(1801.), after(599., battery_minutes="ten"), after(601.)
    after(0., battery_minutes=0), after(301., idle_minutes=5)
    service.release()
    lit, dark, all_ = [True] * 3, [False, True, True], [False, False, True]
    forgotten = [p["name"] for same in products.products().values() for p in same if re.search(r"(?i)wireless|2\.4 ?ghz|receiver|lightspeed", p["name"]) and not p.get("battery")]
    return all(steady) and few[0] <= 1 and few[1] >= 20 and told == [lit, dark, lit, lit, lit, dark, lit, dark, lit, all_] and not forgotten, \
        f"lights {steady}, messages in 3 s {few}, white {told}, not in the list as one with a battery {len(forgotten)}: {forgotten[:3]}"


@part
def uneven():
    """A network light measures its way anew ten times a second, each time some microseconds else: the picture is not laid out anew for that
    (20 lights without a place of their own, 3 s, at most once), as it stands still meanwhile. When the way takes 80 ms longer, it is."""
    lamp = one("wiz:lamp")
    service, edit, run = serving(lamp, *(one(f"wiz:{n}") for n in range(19)))
    run(1)
    arranged, arrange = [], service.engine.arrange

    def counting(*arguments):
        arranged.append(arguments[2]["wiz:lamp"])
        return arrange(*arguments)
    service.engine.arrange = counting
    begin = time.monotonic()
    for i in range(30):
        lamp.lead = .02 + i % 3 * 1e-5
        run(max(0, begin + i / 10 - time.monotonic()))
    calm, lamp.lead = len(arranged), .1
    run(1)
    service.release()
    return calm <= 1 and arranged[calm:] == [.1], f"laid out {calm} times in 3 s, then with {arranged[calm:]}"


@part
def resized():
    """A light is there again with more lights than before, and one picture that was drawn for the old number still arrives: it is passed over,
    and the next one is shown. That is no failure, and the light is not handed back."""
    lamp = Seen(strip("ble:strip", 8))
    lights = hub.Hub({}, {"made up": giving(lamp)})
    end = time.monotonic() + 5
    while time.monotonic() < end and not lights.workers:
        time.sleep(.01)
    for size, wait in ((4, .5), (8, .5)):
        lights.draw({"ble:strip": RED * size})
        time.sleep(wait)
    failed = {id: times for id, (_, times, *_) in lights.failed.items() if times}
    shown, gone = [len(frame) // 3 for _, frame in lamp.frames], lamp.gone
    lights.close()
    return shown == [8] and not gone and not failed, f"shown {shown}, handed back {gone} times, failures {len(failed)}"


@part
def why():
    """Three devices of one driver: one is lit, one it refuses, one can't be opened without a setup job. Another driver lights the refused one after
    2 s. What the window gets has the reason of each that is dark, word for word, nothing about the lit one, and nothing any more about one that
    another driver lights or that was unplugged. A light that was given up is marked as such, with its reason there and not twice."""
    lit, late, there, begin = Seen(shapes.matrix("a", "A", "mouse", 1, 1)), Seen(shapes.matrix("b", "B", "mouse", 1, 1)), {"b", "c"}, time.monotonic()

    def picky(known, options):
        reasons = {"b": NotReady("Switch B on to try it"), "c": NotReady("C needs permission", "access")}
        options["why"].update({id: reason for id, reason in reasons.items() if id in there and id not in known})
        return [lit] if "a" not in known else []
    service, edit, run = serving(lit)
    service.hub.close()
    service.hub = hub.Hub({}, {"picky": picky, "other": lambda known, options: [late] if time.monotonic() > begin + 2 and "b" not in known else []})
    told = []
    service.live.publish = lambda frame, before=service.live.publish: (told.append(frame.get("why")), before(frame))
    run(1)
    first = told[-1]
    run(hub.LOOK * 2 + 1)
    then = told[-1]
    there.clear()
    run(hub.LOOK + 1)
    gone = told[-1]
    with service.hub.changed:
        service.hub.stopped["c"], service.hub.why["picky"] = {"state": "Left alone", "stopped": True}, {"c": NotReady("again")}
    given_up = service.hub.dark(), service.hub.lights()["c"].get("stopped")
    service.release()
    good = first == {"b": "Switch B on to try it", "c": "C needs permission"} and then == {"c": "C needs permission"} and gone == {} and given_up == ({}, True)
    return good, f"at first {first}, then {then}, unplugged {gone}, given up {given_up}"


def main():
    wanted = sys.argv[1:] or list(PARTS)
    if set(wanted) - set(PARTS):
        sys.exit(f"Parts: {', '.join(PARTS)}")
    bad, cache = [], os.environ.get("V4_CHECK_CACHE") or tempfile.mkdtemp(prefix="v4-service-cache-")
    try:
        for name in wanted:
            folder = Path(tempfile.mkdtemp(prefix="v4-service-"))
            (folder / "rt").mkdir(mode=0o700)
            try:
                done = subprocess.run([sys.executable, __file__, "--part", name], env={**os.environ, "V4_CHECK": str(folder), "XDG_CACHE_HOME": cache},
                                      capture_output=True, text=True, timeout=180)
                said = done.stdout.strip() or "FAIL  " + (done.stderr.strip().splitlines() or ["it said nothing"])[-1]
            except subprocess.TimeoutExpired:
                said = "FAIL  not over after 180 s"
            finally:
                shutil.rmtree(folder, ignore_errors=True)
            bad += [] if said.startswith(("PASS", "SKIP")) else [name]
            print(f"{said[:6]}{name:<9} {said[6:]}", flush=True)
    finally:
        if "V4_CHECK_CACHE" not in os.environ:
            shutil.rmtree(cache, ignore_errors=True)
    print("Service check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
    sys.exit(bool(bad))


if __name__ == "__main__":
    if sys.argv[1:2] != ["--part"]:
        main()
    ok, detail = PARTS[sys.argv[2]]()
    print(f"{'SKIP' if ok is None else 'PASS' if ok else 'FAIL'}  {detail}", flush=True)
    os._exit(0)  # some made-up lights hang on purpose
