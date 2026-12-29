#!/usr/bin/env python3
"""Check the MSI M99 Pro from the look down to the mouse: service, hub, backend and root helper, with a simulated mouse.

    python3 tests/mouse_check.py          about 90 seconds; needs a C compiler

No real device is opened: the helper is built with tests/support/fake_mouse.h, and /sys is a folder of this check. pkexec
is left out. The helper and the bytes on the wire are checked by tests/native/mouse_check.sh.

Pass criteria, written before the first run. "Writes" are counted by the simulated mouse, not by the app:
 off       switched off by the user: no light. What is not ours is only read, once. Without the helper nothing is started
 missing   the helper is not installed, or is not the newest: NotReady with the fix "mouse"
 found     one light, named as /sys names it, release 3.06, and its own effect "wave" is named; no write
 look      Ice Blue gives 00 6c b3 (as in smoke_test.py) and effect 8, steady, as the owner saw on the real one: 2 writes
 restart   all lights off and on, and the app ended and started 3 times: no write
 given     the mouse switched off in the app gives back ff 00 ff and 04 01 ff, the lighting that the real one had, with 2
           writes; ending and starting the app then writes nothing. Switched on again it is Ice Blue. When the limit is reached
           at that moment, the old lighting comes back later
 near      a rainbow wave is effect 4 and all keys in a rainbow is 3, both without a write for the color; one color breathing is
           1 with its color; a wave of two colors, and drops from keys, are the steady main color
 moving    a look in motion, then 2 s each of: the motion going on, keys, another app in front with a rule, the key tester,
           "identify" and an idle computer give no write, while the light beside it does change
 dim       brightness from 100 to 50 in 10 steps: 1 write, the color is 00 36 5a
 dark      switched off on the desk: 1 write, effect 0, the color stays. Switched on again: 1 write
 options   color 123456 and effect "wave" at speed 1 arrive as 12 34 56 and as 04 01 ff; with "wave" another look gives no write
 live      while the app runs, another speed of the chosen effect arrives (04 02 ff, 1 write) and the hub is the same one
 strip     beside a simulated Bluetooth strip that counts: another effect, speed and brightness, back to the profile, the mouse switched off
           (it gets its old lighting) and on again, all leave the strip's one connection open, and it gets pictures the whole time.
           So that this can fail: an option of another driver, which needs a new hub, makes it 2 connections and 1 closed
 limit     6 writes in a minute, then none; the light stays and says until when. After that minute it takes the newest color
 trying    with the real waiting times and a made-up clock: 2000 people try ten effects, one after the other, in five minutes in all, each
           for as long as chance has it: each is written once at most, the last one always is. A single choice after a quiet day
           arrives after 2 to 3.5 seconds, and until then the state says in words how long it takes. Another one right after it arrives
           within 10.5 s. A color dragged for 5 s is one write
 kept      40 of the 50 changes of a day are for looks: the 41st is not written, and the state says why; starting the rainbow on purpose
           is, at once, 10 times. A restart of the app changes nothing about that. When the root program says that its day is used
           up without the app having counted that, nothing is written until the time it names, and from then on both work. A start on purpose writes nothing
           if the look is not a rainbow or the mouse runs it already
 failed    a transfer fails: the light stays and says so, and the helper is not started again in the next 3 s
 gone      unplugged: gone from the app within 3 s. Plugged in again: back
 effects   all effects, speeds and brightnesses pass the helper's own test. The defaults are those that the makers' tools send:
           03 03 ff, 06 02 00, 09 ff 10, 0a ff 01, 08 ff 00
 access    the setup job installs the program (0755), its checksum and a rule for just this program: active yes, inactive and any
           no. Afterwards the app sees that it is done, and after one changed byte in the source that it is not. The job that
           removes it leaves only the folder of the count
"""

import errno
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as xml
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parents[1]
TMP = Path(tempfile.mkdtemp(prefix="v4mouse-"))
for name in ("DISPLAY", "WAYLAND_DISPLAY"):
    os.environ.pop(name, None)
os.environ.update(XDG_RUNTIME_DIR=str(TMP), XDG_CONFIG_HOME=str(TMP / "config"), XDG_CACHE_HOME=str(TMP / "cache"), FAKE_MOUSE=str(TMP / "mouse"), FAKE_NOW="0")
sys.path.insert(0, str(HERE))
from v4.core import ipc, looks, settings  # noqa: E402

settings.FOLDER = TMP / "app"  # before store.py takes it as its default
settings.FOLDER.mkdir()
from v4.core.scene import BLACKWIDOW_V4  # noqa: E402
from v4.devices import hub, wear  # noqa: E402
from v4.devices.backends import msi_mouse  # noqa: E402
from v4.devices.base import Light, NotReady  # noqa: E402
from v4.service import loop  # noqa: E402
from v4.system import setup  # noqa: E402

ID, ICE, STATE = "04d9:a31c", 0x006CB3, struct.Struct("<3s3s8s2x18i6s2xqi4x")
RAINBOW = [0xFF0000, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x0000FF, 0xFF00FF]
bad = []


def check(name, ok, detail=""):
    bad.extend([] if ok else [name])
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


# The simulated mouse

def mouse():
    values = STATE.unpack((TMP / "mouse").read_bytes())
    return {"color": values[0].hex(), "effect": values[1].hex(), "writes": values[3] + values[4], "transfers": values[6]}


def change_mouse(**fields):
    data = bytearray((TMP / "mouse").read_bytes())
    for name, value in fields.items():
        struct.pack_into("<i", data, 16 + 4 * {"writes0": 0, "writes1": 1, "transfers": 3, "slept": 7, "fail_from": 12, "fail_to": 13, "gone_from": 15}[name], value)
    (TMP / "mouse").write_bytes(data)


def shows(color, effect):
    return (mouse()["color"], mouse()["effect"]) == (color, effect)


def later(seconds):
    os.environ["FAKE_NOW"] = str(int(os.environ["FAKE_NOW"]) + seconds)
    if seconds > 86400:
        (TMP / "config/v4-lighting" / msi_mouse.LOG).unlink(missing_ok=True)  # what the backend itself counted in the last day


def new_mouse():
    (TMP / "ledger").unlink(missing_ok=True)
    (TMP / "mouse").write_bytes(bytes.fromhex("ff00ff0401ff").ljust(STATE.size, b"\0"))
    change_mouse(gone_from=-1, slept=1000000)


def plug(devnum):
    folder = TMP / "usb/1-8"
    folder.mkdir(parents=True)
    for name, text in (("idVendor", "04d9"), ("idProduct", "a31c"), ("busnum", "1"), ("devnum", devnum),
                       ("manufacturer", "E-Signal"), ("product", "USB Gaming Mouse")):
        (folder / name).write_text(f"{text}\n")


class Beside(Light):
    """An ordinary light, to see that the look does move."""
    feed = "maker"
    device, seen = BLACKWIDOW_V4, set()

    def draw(self, frame):
        self.seen.add(frame)

    def release(self):
        pass


# The real service, one step after the other

def run(seconds, until=lambda: False):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not until():
        time.sleep(max(.001, min(service.step(), .05)))
    return until()


def edit(change):
    """In the file, as a text editor would: "lights" has no switch in the window yet."""
    data = json.loads((settings.FOLDER / "looks.json").read_text())
    change(data)
    (TMP / "new.json").write_text(json.dumps(data))
    (TMP / "new.json").replace(settings.FOLDER / "looks.json")


def writes(during):
    """How many writes the mouse got, until none came for 1.2 s and it says of none that it follows in some seconds. An hour and a day have passed for the limit before."""
    later(90000)
    before = mouse()["writes"]
    during()
    last, since = mouse()["writes"], time.monotonic()
    while time.monotonic() - since < (8 if re.match(r"Follows in \d s", str(state())) else 1.2):
        run(.2)
        if mouse()["writes"] != last:
            last, since = mouse()["writes"], time.monotonic()
    return last - before


def color(value, pattern="fixed", **more):
    def change(data):
        looks.find(data, "Test")["layers"] = [{"id": 1, "pattern": pattern, "colors": [value], **more}]
    return lambda: edit(change)


def option(**options):
    return lambda: edit(lambda data: data.update(lights={"msi_mouse": options}))


def state():
    return service.hub.lights().get(ID, {}).get("state") if service.hub else None


def build():
    subprocess.run(["cc", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-include", HERE / "tests/support/fake_mouse.h",
                    f'-DDEVICES="{TMP}/usb"', f'-DLEDGER="{TMP}/ledger"', "-o", TMP / "helper", HERE / "v4/native/mouse_light.c"], check=True)


def finding():
    def asked(options):
        before = mouse()["transfers"]
        try:
            return len(msi_mouse.find(set(), options)), mouse()["transfers"] - before
        except NotReady as error:
            return error.fix
    first, writes_, again = asked({"on": False}), mouse()["writes"], asked({"on": False})
    here = setup.MOUSE
    setup.MOUSE = TMP / "nothing"
    none = asked({})
    msi_mouse._given = None
    check("off", first[0] == 0 < first[1] and writes_ == 0 and again == asked({"on": False}) == (0, 0), f"{first}, {again}")
    setup.MOUSE = here
    good = Path(f"{here}.source").read_text()
    Path(f"{here}.source").write_text("0" * 64 + "  -\n")
    old = asked({})
    Path(f"{here}.source").write_text(good)
    check("missing", none == old == "mouse", f"{none}, {old}")


def following():
    edit(lambda data: (looks.add(data, "Test", [{"pattern": "wave", "colors": RAINBOW, "seconds": 10}]), looks.show(data, "Test"),
                       data.update(lights={"msi_mouse": {"speed": 1, "effect": "wave"}})))
    run(5, lambda: state())
    light = service.hub.lights().get(ID) or {}, service.hub.facts().get(ID) or {}, writes(lambda: None)
    check("found", light[0].get("name") == "E-Signal USB Gaming Mouse" and light[0].get("effect") == "wave" and light[1].get("firmware") == "3.06"
          and light[2] == mouse()["writes"] == 0, f"{light}")
    color(ICE)()
    first = writes(option())
    ice = mouse()
    check("look", first == 2 and shows("006cb3", "08ff00") and state() == "Lit", f"{first} writes, {ice}")

    def pause():
        edit(lambda data: data["showing"].update(off=True))
        run(1)
        edit(lambda data: data["showing"].update(off=False))
        run(5, lambda: state())

    def restart():
        service.release()
        msi_mouse._given = None  # a new process
        run(5, lambda: state() or not service.data["lights"]["msi_mouse"].get("on", True) and msi_mouse._given)
    counts = [writes(pause), *(writes(restart) for _ in range(3))]
    check("restart", counts == [0] * 4 and shows("006cb3", "08ff00") and state() == "Lit", f"{counts} writes")

    out = writes(option(on=False)), shows("ff00ff", "0401ff"), writes(restart)
    back = writes(option()), shows("006cb3", "08ff00")
    later(90000)
    for number in range(5):
        msi_mouse.ask("set", f"{number + 1:06x}", "08ff00")
    count = mouse()["writes"]
    option(on=False)()
    run(3)
    full = mouse()["writes"] - count, shows("ff00ff", "0401ff"), msi_mouse._rest[1]
    later(61)
    msi_mouse._rest = 0., ""
    run(4, lambda: shows("ff00ff", "0401ff"))
    check("given", out == (2, True, 0) and back == (2, True) and full[:2] == (0, False) and "limit" in full[2] and shows("ff00ff", "0401ff"), f"{out}, {back}, {full}")
    writes(option())

    writes(lambda: run(5, lambda: state()))
    found = {}
    for name, layer in (("rainbow", {"pattern": "wave", "colors": RAINBOW, "seconds": 10}), ("together", {"pattern": "sync", "colors": RAINBOW}),
                        ("one", {"pattern": "breathe", "colors": [0x00FF00]}), ("two", {"pattern": "wave", "colors": [0x0000FF, 0x00FF00]}),
                        ("drops", {"pattern": "drop", "colors": [0xFF8000]})):
        count = writes(lambda: edit(lambda data: looks.find(data, "Test").update(layers=[{"id": 1, **layer}])))
        found[name] = count, mouse()["color"], mouse()["effect"][:2], service.hub.lights()[ID]["effect"]
    check("near", found == {"rainbow": (1, "006cb3", "04", "wave"), "together": (1, "006cb3", "03", "neon"), "one": (2, "00ff00", "01", "ripple"),
                            "two": (2, "0000ff", "08", ""), "drops": (1, "ff8000", "08", "")}, f"{found}")

    writes(color(0xFF8000, "comets"))
    moving = mouse()
    quiet = {}

    def still(name, during=lambda: None, after=lambda: None):
        Beside.seen = set()
        before = mouse()["writes"]
        during()
        run(2)
        quiet[name] = mouse()["writes"] - before, len(Beside.seen)
        after()
    still("motion")
    writes(color(0xFF8000, "glow"))
    still("keys", lambda: ipc.Presses().send((3, 7)))
    writes(color(0xFF8000, "comets"))
    edit(lambda data: (looks.add(data, "Other", [{"pattern": "wave", "colors": [255, 65280]}]), data["rules"].update(doom={"look": "Other"})))
    service.focus = lambda: "doom"
    still("rule", after=lambda: setattr(service, "focus", lambda: ""))
    ruled = service.app == "doom"
    run(.5)
    edit(lambda data: data["rules"].clear())
    tester, frame, asked = loop.keytest.testing, loop.keytest.frame, service.test
    service.test = SimpleNamespace(read=lambda: {"device": ID})  # as if the light test were for the mouse
    loop.keytest.testing = lambda request, now: True
    loop.keytest.frame = lambda request, device: bytes([int(time.monotonic() * 9) % 256]) * (device.rows * device.columns * 3)
    try:
        still("tester")
    finally:
        loop.keytest.testing, loop.keytest.frame, service.test = tester, frame, asked
    still("identify", lambda: ipc.leave("identify", ID))
    edit(lambda data: data["app"].update(idle_minutes=1))
    service.idle = lambda: 100.
    still("idle", after=lambda: setattr(service, "idle", lambda: 0.))
    check("moving", moving["color"] == "ff8000" and moving["effect"] == "060200" and ruled and all(count == 0 for count, _ in quiet.values())
          and all(frames > 10 for name, (_, frames) in quiet.items() if name != "idle"), f"(writes, frames beside it) {quiet}")
    edit(lambda data: data["app"].update(idle_minutes=0))


def changing():
    writes(color(ICE))

    def slide():
        for level in range(95, 45, -5):
            edit(lambda data: data["app"].update(brightness=level))
            run(.1)
    count = writes(slide)
    check("dim", count == 1 and shows("00365a", "08ff00"), f"{count} write, {mouse()}")
    writes(lambda: edit(lambda data: data["app"].update(brightness=100)))

    def desk(on):
        entry = {"id": ID, "x": 0, "y": 0, "angle": 0, "on": on}
        return lambda: edit(lambda data: data["desk"].update(current="A", arrangements={"A": {"width": 1400, "depth": 700, "devices": [entry]}}))
    out = writes(desk(False)), shows("006cb3", "000000")
    back = writes(desk(True)), shows("006cb3", "08ff00")
    check("dark", out == back == (1, True), f"{out}, {back}")

    writes(option(color=0x123456))
    mine = shows("123456", "08ff00")
    writes(option(effect="wave", speed=1))
    wave = mouse()["effect"]
    count = writes(color(0xFF0000))
    check("options", mine and wave == "0401ff" and count == 0, f"{mine}, {wave}, then {count}")
    hub_ = service.hub
    count = writes(option(effect="wave", speed=2))
    same, wave = service.hub is hub_, mouse()["effect"]
    check("live", same and wave == "0402ff" and count == 1, f"the same hub {same}, {wave} with {count} write")
    writes(option())


def beside_strip():
    global service
    sys.argv[1:] = [str(HERE), str(TMP / "strip.log")]  # what it takes from the command line
    sys.path.insert(0, str(HERE / "tests/support"))
    import fake_strip
    links = []

    class Link(fake_strip.Link):
        def __init__(self, *where, **how):
            super().__init__(*where, **how)
            links.append("open")

        def close(self):
            links.append("closed")
    fake_strip.bluetooth.Link = Link
    from v4.devices import network
    added = fake_strip.manage.add("banlanx", network.banlanx.nearby(0)[0]["address"])["added"]  # not by a search, which asks the real network
    links.clear()  # adding it has asked it once
    hub._load = lambda: {"msi_mouse": msi_mouse.find, "openrazer": lambda *_: [], "network": network.find}
    color(ICE, "wave", colors=RAINBOW)()
    option()()
    service = loop.Service()

    def pictures():
        return len((TMP / "strip.log").read_text().splitlines()) if (TMP / "strip.log").exists() else 0
    try:
        run(10, lambda: links and state() and added in service.hub.workers and pictures() > 5)
        steps, first = [], list(links)
        for change in (option(effect="ripple"), option(effect="wave"), option(effect="wave", speed=1), option(effect="wave", speed=1, brightness=40), option(), option(on=False), option()):
            before = pictures()
            wrote = writes(change)
            run(1)
            steps.append((wrote, pictures() > before))
        kept, lit = list(links), state()
        edit(lambda data: data.update(lights={"openrazer": {"nothing": 1}}))
        run(8, lambda: links.count("open") == 2)
        check("strip", first == kept == ["open"] and all(went for _, went in steps) and lit and links == ["open", "closed", "open"],
              f"{kept} after (writes to the mouse, pictures to the strip) {steps}; another driver's option: {links}")
    finally:
        service.release()


class Pretended:
    """The root program as the backend sees it, on a made-up clock that also stands in for the backend's own."""
    def __init__(self):
        self.now, self.color, self.effect, self.changes, self.sets = 1e9, "000000", "08ff00", [], 0

    def monotonic(self):
        return self.now

    localtime, strftime = staticmethod(time.localtime), staticmethod(time.strftime)
    time = monotonic

    def left(self, now=None):
        now = now or self.now
        return min(6 - sum(at > now - 60 for at in self.changes), 50 - sum(at > now - 86400 for at in self.changes))

    def ask(self, *arguments):
        code = 0
        if arguments[0] == "set":
            needed = (arguments[1] != self.color) + (arguments[2] != self.effect)
            if needed > self.left():
                code = msi_mouse.FULL
            elif needed:
                self.color, self.effect, self.sets = *arguments[1:], self.sets + 1
                self.changes += [self.now] * needed
        wait = 0 if self.left() > 0 else next(s for s in range(86402) if self.left(self.now + s) > 0)
        return code, {"color": self.color, "effect": self.effect, "release": "3.06", "left": self.left(), "wait": wait}


def sparing():
    import numpy as np
    chance = np.random.default_rng(5)
    real = wear._boot, msi_mouse.ask, msi_mouse.time, msi_mouse.STILL, msi_mouse.AGAIN, msi_mouse.setup.mice
    msi_mouse.STILL, msi_mouse.AGAIN = USUAL
    msi_mouse.setup.mice = lambda: [here]
    here = (TMP / "usb/1-8", "10")
    log = TMP / "config/v4-lighting" / msi_mouse.LOG

    def fresh():
        log.unlink(missing_ok=True)
        fake = Pretended()
        msi_mouse.ask, msi_mouse.time = fake.ask, fake
        wear._boot = lambda: ("one start", fake.now)  # the count of a day goes by this clock, not by the one that the backend reads
        return fake, msi_mouse.Mouse(here, {})

    def show(fake, light, value, seconds, step=1.):
        end = fake.now + seconds
        while fake.now < end:
            light.draw(value.to_bytes(3, "big"))
            fake.now += step
    try:
        most, last = 0, True
        for _ in range(2000):
            fake, light = fresh()
            holds = chance.exponential(1, 10)
            for number, seconds in enumerate(300 * holds / holds.sum()):
                show(fake, light, 0x102030 + number, seconds, 5.)
            show(fake, light, 0x102030 + number, 400, 5.)
            most, last = max(most, fake.sets), last and fake.color == f"{0x102030 + number:06x}"
        fake, light = fresh()
        words, start = [], fake.now
        while not fake.sets and fake.now < start + 100:
            show(fake, light, 0x123456, .5, .5)
            words.append(light.state)
        took = fake.now - start
        start = fake.now
        while fake.sets < 2 and fake.now < start + 100:
            show(fake, light, 0x654321, .5, .5)
        second = fake.now - start
        fake, light = fresh()
        for number in range(10):
            show(fake, light, 0x300000 + number, .5, .5)
        show(fake, light, 0x300009, 30, .5)
        dragged = fake.sets
        check("trying", most <= 10 and last and 2 <= took <= 3.5 and dragged == 1 and second <= 10.5 and words[0] == "Follows in 2 s" and words[-2] == "Follows in 1 s" and words[-1] is None,
              f"at most {most} written; 5 s of dragging {dragged}; the next choice after {second:.1f} s; one choice after {took:.0f} s: {words[0]!r} ... {words[-2]!r}, {words[-1]}")

        fake, light = fresh()  # a mouse that keeps another value than it was asked for, which the root program calls an error
        real_ask = fake.ask

        def stubborn(*arguments):
            code, said = real_ask(*arguments)
            if arguments[0] == "set":
                fake.color = "010101"
                raise OSError(errno.EIO, "Bad message")
            return code, said
        msi_mouse.ask = stubborn
        show(fake, light, 0x000102, 86400, 60.)
        given_up, why = fake.sets, light.state
        show(fake, light, 0x000103, 3000, 30.)
        check("stubborn", given_up == 3 and "Did not take" in why and fake.sets == 6, f"{given_up} writes in a day of one color that it does not take, {why!r}; {fake.sets} after another color")

        def tries(light, fake, count, color):
            before = len(fake.changes)
            for number in range(count):
                show(fake, light, color + number, 400, 20.)
            return len(fake.changes) - before
        fake, light = fresh()
        looks_, text = tries(light, fake, 50, 0x200000), light.state
        light = msi_mouse.Mouse(here, {})
        after, purpose = tries(light, fake, 5, 0x300000), []
        light.start()
        refused = len(fake.changes), light.state
        for number in range(12):
            light.look = {"pattern": "sync", "colors": RAINBOW, "seconds": 11 if number % 2 else 1, "level": 1.}
            show(fake, light, 0x400000, 40, 20.)
            light.start()
            purpose.append(fake.effect)
            light.start()
            fake.now += 60
        first = looks_, after, refused, len(fake.changes), purpose[:3], fake.now - 1e9 < 86400

        fake, light = fresh()
        fake.changes = [fake.now - 3600] * 50
        light = msi_mouse.Mouse(here, {})
        light.look = {"pattern": "sync", "colors": RAINBOW, "seconds": 11, "level": 1.}
        show(fake, light, 0x400000, 1000, 20.)
        light.start()
        none, said = fake.sets, light.state
        fake.now = 1e9 + 86400 - 3600 + 1
        show(fake, light, 0x400000, 1000, 20.)
        quiet = fake.sets
        light.start()
        started = fake.sets, fake.effect
        light.look = None
        show(fake, light, 0x500000, 1500, 20.)
        still = fake.sets
        fake.now = 1e9 + 86400 + 60
        show(fake, light, 0x500000, 400, 20.)
        later_ = fake.sets, fake.color
        check("kept", first[:2] == (40, 0) and refused[0] == 40 and first[3] == 50 and purpose[:3] == ["0304ff", "0301ff", "0304ff"] and first[5] and "today" in text
              and (none, quiet, started, still, later_) == (0, 1, (1, "0301ff"), 2, (2, "500000")) and "limit" in said,
              f"{first}, {text!r}, {refused[1]!r}; day used up: {none, quiet, started, still, later_}, {said!r}")
    finally:
        wear._boot, msi_mouse.ask, msi_mouse.time, msi_mouse.STILL, msi_mouse.AGAIN, msi_mouse.setup.mice = real
        log.unlink(missing_ok=True)


def limits():
    service.release()
    new_mouse()
    run(5, lambda: state())
    count = 0
    for number in range(1, 40):
        color(0x100000 + number)()
        if not run(2.5, lambda: mouse()["writes"] > count):
            break
        count = mouse()["writes"]
    limited = state()
    run(2)
    kept = mouse()["writes"]
    later(61)
    service.hub.ask(ID, lambda light: setattr(light, "rest", 0.))
    run(4, lambda: mouse()["writes"] > kept)
    run(1)
    now = mouse()
    check("limit", count == kept == 6 and "limit" in (limited or "") and now["color"] == f"{0x100000 + number:06x}" and state() == "Lit",
          f"{kept} writes, {limited!r}; a minute later {now['color']}")

    at = mouse()["transfers"]
    change_mouse(fail_from=at + 1, fail_to=at + 1000)
    color(0x00FF00)()
    run(4, lambda: "not take" in (state() or ""))
    said, at = state(), mouse()["transfers"]
    run(3)
    check("failed", "not take" in (said or "") and mouse()["transfers"] == at, f"{said!r}, then {mouse()['transfers'] - at} transfers")
    change_mouse(fail_from=0, fail_to=0)


def unplugging():
    service.release()
    new_mouse()
    writes(lambda: run(5, lambda: state()))
    shutil.rmtree(TMP / "usb/1-8")
    gone = run(3, lambda: not state())
    plug(11)
    back = run(8, lambda: state())
    check("gone", gone and back, f"gone {gone}, back {bool(back)}")


def effects():
    count, wrong = 0, []
    for name in msi_mouse.EFFECTS:
        for speed in range(5):
            for brightness in (0, 1, 128, 255):
                new_mouse()
                code = msi_mouse.coded(name, speed, brightness)
                count += 1
                if msi_mouse.ask("set", "123456", code)[0] or mouse()["effect"] != code:
                    wrong.append((name, code))
    usual = [msi_mouse.coded(name) for name in ("neon", "trail", "yo-yo", "marbles", "steady")]
    check("effects", not wrong and usual == ["0303ff", "060200", "09ff10", "0aff01", "08ff00"], f"{count} settings, wrong {wrong[:3]}, {usual}")


def access():
    """The root script with other places, and its last line calls one function. Nothing here runs as root."""
    text = setup.ROOT_SCRIPT.read_text()
    for place in ("/usr/local/", "/usr/share/", "/var/lib/v4"):
        text = re.sub(rf"^(MOUSE\w*=){place}", rf"\1{TMP}/root{place}", text, flags=re.M)

    def job(function):
        script = TMP / "root.sh"
        script.write_text(text.replace('\nmain "$@"\n', f'\n{function} "{HERE}/v4/system"\n'))
        return subprocess.run(["sh", script], capture_output=True, text=True)
    real = str(setup.MOUSE)
    result = job("allow_mouse")
    program = TMP / f"root{real}"
    rules = list((TMP / "root/usr/share/polkit-1/actions").glob("*"))
    if result.returncode or len(rules) != 1:
        return check("access", False, result.stderr + str(rules))
    policy = xml.parse(rules[0]).getroot()
    given = {item.tag: item.text for item in policy.find("action/defaults")}
    named = [(item.get("key"), item.text) for item in policy.iter("annotate")]
    setup.MOUSE = program
    done, source = setup.done("mouse"), Path(f"{program}.source").read_text()
    right = (len(policy.findall("action")) == 1 and given == {"allow_any": "no", "allow_inactive": "no", "allow_active": "yes"}
             and named == [("org.freedesktop.policykit.exec.path", str(program))] and msi_mouse.COMMAND[-1] == real == "/usr/local/libexec/v4-lighting/mouse-light"
             and program.stat().st_mode & 0o7777 == 0o755 and b"/var/lib/v4-lighting/mouse\0" in program.read_bytes())
    checked = subprocess.run(["sh", setup.ROOT_SCRIPT, "--check", "mouse"], capture_output=True, text=True)
    refused = subprocess.run(["sh", setup.ROOT_SCRIPT, "mouse"], capture_output=True, text=True).returncode if os.getuid() else 2
    removed = job("remove_mouse").returncode
    left = [str(path.relative_to(TMP / "root")) for path in (TMP / "root").rglob("*") if path.is_file()]
    kept = (TMP / "root/var/lib/v4-lighting").is_dir()
    program.parent.mkdir(exist_ok=True)
    Path(f"{program}.source").write_text(source)  # for the rest of this check, which uses the simulated one
    check("access", done and right and removed == 0 and not left and kept and checked.returncode == 0 and refused == 2,
          f"{given}, {named}; seen as done {done}; after removing {left}; without root {refused}")


try:
    build()
    new_mouse()
    plug(10)
    setup.USB, USUAL = TMP / "usb", (msi_mouse.STILL, msi_mouse.AGAIN)
    msi_mouse.STILL = msi_mouse.AGAIN = .3  # real: 2 and 10 s, see sparing()
    access()
    msi_mouse.COMMAND = [str(TMP / "helper")]
    effects()
    sparing()
    new_mouse()
    finding()
    hub._load = lambda: {"msi_mouse": msi_mouse.find, "beside": lambda known, options: [] if BLACKWIDOW_V4.id in known else [Beside()]}
    loop.Player.listen = lambda self, wanted: None  # the keys and the sound of this computer are not read
    loop.inputs.idle_reader = lambda: lambda: 0.
    service = loop.Service()
    try:
        following()
        changing()
        limits()
        unplugging()
    finally:
        service.release()
    beside_strip()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("Mouse check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
sys.exit(bool(bad))
