#!/usr/bin/env python3
"""Check the laptop keyboard's backend, driver and hardware test together, against a simulated keyboard.

    /usr/bin/python3 tests/steelseries_check.py

Needs a C compiler. No real device is opened: the driver only sees folders in a temporary directory, and
tests/support/fake_klc.c answers for them. The driver alone is attacked by tests/native/steelseries_check.sh.

Pass criteria, written before the first run. Expected bytes are put together here from OpenRGB's report
layout, not taken from the driver:
 find      one Light, 1038:113a, firmware 0.13 as the simulated keyboard answers; opening sent the version query only
 bytes     a frame arrives as 2 feature reports of 524 bytes, 0c 00 66 00, and every one of the 99 keys has its own color
 cases     nothing is opened or sent: already known, another board, other product, media key interface, no access
           (NotReady with the fix "access")
 silent    a keyboard that does not answer: NotReady within 0.6 s, and then not asked again for 30 s
 gone      unplugged, and refused colors: OSError from draw(); release() raises nothing
 release   release sends 2 reports with every key gray, and nothing after them
 speed     40 different frames take 1.9 to 2.4 s, and no two reports are less than 10 ms apart
 hub       a frame has rows * columns * 3 bytes, as devices/hub.py demands; Light's methods are all there
 desk      the four known devices get places that don't overlap; what is assumed is named for the laptop's two
 hardware  tests/hardware/laptop_keyboard.py passes when all is well; `read` sends one version query and nothing else;
           "n" to its first question sends no color; "n" later ends with gray keys; a refusing keyboard gets one color
           report and nothing after it; it does nothing while the app runs
 never     in all of the above, no report starts with anything but 10 or 0c
"""
import os
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
if "V4_HIDRAW" not in os.environ:  # start again with the simulated keyboard
    with tempfile.TemporaryDirectory() as folder:
        fake = Path(folder) / "fake.so"
        subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", "-o", fake, HERE / "tests/support/fake_klc.c", "-ldl"], check=True)
        (Path(folder) / "usb/1-2/if0/hidraw/hidraw9").mkdir(parents=True)
        for name in ("run", "cache", "hidraw"):
            (Path(folder) / name).mkdir(mode=0o700)
        sys.exit(subprocess.run([sys.executable, "-B", __file__], timeout=60, env={
            **os.environ, "LD_PRELOAD": str(fake), "V4_HIDRAW": folder + "/hidraw", "XDG_RUNTIME_DIR": folder + "/run",
            "XDG_CACHE_HOME": folder + "/cache"}).returncode)

sys.path.insert(0, str(HERE))
from v4.core import desk, ipc, scene  # noqa: E402
from v4.core.layout_titan import KEYS  # noqa: E402
from v4.devices.backends import steelseries  # noqa: E402
from v4.devices.base import Light, NotReady  # noqa: E402
from v4.system import setup  # noqa: E402

ROOT = Path(os.environ["V4_HIDRAW"])
setup.LIGHTS.update({("1038", number, "0"): "laptop-keyboard" for number in ("113a", "113A")})
BOARD = ROOT.parent / "board"
steelseries.BOARD = BOARD
results, commands = [], set()


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def plug(product="113a", interface=0, board="MS-17Q2"):
    """A fresh simulated keyboard. As in /sys, `device` leads to the interface inside the USB device."""
    subprocess.run(["rm", "-rf", ROOT / "hidraw9", ROOT.parent / "usb"], check=True)
    BOARD.write_text(board + "\n")
    place = f"usb-0000:00:14.0-2/input{interface}"
    inner = ROOT.parent / "usb/1-2/1-2:1.0/0003:1038:113A.0001"
    (inner / "input/input7").mkdir(parents=True)
    (ROOT.parent / "usb/1-2/bcdDevice").write_text("0113\n")
    (inner / "uevent").write_text(f"HID_ID=0003:00001038:0000{product.upper()}\nHID_PHYS={place}\n")
    folder = ROOT / "hidraw9"
    folder.mkdir()
    (folder / "device").symlink_to(inner)
    (folder / "node").touch()
    (folder / "identity").write_text(f"1038 {product} {place}\n")
    steelseries._next_try = 0.
    return folder


def sent(folder):
    """[(time in s, report without hidraw's leading 0), ...]"""
    try:
        data = (folder / "sent").read_bytes()
    except OSError:
        return []
    found, at = [], 0
    while at < len(data):
        ns, size = struct.unpack_from("=qq", data, at)
        report = data[at + 16:at + 16 + size]
        found.append((ns / 1e9, report[1:]))
        commands.add(report[1])
        at += 16 + size
    return found


def shown(reports):
    """{usage code: color} after these color reports; the keyboard ignores entries after the 100th."""
    keys = {}
    for report in reports:
        assert len(report) == 524 and report[:4] == bytes.fromhex("0c006600"), report[:4].hex()
        keys.update({report[i]: tuple(report[i + 1:i + 4]) for i in range(4, 404, 4) if report[i] != 0xFF})
    return keys


def colored(seed):
    return bytes((i * 7 + seed) & 255 for i in range(768))


def problem(job):
    try:
        return job()
    except (NotReady, OSError) as error:
        return error


QUERY = bytes([0x10]) + bytes(63)
GRAY = dict.fromkeys(KEYS, (128, 128, 128))

folder = plug()
check("asked", steelseries.find(set(), {}) == [], "not opened before the user switches it on")
light, = steelseries.find(set(), {"on": True})
check("find", light.device.id == "1038:113a" and light.facts() == {"firmware": "0.13"} and [r for _, r in sent(folder)] == [QUERY],
      f"{light.facts()}, {len(sent(folder))} report")
check("hub", isinstance(light, Light) and light.device.rows * light.device.columns * 3 == 768 and light.fps == 20)
frame = colored(3)
light.draw(frame)
reports = [r for _, r in sent(folder)][1:]
check("bytes", len(reports) == 2 and shown(reports) == {u: tuple(frame[3 * u:3 * u + 3]) for u in KEYS} and len(KEYS) == 99,
      f"{len(reports)} reports, {len(shown(reports))} keys")
start = time.monotonic()
for i in range(40):
    light.draw(colored(i))
took, times = time.monotonic() - start, [t for t, _ in sent(folder)]
gap = min(b - a for a, b in zip(times, times[1:]))
check("speed", 1.9 <= took <= 2.4 and gap >= .0099 and len(times) == 83, f"40 frames in {took:.2f} s, {gap * 1000:.1f} ms between reports")
count = len(sent(folder))
light.release()
rest = [r for _, r in sent(folder)][count:]
check("release", len(rest) == 2 and shown(rest) == GRAY, f"{len(rest)} reports")

for name, known, options in (("known", {"1038:113a"}, {}), ("board", set(), {"board": "MS-17Q1"}),
                             ("rear", set(), {"product": "1146"}), ("media", set(), {"interface": 1})):
    folder = plug(**options)
    check("cases", steelseries.find(known, {"on": True}) == [] and not sent(folder), name)
folder = plug()
(folder / "node").chmod(0)
error = problem(lambda: steelseries.find(set(), {"on": True}))
check("cases", os.geteuid() == 0 or isinstance(error, NotReady) and error.fix == "access" and not sent(folder), f"no access: {error}")

folder = plug()
(folder / "mute").touch()
start = time.monotonic()
error = problem(lambda: steelseries.find(set(), {"on": True}))
took = time.monotonic() - start
again = steelseries.find(set(), {"on": True})
check("silent", isinstance(error, NotReady) and took < .6 and again == [] and len(sent(folder)) == 1, f"{took:.2f} s, {error}")
steelseries._next_try -= steelseries.RETRY
problem(lambda: steelseries.find(set(), {"on": True}))
check("silent", len(sent(folder)) == 2, "asked again after 30 s")

for state in ("gone", "refuse"):
    folder = plug()
    light, = steelseries.find(set(), {"on": True})
    (folder / state).touch()
    error = problem(lambda: light.draw(frame))
    check("gone", isinstance(error, OSError) and problem(light.release) is None, f"{state}: {error}")

now = {"width": 1400, "depth": 700, "devices": []}
desk.fill(now, list(scene.DEVICES.values()))
boxes = desk.boxes(now, scene.DEVICES)
clash = [(a.name, b.name) for i, (a, x, y, w, h) in enumerate(boxes) for b, p, q, r, s in boxes[i + 1:]
         if "mousepad" not in (a.kind, b.kind) and abs(x - p) < w + r and abs(y - q) < h + s]
check("desk", len(boxes) == 4 and not clash and scene.TITAN_KEYBOARD.assumed and scene.TITAN_REAR.assumed, str(clash or "no overlap"))


def bench(answers, *arguments):
    """The hardware test, with its one path to the real computer replaced by the simulated board file."""
    code = ("import runpy, sys, pathlib; from v4.devices.backends import steelseries; "
            f"steelseries.BOARD = pathlib.Path({str(BOARD)!r}); sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')")
    return subprocess.run([sys.executable, "-B", "-c", code, str(HERE / "tests/hardware/laptop_keyboard.py"), *arguments],
                          cwd=HERE, input="\n".join(answers) + "\n", capture_output=True, text=True, timeout=40)


folder = plug()
run = bench([], "read")
check("hardware", run.returncode == 0 and [r for _, r in sent(folder)] == [QUERY], "read: " + (run.stdout.strip().splitlines() or [run.stderr[-200:]])[-1])
folder = plug()
run = bench(["y"] * 20)
reports = [r for _, r in sent(folder)]
check("hardware", run.returncode == 0 and shown(reports[1:]) == GRAY, f"all: {len(reports)} reports. " + (run.stdout.strip().splitlines() or [run.stderr[-200:]])[-1])
folder = plug()
run = bench(["n"])
check("hardware", run.returncode == 1 and [r for _, r in sent(folder)] == [QUERY], "stopped before any color")
folder = plug()
run = bench(["y", "n"])
check("hardware", run.returncode == 1 and shown([r for _, r in sent(folder)][1:]) == GRAY, "stopped at the first key: released")
folder = plug()
(folder / "refuse").touch()
run = bench(["y"] * 20)
check("hardware", run.returncode == 1 and len(sent(folder)) == 2, f"refused: {len(sent(folder)) - 1} color report")
folder, lock = plug(), ipc.single_instance("Controller")
run = bench(["y"] * 20)
check("hardware", run.returncode and not sent(folder) and "running" in run.stderr, "does nothing while the app runs")
lock.close()
check("never", commands == {0x10, 0x0C}, f"commands sent: {sorted(map(hex, commands))}")
print("SteelSeries backend check:", "PASS" if all(results) else "FAIL")
sys.exit(not all(results))
