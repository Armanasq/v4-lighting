#!/usr/bin/env python3
"""Checks that the lights are given back before the computer sleeps or is switched off, come back after waking, and are dimmer on battery.
The real service, hub and engine with made-up lights, on a bus of its own with a logind of its own (python3-gi). The one of this computer is never
asked, and /sys/class/power_supply is a folder of the check.

    python3 tests/sleep_check.py [part ...]

What each part must show stands in its docstring, written on 25 December 2026 before the first run and before v4/service/sleep.py existed."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

LOGIND = '''
import json, os, sys, time
from gi.repository import Gio, GLib
XML = """<node><interface name="org.freedesktop.login1.Manager"><method name="Inhibit"><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="h" direction="out"/></method>
<signal name="PrepareForSleep"><arg type="b"/></signal><signal name="PrepareForShutdown"><arg type="b"/></signal></interface></node>"""
folder, loop, bus = sys.argv[1], GLib.MainLoop(), Gio.bus_get_sync(Gio.BusType.SYSTEM)

def say(*what):
    with open(folder + "/said", "a") as file:
        file.write(json.dumps([time.monotonic(), *what]) + "\\n")

def called(connection, sender, path, interface, method, given, invocation):
    ours, theirs = os.pipe()
    os.set_inheritable(theirs, False)
    say("lock", *given.unpack())
    GLib.io_add_watch(GLib.IOChannel.unix_new(ours), GLib.PRIORITY_HIGH, GLib.IO_HUP, lambda *_: say("free"))
    files = Gio.UnixFDList.new()
    files.append(theirs)
    os.close(theirs)
    invocation.return_value_with_unix_fd_list(GLib.Variant("(h)", (0,)), files)

def order(channel, _):
    words = sys.stdin.readline().split()
    if not words:
        loop.quit()
        return False
    bus.emit_signal(None, "/org/freedesktop/login1", "org.freedesktop.login1.Manager", words[0], GLib.Variant("(b)", (words[1] == "1",)))
    bus.flush_sync()
    say("told", *words)
    return True

bus.register_object("/org/freedesktop/login1", Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], called, None, None)
Gio.bus_own_name_on_connection(bus, "org.freedesktop.login1", 0, lambda *_: say("ready"), None)
GLib.io_add_watch(GLib.IOChannel.unix_new(0), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, order)
loop.run()
'''
if "V4_CHECK" in os.environ:
    BUS = f"unix:path={os.environ['V4_CHECK']}/bus"
    os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = BUS  # before anything else is loaded
sys.path.insert(0, str(Path(__file__).resolve().parent))
import service_check as base  # noqa: E402  its lights and its folders
from v4.devices import hub, shapes  # noqa: E402
from v4.devices.base import Light  # noqa: E402
from v4.service import loop  # noqa: E402

try:
    from v4.service import sleep
    from v4.system import battery as supply
except ImportError:
    sleep = None  # before it was built
WHITE = 255
PARTS, TMP = {}, Path(os.environ.get("V4_CHECK", "/nonexistent"))


def part(function):
    PARTS[function.__name__] = function
    return function


class Bus:
    """A system bus of its own, with or without a logind."""
    def __init__(self, logind=True):
        (TMP / "bus.conf").write_text(f"""<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><type>system</type><listen>{BUS}</listen><auth>EXTERNAL</auth><policy context="default"><allow send_destination="*" eavesdrop="true"/><allow own="*"/>
<allow receive_sender="*"/></policy></busconfig>""")
        self.daemon = subprocess.Popen(["dbus-daemon", "--nofork", "--config-file", TMP / "bus.conf"], stderr=subprocess.DEVNULL)
        until(5, (TMP / "bus").exists)
        self.logind = None
        if logind:
            self.logind = subprocess.Popen([sys.executable, "-c", LOGIND, TMP], stdin=subprocess.PIPE, text=True)
            until(10, lambda: self.said("ready"))

    def said(self, *kinds):
        lines = [json.loads(line) for line in (TMP / "said").read_text().splitlines()] if (TMP / "said").exists() else []
        return [line for line in lines if line[1] in kinds]

    def tell(self, name, begins):
        count = len(self.said("told"))
        self.logind.stdin.write(f"PrepareFor{name} {int(begins)}\n")
        self.logind.stdin.flush()
        until(5, lambda: len(self.said("told")) > count)

    def end(self):
        for process in (self.logind, self.daemon):
            if process:
                process.kill()
                process.wait()


def until(seconds, true):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not true():
        time.sleep(.01)
    return bool(true())


class Lamp(base.Seen):
    """Opened anew each time, as a real one: `log` has what happened to all of one id."""
    def __init__(self, id, log, steady=False, slow=0.):
        super().__init__(shapes.matrix(id, f"Light {id}", "strip" if id == "strip" else "mouse", 1, 1), 30, steady)
        self.log, self.slow = log, slow
        log.append((time.monotonic(), "open", None))

    def draw(self, frame):
        self.log.append((time.monotonic(), "draw", frame[0]))

    def release(self):
        time.sleep(self.slow)
        self.log.append((time.monotonic(), "release", None))


class Room:
    """The service with lamps a and b, a steady one, and one of the network, on a thread of its own."""
    def __init__(self, supplies=None, slow=0.):
        base.serving()
        self.logs = {id: [] for id in ("a", "b", "steady", "far", "strip")}

        def find(ids):
            return lambda known, options: [Lamp(id, self.logs[id], id == "steady", slow if id == "b" else 0.) for id in ids if id not in known]
        hub._load = lambda: {"made up": find(("a", "b", "steady", "strip")), "network": find(("far",))}
        (TMP / "power").mkdir()
        self.supplies(**(supplies or {}))
        if sleep:
            supply.SUPPLIES, supply.EVERY = TMP / "power", .3
        loop.inputs.before_display_ends = lambda _: None
        self.service, self.window, self.error = loop.Service(), loop.Store(), None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        try:
            self.service.run()
        except Exception as error:
            self.error = repr(error)

    def supplies(self, **facts):
        shutil.rmtree(TMP / "power")
        (TMP / "power").mkdir()
        for name, files in facts.items():
            (TMP / "power" / name).mkdir()
            for file, text in files.items():
                (TMP / "power" / name / file).write_text(text + "\n")

    def edit(self, change):
        with self.window.edit("A change", chosen=True) as saved:
            change(saved)

    def since(self, id, when, what):
        return [entry for entry in list(self.logs[id]) if entry[0] > when and entry[1] == what]

    def lit(self, seconds=8, ids=("a", "b", "steady", "far"), when=0.):
        return until(seconds, lambda: all(self.since(id, when, "draw") for id in ids))

    def shows(self, id, wanted, seconds=8):
        return until(seconds, lambda: self.logs[id] and self.logs[id][-1][1:] == ("draw", wanted))

    def end(self):
        loop.ipc.send("quit")
        self.thread.join(15)
        return not self.thread.is_alive() and self.error is None


def rest(name):
    bus = Bus()
    room = Room()
    first = room.lit() and until(5, lambda: bus.said("lock"))
    locks = [line[2:] for line in bus.said("lock")]
    time.sleep(.5)
    begin = time.monotonic()
    bus.tell(name, True)
    freed = until(6, lambda: bus.said("free"))
    free = bus.said("free")[0][0] if freed else None
    back = {id: [when for when, *_ in room.since(id, begin, "release")] for id in room.logs}
    before = freed and all(len(back[id]) == 1 and back[id][0] <= free for id in ("a", "b", "far")) and not back["steady"]
    time.sleep(4)  # longer than the hub waits between two looks
    quiet = not any(room.since(id, free or begin, what) for id in ("a", "b", "far") for what in ("draw", "open"))
    status = room.service.status
    woken = time.monotonic()
    bus.tell(name, False)
    lit = room.lit(3, ("a", "b", "far"), woken)
    again = until(3, lambda: len(bus.said("lock")) == 2) and len(bus.said("free")) == 1
    ended = room.end()
    bus.end()
    ok = first and before and quiet and lit and again and ended and locks == [["sleep:shutdown", "V4 Lighting", locks[0][2], "delay"]] and bool(locks[0][2])
    return ok, (f"lit {first}, asked for {locks}, given back {[id for id in back if back[id]]}, before the computer went on {before} after "
                f"{(free or 0) - begin:.2f} s, then dark {quiet} ({status}), lit again {lit}, a new lock {again}, ended well {ended}")


@part
def sleeps():
    """One lock of the kind "delay" for sleep and shutdown is held. "PrepareForSleep true": the lights are given back, once each, and only then the
    lock is let go, within 6 s. The one that keeps its colors ("steady") is left alone. Until the computer woke nothing is opened or drawn, for longer
    than the hub waits between two looks. "false": all are lit again within 3 s, and a new lock is held. The service ends well."""
    return rest("Sleep")


@part
def shutdown():
    """The same for "PrepareForShutdown", which can be taken back."""
    return rest("Shutdown")


@part
def slow():
    """A light that needs 20 s to be given back holds the computer up for 5 s at most: logind goes on by itself then (InhibitDelayMaxSec), and by
    choosing less the lock is let go before. The others were given back. (A limit of time: not judged on a computer that is under load.)"""
    bus, room = Bus(), Room(slow=20)
    first = room.lit()
    begin = time.monotonic()
    bus.tell("Sleep", True)
    freed = until(15, lambda: bus.said("free"))
    took = bus.said("free")[0][0] - begin if freed else 99
    others = all(room.since(id, begin, "release") for id in ("a", "far"))
    bus.end()
    late = os.getloadavg()[0] > os.cpu_count()
    return first and freed and others and (took <= 5 or late), f"let go after {took:.2f} s{', not judged under load' * late}, the others given back {others}"


@part
def late():
    """The lights are off, and switched on while the computer goes to sleep: nothing is opened until it woke. And if nobody ever says that it
    woke, they are lit again by themselves: sleep.LONGEST, 60 s, here 5."""
    bus, room = Bus(), Room()
    first = room.lit() and until(5, lambda: bus.said("lock"))
    room.edit(lambda saved: saved["showing"].update(off=True))
    gone = until(8, lambda: room.service.hub is None)
    begin = time.monotonic()
    bus.tell("Sleep", True)
    until(6, lambda: bus.said("free"))
    room.edit(lambda saved: saved["showing"].update(off=False))
    time.sleep(3.5)
    opened = [id for id in room.logs if room.since(id, begin, "open")]
    if sleep:
        sleep.LONGEST = 5
    lit = room.lit(8, when=begin)
    ended = room.end()
    bus.end()
    return first and gone and not opened and lit and ended, f"off {gone}, opened while it slept {opened}, lit again by itself {lit}, ended well {ended}"


@part
def alone():
    """Without a logind on the bus, and without a bus: the lights are lit and go on, and the service ends well. If the bus ends while the service
    runs, that goes on too."""
    told = []
    for kind in ("no bus", "no logind", "bus ends"):
        for left in ("power", "bus", "said"):
            shutil.rmtree(TMP / left, ignore_errors=True) if (TMP / left).is_dir() else (TMP / left).unlink(missing_ok=True)
        bus = Bus(kind == "bus ends") if kind != "no bus" else None
        room = Room()
        first = room.lit()
        time.sleep(1)
        if kind == "bus ends":
            bus.end()
        time.sleep(1)
        lit = room.lit(3, ("a", "b", "far"), time.monotonic())
        told.append((kind, first, lit, room.end()))
        if bus and kind != "bus ends":
            bus.end()
        loop.ipc.receive("quit")
    return all(ok for _, *rest in told for ok in rest), f"(kind, lit, still lit, ended well): {told}"


MAINS, BATTERY = {"type": "Mains", "online": "0"}, {"type": "Battery", "status": "Discharging", "present": "1"}


@part
def battery():
    """White looks, 255. Known answers: on battery 128 (50 %), with "battery": 20 in "app" 51, with 100 again 255; what somebody typed wrongly
    ("x", 101, true) counts as 50 %. With the charger, and on a computer without a battery, 255, also if only the battery of a mouse
    ("scope": "Device") runs down. Two chargers, one of them on: 255. A light of the network and a strip on this computer that has a supply
    of its own (added on 25 December 2026 with the rule that only what the computer feeds is dimmed), and one that keeps its colors stay at 255 throughout, and the steady one gets no more than its first picture's color."""
    bus, room = Bus(False), Room({"AC": {**MAINS, "online": "1"}, "BAT0": {**BATTERY, "status": "Charging"}})
    seen = {"charger": room.lit() and room.shows("a", 255)}
    room.supplies(AC=MAINS, BAT0=BATTERY)
    seen["battery"] = room.shows("a", 128) and room.shows("b", 128)
    for value, wanted in ((20, 51), (100, 255), ("x", 128), (101, 128), (True, 128)):
        room.edit(lambda saved: saved["app"].update(battery=value))
        seen[value if value is not True else "true"] = room.shows("a", wanted)
    for name, supplies in {"two chargers": {"AC": MAINS, "USB": {"type": "USB", "online": "1"}, "BAT0": BATTERY}, "battery again": {"AC": MAINS, "BAT0": BATTERY},
                           "a mouse": {"hidpp": {**BATTERY, "scope": "Device"}}, "battery alone": {"BAT0": BATTERY}, "nothing": {}}.items():
        room.supplies(**supplies)
        seen[name] = room.shows("a", 128 if name.startswith("battery") else 255)
    others = {id: sorted({value for _, what, value in room.logs[id] if what == "draw"}) for id in ("far", "strip", "steady")}
    ended = room.end()
    bus.end()
    return all(seen.values()) and others == {"far": [255], "strip": [255], "steady": [255]} and ended, f"right: {seen}, the others showed {others}, ended well {ended}"


def main():
    wanted, bad = sys.argv[1:] or list(PARTS), []
    if set(wanted) - set(PARTS):
        sys.exit(f"Parts: {', '.join(PARTS)}")
    cache = os.environ.get("V4_CHECK_CACHE") or tempfile.mkdtemp(prefix="v4-sleep-cache-")
    for name in wanted:
        folder = Path(tempfile.mkdtemp(prefix="v4-sleep-"))
        (folder / "rt").mkdir(mode=0o700)
        try:
            done = subprocess.run([sys.executable, __file__, "--part", name], env={**os.environ, "V4_CHECK": str(folder), "XDG_CACHE_HOME": cache},
                                  capture_output=True, text=True, timeout=170)
            said = done.stdout.strip() or "FAIL  " + (done.stderr.strip().splitlines() or ["it said nothing"])[-1]
        except subprocess.TimeoutExpired:
            said = "FAIL  not over after 170 s"
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        bad += [] if said.startswith("PASS") else [name]
        print(f"{said[:6]}{name:<9} {said[6:]}", flush=True)
    if "V4_CHECK_CACHE" not in os.environ:
        shutil.rmtree(cache, ignore_errors=True)
    print("Sleep check:", f"FAIL ({', '.join(bad)})" if bad else "PASS")
    sys.exit(bool(bad))


if __name__ == "__main__":
    if sys.argv[1:2] != ["--part"]:
        main()
    ok, detail = PARTS[sys.argv[2]]()
    print(f"{'PASS' if ok else 'FAIL'}  {detail}", flush=True)
    os._exit(0)
