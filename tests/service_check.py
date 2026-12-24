#!/usr/bin/env python3
"""Checks what happens around the lights while the service runs: they come and go, are slow or two alike, it is started, stopped or killed at a
bad moment. Real service, hub and engine with made-up lights, each part in a process and folders of its own. No device is touched.

    python3 tests/service_check.py [part ...]

What each part must show stands in its docstring, written before its first run."""
import base64
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if len(sys.argv) == 3 and sys.argv[1] == "--part":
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
