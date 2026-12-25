#!/usr/bin/env python3
"""Check the backend, driver and hardware test of the laptop's keyboard and rear lights together, against simulated ones.

    /usr/bin/python3 tests/steelseries_check.py

Needs a C compiler. No real device is opened: the driver only sees folders in a temporary directory, and
tests/support/fake_steelseries.c answers for them. The driver alone is attacked by tests/native/steelseries_check.sh.

Pass criteria, written before the first run. Expected bytes are put together here from the published layouts (keys:
OpenRGB; rear lights: ge66-lighting, 29 zones by M-Control-Releases v1.4.6), not taken from the driver:
 find      one Light, 1038:113a, firmware 0.13 as the simulated keyboard answers; opening sent the version query only
 bytes     a frame arrives as 2 feature reports of 524 bytes, 0c 00 66 00, and every one of the 99 keys has its own color
 cases     nothing is opened or sent: already known, another board, other product, media key interface, no access
           (NotReady with the fix "access")
 rear      with both plugged in find() gives both, each after one version query: 1038:1146, 29 lights, firmware 0.8. A frame
           is 1 report, 0c 00 1d 00, zones 0 to 28 in order with their own colors, then zeros. release() makes all gray
 alone     one of the two is silent: the other one is found all the same, and the next look tells about the silent one
 switches  each light has a switch of its own, and the one that is off is not even asked for its version
 together  drawn from two threads, 40 frames on each take 1.9 to 2.4 s: neither waits for the other
 silent    a keyboard that does not answer: NotReady within 0.6 s, and then not asked again for 30 s, in which the reason stays
 gone      unplugged, and refused colors: OSError from draw(); release() raises nothing
 release   release sends 2 reports with every key gray, and nothing after them
 speed     40 different frames take 1.9 to 2.4 s, and no two reports are less than 10 ms apart
 hub       a frame has rows * columns * 3 bytes, as devices/hub.py demands; Light's methods are all there
 desk      the four known devices get places that don't overlap; what is assumed is named for the laptop's two
 hardware  tests/hardware/laptop_keyboard.py passes when all is well; `read` sends one version query and nothing else;
           "n" to its first question sends no color; "n" later ends with gray keys; a refusing keyboard gets one color
           report and nothing after it; it does nothing while the app runs. `rear` and `rear read` do the same for the
           rear lights and send nothing to the keyboard. If either controller vanishes, the picture that was being shown is
           the last thing sent to either of them
 never     in all of the above, no report starts with anything but 10 or 0c
"""
import os
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
if "V4_HIDRAW" not in os.environ:  # start again with the simulated keyboard
    with tempfile.TemporaryDirectory() as folder:
        fake = Path(folder) / "fake.so"
        subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", "-o", fake, HERE / "tests/support/fake_steelseries.c", "-ldl"], check=True)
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
BOARD = ROOT.parent / "board"
steelseries.BOARD = BOARD
results, commands = [], set()


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name:<9} {detail}", flush=True)


def plug(product="113a", interface=0, board="MS-17Q2", more=()):
    """Fresh simulated controllers, and nothing else. As in /sys, `device` leads to the interface inside the USB device."""
    for old in ROOT.glob("hidraw*"):
        subprocess.run(["rm", "-rf", old], check=True)
    subprocess.run(["rm", "-rf", ROOT.parent / "usb"], check=True)
    BOARD.write_text(board + "\n")
    folders = []
    for port, number in enumerate((product, *more), 2):
        place = f"usb-0000:00:14.0-{port}/input{interface}"
        device = ROOT.parent / f"usb/1-{port}"
        inner = device / f"1-{port}:1.0/0003:1038:{number.upper()}.0001"
        (inner / f"input/input{port}").mkdir(parents=True)
        (device / "bcdDevice").write_text({"113a": "0113\n"}.get(number, "0108\n"))
        (device / "devnum").write_text(f"{port}\n")
        (inner / "uevent").write_text(f"HID_ID=0003:00001038:0000{number.upper()}\nHID_PHYS={place}\n")
        folder = ROOT / f"hidraw{port}"
        folder.mkdir()
        (folder / "device").symlink_to(inner)
        (folder / "node").touch()
        (folder / "identity").write_text(f"1038 {number} {place}\n")
        folders.append(folder)
    steelseries._next_try = {}
    return folders if more else folders[0]


def both():
    return plug(more=["1146"])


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


def zones(report):
    """{zone: color} of a report to the rear lights, which must be complete."""
    assert len(report) == 524 and report[:4] == bytes.fromhex("0c001d00") and not any(report[120:]), report[:4].hex()
    assert [report[i] for i in range(4, 120, 4)] == list(range(29)), "zones"
    return {report[i]: tuple(report[i + 1:i + 4]) for i in range(4, 120, 4)}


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
light, = steelseries.find(set(), {"keyboard": True, "rear": True})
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
                             ("rear known", {"1038:1146"}, {"product": "1146"}), ("other bar", set(), {"product": "114f"}), ("media", set(), {"interface": 1})):
    folder = plug(**options)
    check("cases", steelseries.find(known, {"keyboard": True, "rear": True}) == [] and not sent(folder), name)
folder = plug()
(folder / "node").chmod(0)
error = problem(lambda: steelseries.find(set(), {"keyboard": True, "rear": True}))
check("cases", os.geteuid() == 0 or isinstance(error, NotReady) and error.fix == "access" and not sent(folder), f"no access: {error}")

folder = plug()
(folder / "mute").touch()
start = time.monotonic()
error = problem(lambda: steelseries.find(set(), {"keyboard": True, "rear": True}))
took = time.monotonic() - start
again = problem(lambda: steelseries.find(set(), {"keyboard": True, "rear": True}))
check("silent", isinstance(error, NotReady) and took < .6 and str(again) == str(error) and len(sent(folder)) == 1, f"{took:.2f} s, {error}")
steelseries._next_try = {kind: (at - steelseries.RETRY, why) for kind, (at, why) in steelseries._next_try.items()}
problem(lambda: steelseries.find(set(), {"keyboard": True, "rear": True}))
check("silent", len(sent(folder)) == 2, "asked again after 30 s")

for state in ("gone", "refuse"):
    folder = plug()
    light, = steelseries.find(set(), {"keyboard": True, "rear": True})
    (folder / state).touch()
    error = problem(lambda: light.draw(frame))
    check("gone", isinstance(error, OSError) and problem(light.release) is None, f"{state}: {error}")

for switches, wanted in (({"keyboard": True}, 0), ({"rear": True}, 1), ({"on": True}, None), ({"rear": 1, "keyboard": "yes"}, None)):
    folders = both()
    lights = steelseries.find(set(), switches)
    check("switches", [light.device.id for light in lights] == [("1038:113a", "1038:1146")[i] for i in (0, 1) if i == wanted]
          and [len(sent(folder)) for folder in folders] == [int(i == wanted) for i in (0, 1)], f"{switches}: {[light.device.name for light in lights]}")

keys, back = both()
found = {light.device.id: light for light in steelseries.find(set(), {"keyboard": True, "rear": True})}
check("rear", set(found) == {"1038:113a", "1038:1146"} and [r for _, r in sent(keys)] == [r for _, r in sent(back)] == [QUERY], ", ".join(found))
light = found["1038:1146"]
frame = colored(5)[:87]
check("rear", isinstance(light, Light) and light.map == "assumed" and light.facts() == {"firmware": "0.8"}
      and light.device.rows * light.device.columns * 3 == 87 and {led.column for led in light.device.leds} == set(range(29)), str(light.facts()))
light.draw(frame)
reports = [r for _, r in sent(back)][1:]
check("rear", len(reports) == 1 and zones(reports[0]) == {i: tuple(frame[3 * i:3 * i + 3]) for i in range(29)}, f"{len(reports)} report")
took = {}


def play(id):
    start = time.monotonic()
    for i in range(40):
        found[id].draw(colored(i)[:87 if id == "1038:1146" else 768])
    took[id] = time.monotonic() - start


players = [threading.Thread(target=play, args=(id,)) for id in found]
for player in players:
    player.start()
for player in players:
    player.join()
check("together", len(took) == 2 and all(1.9 <= t <= 2.4 for t in took.values()), ", ".join(f"{id} {t:.2f} s" for id, t in took.items()))
count, other = len(sent(back)), len(sent(keys))
light.release()
rest = [r for _, r in sent(back)][count:]
check("rear", len(rest) == 1 and set(zones(rest[0]).values()) == {(128, 128, 128)} and len(sent(keys)) == other, "released, the keyboard goes on")
found["1038:113a"].release()

for silent in (0, 1):
    (both()[silent] / "mute").touch()
    lights = steelseries.find(set(), {"keyboard": True, "rear": True})
    known = {light.device.id for light in lights}
    steelseries._next_try = {}
    error = problem(lambda: steelseries.find(known, {"keyboard": True, "rear": True}))
    check("alone", known == {("1038:1146", "1038:113a")[silent]} and isinstance(error, NotReady), f"{known}; then: {error}")
    for light in lights:
        light.close()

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


folder, back = both()
run = bench([], "read")
check("hardware", run.returncode == 0 and [r for _, r in sent(folder)] == [QUERY], "read: " + (run.stdout.strip().splitlines() or [run.stderr[-200:]])[-1])
folder, back = both()
run = bench(["y"] * 20)
reports = [r for _, r in sent(folder)]
check("hardware", run.returncode == 0 and shown(reports[1:]) == GRAY, f"all: {len(reports)} reports. " + (run.stdout.strip().splitlines() or [run.stderr[-200:]])[-1])
folder, back = both()
run = bench(["n"])
check("hardware", run.returncode == 1 and [r for _, r in sent(folder)] == [QUERY], "stopped before any color")
folder, back = both()
run = bench(["y", "n"])
check("hardware", run.returncode == 1 and shown([r for _, r in sent(folder)][1:]) == GRAY, "stopped at the first key: released")
folder, back = both()
(folder / "refuse").touch()
run = bench(["y"] * 20)
check("hardware", run.returncode == 1 and len(sent(folder)) == 2, f"refused: {len(sent(folder)) - 1} color report")

WALK = ["y"] * 5 + ["lid is dark"] + [f"place {i}" for i in range(29)] + ["y"] * 5
folder, back = both()
run = bench([], "rear", "read")
check("hardware", run.returncode == 0 and [r for _, r in sent(back)] == [QUERY] and not sent(folder), "rear read: " + (run.stdout.strip().splitlines() or [run.stderr[-200:]])[-1])
folder, back = both()
run = bench(WALK, "rear")
pictures = [zones(r) for _, r in sent(back)[1:]]
alone = [next(iter(lit)) for lit in ({i for i, color in picture.items() if any(color)} for picture in pictures[4:33]) if len(lit) == 1]
check("hardware", run.returncode == 0 and alone == list(range(29)) and set(pictures[-1].values()) == {(128, 128, 128)} and not sent(folder)
      and "28 place 28" in run.stdout, f"rear: {len(pictures)} reports, walk {alone[:2]}..{alone[-1:]}. " + (run.stdout.strip().splitlines() or [run.stderr[-200:]])[-1])
folder, back = both()
run = bench(["n"], "rear")
check("hardware", run.returncode == 1 and [r for _, r in sent(back)] == [QUERY] and not sent(folder), "rear: stopped before any color")
folder, back = both()
run = bench(WALK[:10] + ["n"] + WALK[11:], "rear")
check("hardware", run.returncode == 1 and set(zones(sent(back)[-1][1]).values()) == {(128, 128, 128)} and "FAIL  walk      zone 4" in run.stdout
      and len(sent(back)) == 1 + 4 + 5 + 1, "rear: a dark zone 4 ends it, released")
for which, arguments, name in ((1, ["rear"], "itself"), (0, ["rear"], "the keyboard"), (0, [], "itself"), (1, [], "the rear lights")):
    for after in (1, 2, 4, 30):  # reports; the first is the version query
        folders = both()
        tried = folders[bool(arguments)]
        port = which + 2
        (tried / "vanish").write_text(f"{after} {int(name == 'itself')} {ROOT.parent}/usb/1-{port}/bcdDevice\n")
        run = bench(WALK if arguments else ["y"] * 20, *arguments)
        # A keyboard frame is up to 2 reports, and /sys is read after the frame.
        most = after + (not arguments and after > 1 and name != "itself")
        check("vanish", run.returncode == 1 and after <= len(sent(tried)) <= most and not sent(folders[not arguments]),
              f"{'rear lights' if arguments else 'keyboard'}: {name} gone at report {after}, {len(sent(tried))} sent. " + (run.stdout.strip().splitlines() or [run.stderr[-200:]])[-1])
folder, lock = plug(), ipc.single_instance("Controller")
run = bench(["y"] * 20)
check("hardware", run.returncode and not sent(folder) and "running" in run.stderr, "does nothing while the app runs")
lock.close()
check("never", commands == {0x10, 0x0C}, f"commands sent: {sorted(map(hex, commands))}")
print("SteelSeries backend check:", "PASS" if all(results) else "FAIL")
sys.exit(not all(results))
